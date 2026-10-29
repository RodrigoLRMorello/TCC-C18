# Two-VM pilot inputs

Prepared on 28 October 2026 for HTTPX and Commons CSV. Scientific inputs are
concrete and AWS authentication has now been confirmed. The live inventory and
two infrastructure alternatives are recorded in `infrastructure-plan.json`.
The user selected alternative A. Both workers and their IAM profile are now
provisioned, and authenticated SSH passed. The ignored `batch.local.json` binds
the private-key path and pinned host keys; `batch.pending.json` remains a
template without these operator paths. Both workers acknowledged dispatch and
published fresh heartbeats, advancing from baseline to qualification.
Both official collections were subsequently accepted, archived, imported and
restored on Linux without changing evidence. Read the
[closure and branch cleanup](../../../../docs/tracks/mutation/two-vm-pilot-validation-2026-10-29.md)
before preparing the next batch. The former progress states below document
preparation, not a currently running collection.

## Read this first

| File | Purpose |
|---|---|
| `batch.pending.json` | HTTPX on worker-1 and Commons CSV on worker-2, with new attempt identities. |
| `httpx.json`, `commons-csv.json` | Scientific configurations consumed by the existing coordinator. |
| `worker-1-launch.json`, `worker-2-launch.json` | Confirmed option A launch descriptors, with the pilot-only SSH group. |
| `harnesses/httpx/`, `harnesses/commons-csv/` | Portable build recipes and compressed source inputs. |
| `provenance.json` | Anchors, source archive verification and preserved adaptation references. |
| `inputs-manifest.json` | SHA-256 inventory of scientific inputs; excludes unresolved operator bindings. |
| `preparation.json` | Local checks, image digests and the explicit AWS readiness limit. |
| `infrastructure-plan.json` | Confirmed AWS resources, current credit snapshot, selected alternative and readiness. |
| `worker-trust-policy.json`, `worker-s3-policy.json` | Applied EC2 role trust and pilot-scoped S3 permissions, with validation/readback. |

After checkout, run `git lfs pull` before freezing inputs. `source.tar.gz` files
are actual Git archives of the selected commits, compressed and covered by LFS
attributes. They are build inputs, not historical results. The worker still
clones complete Git history on the VM for temporal analysis.

## Scientific scope

- HTTPX: `b5addb64f0161ff6bfe94c124ef76f6a1fba5254`, production root `httpx`,
  Python 3.11.17 and Cosmic Ray 8.7.0. Preserve the existing `not network`
  selection and the two documented HTTPcore 1.0.9 iterator-cleanup patches.
- Commons CSV: `33a8b59e82c49b10add9c40c771836a4d54788a9`, production root
  `src/main/java`, Maven 3.9.13, Java 21 and PIT 1.24.0. The original POM is used
  for baseline; the derived POM adds only PIT and its JUnit 5 integration.
  Upstream test exclusions stay unchanged. Maven runs offline during measurement.
- Both configurations use `automatic-decisions-v1`, one tool worker and the
  existing full/window protocol with three canonical official repetitions.
  No manual approval or responsible person is introduced.

Both configurations use container user `1000:1000`, matching the UID/GID read
through authenticated SSH on the new Ubuntu workers. This permits automatic
cleanup of test-created directories without root. The previous `65532:65532`
binding and configuration hashes are recorded in `provenance.json`; the input
inventory was regenerated before operational freezing.

The anchors and command selections preserve the already documented research
scope. This pilot creates new baseline, qualification, image and evidence;
it does not resume old sessions or inherit their acceptance.

## Build portability

Both Dockerfiles start from public, digest-pinned images; neither references
a local TCC or temporal-analysis image. Dependencies are prepared during build,
before measured execution. The HTTPX runtime pins come from the preserved
environment; the HTTPcore patch snapshot retains only the two applied file
diffs, with the original source snapshot hash in `provenance.json`.

The Commons CSV derived POM and runner preserve their behavior; the POM was
structurally compared with the anchor after removing only the PIT addition.
Copied text is normalized to LF; before/after hashes are recorded in provenance.
The build-time PIT dry run targets Lexer only to warm dependencies. It does
not reduce the official production scope or count as qualification.

The new image IDs must be captured and qualified on the VMs. Matching version
pins is not proof of image equivalence or successful original-suite execution.
Final reproduction uses the frozen tool images saved in research packages.

## Finish AWS bindings before launch

Authentication, account, bucket, region, AMI, subnet, restricted security group,
key-pair name and regional quota were checked through AWS. Choose an alternative
from `infrastructure-plan.json`, confirm the SSH source and private-key path,
create the worker role/profile, then fill both launch files. Existing resources
were confirmed before provisioning; alternative A was selected by the user.

The recommended alternative is two new `m7i-flex.large` instances, each with
2 vCPUs, 8 GiB RAM and an encrypted 60 GiB gp3 root disk. The disk proposal
leaves room for Docker build layers, native evidence and the frozen image
before verified upload/cleanup; it is not a measured corpus-wide requirement.
The alternative uses `c7i-flex.large` with 4 GiB for Java and saves about
USD 0.26 per 24 hours for the pair. See the preparation record for estimates
and their exclusions. The historical stopped instance is not modified.

The proposed role/profile name is `tcc-c18-mutation-pilot-worker`. Its object
permissions cover only this pilot's data/control prefixes. Bucket metadata
listing is permitted on the dedicated research bucket, including without a
prefix condition, so missing-object `HEAD` requests can return 404. This also
allows listing other key names in that bucket; it does not grant reading or
changing their contents. No object deletion or EC2/IAM management is granted.
Create the role with `worker-trust-policy.json`, attach `worker-s3-policy.json`
as an inline policy, and add the role to an instance profile of the same name.
The role/profile was created and the attached policy was read back and compared
with the validated local document. A dedicated SSH group was created for the
current operator `/32`, preserving the historical group and stopped instance.
The Git-provided `ssh-keyscan` was used because Windows OpenSSH 9.5's scanner
failed KEX negotiation. Each Ed25519 key was checked against authenticated EC2
console fingerprints; strict host checking remains enabled in SSH and SCP.

Copy `batch.pending.json` to `batch.local.json` and set each `ssh_key` to its
existing private-key path outside this repository. Do not copy the private
key here. Confirm that its public key matches the EC2 key pair. Alternatively,
replace `launch` with a confirmed existing `instance_id`, according to the
coordinator contract. Do not execute the pending draft.

Before launch, freeze a new snapshot using the actual bindings, not the local
preparation preview. If a real S3 plan already uses the same batch identity
with different bytes, select a new batch ID. Keep the policy and three official
repetitions unchanged when configuring the infrastructure.

From the project root with the CLI installed:

```sh
mutation-analysis batch start --spec tools/mutation-analysis/aws/pilot-2026-10-28/batch.local.json --profile tcc
mutation-analysis batch status --spec tools/mutation-analysis/aws/pilot-2026-10-28/batch.local.json --profile tcc --watch
mutation-analysis batch fetch --spec tools/mutation-analysis/aws/pilot-2026-10-28/batch.local.json --destination data/experiments/mutation --profile tcc
```

The pilot has already been dispatched; use observation commands, not a new
start. If the entry point is not installed, PowerShell can run the same CLI
from source without installing another environment:

```powershell
$env:PYTHONPATH = (Resolve-Path tools/mutation-analysis).Path
python -B -m mutation_analysis batch status --spec tools/mutation-analysis/aws/pilot-2026-10-28/batch.local.json --profile tcc --watch
python -B -m mutation_analysis batch logs --spec tools/mutation-analysis/aws/pilot-2026-10-28/batch.local.json --profile tcc --worker worker-1
python -B -m mutation_analysis batch logs --spec tools/mutation-analysis/aws/pilot-2026-10-28/batch.local.json --profile tcc --worker worker-2
```

The frozen operational snapshot is under
`qualification-artifacts/mutation-batches/mutation-pilot-2026-10-28/`.
It contains the exact dispatch-time documentation. Later updates to this
preparation record do not change that snapshot; changing inputs for another
execution requires a new batch identity.

Check source/version bindings, both worker heartbeats, automatic decisions,
verified upload, serial import, restoration, scoped cleanup and final stopped
instances. A preview snapshot or Dockerfile check does not demonstrate these
real EC2 behaviors.

See the [preparation record](../../../../docs/tracks/mutation/two-vm-pilot-preparation-2026-10-28.md)
and [coordinator guide](../../../../docs/tracks/mutation/two-vm-coordination-pt-br.md).
