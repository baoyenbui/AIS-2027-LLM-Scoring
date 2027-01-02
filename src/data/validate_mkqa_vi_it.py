"""Conservative, terminal-only quality gate for the Vietnamese-Italian MKQA input.

Run from the repository root:
    python src/data/validate_mkqa_vi_it.py

Reads data/processed/mkqa_vi_it_clean.csv.
Does not edit the CSV, call an LLM, or create any files.

This is a high-precision text-integrity screen, not semantic translation
validation. A bilingual reviewer must decide whether a flagged item is usable.
"""
from __future__ import annotations

import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
INPUT_FILE = ROOT / "data" / "processed" / "mkqa_vi_it_clean.csv"
EXPECTED_COLUMNS = [
    "example_id", "query_vi", "query_it",
    "answer_vi", "answer_it", "answer_type",
]
MAX_EXAMPLES_PER_CATEGORY = 8
SAMPLE_PER_TYPE = 2

# Only high-confidence surface anomalies are flagged. Generic words such as
# "none", "todo", "il", and "chi" are intentionally excluded: they occur in
# legitimate titles and ordinary language.
TEXT_INTEGRITY_PATTERNS = {
    "replacement_character": re.compile(r"\uFFFD"),
    "html_entity": re.compile(r"&(?:amp|quot|apos|lt|gt|nbsp);", re.I),
    "translation_or_template_note": re.compile(
        r"\b(?:translation missing|untranslated|not translated|"
        r"translation unavailable|insert translation|TBD)\b", re.I
    ),
    "editorial_meta_text": re.compile(
        r"\b(?:remains unchanged|left unchanged|translation is unchanged)\b", re.I
    ),
    "obvious_vietnamese_unit_corruption": re.compile(
        r"ti[eê]ng\s+đ[oồ]ng\s+h[oồ]", re.I
    ),
}

# A deliberately narrow list of obvious malformed query strings. These are
# candidates for review, not automatic exclusions.
KNOWN_GIBBERISH = {
    "aasdfasd",
    "asdf",
    "asdfasdf",
    "qwerty",
    "lorem ipsum",
}


def norm(value: object) -> str:
    text = unicodedata.normalize("NFKC", str(value)).casefold()
    return re.sub(r"\s+", " ", text).strip()


def add(flags: dict[str, list[int]], label: str, idx: int) -> None:
    flags[label].append(idx)


def inspect(df: pd.DataFrame) -> dict[str, list[int]]:
    flags: dict[str, list[int]] = defaultdict(list)

    for idx, row in df.iterrows():
        fields = {
            "query_vi": row["query_vi"],
            "query_it": row["query_it"],
            "answer_vi": row["answer_vi"],
            "answer_it": row["answer_it"],
        }

        for field, raw_value in fields.items():
            value = str(raw_value)
            cleaned = norm(value)

            for label, pattern in TEXT_INTEGRITY_PATTERNS.items():
                if pattern.search(value):
                    add(flags, f"{label}:{field}", idx)

            if field.startswith("query_"):
                if cleaned in KNOWN_GIBBERISH:
                    add(flags, f"malformed_query:{field}", idx)
                # Catch near-empty questions without treating short factual
                # answers (e.g. "Rome", "yes", "1875") as malformed.
                tokens = re.findall(r"[\wÀ-ỹ]+", cleaned, flags=re.UNICODE)
                if len(tokens) < 2:
                    add(flags, f"very_short_query:{field}", idx)

        # Large length imbalance is only a weak review cue. It is kept
        # separate from text-integrity anomalies and never means exclusion.
        vi_words = re.findall(r"\w+", str(row["query_vi"]), flags=re.UNICODE)
        it_words = re.findall(r"\w+", str(row["query_it"]), flags=re.UNICODE)
        if min(len(vi_words), len(it_words)) > 0:
            ratio = max(len(vi_words), len(it_words)) / min(len(vi_words), len(it_words))
            if ratio >= 3.0 and abs(len(vi_words) - len(it_words)) >= 8:
                add(flags, "query_length_imbalance_review_only", idx)

    return dict(flags)


def show_record(row: pd.Series) -> None:
    print(f"ID: {row['example_id']} | TYPE: {row['answer_type']}")
    print(f"  VI Q: {row['query_vi']}")
    print(f"  IT Q: {row['query_it']}")
    print(f"  VI A: {row['answer_vi']}")
    print(f"  IT A: {row['answer_it']}")


def main() -> int:
    if not INPUT_FILE.exists():
        print(f"ERROR: Dataset not found: {INPUT_FILE}", file=sys.stderr)
        print("Run python src/data/prepare_mkqa_vi_it.py first.", file=sys.stderr)
        return 1

    df = pd.read_csv(INPUT_FILE, dtype=str, keep_default_na=False)
    if list(df.columns) != EXPECTED_COLUMNS:
        print("ERROR: CSV schema does not match the expected six-column input.", file=sys.stderr)
        print(f"Expected: {EXPECTED_COLUMNS}", file=sys.stderr)
        print(f"Found:    {list(df.columns)}", file=sys.stderr)
        return 1
    if df.empty:
        print("ERROR: Dataset is empty.", file=sys.stderr)
        return 1

    print("=" * 76)
    print("MKQA VI-IT | FINAL INPUT QUALITY SCREEN")
    print("=" * 76)
    print(f"Records: {len(df):,}")
    print(f"Columns: {len(df.columns)} (schema verified)")
    print(f"Unique IDs: {df['example_id'].nunique():,}")
    print(f"Duplicate IDs: {df['example_id'].duplicated().sum():,}")
    print("\nANSWER-TYPE DISTRIBUTION")
    for kind, count in df["answer_type"].value_counts().sort_index().items():
        print(f"{kind:<22} {count:>6,} ({count / len(df):6.2%})")

    flags = inspect(df)
    flagged_indices = sorted({idx for indices in flags.values() for idx in indices})
    integrity_labels = [name for name in flags if not name.startswith("query_length_imbalance")]
    integrity_indices = sorted({idx for name in integrity_labels for idx in flags[name]})
    weak_indices = sorted(set(flags.get("query_length_imbalance_review_only", [])))

    print("\nQUALITY SCREEN")
    print(f"Records with any surface-level signal: {len(flagged_indices):,} ({len(flagged_indices) / len(df):.2%})")
    print(f"Records with text-integrity signals:   {len(integrity_indices):,} ({len(integrity_indices) / len(df):.2%})")
    print(f"Records with length-imbalance cue only: {len(set(weak_indices) - set(integrity_indices)):,}")
    print("Counts overlap. Signals are not confirmed translation errors.")
    if flags:
        for label, indices in sorted(flags.items(), key=lambda item: (-len(item[1]), item[0])):
            print(f"  {label:<48} {len(indices):>5,}")
    else:
        print("  No configured surface-level signals detected.")

    print("\nRECORDS REQUIRING HUMAN REVIEW")
    if not flagged_indices:
        print("No records flagged by this conservative screen.")
    else:
        shown = set()
        for label, indices in sorted(flags.items(), key=lambda item: (-len(item[1]), item[0])):
            remaining = [idx for idx in indices if idx not in shown]
            if not remaining:
                continue
            print(f"\n[{label}]")
            for idx in remaining[:MAX_EXAMPLES_PER_CATEGORY]:
                show_record(df.loc[idx])
                shown.add(idx)

    print("\nSMALL STRATIFIED SPOT-CHECK (2 records per answer type)")
    for _, row in (
        df.groupby("answer_type", group_keys=False)
          .sample(n=min(SAMPLE_PER_TYPE, int(df["answer_type"].value_counts().min())),
                  random_state=2027)
          .sort_values(["answer_type", "example_id"])
          .iterrows()
    ):
        print()
        show_record(row)

    print("\nINPUT DECISION")
    print("KEEP AS SOURCE POOL: YES.")
    print("APPROVE ALL ROWS AS FINAL EXPERIMENTAL INPUT: NOT YET.")
    print("Reason: automated checks cannot establish VI-IT semantic equivalence.")
    print("Before benchmark construction, bilingual reviewers must verify the")
    print("question meaning, answer meaning, answer scope, and answer-type fit.")
    print("Do not delete records based on alias-count differences or these flags.")
    print("This script does not modify the CSV or create additional files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
