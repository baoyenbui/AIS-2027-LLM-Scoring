"""Download and audit the official MKQA dataset for a Vietnamese-Italian subset.

Run from the repository root:
    python src/data/audit_mkqa.py

The raw dataset and generated subset are kept locally and should not be committed.
"""

from __future__ import annotations

import gzip
import json
import sys
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "data" / "raw"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
REPORT_DIR = REPO_ROOT / "results" / "tables"

DATA_URL = (
    "https://raw.githubusercontent.com/apple-aiml-research/"
    "ml-mkqa/main/dataset/mkqa.jsonl.gz"
)
RAW_FILE = RAW_DIR / "mkqa.jsonl.gz"
SUBSET_FILE = PROCESSED_DIR / "mkqa_vi_it.jsonl"
REPORT_FILE = REPORT_DIR / "mkqa_vi_it_audit.json"

LANGUAGES = {"vi": "Vietnamese", "it": "Italian"}


def download_dataset() -> None:
    """Download the compressed official dataset if it is not already present."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    if RAW_FILE.exists() and RAW_FILE.stat().st_size > 0:
        print(f"Using existing dataset: {RAW_FILE}")
        return

    request = urllib.request.Request(
        DATA_URL,
        headers={"User-Agent": "AIS-2027-LLM-Scoring/1.0"},
    )
    print("Downloading the official MKQA dataset...")
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            RAW_FILE.write_bytes(response.read())
    except Exception:
        RAW_FILE.unlink(missing_ok=True)
        raise

    if RAW_FILE.stat().st_size == 0:
        RAW_FILE.unlink(missing_ok=True)
        raise RuntimeError("Downloaded file is empty.")

    print(f"Downloaded {RAW_FILE.stat().st_size / (1024 * 1024):.2f} MB.")


def is_nonempty_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def answer_type_counts(answers: Any) -> Counter:
    counts = Counter()
    if isinstance(answers, list):
        for answer in answers:
            if isinstance(answer, dict):
                counts[str(answer.get("type", "missing_type"))] += 1
            else:
                counts["non_object_answer"] += 1
    return counts


def audit_dataset() -> dict[str, Any]:
    """Audit records and write eligible Vietnamese-Italian aligned examples."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    stats: Counter = Counter()
    answer_types = {lang: Counter() for lang in LANGUAGES}
    seen_ids: set[str] = set()
    duplicate_ids: list[str] = []
    sample_keys: list[str] | None = None

    with gzip.open(RAW_FILE, "rt", encoding="utf-8") as source, SUBSET_FILE.open(
        "w", encoding="utf-8"
    ) as target:
        for line_number, line in enumerate(source, start=1):
            if not line.strip():
                continue

            stats["total_records"] += 1
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                stats["invalid_json_lines"] += 1
                print(f"Warning: invalid JSON at line {line_number}: {exc}")
                continue

            if not isinstance(record, dict):
                stats["non_object_records"] += 1
                continue

            if sample_keys is None:
                sample_keys = sorted(record.keys())

            example_id = str(record.get("example_id", "")).strip()
            if not example_id:
                stats["missing_example_id"] += 1
            elif example_id in seen_ids:
                stats["duplicate_id_records"] += 1
                if len(duplicate_ids) < 20:
                    duplicate_ids.append(example_id)
            else:
                seen_ids.add(example_id)

            queries = record.get("queries")
            answers = record.get("answers")
            queries = queries if isinstance(queries, dict) else {}
            answers = answers if isinstance(answers, dict) else {}

            has_both_languages = all(
                lang in queries and lang in answers for lang in LANGUAGES
            )
            if not has_both_languages:
                stats["missing_language_key_records"] += 1
                continue

            stats["records_with_vi_and_it_keys"] += 1

            query_vi = queries.get("vi")
            query_it = queries.get("it")
            answers_vi = answers.get("vi")
            answers_it = answers.get("it")

            valid_queries = is_nonempty_text(query_vi) and is_nonempty_text(query_it)
            valid_answer_lists = (
                isinstance(answers_vi, list)
                and len(answers_vi) > 0
                and isinstance(answers_it, list)
                and len(answers_it) > 0
            )

            if not valid_queries:
                stats["records_with_missing_or_empty_questions"] += 1
            if not valid_answer_lists:
                stats["records_with_missing_or_empty_answer_lists"] += 1

            if not (valid_queries and valid_answer_lists and example_id):
                stats["excluded_from_subset"] += 1
                continue

            stats["eligible_bilingual_records"] += 1
            for lang, lang_answers in (("vi", answers_vi), ("it", answers_it)):
                answer_types[lang].update(answer_type_counts(lang_answers))

            aligned_record = {
                "example_id": example_id,
                "query_vi": query_vi,
                "query_it": query_it,
                "answers_vi": answers_vi,
                "answers_it": answers_it,
                "query_en": record.get("query"),
            }
            target.write(
                json.dumps(aligned_record, ensure_ascii=False) + "\n"
            )

    report = {
        "dataset": "MKQA: Multilingual Knowledge Questions & Answers",
        "source_url": DATA_URL,
        "dataset_card": "https://huggingface.co/datasets/apple/mkqa",
        "license": "CC BY-SA 3.0 (verify terms before redistribution)",
        "languages": LANGUAGES,
        "source_record_keys": sample_keys or [],
        "record_counts": dict(stats),
        "duplicate_example_ids_sample": duplicate_ids,
        "answer_type_counts_in_eligible_subset": {
            lang: dict(counts) for lang, counts in answer_types.items()
        },
        "outputs": {
            "bilingual_subset": str(SUBSET_FILE.relative_to(REPO_ROOT)),
            "audit_report": str(REPORT_FILE.relative_to(REPO_ROOT)),
        },
        "notes": [
            "The subset retains records with non-empty questions and non-empty answer lists in both vi and it.",
            "Answer objects and aliases are preserved as supplied by MKQA.",
            "A bilingual aligned subset is not itself a human-annotated LLM scoring dataset.",
            "Review answer-type balance and manually inspect translation alignment before final sampling.",
        ],
    }

    REPORT_FILE.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> int:
    print("=" * 68)
    print("AIS 2027 | Paper A - MKQA Vietnamese-Italian Dataset Audit")
    print("=" * 68)

    try:
        download_dataset()
        report = audit_dataset()
    except Exception as exc:
        print(f"\nERROR: {exc}", file=sys.stderr)
        return 1

    print("\nAUDIT SUMMARY")
    print("-" * 68)
    for key, value in report["record_counts"].items():
        print(f"{key.replace('_', ' ').title():48} {value}")

    print("\nAnswer types in eligible bilingual subset:")
    for lang, counts in report["answer_type_counts_in_eligible_subset"].items():
        print(f"  {LANGUAGES[lang]} ({lang}): {counts or 'No answer types found'}")

    print("\nOutput files:")
    print(f"  Bilingual subset: {SUBSET_FILE}")
    print(f"  Audit report:     {REPORT_FILE}")
    print("\nAudit completed. Review the report before using the subset in experiments.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
