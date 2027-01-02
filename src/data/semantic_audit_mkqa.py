"""Heuristic semantic-risk screening for the MKQA Vietnamese-Italian subset.

Run from the repository root:
    python src/data/semantic_audit_mkqa.py

Outputs:
    results/tables/mkqa_vi_it_semantic_review.csv
    results/tables/mkqa_vi_it_semantic_audit.json

IMPORTANT:
- This script does NOT decide whether translations or answers are equivalent.
- It does NOT remove or modify source records.
- It creates a prioritized manual-review queue using observable signals only.
"""
from __future__ import annotations

import csv
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
INPUT_FILE = ROOT / "data" / "processed" / "mkqa_vi_it_clean.csv"
OUTPUT_CSV = ROOT / "results" / "tables" / "mkqa_vi_it_semantic_review.csv"
OUTPUT_JSON = ROOT / "results" / "tables" / "mkqa_vi_it_semantic_audit.json"


def parse_answers(value: str, example_id: str, lang: str) -> list[Any]:
    try:
        parsed = json.loads(value)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid {lang} answer JSON for {example_id}") from exc
    if not isinstance(parsed, list):
        raise ValueError(f"{lang} answers are not a list for {example_id}")
    return parsed


def norm(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).casefold().strip()
    return re.sub(r"\s+", " ", text)


def answer_fields(items: list[Any]) -> dict[str, Any]:
    types, texts, aliases, entity_ids = set(), [], [], set()
    unanswerable = False
    malformed = 0
    for item in items:
        if not isinstance(item, dict):
            malformed += 1
            continue
        kind = str(item.get("type", "missing_type"))
        types.add(kind)
        unanswerable = unanswerable or kind == "unanswerable"
        for key in ("text", "value", "date", "number"):
            value = item.get(key)
            if isinstance(value, (str, int, float)) and str(value).strip():
                texts.append(str(value).strip())
        for key in ("aliases", "alias"):
            value = item.get(key)
            if isinstance(value, list):
                aliases.extend(str(x).strip() for x in value if str(x).strip())
            elif isinstance(value, str) and value.strip():
                aliases.append(value.strip())
        for key in ("entity", "entity_id", "wikidata_id"):
            value = item.get(key)
            if value not in (None, ""):
                entity_ids.add(str(value).strip())
    # Preserve order while removing exact duplicates.
    texts = list(dict.fromkeys(texts))
    aliases = list(dict.fromkeys(aliases))
    return {
        "types": types, "texts": texts, "aliases": aliases,
        "entity_ids": entity_ids, "unanswerable": unanswerable,
        "malformed": malformed,
    }


def main() -> None:
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Missing {INPUT_FILE}. Run audit_mkqa.py and clean_mkqa_vi_it.py first."
        )

    review_rows: list[dict[str, Any]] = []
    flag_counts: Counter[str] = Counter()
    total = 0
    with INPUT_FILE.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"example_id", "query_vi", "query_it", "answers_vi", "answers_it"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"CSV missing columns: {sorted(missing)}")

        for record in reader:
            total += 1
            eid = (record.get("example_id") or "").strip()
            qvi, qit = record.get("query_vi", ""), record.get("query_it", "")
            avi = answer_fields(parse_answers(record["answers_vi"], eid, "vi"))
            ait = answer_fields(parse_answers(record["answers_it"], eid, "it"))
            flags: list[str] = []

            if avi["types"] != ait["types"]:
                flags.append("answer_type_set_mismatch")
            if avi["unanswerable"] != ait["unanswerable"]:
                flags.append("unanswerable_status_mismatch")
            if avi["malformed"] or ait["malformed"]:
                flags.append("non_dictionary_answer_object")
            # Unanswerable objects are valid labels and normally have no text.
            # Only flag missing text when a language contains an answerable type.
            vi_requires_text = any(t != "unanswerable" for t in avi["types"])
            it_requires_text = any(t != "unanswerable" for t in ait["types"])
            if (vi_requires_text and not avi["texts"]) or (it_requires_text and not ait["texts"]):
                flags.append("missing_readable_answer_text")

            # Entity identifiers are strong alignment evidence when present.
            if avi["entity_ids"] and ait["entity_ids"] and not (avi["entity_ids"] & ait["entity_ids"]):
                flags.append("entity_id_sets_do_not_overlap")

            # Exact shared strings are weak positive evidence only; lack of overlap
            # is expected across languages and is not treated as proof of mismatch.
            vi_values = {norm(x) for x in avi["texts"] + avi["aliases"] if norm(x)}
            it_values = {norm(x) for x in ait["texts"] + ait["aliases"] if norm(x)}
            shared_values = sorted(vi_values & it_values)

            # A large question-length ratio can identify candidates for review,
            # but cannot diagnose translation quality by itself.
            vi_len, it_len = len(norm(qvi)), len(norm(qit))
            length_ratio = round(max(vi_len, it_len) / max(1, min(vi_len, it_len)), 3)
            if min(vi_len, it_len) == 0:
                flags.append("empty_question")
            elif length_ratio >= 3.0 and max(vi_len, it_len) >= 45:
                flags.append("large_question_length_ratio")

            if flags:
                priority = (
                    "high" if any(f in flags for f in (
                        "unanswerable_status_mismatch", "entity_id_sets_do_not_overlap",
                        "non_dictionary_answer_object", "missing_readable_answer_text"
                    )) else "medium"
                )
                review_rows.append({
                    "example_id": eid,
                    "priority": priority,
                    "flags": ";".join(flags),
                    "query_vi": qvi,
                    "query_it": qit,
                    "vi_types": "|".join(sorted(avi["types"])),
                    "it_types": "|".join(sorted(ait["types"])),
                    "vi_answer_texts": json.dumps(avi["texts"], ensure_ascii=False),
                    "it_answer_texts": json.dumps(ait["texts"], ensure_ascii=False),
                    "vi_aliases": json.dumps(avi["aliases"], ensure_ascii=False),
                    "it_aliases": json.dumps(ait["aliases"], ensure_ascii=False),
                    "vi_entity_ids": "|".join(sorted(avi["entity_ids"])),
                    "it_entity_ids": "|".join(sorted(ait["entity_ids"])),
                    "shared_exact_answer_strings": json.dumps(shared_values, ensure_ascii=False),
                    "question_length_ratio": length_ratio,
                })
                flag_counts.update(flags)

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "example_id", "priority", "flags", "query_vi", "query_it",
        "vi_types", "it_types", "vi_answer_texts", "it_answer_texts",
        "vi_aliases", "it_aliases", "vi_entity_ids", "it_entity_ids",
        "shared_exact_answer_strings", "question_length_ratio",
    ]
    with OUTPUT_CSV.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(review_rows)

    summary = {
        "input_file": str(INPUT_FILE.relative_to(ROOT)),
        "scope": "structurally clean subset; heuristic flags only",
        "total_records": total,
        "records_flagged_for_manual_review": len(review_rows),
        "high_priority_records": sum(r["priority"] == "high" for r in review_rows),
        "medium_priority_records": sum(r["priority"] == "medium" for r in review_rows),
        "flag_counts": dict(flag_counts),
        "outputs": [str(OUTPUT_CSV), str(OUTPUT_JSON)],
        "limitations": [
            "Flags are heuristic screening signals, not semantic error labels.",
            "Different Vietnamese and Italian strings are expected; no cross-language string overlap is not evidence of mismatch.",
            "Question length ratio is only a weak review signal.",
            "Entity ID disagreement is a strong warning but still requires checking the underlying answer schema.",
            "No records are removed or changed."
        ]
    }
    OUTPUT_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("=" * 76)
    print("MKQA VI-IT | HEURISTIC SEMANTIC-RISK SCREEN")
    print("=" * 76)
    print(f"Input records:                     {total:,}")
    print(f"Flagged for manual review:         {len(review_rows):,}")
    print(f"High-priority review candidates:   {summary['high_priority_records']:,}")
    print(f"Medium-priority review candidates: {summary['medium_priority_records']:,}")
    print("\nFLAG COUNTS")
    for flag, count in flag_counts.most_common():
        print(f"{flag:<38} {count:>8,}")
    print("\nCSV review queue:", OUTPUT_CSV)
    print("JSON summary:    ", OUTPUT_JSON)
    print("\nWARNING: These are review candidates, not confirmed bad records.")
    print("SOURCE CSV UNCHANGED | NO FILTERING APPLIED")


if __name__ == "__main__":
    main()
