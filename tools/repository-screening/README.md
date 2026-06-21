# Repository Screening Tool

Auxiliary Python tooling used to build the repository dataset for the research project. This is not the implementation of the main temporal-analysis experiments.

## Requirements

- Python 3.10 or newer.
- GitHub CLI (`gh`) installed and authenticated.

No third-party Python runtime dependencies are currently required.

## Commands

Run commands from the repository root:

```powershell
python tools/repository-screening/commands/validate-repositories.py `
  data/input/candidate-repositories.csv

python tools/repository-screening/commands/validate-repository-tests.py `
  data/intermediate/repository-validation-results.csv

python tools/repository-screening/commands/generate-dashboard-data.py
```

The default outputs are written to `data/intermediate/`, `data/processed/`, and `dashboard/data/` respectively. Use `--help` to inspect thresholds, batching, resume behavior, and optional paths.

## Internal structure

- `commands/`: thin executable entry points.
- `repository_validation/`: importable implementation modules. Python modules use `snake_case` as required by Python imports.
- `tests/`: unit tests for this tool.

## Tests

```powershell
python -m unittest discover tools/repository-screening/tests
```

