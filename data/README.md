# Research Data

This directory separates screening inputs and results from immutable experiment packages.

## Input

- `input/candidate-repositories.csv`: candidate list used by the dashboard and the current default pipeline.
- `input/candidate-repositories-with-benchmarks.csv`: the same 59 repository URLs with benchmark-specific names and sources for Defects4J and BugsInPy entries.

Both input files are intentionally preserved because benchmark entries may differ in their name or source classification.

## Intermediate

- `intermediate/repository-validation-results.csv`: repository metadata and selection-criteria validation.

## Processed

- `processed/repository-test-validation-results.csv`: metadata enriched with test framework and test-suite evidence.

Generated files retain their existing contents. Regenerate them only through the commands documented in [`../tools/repository-screening/README.md`](../tools/repository-screening/README.md).

## Experiment packages

`experiments/mutation/` is the separate collection for compact, immutable
mutation research packages, organized by project, batch and attempt. Its local
importer verifies packages and generates the catalog. See the
[collection guide](experiments/mutation/README.md).

`experiments/mutation-transfers/` stores separate S3 receipts.
The [mutation validation index](experiments/mutation-validation/README.md)
links to each project's latest documented run, essential receipts, and the
location of archived evidence. Scientific results live in the mutation collection.

