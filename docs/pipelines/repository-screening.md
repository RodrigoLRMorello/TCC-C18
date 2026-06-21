# Repository Screening Pipeline

The current Python code is auxiliary research tooling. It screens candidate repositories and produces the datasets that will later be studied by the main experimental tracks.

## Data flow

1. Read candidates from `data/input/`.
2. Collect and validate repository metadata, writing `data/intermediate/repository-validation-results.csv`.
3. inspect automated test suites, writing `data/processed/repository-test-validation-results.csv`.
4. Refresh `dashboard/data/dashboard-data.js` for offline dashboard use.

Implementation, commands, requirements, and test instructions are documented in [`../../tools/repository-screening/README.md`](../../tools/repository-screening/README.md).

