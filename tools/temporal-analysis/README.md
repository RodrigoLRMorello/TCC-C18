# Temporal Analysis

Python package for the temporal-analysis pilot described in the
[implementation plan](../../docs/methodology/temporal-analysis-implementation-plan-pt-br.md).
It exposes the `temporal-analysis` command with the four pilot stages:
`preflight -> prepare -> run -> report`.

> **Status:** task T01. The command line and its arguments are in place, but no
> stage is implemented yet. Every stage reports that it is not implemented and
> exits with code `2`.

## Requirements

- Python 3.10 or newer.
- Git, for history mining (planned).
- Docker with Linux containers, for tool execution (planned).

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
- `tests/`: unit tests for this package.
- `docs/`: review guides for each implemented task, in Portuguese, starting with
  [`t01-command-line-pt-br.md`](docs/t01-command-line-pt-br.md).

## Tests

Run from the repository root:

```powershell
python -m unittest discover tools/temporal-analysis/tests
```
