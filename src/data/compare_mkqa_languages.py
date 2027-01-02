"""Compare Vietnamese and Italian structures in the prepared MKQA CSV.

Run after:
    python src/data/audit_mkqa.py
    python src/data/compare_mkqa_languages.py

This is a structural audit, not a translation-quality or semantic-equivalence test.
"""
from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
INPUT_FILE = ROOT / "data" / "processed" / "mkqa_vi_it.csv"
OUTPUT_FILE = ROOT / "results" / "tables" / "mkqa_vi_it_comparison.json"


def parse_answers(value: str) -> list[Any]:
    parsed = json.loads(value)
    if not isinstance(parsed, list):
        raise ValueError("Answer cell must contain a JSON list.")
    return parsed


def answer_types(values: list[Any]) -> set[str]:
    return {
        str(item.get("type", "missing_type"))
        for item in values if isinstance(item, dict)
    }


def answer_keys(values: list[Any]) -> Counter:
    counts = Counter()
    for item in values:
        if isinstance(item, dict):
            counts[", ".join(sorted(item.keys()))] += 1
        else:
            counts["<non-dictionary answer>"] += 1
    return counts


def main() -> None:
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Cannot find {INPUT_FILE}. Run src/data/audit_mkqa.py first."
        )

    total = exact_same = different = empty = no_type = 0
    type_pairs: Counter = Counter()
    lengths = {"vi": Counter(), "it": Counter()}
    key_patterns = {"vi": Counter(), "it": Counter()}
    mismatch_examples: list[dict[str, Any]] = []
    unanswerable = {"vi": 0, "it": 0, "both": 0}

    with INPUT_FILE.open("r", encoding="utf-8-sig", newline="") as handle:
        for record in csv.DictReader(handle):
            total += 1
            q_vi, q_it = record["query_vi"], record["query_it"]
            if not q_vi.strip() or not q_it.strip():
                empty += 1
            elif q_vi.strip() == q_it.strip():
                exact_same += 1
            else:
                different += 1

            a_vi, a_it = parse_answers(record["answers_vi"]), parse_answers(record["answers_it"])
            lengths["vi"][len(a_vi)] += 1
            lengths["it"][len(a_it)] += 1
            key_patterns["vi"].update(answer_keys(a_vi))
            key_patterns["it"].update(answer_keys(a_it))
            types_vi, types_it = answer_types(a_vi), answer_types(a_it)
            if not types_vi or not types_it:
                no_type += 1
            type_pairs[(
                " | ".join(sorted(types_vi)) or "<no type>",
                " | ".join(sorted(types_it)) or "<no type>",
            )] += 1

            vi_un = "unanswerable" in types_vi
            it_un = "unanswerable" in types_it
            unanswerable["vi"] += int(vi_un)
            unanswerable["it"] += int(it_un)
            unanswerable["both"] += int(vi_un and it_un)
            if types_vi != types_it and len(mismatch_examples) < 25:
                mismatch_examples.append({
                    "example_id": record["example_id"],
                    "vi_types": sorted(types_vi),
                    "it_types": sorted(types_it),
                    "query_vi": q_vi,
                    "query_it": q_it,
                })

    mismatch_count = sum(
        count for (vi, it), count in type_pairs.items() if vi != it
    )
    report = {
        "total_records": total,
        "question_text": {
            "exactly_equal_after_strip": exact_same,
            "different_texts": different,
            "missing_or_empty": empty,
            "note": "Different language strings are expected and do not measure translation quality.",
        },
        "answer_list_length_distribution": {
            lang: {str(k): v for k, v in sorted(counts.items())}
            for lang, counts in lengths.items()
        },
        "answer_object_key_patterns": {
            lang: dict(counts) for lang, counts in key_patterns.items()
        },
        "record_level_answer_type_pairs": [
            {"vi_types": vi, "it_types": it, "record_count": count}
            for (vi, it), count in type_pairs.most_common()
        ],
        "records_with_no_answer_type": no_type,
        "records_with_unanswerable_type": unanswerable,
        "answer_type_mismatch_count": mismatch_count,
        "answer_type_mismatch_examples_first_25": mismatch_examples,
        "interpretation_notes": [
            "Answer-type mismatch is a review flag, not an automatic exclusion criterion.",
            "This report does not establish semantic equivalence or translation quality.",
        ],
    }
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"CSV records: {total:,}")
    print(f"Answer-type mismatches (retained): {mismatch_count:,}")
    print(f"Comparison report: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
