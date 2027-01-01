# AIS 2027 – LLM Scoring

Research codebase for **Paper A: LLM Scoring**.

## Research focus

This project investigates the cross-lingual consistency of LLM-based answer scoring, using Vietnamese and Italian data from M3Exam.

### Research questions

1. Do LLM-based scoring approaches evaluate semantically equivalent answers consistently across Vietnamese and Italian?
2. Are there systematic differences in scoring behaviour between the two languages?
3. What factors contribute to scoring disagreements?

The experimental design will distinguish language-related effects from differences in questions, answers, models, and reference annotations. Score differences alone will not be treated as evidence of bias.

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

## Dataset

The project uses [M3Exam](https://github.com/DAMO-NLP-SG/M3Exam). See [data/README.md](data/README.md) for access and local organisation notes.

Do not commit raw datasets, credentials, API keys, or other restricted material. Check the dataset licence and redistribution terms before sharing any data or derived files.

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

## Experiments

Experiment-specific configurations belong in `experiments/configs/`. Keep model names, prompts, scoring rubrics, random seeds, and evaluation settings explicit so results can be reproduced.

Store generated tables and figures under `results/`. Avoid committing large intermediate outputs; document how to regenerate them instead.

## Collaboration

- Use focused branches for substantial changes; avoid committing experimental work directly to `main`.
- Write clear commit messages describing the change.
- Open a pull request or review the diff together before merging changes that affect the scoring or evaluation pipeline.
- Record important experiment settings and decisions alongside the corresponding results.

## Current status

Research questions, scoring rubric, reference-standard design, and the final experimental protocol are to be validated by the research team before the main experiments.
