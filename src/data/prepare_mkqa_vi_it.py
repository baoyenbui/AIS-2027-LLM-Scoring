"""Prepare one structurally clean Vietnamese-Italian MKQA CSV.

Run from the repository root:
    python src/data/prepare_mkqa_vi_it.py

Output:
    data/processed/mkqa_vi_it_clean.csv

The official compressed source is downloaded to a temporary file and deleted
after processing. No intermediate CSV, audit JSON, or exclusion file is created.
Accepted answer texts and aliases are flattened into readable text cells.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import sys
import tempfile
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = ROOT / "data" / "processed"
OUTPUT_FILE = OUTPUT_DIR / "mkqa_vi_it_clean.csv"

SOURCE_URL = (
    "https://raw.githubusercontent.com/apple-aiml-research/"
    "ml-mkqa/main/dataset/mkqa.jsonl.gz"
)
LANGUAGES = ("vi", "it")
OUTPUT_COLUMNS = (
    "example_id", "query_vi", "query_it", "answer_vi", "answer_it", "answer_type"
)
SUPPORTED_TYPES = {
    "binary", "date", "entity", "number", "number_with_unit", "short_phrase"
}
EXCLUDED_TYPES = {"long_answer", "unanswerable"}


def download_source(path: Path) -> str:
    request = urllib.request.Request(
        SOURCE_URL, headers={"User-Agent": "AIS-2027-LLM-Scoring/1.0"}
    )
    digest = hashlib.sha256()
    with urllib.request.urlopen(request, timeout=120) as response, path.open("wb") as out:
        while chunk := response.read(1024 * 1024):
            out.write(chunk)
            digest.update(chunk)
    if path.stat().st_size == 0:
        raise RuntimeError("The downloaded MKQA source is empty.")
    return digest.hexdigest()


def parse_answers(value: Any, example_id: str, language: str) -> list[dict[str, Any]]:
    if not isinstance(value, list) or not value:
        raise ValueError(f"Invalid or empty {language} answer list for {example_id}")
    if any(not isinstance(item, dict) for item in value):
        raise ValueError(f"Non-dictionary answer object for {example_id}/{language}")
    return value


def answer_types(items: list[dict[str, Any]]) -> set[str]:
    return {str(item.get("type", "")).strip() for item in items}


def has_readable_value(item: dict[str, Any]) -> bool:
    primary = item.get("text")
    aliases = item.get("aliases", [])
    return (
        isinstance(primary, str) and bool(primary.strip())
    ) or (
        isinstance(aliases, list)
        and any(isinstance(alias, str) and alias.strip() for alias in aliases)
    )


def format_answers(items: list[dict[str, Any]]) -> str:
    """Flatten accepted answer texts and aliases into one readable CSV cell."""
    values: list[str] = []
    seen: set[str] = set()
    for item in items:
        candidates = [item.get("text")]
        aliases = item.get("aliases", [])
        if isinstance(aliases, list):
            candidates.extend(aliases)
        for candidate in candidates:
            if isinstance(candidate, str):
                value = " ".join(candidate.split())
                key = value.casefold()
                if value and key not in seen:
                    seen.add(key)
                    values.append(value)
    if not values:
        raise ValueError("An answer object has no readable text or aliases.")
    return " / ".join(values)


def entity_ids(items: list[dict[str, Any]]) -> set[str]:
    return {
        str(item[key]).strip()
        for item in items
        for key in ("entity", "entity_id", "wikidata_id")
        if item.get(key) is not None and str(item[key]).strip()
    }


def validate_pair(record: dict[str, Any]) -> tuple[bool, str, str | None, list, list]:
    example_id = str(record.get("example_id", "")).strip()
    if not example_id:
        return False, "missing_example_id", None, [], []

    queries = record.get("queries")
    answers = record.get("answers")
    if not isinstance(queries, dict) or not isinstance(answers, dict):
        return False, "missing_query_or_answer_mapping", None, [], []

    query_vi, query_it = queries.get("vi"), queries.get("it")
    if not (isinstance(query_vi, str) and query_vi.strip()
            and isinstance(query_it, str) and query_it.strip()):
        return False, "missing_or_empty_bilingual_question", None, [], []

    try:
        vi = parse_answers(answers.get("vi"), example_id, "vi")
        it = parse_answers(answers.get("it"), example_id, "it")
    except ValueError:
        return False, "invalid_answer_structure", None, [], []

    vi_types, it_types = answer_types(vi), answer_types(it)
    if len(vi_types) != 1 or len(it_types) != 1:
        return False, "mixed_answer_types", None, vi, it
    if vi_types != it_types:
        return False, "cross_language_answer_type_mismatch", None, vi, it

    kind = next(iter(vi_types))
    if kind in EXCLUDED_TYPES:
        return False, f"excluded_{kind}", kind, vi, it
    if kind not in SUPPORTED_TYPES:
        return False, "unsupported_answer_type", kind, vi, it

    if not all(has_readable_value(item) for item in vi + it):
        return False, "missing_readable_answer_value", kind, vi, it

    if kind == "entity":
        vi_ids, it_ids = entity_ids(vi), entity_ids(it)
        if not vi_ids or not it_ids:
            return False, "entity_missing_qid", kind, vi, it
        if not (vi_ids & it_ids):
            return False, "entity_qid_mismatch", kind, vi, it

    return True, "retained", kind, vi, it


def validate_output(expected_rows: int) -> None:
    seen: set[str] = set()
    count = 0
    with OUTPUT_FILE.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if tuple(reader.fieldnames or ()) != OUTPUT_COLUMNS:
            raise RuntimeError("Output CSV schema validation failed.")
        for row in reader:
            count += 1
            eid = row["example_id"].strip()
            if not eid or eid in seen:
                raise RuntimeError(f"Missing or duplicate ID in output: {eid!r}")
            seen.add(eid)
            if not row["query_vi"].strip() or not row["query_it"].strip():
                raise RuntimeError(f"Empty bilingual question in output: {eid}")
            if not row["answer_vi"].strip() or not row["answer_it"].strip():
                raise RuntimeError(f"Empty readable answer in output: {eid}")
            if not row["answer_type"].strip():
                raise RuntimeError(f"Missing answer type in output: {eid}")
    if count != expected_rows:
        raise RuntimeError(f"Output row count mismatch: {count} != {expected_rows}")


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    stats: Counter[str] = Counter()
    retained_types: Counter[str] = Counter()
    seen_ids: set[str] = set()
    retained = 0
    source_hash = ""

    try:
        with tempfile.NamedTemporaryFile(suffix=".jsonl.gz", delete=False) as tmp:
            temp_path = Path(tmp.name)
        try:
            print("Downloading official MKQA source...")
            source_hash = download_source(temp_path)
            with gzip.open(temp_path, "rt", encoding="utf-8") as source, OUTPUT_FILE.open(
                "w", encoding="utf-8-sig", newline=""
            ) as output:
                writer = csv.DictWriter(output, fieldnames=OUTPUT_COLUMNS)
                writer.writeheader()

                for line in source:
                    if not line.strip():
                        continue
                    stats["source_records"] += 1
                    try:
                        record = json.loads(line)
                    except json.JSONDecodeError:
                        stats["invalid_json"] += 1
                        continue
                    if not isinstance(record, dict):
                        stats["non_object_records"] += 1
                        continue

                    eid = str(record.get("example_id", "")).strip()
                    if eid and eid in seen_ids:
                        stats["duplicate_ids"] += 1
                        continue
                    if eid:
                        seen_ids.add(eid)

                    keep, reason, kind, vi, it = validate_pair(record)
                    stats[reason] += 1
                    if not keep:
                        continue

                    writer.writerow({
                        "example_id": eid,
                        "query_vi": record["queries"]["vi"].strip(),
                        "query_it": record["queries"]["it"].strip(),
                        "answer_vi": format_answers(vi),
                        "answer_it": format_answers(it),
                        "answer_type": kind,
                    })
                    retained += 1
                    retained_types[str(kind)] += 1
        finally:
            temp_path.unlink(missing_ok=True)

        validate_output(retained)
    except Exception as exc:
        OUTPUT_FILE.unlink(missing_ok=True)
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    excluded = stats["source_records"] - retained
    print("\nMKQA VI-IT | DATASET PREPARATION")
    print("-" * 48)
    print(f"Source records:       {stats['source_records']:,}")
    print(f"Retained records:     {retained:,}")
    print(f"Excluded records:     {excluded:,}")
    print(f"Retention rate:       {retained / stats['source_records']:.2%}" if stats["source_records"] else "Retention rate:       0.00%")
    print("\nRETAINED BY ANSWER TYPE")
    for kind, count in retained_types.most_common():
        print(f"{kind:<22} {count:>8,}")
    print("\nEXCLUSION REASONS")
    for reason, count in stats.most_common():
        if reason != "source_records" and count:
            print(f"{reason:<42} {count:>8,}")
    print("\nVALIDATION")
    print("CSV read-back:        PASSED")
    print("Unique IDs:           PASSED")
    print("Bilingual questions:  PASSED")
    print("Readable answer text: PASSED")
    print(f"Source SHA-256:       {source_hash}")
    print(f"Output: {OUTPUT_FILE.relative_to(ROOT)}")
    print("\nNote: structural filtering is not human semantic validation.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
