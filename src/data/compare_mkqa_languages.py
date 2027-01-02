"""Compare Vietnamese and Italian question/answer structures in the MKQA subset.

Run from the repository root:
    python src/data/compare_mkqa_languages.py

This is a structural audit. It does not judge translation quality or answer correctness.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
INPUT_FILE = ROOT / "data" / "processed" / "mkqa_vi_it.jsonl"
OUTPUT_FILE = ROOT / "results" / "tables" / "mkqa_vi_it_comparison.json"


def answer_types(answers: Any) -> set[str]:
    if not isinstance(answers, list):
        return set()
    return {
        str(item.get("type", "missing_type"))
        for item in answers
        if isinstance(item, dict)
    }


def answer_object_keys(answers: Any) -> Counter:
    counts: Counter = Counter()
    if isinstance(answers, list):
        for item in answers:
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

    total = 0
    exact_same_question = 0
    different_question = 0
    empty_question = 0
    answer_type_pair_counts: Counter = Counter()
    type_mismatch_examples: list[dict[str, Any]] = []
    answer_length_counts = {"vi": Counter(), "it": Counter()}
    answer_key_counts = {"vi": Counter(), "it": Counter()}
    records_with_no_type = 0
    unanswerable_vi = 0
    unanswerable_it = 0
    unanswerable_both = 0
    samples: list[dict[str, Any]] = []

    with INPUT_FILE.open("r", encoding="utf-8") as file:
        for line in file:
            if not line.strip():
                continue
            record = json.loads(line)
            total += 1

            q_vi = record.get("query_vi")
            q_it = record.get("query_it")
            if not (isinstance(q_vi, str) and q_vi.strip()
                    and isinstance(q_it, str) and q_it.strip()):
                empty_question += 1
            elif q_vi.strip() == q_it.strip():
                exact_same_question += 1
            else:
                different_question += 1

            a_vi = record.get("answers_vi", [])
            a_it = record.get("answers_it", [])
            answer_length_counts["vi"][len(a_vi) if isinstance(a_vi, list) else -1] += 1
            answer_length_counts["it"][len(a_it) if isinstance(a_it, list) else -1] += 1
            answer_key_counts["vi"].update(answer_object_keys(a_vi))
            answer_key_counts["it"].update(answer_object_keys(a_it))

            types_vi = answer_types(a_vi)
            types_it = answer_types(a_it)
            if not types_vi or not types_it:
                records_with_no_type += 1

            pair_label = (
                " | ".join(sorted(types_vi)) or "<no type>",
                " | ".join(sorted(types_it)) or "<no type>",
            )
            answer_type_pair_counts[pair_label] += 1

            vi_unanswerable = "unanswerable" in types_vi
            it_unanswerable = "unanswerable" in types_it
            unanswerable_vi += int(vi_unanswerable)
            unanswerable_it += int(it_unanswerable)
            unanswerable_both += int(vi_unanswerable and it_unanswerable)

            if types_vi != types_it:
                if len(type_mismatch_examples) < 25:
                    type_mismatch_examples.append({
                        "example_id": record.get("example_id"),
                        "vi_types": sorted(types_vi),
                        "it_types": sorted(types_it),
                        "query_vi": q_vi,
                        "query_it": q_it,
                    })

            if len(samples) < 5:
                samples.append({
                    "example_id": record.get("example_id"),
                    "query_vi": q_vi,
                    "query_it": q_it,
                    "answers_vi": a_vi,
                    "answers_it": a_it,
                })

    report = {
        "total_records": total,
        "question_text": {
            "exactly_equal_after_strip": exact_same_question,
            "different_texts": different_question,
            "missing_or_empty": empty_question,
            "note": "Different text is expected for translated questions; this is not a translation-quality metric.",
        },
        "answer_list_length_distribution": {
            lang: {str(k): v for k, v in sorted(counts.items())}
            for lang, counts in answer_length_counts.items()
        },
        "answer_object_key_patterns": {
            lang: dict(counts) for lang, counts in answer_key_counts.items()
        },
        "record_level_answer_type_pairs": [
            {
                "vi_types": vi,
                "it_types": it,
                "record_count": count,
            }
            for (vi, it), count in answer_type_pair_counts.most_common()
        ],
        "records_with_no_answer_type_in_one_or_both_languages": records_with_no_type,
        "records_with_unanswerable_type": {
            "vi": unanswerable_vi,
            "it": unanswerable_it,
            "both": unanswerable_both,
        },
        "answer_type_mismatch_count": sum(
            count for (vi, it), count in answer_type_pair_counts.items() if vi != it
        ),
        "answer_type_mismatch_examples_first_25": type_mismatch_examples,
        "sample_records_first_5": samples,
        "interpretation_notes": [
            "Answer type comparison is performed at record level using the set of types present in each language's answer list.",
            "A type mismatch is a review flag, not automatically a dataset error.",
            "Question strings are not expected to be identical across Vietnamese and Italian.",
            "This report does not establish semantic equivalence or translation quality.",
        ],
    }

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print("=" * 68)
    print("MKQA | Vietnamese-Italian Structural Comparison")
    print("=" * 68)
    print(f"Total records: {total:,}")
    print("\nQuestion text:")
    print(f"  Exactly equal:       {exact_same_question:,}")
    print(f"  Different texts:     {different_question:,}")
    print(f"  Missing/empty:       {empty_question:,}")
    print("\nAnswer type comparison:")
    print(f"  Records with type mismatch: {report['answer_type_mismatch_count']:,}")
    print(f"  Records with no type:        {records_with_no_type:,}")
    print("\nUnanswerable records:")
    print(f"  Vietnamese: {unanswerable_vi:,}")
    print(f"  Italian:    {unanswerable_it:,}")
    print(f"  Both:       {unanswerable_both:,}")
    print("\nMost common record-level answer type pairs:")
    for item in report["record_level_answer_type_pairs"][:10]:
        print(
            f"  VI [{item['vi_types']}] / IT [{item['it_types']}]: "
            f"{item['record_count']:,}"
        )
    print(f"\nDetailed report saved to: {OUTPUT_FILE}")
    print("Review flagged examples manually; mismatches are not automatically errors.")


if __name__ == "__main__":
    main()
