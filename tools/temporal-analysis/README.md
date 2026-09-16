# Temporal Analysis Pilot

This package is the command-line interface for the temporal-analysis pilot.
It is independent from `tools/repository-screening/`, which only supports the
auxiliary repository-screening workflow.

## Current status

The completed foundation provides the installable command, JSON and CSV
contracts, immutable artifact handling, the shared Docker OCI executor, and
Git-backed production inventories with validated `full`, 3, 6, 9, and 12-month
temporal scopes. The history-mining functions use complete first-parent history,
UTC committer dates, and Git rename/copy detection; they do not run scientific
tools.

T07 also provides a direct JaCoCo 0.8.16 adapter and a small Maven fixture. It
materializes the controlled class filter as an immutable Maven settings file,
maps JaCoCo internal class names to canonical source files, and normalizes the
preserved XML report by executable source line. The OCI integration test only
becomes evidence of capability after it completes against a Linux Docker daemon;
a skipped test is not a qualification result.

`preflight`, `prepare`, and `run` do not yet coordinate pilot steps or invoke
scientific tools. Each therefore explains that it is not implemented and exits
with code `2`.

T08 provides the offline core of `report`. It validates the supplied manifest
and any local CSV evidence that already exists, writes `validation-results.csv`
and `pilot-summary.md`, and always returns a conservative `no-go` until later
tasks provide the complete matrix, detailed validation, and final decision.
It neither invokes Docker nor contacts the network.

## Host requirements

- Python 3.10 or newer.
- Git, required by the implemented history-mining functions and later pilot
  stages.
- Docker configured for Linux containers, required by later OCI executions.

The help command has no Docker, network, manifest, or scientific-tool
dependency.

## Installation

From the repository root, install the package into the intended Python
environment:

```powershell
python -m pip install .\tools\temporal-analysis
```

Confirm that the entry point is available:

```powershell
temporal-analysis --help
```

## Command interface

```text
temporal-analysis pilot preflight --manifest <path> --artifacts <path>
temporal-analysis pilot prepare   --manifest <path> --artifacts <path>
temporal-analysis pilot run       --manifest <path> --artifacts <path>
temporal-analysis pilot report    --manifest <path> --artifacts <path>
```

`run` also accepts `--condition-id <id>`. Later tasks will implement the
documented retry validation for that option.

Use contextual help without needing an installed container runtime:

```powershell
temporal-analysis pilot --help
temporal-analysis pilot run --help
```

## Development checks

```powershell
python -m unittest discover tools/temporal-analysis/tests
```
