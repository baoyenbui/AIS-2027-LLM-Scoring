"""Clean only high-confidence text-integrity defects from the VI-IT MKQA CSV.

Run from the repository root:
    python src/data/validate_mkqa_vi_it.py

The existing CSV is cleaned IN PLACE. Its filename and six-column schema remain
unchanged. No second CSV, backup, report, or other persistent file is created.

Only clear surface corruption is removed. Semantic translation/scope concerns
cannot be safely decided by regex and are retained for bilingual review.
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
import unicodedata
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CSV_FILE = ROOT / "data" / "processed" / "mkqa_vi_it_clean.csv"
EXPECTED_COLUMNS = [
    "example_id", "query_vi", "query_it",
    "answer_vi", "answer_it", "answer_type",
]

# Explicit high-confidence corruption patterns only.
PLACEHOLDER = re.compile(
    r"\b(?:translation missing|untranslated|not translated|"
    r"translation unavailable|insert translation|TBD)\b", re.I
)
EDITORIAL_TAIL = re.compile(
    r"(?:\s*[,;:—-]?\s*)\b(?:remains unchanged|left unchanged|"
    r"translation is unchanged)\b\s*[.!?]*$", re.I
)
HTML_ENTITY = re.compile(r"&(?:amp|quot|apos|lt|gt|nbsp);", re.I)
KNOWN_GIBBERISH = {
    "aasdfasd", "asdf", "asdfasdf", "qwerty", "lorem ipsum",
}
CORRUPTED_VI_UNIT = re.compile(r"ti[eê]ng\s+đ[oồ]ng\s+h[oồ]", re.I)


def normalize(value: object) -> str:
    value = unicodedata.normalize("NFKC", str(value)).casefold()
    return re.sub(r"\s+", " ", value).strip()


def reasons_for_row(row: pd.Series) -> list[str]:
    reasons: list[str] = []
    fields = {
        "query_vi": str(row["query_vi"]),
        "query_it": str(row["query_it"]),
        "answer_vi": str(row["answer_vi"]),
        "answer_it": str(row["answer_it"]),
    }

    for field, value in fields.items():
        if not value.strip():
            reasons.append(f"empty_{field}")
        if "\uFFFD" in value:
            reasons.append(f"replacement_character_{field}")
        if HTML_ENTITY.search(value):
            reasons.append(f"html_entity_{field}")
        if PLACEHOLDER.search(value):
            reasons.append(f"translation_placeholder_{field}")

    for field in ("query_vi", "query_it"):
        if normalize(fields[field]) in KNOWN_GIBBERISH:
            reasons.append(f"obvious_gibberish_{field}")

    for field in ("answer_vi", "answer_it"):
        if CORRUPTED_VI_UNIT.search(fields[field]):
            reasons.append(f"corrupted_vietnamese_unit_{field}")
        if EDITORIAL_TAIL.search(fields[field]):
            reasons.append(f"editorial_note_appended_{field}")

    return reasons


def atomic_write_csv(df: pd.DataFrame, path: Path) -> None:
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            suffix=".tmp",
            prefix=".mkqa_clean_",
            dir=path.parent,
            delete=False,
        ) as temp_file:
            temp_path = Path(temp_file.name)
            df.to_csv(temp_file, index=False)
            temp_file.flush()
            os.fsync(temp_file.fileno())
        os.replace(temp_path, path)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def main() -> int:
    if not CSV_FILE.exists():
        print(f"ERROR: CSV not found: {CSV_FILE}", file=sys.stderr)
        print("Run python src/data/prepare_mkqa_vi_it.py first.", file=sys.stderr)
        return 1

    df = pd.read_csv(CSV_FILE, dtype=str, keep_default_na=False)
    if list(df.columns) != EXPECTED_COLUMNS:
        print("ERROR: Unexpected CSV schema. No changes made.", file=sys.stderr)
        print(f"Expected: {EXPECTED_COLUMNS}", file=sys.stderr)
        print(f"Found:    {list(df.columns)}", file=sys.stderr)
        return 1

    before = len(df)
    reasons_by_index: dict[int, list[str]] = {}
    for idx, row in df.iterrows():
        reasons = reasons_for_row(row)
        if reasons:
            reasons_by_index[idx] = reasons

    # Duplicate IDs are structural duplicates: keep the first occurrence.
    duplicate_mask = df["example_id"].duplicated(keep="first")
    for idx in df.index[duplicate_mask]:
        reasons_by_index.setdefault(idx, []).append("duplicate_example_id")

    remove_indices = sorted(reasons_by_index)
    cleaned = df.drop(index=remove_indices).reset_index(drop=True)

    if cleaned.empty:
        print("ERROR: Cleaning would remove every row. No changes made.", file=sys.stderr)
        return 1

    # Do not silently change the source file if the screen unexpectedly
    # removes a large share of the dataset.
    removal_rate = len(remove_indices) / before if before else 0
    if removal_rate > 0.10:
        print(
            f"STOP: proposed removal rate {removal_rate:.2%} exceeds 10%. "
            "No changes made; inspect the rules first.",
            file=sys.stderr,
        )
        return 1

    atomic_write_csv(cleaned, CSV_FILE)

    reason_counts = Counter(
        reason for reasons in reasons_by_index.values() for reason in reasons
    )
    print("=" * 72)
    print("MKQA VI-IT | IN-PLACE CLEANING RESULT")
    print("=" * 72)
    print(f"Input records:       {before:,}")
    print(f"Removed records:     {len(remove_indices):,}")
    print(f"Retained records:    {len(cleaned):,}")
    print(f"Retention rate:      {len(cleaned) / before:.2%}")
    print("\nREMOVAL REASONS")
    if reason_counts:
        for reason, count in reason_counts.most_common():
            print(f"{reason:<42} {count:>6,}")
    else:
        print("No high-confidence text-integrity defects detected.")

    if remove_indices:
        print("\nREMOVED RECORDS")
        for idx in remove_indices:
            row = df.loc[idx]
            print(
                f"ID={row['example_id']} | "
                f"REASON={'; '.join(reasons_by_index[idx])}"
            )

    print("\nRETAINED ANSWER-TYPE DISTRIBUTION")
    for answer_type, count in cleaned["answer_type"].value_counts().sort_index().items():
        print(f"{answer_type:<22} {count:>6,} ({count / len(cleaned):6.2%})")

    print("\nPOST-CLEAN STRUCTURAL CHECKS")
    print(f"Unique IDs:          {cleaned['example_id'].nunique():,}")
    print(f"Duplicate IDs:       {cleaned['example_id'].duplicated().sum():,}")
    print(f"Empty VI questions:  {(cleaned['query_vi'].str.strip() == '').sum():,}")
    print(f"Empty IT questions:  {(cleaned['query_it'].str.strip() == '').sum():,}")
    print(f"Empty VI answers:    {(cleaned['answer_vi'].str.strip() == '').sum():,}")
    print(f"Empty IT answers:    {(cleaned['answer_it'].str.strip() == '').sum():,}")

    print("\nDECISION")
    print("Surface cleaning: DONE.")
    print("Semantic bilingual validation: NOT established by this script.")
    print("Potential scope/translation mismatches are retained, not guessed away.")
    print("CSV updated in place; no second dataset or report file was created.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
