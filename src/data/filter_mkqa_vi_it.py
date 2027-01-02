#!/usr/bin/env python3
"""Create a structurally consistent MKQA Vietnamese-Italian subset.

This script removes records flagged by compare_mkqa_languages.py for having
different answer-type sets between Vietnamese and Italian. It does not verify
semantic equivalence or translation quality.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INPUT_PATH = ROOT / "data" / "processed" / "mkqa_vi_it.jsonl"
COMPARISON_PATH = ROOT / "results" / "tables" / "mkqa_vi_it_comparison.json"
OUTPUT_PATH = ROOT / "data" / "processed" / "mkqa_vi_it_filtered.jsonl"
REPORT_PATH = ROOT / "results" / "tables" / "mkqa_vi_it_filter_report.json"


def main() -> None:
    for path in (INPUT_PATH, COMPARISON_PATH):
        if not path.exists():
            raise FileNotFoundError(
                f"Required file not found: {path}\n"
                "Run audit_mkqa.py and compare_mkqa_languages.py first."
            )

    comparison = json.loads(COMPARISON_PATH.read_text(encoding="utf-8"))
    flagged_examples = comparison.get("answer_type_mismatch_examples_first_25", [])
    flagged_ids = {str(item["example_id"]) for item in flagged_examples}

    records = []
    with INPUT_PATH.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                records.append(json.loads(line))

    kept = [r for r in records if str(r.get("example_id")) not in flagged_ids]
    removed = [r for r in records if str(r.get("example_id")) in flagged_ids]

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8") as handle:
        for record in kept:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    report = {
        "input_records": len(records),
        "removed_records": len(removed),
        "retained_records": len(kept),
        "removed_example_ids": sorted(flagged_ids),
        "filter_criterion": (
            "Remove records whose Vietnamese and Italian answer-type sets "
            "differ in the structural comparison report."
        ),
        "limitations": [
            "This is a structural filter only.",
            "Matching answer types do not establish semantic equivalence.",
            "The retained dataset still requires semantic alignment checks "
            "before being used as ground truth for scoring experiments."
        ],
        "output_file": str(OUTPUT_PATH.relative_to(ROOT)),
    }
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print("MKQA Vietnamese-Italian filtering completed")
    print(f"Input records:    {len(records):,}")
    print(f"Removed records:  {len(removed):,}")
    print(f"Retained records: {len(kept):,}")
    print(f"Dataset: {OUTPUT_PATH}")
    print(f"Report:  {REPORT_PATH}")


if __name__ == "__main__":
    main()
