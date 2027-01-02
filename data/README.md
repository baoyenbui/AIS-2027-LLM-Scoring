# Dataset documentation

## Current candidate: MKQA Vietnamese-Italian subset

Source: [Apple MKQA repository](https://github.com/apple-aiml-research/ml-mkqa)  
Dataset card: [MKQA on Hugging Face](https://huggingface.co/datasets/apple/mkqa)

The preparation script extracts the Vietnamese (`vi`) and Italian (`it`) question and answer fields and writes one CSV row per original `example_id`.

## Generate the team working CSV

From the repository root:

```bash
python src/data/audit_mkqa.py
```

Main output:

`data/processed/mkqa_vi_it.csv`

Columns:

| Column | Description |
|---|---|
| `example_id` | Original MKQA question identifier |
| `query_vi` | Vietnamese question |
| `query_it` | Italian question |
| `answers_vi` | Vietnamese reference-answer list, serialized as a JSON string |
| `answers_it` | Italian reference-answer list, serialized as a JSON string |

The answer columns preserve the complete original answer objects, including aliases and metadata. In Python, load them with `json.loads(cell)`.

The CSV is written as UTF-8 with BOM (`utf-8-sig`) for spreadsheet compatibility.

## Validation

Run:

```bash
python src/data/compare_mkqa_languages.py
```

This writes `results/tables/mkqa_vi_it_comparison.json`. Answer-type mismatches are reported for review but are not automatically removed from the CSV.

The preparation script retains records with a unique ID, non-empty questions in both languages, and non-empty answer lists in both languages. The final row count is reported by the script and must not be assumed in advance.

## Team sharing and data handling

The `data/` directory is git-ignored, so the generated CSV is local and will not appear in GitHub commits. To collaborate on the actual dataset, upload `data/processed/mkqa_vi_it.csv` to the team's shared Google Drive and open it with Google Sheets, subject to the dataset licence and redistribution terms. Keep the raw source and generated data out of Git unless redistribution permission has been confirmed.

The CSV is a bilingual reference dataset, not yet a human-validated benchmark for free-form LLM scoring. Semantic alignment and scoring suitability still require review.
