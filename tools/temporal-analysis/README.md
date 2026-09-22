# Temporal Analysis

Python package for the temporal-analysis pilot described in the
[implementation plan](../../docs/methodology/temporal-analysis-implementation-plan-pt-br.md).
It exposes the `temporal-analysis` command with the four pilot stages:
`preflight -> prepare -> run -> report`.

> **Status:** tasks T01 to T10 implemented. The command line and its arguments
> are in place, but no stage is implemented yet: every stage reports that it is
> not implemented and exits with code `2`. The JSON Schemas, the semantic rules,
> the eight CSV contracts, the artifact store with its attempt recovery, the
> container executor, the history mining, the two coverage adapters, the offline
> diagnostic and the services of the pilot flow exist and are not yet called by
> any stage. The flow has been validated end to end, with real containers, over
> the Java and the Python fixtures of the tests.

## Requirements

- Python 3.10 or newer (tested with Python 3.12).
- Git 2.31 or newer, for history mining. The history is read from Git objects
  only, so the clones need no checkout, but they must be complete: shallow,
  partial and grafted clones are refused.
- Docker with Linux containers, for tool execution. Without it, the executor
  reports that no runtime answers and its integration tests are skipped.

The installation downloads the pinned dependencies `jsonschema==4.26.0` and
`referencing==0.37.0`, plus their own dependencies, from PyPI.

`--help` does not require Docker, network access, or manifests.

## Installation

Create the virtual environment outside the repository, then install the package
in editable mode from the repository root:

```powershell
python -m venv ..\temporal-analysis-venv
..\temporal-analysis-venv\Scripts\python -m pip install -e tools/temporal-analysis
..\temporal-analysis-venv\Scripts\temporal-analysis --help
```

On Linux or macOS, use `../temporal-analysis-venv/bin/` instead of
`..\temporal-analysis-venv\Scripts\`.

## Usage

```text
temporal-analysis pilot preflight --manifest <path> --artifacts <path>
temporal-analysis pilot prepare   --manifest <path> --artifacts <path>
temporal-analysis pilot run       --manifest <path> --artifacts <path> [--condition-id <id>]
temporal-analysis pilot report    --manifest <path> --artifacts <path>
```

| Exit code | Meaning |
|---|---|
| `0` | Success; for `report`, only a `go` decision |
| `2` | Invalid input or terminal failure |
| `3` | Human decision pending |
| `4` | First technical failure; retry with `run --condition-id` |

## Internal structure

- `temporal_analysis/cli.py`: command-line interface and exit codes.
- `temporal_analysis/json_documents.py`: JSON reading and schema validation.
- `temporal_analysis/document_rules.py`: semantic rules and checks across
  documents.
- `temporal_analysis/csv_documents.py` and `temporal_analysis/csv_contracts.py`:
  serialization, reading and validation of the eight CSV datasets.
- `temporal_analysis/artifacts.py` and `temporal_analysis/attempt_recovery.py`:
  the artifacts root, atomic writing and the attempt state machine.
- `temporal_analysis/oci_executor.py`: execution of one command in an isolated
  container, with its logs and its receipt.
- `temporal_analysis/git_history.py` and `temporal_analysis/temporal_scopes.py`:
  reading of the first-parent history, production inventory and the five
  temporal scopes of a unit.
- `temporal_analysis/coverage_results.py`: reconciliation of native coverage
  with the baseline inventory, rows of `coverage-results.csv`, the view derived
  from `full` and the adapter contract, shared by the coverage tools.
- `temporal_analysis/jacoco_adapter.py`: JaCoCo reports and execution data,
  mapping from source files to classes, filters and normalization.
- `temporal_analysis/coverage_py_adapter.py`: coverage.py reports and measured
  files, statements and frozen exclusions, filters and normalization.
- `temporal_analysis/pilot_report.py` and `temporal_analysis/pilot_summary.py`:
  the offline diagnostic, its validation rules and the fixed summary of the
  pilot.
- `temporal_analysis/pilot_flow.py`: the services the stages call — qualify a
  unit, consolidate its five windows, run one condition and resume an attempt
  without running the tool again.
- `temporal_analysis/schemas/`: JSON Schemas (Draft 2020-12) of the 18 pilot
  documents and common definitions, installed with the package.
- `examples/pilot-input.json`: structural example of the preliminary manifest.
  The six project profiles it references do not exist yet.
- `tests/`: unit tests for this package.
- `tests/fixtures/`: documents used only by the tests. Most are fictitious;
  `java-coverage/` and `python-coverage/` hold the verified environments of the
  two fixture repositories, which are not candidates of the real queues.
- `docs/`: review guides for each implemented task, in Portuguese:
  [`t01-command-line-pt-br.md`](docs/t01-command-line-pt-br.md),
  [`t02-json-schemas-pt-br.md`](docs/t02-json-schemas-pt-br.md),
  [`t03-csv-contracts-pt-br.md`](docs/t03-csv-contracts-pt-br.md),
  [`t04-artifacts-and-recovery-pt-br.md`](docs/t04-artifacts-and-recovery-pt-br.md),
  [`t05-container-execution-pt-br.md`](docs/t05-container-execution-pt-br.md),
  [`t06-history-mining-pt-br.md`](docs/t06-history-mining-pt-br.md),
  [`t07-jacoco-coverage-pt-br.md`](docs/t07-jacoco-coverage-pt-br.md),
  [`t08-offline-report-pt-br.md`](docs/t08-offline-report-pt-br.md),
  [`t09-first-complete-flow-pt-br.md`](docs/t09-first-complete-flow-pt-br.md)
  and [`t10-coverage-py-pt-br.md`](docs/t10-coverage-py-pt-br.md).

## Tests

The tests need the package dependencies, so run them with the Python of the
virtual environment, from the repository root:

```powershell
..\temporal-analysis-venv\Scripts\python -m unittest discover tools/temporal-analysis/tests
```

The container tests build small images and run them with no network; they are
skipped when no container runtime answers. The coverage tests build the
environments of `tests/fixtures/java-coverage/recipe/` and of
`tests/fixtures/python-coverage/recipe/`, so their first run downloads the
pinned Temurin image (about 211 MB compressed) and three jars from Maven Central
(about 4 MB), plus the pinned Python image (about 45 MB) and six wheels from
PyPI (about 3 MB). The history tests build small Git repositories with
`git fast-import`; they are skipped when Git is not installed.
