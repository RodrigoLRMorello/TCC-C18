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
# Automatic mode records readiness in qualify; development above is optional.
mutation-analysis run --config PROJECT.json --output OUTPUT --mode official
mutation-analysis report --config PROJECT.json --output OUTPUT --mode official
mutation-analysis corpus --configs PROJECT-LIST.json --output OUTPUT
```

Development uses one complete repetition. Official mode requires three independent
repetitions for each distinct nonempty scope. Equivalent scopes use explicit
references; empty scopes do not invent measurements. Development is optional
before official collection. Automatic mode records individual acceptance in
`report`; `corpus` consolidates candidates and language coverage separately.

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
after a complete validated official report. Automatic mode additionally audits
native evidence and records individual acceptance; historical mode keeps
`not-evaluated`. The summary does not replace native evidence or corpus consolidation.
Historical evidence, controller hashes and approvals must never be rewritten
to resemble new executions. Failed validation preserves existing projections.

## Local research packages

The local package commands preserve complete native evidence, Git history,
declared build/configuration inputs, the controller and the exact tool image.
New baselines bind `controller_sha256`; old locks remain readable and can be
archived as diagnostics without rewriting them.

```sh
mutation-analysis package --config PROJECT.json --output OUTPUT --workspace WORKSPACE --destination PACKAGE --batch-id BATCH-ID --attempt-id ATTEMPT-ID
mutation-analysis verify-package --package PACKAGE
mutation-analysis import-package --package PACKAGE --destination data/experiments/mutation
mutation-analysis restore --package PACKAGE --destination ORIGINAL-ABSOLUTE-WORKSPACE
```

Uppercase tokens are placeholders. Supply batch and attempt identifiers in
lowercase kebab-case, such as `batch-1` and `attempt-1`.

Use separate repository, build-context, output and control trees inside WORKSPACE.
The package destination must be new and outside it. Config/research references
must also be inside WORKSPACE, outside those trees. Supply launcher controls
explicitly with repeated `--control PATH`. `--kind diagnostic` preserves stopped
incomplete attempts without creating official summaries or metrics.

Restoration requires the original absolute workspace path on a compatible clean
host. It loads the saved image and audits with the archived controller, without
rerunning mutation or granting acceptance. It never overwrites an existing path.
See [format, decisions and examples](../../docs/tracks/mutation/reproducibility-pt-br.md)
and the [package collection](../../data/experiments/mutation/README.md).
For new automatic collections, set `decision_policy` to `automatic-decisions-v1`,
provide `screening_reference` and select the repository's exact CSV `url` in
`screening_record`. Do not provide `research_approval` in this mode.
`qualify` records readiness and `report --mode official` audits and records final
acceptance, without assigning a responsible person. Low scores and supported
consensus disagreements do not reject an otherwise valid collection.
See the [automatic decisions guide](../../docs/tracks/mutation/automatic-decisions-pt-br.md)
and [implementation plan](../../docs/tracks/mutation/automatic-decisions-plan-pt-br.md).
Automatic packages use schema 2; historical schema 1 packages remain readable.
## S3 transport and Git LFS

AWS CLI v2 on PATH is the only additional transport requirement; no Python SDK
is needed. Use a private bucket and authenticated profile or EC2 instance role:

```sh
mutation-analysis upload-package --package PACKAGE --destination s3://BUCKET/mutation --receipt CONTROL/s3.json --region us-east-2
mutation-analysis import-s3-package --source s3://BUCKET/mutation/BATCH/PROJECT/ATTEMPT/transfer.json --destination data/experiments/mutation --region us-east-2
```

Uppercase tokens are placeholders. Add `--profile PROFILE` when needed.
Upload verifies local bytes and reads back remote objects before publishing
`transfer.json`. Import verifies staging and reuses the local importer;
receipts go to the sibling `mutation-transfers` collection, outside the package.
Neither operation changes acceptance, removes preserved data or commits files.

Package archives use Git LFS through the root `.gitattributes`. Install Git LFS
before versioning; run `git lfs pull` after cloning and before verifying/restoring
packages. Textual package files preserve exact bytes across platforms.
The [remote LFS proof](../../docs/tracks/mutation/lfs-live-validation-2026-10-25.md)
uploaded four objects and recovered them with an empty independent cache.
It published no Git commit; cloning the collection still requires committing
and publishing its pointers and metadata.
See the [transport contract and failure behavior](../../docs/tracks/mutation/s3-transport-pt-br.md).
Two-worker provisioning and scoped cleanup are described below. The
[real S3 proof](../../docs/tracks/mutation/s3-live-validation-2026-10-25.md)
verified operator upload/import, idempotence and multipart. EC2 worker credentials
and environments still require separate validation.

## Two EC2 workers

The batch coordinator freezes inputs, dispatches two independent queues through
AWS CLI and SSH/tmux, publishes compact progress to S3 and imports packages
serially. Targets are cloned on the VMs; the operator needs only configurations,
screening and build inputs. Fill the placeholders in `aws/batch.example.json`:

```sh
mutation-analysis batch start --spec BATCH.json --profile tcc
mutation-analysis batch status --spec BATCH.json --profile tcc --watch
mutation-analysis batch logs --spec BATCH.json --worker worker-1 --profile tcc
mutation-analysis batch fetch --spec BATCH.json --destination data/experiments/mutation --profile tcc
```

Workers reuse `prepare`, `collect`, reproducible packages and verified S3 upload.
Only confirmed captures permit scoped local cleanup. Upload failures pause the
queue without rerunning mutation. Host shutdown requests stop with EBS retained;
no instance termination or global Docker prune occurs. Git publication stays separate.
See the [operational guide and prerequisites](../../docs/tracks/mutation/two-vm-coordination-pt-br.md)
and [controlled validation](../../docs/tracks/mutation/two-vm-coordination-validation-2026-10-28.md).
The [real two-EC2 pilot](../../docs/tracks/mutation/two-vm-pilot-validation-2026-10-29.md)
completed HTTPX and Commons CSV collection and recovery. Local controlled tests
and real scientific acceptance remain separate evidence levels.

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
