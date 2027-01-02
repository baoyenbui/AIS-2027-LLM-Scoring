"""Create a conservative, structurally clean MKQA Vietnamese-Italian subset.

Run from repository root:
    python src/data/clean_mkqa_vi_it.py

Inputs:
    data/processed/mkqa_vi_it.csv

Outputs:
    data/processed/mkqa_vi_it_clean.csv
    results/tables/mkqa_vi_it_clean_audit.json
    results/tables/mkqa_vi_it_excluded.csv

This is a deterministic structural cleaning step, not semantic validation.
It preserves all answer objects for retained records and never overwrites the
original bilingual CSV.
"""
from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
INPUT_FILE = ROOT / "data" / "processed" / "mkqa_vi_it.csv"
OUTPUT_FILE = ROOT / "data" / "processed" / "mkqa_vi_it_clean.csv"
AUDIT_FILE = ROOT / "results" / "tables" / "mkqa_vi_it_clean_audit.json"
EXCLUDED_FILE = ROOT / "results" / "tables" / "mkqa_vi_it_excluded.csv"

SOURCE_COLUMNS = ["example_id", "query_vi", "query_it", "answers_vi", "answers_it"]
CLEAN_COLUMNS = SOURCE_COLUMNS + ["answer_type"]
SUPPORTED_TYPES = {
    "binary", "date", "entity", "number", "number_with_unit", "short_phrase"
}
EXCLUDED_TYPES = {"long_answer", "unanswerable"}


def parse_answer_list(raw: str, example_id: str, lang: str) -> list[dict[str, Any]]:
    try:
        value = json.loads(raw)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid JSON in {lang} answers for {example_id}") from exc
    if not isinstance(value, list) or not value:
        raise ValueError(f"Expected non-empty answer list for {example_id}/{lang}")
    if any(not isinstance(item, dict) for item in value):
        raise ValueError(f"Non-dictionary answer object for {example_id}/{lang}")
    return value


def answer_type_set(items: list[dict[str, Any]]) -> set[str]:
    return {str(item.get("type", "")).strip() for item in items}


def readable_answer(item: dict[str, Any]) -> bool:
    # Entity answers may expose a QID plus a text label; the QID is checked
    # separately. For other supported types, retain common MKQA text/value fields.
    for key in ("text", "value", "date", "number"):
        value = item.get(key)
        if value is not None and str(value).strip():
            return True
    return False


def entity_ids(items: list[dict[str, Any]]) -> set[str]:
    ids = set()
    for item in items:
        for key in ("entity", "entity_id", "wikidata_id"):
            value = item.get(key)
            if value is not None and str(value).strip():
                ids.add(str(value).strip())
    return ids


def validate_record(row: dict[str, str]) -> tuple[bool, str, str | None]:
    eid = (row.get("example_id") or "").strip()
    if not eid:
        return False, "missing_example_id", None
    if not (row.get("query_vi") or "").strip():
        return False, "empty_vietnamese_question", None
    if not (row.get("query_it") or "").strip():
        return False, "empty_italian_question", None

    try:
        vi = parse_answer_list(row["answers_vi"], eid, "vi")
        it = parse_answer_list(row["answers_it"], eid, "it")
    except (KeyError, ValueError) as exc:
        return False, "invalid_answer_structure", None

    vi_types = answer_type_set(vi)
    it_types = answer_type_set(it)
    if len(vi_types) != 1 or len(it_types) != 1:
        return False, "mixed_answer_types_within_language", None
    if vi_types != it_types:
        return False, "vietnamese_italian_answer_type_mismatch", None

    kind = next(iter(vi_types))
    if kind in EXCLUDED_TYPES:
        return False, f"excluded_answer_type_{kind}", kind
    if kind not in SUPPORTED_TYPES:
        return False, "unsupported_or_missing_answer_type", kind

    if not all(readable_answer(item) for item in vi + it):
        return False, "missing_readable_answer_value", kind

    if kind == "entity":
        vi_ids = entity_ids(vi)
        it_ids = entity_ids(it)
        if not vi_ids or not it_ids:
            return False, "entity_answer_missing_qid", kind
        if not (vi_ids & it_ids):
            return False, "entity_qid_sets_do_not_overlap", kind

    return True, "retained", kind


def main() -> int:
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Missing {INPUT_FILE}. Run python src/data/audit_mkqa.py first."
        )

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    AUDIT_FILE.parent.mkdir(parents=True, exist_ok=True)

    retained: list[dict[str, str]] = []
    excluded: list[dict[str, str]] = []
    reasons: Counter[str] = Counter()
    retained_types: Counter[str] = Counter()
    total = 0
    seen_ids: set[str] = set()

    with INPUT_FILE.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        missing_columns = set(SOURCE_COLUMNS) - set(reader.fieldnames or [])
        if missing_columns:
            raise ValueError(f"Input CSV missing columns: {sorted(missing_columns)}")

        for row in reader:
            total += 1
            eid = (row.get("example_id") or "").strip()
            if eid in seen_ids:
                excluded.append({
                    "example_id": eid,
                    "exclusion_reason": "duplicate_example_id",
                    "query_vi": row.get("query_vi", ""),
                    "query_it": row.get("query_it", ""),
                })
                reasons["duplicate_example_id"] += 1
                continue
            seen_ids.add(eid)

            keep, reason, kind = validate_record(row)
            reasons[reason] += 1
            if keep:
                clean_row = {column: row[column] for column in SOURCE_COLUMNS}
                clean_row["answer_type"] = str(kind)
                retained.append(clean_row)
                retained_types[str(kind)] += 1
            else:
                excluded.append({
                    "example_id": eid,
                    "exclusion_reason": reason,
                    "query_vi": row.get("query_vi", ""),
                    "query_it": row.get("query_it", ""),
                })

    with OUTPUT_FILE.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=CLEAN_COLUMNS)
        writer.writeheader()
        writer.writerows(retained)

    with EXCLUDED_FILE.open("w", encoding="utf-8-sig", newline="") as output:
        fields = ["example_id", "exclusion_reason", "query_vi", "query_it"]
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        writer.writerows(excluded)

    # Read-back validation protects against malformed output serialization.
    with OUTPUT_FILE.open("r", encoding="utf-8-sig", newline="") as source:
        check = csv.DictReader(source)
        check_rows = list(check)
        if len(check_rows) != len(retained):
            raise RuntimeError("Clean CSV row-count validation failed.")
        for row in check_rows:
            vi = parse_answer_list(row["answers_vi"], row["example_id"], "vi")
            it = parse_answer_list(row["answers_it"], row["example_id"], "it")
            if answer_type_set(vi) != {row["answer_type"]}:
                raise RuntimeError(f"VI answer type validation failed: {row['example_id']}")
            if answer_type_set(it) != {row["answer_type"]}:
                raise RuntimeError(f"IT answer type validation failed: {row['example_id']}")

    report = {
        "dataset": "MKQA Vietnamese-Italian structurally clean subset",
        "input_file": str(INPUT_FILE.relative_to(ROOT)),
        "output_file": str(OUTPUT_FILE.relative_to(ROOT)),
        "excluded_file": str(EXCLUDED_FILE.relative_to(ROOT)),
        "total_input_records": total,
        "retained_records": len(retained),
        "excluded_records": len(excluded),
        "retention_rate": round(len(retained) / total, 6) if total else 0,
        "retained_by_answer_type": dict(retained_types),
        "exclusion_counts": dict(reasons),
        "cleaning_rules": [
            "Both language questions must be non-empty.",
            "Both answer lists must be valid non-empty JSON arrays of objects.",
            "Each language must contain exactly one answer type.",
            "Vietnamese and Italian answer types must match.",
            "Only binary, date, entity, number, number_with_unit and short_phrase are retained.",
            "long_answer and unanswerable are excluded from this factual short-answer subset.",
            "All answer objects must contain a readable value.",
            "Entity records must have QIDs in both languages with at least one shared QID.",
            "All answer objects and aliases are preserved; no first-answer-only truncation."
        ],
        "validation": {
            "clean_csv_readback_passed": True,
            "retained_rows_checked": len(check_rows),
            "answer_json_cells_valid": True,
            "answer_type_consistency_passed": True
        },
        "limitations": [
            "Structural consistency does not prove that Vietnamese and Italian questions are semantically equivalent.",
            "Matching answer types do not prove that reference answers are factually correct.",
            "Entity QID overlap is a useful alignment signal, not a complete semantic validation.",
            "The resulting file must be described as structurally clean, not fully human-validated."
        ]
    }
    AUDIT_FILE.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8"
    )

    print("=" * 72)
    print("MKQA VI-IT | CONSERVATIVE CLEAN DATASET")
    print("=" * 72)
    print(f"Input records:       {total:,}")
    print(f"Retained records:    {len(retained):,}")
    print(f"Excluded records:    {len(excluded):,}")
    print(f"Retention rate:      {report['retention_rate']:.2%}")
    print("\nRETAINED BY ANSWER TYPE")
    for kind, count in retained_types.most_common():
        print(f"{kind:<22} {count:>8,}")
    print("\nEXCLUSION REASONS")
    for reason, count in reasons.most_common():
        print(f"{reason:<42} {count:>8,}")
    print("\nClean dataset:", OUTPUT_FILE)
    print("Audit report: ", AUDIT_FILE)
    print("Excluded log: ", EXCLUDED_FILE)
    print("\nSTRUCTURAL CLEANING ONLY — SEMANTIC VALIDATION STILL REQUIRED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
