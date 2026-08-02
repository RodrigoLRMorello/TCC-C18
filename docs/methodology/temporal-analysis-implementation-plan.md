# Temporal Analysis Pilot Implementation Plan

## 1. Purpose

This plan implements the pilot defined in
[`temporal-analysis-pilot.md`](temporal-analysis-pilot.md).

The implementation must prove the complete path:

```text
candidate repository family
    -> draft manifest
    -> qualified environment
     -> locked manifest
     -> mined history
     -> temporal scopes
     -> controlled source-to-native mappings
     -> 30 window-specific conditions
    -> one accepted execution per condition
     -> tool-specific normalization
     -> derived-from-full cross-checks
     -> final CSV datasets
     -> integrity validation
     -> provisional-margin and workload evaluation
     -> pilot summary
```

The pilot implementation is intentionally bounded to two repository families
and four derived experimental units. It does not require statistical
repetitions, distributed workers, longitudinal analysis, or optimal-window
prediction.

---

## 2. Selected vertical slices

| Slice | Unit role | Tool path | Primary output |
|---|---|---|---|
| Java coverage | General snapshot of the selected Java repository | JaCoCo | `coverage-results.csv` |
| Python coverage | General snapshot of the selected Python repository | coverage.py | `coverage-results.csv` |
| Java mutation | General snapshot of the selected Java repository | PIT | `mutation-results.csv`, `mutation-metrics.csv` |
| Python mutation | General snapshot of the selected Python repository | MutPy, or an accepted alternative | `mutation-results.csv`, `mutation-metrics.csv` |
| Java SFL | Defects4J revision from the same Java repository | Jaguar plus shared metric calculator | `sfl-results.csv`, `sfl-metrics.csv` |
| Python SFL | BugsInPy revision from the same Python repository | CharmFL plus shared metric calculator | `sfl-results.csv`, `sfl-metrics.csv` |

This plan freezes the ordered candidate queues, not a final repository family.
Exact selected families, SHAs, benchmark revisions, and installed versions are
locked after compatibility qualification and before accepted window runs.

---

## 3. Implementation approach

Two implementation sequences are viable.

### 3.1. Vertical slices

Implement one complete path at a time:

1. shared manifests and artifacts;
2. Java and Python coverage;
3. Python mutation compatibility spike;
4. Java and Python mutation;
5. Java and Python SFL;
6. consolidated CSV validation and pilot summary.

This sequence exposes environment and normalization problems as soon as the first tool runs and is the recommended sequence for the pilot.

### 3.2. Shared layers first

Implement every manifest, adapter abstraction, runner, normalizer, and validator before integrating real repositories.

This may reduce later refactoring, but it delays the first end-to-end result and creates more infrastructure than the pilot needs.

The implementation must remain compatible with either sequence, but no generic abstraction should be created until at least two real adapters need it.

---

## 4. Minimal architecture

```text
CLI
 |
 +-- manifest loader
 +-- OCI execution controller
 |     +-- immutable image resolver
 |     +-- disposable workspace and dependency-bundle manager
 |     +-- mount, network, resource, and environment policy validator
 |
 +-- preflight commands
 +-- PyDriller history miner
 +-- temporal-scope builder
 +-- source-to-native entity mapper
 +-- execution-matrix builder
 +-- thin tool adapters
 |     +-- JaCoCo
 |     +-- coverage.py
 |     +-- PIT
 |     +-- MutPy / Cosmic Ray / mutmut
 |     +-- Jaguar
 |     +-- CharmFL
 |
 +-- raw artifact collector
 +-- attempt state machine and condition lock manager
 +-- CSV normalizers
 +-- CSV and integrity validators
 +-- provisional-margin evaluator
 +-- pilot summary
```

Workflow state is represented by immutable manifests, per-attempt metadata, raw artifacts, and CSV validation rows. SQLite is not required for this pilot. The CLI orchestrates conditions and containers; it is not a long-running service.

Manifest validation, read-only Git mining, scope construction, mapping,
normalization, validation, and summary generation may execute as controlled host
code. Dependency installation, build, tests, coverage, mutation testing,
benchmark commands, and SFL collection must execute through the OCI controller.

Every command must accept explicit manifest and artifact paths. No command may depend on a developer-specific absolute path.

The CLI receives the runtime repository root and artifact root, but normalized
datasets store only relative paths. Repository source, test, and repository-owned
configuration paths resolve against the frozen repository root. Raw,
normalized, validation, log, report, and other generated-artifact paths resolve
against the artifact root. Serialize `/` separators and reject absolute paths,
drive prefixes, URI schemes, backslashes, empty segments, `.` segments, `..`
segments, and any resolved or symlink-resolved target outside its declared root.
Repository URLs and command strings are not path fields.

---

## 5. Proposed repository structure

```text
tools/
  temporal-analysis/
    pyproject.toml
    commands/
      temporal-analysis.py
    temporal_analysis/
      cli.py
      manifests.py
      artifacts.py
      state.py
      locking.py
      containers.py
      failures.py
      mining.py
      scopes.py
      mappings.py
      operators.py
      margins.py
      adapters/
        coverage/
        mutation/
        sfl/
      normalization/
      validation/
    tests/
      fixtures/
      unit/
      integration/

containers/
  temporal-analysis/
    java/
    python/
    defects4j/
    bugsinpy/
```

Only directories required by an implemented slice should be created. Generated workspaces, raw tool reports, caches, and result CSVs remain outside version control by default.

---

## 6. Command surface

Use one entry point with a small set of subcommands:

```text
temporal-analysis pilot preflight --manifest <path> --artifacts <path>
temporal-analysis pilot mine --manifest <path> --artifacts <path>
temporal-analysis pilot build-scopes --manifest <path> --artifacts <path>
temporal-analysis pilot plan --manifest <path> --artifacts <path>
temporal-analysis pilot run --manifest <path> --artifacts <path> --condition-id <id> --attempt-kind <kind>
temporal-analysis pilot normalize --manifest <path> --artifacts <path> --attempt-id <id> [--supersedes-normalization <id>]
temporal-analysis pilot validate-attempt --manifest <path> --artifacts <path> --attempt-id <id> --normalization-id <id>
temporal-analysis pilot accept --manifest <path> --artifacts <path> --attempt-id <id> --validation-id <id>
temporal-analysis pilot validate --manifest <path> --artifacts <path>
temporal-analysis pilot summarize --manifest <path> --artifacts <path>
```

`plan` writes the 30 expected conditions without invoking a tool. `run` invokes
one tool once for the exact planned condition. Unit, track, window, tool, and
configuration are loaded from that condition and cannot be overridden on the
command line. It must not create statistical repetitions.

Every window is applied by its tool adapter before execution. `normalize` reads
the corresponding window-specific raw artifact. After the five real executions
for a unit and track validate, the normalizer may derive restricted views from
the `full` artifact only to produce cross-check evidence.

`preflight` routes every repository-controlled command through the OCI
controller. `run` must refuse direct host execution. It creates one fresh
container for one attempt, applies the locked policy, captures the execution
record, removes the container after artifact collection, and stops at
`tool-completed`. `normalize`, `validate-attempt`, `accept`, `validate`, and
`summarize` never invoke repository commands.

The adapter receives canonical source paths, never an unvalidated package or
namespace shortcut. Before invoking a tool, it materializes and hashes the
source-to-native mapping and the exact native filter configuration.

---

## 7. Phase 0: draft and lock execution inputs

Create a draft manifest containing the two ordered language queues and unit
templates. Qualification selects one family per language and materializes the
four derived units. Accepted executions require a locked manifest version with
exactly four units and no unresolved execution fields.

The locked manifest contains `manifest_sha256`. To compute it, remove only that
field from the complete validated manifest, convert the remaining JSON-compatible
YAML value to UTF-8 canonical JSON, sort object keys lexicographically, preserve
array order and native JSON scalar types, remove insignificant whitespace, and
apply SHA-256. Reject duplicate keys, custom YAML tags, and non-JSON values.
Comments, indentation, and YAML quoting style do not affect the hash. Every CSV
`manifest_hash` field stores this same lowercase hexadecimal value.

The queue is part of the protocol:

```yaml
candidate-queue-version: pilot-v1
candidate-queue-sha256: <computed-from-candidate-queues>
candidate-queues:
  java:
    - { rank: 1, family-id: Csv, repository: apache/commons-csv, benchmark: Defects4J }
    - { rank: 2, family-id: Jsoup, repository: jhy/jsoup, benchmark: Defects4J }
    - { rank: 3, family-id: Codec, repository: apache/commons-codec, benchmark: Defects4J }
  python:
    - { rank: 1, family-id: tornado, repository: tornadoweb/tornado, benchmark: BugsInPy }
    - { rank: 2, family-id: luigi, repository: spotify/luigi, benchmark: BugsInPy }
    - { rank: 3, family-id: scrapy, repository: scrapy/scrapy, benchmark: BugsInPy }
```

Compute `candidate-queue-sha256` from the UTF-8 canonical JSON representation
of `candidate-queues`, using sorted object keys and no insignificant whitespace.
Reordering, removing, or adding a candidate requires a human-approved protocol
amendment. Resolving a candidate to `failed` or `selected` does not alter the
queue hash.

The manifest root freezes the global CSV contract:

```yaml
csv_contract_version: 1
csv_contract_specification: docs/methodology/temporal-analysis-pilot.md#12-final-csv-datasets
```

This one version covers every final dataset schema and the shared serialization
rules. Increment it when any column name, order, type, meaning, null rule,
numeric rule, or serialization rule changes. Do not create independent dataset
schema versions for the pilot.

The manifest root must also contain the provisional decision rules:

```yaml
quality-margins-sha256: <computed-when-the-manifest-is-locked>
quality-margins:
  version: pilot-v1
  specification: docs/methodology/temporal-analysis-pilot.md#14-provisional-quality-margins-and-workload-benefit
  coverage:
    maximum-absolute-loss-pp: 5
    minimum-relative-retention: 0.90
  mutation:
    maximum-absolute-loss-pp: 5
    minimum-relative-retention: 0.90
    operator-family-minimum-mutants: 20
    operator-family-maximum-absolute-loss-pp: 10
    operator-family-minimum-relative-retention: 0.80
  sfl:
    require-all-ground-truth-entities: true
    preserve-top-10-when-full-is-top-10: true
    maximum-best-rank-loss: 5
    maximum-exam-increase-pp: 5
  minimum-workload-reduction: 0.20
```

Compute `quality-margins-sha256` from the UTF-8 canonical JSON representation
of the `quality-margins` value, using lexicographically sorted object keys and
no insignificant whitespace. Agents must verify the hash and read the values
from the manifest; threshold literals must not be repeated inside adapters,
normalizers, or validators.

The Python mutation-tool policy is also frozen at the manifest root:

```yaml
python-mutation-tool-policy-sha256: <computed-when-the-manifest-is-locked>
python-mutation-tool-policy:
  version: pilot-v1
  gate: binary
  candidates:
    - mutpy
    - cosmic-ray
    - mutmut
  require-all-adapter-contract-items: true
  accept-first-complete-pass: true
```

Compute its SHA-256 value from the canonical JSON representation using the same
rules as the quality-margin block. The candidate order is normative. Agents
must not reorder candidates or choose a tool from runtime, mutation score, or
other result-dependent evidence.

Freeze the exploratory equivalent-mutant review policy in the same manifest:

```yaml
equivalent-mutant-review-policy-sha256: <computed-when-the-manifest-is-locked>
equivalent-mutant-review-policy:
  version: pilot-v1
  sampling-frame: unique-full-survivors
  base-sample-size-per-language: 30
  strata:
    - operator-family
    - earliest-containing-scope
  within-stratum-order: sha256
  independent-reviewers: 2
  reviewer-categories:
    - equivalent
    - non-equivalent
    - uncertain
  adjudicated-categories:
    - equivalent
    - non-equivalent
    - unresolved
  affects-pilot-quality-gate: false
  calculate-pilot-adjusted-score: false
```

Hash the canonical JSON value using the same manifest rules. The sampling frame,
cap, strata, allocation method, and selection key are fixed before any accepted
mutation result is inspected.

Freeze the execution environment policy at the manifest root:

```yaml
execution-environment-policy-sha256: <computed-when-the-manifest-is-locked>
execution-environment-policy:
  version: pilot-v1
  orchestration-state: file-based
  repository-command-runtime: oci-container
  immutable-image-digest-required: true
  container-user: non-root
  privileged: false
  mount-runtime-socket: false
  expose-host-credentials: false
  workspace: disposable-per-attempt
  writable-mounts:
    - disposable-workspace
    - current-attempt-staging
  dependency-preparation-network: enabled-recorded
  accepted-execution-network: none
  accepted-execution-cache: isolated-copy-from-verified-bundle
  timezone: UTC
  locale: C.UTF-8
  accepted-attempt-concurrency-per-machine: 1
  tool-build-test-parallelism: 1
  random-seed-when-supported: 0
  unsupported-seed-value: not-applicable
  machine-fingerprint-fields:
    - operating-system
    - kernel
    - cpu-model
    - logical-processor-count
    - total-memory-bytes
  fresh-container-per-attempt: true
  resource-limits-required: true
  condition-lock-stale-after-seconds: 300
  automatic-stale-lock-recovery: same-host-dead-owner-only
```

Hash the canonical JSON value using the same manifest rules. Per-environment
image digests, dependency-bundle hashes, and numeric CPU, memory, process, and
timeout limits are resolved during qualification and are required in the locked
manifest. Tags without digests are descriptive only and cannot identify an
accepted execution environment.

The machine fingerprint is descriptive evidence, not a hardware eligibility
gate. Record its canonical JSON and SHA-256 in `container-execution.json`. Run
only one accepted attempt at a time on a machine. Every adapter must request
parallelism `1` from the tool, build, and test commands. Use seed `0` when the
tool or test runner exposes a supported seed option; otherwise record
`not-applicable` in JSON and an empty value in CSV fields governed by the global
null rule.

The one descriptive execution duration is the wall-clock interval from
immediately before the adapter invokes the declared repository command inside
the prepared container until that native process exits. It includes builds and
tests launched by that command and excludes dependency preparation, container
creation, artifact collection, normalization, validation, and summarization.
The declared timeout covers the same interval.

Minimum unit fields:

```yaml
id: general-java-pilot
repository-family-id: java-pilot-repository
role: general
sibling-unit-id: benchmark-java-defect
kind: general
language: java
repository-url: <candidate-repository-url>
anchor-sha: <resolve-at-start-of-preflight>
committer-date-utc: <resolve-at-start-of-preflight>
runtime-version: <freeze-after-preflight>
build-command: <freeze-after-preflight>
test-command: <freeze-after-preflight>
container:
  environment-family: <freeze-after-preflight>
  image-digest: <freeze-after-preflight>
  dependency-bundle-sha256: <freeze-after-preflight>
  cpu-limit: <freeze-after-preflight>
  memory-limit: <freeze-after-preflight>
  process-limit: <freeze-after-preflight>
  timeout-seconds: <freeze-after-preflight>
source-paths: []
test-paths: []
tracks:
  - coverage
  - mutation
```

Benchmark units use the same `repository-family-id`, point back to their general
sibling, and replace `anchor-sha` with the benchmark ID plus buggy and fixed
revisions.

Reject manifests with:

- a missing, duplicate, or non-contiguous candidate rank;
- a candidate queue that differs from the declared queue version;
- a missing repository or benchmark identifier;
- a date without a timezone;
- `author_date`;
- duplicate unit IDs;
- a repository family without exactly one general and one benchmark-defect unit;
- sibling units with different languages or repository identities;
- unsupported language and adapter combinations;
- missing source, test, build, or tool fields required by an enabled track;
- a missing, unknown, or unhashed provisional-margin version;
- provisional-margin values that differ from the declared `pilot-v1` block;
- a missing, unhashed, reordered, or modified Python mutation-tool policy;
- a missing, unhashed, or modified equivalent-mutant review policy;
- a missing, unhashed, or modified execution-environment policy;
- a container image identified only by tag, a missing dependency-bundle hash,
  or an unresolved resource limit in a locked manifest.

### Completion criteria

- both candidate queues and the unit templates parse successfully;
- the manifest has a content hash;
- every unresolved draft field is explicit;
- qualification can run from the draft manifest;
- the provisional-margin block has version `pilot-v1` and a verified content
  hash;
- the Python mutation-tool policy has version `pilot-v1`, the declared order,
  and a verified content hash;
- the equivalent-mutant review policy has version `pilot-v1` and a verified
  content hash;
- the execution-environment policy has version `pilot-v1` and a verified
  content hash;
- no accepted window execution can start before a locked manifest with no
  unresolved required field and exactly four selected units exists.

---

## 8. Phase 1: artifact and attempt contract

Each condition has one directory and zero or more attempt directories:

```text
<artifacts>/<manifest-hash>/<unit-id>/<track>/<window>/
  condition.json
  accepted.json
  attempts/
    <attempt-id>/
      attempt.json
      current-state.json
      transitions/
      container-execution.json
      stdout.log
      stderr.log
      checksums.sha256
      raw/
      normalized/<normalization-id>/
      validation/<validation-id>/
```

`accepted.json` does not exist until acceptance. It is an immutable pointer to
the accepted `attempt_id`, validation hash, and acceptance timestamp. Create it
with an atomic exclusive operation; never select an attempt by modification
time, directory order, or apparent metric quality.

`attempt.json` is immutable after creation and contains `condition_id`,
`attempt_id`, attempt kind, reason, manifest and configuration hashes, command,
window, controlled-mapping hash, native filter hash, and the coverage-inventory
hash when applicable. It also freezes an `artifacts` array before execution.
Each entry has exactly `role`, artifact-root-relative `path`, `producer_stage`,
`media_type`, and boolean `required`. Paths are unique and applicable roles are
chosen from the adapter contract, including container evidence, standard output
and error, native reports or sessions, test results, coverage, mutation,
spectra, benchmark patches, and executed configuration. A non-applicable role
may be omitted, but no later stage may consume an undeclared artifact.

Native tool exit codes and CLI stage exit codes are distinct fields. At
`tool-completed`, `checksums.sha256` becomes the immutable checksum manifest for
every declared artifact that is present. It uses lowercase SHA-256, two ASCII
spaces, and the artifact-root-relative path, with entries sorted by path; it
does not include itself. Each required artifact must exist exactly once and
have exactly one matching checksum. An absent optional artifact has no checksum.
A missing required artifact, duplicate path, extra checksum entry, missing
checksum for a present artifact, or hash mismatch blocks the transition.
Undeclared files may be retained for diagnosis but cannot support normalization,
validation, or acceptance. No separate `artifacts.csv` or `artifacts.json` is
created.

`container-execution.json`, logs, raw reports, normalized files, and validation
files remain under the same attempt. A normalization revision records the exact
declared artifact roles, paths, and hashes it consumed and
`source_artifact_set_sha256`, computed from the canonical JSON array of those
entries sorted by path, with sorted object keys and no insignificant whitespace.
Outputs created after `tool-completed` retain their own hashes in their immutable
normalization, validation, or transition metadata; they are never added
retroactively to `attempt.json` or the root `checksums.sha256`.

Identifiers use distinct namespaces. `condition_id` is `cnd-` plus the full
SHA-256 of canonical JSON containing the manifest hash, unit, track, window,
tool, and configuration hash. Attempt, normalization, and validation IDs use
`att-`, `norm-`, and `val-` plus UUIDv4 respectively. An ID is never reused,
even when its stage fails.

Allowed successful state progression:

```text
started -> tool-completed -> normalized -> validated -> accepted
```

Allowed terminal failure states are:

```text
failed-environment
failed-infrastructure
failed-tool
invalid-result
blocked
```

Transition preconditions are:

| Transition | Required evidence |
|---|---|
| `started -> tool-completed` | Container and native command ended as expected; the declared inventory and exact checksum set reconcile, all required artifacts exist, and every present artifact hash matches |
| `tool-completed -> normalized` | Explicit normalization revision completed only from declared, checksummed raw artifacts and recorded their exact canonical source-artifact set |
| `normalized -> validated` | Exact normalization revision passed all mandatory attempt-level validators |
| `validated -> accepted` | Validation hash still matches, condition lock is held, and no accepted pointer exists |

A tool, environment, or infrastructure failure enters its corresponding
terminal state. `invalid-result` is used only when preserved raw evidence is
semantically invalid and cannot be repaired by normalization. A normalizer
implementation or schema defect preserves a failed validation revision without
terminating the raw attempt, allowing explicit normalization supersession before
acceptance.

Each successful transition writes an immutable, sequentially numbered JSON
record under `transitions/` and then atomically replaces `current-state.json`.
A stage failure preserves its logs and temporary output but leaves the attempt
at its last successfully committed state unless it reaches a declared terminal
failure state. Stage outputs are written to a temporary sibling directory and
atomically renamed only after their hashes are complete.

Attempt kinds are `primary`, `technical-retry`, and `diagnostic`. `primary` is
the first execution of a condition. `technical-retry` requires a prior terminal
technical failure and is limited to one per condition. `diagnostic` requires an
explicit current human instruction and a reason in `attempt.json`; no approval
artifact or approval metadata is stored. Every retry receives a new attempt ID
and never overwrites the prior attempt. A second technical failure blocks the
condition.

When the declared repository command exceeds its wall-clock timeout, terminate
it, preserve the available evidence, and enter `failed-tool`. If the controller
cannot enforce or record the timeout, enter `failed-infrastructure`. Either case
permits at most one `technical-retry` with the same locked manifest,
configuration, command, limits, seed, and parallelism. The retry receives a new
attempt ID.

`run` acquires an exclusive condition lock before creating an attempt and
refuses to start when another non-terminal attempt exists. It releases the lock
after committing `tool-completed` or a terminal failure. `accept` reacquires the
same lock, requires `validated`, verifies that no `accepted.json` exists, and
creates the pointer atomically. The first validated primary or technical-retry
attempt may be accepted without a separate human decision. Replacing an
existing accepted pointer is prohibited; a written human decision must create a
new manifest or declared amendment workflow rather than overwrite it.

Agents use this single stop matrix. It defines pauses without creating separate
approval metadata or a history of past decisions.

| Event | Automatic action | Stop for human decision? |
|---|---|---|
| Candidate stage fails after its one allowed environment correction | Preserve evidence and continue with the next declared candidate or defect | No |
| Candidate queue is exhausted or a required track becomes `blocked` or `invalid` | Stop accepted work in the affected scope and emit `no-go` | Yes, only to amend or end the protocol |
| Same-host stale lock has a confirmed dead owner | Recover it under the declared lock rule | No |
| Lock owner is foreign or cannot be verified | Preserve the lock and return exit code `7` | Yes |
| Primary or technical-retry attempt validates and no accepted pointer exists | Accept through the normal atomic flow | No |
| An accepted result would be replaced or a diagnostic attempt disagrees | Preserve every attempt and block the condition | Yes |
| Candidate/tool order, scope, tests, margin, or mandatory rule would change | Leave the active manifest unchanged | Yes, through a new manifest or amendment |
| Final execution and six track statuses are available | Generate the deterministic readiness proposal | Yes, for the final `go` or `no-go` decision |

The lock record contains condition ID, operation, process ID, hostname,
acquisition time, and heartbeat. Automatic recovery is allowed only after 300
seconds without a heartbeat when the owner is on the same host and its process
no longer exists. A foreign-host or unverifiable lock requires a human decision
and exit code `7`. The artifact root must be on a filesystem that passes a
preflight probe for exclusive creation and atomic rename; otherwise execution is
blocked.

`normalize` requires an explicit `attempt_id` and creates an immutable
`normalization_id`. `validate-attempt` requires both the attempt and exact
normalization IDs and creates an immutable `validation_id`. Repeating a
successful stage with identical input and implementation hashes is a no-op. If
validation exposes a correctable normalizer defect before acceptance, a new
normalization revision must explicitly name the superseded normalization; the
old output and failed validation remain preserved. No processing revision is
allowed after acceptance. `accept` binds the attempt, normalization, and
validation IDs in `accepted.json`. Consolidated `validate` does not substitute
for `validate-attempt`, and `summarize` reads only valid accepted pointers.

Stable CLI exit codes are:

| Code | Meaning |
|---:|---|
| `0` | Requested stage completed, or an identical completed stage was an idempotent no-op |
| `2` | Invalid CLI usage, manifest, identifier, or artifact path |
| `3` | State precondition, lock, duplicate, or hash conflict |
| `4` | Environment or infrastructure failure |
| `5` | Repository tool or test command failure |
| `6` | Invalid raw, normalized, mapping, schema, or validation result |
| `7` | Blocked condition or required human decision |

Normalize all attempts into `pilot-runs.csv` with one row per attempt:

```text
condition_id
attempt_id
attempt_kind
manifest_hash
configuration_hash
current_status
created_at_utc
machine_fingerprint_sha256
parallelism
random_seed
tool_started_at_utc
tool_completed_at_utc
execution_duration_seconds
native_exit_code
last_cli_exit_code
normalization_id
validation_id
is_accepted
accepted_at_utc
attempt_artifact_path
attempt_artifact_sha256
```

The row is derived from immutable attempt and transition records. Empty
processing IDs mean that the stage has not completed; they are not inferred
from directory timestamps. `parallelism` is `1`. `random_seed` is `0` when the
tool supports a seed and empty otherwise. `execution_duration_seconds` is the
exact monotonic-clock duration for the declared command boundary and must
reconcile with the recorded start and completion timestamps within clock
resolution.

### Completion criteria

- artifacts and immutable transitions survive success, failure, and interruption;
- every repository-controlled attempt has a conforming container-execution
  record and no undeclared mount, network access, or host credential exposure;
- state transitions reject skips, reversals, and changes after acceptance;
- concurrent creation or acceptance for one condition is prevented by an
  exclusive lock and atomic filesystem operations;
- a duplicate accepted condition is rejected;
- every final result row references its `condition_id` and accepted `attempt_id`;
- interrupted stages resume from the last committed state without rerunning a
  completed tool execution;
- every real temporal window has its own planned condition rather than being
  treated as a retry.

### 8.1. Execution-plan contract

`plan` writes `execution-plan.csv` with exactly 30 rows:

```text
condition_id
manifest_hash
repository_family_id
unit_id
unit_role
language
track
tool
window
tool_scope_mapping_sha256
filter_config_sha256
coverage_inventory_sha256
configuration_hash
status
```

`configuration_hash` covers the locked manifest, adapter configuration,
controlled-mapping hash, native filter hash, and, for coverage conditions, the
coverage-inventory hash. `coverage_inventory_sha256` is empty for non-coverage
conditions. `run` must reject a condition when any applicable supplied hash
differs from the planned value.

The condition identifier is deterministic for the locked manifest. The plan
must reject an invalid role/track pair, duplicate condition, missing window, or
any `repetition` dimension. Diagnostic and technical-retry attempts refer to
the same condition ID and differ only by attempt ID and attempt kind.

Condition status is distinct from attempt state and is limited to `planned`,
`active`, `accepted`, or `blocked`. It is derived from locks, terminal attempts,
and `accepted.json`; it must not be updated from directory modification time.

---

## 9. Phase 2: environment preflight

Implement thin preflight scripts for candidate repository families:

- Maven or Gradle plus the Java test framework on the candidate general unit;
- Python plus pytest on the candidate general unit;
- the candidate Defects4J defect from the same Java repository;
- the candidate BugsInPy defect from the same Python repository;
- JaCoCo and coverage.py report generation;
- PIT target discovery;
- MutPy compatibility target;
- Jaguar and CharmFL input compatibility.

Before a repository command starts, the OCI controller must verify the runtime,
image digest, non-root user, mount allowlist, network mode, resource limits, and
absence of host credentials and runtime-socket mounts. A policy violation is an
environment failure, not a repository result.

Process the queues in rank order and run these stages:

| Stage | Required evidence | Final failure consequence |
|---|---|---|
| `screening-recheck` | Current age, activity, language, test evidence, benchmark membership, and build files | Reject family |
| `snapshot-lock` | Default branch, full head SHA, and UTC `committer_date` | Reject family |
| `oci-environment` | Runtime version, immutable image digest, non-root identity, allowed mounts, network modes, and enforced resource limits | Block affected environment |
| `dependency-preparation` | Recorded resolution commands, complete dependency versions, and content-addressed bundle | Reject family if dependencies cannot be frozen |
| `general-baseline` | Offline dependency materialization from the verified bundle, build, original tests, and machine-readable coverage | Reject family |
| `mutation-contract` | Bounded target, operator opportunities, tool invocation, and parseable native result | Reject family |
| `defect-enumeration` | Ordered active defects and patch/trigger metadata from the pinned benchmark | Reject family if none are eligible |
| `benchmark-reproduction` | Buggy trigger failure, required passing tests, and fixed behavior | Try the next ordered defect |
| `sfl-contract` | Parseable spectrum, ground-truth mapping, and temporal-filter capability | Try the next ordered defect |
| `family-lock` | General and benchmark units pass under one repository identity | Select family |

Only `benchmark-reproduction` and `sfl-contract` advance to the next defect.
Failure in an earlier family-level stage rejects the family. For a failed
stage, permit at most one correction attempt only when it changes environment
configuration without changing source behavior or the original test suite.
After a final family failure, continue with the next rank. If all ranks fail,
emit a blocked selection result and stop accepted runs for that language.

For a general unit, preflight executes the complete baseline through the
coverage adapter and preserves the report as qualification evidence. For a
benchmark-defect unit, preflight executes the trigger and required passing
tests through the corresponding SFL adapter and preserves its spectrum as
qualification evidence. These artifacts do not count as accepted window
results.

Dependency preparation runs in a disposable container with recorded network
access and produces a verified bundle. Every later preflight command and every
accepted execution starts with networking disabled and an isolated writable
copy seeded from that bundle. A missing dependency must fail rather than trigger
an undeclared download. No writable workspace or cache is reused between
accepted attempts.

Capture:

- language, candidate rank, family ID, and queue hash;
- preflight stage and attempt number;
- stage status (`pending`, `passed`, `failed`, `not-reached`, or `blocked`);
- normalized failure code and final family decision;
- source and test paths;
- build and test commands;
- OCI runtime version, image digest, effective user, network mode, mounts,
  resource limits, dependency-bundle hash, and cleanup status;
- runtime and dependency versions;
- tool versions;
- expected baseline status;
- benchmark trigger and patch evidence;
- qualification coverage report or benchmark spectrum;
- failure category and logs.

Normalize this evidence into `repository-qualification.csv` with these columns:

```text
qualification_id
queue_version
queue_sha256
language
candidate_rank
repository_family_id
repository_url
benchmark
benchmark_project_id
benchmark_bug_id
stage
attempt
status
failure_code
message
evidence_path
evidence_sha256
oci_runtime
image_digest
dependency_bundle_sha256
container_execution_path
container_execution_sha256
checked_at_utc
```

Rows are sorted by language, candidate rank, stage order, benchmark bug ID, and
attempt. Fields that do not yet apply, such as `benchmark_bug_id` during
`screening-recheck`, remain empty. After a family is selected, emit one
`stage=queue-disposition`, `attempt=0`, `status=not-reached` row for each
later-ranked candidate; do not create artificial stage-attempt rows for work
that did not run.

### Completion criteria

- both general units pass their original tests;
- both benchmark-defect units reproduce their declared trigger behavior;
- every tool can either parse its required input or produce a classified incompatibility;
- the selected family is the first ranked family that passed every required
  family stage;
- every attempted stage and correction has immutable evidence and one
  qualification row;
- later-ranked candidates are `not-reached` after a family is selected;
- both units from each repository family satisfy the qualification contract;
- incompatible repository families are replaced as a complete language pair;
- every repository-controlled preflight command ran under the frozen OCI policy
  and its container execution record validates;
- each selected unit has a verified dependency bundle and immutable image
  digest;
- exact identities, SHAs, revisions, and versions are frozen in a locked
  manifest before accepted runs.

---

## 10. Phase 3: historical mining

Implement a PyDriller service that writes a deterministic CSV of relevant history.

Minimum columns:

```text
unit_id
commit_sha
first_parent_sha
parent_shas
parent_count
first_parent_distance
committer_date_utc
is_merge
change_type
old_path
new_path
file_category
rename_similarity
lines_added
lines_deleted
```

Add modified line and method fields only when they are reliable for the selected repository.

`parent_shas` is a compact canonical JSON array in the parent order stored by
Git. For a root commit, use an empty `first_parent_sha`, `parent_shas=[]`,
`parent_count=0`, and `first_parent_distance` equal to its distance from the
anchor. Set `is_merge=true` exactly when `parent_count > 1`.

Required behaviors:

- start at the frozen anchor and follow only the first parent to the root;
- compare ordinary commits with their first and only parent;
- compare merge commits only with their first parent;
- compare the root commit with the empty Git tree;
- preserve every parent SHA even though only the first parent controls traversal
  and diff generation;
- assign `first_parent_distance=0` to the anchor and increment it by one for
  every traversed first-parent edge;
- reject a shallow history or missing first-parent object rather than accepting
  an incomplete chain;
- traverse the complete required first-parent chain before applying temporal
  filters, without stopping on a non-monotonic `committer_date`;
- normalize paths;
- detect renames with a fixed 50% similarity threshold and retain the complete
  previous-path provenance to the anchor path;
- treat a copied file as a new lineage at the copy commit and do not inherit the
  source file's earlier temporal history;
- exclude deleted files from the anchor scope;
- reject `author_date`;
- sort deterministically.

The implementation may use PyDriller for commit and modification extraction
and Git plumbing for first-parent enumeration or diff verification. Regardless
of the internal API, the emitted history must match the Git semantics above.
Fast-forward integration has no separately recorded integration timestamp and
therefore retains the individual commits and their own `committer_date` values.

### Completion criteria

- the same frozen input produces byte-identical normalized CSV;
- the emitted commit sequence exactly matches Git's first-parent sequence from
  the frozen anchor;
- the chain reaches the root without a shallow boundary or missing parent;
- ordinary, merge, and root diffs match their declared comparison trees;
- the canonical parent list and `first_parent_sha` match the Git commit object;
- every selected path traces to at least one commit;
- non-monotonic-date traversal, rename, copy, merge, root, and fast-forward
  fixtures pass;
- `author_date` is absent.

---

## 11. Phase 4: temporal scopes and mutation target

Generate `full`, 3-, 6-, 9-, and 12-month scopes for all four units.

Write `temporal-scopes.csv` with:

```text
unit_id
window_months
source_path
anchor_sha
cutoff_utc
evidence_commit_sha
evidence_committer_date_utc
evidence_first_parent_distance
source_loc
```

Use an explicit token such as `full` for the full scope rather than overloading a numeric month value.

For each restricted window, subtract calendar months from the anchor
`committer_date` in UTC and clamp an invalid target day to the target month's
last valid day while preserving the UTC time of day. Apply the inclusive predicate
`cutoff_utc <= committer_date_utc <= anchor_committer_date_utc` independently to
every modification on the mined first-parent lineage. Do not rely on traversal
order as a timestamp order.

When several modifications make an anchor source path eligible, choose its
evidence row by greatest `committer_date_utc`, then smallest
`first_parent_distance`, then lexicographically smallest full commit SHA. Rename
provenance participates in the same lineage; a copy has no history before its
own copy commit.

For `full`, leave `cutoff_utc` empty, include every eligible anchor production
file, and apply the same evidence ordering over the complete first-parent
lineage.

Validate scope nesting before tool execution. Qualification must also confirm
that the restricted scopes are non-empty and materially exercise the temporal
filter rather than producing five indistinguishable conditions.

### 11.1. Controlled source-to-native mapping

For every unit, track, tool, and window, first intersect the canonical temporal
scope with the frozen track domain. Write `tool-scope-mappings.csv` with:

```text
mapping_id
unit_id
track
tool
tool_version
window
source_path
track_scope_status
native_entity_type
native_entity
mapping_relationship
mapping_status
mapping_reason
provenance
filter_config_path
filter_config_sha256
```

Use `mapping_relationship=direct` when the native entity is the selected path
or its canonical module/class representation. Use `derived` only for entities
such as inner, anonymous, or synthetic classes whose provenance identifies the
selected source file. `track_scope_status` is `applicable` or
`not-applicable`; a not-applicable row has no invented native entity and must
state the frozen track-domain reason. `mapping_status` is `mapped`,
`not-applicable`, or `failed`, and `mapping_reason` is required for every value
other than `mapped`. Source and configuration paths are normalized,
repository- or artifact-root-relative paths rather than developer-specific
absolute paths.

Build `mapping_id` as the lowercase SHA-256 hexadecimal digest of the
UTF-8, null-delimited tuple:

```text
unit_id, track, tool, tool_version, window, source_path,
native_entity_type, native_entity
```

The mapper must:

- produce deterministic identifiers and row ordering;
- produce at least one mapped native entity for every applicable source file;
- reject a native entity that resolves to an unselected production file;
- reject ambiguous provenance;
- materialize the exact include, instrumentation, or target configuration;
- hash that configuration before `run`;
- make the adapter invoke the hashed configuration without regeneration;
- inventory native report entities after execution and compare them with the
  expected mapping.

For each unit, track, tool, and window, compute
`tool_scope_mapping_sha256` from the UTF-8 canonical JSON array of its mapping
rows, using the declared row order, sorted object keys, and no insignificant
whitespace. Compute `filter_config_sha256` from the exact bytes passed to the
tool. Store both hashes in `execution-plan.csv` and `attempt.json`.

JaCoCo and PIT mappings normally target compiled classes; coverage.py normally
uses paths or modules; the accepted Python mutation tool uses its explicit
module or path target; Jaguar and CharmFL use their supported instrumentation
entities. These examples do not authorize package-wide expansion. If a tool can
only include an unselected production file, mark the mapping `failed` and the
condition invalid.

### 11.2. Bounded mutation target

Full-repository mutation may dominate the pilot without adding integration evidence. Two target strategies are supported:

- **full eligible source scope:** stronger end-to-end coverage, with higher execution cost;
- **bounded production slice:** a small package or module set that is covered by tests and contains opportunities for every selected operator family.

The bounded production slice is recommended for the pilot. It must be selected and frozen before mutation execution using these rules:

- production code only;
- covered by the qualified tests;
- no source modification;
- a non-empty target intersection in every restricted temporal window;
- at least two distinct window-specific target memberships;
- all selected operator families represented where the language permits;
- all eligible mutants from the selected operators are executed within the slice.

Write `mutation-targets.csv` with this exact ordered schema:

```text
manifest_hash
unit_id
language
source_path
operator_family
operator_native
eligible_location_count
selection_rationale
```

The key is `(manifest_hash, unit_id, source_path, operator_native)`. Every field
is required. `source_path` is repository-root-relative,
`eligible_location_count` is a positive base-10 integer, and
`selection_rationale` is non-empty. Sort rows by unit, source path, operator
family, and native operator. The limit applies to source targets, not to a
requested number or random percentage of mutants.

### Completion criteria

- all five scopes exist;
- nesting passes;
- UTC calendar-month clamping, inclusive boundaries, non-monotonic dates, and
  deterministic evidence-commit tie-breaking pass;
- every temporal-scope evidence row resolves to one mined first-parent history
  row and the declared anchor-path lineage;
- every applicable canonical source path has a valid native mapping;
- every native entity maps back to one selected anchor source path;
- no expected or observed tool entity introduces an unrelated production file;
- every executed native filter matches its pre-execution SHA-256 hash;
- the mutation target and operator opportunities are frozen;
- source files are not deleted or rewritten to express a scope.

---

## 12. Phase 5: coverage slices

After controlled mappings exist and before `plan`, the coverage adapters
materialize every window inventory in the pinned environment. Java analyzes the
exact mapped class files and aggregates inner, anonymous, and synthetic classes
to their unambiguous anchor source file. Python analyzes every exact mapped
source path with the pinned coverage.py parser without expanding a package or
directory beyond the canonical scope.

### Java

For each window:

1. start the selected Java general unit from the same frozen snapshot;
2. verify the exact mapped-class inventory and its planned hash;
3. load the hashed JaCoCo class mapping and filter for the window;
4. execute the complete frozen test suite;
5. verify and collect the window-specific XML report;
6. normalize native counters to one row per inventory source file.

### Python

For each window:

1. start the selected Python general unit from the same frozen snapshot;
2. verify the exact mapped-source inventory and its planned hash;
3. load the hashed coverage.py path or module mapping and filter for the window;
4. execute the complete frozen test suite;
5. verify and collect window-specific JSON or XML in a pinned format;
6. normalize native counters to one row per inventory source file.

### 12.1. Canonical coverage inventory and outer join

After controlled mapping and before `plan`, write `coverage-inventory.csv` with
one row per coverage condition and eligible anchor source file:

```text
inventory_id
manifest_hash
unit_id
language
tool
tool_version
anchor_sha
window
source_path
native_entity_count
inventory_status
inventory_reason
eligible_statements
eligible_branches
tool_scope_mapping_sha256
filter_config_sha256
coverage_inventory_sha256
inventory_source_artifact_path
inventory_source_artifact_sha256
```

`inventory_status` is `eligible` or `not-applicable`. Use `not-applicable` only
when the mapped source file legitimately has no executable statements, and
record the reason. Such a file remains in the inventory. Inventory counters use
the exact counter domain emitted by the pinned adapter and must not be inferred
from which tests happened to execute. `eligible` requires
`eligible_statements > 0`; `not-applicable` requires
`eligible_statements = 0`.

For each `(manifest_hash, unit_id, tool, window)` group, compute
`coverage_inventory_sha256` from the UTF-8 canonical JSON array of its inventory
rows excluding `inventory_id` and the hash column itself, using deterministic
row order, sorted object keys, and no insignificant whitespace. Set
`inventory_id` to `covinv-` plus that full hash. Store the ID and hash in every
group row. `plan` then records the hash for the corresponding condition, and
`attempt.json` repeats it. `run` rejects a missing, invalid, or mismatched
inventory.

The normalizer first aggregates mapped native report entities to one canonical
source-file row and then performs a full outer join with the inventory:

- a matched row has `report_status=reported`;
- an inventory-only `not-applicable` row has `report_status=not-applicable` and
  retains zero counters and empty percentages;
- an inventory-only `eligible` row has `report_status=validated-zero` only after successful
  tool completion, filter-hash validation, mapping validation, structural report
  validation, and confirmation that the pinned tool may omit a never-executed
  entity;
- for `validated-zero`, set covered counters to zero and missed counters to the
  frozen eligible counters;
- a report-only entity, ambiguous mapping, unexplained inventory-only row, or
  eligible-counter mismatch is invalid and blocks attempt acceptance;
- every accepted result contains exactly one row for every inventory row and no
  additional report entity.

Write `coverage-results.csv` with:

```text
condition_id
attempt_id
unit_id
language
tool
tool_version
anchor_sha
window
source_path
coverage_inventory_sha256
inventory_status
report_status
eligible_statements
covered_statements
missed_statements
statement_coverage
statement_metric_status
eligible_branches
covered_branches
missed_branches
branch_coverage
branch_metric_status
mapping_status
validation_status
raw_artifact_path
raw_artifact_sha256
```

`report_status` is `reported`, `validated-zero`, or `not-applicable`.
`statement_metric_status` and `branch_metric_status` are `measured` or
`not-applicable` in an accepted result. When an eligible counter is positive,
calculate coverage as `covered / eligible` and require
`covered + missed = eligible`. When it is zero, retain zero absolute counts,
leave the percentage empty, and use `not-applicable`. A zero aggregate statement
denominator invalidates the condition; a zero aggregate branch denominator is
`not-applicable`.

After accepted real results validate, derive each restricted view from the
`full` report using the same inventory and outer-join rules. Record every
comparison in `validation-results.csv`; post-execution filtering never replaces
the real restricted result.

### Completion criteria

- one complete, hashed coverage inventory exists per coverage condition before
  execution;
- five accepted raw reports exist per general unit;
- every normalized window matches its own raw report;
- every accepted coverage result has exactly the inventory row set, including
  validated zero-execution and zero-statement files;
- every `validated-zero` row satisfies all missing-entity preconditions;
- report-only entities, counter mismatches, and unexplained missing rows are
  rejected;
- every derived-from-full restricted view is compared with its real restricted
  report;
- every percentage retains absolute counts;
- every expected and observed covered entity reconciles with the controlled
  source-to-native mapping;
- the complete frozen test suite executes once in every real window condition;
- no condition has more than one accepted execution.

---

## 13. Phase 6: Python mutation compatibility spike

Test MutPy on the candidate Python general unit and frozen compatibility target
with the selected operator families. This spike is qualification evidence only.
Even when it satisfies the complete adapter contract, the accepted tool must
later execute each of the five real window conditions.

The adapter contract requires:

- install success;
- source parsing;
- pytest execution;
- explicit operator selection;
- bounded target selection;
- controlled source-to-native mapping without unrelated production files;
- complete execution;
- parseable per-mutant report;
- source path and line;
- native operator;
- status;
- deterministic result extraction.

If MutPy fails a mandatory item:

1. retain its attempt and failure evidence;
2. test Cosmic Ray against the same target and normalized contract;
3. test mutmut only if Cosmic Ray fails or creates a material integration limitation;
4. accept at most one Python mutation tool;
5. mark the track blocked if no candidate satisfies the contract.

Cosmic Ray is the first alternative because its operator filters and session records align with operator-first analysis. mutmut is the second alternative and requires explicit validation that native operator identity and results can be extracted without heuristic inference.

The gate is binary: a candidate passes only when every adapter-contract item is
satisfied on the frozen target. Do not calculate or apply an 80% compatibility
ratio. The sequence is pre-approved, so no human decision is required between
the three candidates. Stop at the first complete pass. A human-approved
protocol amendment is required to reorder or skip an evaluable candidate, add a
tool, weaken a mandatory item, or select using runtime or mutation outcomes.

### Completion criteria

- one Python mutation tool is named in the frozen manifest, or the track is blocked;
- every candidate attempt has a classified result;
- candidates were evaluated in the frozen order and evaluation stopped at the
  first complete pass;
- no results from different tools are combined;
- the selected adapter emits the shared per-mutant fields.

---

## 14. Phase 7: mutation slices

### Java

- intersect the frozen mutation target with each temporal scope;
- load the corresponding hashed PIT class-target configuration;
- run PIT once for each of the five windows;
- use only the frozen native mutators and complete frozen test suite;
- preserve each window-specific XML report and logs;
- normalize every mutant with its window.

### Python

- intersect the frozen mutation target with each temporal scope;
- load the corresponding hashed Python module- or path-target configuration;
- run the accepted Python mutation tool once for each of the five windows;
- use only the frozen native operators;
- use the complete frozen test suite;
- preserve every window-specific native report, session, and log;
- normalize every mutant with its window.

Map native operators to shared families without erasing the native operator name.

Apply the frozen native-to-canonical status mapping:

| Tool | Native outcome | Canonical status |
|---|---|---|
| PIT | `KILLED`, `SURVIVED`, `NO_COVERAGE`, `TIMED_OUT`, `NON_VIABLE` | `killed`, `survived`, `uncovered`, `timeout`, `invalid`, respectively |
| PIT | `MEMORY_ERROR`, `RUN_ERROR` | `error` |
| MutPy | `killed`, `survived`, `timeout`, `incompetent` | `killed`, `survived`, `timeout`, `invalid`, respectively |
| Cosmic Ray | `normal/killed`, `normal/survived` | `killed`, `survived` |
| Cosmic Ray | `normal/incompetent` with timeout evidence | `timeout` |
| Cosmic Ray | other `normal/incompetent`, `no-test` | `invalid` |
| Cosmic Ray | `abnormal`, `exception`, `skipped` | `error`, `error`, `excluded`, respectively |
| mutmut | `killed`, `survived`, `timeout`, `suspicious`, `skipped` | `killed`, `survived`, `timeout`, `invalid`, `excluded`, respectively |

For a Python tool without a native uncovered outcome, convert a native survivor
to `uncovered` only when frozen coverage evidence proves zero selected-test
coverage at the mutant location. Adapter-detected execution or report failures
map to `error`. A candidate explicitly enumerated but removed by the frozen
target or operator filter maps to `excluded`; do not invent excluded rows for
unenumerated locations. Reject every unknown native value.

Write `mutation-results.csv` in long format with exactly one row per mutant and
real window condition and these fields:

```text
condition_id
attempt_id
unit_id
language
tool
tool_version
anchor_sha
window
mutant_id
mutant_fingerprint
native_mutant_key
source_path
line_number
operator_family
operator_native
native_status
canonical_status
status_source
status_detail
raw_artifact_path
raw_artifact_sha256
```

`status_source` is `native`, `coverage-derived`, or `adapter`. Preserve the
exact native token or adapter reason in `status_detail`; `native_status` may be
empty only for an adapter-enumerated exclusion or adapter-detected error.

The adapter builds `native_mutant_key` from stable structural mutation fields or
a canonical mutation diff. It must exclude window, status, attempt ID, and
unstable display sequence numbers. Calculate:

```text
mutant_fingerprint = SHA256(canonical JSON of
  [language, anchor_sha, source_path, line_number,
   operator_native, native_mutant_key])
mutant_id = "mut-" + mutant_fingerprint
```

Reject duplicate identities inside a condition and conflicting identities
across windows. Every row belongs to a real window execution. After the real datasets validate,
derive restricted mutant sets from the `full` dataset and compare them with the
corresponding real runs using canonical mutant fingerprints.

After the detailed dataset validates, write `mutation-metrics.csv` with:

```text
condition_id
attempt_id
unit_id
language
tool
tool_version
anchor_sha
window
aggregation_level
operator_family
operator_native
generated_count
killed_count
survived_count
uncovered_count
timeout_count
invalid_count
error_count
excluded_count
score_numerator
score_denominator
mutation_score
mutation_score_status
source_results_sha256
```

Emit one `overall` row per window, one `operator_family` row per represented
family, and one `operator_native` row per represented native operator. Leave
non-applicable operator columns empty. Calculate:

```text
generated_count = killed + survived + uncovered + timeout + invalid + error
score_numerator = killed
score_denominator = killed + survived + uncovered
mutation_score = score_numerator / score_denominator
```

`excluded` is separate from `generated_count`. `timeout`, `invalid`, `error`,
and `excluded` are outside the score denominator but their counts are required.
When `score_denominator=0`, leave the score empty and set
`mutation_score_status=invalid`; otherwise set it to `measured`. Do not calculate
test strength or an equivalence-adjusted score.

### 14.1. Exploratory equivalent-mutant review

After a language's accepted `full` mutation result validates, deduplicate its
surviving mutants by `mutant_fingerprint` and materialize
`equivalent-mutant-review-sample.csv` with:

```text
sample_id
manifest_hash
unit_id
language
tool
source_condition_id
source_attempt_id
mutant_fingerprint
source_path
line_number
operator_family
operator_native
earliest_containing_scope
stratum_size
selection_hash
selection_order
original_source_artifact
mutated_source_artifact
reproduction_artifact
```

Select all survivors when there are at most 30 for the language. Otherwise
select one hash-ordered mutant per non-empty operator-family and
earliest-containing-scope stratum, then allocate remaining slots proportionally
by largest remainder and continue in hash order. Increase the cap only when the
number of non-empty strata exceeds 30. The selection hash is SHA-256 over the
locked manifest hash, language, and canonical mutant fingerprint.

Write `equivalent-mutant-review-results.csv` with one row per judgment:

```text
sample_id
review_role
reviewer_id
classification
rationale
evidence_artifact
reviewed_at_utc
```

`review_role` is `independent` for the two initial judgments and `adjudicated`
for the recorded final outcome. Independent classifications are `equivalent`,
`non-equivalent`, or `uncertain`; adjudicated classifications are `equivalent`,
`non-equivalent`, or `unresolved`. Reviewer IDs are pseudonymous. Do not expose
window quality classifications to reviewers and do not use these judgments to
recalculate pilot margins or mutation scores. Summarize counts, review effort,
raw agreement, and Cohen's kappa when calculable. A blocked mutation track or
empty survivor frame produces an explicit not-applicable validation row.

### Completion criteria

- all eligible mutants in every window-specific target have a status;
- status totals reconcile with the corresponding window-specific raw report;
- every mutant maps to a source file and operator;
- every mutant source is present in the controlled mapping for its real window;
- derived and real window mutant sets reconcile or produce an explicit
  validation failure;
- no fixed mutant count or percentage sampling is used to generate or execute
  mutation-testing conditions;
- the equivalent-mutant sample is reproducible from the frozen policy and full
  survivor dataset;
- every sampled mutant has two independent judgments and one adjudicated
  outcome, or the review is explicitly not applicable;
- no equivalence judgment changes a pilot mutation score or quality gate.

---

## 15. Phase 8: SFL slices

During preflight, normalize each distinct executable patch line to
`entity_id=<source_path>:<line_number>`. Deduplicate repeated patch lines. A
defect with no executable ground-truth entity fails SFL qualification and the
declared defect-selection order continues.

### Selected Defects4J defect

- for each window, check out the same frozen buggy revision;
- load the hashed spectrum-instrumentation mapping for the window;
- execute the same triggering and required passing tests;
- preserve the window-specific spectrum and Jaguar output when available;
- treat Jaguar as the spectrum collector or native-ranking reference;
- calculate official Ochiai, Tarantula, and Jaccard scores through the shared
  canonical metric module;
- map the benchmark patch to ground truth.

### Selected BugsInPy defect

- for each window, check out the same frozen buggy revision;
- load the hashed spectrum-instrumentation mapping for the window;
- execute the same triggering and required passing tests;
- preserve the window-specific spectrum and CharmFL output when available;
- treat CharmFL as the spectrum collector or native-ranking reference;
- calculate the same official formulas through the shared canonical metric
  module;
- map the benchmark patch to ground truth.

After the accepted `full` spectrum validates, freeze its rankable executable
source lines as the SFL universe. For every formula and every window,
`sfl-results.csv` contains that complete universe. Restricted-window entities
outside the canonical scope remain present with false scope/instrumentation/rank
flags and empty spectrum, score, rank, Top-n, and EXAM fields.

Write `sfl-results.csv` with:

```text
condition_id
attempt_id
unit_id
bug_id
language
collector_tool
collector_tool_version
formula
window
entity_id
source_path
line_number
in_scope
instrumented
ranked
failed_covered
passed_covered
failed_not_covered
passed_not_covered
suspiciousness
full_rank
window_rank
tie_group
tie_size
is_ground_truth
is_in_top_5
is_in_top_10
is_in_top_20
is_in_top_30
exam_numerator
exam_denominator
exam
full_rankable_entity_count
raw_artifact_path
raw_artifact_sha256
```

For every in-scope entity, require spectrum totals to match the frozen failing
and passing test sets and calculate the three formulas exactly as declared in
the methodology. An uncovered entity receives canonical score zero. Any other
zero denominator, missing in-scope entity, spectrum mismatch, or entity outside
the frozen `full` universe is invalid.

Assign competition ranks from the canonical scores. Exact canonical-score
equality defines a tie; no epsilon is used. Deterministic source-path and line
ordering controls serialization only. Set a Top-n field from `window_rank <= n`
and include every tied entity crossing the boundary. Use
`full_rankable_entity_count` as `exam_denominator` in every window.

Write `sfl-metrics.csv` with one row per formula, window, and cutoff in
`5, 10, 20, 30`:

```text
condition_id
attempt_id
unit_id
bug_id
language
formula
window
top_n_nominal
top_n_effective_size
full_rankable_entity_count
ranked_entity_count
ground_truth_count
ground_truth_in_scope_count
tp
fp
tn
fn
precision
precision_status
recall
recall_status
f1
f1_status
best_ground_truth_rank
exam_numerator
exam_denominator
exam
exam_status
source_results_sha256
```

Build TP, FP, TN, and FN over the fixed full universe. Ground truth defines
actual positives; `in_scope=true` with `window_rank <= top_n_nominal` defines
predicted positives. Record `top_n_effective_size` after complete tie-group
inclusion. Ratio statuses are `measured` or `not-applicable`; an undefined ratio
is empty, never an arbitrary zero. `exam_status` is `not-applicable` when no
ground-truth entity is in scope.

Every window ranking is built from its real window-specific spectrum. After the
real results validate, filter the `full` scored entities through each
restricted scope, rebuild a derived competition ranking with the same canonical
calculator, and compare it with the corresponding real ranking.

### Completion criteria

- each benchmark-defect unit has five accepted spectra and rankings;
- each formula/window pair contains exactly the fixed full-universe entity set;
- every in-scope entity has four reconciled spectrum counts and an official
  canonical score;
- every out-of-scope entity has false scope, instrumentation, and rank flags and
  empty non-applicable fields;
- every observed ranked entity traces through the controlled mapping to a
  selected production source file;
- competition ranks, complete boundary ties, and deterministic serialization
  pass;
- every ground-truth entity traces to one distinct executable patch line;
- `sfl-metrics.csv` reconciles exactly with detailed full-universe rows for all
  four cutoffs;
- each derived-from-full ranking has a recorded comparison with the real
  window ranking;
- Top-n, EXAM, and binary metric calculations pass fixture tests.

---

## 16. Phase 9: final normalization and validation

Publish:

- `repository-qualification.csv`;
- `pilot-runs.csv`;
- `execution-plan.csv`;
- `temporal-scopes.csv`;
- `tool-scope-mappings.csv`;
- `mutation-targets.csv`;
- `coverage-inventory.csv`;
- `coverage-results.csv`;
- `mutation-results.csv`;
- `mutation-metrics.csv`;
- `equivalent-mutant-review-sample.csv`;
- `equivalent-mutant-review-results.csv`;
- `sfl-results.csv`;
- `sfl-metrics.csv`;
- `validation-results.csv`;
- `pilot-status.csv`.

Use dedicated schemas. Generic `quality_metric` and `cost_metric` cells are prohibited because they mix units and leave row meaning ambiguous.

Every normalizer must:

- read immutable native artifacts;
- verify `csv_contract_version=1` in the locked manifest;
- write UTF-8 without BOM, comma-delimited CSV with LF record separators and a
  final LF;
- write exactly one header in the documented order and apply RFC 4180 quoting;
- preserve identifiers as strings;
- serialize booleans only as lowercase `true` or `false`;
- serialize null or not-applicable values as unquoted empty fields;
- serialize integers exactly in base 10 and finite decimal metrics with a dot,
  no grouping or exponent notation, and at most 12 fractional digits using
  round-half-even with trailing fractional zeros removed;
- calculate decisions from exact counters or unrounded values;
- normalize every path field against its schema-declared repository or artifact
  root and serialize it with `/` separators;
- reject absolute, drive-prefixed, URI, backslash-containing, empty-segment,
  dot-segment, parent-segment, or root-escaping paths;
- sort rows deterministically;
- include raw-artifact references and hashes;
- reject unknown tool statuses;
- avoid `author_date`;
- be safely rerunnable without invoking a tool.

Every row derived from an accepted tool execution in coverage, mutation, or SFL
datasets must contain its `condition_id` and accepted `attempt_id`. `run_id` is
not a permitted alias. Aggregate rows must retain the set or hash of contributing
condition and attempt identifiers.

Every final CSV must reject a missing or divergent contract version, BOM, wrong
delimiter or line ending, missing or reordered header, invalid quoting, boolean
or numeric representation, and any non-empty sentinel used in place of null.
It must also reject a path with the wrong root type or a resolved target outside
the declared root.

Every accepted attempt must additionally validate that:

- the immutable `attempt.json.artifacts` entries have the exact schema, allowed
  roles, unique paths, and valid artifact-root-relative paths;
- the present declared artifacts and `checksums.sha256` entries form the same
  set, every required artifact is present, and every hash matches;
- no undeclared or unchecked file was used as normalization, validation, or
  acceptance evidence;
- the normalization revision lists the exact consumed roles, paths, and hashes,
  and its `source_artifact_set_sha256` reproduces from their canonical sorted
  JSON array;
- processing-output hashes remain in their own immutable revision metadata and
  do not alter the frozen attempt inventory or root checksum manifest.

Every accepted coverage condition must additionally validate that:

- its inventory hash matches `execution-plan.csv`, `attempt.json`, and every
  normalized coverage row;
- the inventory row set equals the normalized result row set by `source_path`;
- every `reported` row reconciles native counters through the controlled mapping;
- every `validated-zero` row satisfies all omission preconditions and has
  covered counters equal to zero;
- no report-only entity, unexplained missing inventory row, or counter mismatch
  remains;
- zero denominators and empty percentages follow the coverage contract.

Every accepted mutation condition must additionally validate that:

- every detailed row has one mapped canonical status and an allowed status
  source, with no unknown native value;
- `mutant_id` and `mutant_fingerprint` reproduce from the declared canonical
  identity, remain stable across windows, and are unique inside each condition;
- detailed status counts reconcile exactly with the immutable native artifact;
- every overall, operator-family, and native-operator aggregate reconciles with
  the hashed detailed rows;
- `generated_count`, numerator, denominator, score, and zero-denominator status
  follow the frozen formula;
- timeout, invalid, error, and excluded counts remain outside the denominator;
- no equivalent-mutant judgment changes a score or denominator.

Every accepted SFL condition must additionally validate that:

- each formula/window pair contains exactly the frozen `full` entity universe;
- every in-scope entity has four spectrum counts consistent with the frozen
  failing and passing test totals and with the canonical formula result;
- every out-of-scope entity has false scope, instrumentation, and ranking flags
  and empty non-applicable fields;
- every ground-truth entity maps to one distinct executable patch line;
- competition ranks, exact tie groups, inclusive Top-n membership, and
  `top_n_effective_size` are internally consistent;
- every EXAM value uses `full_rankable_entity_count` as its denominator;
- every `sfl-metrics.csv` row reconciles exactly with `sfl-results.csv`, including
  full-universe TP, FP, TN, FN and undefined-ratio statuses.

Every repository-controlled attempt must pass these OCI validations:

- `manifest_sha256` reproduces from the canonicalized locked manifest;
- the runtime and immutable image digest equal the locked manifest values;
- the effective container user is non-root and privileged mode is disabled;
- the runtime socket, host credentials, and undeclared environment variables
  are absent;
- writable mounts are limited to the disposable workspace and current attempt
  staging directory;
- accepted executions use networking disabled and the verified dependency-
  bundle hash;
- CPU, memory, process, and timeout limits equal the locked values;
- the machine fingerprint contains exactly the required fields and its hash
  matches the execution record;
- no other accepted attempt overlapped on the same machine, parallelism is `1`,
  and the seed is `0` or explicitly not applicable;
- the container was created for one attempt and cleanup completed after artifact
  collection.

Every accepted real condition must also pass these mapping validations:

- every applicable canonical source has at least one expected native entity;
- every expected native entity has unambiguous selected-source provenance;
- the executed filter hash equals the frozen pre-execution filter hash;
- every observed production entity belongs to the expected mapping;
- no observed production entity resolves to an unselected source file;
- post-execution filtering was not used as the primary restriction.

Every validator must emit one `validation-results.csv` row containing:

```text
validation_id
condition_id
attempt_id
unit_id
track
window
artifact
rule
margin_version
observed_value
expected_relation
expected_value
status
message
checked_at_utc
```

For validations unrelated to a numeric margin, leave the three comparison
fields empty rather than inventing a value. A window-classification
row uses `rule=window-classification`, stores the classification in
`observed_value`, and leaves `expected_relation` and `expected_value` empty.

### 16.1. Provisional-margin evaluation

The validator evaluates each restricted window against the accepted `full`
condition from the same unit and track. It must not compare different
repositories, tools, operators, defects, manifests, or attempts.

For every applicable rule, emit one validation row whose `rule` identifies the
exact threshold and whose `status` is `pass`, `fail`, `not-applicable`,
`warning`, `invalid`, or `blocked`. At minimum, evaluate:

| Track | Mandatory rule |
|---|---|
| Coverage | Statement loss <= 5 percentage points |
| Coverage | Statement relative retention >= 0.90 |
| Coverage | Branch loss <= 5 percentage points when both denominators are non-zero |
| Coverage | Branch relative retention >= 0.90 when both denominators are non-zero |
| Mutation | Overall normalized raw-score loss <= 5 percentage points |
| Mutation | Overall relative retention >= 0.90 |
| Mutation | For each family with at least 20 eligible mutants in both conditions, family loss <= 10 percentage points |
| Mutation | For each family with at least 20 eligible mutants in both conditions, family retention >= 0.80 |
| SFL | All benchmark ground-truth entities remain in scope |
| SFL | A full Top-10 ground-truth entity remains in restricted Top-10 |
| SFL | Best ground-truth rank loss <= 5 positions |
| SFL | EXAM increase <= 5 percentage points under the frozen denominator |
| All tracks | Primary deterministic workload reduction >= 0.20 |
| All tracks | Real restricted and derived-from-full results reconcile |

Compute percentage metrics on the `[0, 1]` scale and convert differences to
percentage points only for output. A negative loss passes an upper-loss rule.
When the full quality metric equals zero, relative retention is
`not-applicable`, the validator emits a warning, and only the absolute rule is
evaluated. A zero primary denominator is `invalid`. Branch rules are
`not-applicable` when either branch denominator is zero. Mutation-family rules
are descriptive and `not-applicable` below 20 eligible mutants in either
condition.

For workload `W`, compute `1 - (W_window / W_full)` using the track-specific
proxy declared in the methodology. `W_full = 0` is invalid. Runtime never
substitutes for this proxy and never determines the classification.

After all rows exist, assign exactly one classification to each restricted
condition:

- `provisionally-promising`: every mandatory quality rule passes, workload
  reduction is at least 20%, the cross-check reconciles, and no required rule is
  invalid or blocked;
- `not-provisionally-promising`: all required evaluations are valid, but at
  least one quality, workload, or cross-check rule fails;
- `not-evaluable`: at least one required rule is invalid or blocked.

The `not-applicable` relative-retention rule caused only by `Q_full = 0` does
not fail the classification when its absolute rule is valid and passes. This is
an explicit exception, not a general rule for ignoring missing metrics.

### Completion criteria

- final CSVs pass their schemas;
- repeated normalization is byte-identical;
- every aggregate reconciles with detailed rows;
- every execution-derived row resolves through `condition_id` and `attempt_id`
  to one valid `accepted.json` pointer and matching validation hash;
- every restricted condition has all applicable `pilot-v1` validation rows and
  exactly one classification;
- boundary values at exactly 5, 10, 20, 80%, and 90% pass according to their
  respective rules;
- invalid results are excluded from the summary;
- every repository-controlled attempt has a valid `container-execution.json`
  whose image, bundle, policy, and configuration hashes verify;
- `pilot-status.csv` has exactly eight valid rows, and its readiness value
  satisfies the execution and six-track invariants;
- all raw artifact hashes verify.

---

## 17. Phase 10: pilot summary

First generate `pilot-status.csv` with exactly eight rows: one execution row,
six required track rows, and one main-study-readiness row.

```text
status_scope
language
track
status
reason
evidence_path
evidence_sha256
amendment_id
```

Conditional enums are mandatory:

- `status_scope=execution`: `incomplete` or `complete`;
- `status_scope=track`: `validated`, `validated-with-amendment`, `blocked`, or
  `invalid`;
- `status_scope=readiness`: `go` or `no-go`.

The execution and readiness rows have empty `language` and `track` fields. The
six track rows contain exactly the Cartesian product of `java|python` and
`coverage|mutation|sfl`, with no duplicates. `reason`, `evidence_path`,
and `evidence_sha256` are mandatory in every row. `amendment_id` is mandatory
only for `validated-with-amendment` and empty otherwise. No approval owner,
approval timestamp, or separate approval artifact is recorded.

Execution becomes `complete` when every planned item has succeeded or reached a
documented terminal state. Readiness becomes `go` only when execution is
`complete`, all six track rows are `validated` or properly approved and rerun
`validated-with-amendment` results, and a human makes the final readiness
decision.
Any missing, blocked, or invalid required track deterministically requires
`no-go` for the original protocol.

Generate a concise summary from validated CSVs:

- selected and accepted unit versions;
- preflight outcomes;
- completed, failed, and blocked tracks;
- execution completion, all six track statuses, and main-study readiness;
- accepted and diagnostic attempts by window;
- OCI runtime, immutable images, dependency bundles, enforced isolation policy,
  and any container-policy violations;
- scope sizes and nesting;
- coverage retention by window;
- mutation outcomes by window and operator;
- exploratory equivalent-mutant sample size, category counts, review effort,
  reviewer agreement, and unresolved judgments, explicitly without an adjusted
  pilot mutation score;
- Python mutation-tool compatibility result;
- SFL ground-truth retention and ranking metrics;
- controlled-mapping coverage, failures, and expected-versus-observed entity
  reconciliation;
- window-specific single-run duration, resource use, and workload counts;
- absolute loss, relative retention, and workload reduction for every
  restricted condition;
- each `pilot-v1` rule outcome and the resulting
  `provisionally-promising`, `not-provisionally-promising`, or `not-evaluable`
  classification;
- validation failures;
- limitations, required amendments, and the human decision to retain or amend
  the margins before the main experiment.

The summary records the status decision and may recommend repeating an affected
stage or preparing a protocol amendment. It must never translate a blocked or
invalid required track into `go`, and stopping a track changes the research
scope rather than validating the original protocol.

It must not infer statistical stability, runtime variability, optimal windows,
or corpus-level effectiveness. Failure of all restricted windows is not, by
itself, evidence that a provisional margin should be relaxed.

---

## 18. Testing strategy

### Unit tests

- manifest validation;
- canonical manifest hashing across YAML formatting changes, preserved array
  order, sorted object keys, and rejection of duplicate keys, tags, non-JSON
  values, or a mismatched `manifest_sha256`;
- execution-plan cardinality, uniqueness, and role/track compatibility;
- allowed attempt-state transitions, stage preconditions, immutable processing
  revisions, stable exit codes, and rejection of `run_id`;
- immutable attempt-artifact entry schemas, allowed roles, path uniqueness,
  required versus optional presence, and rejection of undeclared normalizer
  inputs;
- exact reconciliation of declared present artifacts with sorted
  `checksums.sha256` entries, including missing, extra, duplicate, and corrupted
  hash cases;
- deterministic `source_artifact_set_sha256` canonicalization and separation of
  raw execution hashes from later processing-output hashes;
- idempotent stage replay, atomic accepted-pointer creation, condition-lock
  contention, stale-lock recovery, and rejection of acceptance replacement;
- duration-boundary arithmetic, serial accepted-attempt enforcement,
  parallelism `1`, seed `0`, and unsupported-seed null serialization;
- timeout classification, evidence preservation, one eligible technical retry
  with a new attempt ID, and blocking after a second timeout;
- execution-environment policy hashing and rejection of direct host execution,
  mutable image tags, root/privileged containers, extra mounts, runtime sockets,
  host credentials, accepted-run networking, and missing resource limits;
- first-parent enumeration, first-parent distances, and ordinary, merge, and
  root diff semantics;
- rejection of shallow or incomplete first-parent histories;
- canonical ordered parent-list serialization and merge detection from parent
  count;
- UTC calendar-month cutoffs, end-of-month clamping, and inclusive boundaries;
- non-monotonic `committer_date` traversal and deterministic evidence-commit
  tie-breaking;
- rejection of `author_date`;
- global CSV contract versioning and rejection of independent per-dataset
  versions;
- CSV golden serialization for delimiter, LF and final newline, UTF-8 without
  BOM, RFC 4180 quoting, empty nulls, lowercase booleans, UTC timestamps, exact
  integers, and half-even decimal formatting;
- rejection of wrong headers, CRLF, semicolon delimiters, BOM, exponent notation,
  excess precision, sentinel null text, and decisions calculated from rounded
  serialized values;
- scope nesting;
- path normalization, 50% rename detection, rename lineage, and copy-as-new-
  lineage behavior;
- repository-root versus artifact-root path classification, portable `/`
  serialization, and rejection of absolute paths, drive prefixes, URI schemes,
  backslashes, empty or dot segments, `..`, and symlink escapes;
- deterministic direct and one-to-many derived source mappings;
- Java inner, anonymous, and synthetic class provenance;
- rejection of ambiguous entities and package expansion into unselected files;
- stable filter serialization and SHA-256 verification;
- expected-versus-observed native entity reconciliation;
- operator-family mapping;
- `mutation-targets.csv` key uniqueness, required fields, positive eligible
  location counts, non-empty rationale, and deterministic row order;
- coverage-inventory canonicalization and hash verification;
- coverage outer joins with matched, inventory-only, report-only, duplicate,
  ambiguous, and counter-mismatch cases;
- validated zero-execution files, zero-statement files, zero-branch files, and
  aggregate zero-denominator handling;
- coverage arithmetic;
- native-to-canonical mutation status mapping for PIT, MutPy, Cosmic Ray, and
  mutmut, including uncovered, timeout, invalid, error, excluded, and unknown
  statuses;
- deterministic mutant fingerprints and IDs, duplicate detection, and
  cross-window identity stability;
- long-format mutation rows and exact overall, operator-family, and
  native-operator aggregate reconciliation;
- mutation-score numerator, denominator, excluded-status handling, and zero-
  denominator invalidity;
- deterministic equivalent-mutant stratification, hash selection, largest-
  remainder allocation, reviewer enums, and non-interference with quality gates;
- binary Python mutation-tool policy, frozen fallback order, and first-pass
  selection;
- provisional-margin arithmetic and classification;
- exact-boundary cases for 5- and 10-point loss, 80% and 90% retention, and 20%
  workload reduction;
- just-failing cases immediately beyond each boundary;
- zero-full-metric handling without division, zero primary denominators, and
  branch not-applicability;
- mutation-family thresholds with 19 and 20 eligible mutants;
- conditional SFL Top-10 preservation and five-position rank loss;
- executable-line ground-truth mapping, multiline-patch deduplication, and
  rejection when a patch maps to no executable line;
- four-count spectrum reconciliation, uncovered-entity zero scores, canonical
  Ochiai, Tarantula, and Jaccard formulas, and invalid zero denominators;
- fixed full-universe preservation and out-of-scope false/empty semantics;
- competition ranks such as `1, 1, 3`, exact tie groups, inclusive Top-n
  boundaries, and effective Top-n sizes;
- EXAM with the frozen full-universe denominator;
- full-universe confusion-matrix values, undefined precision/recall/F1 statuses,
  and exact `sfl-metrics.csv` reconciliation;
- `pilot-status.csv` conditional enums, required fields, exact eight-row
  cardinality, and the six required language/track keys;
- acceptance of administrative completion with a blocked track only when
  readiness is `no-go`;
- rejection of `go` when execution is incomplete or a required track is
  missing, blocked, invalid, duplicated, or dropped;
- CSV ordering and serialization.

### Fixture tests

Keep exactly two local end-to-end repositories under
`tests/fixtures/repositories/`: one Java and one Python. Each contains a short
deterministic Git history spanning all temporal boundaries, production and test
files, and one known failing revision. Lightweight fixture adapters run the
complete `manifest -> scopes -> plan -> run -> normalize -> validate -> accept`
flow without external services.

After preflight fixes a real tool version, store one minimal native output under
`tests/fixtures/golden/<tool>/<version>/` with a metadata file containing tool
name, version, adapter-configuration hash, source fixture or benchmark ID, and
artifact SHA-256. Normalizer tests consume these files offline. Replace a golden
only when the corresponding tool version or native output contract changes.

- a small first-parent Git history with changes inside and outside every window,
  equal timestamps, and non-monotonic `committer_date` values;
- ordinary, merge, root, fast-forward, rename, copy, and deletion cases;
- a shallow-history boundary and a missing-parent case, both rejected;
- leap-year and non-leap-year month-end cutoffs plus modifications exactly on
  both inclusive window boundaries;
- synthetic JaCoCo and coverage.py reports containing reported files, omitted
  zero-execution files, unexpected entities, and mismatched counters;
- coverage inventories containing executable files, zero-statement files, and
  one-to-many native mappings;
- synthetic PIT, MutPy, Cosmic Ray, and mutmut results containing every mapped
  native status, coverage-derived uncovered survivors, and unknown statuses;
- repeated mutants across windows, duplicate identities, conflicting stable
  keys, and aggregate count mismatches;
- surviving-mutant frames with fewer than, exactly, and more than 30 unique
  mutants, empty strata, disagreements, and unresolved adjudication;
- synthetic Jaguar and CharmFL spectra with uncovered entities, exact ties
  crossing Top-n boundaries, and ground-truth entities outside restricted scopes;
- multiline benchmark patches with repeated lines and patches with no executable
  ground-truth line;
- source-to-class, source-to-module, and invalid package-expansion mappings;
- valid and invalid synthetic `container-execution.json` records;
- attempt inventories with a missing required artifact, an absent optional
  artifact, an extra or duplicate checksum, a corrupted raw artifact, and an
  undeclared file offered to the normalizer;
- interrupted attempts at every non-terminal state, competing attempts for one
  condition, duplicate acceptance, and explicit normalization supersession;
- complete-execution fixtures with six validated tracks (`go`) and with one
  blocked track (`no-go`);
- unknown and malformed tool statuses.

### Integration tests

- one complete run of each local Java and Python fixture repository from locked
  manifest through atomic acceptance;
- two competing processes attempting to create or accept attempts for the same
  fixture condition, with exactly one lock winner and no partial pointer;
- recovery from a process interruption after raw artifact preservation without
  rerunning the tool, followed by normalization, validation, and acceptance;
- rejection after a declared raw artifact is modified between `tool-completed`
  and normalization, and successful reuse of the unchanged checksummed artifact
  set without rerunning the tool;
- one OCI smoke execution that verifies non-root identity, `UTC`, `C.UTF-8`,
  declared limits, allowed mounts, network isolation, dependency-bundle hash,
  artifact preservation, and cleanup;
- rejection of an accepted run that attempts network access or an undeclared
  mount;
- one minimal Java full and restricted coverage execution whose inventory
  includes a valid zero-execution file absent from the native report;
- one minimal Python full and restricted coverage execution whose inventory
  includes a valid zero-execution file absent from the native report;
- one selected-operator full and restricted mutation smoke run per accepted
  language tool;
- selected Defects4J trigger, executable patch extraction, fixed-universe
  ranking, and aggregate-metric reconciliation;
- selected BugsInPy trigger, executable patch extraction, fixed-universe
  ranking, and aggregate-metric reconciliation;
- raw artifact to final CSV traceability;
- controlled mapping to native filter to raw report traceability.

Routine reproducibility tests rerun normalizers and scope builders against fixed
artifacts. Tool executions are not repeated statistically. A
human-authorized diagnostic rerun is used only to investigate an anomaly and
must reconcile deterministic outputs.

---

## 19. Milestones

| Milestone | Output | Depends on |
|---|---|---|
| M1 | Versioned candidate queues, draft manifests, artifact contract, and OCI execution policy | Screening evidence and benchmark catalogs |
| M2 | Two qualified repository families, four locked units, immutable images, and verified dependency bundles | M1 |
| M3 | Historical mining and nested canonical file scopes | M1, M2 |
| M4 | Controlled coverage mappings, hashed inventories, five real Java and Python windows, outer joins, and cross-checks | M2, M3 |
| M5 | Accepted Python mutation tool, frozen operators, and controlled mutation mapping | M2, M3 |
| M6 | Five real Java and Python mutation windows, canonical long-format results, aggregate metrics, cross-checks, and exploratory equivalent-mutant review | M3, M5 |
| M7 | Controlled SFL mappings, fixed universes, canonical rankings, aggregate metrics, five real Java and Python windows, and cross-checks | M2, M3 |
| M8 | Consolidated validation CSV and pilot summary | M4, M6, M7 |

Each milestone must produce a reviewable artifact before the next dependent slice begins.

---

## 20. Main risks and controls

| Risk | Pilot impact | Control |
|---|---|---|
| Historical dependency incompatibility | Unit cannot build or test | Pin an isolated environment, classify the failure, and use the declared replacement rule. |
| Repository build or test code accesses the host | Security breach or contaminated environment | Execute repository-controlled commands only in non-root disposable OCI containers without credentials, privileged mode, or runtime-socket mounts. |
| Accepted execution downloads or changes dependencies | Non-reproducible result | Prepare and hash dependencies during recorded preflight, disable accepted-run networking, and use a disposable cache copy seeded from the verified bundle. |
| Container policy is declared but not enforced | False reproducibility and isolation claim | Validate runtime evidence for every attempt and reject missing or divergent `container-execution.json` records. |
| An agent selects the newest attempt or accepts before validation | Wrong result becomes official | Require explicit attempt, normalization, and validation IDs; accept only from `validated` under an exclusive condition lock. |
| Concurrent agents create or accept duplicate work | Conflicting official results | Permit one non-terminal attempt per condition, use atomic lock and pointer operations, and test contention and stale-lock recovery. |
| A processing fix overwrites prior normalized evidence | Loss of auditability | Create immutable normalization and validation revisions with explicit supersession before acceptance. |
| Candidate selection drifts toward the easiest observed result | Biased family selection | Use the frozen queue, stage order, one-correction limit, and first-complete-pass rule. |
| MutPy incompatibility | Python mutation blocked or result-dependent tool selection | Apply the binary adapter contract, evaluate Cosmic Ray and mutmut in the frozen order, and accept the first complete pass without comparing runtime or mutation outcomes. |
| Mutation run is too large | Pilot stalls | Freeze a covered production slice while preserving the complete selected operator set within it. |
| Native operators are not comparable | Invalid cross-language interpretation | Retain native names, map only to broad families, and analyze languages separately. |
| Coverage reports omit never-executed files | Inflated percentages and incomplete denominators | Outer join each report with the hashed canonical inventory; synthesize zero only after all omission preconditions validate. |
| Equivalent-mutant review is selected or resolved subjectively | Biased exploratory evidence | Freeze deterministic stratification and hash ordering, require independent judgments, preserve disagreements, and never use the review to alter a pilot quality gate. |
| Jaguar or CharmFL cannot run in batch mode | SFL slice blocked | Perform the input/output spike during preflight and preserve spectra for a shared metric calculator. |
| A ground-truth entity falls outside a restricted scope or disappears from native output | False SFL success or incomplete metrics | Retain the fixed full universe in every window, represent scope explicitly, and count an out-of-scope ground-truth entity as a false negative. |
| Scope-to-entity mapping fails | Window results are invalid | Validate every path and tool entity before normalization. |
| A native package or namespace filter includes unrelated source files | The real execution does not represent the canonical window | Reject the mapping; do not repair it through post-execution filtering. |
| A tool cannot enforce a temporal scope | Main-study flow is not validated | Fail the affected track; a derived result cannot replace a real restricted execution. |
| A diagnostic rerun disagrees with a valid result | Determinism is not established | Preserve both attempts, block the condition, and require root-cause analysis and a written acceptance decision. |
| Single-run timing is environmentally noisy | Misleading cost claim | Treat time as descriptive and use deterministic workload counts as the pilot evidence. |
| Provisional margins are mistaken for statistically estimated thresholds | Overclaiming from two repositories | Label them `pilot-v1`, report rule-level outcomes, and require a documented human decision before freezing final main-study margins. |
| Pilot outcomes are used to relax a failed margin | Result-dependent decision bias | Permit amendment only for an operationally invalid or misleading metric, denominator, status, tie rule, or workload proxy; record the rationale before the main experiment. |
| Execution completion is interpreted as study validation | Premature main-study start despite a blocked or invalid track | Publish independent execution, six-track, and readiness rows; require `no-go` for every missing, blocked, or invalid required track. |
| Tool cache reuses stale results | Incomplete or contaminated output | Start accepted runs in fresh result directories and record cache policy and configuration hashes. |
| Generic schema hides tool semantics | Ambiguous CSV | Use dedicated detailed CSV schemas and validated aggregates. |
| Pilot grows into a full platform | Delayed method validation | Defer distributed scheduling, databases, dashboards, and statistical modules. |

---

## 21. Execution details still to freeze

Implementation can start on schemas, fixtures, and normalizers. Accepted tool runs require these preflight outputs:

1. exact Java and Python repository families selected through the frozen queues;
2. exact general-snapshot anchor SHAs;
3. exact buggy and fixed benchmark revisions;
4. container runtime version, immutable image digests, and verified dependency-
   bundle hashes;
5. runtime, dependency, and tool versions;
6. source, test, and bounded mutation-target paths;
7. final native operator set and family mapping;
8. generated source-to-native mappings plus the exact hashed instrumentation,
   target, and include filters;
9. numeric timeout, CPU, memory, and process limits plus dependency-preparation
   and isolated-cache paths consistent with the frozen environment policy;
10. accepted Python mutation tool;
11. generated-artifact root;
12. captured machine fingerprint for each execution environment.

The `pilot-v1` margin values are already frozen for the pilot and are not part
of this open list. Before the main experiment, human reviewers must either
retain them or approve a documented operational amendment; the resulting final
version and hash must then be frozen.

The `pilot-v1` OCI isolation policy is also already frozen. Accepted-run
networking, container privilege, allowed writable mounts, timezone, locale, and
fresh-container semantics are not preflight choices.

Canonical manifest hashing, one accepted attempt per machine, parallelism `1`,
seed `0` or not applicable, the single command-duration boundary, exactly two
local fixture repositories, one minimal golden output per fixed tool version,
and the agent stop matrix are also fixed protocol rules rather than open
execution choices.

These details must be recorded before their first accepted execution and must not be inferred from the results.
