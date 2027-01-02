"""Read-only diagnostic of the prepared MKQA Vietnamese-Italian CSV.

Run from the repository root:
    python src/data/preprocess_mkqa.py

This script does not modify or filter the source CSV. It prints dataset
statistics and concrete examples to the terminal.
"""
from __future__ import annotations

import csv
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
INPUT_FILE = ROOT / "data" / "processed" / "mkqa_vi_it.csv"

EXPECTED_COLUMNS = {
    "example_id", "query_vi", "query_it", "answers_vi", "answers_it"
}
SPECIAL_TYPES = {"unanswerable", "long_answer"}


def parse_answer_cell(value: str, *, example_id: str, language: str) -> list[Any]:
    try:
        parsed = json.loads(value)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValueError(
            f"Invalid JSON in {language} answers for example_id={example_id}"
        ) from exc

    if not isinstance(parsed, list):
        raise ValueError(
            f"Expected a JSON list in {language} answers for example_id={example_id}"
        )
    return parsed


def answer_types(answers: list[Any]) -> set[str]:
    result = set()
    for answer in answers:
        if isinstance(answer, dict):
            result.add(str(answer.get("type", "missing_type")))
        else:
            result.add("non_object_answer")
    return result


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFKC", value or "")
    value = value.casefold().strip()
    return re.sub(r"\s+", " ", value)


def compact_answer(answer: Any) -> str:
    """Return a readable representation without assuming a fixed answer schema."""
    if not isinstance(answer, dict):
        return str(answer)

    preferred_keys = ("text", "value", "entity", "date", "number")
    parts = []
    for key in preferred_keys:
        value = answer.get(key)
        if value not in (None, "", [], {}):
            parts.append(f"{key}={value!r}")

    if not parts:
        parts.append(json.dumps(answer, ensure_ascii=False, sort_keys=True))
    return "; ".join(parts)


def format_types(values: set[str]) -> str:
    return ", ".join(sorted(values)) if values else "<none>"


def print_example(title: str, row: dict[str, Any]) -> None:
    print("\n" + "-" * 76)
    print(title)
    print(f"example_id: {row['example_id']}")
    print(f"VI question: {row['query_vi']}")
    print(f"IT question: {row['query_it']}")
    print(f"VI answer types: {format_types(row['_types_vi'])}")
    print(f"IT answer types: {format_types(row['_types_it'])}")
    print("VI raw answers:")
    print(json.dumps(row['_answers_vi'], ensure_ascii=False, indent=2))
    print("IT raw answers:")
    print(json.dumps(row['_answers_it'], ensure_ascii=False, indent=2))


def main() -> None:
    print("=" * 76)
    print("MKQA VI-IT | READ-ONLY DATASET DIAGNOSTIC")
    print("=" * 76)
    print(f"Input: {INPUT_FILE}")

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Dataset not found: {INPUT_FILE}. "
            "Run python src/data/audit_mkqa.py first."
        )

    rows: list[dict[str, Any]] = []
    type_counts = {"vi": Counter(), "it": Counter()}
    type_pair_counts: Counter = Counter()
    answer_count_dist = {"vi": Counter(), "it": Counter()}
    duplicate_questions = {"vi": defaultdict(list), "it": defaultdict(list)}
    duplicate_ids = Counter()
    missing = Counter()
    mismatch_examples: list[dict[str, Any]] = []
    special_examples: list[dict[str, Any]] = []
    multi_answer_count = {"vi": 0, "it": 0}
    invalid_answer_objects = Counter()

    with INPUT_FILE.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = set(reader.fieldnames or [])
        missing_columns = EXPECTED_COLUMNS - columns
        if missing_columns:
            raise ValueError(f"CSV is missing columns: {sorted(missing_columns)}")

        for line_number, record in enumerate(reader, start=2):
            example_id = (record.get("example_id") or "").strip()
            if not example_id:
                missing["example_id"] += 1

            query_vi = record.get("query_vi") or ""
            query_it = record.get("query_it") or ""
            if not query_vi.strip():
                missing["query_vi"] += 1
            if not query_it.strip():
                missing["query_it"] += 1

            answers_vi = parse_answer_cell(
                record.get("answers_vi", ""),
                example_id=example_id or f"CSV line {line_number}",
                language="vi",
            )
            answers_it = parse_answer_cell(
                record.get("answers_it", ""),
                example_id=example_id or f"CSV line {line_number}",
                language="it",
            )

            types_vi = answer_types(answers_vi)
            types_it = answer_types(answers_it)
            type_counts["vi"].update(
                answer.get("type", "missing_type")
                if isinstance(answer, dict) else "non_object_answer"
                for answer in answers_vi
            )
            type_counts["it"].update(
                answer.get("type", "missing_type")
                if isinstance(answer, dict) else "non_object_answer"
                for answer in answers_it
            )

            answer_count_dist["vi"][len(answers_vi)] += 1
            answer_count_dist["it"][len(answers_it)] += 1
            multi_answer_count["vi"] += int(len(answers_vi) > 1)
            multi_answer_count["it"] += int(len(answers_it) > 1)

            for lang, answers in (("vi", answers_vi), ("it", answers_it)):
                for answer in answers:
                    if not isinstance(answer, dict):
                        invalid_answer_objects[lang] += 1
                    elif not answer.get("type"):
                        invalid_answer_objects[f"{lang}_missing_type"] += 1

            type_pair = (tuple(sorted(types_vi)), tuple(sorted(types_it)))
            type_pair_counts[type_pair] += 1

            row = {
                "example_id": example_id,
                "query_vi": query_vi,
                "query_it": query_it,
                "_answers_vi": answers_vi,
                "_answers_it": answers_it,
                "_types_vi": types_vi,
                "_types_it": types_it,
            }
            rows.append(row)

            for lang, query in (("vi", query_vi), ("it", query_it)):
                normalized = normalize_text(query)
                if normalized:
                    duplicate_questions[lang][normalized].append(example_id)

            if types_vi != types_it and len(mismatch_examples) < 10:
                mismatch_examples.append(row)

            if (types_vi | types_it) & SPECIAL_TYPES and len(special_examples) < 10:
                special_examples.append(row)

    total = len(rows)
    duplicate_groups = {
        lang: [ids for ids in groups.values() if len(ids) > 1]
        for lang, groups in duplicate_questions.items()
    }
    duplicate_rows = {
        lang: sum(len(ids) for ids in groups)
        for lang, groups in duplicate_groups.items()
    }

    print("\n[1] DATASET OVERVIEW")
    print(f"Records:                         {total:,}")
    print(f"Unique non-empty example IDs:    {len({r['example_id'] for r in rows if r['example_id']}):,}")
    print(f"Missing fields:                  {dict(missing) if missing else 'None'}")
    print(f"Duplicate example_id rows:       {sum(v - 1 for v in duplicate_ids.values() if v > 1):,}")

    print("\n[2] ANSWER TYPE COUNTS (answer objects, not records)")
    print(f"{'Type':<22}{'Vietnamese':>15}{'Italian':>15}")
    for answer_type in sorted(set(type_counts["vi"]) | set(type_counts["it"])):
        print(
            f"{answer_type:<22}"
            f"{type_counts['vi'][answer_type]:>15,}"
            f"{type_counts['it'][answer_type]:>15,}"
        )

    print("\n[3] RECORD-LEVEL ANSWER TYPE COMPARISON")
    mismatch_total = sum(
        count for (vi_types, it_types), count in type_pair_counts.items()
        if vi_types != it_types
    )
    print(f"Records with different VI/IT type sets: {mismatch_total:,}")
    print(f"Mismatch rate: {mismatch_total / total * 100:.2f}%" if total else "Mismatch rate: N/A")
    print("Most common VI/IT type-set pairs:")
    for (vi_types, it_types), count in type_pair_counts.most_common(10):
        print(f"  VI [{', '.join(vi_types)}] | IT [{', '.join(it_types)}]: {count:,}")

    print("\n[4] SPECIAL TYPES")
    for special_type in sorted(SPECIAL_TYPES):
        vi_records = sum(special_type in r["_types_vi"] for r in rows)
        it_records = sum(special_type in r["_types_it"] for r in rows)
        either_records = sum(
            special_type in (r["_types_vi"] | r["_types_it"]) for r in rows
        )
        print(
            f"{special_type:<16} VI records={vi_records:>6,} | "
            f"IT records={it_records:>6,} | either={either_records:>6,}"
        )

    print("\n[5] ANSWER LIST LENGTH")
    for lang in ("vi", "it"):
        distribution = ", ".join(
            f"{count} answer(s): {records:,} records"
            for count, records in sorted(answer_count_dist[lang].items())
        )
        print(f"{lang.upper()}: {distribution or 'No records'}")
        print(f"Records with multiple answer objects ({lang.upper()}): {multi_answer_count[lang]:,}")

    print("\n[6] DUPLICATE QUESTION TEXT (normalized within each language)")
    for lang in ("vi", "it"):
        print(
            f"{lang.upper()}: {len(duplicate_groups[lang]):,} duplicate groups; "
            f"{duplicate_rows[lang]:,} rows involved"
        )
    print("Note: repeated question wording does not by itself prove duplicate QA content.")

    print("\n[7] STRUCTURAL WARNINGS")
    print(f"Non-dictionary answer objects: {dict(invalid_answer_objects) if invalid_answer_objects else 'None'}")
    print("No rows are removed. Type mismatch is a review flag, not proof of bad translation.")

    if mismatch_examples:
        print_example(
            "[8] REAL DATA EXAMPLE: VI/IT ANSWER-TYPE MISMATCH",
            mismatch_examples[0],
        )
    elif special_examples:
        print_example(
            "[8] REAL DATA EXAMPLE: SPECIAL ANSWER TYPE",
            special_examples[0],
        )
    else:
        print("\n[8] No mismatch/special-type example was found by these checks.")

    print("\n[9] INTERPRETATION FOR THE RESEARCH")
    print("- MKQA supplies bilingual questions and reference answer objects.")
    print("- It does not supply the controlled correct/incorrect candidate pairs needed by this study.")
    print("- Answer-type mismatch needs manual review before a pair is used as bilingual ground truth.")
    print("- This script cannot verify translation quality or semantic equivalence.")
    print("- Do not estimate the final experimental sample by subtracting overlapping warning counts.")

    print("\n" + "=" * 76)
    print("DIAGNOSTIC COMPLETED | SOURCE CSV UNCHANGED | NO FILTERING APPLIED")
    print("=" * 76)


if __name__ == "__main__":
    main()
