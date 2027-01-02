"""Download MKQA and create a Vietnamese-Italian CSV working dataset.

Run from the repository root:
    python src/data/audit_mkqa.py

The raw source and generated CSV remain local (data/ is git-ignored).
Answer lists are stored as JSON strings in CSV cells to preserve all answer
objects, aliases, and metadata without flattening them.
"""
from __future__ import annotations

import csv
import gzip
import json
import sys
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
REPORT_DIR = ROOT / "results" / "tables"

DATA_URL = (
    "https://raw.githubusercontent.com/apple-aiml-research/"
    "ml-mkqa/main/dataset/mkqa.jsonl.gz"
)
RAW_FILE = RAW_DIR / "mkqa.jsonl.gz"
CSV_FILE = PROCESSED_DIR / "mkqa_vi_it.csv"
REPORT_FILE = REPORT_DIR / "mkqa_vi_it_audit.json"
LANGUAGES = ("vi", "it")
CSV_COLUMNS = ("example_id", "query_vi", "query_it", "answers_vi", "answers_it")


def download_dataset() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    if RAW_FILE.exists() and RAW_FILE.stat().st_size > 0:
        print(f"Using existing source: {RAW_FILE}")
        return

    request = urllib.request.Request(
        DATA_URL, headers={"User-Agent": "AIS-2027-LLM-Scoring/1.0"}
    )
    print("Downloading official MKQA source...")
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            RAW_FILE.write_bytes(response.read())
    except Exception:
        RAW_FILE.unlink(missing_ok=True)
        raise

    if RAW_FILE.stat().st_size == 0:
        RAW_FILE.unlink(missing_ok=True)
        raise RuntimeError("Downloaded MKQA file is empty.")


def nonempty_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def answer_type_counts(values: Any) -> Counter:
    counts = Counter()
    if isinstance(values, list):
        for item in values:
            if isinstance(item, dict):
                counts[str(item.get("type", "missing_type"))] += 1
            else:
                counts["non_object_answer"] += 1
    return counts


def build_csv() -> dict[str, Any]:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    stats: Counter = Counter()
    type_counts = {lang: Counter() for lang in LANGUAGES}
    seen_ids: set[str] = set()
    duplicate_ids: list[str] = []
    source_keys: list[str] | None = None

    with gzip.open(RAW_FILE, "rt", encoding="utf-8") as source, CSV_FILE.open(
        "w", encoding="utf-8-sig", newline=""
    ) as output:
        writer = csv.DictWriter(output, fieldnames=CSV_COLUMNS)
        writer.writeheader()

        for line_number, line in enumerate(source, start=1):
            if not line.strip():
                continue
            stats["source_records"] += 1
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                stats["invalid_json_lines"] += 1
                continue
            if not isinstance(record, dict):
                stats["non_object_records"] += 1
                continue

            if source_keys is None:
                source_keys = sorted(record.keys())

            example_id = str(record.get("example_id", "")).strip()
            if not example_id:
                stats["missing_example_id"] += 1
                continue
            if example_id in seen_ids:
                stats["duplicate_id_records"] += 1
                if len(duplicate_ids) < 20:
                    duplicate_ids.append(example_id)
                continue
            seen_ids.add(example_id)

            queries = record.get("queries")
            answers = record.get("answers")
            queries = queries if isinstance(queries, dict) else {}
            answers = answers if isinstance(answers, dict) else {}

            if not all(lang in queries and lang in answers for lang in LANGUAGES):
                stats["missing_vi_or_it_key"] += 1
                continue

            query_vi, query_it = queries.get("vi"), queries.get("it")
            answers_vi, answers_it = answers.get("vi"), answers.get("it")
            if not (nonempty_text(query_vi) and nonempty_text(query_it)):
                stats["missing_or_empty_question"] += 1
                continue
            if not (
                isinstance(answers_vi, list) and answers_vi
                and isinstance(answers_it, list) and answers_it
            ):
                stats["missing_or_empty_answer_list"] += 1
                continue

            # Keep all answer objects intact; do not remove answer-type mismatches.
            writer.writerow({
                "example_id": example_id,
                "query_vi": query_vi,
                "query_it": query_it,
                "answers_vi": json.dumps(answers_vi, ensure_ascii=False),
                "answers_it": json.dumps(answers_it, ensure_ascii=False),
            })
            stats["retained_bilingual_records"] += 1
            type_counts["vi"].update(answer_type_counts(answers_vi))
            type_counts["it"].update(answer_type_counts(answers_it))

    report = {
        "dataset": "MKQA Vietnamese-Italian working subset",
        "source_url": DATA_URL,
        "languages_kept": list(LANGUAGES),
        "csv_columns": list(CSV_COLUMNS),
        "source_record_keys": source_keys or [],
        "record_counts": dict(stats),
        "duplicate_example_ids_sample": duplicate_ids,
        "answer_type_counts": {
            lang: dict(counts) for lang, counts in type_counts.items()
        },
        "output_csv": str(CSV_FILE.relative_to(ROOT)),
        "csv_encoding": "UTF-8 with BOM (utf-8-sig), for spreadsheet compatibility",
        "answer_cell_format": "JSON arrays serialized as strings; parse with json.loads",
        "filtering_note": (
            "Only records with a unique example_id, non-empty Vietnamese and "
            "Italian questions, and non-empty answer lists in both languages "
            "are retained. Answer-type mismatches are not removed."
        ),
    }
    REPORT_FILE.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> int:
    print("=" * 68)
    print("AIS 2027 | MKQA Vietnamese-Italian CSV preparation")
    print("=" * 68)
    try:
        download_dataset()
        report = build_csv()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print("\nDATASET SUMMARY")
    for key, value in report["record_counts"].items():
        print(f"{key.replace('_', ' ').title():38} {value:,}")
    print(f"\nCSV:    {CSV_FILE}")
    print(f"Report: {REPORT_FILE}")
    print("\nAnswer-type differences are retained for team review.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
