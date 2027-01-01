# Dataset

## M3Exam

Primary dataset: [M3Exam GitHub repository](https://github.com/DAMO-NLP-SG/M3Exam).

The study currently focuses on the Vietnamese and Italian portions (approximately 202 questions, subject to validation against the downloaded release).

## Local organisation

Keep downloaded source files out of Git. A suggested local layout is:

```text
data/
├── raw/         # Original downloaded files
├── interim/     # Temporary converted or aligned files
└── processed/   # Validated files used by experiments
```

These directories are ignored by Git.

## Before analysis

1. Record the exact dataset release, source URL, and download date.
2. Inspect the licence and terms governing use and redistribution.
3. Verify language labels, question IDs, answer correspondence, missing values, and duplicate records.
4. Document any filtering, normalisation, or conversion steps.
5. Keep a data manifest with filenames and checksums where practical.

Do not upload the original dataset or derived data to this repository unless the licence and permissions clearly allow redistribution.
