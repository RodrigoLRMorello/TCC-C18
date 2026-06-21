# Research Data

This directory separates pipeline inputs from generated screening results.

## Input

- `input/candidate-repositories.csv`: candidate list used by the dashboard and the current default pipeline.
- `input/candidate-repositories-with-benchmarks.csv`: the same 82 repository URLs with benchmark-specific names and sources for Defects4J and BugsInPy entries.

Both input files are intentionally preserved because 22 records differ in their name or source classification.

## Intermediate

- `intermediate/repository-validation-results.csv`: repository metadata and selection-criteria validation.

## Processed

- `processed/repository-test-validation-results.csv`: metadata enriched with test framework and test-suite evidence.

Generated files retain their existing contents. Regenerate them only through the commands documented in [`../tools/repository-screening/README.md`](../tools/repository-screening/README.md).

