# Mutation analysis

Independent temporal mutation analysis for Java/PIT 1.24.0 and Python/Cosmic Ray
8.7.0. Python >=3.11; the controller uses the standard library. Each distinct
source selection has one official execution, including `full`. Identical windows
share a measurement. All eligible mutants from the fixed profiles are executed.

Python uses the configured per-mutant timeout for the complete test command.
Java uses PIT's native test timeout (factor 1.25 and constant 4,000 ms).
Baseline and native-stage timeouts are separate.

## Install

```sh
python -m pip install .
mutation-analysis --help
```

Build requirements are setuptools>=68 and wheel. Offline installation requires
those dependencies already available (`--no-index --no-build-isolation --no-deps`).
Project execution requires Docker Linux and prepared tool images.

## Run

Supply real paths, anchor, original suite, screening CSV and exact repository URL
using [the config examples](examples/project-config.example.json). All uppercase
tokens below are placeholders. Always use a fresh output for an independent attempt.

```sh
mutation-analysis validate --config PROJECT.json
mutation-analysis scopes --config PROJECT.json --output OUTPUT
mutation-analysis baseline --config PROJECT.json --output OUTPUT
mutation-analysis qualify --config PROJECT.json --output OUTPUT
mutation-analysis run --config PROJECT.json --output OUTPUT --mode official
mutation-analysis report --config PROJECT.json --output OUTPUT --mode official
mutation-analysis corpus --configs PROJECT-LIST.json --output OUTPUT
```

Development is optional and separate. Technical qualification does not grant
scientific acceptance. A linked screening record and complete native evidence
allow automatic readiness and acceptance without a reviewer or score threshold.
A mutant timeout remains inconclusive; incomplete collection remains blocked.
For Java qualification, an operator with no executed mutant is recorded as
uncovered only when every enumerated opportunity has matching native evidence
with `NO_COVERAGE`. Such an operator is not treated as tested. Other missing
or unsuccessful native outcomes remain blocking.

Operator definitions have one source: `mutation_analysis/profiles/pit.json` and
`cosmic-ray.json`, containing 11 Java and 20 Python operators respectively. The
same selection applies to full and every window. Versions, commands, tests,
image, anchor and workers remain frozen throughout each project collection.

The AWS launcher records the preparation environment in `aws-vm.json` and the
environment of each launch in its control directory. Collection does not
require those environment records to be identical. Existing prerequisite
checks still bind the qualified configuration, anchor, image and controller;
changing the controller may require a new preparation. Frozen launchers from
older attempts retain their original behavior.

`summary.json` is an analysis projection with counts, raw score, one observed
duration and comparisons. `report.json` carries details, `metrics.csv` one row
per canonical execution, and native XML/SQLite/dumps preserve the evidence.
Equivalent mutants remain unknown. Raw score is killed/(killed+survived+uncovered).

## Reproduction

Use distinct repository, build-context, output and control trees inside WORKSPACE.
Config and screening inputs must be outside those trees. A diagnostic package
preserves an interrupted attempt without fabricated official results.

```sh
mutation-analysis package --config PROJECT.json --output OUTPUT --workspace WORKSPACE --destination PACKAGE --batch-id BATCH --attempt-id ATTEMPT
mutation-analysis verify-package --package PACKAGE
mutation-analysis restore --package PACKAGE --destination ORIGINAL-ABSOLUTE-WORKSPACE
mutation-analysis import-package --package PACKAGE --destination data/experiments/mutation
```

Restoration requires the original absolute workspace path free on a compatible
host. It loads Git and the image and audits with the preserved controller,
without rerunning mutation. The package and compact summary use schema 3.

## S3 and two workers

AWS CLI v2 handles transfers. Package archives and dependency source archives
use Git LFS. After cloning, materialize them with `git lfs pull`.

```sh
mutation-analysis upload-package --package PACKAGE --destination s3://BUCKET/mutation --receipt CONTROL/s3.json --region us-east-2
mutation-analysis import-s3-package --source s3://BUCKET/mutation/BATCH/PROJECT/ATTEMPT/transfer.json --destination data/experiments/mutation --region us-east-2
mutation-analysis batch select-anchors --spec BATCH.json --cutoff 2026-10-31T19:41:33Z --destination ANCHORS.json
mutation-analysis batch start --spec BATCH.json --anchors ANCHORS.json --profile tcc
mutation-analysis batch status --spec BATCH.json --profile tcc --watch
mutation-analysis batch logs --spec BATCH.json --worker worker-1 --profile tcc
mutation-analysis batch fetch --spec BATCH.json --destination data/experiments/mutation --profile tcc
```

The coordinator clones targets on the VMs, runs two independent queues, uploads
verified packages, cleans only attempt-owned resources after confirmation and
stops workers while preserving EBS. No local target clone is required for dispatch.
Reusable project recipes live in [projects/](projects/README.md). Publication of
Git commits and LFS objects is a separate operation.

Select anchors once before preparing project environments. The command discovers
each default branch and walks its observed HEAD through first parents, choosing
the first commit at or before the common UTC committer-date cutoff. It fetches
temporary commit metadata with tree filtering and creates no source checkout.
Without --cutoff it records the current instant once; an existing output is
reused without remote lookups. Reuse the recorded cutoff throughout the campaign.
The selection file can cover a superset of a batch's projects. Start requires
--anchors and applies the selected SHA only to the frozen config, preserving the
local template. Selection metadata travels with the plan and reproduction inputs.
Prepare dependencies for the selected version; changing the anchor does not
update pinned Docker build inputs automatically.

## Verify

From this directory, with the package installed or PYTHONPATH pointing here:

```sh
python -B -m unittest discover -s tests -v
python -B validate-native.py --output NEW-NATIVE-OUTPUT --python-image temporal-analysis-cosmic-ray-qualification:8.7.0 --java-image temporal-analysis-commons-csv-coverage:20260923-r1
```

The native gate requires 16 cases with zero skips, including package/import/
restoration for both languages. Use an executable Linux workspace, cached images
and prepared fixture dependencies. `--prepare-only` checks setup without native
execution and never grants validation. Windows Git fixtures need writable TEMP/TMP.

Guides: [protocol](../../docs/tracks/mutation/protocol-pt-br.md),
[operators](../../docs/tracks/mutation/operator-profiles-pt-br.md),
[execution](../../docs/tracks/mutation/optimized-flow-pt-br.md),
[decisions](../../docs/tracks/mutation/automatic-decisions-pt-br.md),
[reproduction](../../docs/tracks/mutation/reproducibility-pt-br.md),
[two workers](../../docs/tracks/mutation/two-vm-coordination-pt-br.md),
[campaign tracker](../../docs/tracks/mutation/controle-projetos-pt-br.md).
