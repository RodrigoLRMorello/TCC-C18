# Mutation analysis

Independent Java/PIT and Python/Cosmic Ray controller for temporal mutation
analysis. Python >=3.11; runtime dependencies use the standard library.
The historical MutPy/temporal-analysis pilot remains separate.

## Install

From this directory, install the package into an environment with Python and pip:

```sh
python -m pip install .
mutation-analysis --help
python -m mutation_analysis --help
python -m mutation_analysis.aws_vm --help
```

Builds require setuptools >=68. Offline installation additionally requires
those build dependencies already installed; use
`python -m pip install --no-index --no-build-isolation --no-deps .` in that case.
Profiles and the executable timeout observer are packaged resources.
Candidate execution requires Docker Linux and the configured frozen images.
See the [EC2 guide](../../docs/tracks/mutation/aws-vm-pt-br.md) for remote operation.

## Reproduce one project

Use the [configuration example](examples/project-config.example.json) as a
schema example; supply real repository, anchor, image and authorization inputs.
`PROJECT.json`, `PROJECT-LIST.json` and `OUTPUT` below are placeholders.
Use a fresh output root for each independent attempt. Preserve failed attempts;
partial mutation sessions cannot be resumed as completed evidence.

```sh
mutation-analysis validate --config PROJECT.json
mutation-analysis scopes --config PROJECT.json --output OUTPUT
mutation-analysis baseline --config PROJECT.json --output OUTPUT
mutation-analysis qualify --config PROJECT.json --output OUTPUT
mutation-analysis run --config PROJECT.json --output OUTPUT --mode development
mutation-analysis report --config PROJECT.json --output OUTPUT --mode development
# Official collection requires the existing responsible approval and prerequisites.
mutation-analysis run --config PROJECT.json --output OUTPUT --mode official
mutation-analysis report --config PROJECT.json --output OUTPUT --mode official
mutation-analysis corpus --configs PROJECT-LIST.json --output OUTPUT
```

Development uses one complete repetition. Official mode requires three independent
repetitions for each distinct nonempty scope. Equivalent scopes use explicit
references; empty scopes do not invent measurements. Development is optional
before approved official collection. A successful report is not corpus acceptance.

## Scientific contracts

Profiles freeze PIT 1.24.0 and Cosmic Ray 8.7.0, operators and execution contracts.
Temporal windows restrict mutated production files. Each mutant retains the
configured upstream test suite. Original suite exclusions require their explicit
evidence bindings; extra exclusions cannot silently shorten the experiment.

The raw score is `killed / (killed + survived + uncovered)`; equivalent mutants
remain unknown (`EM = null`). Timeouts, invalid mutants and execution errors do
not enter that denominator. Zero denominators and empty scopes remain explicit.

`conclusive-consensus-v1` is a separate, explicitly authorized derivation over
three complete identity-matched repetitions. It preserves raw instability,
native observations and supporting evidence. It does not grant corpus acceptance.
Time reconciliation uses absolute tolerance `1e-6`, relative tolerance zero.
Wall elapsed time and native effort remain distinct measurements.

See the [protocol and decisions](../../docs/tracks/mutation/protocol-proposal-pt-br.md),
[operational flow](../../docs/tracks/mutation/optimized-flow-pt-br.md) and
[dated track status](../../docs/tracks/mutation/status-pt-br.md).
Those records distinguish technical qualification, collection and scientific acceptance.

## Architecture and evidence

The [architecture map](../../docs/tracks/mutation/architecture-pt-br.md) describes
configuration, evidence, Git history, adapters, execution, infrastructure,
results, reporting and acceptance. Legacy import facades preserve harness contracts.

Each project output binds its frozen configuration, source/scopes, baseline,
qualification, native receipts, requests, per-mutant records and run decisions.
Reports are projections of validated evidence. `summary.json` is emitted only
after a complete validated official report, with acceptance initially
`not-evaluated`. It does not replace corpus auditing or scientific acceptance.
Historical evidence, controller hashes and approvals must never be rewritten
to resemble new executions. Failed validation preserves existing projections.

## Verify

From this directory, with the installed package (or `PYTHONPATH` pointing here):

```sh
python -m unittest discover -s tests -v
python -m unittest discover -s tests/unit -t tests -v
python -m unittest discover -s tests/integration -t tests -v
python -m unittest discover -s tests/regression -t tests -v
```

The standard suite includes offline installation outside the checkout, synthetic
OCI boundaries, immutable evidence checks and executable CLI examples. Native
tests are opt-in. See [native commands and pending validations](../../docs/tracks/mutation/refactoring-native-validation-pt-br.md).
For release validation, run the mandatory gate in a prepared Linux environment:

```sh
python validate-native.py --output NEW-NATIVE-OUTPUT --python-image temporal-analysis-cosmic-ray-qualification:8.7.0 --java-image temporal-analysis-commons-csv-coverage:20260923-r1
```

The gate requires all 14 native cases to pass with zero skips, including offline
Linux installation. A missing prerequisite, failed case or incomplete discovery
blocks validation. Every attempt requires a new directory; `validation.json`
and `tests.log` retain the outcome. Image references must be cached; the Python
reference must be a tag usable in Dockerfile `FROM`. Native execution resolves
both references to image IDs. Fixture Dockerfiles also require their prepared
base images and dependencies.

`python validate-native.py --prepare-only --output NEW-PREPARATION-OUTPUT`
checks fixture setup without running native bodies and never grants native
validation. Result-reference fixtures are generated by real tool execution in
the new output root. They are explicitly marked as fresh fixtures, not recovered
historical bundles. To audit available original bundles instead, supply
`--historical-evidence PATH`. See the [local native validation guide](../../docs/tracks/mutation/native-validation-pt-br.md).

On Windows, temporary Git fixtures need a writable TEMP/TMP and hard-link
permission. If TEMP is inside a Git checkout, set `GIT_CEILING_DIRECTORIES` to
that temporary root to prevent parent-repository discovery.

For differential verification, run `tests/reference_probe.py FIXTURE_ROOT` in
separate processes with the old and new package selected by `PYTHONPATH`.
Use the same empty absolute fixture root sequentially and compare captured JSON
bytes. Fixtures control synthetic clocks and Git dates; no scientific fields
are omitted to obtain equality.

Refactoring checks and limits: [progress](../../docs/tracks/mutation/refactoring-progress-pt-br.md).
The [implementation archive](../../docs/tracks/mutation/historical-implementation-pt-br.md)
preserves the previous README, historical evidence and scientific justifications.
