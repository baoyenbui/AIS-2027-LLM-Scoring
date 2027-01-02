"""Run a terminal-only semantic-risk screening of the clean VI-IT MKQA CSV.

Run from the repository root:
    python src/data/validate_mkqa_vi_it.py

Reads:
    data/processed/mkqa_vi_it_clean.csv

This script does not edit the dataset and does not create output files.
Its checks are heuristic screening signals, not proof of translation errors.
Human review is required before excluding or correcting any record.
"""
from __future__ import annotations

import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
INPUT_FILE = ROOT / "data" / "processed" / "mkqa_vi_it_clean.csv"
EXPECTED_COLUMNS = [
    "example_id", "query_vi", "query_it",
    "answer_vi", "answer_it", "answer_type",
]
SAMPLE_PER_TYPE = 2
MAX_EXAMPLES_PER_FLAG = 5

# These are deliberately conservative indicators. They identify text worth
# reviewing; they must never be treated as automatic exclusion rules.
SUSPICIOUS_PATTERNS = {
    "replacement_character": re.compile(r"\uFFFD"),
    "html_entity": re.compile(r"&(?:amp|quot|apos|lt|gt|nbsp);", re.I),
    "translation_placeholder": re.compile(
        r"\b(?:translation missing|untranslated|todo|tbd|null|none)\b", re.I
    ),
    "mixed_language_unit": re.compile(r"ti[eê]ng\s+đ[oồ]ng\s+h[oồ]"),
}
VI_MARKERS = re.compile(
    r"\b(?:của|là|và|bao nhiêu|khi nào|ở đâu|ai|được|nào|có|không)\b", re.I
)
IT_MARKERS = re.compile(
    r"\b(?:quando|dove|chi|quale|quali|quanto|quanta|degli|della|delle|"
    r"sono|essere|stato|stata|che|il|lo|gli|una|uno)\b", re.I
)


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", str(text)).casefold()
    return re.sub(r"\s+", " ", text).strip()


def word_count(text: str) -> int:
    return len(re.findall(r"\w+", str(text), flags=re.UNICODE))


def add_flag(flags: dict[str, list[int]], name: str, index: int) -> None:
    flags.setdefault(name, []).append(index)


def inspect_dataset(df: pd.DataFrame) -> dict[str, list[int]]:
    flags: dict[str, list[int]] = {}
    for idx, row in df.iterrows():
        vi_q, it_q = str(row["query_vi"]), str(row["query_it"])
        vi_a, it_a = str(row["answer_vi"]), str(row["answer_it"])

        # Obvious text-integrity and likely copy/translation contamination.
        for field, value in (
            ("query_vi", vi_q), ("query_it", it_q),
            ("answer_vi", vi_a), ("answer_it", it_a),
        ):
            for label, pattern in SUSPICIOUS_PATTERNS.items():
                if pattern.search(value):
                    add_flag(flags, f"{label}:{field}", idx)

        if VI_MARKERS.search(it_q) or VI_MARKERS.search(it_a):
            add_flag(flags, "possible_vietnamese_in_italian", idx)
        if IT_MARKERS.search(vi_q) or IT_MARKERS.search(vi_a):
            add_flag(flags, "possible_italian_in_vietnamese", idx)

        vi_len, it_len = word_count(vi_q), word_count(it_q)
        if min(vi_len, it_len) > 0:
            ratio = max(vi_len, it_len) / min(vi_len, it_len)
            if ratio >= 3.0 and abs(vi_len - it_len) >= 8:
                add_flag(flags, "large_question_length_difference", idx)

        # A different flattened alias list is not necessarily an error.
        vi_answers = {normalize(x) for x in str(vi_a).split(" / ") if normalize(x)}
        it_answers = {normalize(x) for x in str(it_a).split(" / ") if normalize(x)}
        if len(vi_answers) != len(it_answers):
            add_flag(flags, "different_alias_count", idx)

        # Same literal answer in both languages can be valid (names, numbers,
        # yes/no in this source); this is reported for review, not flagged.

    return flags


def print_record(row: pd.Series) -> None:
    print(f"ID: {row['example_id']} | TYPE: {row['answer_type']}")
    print(f"  Q[VI]: {row['query_vi']}")
    print(f"  Q[IT]: {row['query_it']}")
    print(f"  A[VI]: {row['answer_vi']}")
    print(f"  A[IT]: {row['answer_it']}")


def main() -> int:
    if not INPUT_FILE.exists():
        print(f"ERROR: Dataset not found: {INPUT_FILE}", file=sys.stderr)
        print("Run python src/data/prepare_mkqa_vi_it.py first.", file=sys.stderr)
        return 1

    df = pd.read_csv(INPUT_FILE, dtype=str, keep_default_na=False)
    if list(df.columns) != EXPECTED_COLUMNS:
        print("ERROR: Unexpected CSV schema.", file=sys.stderr)
        print(f"Expected: {EXPECTED_COLUMNS}", file=sys.stderr)
        print(f"Found:    {list(df.columns)}", file=sys.stderr)
        return 1

    print("=" * 78)
    print("PHASE 2 | MKQA VI-IT SEMANTIC-RISK SCREENING")
    print("=" * 78)
    print(f"Dataset: {INPUT_FILE.relative_to(ROOT)}")
    print(f"Shape:   {len(df):,} records × {len(df.columns)} columns")
    print("\nANSWER-TYPE DISTRIBUTION")
    counts = df["answer_type"].value_counts()
    for kind, count in counts.items():
        print(f"{kind:<22} {count:>7,} ({count / len(df):6.2%})")

    flags = inspect_dataset(df)
    total_flagged_rows = len(set(i for rows in flags.values() for i in rows))
    print("\nHEURISTIC SCREENING SUMMARY")
    print(f"Records with >=1 screening signal: {total_flagged_rows:,} / {len(df):,}")
    print("Signals are review suggestions, NOT confirmed errors or exclusion decisions.")
    if not flags:
        print("No configured screening signals detected.")
    else:
        for name, indices in sorted(flags.items(), key=lambda item: (-len(item[1]), item[0])):
            print(f"{name:<48} {len(indices):>6,}")

    print("\nREVIEW EXAMPLES (up to 5 per signal)")
    if not flags:
        print("None.")
    for name, indices in sorted(flags.items(), key=lambda item: (-len(item[1]), item[0])):
        print(f"\n--- {name} | showing {min(len(indices), MAX_EXAMPLES_PER_FLAG)} of {len(indices)} ---")
        for idx in indices[:MAX_EXAMPLES_PER_FLAG]:
            print_record(df.loc[idx])

    print("\nSTRATIFIED EXAMPLES (2 per answer type)")
    sample = (
        df.groupby("answer_type", group_keys=False)
          .sample(n=min(SAMPLE_PER_TYPE, int(df["answer_type"].value_counts().min())),
                  random_state=42)
          .sort_values(["answer_type", "example_id"])
    )
    for _, row in sample.iterrows():
        print("\n" + "-" * 78)
        print_record(row)

    print("\nINTERPRETATION")
    print("- Heuristic flags do not establish that a translation or answer is wrong.")
    print("- Alias-count differences are not automatically errors.")
    print("- Identical VI/IT answers can be valid for names, numbers, and binary labels.")
    print("- This script does not call an LLM, modify the CSV, or create any files.")
    print("- Human bilingual review is required before changing dataset membership.")
    print("\nPHASE 2 SCREENING: COMPLETED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
