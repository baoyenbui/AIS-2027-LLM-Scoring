# AIS 2027 | LLM Answer Evaluation

Research repository for Paper A, currently investigating cross-lingual consistency in LLM-based answer evaluation using Vietnamese and Italian.

## Current dataset

The project uses **MKQA** as its candidate source. The Vietnamese–Italian working subset is aligned by the original `example_id`.

- Source: [Apple MKQA](https://github.com/apple-aiml-research/ml-mkqa)
- Dataset card: [Hugging Face](https://huggingface.co/datasets/apple/mkqa)
- Languages: Vietnamese (`vi`) and Italian (`it`)
- Data files are generated locally and are not committed to this repository.

The dataset is not considered research-ready until semantic alignment and reference-answer suitability have been manually reviewed.

## Quick start

Use Python 3.10 or later.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Run the data pipeline from the repository root, in this order:

```powershell
python src/data/audit_mkqa.py
python src/data/clean_mkqa_vi_it.py
python src/data/semantic_audit_mkqa.py
```

## Data pipeline

| Step | Script | Purpose | Main output |
|---|---|---|---|
| 1. Prepare | `audit_mkqa.py` | Download the official source and extract VI–IT question and answer fields | `data/processed/mkqa_vi_it.csv` |
| 2. Clean | `clean_mkqa_vi_it.py` | Apply conservative structural and answer-type rules; preserve all answer objects | `data/processed/mkqa_vi_it_clean.csv` |
| 3. Screen | `semantic_audit_mkqa.py` | Generate a heuristic queue for manual semantic review; does not remove records | `results/tables/mkqa_vi_it_semantic_review.csv` |

The cleaning step also writes an exclusion log and a JSON audit report under `results/tables/`. The semantic screening step writes a JSON summary alongside its review CSV.

**Important:** structural cleaning and heuristic screening do not establish translation equivalence or factual correctness. Human review is still required before the dataset is frozen for experiments.

See [data/README.md](data/README.md) for the dataset schema, cleaning rules, and generated files.

## Repository structure

```text
data/
  README.md                 Dataset source, schema, and handling notes
src/
  data/
    audit_mkqa.py           Source download and bilingual extraction
    clean_mkqa_vi_it.py     Structural cleaning
    semantic_audit_mkqa.py  Heuristic manual-review screening
results/
  tables/                   Generated audit reports and review queues
  figures/                  Generated figures
```

## Data and reproducibility policy

- Do not commit raw datasets, generated datasets, credentials, API keys, or restricted material.
- Check source licensing and redistribution terms before sharing data.
- Preserve source identifiers and complete reference-answer objects.
- Keep preprocessing rules deterministic and documented.
- Record model IDs, prompts, settings, and random seeds for future experiments.

## Current status

The bilingual source subset has been prepared locally. The next milestone is to generate the structurally clean subset, inspect the audit outputs, and complete manual semantic review. No model-scoring experiment should be treated as final before the dataset and reference standard are validated.
