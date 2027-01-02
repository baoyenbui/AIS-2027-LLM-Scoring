# AIS 2027 | LLM Answer Evaluation

Research repository for Paper A, investigating cross-lingual consistency in LLM-based answer evaluation using Vietnamese and Italian.

## Dataset

The project uses [Apple MKQA](https://github.com/apple-aiml-research/ml-mkqa) as its source dataset. The preparation script extracts and conservatively filters the Vietnamese–Italian subset.

## Setup

Use Python 3.10 or later.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Prepare the dataset

Run one command from the repository root:

```powershell
python src/data/prepare_mkqa_vi_it.py
```

The script downloads the official compressed MKQA source to a temporary file, prepares the bilingual subset, applies structural filters, validates the exported CSV, and removes the temporary source file.

**Single output:**

`data/processed/mkqa_vi_it_clean.csv`

The CSV contains:

| Column | Description |
|---|---|
| `example_id` | Original MKQA question identifier |
| `query_vi` | Vietnamese question |
| `query_it` | Italian question |
| `answer_vi` | Readable Vietnamese answer text, including accepted aliases |
| `answer_it` | Readable Italian answer text, including accepted aliases |
| `answer_type` | Shared answer type retained for the bilingual pair |

The script prints the record counts, retained answer-type distribution, exclusion reasons, source SHA-256, and validation status directly in the terminal. It does not create intermediate CSVs, separate audit files, or exclusion logs. Each answer cell contains the primary answer text followed by accepted aliases, separated by ` / `, with duplicate strings removed.

## Cleaning policy

The script retains records with:
- A unique, non-empty source identifier.
- Non-empty Vietnamese and Italian questions.
- Valid, non-empty answer lists in both languages.
- Exactly one matching answer type across the two languages.
- A supported short-answer type: `binary`, `date`, `entity`, `number`, `number_with_unit`, or `short_phrase`.
- Readable answer values in every answer object.
- For entity answers, QIDs in both languages with at least one shared QID.

It excludes `long_answer`, `unanswerable`, unsupported types, and structurally inconsistent pairs. All answer objects and aliases are preserved for retained records.

Structural filtering does not establish translation equivalence or factual correctness. Human semantic review is required before the dataset is frozen for experiments.

## Repository structure

```text
data/processed/              Generated locally; not tracked by Git
src/data/
  prepare_mkqa_vi_it.py      Complete dataset preparation pipeline
results/                     Reserved for research outputs
README.md
requirements.txt
.gitignore
```

## Data and reproducibility policy

- Do not commit raw or generated datasets, credentials, or API keys.
- Check source licensing and redistribution terms before sharing data.
- Preserve source IDs and all readable accepted answer texts and aliases in the clean CSV.
- Keep data preparation deterministic and document any future changes to filtering rules.
- Record model IDs, prompts, settings, and random seeds for experiments.
