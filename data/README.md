# Dataset documentation

## Current candidate: MKQA

The current candidate source is [MKQA](https://github.com/apple-aiml-research/ml-mkqa), a multilingual question-answering benchmark. The intended working subset contains the Vietnamese (`vi`) and Italian (`it`) versions of the same original questions.

Dataset card: [MKQA on Hugging Face](https://huggingface.co/datasets/apple/mkqa).

**Important:** this is a planned extraction, not a confirmed clean dataset. Do not assume all 10,000 question IDs have complete, directly comparable Vietnamese and Italian records. Establish the final sample size through the audit.

## Intended local organisation

Keep downloaded source files out of Git. A suggested local layout is:

```text
data/
├── raw/         # Original downloaded MKQA files
├── interim/     # Language-filtered and aligned working files
└── processed/   # Validated bilingual subset for experiments
```

These directories should remain ignored by Git.

## Data audit checklist

1. Record the exact dataset release/configuration, source URL, and download date.
2. Inspect the licence and terms governing use, modification, and redistribution.
3. Identify the original question ID and confirm the Vietnamese and Italian records can be paired.
4. Check missing questions, missing answers, answer types, and duplicate IDs.
5. Preserve the original question and answer text; store any normalised text separately.
6. Validate a sample of Vietnamese–Italian question pairs for semantic equivalence.
7. Inspect reference-answer structure and determine which answer types can be evaluated reliably.
8. Report counts at each filtering stage and document all exclusions.
9. Save a data manifest with source filenames, checksums, and processing parameters where practical.

## Proposed processed schema

The final schema will be confirmed after inspecting the actual MKQA files. A working target is:

| Field | Description |
|---|---|
| `example_id` | Original benchmark question identifier |
| `question_vi` | Vietnamese question |
| `question_it` | Italian question |
| `answers_vi` | Original Vietnamese reference-answer structure |
| `answers_it` | Original Italian reference-answer structure |
| `answer_type` | Original answer type, if available |
| `has_answer` | Answerability indicator, if available |
| `source_metadata` | Relevant source metadata |

Do not flatten or discard the original answer structure until its schema has been inspected.

## Data handling

Do not upload the original dataset or derived data to this repository unless the licence and permissions clearly allow redistribution. Keep raw and processed data local and commit only code, documentation, and permitted metadata.
