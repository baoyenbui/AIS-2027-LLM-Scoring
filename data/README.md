# Dataset documentation

## Source

- Dataset: [MKQA](https://github.com/apple-aiml-research/ml-mkqa)
- Dataset card: [Hugging Face](https://huggingface.co/datasets/apple/mkqa)
- Selected languages: Vietnamese (`vi`) and Italian (`it`)
- Alignment key: original `example_id`

The source dataset contains multiple answer objects and language-specific metadata. The pipeline preserves complete answer lists as JSON strings in CSV cells.

## Preparation and cleaning

Run all commands from the repository root, in order:

```powershell
python src/data/audit_mkqa.py
python src/data/clean_mkqa_vi_it.py
python src/data/semantic_audit_mkqa.py
```

### 1. Bilingual extraction

Script: `src/data/audit_mkqa.py`

Output: `data/processed/mkqa_vi_it.csv`

Columns:

| Column | Description |
|---|---|
| `example_id` | Original MKQA question identifier |
| `query_vi` | Vietnamese question |
| `query_it` | Italian question |
| `answers_vi` | Complete Vietnamese reference-answer list, serialized as JSON |
| `answers_it` | Complete Italian reference-answer list, serialized as JSON |

The CSV is encoded as UTF-8 with BOM (`utf-8-sig`) for spreadsheet compatibility. Load answer cells with `json.loads()`.

### 2. Structural cleaning

Script: `src/data/clean_mkqa_vi_it.py`

Main output: `data/processed/mkqa_vi_it_clean.csv`

The script retains records that meet all of these conditions:

- Non-empty questions in both languages.
- Valid, non-empty JSON answer lists containing dictionary objects.
- Exactly one answer type per language, with matching Vietnamese and Italian types.
- Supported short-answer types: `binary`, `date`, `entity`, `number`, `number_with_unit`, and `short_phrase`.
- Readable answer values in every answer object.
- For entity answers, QIDs are present in both languages and at least one QID overlaps.

`long_answer`, `unanswerable`, unsupported types, and structurally inconsistent records are excluded from this short factual-answer subset. All answer objects and aliases in retained records are preserved.

Additional outputs:

- `results/tables/mkqa_vi_it_clean_audit.json`: retention counts, answer-type distribution, exclusion counts, and read-back validation.
- `results/tables/mkqa_vi_it_excluded.csv`: excluded IDs and reasons.

The original bilingual CSV is never overwritten.

### 3. Semantic-risk screening

Script: `src/data/semantic_audit_mkqa.py`

Input: `data/processed/mkqa_vi_it_clean.csv`

Outputs:

- `results/tables/mkqa_vi_it_semantic_review.csv`: records prioritized for manual review.
- `results/tables/mkqa_vi_it_semantic_audit.json`: screening summary.

This step uses heuristic signals only. It does not determine whether translations are equivalent, whether answers are factually correct, or whether a flagged record must be excluded. It does not modify the clean CSV.

## Interpretation and limitations

A structurally clean record is not automatically a semantically aligned record. Matching answer types and overlapping entity IDs are useful checks, but they do not prove that the questions express the same meaning or that the references are correct.

Before freezing the research dataset, manually review a documented sample of question pairs and reference answers in both languages. Record the review criteria, annotator decisions, disagreements, and exclusion reasons.

## Data handling

The `data/` directory is git-ignored. Keep raw and generated datasets local or in an approved shared storage location. Do not commit the dataset to GitHub unless licensing and redistribution permission have been confirmed.
