# AIS 2027 – LLM Scoring

Research codebase for **Paper A: Cross-Lingual Consistency in LLM-Based Answer Evaluation**.

## Research focus

This project investigates whether LLMs evaluate semantically equivalent answers consistently across Vietnamese and Italian.

### Research questions (working version)

1. Do LLMs assign consistent scores to semantically equivalent answers in Vietnamese and Italian?
2. How does the language of a question and answer affect LLM-based evaluation?
3. Which linguistic and answer-related factors contribute to cross-lingual scoring disagreements?

The experimental design must distinguish language-related effects from differences in questions, answers, models, and reference annotations. Score differences alone will not be treated as evidence of language bias.

## Candidate dataset

**MKQA** is the current candidate source. The planned working dataset is a Vietnamese–Italian bilingual subset aligned by the original question identifier.

- Original benchmark: [MKQA](https://github.com/apple-aiml-research/ml-mkqa)
- Dataset card: [MKQA on Hugging Face](https://huggingface.co/datasets/apple/mkqa)
- Planned languages: Vietnamese (`vi`) and Italian (`it`)
- Planned unit: one bilingual pair per original question ID
- Dataset choice and final usable sample size remain subject to a data audit.

The project will preserve source identifiers and reference-answer fields. The team must validate language coverage, alignment, missing values, answer availability, translation quality, and licensing before treating the subset as research-ready.

## Repository structure

```text
data/                 Dataset documentation; source data is not tracked
src/data/             Data loading, validation, and preprocessing
src/scoring/          Scoring methods and model interfaces
src/evaluation/       Metrics and statistical analysis
src/utils/            Shared utilities
notebooks/            Exploratory analysis
experiments/configs/  Experiment configurations
results/tables/       Generated result tables
results/figures/      Generated figures
tests/                Pipeline and component tests
```

## Setup

Use Python 3.10 or later.

```bash
python -m venv .venv
```

Activate the environment:

- macOS/Linux: `source .venv/bin/activate`
- Windows PowerShell: `.venv\Scripts\Activate.ps1`

Install dependencies:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Data policy

Do not commit raw datasets, credentials, API keys, or restricted material. Check the dataset licence and redistribution terms before sharing source data or derived files. Keep raw, interim, and processed data locally; commit code, documentation, and non-sensitive metadata only.

## Experiments

Experiment-specific configurations belong in `experiments/configs/`. Keep model names, prompts, scoring rubrics, random seeds, and evaluation settings explicit so results can be reproduced.

Store generated tables and figures under `results/`. Avoid committing large intermediate outputs; document how to regenerate them instead.

## Collaboration

- Use focused branches for substantial changes; avoid committing experimental work directly to `main`.
- Write clear commit messages describing the change.
- Review changes affecting data processing, scoring, or evaluation before merging.
- Record important experiment settings and decisions alongside the corresponding results.

## Current status

The MKQA Vietnamese–Italian subset is a **candidate**, not yet a finalized dataset. The data audit, scoring rubric, reference-standard design, and experimental protocol must be validated before the main experiments.
