# Histórico de implementação da ferramenta de mutação

Arquivo integral do README anterior à etapa 7 da refatoração, em 24/10/2026.
Datas, resultados, justificativas e limitações abaixo são registros históricos.
Expressões como “current status” descrevem a data original de cada seção.
Não representam nova coleta, nova validação nativa ou novo aceite científico.
Links relativos foram ajustados; os registros não foram reescritos.

Consulte o [README ativo](../../../tools/mutation-analysis/README.md),
o [estado da trilha](status-pt-br.md) e o
[registro da refatoração](refactoring-progress-pt-br.md).
Evidências locais referenciadas podem não existir em um checkout somente de fontes.

---

# Mutation analysis

Independent Java/PIT and Python/Cosmic Ray foundations for the temporal
mutation track. Python >=3.11 is required; runtime code uses the standard
library. Methodology: [protocol proposal](protocol-proposal-pt-br.md).

Scope: [M01–M15](implementation-plan-pt-br.md).

AWS EC2 Linux VM execution: [Portuguese operational guide](aws-vm-pt-br.md).
`python -m mutation_analysis.aws_vm` orchestrates technical preparation and,
after existing responsible approval checks, official collection. Docker runs
on the instance; operational metadata uses IMDSv2 without AWS SDK dependencies
or IAM credentials. The integration does not execute development runs or
provision cloud resources; the real EC2 trial remains pending.

**Operational revision, 6 October 2026:** new executions use
[`mutation-flow-v2`](optimized-flow-pt-br.md).
Technical qualification enumerates the full production inventory and tests a
deterministic sample. Responsible collection approval precedes three complete,
independent repetitions per distinct file set; final corpus acceptance follows
native audit of those runs. Complete development runs are optional. Identical
conditions use explicit references, not additional measurements. The dated
acceptance sections below describe historical contracts and evidence.

**Current status, verified 6 October 2026:** see the [track status](status-pt-br.md). M16 remains incomplete. The real Werkzeug attempt with a 600-second per-mutant limit passed baseline/scopes but stopped on 5 October at session 39 with Docker exit 125 (`unexpected EOF`); 38 of 54 sessions were audited. Its native decision is `blocked`, with `qualified=false`. No five-scope development or official measurement was completed. The dated acceptance sections below are historical snapshots; their pending/running statements do not supersede this status.

Profile/configuration validation, immutable persistence, Git scopes, Docker
execution, the default baseline path and Java class mapping are implemented.
Both profiles remain **selected, not qualified**. M08 has native PIT 1.24.0
implementation evidence with Maven and Gradle fixtures, including full-suite
baselines, effective options, native XML and executed mutants. Scientific
measurement and real corpus acceptance remain pending. M09–M10 now have native
Cosmic Ray 8.7.0 fixture evidence with an explicitly authorized pre-init adapter.
M11 structural normalization and M12 condition/repetition execution are implemented.
Python status normalization now requires the explicitly authorized structured
timeout observer. Historical unobserved sessions remain blocked. Official execution
requires responsible collection approval for the new flow. M13 corpus consolidation is implemented;
real acceptance remains blocked without supplied candidates, individual screening
links and qualified profiles. Temporal reporting reconstructs mode-specific
results without executing tools or granting qualification.
Container sysctl configuration is outside the
current scope, by explicit decision of the responsible operator.

## Installation and commands

From this directory, using a Python environment with setuptools >=68:

```powershell
python -m pip install --no-build-isolation --no-deps .
python -m mutation_analysis --help
mutation-analysis --help
python -m unittest discover -s tests -v
```

The CLI lists `validate`, `scopes`, `baseline`, `qualify`, `run`, `report`,
and `corpus`. `validate`, `scopes`, `baseline`, Java/Python `qualify`, `run`
and `corpus` are operational; `report` reads their preserved results.
`qualify` and `run` require matching complete baseline evidence. Java `qualify`
records PIT capability evidence without marking a research profile or corpus
candidate qualified. `report` requires valid results for all five scopes.
`corpus` preserves a decision even when the supplied list or candidate evidence
is missing; blocked corpus consolidation returns nonzero.
`run` and `report` require `--mode development|official`;
`corpus` takes `--configs`, while the other commands take `--config`.

## Explicit configuration

[project-config.example.json](../../../tools/mutation-analysis/examples/project-config.example.json) is an
illustrative **array of three templates**, for Python, Maven and Gradle.
Copy one object to `PROJECT.json`; the CLI accepts one project object, not
the template array. Replace `repository_path`, `anchor_sha`, `dockerfile`
and `build_context` with existing local inputs. Adapt production roots,
explicit exclusions and commands to the candidate's full original suite.
These templates are not accepted candidates or executed results.

Local relative filesystem inputs resolve beside `PROJECT.json`. Source and
class paths are literal relative POSIX paths, without globs or traversal;
only `production_roots` permits `.`. No exclusion is inferred from a name.
Validation never executes project commands. Baseline preserves its argument
vector; mutation tests add the supported runner's fail-fast flag.
`validate` only invokes read-only Git object inspection to require an existing
full 40-digit commit SHA. Clean HEAD and complete history checks belong to M04.
All timeouts are positive integer seconds, excluding booleans.
Optional `workers` is a positive integer, default `1`. It controls isolated
Python file sessions or PIT native threads and is frozen before baseline.

Java requires `build_system`, `build_argv`, nonempty `class_output_paths`,
and `pit_argv`. Exactly one standalone `{filter}` follows `--settings`
for Maven or `--init-script` for Gradle. Java `qualify` verifies effective native
options against that filter. Python requires `mutant_timeout_seconds`.
`container_sysctls` is not accepted, including `{}`. Remove that obsolete field
from configurations before using the current version. No sysctl adjustment is
applied by the executor. Reconsideration requires demonstrated project need and
a new explicit decision.
Unknown fields, including profile/version/operator overrides, fail with the
field name. No project configuration can replace the packaged profiles.

PIT 1.24.0 preserves exactly `CONDITIONALS_BOUNDARY`,
`NEGATE_CONDITIONALS`, `MATH`, in order. `MATH` retains its entire native
scope, including operations beyond addition/subtraction. Cosmic Ray 8.7.0
preserves the ten ordered native IDs from the proposal. Qualification is
separate from fixture evidence; this package never treats local tests as qualification.

## Artifact persistence

Use the project's `OUTPUT/<project_id>/` as the root passed to
`write_immutable_bytes`, `write_json_once`, `write_file_once`, and
`write_report_projection`. Destinations are relative POSIX paths.
Traversal, absolute paths, symlinks and Windows junctions are rejected,
including links in the root's ancestry. JSON uses UTF-8, sorted keys,
an ending LF and strict JSON numbers.

Immutable evidence is written to a temporary file, flushed and published
with an exclusive hard link. A second or concurrent publication cannot
replace existing bytes. Filesystems without hard-link support fail rather
than silently weaken publication. Only root `report.json`/`summary.json` (JSON objects)
and `report.md` (text) can be atomically replaced. M03 tests reconstruct illustrative
projections from preserved fixture inputs and logs.

## Reproduce one project

Run these commands from `tools/mutation-analysis/` after installing the package.
`PROJECT.json`, `PROJECT-LIST.json` and `OUTPUT` are illustrative paths, not
supplied candidates or records of native executions. A project list is a JSON
array of configuration paths, resolved beside that list. Copy one object from
the example templates to a project file, not the entire template array.

```powershell
mutation-analysis validate --config PROJECT.json
mutation-analysis scopes --config PROJECT.json --output OUTPUT
mutation-analysis baseline --config PROJECT.json --output OUTPUT
mutation-analysis qualify --config PROJECT.json --output OUTPUT
mutation-analysis run --config PROJECT.json --output OUTPUT --mode development
mutation-analysis report --config PROJECT.json --output OUTPUT --mode development
# Supply the responsible schema-v2 collection approval after reviewing qualify:
mutation-analysis run --config PROJECT.json --output OUTPUT --mode official
mutation-analysis report --config PROJECT.json --output OUTPUT --mode official
mutation-analysis corpus --configs PROJECT-LIST.json --output OUTPUT
```

`python -m mutation_analysis` accepts the same arguments as `mutation-analysis`.
Exit 0 means the requested operation completed; nonzero means an error or
blocker, printed with its cause. `validate` checks supplied inputs, `scopes`
preserves the Git inventory/history, `baseline` builds and freezes the
environment and executes the complete supplied suite, and `qualify` preserves
native capability checks. Success does **not** set `profile.qualified=true`.
Development requires matching complete native checks. `corpus` consolidates
existing evidence without executing projects and preserves blocked decisions;
screening counts alone never establish acceptance.

Native project builds/tests/mutation run only in Docker Linux. Prepare the
project Dockerfile/build context with dependencies and the fixed native tool
version. The build stage may prepare dependencies; measured executions use the
frozen image digest, configured non-root user, networking disabled and a
disposable checkout. Inputs are mounted separately, and native outputs and
receipts are preserved. Runtime does not mount host credentials or the Docker
socket. Preserve executable Git modes and LF bytes for Linux scripts. Original
production files, imports, dependencies and tests remain available in every
scope. The candidate's commands never run directly on the host.

`full` contains every explicitly eligible production file at the anchor SHA.
Windows select those files whose rename lineage changed within inclusive
3, 6, 9 or 12 calendar months, using complete first-parent history and UTC
committer dates. The nesting is `3 ⊆ 6 ⊆ 9 ⊆ 12 ⊆ full`. Windows never check out
older versions or remove tests. Java maps selected sources to exact compiled
classes, including inner classes; Maven settings or a Gradle init script supply
the native filter before execution. Python uses one Cosmic Ray session per
selected file and restricts the native operator registry before `init`.

The PIT profile selects `CONDITIONALS_BOUNDARY` (`x < y` becomes `x <= y`),
`NEGATE_CONDITIONALS` (`x == y` becomes `x != y`) and `MATH` (`a + b` becomes
`a - b`, retaining its other native arithmetic/integer operations).
Cosmic Ray selects these ten literal IDs:

```text
core/ReplaceComparisonOperator_Lt_LtE
core/ReplaceComparisonOperator_LtE_Lt
core/ReplaceComparisonOperator_Gt_GtE
core/ReplaceComparisonOperator_GtE_Gt
core/ReplaceComparisonOperator_Eq_NotEq
core/ReplaceComparisonOperator_NotEq_Eq
core/ReplaceAndWithOr
core/ReplaceOrWithAnd
core/ReplaceBinaryOperator_Add_Sub
core/ReplaceBinaryOperator_Sub_Add
```

They implement `<`/`<=`, `>`/`>=`, `==`/`!=`, `and`/`or` and `+`/`-` in both
directions. These expressions illustrate operators; they are not executed
candidate results. Python's TOML uses the full available suite with `-x`
for pytest or `-f` for unittest; custom runner commands remain unchanged.
PIT keeps the available full suite, fixes `fullMutationMatrix=false` and native
`timeoutFactor=1.25` and `timeoutConstant=4000` ms. These differ from the overall
command timeout. Python's per-mutant timeout is likewise separate. Its structured
observer distinguishes actual timeout from a failing test printing `timeout`.
Historical sessions without that evidence cannot be normalized retrospectively.

## Outputs and interpretation

```text
OUTPUT/<project_id>/
  project.lock.json
  scopes.json
  image-build/{receipt.json,stdout.log,stderr.log}
  baseline/{receipt.json,stdout.log,stderr.log}
  qualification/{profile.json,native/,decision.json}
  runs/<full|3|6|9|12>/<development|official>/rep-<1|2|3>/
    input.json
    native/
    mutants.jsonl
    result.json
    timing.json
  # An identical noncanonical scope contains only reference.json.
  report.json
  report.md
  summary.json  # Complete validated official execution only.
OUTPUT/corpus/mutation-corpus.json
```

Inputs, native evidence and results are immutable. Use a fresh output root for
a new attempt; partial sessions are neither resumed nor overwritten. Reports
are replaceable projections. Each generation reads only the requested mode;
switching modes may replace `report.json`/`report.md`, never execution evidence.
Both reports name the mode and identify input/result/normalized/native paths.

### Final structured summary

`report --mode official` publishes `summary.json` **after** the complete official
report validates and both detailed projections are written. All five windows
must be present; every distinct nonempty condition requires three complete
repetitions accepted by the conclusive consensus policy. Empty scopes remain
explicit markers. Missing, corrupt, blocked, incomplete or unsupported evidence prevents publication or replacement of
the summary. `validate`, `scopes`, `baseline`, `qualify`, `run` and development
reporting do not publish it. A later failed report keeps an earlier valid summary.

The versioned JSON contains project/SHA/tool, frozen suite commands and production
scope, completion and stability, counts and raw score per window, timing in
seconds (median/minimum/maximum/range), time savings, counts of full killed/surviving
mutants included or omitted, and counts of new identities/status changes.
It keeps all five rows and marks shared measurements; aggregate condition time
and repetition counts include canonical conditions only. Condition time excludes
image preparation, baseline, qualification and reporting. Undefined values stay
`null`; no ideal window or scientific acceptance is inferred.

`acceptance.state="not-evaluated"` means this reporting step does not perform the
separate `corpus` native audit. It is not a replacement for a corpus decision.
Test exclusions and image patches are not inferred; consult frozen commands,
responsible authorization and image evidence for such adaptations. Detailed
identity lists and native paths remain in the existing reports and immutable
execution tree. The summary references only these entry points. Development
reporting can later replace `report.json`/`report.md`; `summary.json` remains bound
to its stated official mode and immutable official runs.

**M14 decision authorized on 3 October 2026:** the plan asks for non-mappable
mutants without defining that category, while M11 rejects missing structural
identities. Two alternatives were presented: automatic identity comparison with
non-mappable groups for unavailable conditions; or manual review of every
unmatched identity before classifying absence/novelty. The responsible operator
selected the first. In complete comparisons, full-only identities are absent,
window-only identities are new, and shared identities are present even when
their outcomes change. If a blocked/incomplete/unstable condition prevents a
valid comparison, known full killed/surviving identities are non-mappable;
absence, retention and time savings remain undefined. If full itself is
unavailable, its population is unknown. Malformed identities remain errors,
never an invented mapping. An empty scope is a valid empty set, with absent
full identities but no time saving. A zero full group has undefined retention.

Counts retain generated, killed, survived, uncovered, timeout, invalid, error
and excluded separately. Raw score is `killed / (killed + survived + uncovered)`;
zero denominator means `null`, not zero. `equivalent_mutants` stays `null`.
The theoretical `DM / (M - EM)` cannot be calculated while EM is unknown.
Illustration only: killed=2, survived=1, uncovered=1 gives raw score 0.5.
The same score after removing mutants does not demonstrate preserved information.
Survival alone establishes neither equivalence nor a test gap.

`complete` identifies a finished normalized condition. `empty-scope` records
an empty selected file set with no tool invocation, score, duration or time
saving. `incomplete` preserves failures/timeouts/interruption without an
established native population or score. `unstable` records differing identity
sets or native/canonical outcomes across repetitions. `blocked` records a
prerequisite failure. Development reports retain non-comparable states and
reasons; official reports refuse blocked/incomplete data and unsupported
instability. Status instability covered by the consensus policy below is
accepted only as a derived population, preserving raw unstable observations.
Malformed or missing artifacts cause an error rather than invented results.

**Decision authorized on 12 October 2026:** official reports use
`conclusive-consensus-v1` after three complete repetitions with identical mutant
identities. A unique killed or surviving outcome is retained despite timeout/error
observations; killed/survived conflicts and timeout/error-only cases remain separate
and outside the score. Uniform uncovered outcomes retain their existing treatment.
Every consolidated mutant records its supporting observations and native paths.
Raw `unstable` results and strict `stable=false` remain visible. Reports can
reprocess complete historical evidence without executing tools; corpus acceptance
still replays native evidence and frozen authorization. This retrospective policy
was explicitly selected for Commons CSV; see the research protocol decision.

Development has one repetition and is visibly **não oficial**. New official measurement
requires responsible collection approval and three independent complete
repetitions per distinct nonempty file set; empty scopes use one marker. Reports show raw
durations, median, minimum, maximum and range (`maximum - minimum`) for those
three complete repetitions. New `duration_seconds` measures elapsed wall time
including condition setup, generation, execution, dump/audit and normalization.
Image preparation, baseline, qualification and report generation stay outside
that measurement. `timing.json` preserves native effort separately: PIT command
time or summed Cosmic Ray `init + exec`. Shared conditions name their canonical
source and never claim independent observations.
The acceptance audit compares native receipt sums with an absolute tolerance of
one microsecond (`1e-6` seconds), with no relative tolerance, to accommodate
floating-point grouping. Missing, nonfinite or negative durations remain blocked.
Time savings accompany identity/status losses within one project; Java/Python
scores are never added or directly ranked, and no universal threshold is imposed.

After technical validation and responsible collection authorization, use the
official commands in “Reproduce one project”. Those examples do not constitute
authorization or evidence of official measurement.

## Historical M01–M03 acceptance evidence

Verified on 2026-10-03 with the existing Python 3.12.14 runtime and setuptools
84.0.0. No dependency was downloaded. Commands below ran from the repository
root unless another working directory is stated.

Setup used the existing bundled interpreter; `python` was unavailable on PATH:

```powershell
& C:/Users/nicho/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe -m venv --system-site-packages tools/mutation-analysis/.venv
```

Command references for the acceptance matrix:

```powershell
# T1: M01 profile checks — 5 tests, OK, exit 0.
$env:PYTHONPATH = 'tools/mutation-analysis'
& tools/mutation-analysis/.venv/Scripts/python.exe -m unittest discover -s tools/mutation-analysis/tests -p test_config.py -k ProfileTests -v

# T2: M02 configuration/CLI checks — 19 tests, OK, exit 0.
& tools/mutation-analysis/.venv/Scripts/python.exe -m unittest discover -s tools/mutation-analysis/tests -p test_config.py -k ConfigTests -v

# T3: M03 artifact checks — 11 tests, OK, exit 0.
& tools/mutation-analysis/.venv/Scripts/python.exe -m unittest discover -s tools/mutation-analysis/tests -p test_artifacts.py -v

# T4: non-editable wheel build/install — both exit 0.
& tools/mutation-analysis/.venv/Scripts/python.exe -m pip wheel ./tools/mutation-analysis --no-build-isolation --no-deps --no-index --no-cache-dir --wheel-dir tools/mutation-analysis/.venv/wheels
& tools/mutation-analysis/.venv/Scripts/python.exe -m pip install --no-index --no-deps tools/mutation-analysis/.venv/wheels/tcc_mutation_analysis-0.1.0-py3-none-any.whl
```

The first wheel attempt omitted `--no-cache-dir` and failed with `WinError 5`
at the global pip cache. Disabling the cache resolved that environment issue.
After the final source edit, the wheel was rebuilt and installed with
`--force-reinstall` in this same local environment. Final code wheel SHA-256:
`cf8ce5d90515d12c3b453f6ffe5de07641a4ae97dccf2db42587bf54e7817be8`.

T5/T6 ran from `tools/mutation-analysis/.venv/wheels`, with `PYTHONPATH`
removed, so imports came from installed `site-packages`:

```powershell
Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
# T5: both help entry points — seven commands, exit 0 each.
& ../Scripts/python.exe -m mutation_analysis --help
& ../Scripts/mutation-analysis.exe --help
& ../Scripts/python.exe -c "import mutation_analysis; from mutation_analysis.profiles import load_profile; print(mutation_analysis.__file__); print(load_profile('java')); print(load_profile('python'))"

# T6: filled local template objects — exit 0 each.
& ../Scripts/mutation-analysis.exe validate --config ../acceptance/example-python.json
& ../Scripts/mutation-analysis.exe validate --config ../acceptance/example-java-maven.json
& ../Scripts/mutation-analysis.exe validate --config ../acceptance/example-java-gradle.json
```

T5 loaded PIT 1.24.0 with exactly three IDs and Cosmic Ray 8.7.0 with exactly
ten IDs from the installed package. T6 printed `Valid configuration:
<project_id>; profile selected, not qualified.` for each case. T6 inputs are
local validation fixtures under ignored `.venv/acceptance/`: copies of each
template using the existing TCC checkout and its HEAD as read-only Git
inputs, plus a placeholder Dockerfile. No candidate suite was run. T2 also
proves unchanged templates are rejected and only Git inspection occurs.

Every checkbox below is a **local implementation** acceptance result:

| Plan checkbox | Command | Result and behavior checked |
|---|---|---|
| M01.1 — exact 3/10 lists | T1 | Entire ordered lists equal the proposal table, not just counts. |
| M01.2 — installed package/resources | T4 + T5 | Wheel installs; both JSON profiles load from `site-packages` outside the source directory. |
| M01.3 — invalid profiles fail | T1 | Unknown language/tool, changed version, duplicates, additions, omissions and reordering fail. |
| M01.4 — preserve MATH | T1 | Literal full PIT list retains `MATH`; no arithmetic subset is substituted. |
| M02.1 — two help entry points | T5 | Seven commands, both exit 0. |
| M02.2 — filled example/field errors | T2 + T6 | All three filled templates pass; untouched templates and malformed fields fail with field names. |
| M02.3 — negative validation/no Docker | T2 | Missing/extra fields, SHA, paths, argv, language, profile overrides, Java classes and sysctls checked; validation only runs Git inspection. |
| M03.1 — no second write | T3 | Bytes unchanged after repeat writes; concurrent publication has one winner. |
| M03.2 — contained paths | T3 | Traversal/absolute paths rejected; controlled symlink checks cover leaf/parent/root; real NTFS junction escape rejected. See host limitation below. |
| M03.3 — reconstructible report | T3 | JSON/Markdown fixtures rebuild identically from stored input; original input/log bytes remain unchanged. |

The Windows host refused real symlink creation with `WinError 1314` (required
privilege unavailable). This leaves a **real Windows symlink creation/use
proof unexecuted**, separate from passing unit tests and the real junction
check. Two alternatives for an additional real-symlink proof are: run the
artifact tests on Linux, where the directory-link case creates a real
symlink; or have the responsible operator enable Windows symlink creation
and repeat a real-symlink test. Neither environment change was selected or
performed. This is a host testing limit, not evidence against the contract
or a native qualification result.

Final source checks: nine Python files parsed successfully with Python 3.11
syntax rules under the Python 3.12 runtime; this does not claim a Python 3.11
runtime test. All fourteen new source files passed a trailing-whitespace
scan. `git diff --check` returned 0, with no output; new files were scanned
separately because they are untracked. Installed/source parity confirmed
identical bytes for all seven package modules and both JSON profiles.
The generated `build/` directory was removed after checking its exact
workspace path; ignored `.venv/` contains the wheel and local validation
fixtures. No formatter/linter was installed; black and ruff were unavailable. No
methodological contradiction was found within M01–M03. The general project's
historical MutPy guidance is superseded for this front by the explicitly
selected proposal, as the implementation plan states. No commits were made.

The wheel, installed/source parity and counts above describe the earlier
M01–M03 revision. The following section records M04–M06 separately.

## M04–M06 behavior and historical acceptance evidence

M04 inventories the anchor Git tree by language, literal production roots and
explicit exclusions. `.` selects the entire production root. The checkout must
be clean at the full anchor SHA. Complete first-parent history, UTC committer
dates, inclusive calendar-month cutoffs, 50% Git rename/copy detection and
nearest in-window event distance determine membership. Copies start new
lineages. Removed files never enter `full`; empty or equal windows remain valid.
Shallow, grafted, ambiguous or divergent history blocks. `scopes.json` preserves
ordered inventory and per-file commit/date/distance evidence for all five windows.

M05 runs Docker `create`, `start --attach`, `inspect` and forced removal on a
disposable checkout. The fixed image must exist locally and inspect as Linux.
The project runs as the configured nonroot user, without network, with read-only
image root, UTC and C.UTF-8. `/workspace/repo` and `/output` are writable copies;
`/input` is read-only. Temporary scratch space is `/tmp`. An infrastructure
`/bin/sh` and `id` probe verifies the effective nonroot UID and executable Git
paths before the supplied project command starts. Images lacking these utilities
block with preserved verification evidence. No project command runs on the host;
host subprocesses use argv and `shell=False`. Docker options were checked against
the [official create reference](https://docs.docker.com/reference/cli/docker/container/create/).

The executor compares copied tracked bytes with Git blobs, including LF bytes,
and verifies required executable access inside Linux, including on Windows.
It blocks conversion or lost execution permission instead of modifying the
original. Only configured workspace capture paths are preserved; native output
under `/output` is preserved separately. Escaping checkout symlinks, junctions,
linked evidence and unsupported submodules block. Receipts retain inspection,
exit code, timeout, logs, artifacts and duration from `perf_counter_ns()`.
Timeout stops the container before inspection and capture. Cleanup and inspection
failures cannot produce a completed receipt. Execution never builds an image.

M06 builds from supplied Dockerfile/context, retaining `--iidfile`, image ID,
logs and build receipt. It then runs exactly `baseline_argv` offline in M05,
with the supplied timeout. `project.lock.json` freezes normalized inputs, SHA,
image, commands, selected profile and limits. The profile remains unqualified;
effective mutation-tool version belongs to later qualification. `baseline-completed`
means the declared baseline command completed, not candidate acceptance.
Missing, failed, timed-out, partial or inconsistent native evidence blocks
`qualify` and `run`. A new baseline needs a fresh output root; existing evidence
is never replaced. The responsible operator supplies the full original suite
in `baseline_argv`; this layer does not infer project-specific test inventories
or certify an arbitrary supplied command as a full suite.

Commands below ran from the repository root on 2026-10-03. The native image was
already cached locally; no dependency was installed. This historical image's use
as an infrastructure runtime does **not** transfer its old tool qualification.

```powershell
$env:PYTHONPATH = 'tools/mutation-analysis'
$python = 'tools/mutation-analysis/.venv/Scripts/python.exe'

# T7: focused M04 Git tests, initial revision: 8 tests, OK, exit 0.
& $python -m unittest discover -s tools/mutation-analysis/tests -p test_history_scopes.py -v

# T8: focused M05 local tests: 8 tests, OK (1 native proof skipped), exit 0.
& $python -m unittest discover -s tools/mutation-analysis/tests -p test_oci_executor.py -v

# T9: focused M06 local tests, initial revision: 7 tests, OK (1 native proof skipped), exit 0.
& $python -m unittest discover -s tools/mutation-analysis/tests -p test_baseline.py -v

# T10: real M05 OCI proof: 1 test, OK, exit 0.
$env:MUTATION_TEST_IMAGE = 'sha256:03986f0003ee65f83f4cf1b5dc5c26d53074193fbe8b14b21c4a2bd328817370'
$env:MUTATION_TEST_EVIDENCE = 'C:/Users/nicho/source/repos/TCC-C18/tools/mutation-analysis/.venv/acceptance/m04-m06/proof-1'
& $python -m unittest discover -s tools/mutation-analysis/tests -p test_oci_executor.py -k RealDockerTests -v

# T11: real M06 build/baseline proof: 1 test, OK, exit 0.
$env:MUTATION_TEST_BASE_IMAGE = 'temporal-analysis-cosmic-ray-qualification:8.7.0'
$env:MUTATION_TEST_EVIDENCE = 'C:/Users/nicho/source/repos/TCC-C18/tools/mutation-analysis/.venv/acceptance/m04-m06/proof-2'
& $python -m unittest discover -s tools/mutation-analysis/tests -p test_baseline.py -k RealBaselineTests -v

# T12: complete suite including both native proofs: 60 tests, OK, no skips, exit 0.
$env:MUTATION_TEST_EVIDENCE = 'C:/Users/nicho/source/repos/TCC-C18/tools/mutation-analysis/.venv/acceptance/m04-m06/proof-3'
& $python -m unittest discover -s tools/mutation-analysis/tests -v

# T13: final complete suite after the partial-evidence gate regression:
# 61 tests in 97.227s, OK, no skips, exit 0.
$env:MUTATION_TEST_EVIDENCE = 'C:/Users/nicho/source/repos/TCC-C18/tools/mutation-analysis/.venv/acceptance/m04-m06/proof-4'
& $python -m unittest discover -s tools/mutation-analysis/tests -v

# T14: final wheel build and local reinstall: exit 0 each, no dependencies downloaded.
& $python -m pip wheel ./tools/mutation-analysis --no-build-isolation --no-deps --no-index --no-cache-dir --wheel-dir tools/mutation-analysis/.venv/wheels-m04-m06-final
& $python -m pip install --force-reinstall --no-index --no-deps tools/mutation-analysis/.venv/wheels-m04-m06-final/tcc_mutation_analysis-0.1.0-py3-none-any.whl
```

T12/T13 include the final 10 M04 tests, covering ambiguous renames and grafts in
addition to T7. T13 checks partial evidence before publishing a completed lock,
as well as before later commands. Final boundary-validation checks also passed
in a focused T8 rerun (8 tests, one native skip), before T13 executed both native
proofs again. Native proof directories are immutable: choose a fresh evidence
directory to repeat T10–T12. Without opt-in image environment variables, native
tests explicitly skip; a skip is an unexecuted OCI proof. Docker initially
refused access under the host sandbox; the authorized native calls ran outside
that restriction. No automatic approval rejection occurred.

After T14, both installed help entry points returned 0 with seven commands:
`../Scripts/python.exe -m mutation_analysis --help` and
`../Scripts/mutation-analysis.exe --help`, from `.venv/wheels-m04-m06-final/`.
Installed/source byte comparison passed for all ten package modules. Final AST
checks parsed 15 Python files with Python 3.11 syntax rules under Python 3.12;
this is not a Python 3.11 runtime claim. The source whitespace scan found no
trailing whitespace, and `git diff --check` returned 0. No formatter, linter or
type checker was installed or claimed. Generated `build/` was removed only after
verifying its exact workspace path and that it was not a link. Changes from this
request are limited to the three new modules and corresponding tests, CLI wiring,
the existing future-command test and this evidence README.

| Plan checkbox | Command | Observed result |
|---|---|---|
| M04.1 — full anchor inventory, no removed files | T7 + T13 | Exact language/roots/exclusions inventory; deleted file absent; no tool report or file timestamp used. |
| M04.2 — real Git edge cases and nesting | T7 + T13 | Rename, copy, out-of-order date, permission-only change, exact UTC cutoff, empty/equal windows, merge/first-parent and `3 <= 6 <= 9 <= 12 <= full` verified. |
| M04.3 — event evidence and blocking | T7 + T13 | Every selected file records full commit SHA, UTC timestamp and distance. Shallow history, ambiguous copy/rename, grafts, dirty checkout and divergent HEAD reject. |
| M05.1 — Linux isolation and disposable copy | T10 + T13 | Actual UID 65532, `NetworkMode=none`, read-only image, input mount, executable script, logs and selected capture verified; original source bytes and Git status unchanged. |
| M05.2 — distinct timeout/nonzero and cleanup | T8 + T10 + T13 | Exit 7 differs from command timeout with null exit code; both retain logs. Inspect of each removed native container fails as expected. |
| M05.3 — no host project command/shell=True | T8 + T13 | Host boundary test asserts argv and `shell=False`; fixture commands execute through Docker only. |
| M06.1 — frozen image/SHA and full-suite native output | T9 + T11 + T13 | Python fixture's entire original suite reports `Ran 2 tests`, `OK`; lock/build/baseline receipts agree on image and SHA. Java command/profile freezing is locally tested. |
| M06.2 — fail/timeout/partial blocks qualify/run | T9 + T11 + T13 | Actual failing suite and timeout publish `blocked` locks. Local missing/incomplete/inconsistent receipts and changed suite reject; partial logs block before a completed lock is published; CLI `qualify/run` cannot advance. |
| M06.3 — original checkout unchanged after failure | T9 + T11 + T13 | Original file bytes and clean Git status checked after native success, failure and timeout. |

Preserved native evidence lives under ignored
`.venv/acceptance/m04-m06/`. Final T13 M05 receipts/logs are in
`proof-4/{success,nonzero,timeout}/`; workspace capture and native output
are in `proof-4/success/native/`. M06 records are in
`proof-4/baseline/{success,failure,timeout}/python-fixture/`, including
`project.lock.json`, `image-build/` and `baseline/`. Earlier proof-1/proof-2 records
and proof-3 remain preserved. Synthetic projects are not corpus candidates; no native Java
candidate suite or PIT/Cosmic Ray mutation profile was qualified here.

The first T8 attempt failed because the CRLF test changed bytes without asking
Git to perform a clean CRLF checkout. The test was corrected to delete and
restore the fixture file through Git; it now proves a clean Git checkout can
still have converted bytes and that execution blocks before the project starts.
The implementation never rewrites original project bytes.

### Container sysctl support removed

On 2026-10-03, the responsible operator explicitly chose to remove this support
and reconsider it only if a real need is demonstrated. Configuration, typed
project records, executor arguments, native receipts and examples no longer
provide sysctl settings. The `container_sysctls` key is now an unknown-field
error, including when its value is `{}`. There is no pending evidence-input
choice or sysctl-specific prerequisite for baseline.

The earlier blocked lock at
`.venv/acceptance/m04-m06/sysctl-contract/fixture/project.lock.json` is retained
as historical evidence of the previous contract. Existing immutable native
receipts and project locks remain unchanged; they describe the revision that
produced them. Earlier test commands/counts above are historical as well.
Do not edit old locks to migrate them. Establish the current baseline in a fresh
output root when an older lock contains the removed configuration field.

A later real candidate failure may justify a new proposal. Preserve that failure
and request an explicit scope decision before reintroducing kernel adjustments.
The new regression tests reject the obsolete field for Python, Maven and Gradle
before native calls and check that the executor emits no `--sysctl` option.

M07 is ready to start. M09's pure mapping foundations are available; its native
dump proof requires the later Cosmic Ray integration. M08 follows M07 and needs
native PIT evidence. Real candidate baselines require projects/configurations
from the responsible operator. M10, candidate acceptance and official
measurements remain pending. No mutation profile is qualified by these fixtures.
No TCC-C18 commits were made; test Git commits exist only in temporary repositories.

### Verification after support removal

On 2026-10-03, focused configuration tests passed (24 tests, exit 0). Focused
executor tests passed (8 tests, one native proof skipped in that local command,
exit 0). The complete suite then executed both native proofs: **61 tests in
100.976 seconds, OK, no skips, exit 0**.

```powershell
$env:PYTHONPATH = 'tools/mutation-analysis'
$python = 'tools/mutation-analysis/.venv/Scripts/python.exe'
& $python -m unittest discover -s tools/mutation-analysis/tests -p test_config.py -v
& $python -m unittest discover -s tools/mutation-analysis/tests -p test_oci_executor.py -v

$env:MUTATION_TEST_IMAGE = 'sha256:03986f0003ee65f83f4cf1b5dc5c26d53074193fbe8b14b21c4a2bd328817370'
$env:MUTATION_TEST_BASE_IMAGE = 'temporal-analysis-cosmic-ray-qualification:8.7.0'
$env:MUTATION_TEST_EVIDENCE = 'C:/Users/nicho/source/repos/TCC-C18/tools/mutation-analysis/.venv/acceptance/m04-m06/proof-5-no-sysctls'
& $python -m unittest discover -s tools/mutation-analysis/tests -v

& $python -m pip wheel ./tools/mutation-analysis --no-build-isolation --no-deps --no-index --no-cache-dir --wheel-dir tools/mutation-analysis/.venv/wheels-no-sysctls
& $python -m pip install --force-reinstall --no-index --no-deps tools/mutation-analysis/.venv/wheels-no-sysctls/tcc_mutation_analysis-0.1.0-py3-none-any.whl
```

Wheel build and local reinstall returned 0 without downloading dependencies.
Both installed help entry points returned 0 from `.venv/wheels-no-sysctls/`;
installed/source bytes matched for all ten package modules. Inspection confirmed
the removed dataclass field and executor argument are absent. Python 3.11 syntax
checks passed for 15 files under Python 3.12; no Python 3.11 runtime was claimed.
`git diff --check` passed. Native evidence is preserved in
`.venv/acceptance/m04-m06/proof-5-no-sysctls/`, alongside the unchanged earlier
proof directories. These runs prove infrastructure behavior on fixtures;
they do not qualify mutation profiles or validate the scientific hypothesis.

## Historical M07 implementation and initially blocked M08 evidence

This records the initial attempt. The M08 completion section below supersedes
its implementation status and pending decisions while preserving failed evidence.

Verified on 2026-10-03. The initial request created only `java_mapping.py`, `pit.py`,
their two test modules, and the Maven/Gradle source fixtures. This README records
the acceptance evidence. Existing configuration, CLI, baseline, Docker executor,
profiles, protocol and implementation plan were not changed. No TCC commit was
made. Temporary fixture Git commits are test data.

M07 builds with the supplied `build_argv` through M05, using the image frozen by
M06. It captures only configured `class_output_paths` and preserves
`qualification/native/build/` and `qualification/native/java-mapping.json`.
The host reads class metadata without running bytecode. Package declarations
from canonical Git source bytes plus `SourceFile` select the source; class names
come from `this_class`. Inner classes receive separate exact targets. No `Foo*`
glob is used. The parser follows the [JVM class format](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html),
supports major versions 45–69 and JVM modified UTF-8, and fails on unknown tags,
unsupported versions, malformed references, missing/duplicate `SourceFile`,
truncation and trailing bytes. Ambiguous sources, unmapped classes and duplicate
binary class names block. Sources requiring Unicode-escape preprocessing or a
non-UTF-8 encoding currently block with explicit errors; they are not guessed.

M08 foundations generate Maven settings with exact classes, the three selected
mutators, XML under `/output/raw`, one thread, explicit timeout factor 1.25,
constant 4000 milliseconds and `pit.dryRun`. Native Maven property names are
used alongside the documented `pitest.*` aliases; those aliases alone require a
candidate-specific POM bridge. The supplied argument vector is preserved except
for `{filter}` becoming `/input/filter`. Configuration, request and executor
receipts are immutable. XML audit rejects any class outside the selected map,
any unexpected native mutator, missing complete-report declaration, truncation,
duplicate identity or unfinished execution status. It retains every MATH record
without selecting arithmetic descriptions. Status normalization and scores
remain M11. Empty scopes create no filter and start no PIT command.

`execute_pit` is a low-level evidence operation, not a qualification decision.
Its selected version in `request.json` is not an effective-version observation.
It does not prove that a candidate consumed every option or retained its full
suite. The CLI `qualify` therefore remains blocked after its baseline gate.
No profile or candidate is qualified by this implementation or by these fixtures.

Commands ran from the repository root with the existing Python 3.12.14 venv.
No dependency was installed or downloaded. N1/N2 required access to Docker
outside the host sandbox; automatic approval review did not reject them.

```powershell
$env:PYTHONPATH = 'tools/mutation-analysis'
$python = 'tools/mutation-analysis/.venv/Scripts/python.exe'

# L1: complete local suite — 84 tests in 68.957s, OK, exit 0;
# four opt-in native proofs skipped in this command.
& $python -m unittest discover -s tools/mutation-analysis/tests -v

# Native commands used this already-cached Linux image (JDK 21.0.10):
$env:MUTATION_JAVA_TEST_IMAGE = 'sha256:7b9d623c021f7bbf8fcc3ee0257a86499e3e2960f0393053ea3a40fece86e85a'

# N1: all M07 tests, including real fixture javac — 12 tests in 13.227s,
# OK, no skips, exit 0. Original source bytes and clean Git status preserved.
$env:MUTATION_JAVA_TEST_EVIDENCE = 'C:/Users/nicho/source/repos/TCC-C18/tools/mutation-analysis/.venv/acceptance/m07-m08/final-m07'
& $python -m unittest discover -s tools/mutation-analysis/tests -p test_java_mapping.py -v

# N2: M08 local foundations plus a real missing-PIT failure — 11 tests
# in 9.474s, OK, no skips, exit 0. The PIT command itself exits 1.
$env:MUTATION_JAVA_TEST_EVIDENCE = 'C:/Users/nicho/source/repos/TCC-C18/tools/mutation-analysis/.venv/acceptance/m07-m08/final-m08'
& $python -m unittest discover -s tools/mutation-analysis/tests -p test_pit.py -v

# W1: tracked whitespace validation — exit 0.
git diff --check
```

N1 compiles the Maven fixture's actual production sources with `javac -g` in
Docker, including comparison, condition, full arithmetic examples, inner class,
same-basename class in another package, and `Foo/Foobar`. Its baseline gate is
explicitly stubbed to use the cached image: this is a class-mapping infrastructure
proof, not a new candidate baseline or full-suite qualification. Baseline-gate
success/failure and frozen-image/build arguments have separate local tests.
Native Gradle compilation and the fixtures' JUnit suites were not run.

Full N1/N2 unittest transcripts are preserved in ignored
`.venv/acceptance/m07-m08/final-m07.log` and `final-m08.log`.
N1 class files, mapping, stdout/stderr and Docker inspections are under
`final-m07/java-fixture/qualification/native/`.
N2 configuration, request, stdout/stderr and inspection are under
`final-m08/pit-missing/`. A fresh evidence directory is required to repeat native
commands. Earlier `native-mapping-1/` and `native-prerequisites-{1,2}/` attempts
remain preserved.

| Plan checkbox | State | Command and observed evidence |
|---|---|---|
| M07.1 — inner class, package homonym, Foo/Foobar | Complete | N1: exact `a.Foo` and `a.Foo$Inner`; `a.Foobar` and `b.Foo` remain separate. Native class files and canonical map preserved. |
| M07.2 — SourceFile, inner classes, unknown pool and truncation | Complete | L1 + N1: every truncated prefix rejects, known double-slot constants parse, unknown tags/version reject, missing/duplicate SourceFile and malformed references reject. Real javac metadata parses. |
| M07.3 — no source or two possible sources | Complete | L1 + N1: zero/multiple package-and-SourceFile matches block; package mismatches and duplicate binary classes block. |
| M07.4 — empty scope avoids broad filter/PIT | Complete | L1 + N2: target tuple stays empty; no output/filter is created and the Docker executor is not called. |
| M08.1 — Maven and Gradle native enumeration/execution | Blocked | N2: native Maven plugin resolution exits 1; no enumeration/XML. Gradle has a documented suite-filter conflict and no runtime in the inspected image. Source fixtures exist; both native mutation proofs remain pending. |
| M08.2 — real XML/profile/scope and partial blocking | Blocked, local audit tested | L1 + N2 reject synthetic out-of-scope classes, mutators, partial/truncated XML and missing fields. No real successful PIT XML exists for this request. |
| M08.3 — at least one executed mutant | Blocked | N2 produced no mutations.xml or executed mutant. A successful negative test does not satisfy this checkbox. |
| M08.4 — full native MATH scope counted | Blocked, local retention tested | L1 + N2 retain synthetic multiplication/division/remainder/bitwise/shift records alongside addition/subtraction. No native MATH execution/count was proved. |

### Pending decisions and preserved blockers

The Gradle fixture pins plugin 1.19.0. Its [tagged implementation](https://github.com/szpak/gradle-pitest-plugin/blob/release/1.19.0/src/main/groovy/info/solidsoft/gradle/pitest/PitestPlugin.groovy#L136-L142)
sets `task.targetTests` to `task.targetClasses` when `extension.targetTests` is
absent. Consequently, exact production-class targets can exclude `tests.ProductionTest`.
The initial analysis incorrectly read M08 as forbidding every `targetTests`
setting. The plan actually forbids settings that reduce the suite. The source
evidence established the need to override that default, not a methodological
contradiction. Two alternatives were submitted; the responsible operator later
authorized option 1A in the completion section:

1. Permit an explicit test filter covering the entire available suite, with
   native evidence that all original tests remain available.
2. Retain the prohibition and block incompatible Gradle plugins until a plugin
   can prove complete-suite preservation without that override.

N2 provides a separate native environment blocker. Maven reports:

```text
Plugin org.pitest:pitest-maven:1.24.0 or one of its dependencies could not be resolved
```

The preserved stdout says the artifact was not downloaded and cannot be
resolved in offline mode. Receipt: `state=blocked`, `native_exit_code=1`,
`timed_out=false`; no XML was produced. The inspected Commons CSV and jsoup
cached images did not contain PIT or Gradle. This does not establish that no
other environment exists. Two environment alternatives await authorization:
prepare fixture Docker images with downloads only during image build, or retain
the current cache and leave native M08 blocked. The responsible operator later
authorized the first alternative (2A). No mutation-tool fallback was introduced.

The first N2 test incorrectly expected the receipt state `failed`; M05 uses
`blocked` for native nonzero exits. Its test assertion was corrected without
changing the executor or the failed native evidence. The first local filter
test also expected a ValueError on overwrite; the correct existing contract is
ImmutableArtifactError. Both failures and final results are described here.

Final checks also parsed the four new Python files with
`ast.parse(..., feature_version=(3, 11))` under Python 3.12 and scanned the new
Python/Java/XML/Groovy files for trailing whitespace: all passed, exit 0.
This is a syntax check, not a Python 3.11 runtime claim. `git diff --check`
returned 0 after the final README edit. No formatter, linter or type checker
was installed or claimed.

M07 is complete at implementation level. M08 remains partial and blocked;
effective PIT version, option consumption, separate Maven enumeration/execution,
Gradle integration and successful native results remain pending. M09 can start
with its independent pure mapping work. Java tasks requiring successful PIT
qualification, including the Java execution path of M12/M16, cannot advance.
No official measurement or scientific validation was performed.

## M08 completion after decisions 1A and 2A

The responsible operator authorized both decisions on 2026-10-03:

- **1A:** explicitly keep all available Gradle tests through `targetTests=['*']`,
  independently of the exact production-class targets. The native PIT options
  resolve that value to `[^.*$]`. Maven retains its native full-suite discovery.
- **2A:** prepare separate Maven and Gradle fixture images. Dependencies download
  only during image build. Baseline, compilation, enumeration and mutation then
  execute offline in the frozen image, with M05 network isolation, read-only
  root filesystem, non-root user and disposable canonical Git copies.

Changes are limited to `pit.py`, the Java `qualify` CLI path, `test_pit.py`, this
README and the two Java fixtures. New fixture files are their Dockerfiles and
the Gradle launcher `run-gradle`. No dependency was installed on the host, no
candidate build file was edited, and no TCC-C18 commit was made.

Java `qualify --config PROJECT.json --output OUTPUT` now requires the matching
M06 baseline, builds the M07 source-to-class map and executes native checks in
`full` and, when nonempty and different, the three-month scope. Maven first
enumerates with `pit.dryRun=true`, then executes. Native identities must match
between those two reports. Gradle inventories the complete execution XML and
records `enumeration_separate=false`; no dry-run API is presumed.

The supplied `pit_argv` consumes `/input/filter`. Maven receives settings;
Gradle receives an init script after project evaluation. Native `ReportOptions`
must confirm exact classes, all three mutators, XML, `/output/raw`, one thread,
timeout factor 1.25, constant 4000 milliseconds and no timestamped directories.
The audit verifies the effective PIT engine version from the native classpath,
the Maven goal version, and Gradle's resolved engine and plugin artifact.
Missing/ambiguous options, exclusions, failed/incomplete receipts, XML/count
disagreement, unexpected classes/IDs, duplicate identities, malformed XML and
unfinished execution statuses block the decision. Test targets must stay the
same when production targets shrink. Operator observations preserve canonical
source lines, native descriptions, identities, opportunity counts and executed
counts. Empty scopes still do not start PIT or create a broad filter.

Evidence is immutable under `qualification/`: `profile.json`, `decision.json`,
the M07 mapping/build and native per-scope enumeration/mutation folders. Each
native attempt preserves its filter, request, receipts, stdout/stderr,
container inspection and XML. The Gradle task additionally records effective
properties, Gradle version and plugin artifact in `effective-options-_.json`.
A repeated qualification refuses to overwrite evidence.

`decision.json` uses `state=complete` for successful native capability checks.
Both it and the packaged/locked profile retain `qualified=false`; candidate
acceptance is explicitly not evaluated and belongs to M13. These fixtures
demonstrate implementation behavior, not qualification of a research profile,
acceptance of a real corpus project, official measurements or scientific
validation. Python `qualify` remains pending M10; `run` remains pending M12.

### Native evidence and corrected XML interpretation

The Maven fixture pins PIT Maven 1.24.0. The Gradle fixture uses Gradle 8.14.3,
plugin 1.19.0 and PIT engine 1.24.0. Both use JDK 21.0.10, JUnit 5.14.4 and
PIT JUnit 5 plugin 1.2.3. Image preparation uses the already-cached
`temporal-analysis-commons-csv-coverage:20260923-r1` as a JDK/Maven base;
its old scientific/tool state is not inherited. Reproduction needs that local
base image and network access during build. Runtime does not need network.

Maven's frozen image is
`sha256:262a2dbf1e60cd73f38482ef5bab62cbe0aef3322252d6e7b306795a487b116b`.
Gradle's final fixture image is
`sha256:e88507daffc7866cddd91200bbce4dbaf25401266912e73b8e5f9007c72c8d10`.
The Gradle launcher copies the prepared cache to writable executable `/tmp`
before invocation. This resolves Gradle's native-library write requirement on
a read-only image; its cost remains inside the command duration.

Actual PIT 1.24.0 execution emits `<mutations partial="true">`. Rejecting that
flag as an unfinished report was an incorrect parser assumption. Preserved
`javap -c -p` output from the fixed native `pitest-entry-1.24.0.jar` proves that
`XMLReportFactory` passes `ReportOptions.shouldReportCoverage()` to
`XMLReportListener.partialCoverage`. The flag concerns coverage reporting.
The parser accepts the native true/false values; completeness instead requires
successful native execution, a matching summary count, terminal statuses and,
for Maven, enumeration/execution identity agreement. XML was not modified and
no coverage option was changed to force a different flag. The plan's requirement
to block genuinely incomplete reports remains enforced.

Each fixture has two original JUnit test methods in `tests.ProductionTest`.
The baseline runs both. Native coverage collection keeps both methods available
in `full` and the restricted scope. The two old source files deliberately stay
outside the three-month scope; their tests remain present. Native XML counts:

| Build system | Scope | Native mutants | Killed | Survived | Native MATH records |
|---|---|---:|---:|---:|---:|
| Maven | full | 24 | 22 | 2 | 21 |
| Maven | 3 months | 22 | 20 | 2 | 19 |
| Gradle | full | 24 | 22 | 2 | 21 |
| Gradle | 3 months | 22 | 20 | 2 | 19 |

The other native records are one `ConditionalsBoundaryMutator` and two
`NegateConditionalsMutator` records per scope. MATH includes native addition,
subtraction, multiplication, division, modulus, AND, OR, XOR, left shift,
right shift and unsigned right shift. Every record is retained. Inner class
`a.Foo$Inner` is present; `a.Foobar` and `b.Foo` appear only in `full`.
No normalized score or equivalent-mutant estimate is produced; those belong
to M11.

### Commands and acceptance evidence

Commands below run from the repository root using the existing Python 3.12.14
venv. Evidence stays in ignored `.venv/acceptance/m08-completion/`. Native
reruns require a fresh evidence directory. Docker calls required access outside
the host sandbox; automatic approval review did not reject them.

```powershell
$python = 'tools/mutation-analysis/.venv/Scripts/python.exe'
$env:PYTHONPATH = 'tools/mutation-analysis'

# C1: 90 tests in 131.005s, OK (6 opt-in native proofs skipped), exit 0.
& $python -m unittest discover -s tools/mutation-analysis/tests -v

# C2: final PIT regressions, 17 tests in 7.472s, OK (3 native proofs
# skipped in this local command), exit 0.
& $python -m unittest discover -s tools/mutation-analysis/tests -p test_pit.py -v

# C3: actual Maven/Gradle builds, full-suite baselines, compilation,
# PIT enumeration/execution and the Java qualify CLI; no mocked baseline.
# 2 tests in 285.773s, OK, no skips, exit 0.
$env:PYTHONPATH = 'tools/mutation-analysis;tools/mutation-analysis/tests'
$env:MUTATION_PIT_NATIVE_EVIDENCE = 'C:/Users/nicho/source/repos/TCC-C18/tools/mutation-analysis/.venv/acceptance/m08-completion/proof-2'
& $python -u -m unittest test_pit.RealPitTests -v

# C4: tracked whitespace validation, exit 0.
git diff --check
```

C1 and C2 transcripts are `local-suite.log` and `local-pit-final.log`.
C3 transcript is `proof-2.log`; final native decisions and per-command evidence
are under `proof-2/{maven,gradle}/java-<system>-fixture/`. The Maven
`qualification/native/xml-semantics/` folder preserves the native bytecode proof.
The subsequent read-only evidence audit also verifies both discovered JUnit
methods, exact native counts/statuses and full/restricted identity inclusion.
Its transcript is `final-audit.log`: all four native conditions and both strict
identity subsets passed, exit 0. The same command parsed changed Python modules
with `ast.parse(..., feature_version=(3, 11))` and checked changed-source
trailing whitespace; both passed. This checks Python 3.11 syntax, not a Python
3.11 runtime. `git diff --check` also returned 0. No formatter, linter or type
checker was installed or claimed.

| M08 checkbox | State | Command and observed result |
|---|---|---|
| M08.1 — Maven/Gradle comparisons, conditions, arithmetic and native inventory/execution | Complete | C3: actual full-suite baseline and class compilation for both fixtures. Maven preserves separate dry-run XML with 24/22 opportunities and execution XML with the same identities. Gradle preserves complete 24/22 execution XML and explicitly records no separate enumeration. All three selected operators have executed native results and canonical source observations. |
| M08.2 — real XML matches scope/profile; unexpected or incomplete results block | Complete | C3: native XML contains exactly selected classes and three native mutator IDs; actual engine is 1.24.0, Gradle plugin 1.19.0. C1/C2: out-of-scope Foo/Foobar/package homonym, extra ID, truncated XML, unfinished status, duplicate identity, unknown flag, missing receipt/options, wrong engine, ignored fixed option and summary/XML disagreement block. `partial=true` is accepted only as the native coverage flag; it does not replace completeness checks. |
| M08.3 — at least one executed mutant | Complete | C3: each full execution has 22 killed/2 survived; each restricted execution has 20 killed/2 survived. XML contains positive `numberOfTestsRun` and executed statuses; originals stay unchanged and Git checkouts remain clean. |
| M08.4 — whole native MATH scope retained | Complete | C3: all 21 full and 19 restricted MATH records are parsed and counted per fixture, including division/modulus/bitwise/shifts. C1/C2: retention never selects records by description or source arithmetic operator. |

### Preserved failures and next tasks

Earlier failed attempts remain intact: `build-gradle-1` lacked `unzip`;
`build-gradle-2` needed executable permission after JDK `jar` extraction.
The Dockerfile now uses JDK extraction and explicit launcher permission.
`probe-baseline-gradle` exposed the read-only Gradle-cache native-library issue;
the fixture launcher addresses it. `probe-pit-maven` executed successfully but
the original parser wrongly rejected its native coverage flag. The `proof-1`
native pipelines completed, but the test referenced nonexistent `record_count`
and source-map keys and an incorrect expected MATH count. Those assertions were
corrected to the existing artifact schema and observed native count. Their
failed transcript and successful native decisions were not overwritten.
A local blocked-decision test initially supplied only part of the full class
map; the test map was corrected before the final local run.

M08 is complete at implementation/proof level. M09 can start independently;
M10 follows M09 and its real Cosmic Ray proofs. M11 can begin the PIT identity
and status path using the preserved native XML; its complete two-language
acceptance still needs M10. M12, M13 candidate acceptance and M16 remain pending
their later dependencies and real-project evidence. No research profile or
corpus candidate was declared qualified.

## M09–M10 implementation evidence — 3 October 2026

`python_mapping.py` creates one session target per canonical eligible `.py` file,
in sorted path order. It records the five Git scopes and their source/session
mapping without removing any files, tests or imports. Empty scopes create no
session or configuration and invoke no mutation process.

`cosmic_ray.py` preserves the installed catalog/API, per-file TOML and adapter,
native `operators`, `init`, initial `dump`, `exec`, final `dump`, SQLite snapshots,
logs, receipts and stage durations. The adapter copies a previous native SQLite
snapshot into a fresh writable output for each subsequent stage. It never
reinitializes an existing session or uses `init --force`. Both dump snapshots
are checked against SQLite; every enumerated job and mutation must remain
present, with a verifiable final native result. Pending, duplicate, missing,
changed, out-of-scope, out-of-profile, malformed and unknown-status records block.
Mutation duration is `init + exec`; catalogs, dumps and host audit durations
remain separate. Canonical status normalization and its duration belong to M11.

### Native contradiction and authorized resolution

The unmodified installed catalog has 213 IDs. Native `commands/init.py` rejects
`[{}]` for argument-free operators and automatically discovers all installed
argument-free operators. These contradict the original M10 TOML and exact
installed-catalog requirements. `operators-probe.log`, `native-api-probe.log`
and `native-generation-db-probe-2.log` preserve the initial investigation.
The final fixture proof also preserves the literal original TOML, failed native
`init`, SQLite, logs and receipt under
`proof-2/python-fixture/qualification/native/restricted/session-0001/original-plan/`.
Its actual error is:

```text
TypeError: Arguments provided for operator core/ReplaceBinaryOperator_Add_Sub which accepts no arguments
```

The responsible operator explicitly chose both resolutions in this chat:
the installed catalog must **contain** the ten selected IDs, and an explicit
adapter/provider may restrict discovery **before init**, keeping version 8.7.0.
The alternative was to keep M10 blocked while investigating a different
version/tool and revising the protocol. No alternative was chosen by the agent.
The [plan](implementation-plan-pt-br.md) and
[protocol](protocol-proposal-pt-br.md) now record the
authorized contract. The adapter restricts only its process's native provider
registry, preserving the original operator classes. It validates tool version,
the exact ordered profile and absence of external arguments. TOML stores all ten
IDs in `[mutation-analysis].selected-operators`; the native
`[cosmic-ray.operators]` table stays empty. Neither installed source nor a broad
generated session is edited. The adapter hash is frozen in the decision and
audits and is identical across full/restricted sessions.

### Commands and observed results

Run from the repository root. Evidence root is
`tools/mutation-analysis/.venv/acceptance/m09-m10/`; every failed attempt remains
preserved. These are implementation checks on fixtures, not corpus qualification
or scientific measurements.

```powershell
$python = (Resolve-Path 'tools/mutation-analysis/.venv/Scripts/python.exe').Path
$env:PYTHONPATH = 'tools/mutation-analysis;tools/mutation-analysis/tests'

# C1: 105 tests in 155.745s; OK (skipped=7), exit 0.
# 98 local tests passed; gated OCI tests were not claimed as executed here.
& $python -m unittest discover -s tools/mutation-analysis/tests -v

# C2: 1 test in 156.613s; OK, no skips, exit 0.
# Builds the fixture image, executes the complete baseline and Python qualify
# CLI, then proves full and restricted native sessions.
$env:MUTATION_COSMIC_NATIVE_EVIDENCE = 'C:/Users/nicho/source/repos/TCC-C18/tools/mutation-analysis/.venv/acceptance/m09-m10/proof-2'
& $python -u -m unittest test_cosmic_ray.RealCosmicRayTests -v

# C3: tracked whitespace check, exit 0.
git diff --check
```

C2 is the already executed command: immutable `proof-2` cannot be reused for
another execution. Set a fresh evidence directory when reproducing it.
Transcripts are `local-suite.log` and `proof-2.log`. The fixture's native baseline
ran all four unittest methods, including the import of unselected production,
with `OK`. Native tool version is 8.7.0; the built Linux image is
`sha256:8e0b9cb032626afa2039ffa056bc7b94e403a7dedb3ca4d0a6223c2473345649`.
The fixture anchor is `d142deefd70c2f673b520a4d60530fda5dace3d0`.

| Checkbox | Command and observed proof |
|---|---|
| M09.1 — native dump enumerates only selected file | C2: restricted `module-path=production/selected.py` yields exactly ten native work items, all in that file. `production/support.py` remains outside its dump. Both full files have independent sessions; the restricted session retains exactly the full selected-file mutation structures. |
| M09.2 — imports and tests remain available | C2: the complete original fixture suite runs four tests successfully. Selected-file mutations execute that same command while importing unselected `support.py`. Original files stay present and the temporary Git checkout remains clean. |
| M09.3 — empty window creates no session | C1 and C2: empty targets return no sessions, do not call the executor and create no output directory or TOML. |
| M10.1 — installed IDs, adapted profile and initial dump match | C2: unmodified catalog contains all ten IDs among 213; every adapted `operators` output is the exact ordered ten-ID profile. Native initial dumps contain only selected operators/files. C1: missing IDs, changed version, external arguments and out-of-profile/scope records block. |
| M10.2 — all ten fixture opportunities; real absence not fabricated | C2: selected file has one natively generated and executed mutation per selected ID. The support-file session honestly records zero opportunities for nine IDs, and one for addition. Each executed sample preserves structural location and native before/after diff. No real candidate was supplied or inferred. |
| M10.3 — executed result in SQLite and dump, with no invented parameters | C2: ten selected-file results and one support-file result are native `normal/killed` in SQLite and final dump; the restricted session has ten native `normal/killed` results. Argument evidence is empty for all selected IDs. Original unsupported parameterization fails natively and remains preserved. C1: unapproved external arguments block. |
| M10.4 — every enumerated mutant has a verifiable final result | C2: initial/final job IDs and mutation structures agree for all three sessions, and SQLite agrees with every dump field. Deleting a copied native result is rejected. C1: pending, duplicate, absent, changed, malformed and unknown-status results block. |

The independent read-only audit in `final-audit.log`/`final-audit.json` repeated
the three session checks and verified 18 successful execution receipts with the
same image/SHA, network `none`, UID `65532:65532`, read-only root filesystem and
stopped containers. Hashes of all 146 native evidence files stayed unchanged.
All eight changed/new Python source files passed Python 3.11 syntax parsing and
trailing-whitespace checks. Local tests used Python 3.12.14; the fixture image
uses Python 3.11. No formatter, linter or type checker was installed or claimed.

### Limits, preserved failures and next tasks

`local-1.log` found an SQLite connection not explicitly closed on Windows.
The reader and test now close connections explicitly; `local-2.log` passes
14 focused local tests, with one native test skipped. `proof-1.log` completed
native mutation checks but failed while cleaning the copied SQLite test fixture,
because that process loaded the earlier code before the fix. It remains intact.
The new `proof-2` passes the entire native test, including cleanup.

M09–M10 are complete at implementation/fixture-proof level under the explicitly
revised contract. `qualification/decision.json` records native checks complete,
but `profile.qualified` remains **false**. No research profile, real candidate,
official report or scientific conclusion is qualified by these fixtures.

M11 can start with the preserved PIT XML and Cosmic Ray SQLite/dumps. Native
Cosmic Ray `killed` can include a mutant timeout; the installed testing source is
preserved in `capabilities.json`. M11 must resolve that distinction before
official status normalization. If native evidence cannot separate it reliably,
the responsible operator must choose between an explicitly authorized adapter
extension with structured timeout evidence and a revised version/tool contract
with that capability. Neither change is implemented or selected here.
M12 follows M11; M13 acceptance and M16 require responsible-supplied real
candidates. Pure M14 comparisons may be developed with labeled fixtures, but
official aggregates remain dependent on complete, stable native results.

## M11–M12 implementation evidence — 3 October 2026

**Historical snapshot before the timeout observer extension below.** The earlier
operator decision retained the native timeout block. The later authorization and
structured proof supersede those runtime status rules; all original artifacts stay
unchanged. Historical sessions do not acquire retrospective timeout classifications.

`results.py` reads the audited PIT XML and Cosmic Ray dump rather than deriving
identity from a condition or a job ID. PIT keys retain canonical source, class,
method, signature, line, mutator, indexes and blocks. Cosmic Ray keys retain
source, operator, occurrence, start/end positions and arguments; `job_id` is
preserved separately. Canonical JSON serialization and sorting reject collisions
across sessions. Partial records and unproved status pairs fail closed.

PIT maps `KILLED`, `SURVIVED`, `NO_COVERAGE`, `TIMED_OUT`, `NON_VIABLE`,
`MEMORY_ERROR` and `RUN_ERROR` explicitly. Cosmic Ray maps only native
`normal/killed` and `normal/survived` in development. The score is
`killed / (killed + survived + uncovered)`, or null for a zero denominator;
`equivalent_mutants` stays null and no adjusted score is emitted. Incomplete,
unstable and empty conditions have no score. When normalization cannot establish
the population, an incomplete result has `counts=null`, rather than fabricated
zero counts. Complete counts refer to canonical rows: Python's zero canonical
timeout rows **does not establish zero native mutant timeouts**, since native
timeouts can be included in `normal/killed`. Every Python result records that
limitation and has `official_comparable=false`.

`runner.py` compares the frozen baseline, current canonical Git scopes and native
qualification evidence before running. It rechecks the Java map against preserved
bytecode, consumed PIT options, receipt version/SHA/image and the complete test
targets. Python SQLite/dumps and receipts are audited against the complete file
inventory. The operator explicitly authorized development after complete native
checks with `profile.qualified=false`; official mode still requires research
qualification. These gates do not infer qualification from fixtures.

Conditions run in `full, 3, 6, 9, 12` order. Development has one repetition;
official orchestration has three independent output directories and OCI attempts.
Only file targets vary. Each `input.json` precedes execution. Native receipts and
normalization precede `result.json`. Official results are published after checking
all three identity/status sets: disagreement marks all three `unstable`, removes
their scores and sets `official_comparable=false`. No aggregate is produced here;
temporal reporting belongs to M14. An empty window has one `rep-1` marker with
null duration/score and no tool process. Existing mode directories, including
input-only attempts after abrupt process termination, cannot be resumed or
overwritten; a missing final result is incomplete evidence.

PIT duration is the complete mutation command. Cosmic Ray duration sums native
`init + exec` across sorted files. Catalog, dumps, audit and normalization timings
remain separate; image build and baseline retain their original separate receipts.
CLI `run` is connected to this orchestration. M05 received the minimum supporting
change needed for M12: a keyboard interruption now preserves a blocked receipt,
available native files and log files, removes the container, then propagates the
interruption to the runner's immutable `incomplete` result. Unavailable interrupted
stdout is not reconstructed.

### Native timeout contradiction and operator decisions

The preserved M10 installed source already showed that `run_tests` returns
`(TestOutcome.KILLED, "timeout")` on timeout. C2 now proves the collision in the
same Docker Linux image: both a sleeping command exceeding 0.05 seconds and a
failing command that prints exactly `timeout` return that identical tuple. Text
matching cannot separate them. Evidence:
`.venv/acceptance/m11-m12/results-native-2/timeout-collision/`
(`receipt.json`, logs and container inspection).

The alternatives presented were: keep the official block under the current
contract; authorize an adapter extension with structured timeout evidence; or
investigate and explicitly revise the version/tool contract. The operator chose
to **keep the official block and implement only the current contract**. They also
authorized development after native checks while retaining the qualification gate
for official runs. Both decisions are recorded in the proposal and M11–M12 plan.
No adapter timeout extension, replacement tool or research qualification was added.

### Commands and acceptance mapping

Run C1–C3 from `tools/mutation-analysis/`. PowerShell environment variables are
process-local in these invocations. Use a fresh evidence directory for each native
proof; immutable artifacts intentionally prevent repeating against the same path.

```powershell
# C1: complete local suite; native optional tests disabled.
.venv\Scripts\python.exe -m unittest discover -s tests -v

# C2: local M11 checks, preserved native Maven/Gradle XML + Cosmic Ray dumps,
# and the new actual OCI timeout/stdout collision proof.
$env:MUTATION_RESULTS_EVIDENCE = (Join-Path (Get-Location) '.venv\acceptance\m11-m12\results-native-2')
.venv\Scripts\python.exe -m unittest discover -s tests -p test_results.py -v

# C3: actual native development CLI path, five conditions per language.
$env:PYTHONPATH = 'tests'
$env:MUTATION_RUNNER_EVIDENCE = (Join-Path (Get-Location) '.venv\acceptance\m11-m12\runner-native-1')
.venv\Scripts\python.exe -m unittest test_runner.NativeRunnerTests -v

# C4: repository whitespace check, run from the repository root.
git diff --check
```

| Checkbox | Command and observed result |
|---|---|
| M11.1 — identities, duplicates, partial/unknown records | C1 + C2: keys are equal across conditions and repetitions; changed Cosmic Ray job IDs do not change identity. Preserved native Maven and Gradle XML each have 24 full/22 restricted rows; Cosmic Ray has ten selected-file rows in both full and restricted dumps. Duplicates, partial records, unknown status and unproved worker/test pairs fail. |
| M11.2 — undefined denominator and unknown equivalence | C1/C2: empty and timeout-only populations yield null score; timeout/invalid/error stay outside the denominator. Mixed seven-status PIT fixture yields `1/3`. EM is null in every state; no adjusted score exists. |
| M11.3 — timeout ambiguity resolved or explicitly blocked | C2: actual timeout and failing stdout both return `KILLED/timeout`, exit 0 for the proof assertion. C1/C3: Python official normalization/run fails before execution; development preserves the native pair and limitation. The operator explicitly chose to retain the block. |
| M12.1 — only targets change; independent official repetitions | C1: fixed image/SHA/profile/suite/timeout/argv and exact PIT target filters; five ordered conditions and 15 distinct official output/receipt directories at a mocked Docker boundary. C3: ten actual development conditions, five per Java/Python fixture, with unchanged original file bytes and clean Git status. No native official measurement was performed. |
| M12.2 — empty, timeout, failure and interruption | C1: an empty official window has one marker and no tool process, time or score. Native command timeout, nonzero exit and keyboard interruption retain input, receipt/log evidence and incomplete results; replay is rejected. The actual executor boundary test verifies container removal and preserved interrupted artifacts. |
| M12.3 — missing identity or divergent status | C1: a missing identity and changed status in repetition 2 each mark all three results unstable, with null score and `official_comparable=false`. Incomplete groups are also non-comparable. M14 aggregation remains pending. |

C2 passed **10 tests, no skips, exit 0** (`results-native-2.log`). C3 passed
**2 tests, no skips, exit 0**, in 675.345 seconds (`runner-native-1.log`). C4
passed, exit 0. Because the package/docs were already untracked at task start,
the nine changed files also passed `git -c core.autocrlf=false diff --no-index
--check -- NUL <path>` individually: no check output; exit 1 there denotes the
expected diff against NUL, not a whitespace finding.

Native C3 results are all `complete` in development, with one repetition:

| Fixture | full generated/native outcomes | Each of 3, 6, 9, 12 months |
|---|---|---|
| Maven / PIT 1.24.0 | 24; 22 KILLED, 2 SURVIVED | 22; 20 KILLED, 2 SURVIVED |
| Python / Cosmic Ray 8.7.0 | 11; 11 normal/killed | 10; 10 normal/killed |

The raw timings and all native configurations, SQLite/dumps/XML, logs, receipts,
inputs, normalized JSONL and results are under
`.venv/acceptance/m11-m12/runner-native-1/{maven,python}/<project_id>/`.
Preserved native normalization outputs are under `results-native-2/preserved-native/`.
These ignored acceptance files are local audit evidence, not corpus data.
Both fixture decisions keep `profile.qualified=false`; no official directories,
research-qualified profile, accepted real candidate or scientific validation were
created by C3.

The first C2 attempt (`results-native-1.log` and its receipt) was blocked by
the sandbox's Docker named-pipe/config permissions. The authorized expanded
execution produced C2 above; the failed evidence remains intact. The initial
focused runner invocation had one test assertion using the mode-directory parent
instead of the window-directory parent. That assertion was corrected; the next
focused run passed 11 tests, with two optional native tests skipped
(`runner-local-1.log`). The first complete suite passed 126 tests with 11 optional
native tests skipped (`suite-1.log`). Final C1 passed **126 tests, 11 optional
native tests skipped, exit 0**, in 301.204 seconds (`suite-2.log`): 115 local
tests executed successfully. Required new native evidence is provided separately
by C2/C3, not by the skipped tests. The final suite includes the additional
malformed-prerequisite regression and null incomplete-count checks.

M11–M12 are implemented under the explicit decisions above. M13 corpus plumbing
can start; actual acceptance needs responsible-supplied real candidates. M14 may
start with development results and labelled fixtures; official aggregation remains
gated by qualified, complete, stable data and the unresolved Python status block.
M15 can use these command/status decisions, but its complete guide acceptance
requires the M13/M14 CLI implementations. M16 still
needs real candidates, M13–M15 and the required native qualification; fixtures do
not satisfy its real-project acceptance. No commits were made.

## Structured Cosmic Ray timeout observation — 3 October 2026

The responsible operator chose the adapter extension while retaining Cosmic Ray
8.7.0, its ten selected operators and native execution. `cosmic_timeout.py` observes
the actual `subprocess.TimeoutExpired` raised by native `Popen.communicate` inside
`run_tests`. It does not replace mutation, test execution, native process-group
termination or native results. The native local distributor remains responsible
for each job and its completion callback; the observer links that job to one test
process. The instrumentation exists only in the disposable adapter process.

Each `exec/native/output/raw/test-events.jsonl` starts with contract
`cosmic-ray-8.7.0-timeout-v1`, native version, observer SHA-256, source, full test
command and configured timeout. It then has one event per native job: complete
mutation structure, native worker/test outcomes, observed timeout, exit code and
test/process counts. Events are flushed after native completion; SQLite and dump
remain unchanged. Qualification and session audits freeze the contract/digest and
cross-check the exact job set, structures, results, command and timeout.

`normal/killed` with an observed timeout maps to canonical `timeout`.
`normal/killed` without a timeout requires a nonzero observed exit code and maps
to `killed`. A zero exit code agrees with native `normal/survived`. Unsupported
native pairs still block. Canonical identities exclude this classification,
timeout evidence and job IDs. Missing, partial, duplicate, changed, out-of-contract
or contradictory receipts block every Python normalization, including development.
No fallback reads stdout to classify a timeout. Old sessions require fresh native
execution under the observer; immutable evidence is never repaired in place.

The runner now uses these receipts and emits separate timeout counts, with timeout
excluded from `killed + survived + uncovered`. Successful observed results have no
timeout ambiguity limitation. Official mode still rejects `profile.qualified=false`
for both languages. Synthetic qualified inputs test that gate only in temporary
unit-test directories; no real qualification decision is changed to true.

Files added: `mutation_analysis/cosmic_timeout.py` and `tests/test_cosmic_timeout.py`.
Integration changes are limited to `cosmic_ray.py`, `results.py`, `runner.py`, their
existing tests and the plan/proposal/README. CLI, selected profile JSON, candidates,
PIT integration and original fixture production/tests remain unchanged.

Run these commands from `tools/mutation-analysis/`, using fresh native output paths:

```powershell
# O1: observer, normalized results and Cosmic Ray boundary tests.
$env:PYTHONPATH = 'tests'
.venv\Scripts\python.exe -m unittest test_cosmic_timeout.TimeoutEvidenceTests test_results.ResultsTests test_cosmic_ray.CosmicRayTests -v
# 23 tests, no skips, OK, exit 0; focused-1.log.

# O2: runner integration/gates, using explicitly synthetic native boundaries.
.venv\Scripts\python.exe -m unittest test_runner.RunnerTests -v
# 10 tests, no skips, OK, exit 0; runner-local-1.log.

# O3: actual native timeout, identical-output failure, survivor and five conditions.
$env:MUTATION_TIMEOUT_EVIDENCE = (Join-Path (Get-Location) '.venv\acceptance\cosmic-timeout\proof-2')
.venv\Scripts\python.exe -m unittest test_cosmic_timeout.NativeTimeoutTests -v
# 1 native test, no skips, OK, exit 0, 293.114 seconds; proof-2.log.

# O4: actual ten-operator/file/suite/SQLite/dump regression on the existing fixture.
$env:MUTATION_COSMIC_NATIVE_EVIDENCE = (Join-Path (Get-Location) '.venv\acceptance\cosmic-timeout\profile-proof-1')
.venv\Scripts\python.exe -m unittest test_cosmic_ray.RealCosmicRayTests -v
# 1 native test, no skips, OK, exit 0, 189.384 seconds; profile-proof-1.log.

# O5: complete local suite, with optional native environment variables unset.
$env:MUTATION_TIMEOUT_EVIDENCE = $null
$env:MUTATION_COSMIC_NATIVE_EVIDENCE = $null
.venv\Scripts\python.exe -m unittest discover -s tests -v
# 133 tests, 12 optional native tests skipped, OK, exit 0; suite-1.log.
```

O5 executed 121 local tests successfully, in 278.804 seconds. O1/O2 include
missing/duplicate/changed/partial receipts, unknown contracts, invalid flags/counts,
inconsistent native outcomes/exit codes, changed full command/limit/source and a
zero-job session with a required header. Legacy unobserved normalization is rejected.
O3/O4 provide the required new native evidence separately from the skipped tests.

The subsequent read-only artifact check also passed (exit 0): all five native
conditions have exactly the same three structural identities and canonical
statuses, and both native fixture decisions retain `qualified=false`
(`artifact-check.log`). `git diff --check` passed, exit 0. The ten changed files,
including already untracked code/docs, separately produced no whitespace findings
with `git -c core.autocrlf=false diff --no-index --check -- NUL <path>`.

O3's temporary production has three native addition/subtraction mutations. The
full original check command is unchanged across baseline, qualification and all
five development conditions. A timed-out mutant and a failing mutant both retain
native `normal/killed` with output exactly `timeout`; the observer records
`timed_out=true, return_code=-9` for the first and
`timed_out=false, return_code=1` for the second. The third native mutant survives
with exit 0. Every condition is complete with three generated mutants, one in
each canonical group, raw score `1 / (1 + 1) = 0.5` and unknown EM (`null`).
Original files and clean Git status are verified. Nine operators honestly have
no opportunity in this dedicated scenario; O4 covers all ten selected IDs and
the original complete four-test fixture suite, including the unselected import.
This is implementation evidence in fixtures, not research qualification or
scientific measurement. Native official repetitions were not executed.

Receipts, installed native source probes, TOML, observer/adapter code, SQLite,
dumps, event JSONL and normalized results are preserved under
`.venv/acceptance/cosmic-timeout/`. The first proof (`proof-1`) failed during its
fixture image build: Docker interpreted `FROM sha256:<image-id>` as a registry
image reference. It remains preserved. O3 instead uses the existing fixture's
prepared Dockerfile/cache, with no version/dependency change. Installed API
discovery initially tried an absent `cosmic_ray.worker` module; its failed probe
and the verified `distribution.local`/`mutating`/`testing` sources are also retained.

The status blocker is resolved for fresh sessions with valid observer evidence.
Research profiles still have `qualified=false`; real candidate acceptance,
M13–M16 completion and scientific validation remain pending. No commits were made.

## M13 corpus implementation evidence — 3 October 2026

`corpus.py` and `tests/test_corpus.py` implement the existing `corpus` CLI.
The command reads only responsible-supplied configuration paths, preserves their
order, validates each configuration and consolidates existing M06/M08/M10/M12
evidence. It does not execute Docker or candidate commands, choose repositories,
infer a smaller production target, modify research profiles or overwrite evidence.
It audits frozen development inputs, results, native receipts, XML or SQLite/dumps,
structured timeout events, identities, counts, raw score and duration. Empty
windows retain null duration and score. Invalid configurations and unavailable
evidence remain explicit per-candidate blockers; processing continues for the
other supplied candidates. The output is the immutable
`OUTPUT/corpus/mutation-corpus.json`.

The fixed input contracts have no individual screening-reference field. Two
alternatives were submitted to the responsible operator: retain general screening
references and block candidates lacking an individual link; or define a separate
linkage file keyed by `project_id`. The operator chose the first alternative.
General references to `data/input/`, `data/intermediate/` and `data/processed/`
are recorded only when their files exist. No candidate name/URL is inferred from
them, and their screening approval/test counts never establish mutation acceptance.
The current input contracts therefore cannot remove the individual-link blocker.
Even complete native development evidence with `profile.qualified=false` remains
blocked independently. This implementation grants no research qualification.

Commands below ran from `tools/mutation-analysis/` using its existing environment:

```powershell
# C1: all focused implementation checks; synthetic boundary evidence only.
.venv\Scripts\python.exe -m unittest discover -s tests -p test_corpus.py -v

# C2: no PROJECT-LIST.json was supplied or fabricated.
.venv\Scripts\python.exe -m mutation_analysis corpus --configs PROJECT-LIST.json --output ..\..\qualification-artifacts\mutation-m13\no-candidates-2026-10-03

# C3: existing component regression suite.
.venv\Scripts\python.exe -m unittest discover -s tests -v

# C4: CLI, syntax and tracked-diff checks.
.venv\Scripts\python.exe -m mutation_analysis corpus --help
.venv\Scripts\python.exe -m compileall -q mutation_analysis
git diff --check
```

C1 passed **17 tests, zero skips, exit 0**, in 145.656 seconds. An earlier
focused run passed 15 tests before adding Java native-boundary/empty-window and
unsafe-evidence checks. All these projects and native boundaries are labelled
synthetic fixtures, not research candidates.
C2 returned **exit 1**, as required for a blocked corpus. Its candidates list
was empty, Java and Python were individually `blocked`, and
`official_batch_ready=false`. The raw blocked artifact was removed during the
[11 October evidence cleanup](evidence-cleanup-2026-10-11.md);
the historical result remains recorded here. C4 commands returned **exit 0**.
C3's final rerun passed **150 tests, 12 optional native skips, exit 0**, in
354.397 seconds: 138 local tests executed successfully. The skipped native
proofs were not executed in this task and are not qualification evidence.

| M13 acceptance criterion | Command and observed evidence |
| --- | --- |
| Every candidate has a decision and verifiable evidence paths. | C1: valid/invalid configs, preserved order, duplicate IDs, Maven/Gradle metadata, Python native-boundary audit, Java/empty windows, missing/tampered receipts and normalized data; fixture decisions remain blocked and listed evidence paths exist. |
| Missing responsible-supplied projects explicitly block; screening never becomes acceptance. | C1: missing/empty/malformed lists, general screening references and unqualified fixtures all block. C2: actual missing list produces an immutable blocked document and exit 1 without inventing candidates. |
| Java and Python are qualified before official batching, or each language has a clear blocker report. | C1: independent language summaries. C2: both languages have the missing-list reason, no accepted projects and official readiness false. No qualified candidate is claimed. |

The first C3 run exposed an obsolete placeholder assertion:
`test_config.ConfigTests.test_later_commands_block_without_creating_output`
expected `corpus` to leave no output (`AssertionError: True is not false`).
It ran 148 tests in 395.599 seconds, with one failure, 12 optional native skips
and exit 1.
M13 now requires the blocked decision to be preserved. That test still checks
`qualify`, `run` and `report`; the new C1 test checks the corpus-specific blocked
artifact and exit code. This was a pre-M13 test expectation, not contrary native
or methodological evidence.

M14 can start with labelled fixtures/development results. M15 can document the
implemented commands; its complete-guide acceptance still depends on M14.
M16 and official batching remain blocked without responsible-supplied real
candidates, individual screening links and real profile/candidate qualification.
The responsible operator can supply the missing candidate inputs and decide how
individual links will be proven, or retain the blocked corpus while requesting
independent M14/M15 work. Neither follow-up was started implicitly. No commits
or official measurements were made. Scientific validation remains pending.

## M14–M15 implementation evidence — 3 October 2026

This section supersedes the earlier task-readiness snapshots. M14 reporting
and M15 operation documentation are implemented. Only `report.py`,
`tests/test_report.py`, the report dispatch in `cli.py`, this README and the
pertinent mutation passages of the general specification changed. No plan,
candidate, native result, research profile or other track was changed.

The M14 category-definition gap and both alternatives are recorded above.
The responsible operator explicitly authorized automatic comparison with
non-mappable groups for unavailable conditions. Report generation validates
the frozen config/profile/suite/image/selection, normalized records, counts,
score, durations and referenced evidence paths; it consumes preserved normalized
results rather than executing or requalifying native tools. Missing/malformed
evidence fails before projection publication. Official reports also verify three
identical identity sets and conclusive consensus, while retaining strict native
stability as a separate field. Empty scopes retain one marker.
Negative time savings remain visible when a window took longer than full.

Commands below ran from `tools/mutation-analysis/` with the existing interpreter.
No dependency was installed. Logs are under `.venv/acceptance/m14-m15/`.

```powershell
$env:PYTHONPATH = 'tests'

# R1: final focused report/documentation checks, including CLI fixture sequence.
.venv\Scripts\python.exe -m unittest discover -s tests -p test_report.py -v
# 16 tests, zero skips, OK, exit 0; report-tests.log, 16.997 seconds.

# R2: component regression suite.
.venv\Scripts\python.exe -m unittest discover -s tests -v
# 166 tests, 12 optional native skips, OK, exit 0; suite.log, 323.590 seconds.

# R3: syntax and CLI contract.
.venv\Scripts\python.exe -m compileall -q mutation_analysis
.venv\Scripts\python.exe -m mutation_analysis report --help
# Both exit 0.

# R4: general mutation instructions and whitespace.
rg -n 'MutPy|stratified manual-review|review evidence must|\bgo\b|\bEM\b|Cosmic Ray|PIT 1.24.0' ../../docs/research/full-specification.md
git diff --check
# Both exit 0; matches retain only historical MutPy/go and theoretical/unknown EM.
# New/untracked changed files were also checked individually:
git -c core.autocrlf=false diff --no-index --check -- NUL mutation_analysis/report.py
git -c core.autocrlf=false diff --no-index --check -- NUL tests/test_report.py
git -c core.autocrlf=false diff --no-index --check -- NUL mutation_analysis/cli.py
git -c core.autocrlf=false diff --no-index --check -- NUL README.md
# Each exits 1 because --no-index detects a difference against NUL;
# every diagnostic output is empty, so there are no whitespace findings.
```

R1 uses clearly labelled synthetic normalized/native-boundary fixtures. The
documented nine command forms are parsed and invoked against temporary inputs.
Docker and qualification/session execution boundaries are synthetic; validation,
Git scopes, baseline persistence, run prerequisite audits, normalization, corpus
consolidation and report generation use the real package code. Corpus and both
official commands return the expected blocking exit 1. The synthetic profile
stays unqualified; a successful command dispatch is not native tool proof.
Official report statistics/gates use separate temporary synthetic official
inputs, not scientific measurement or research-qualified fixtures.

| Acceptance checkbox | Command and observed result |
| --- | --- |
| M14: known identities prove intersections/counts, including absence and undefined score. | R1: full has 4 generated, killed=2, survived=1, timeout=1 and raw score 2/3. Window has 4 generated and raw score 1/3; killed group retains `one`, loses `three`, retention=0.5; `new` is new and `one` changes killed to survived. Timeout-only and empty populations have undefined scores. Failed windows report non-mappable identities and no invented absence/time saving. |
| M14: median/minimum/maximum/range match three raw durations, with origin. | R1: `[30, 10, 20]` gives median=20, minimum=10, maximum=30, range=20. `[5, 8, 9]` gives median=8; official saving=12 seconds, fraction=0.6. Each repetition identifies its input, result, mutants and native evidence paths. |
| M14: second generation reproduces outputs and preserves immutable evidence. | R1: JSON/Markdown bytes are identical across two generations; every original fixture file remains byte-identical. Mode replacement preserves runs; corrupted official input does not affect development generation, and a refused official report leaves the previous projection intact. |
| M15: guide commands match CLI and are tested in a fixture. | R1: all seven commands and both run/report modes execute with temporary fixtures/synthetic external boundaries; valid development report exits 0, corpus/unqualified official commands exit 1. R3 confirms the real report help contract. |
| M15: examples separate illustrative values from native results. | R1 verifies the guide/fixture command forms; configuration templates, before/after expressions and score example are explicitly illustrative. Historical native fixture results and the replays below are labelled native fixture evidence, not candidates or qualification. |
| M15: general mutation instructions contain no active legacy rule. | R1 checks the relevant specification passages. R4 finds MutPy only as historical/inactive, integrated go/no-go only as historical with an explicit independent-track boundary, and EM only as a theoretical formula or unknown value; mandatory future equivalence review is absent. Coverage/SFL methods remain unchanged. |

Additional read-only integration checks rebuilt development reports from copies
of **previously preserved native fixtures**, using `generate_report(config,
copy.parent, "development")`. The replay reconstructed the dataclass from the
frozen lock because the old temporary checkouts are no longer present. It did
not invoke the CLI's live configuration validation or any native/Docker command.
Each replay called the generator twice, compared JSON/Markdown bytes and verified
every copied immutable file against its original bytes; both exited 0:

- Python: `.venv/acceptance/cosmic-timeout/proof-2/python-timeout-fixture/`;
  five complete scopes, generated=3, killed=1, survived=1, timeout=1,
  raw score=0.5 and EM=null; `native-fixture-replay.log`.
- Java: `.venv/acceptance/m11-m12/runner-native-1/maven/java-maven-fixture/`;
  full generated=24, raw score=22/24; each window generated=22, raw score=20/22;
  `native-java-replay.log`.

Both locks remain `qualified=false`. Rebuilt JSON/Markdown are under
`.venv/acceptance/m14-m15/native-fixture-replay/`, separated by project. These
replays verify the report consumer of native fixture artifacts; they are neither
new OCI proof, M16 real-candidate evidence nor scientific validation.

M16 is the next planned task, but remains blocked until the responsible operator
supplies real Java/Python candidates and their individual screening links, with
the required native profile/candidate qualification. M13's real acceptance
blockers remain. No subsequent task or official collection was started. No
commits were made; both research profiles remain selected and unqualified.

## M16 prerequisite audit — 3 October 2026

M16 is **blocked**, not completed. Its acceptance criteria and the protocol
were read before this audit. No responsible-supplied Java/Python configurations
or project list were present in this request. Repository discovery found only
the illustrative configuration templates. No candidate was selected, cloned,
modified or executed, and no fixture was substituted for a real candidate.
No runtime code or test was added for M16.

The original evidence included exact argument vectors, working directories,
exit codes and log paths. It was removed after a real HTTPX official collection
was accepted; the cleanup decision is recorded in the
[11 October evidence cleanup](evidence-cleanup-2026-10-11.md).
The following commands ran from `tools/mutation-analysis/`, using the existing
Python environment and `PYTHONPATH=tests` for local tests:

```powershell
# E1: missing real-candidate input; expected blocking exit, not success.
.venv\Scripts\python.exe -m mutation_analysis corpus --configs PROJECT-LIST.json --output ..\..\qualification-artifacts\mutation-m16\no-candidates-2026-10-03
# Exit 1; corpus.log and corpus/mutation-corpus.json.
# candidates=[], Java=blocked, Python=blocked, official_batch_ready=false.

# E2: existing corpus checks, qualification gates and documented CLI sequence.
$env:PYTHONPATH = 'tests'
.venv\Scripts\python.exe -m unittest test_corpus test_runner.RunnerTests.test_prerequisites_allow_development_but_never_qualify_fixture_or_official_python test_runner.RunnerTests.test_cli_official_failure_is_nonzero_and_starts_no_execution test_report.ReportTests.test_readme_command_sequence_runs_with_synthetic_docker_and_qualification_boundaries -v
# Exit 0; 20 tests, zero skips, OK, 130.419 seconds; focused-tests.log.
```

E2 uses temporary, explicitly synthetic native boundaries. It checks missing
lists, independent language blockers, immutable decisions, incomplete/tampered
evidence, five development conditions and refusal of unqualified official work.
It grants no profile/candidate qualification and is not an OCI tool execution.
The command-form replay is not M16's real end-to-end proof.

| M16 acceptance checkbox | Command and observed result |
| --- | --- |
| Real SHA, suite, image, profile, five scopes, filters, executions, identities and report for Java and Python. | **Blocked, unchecked.** E1 has no supplied candidates and returns exit 1. No candidate pipeline or native sample comparison was started. |
| Missing candidates/tool failures/status limitations are explicit blockers with preserved logs, without fixture substitution. | **Verified for candidate absence.** E1 preserves separate Java/Python blockers and its log. E2 passes missing-list and unqualified-fixture checks. No new tool failure or status limitation was observed because native execution was not started. |
| Report implemented/local/OCI/scientific state without committing. | This record separates the existing implementation and 20 passing local checks from absent new OCI proof, unqualified research profiles and pending scientific validation. M16 remains incomplete; no commit was made. |

The read-only `candidate-discovery.log` search returned only
`examples/project-config.example.json`. `contract-audit.log` records additional
acceptance blockers observed before the authorized preceding task:

- `corpus.py` creates every candidate with `decision="blocked"`, always records
  `screening.individual_link=null`, and always adds the individual-screening
  blocker. The fixed project/list contracts have no input for that link and
  the consolidation path has no transition to `accepted`.
- `baseline.py` freezes the selected profile with `qualified=false`.
  `qualify_pit` and `qualify_cosmic_ray` also preserve `qualified=false`; they
  record native capability checks, not responsible research approval. There
  was no CLI input for that approval. Detailed inspection confirmed that
  `require_run_prerequisites` returns the decision's effective profile to
  `audit_candidate`; it does not read qualification from the original baseline
  lock. The initial suspicion of a lock-reading defect was ruled out.

Thus supplying two configurations alone cannot satisfy M16's requirement to
start with accepted candidates. Editing immutable locks or setting
`qualified=true` from fixtures is not an authorized solution.

Two alternatives were submitted: define an external auditable responsible
approval with real candidate inputs; or authorize a preceding task to receive
individual screening links and research approval explicitly. The responsible
operator chose the preceding task, then chose extending `PROJECT.json` with
screening and approval references over a separate project-keyed input file.
The authorized implementation below supersedes the earlier M13 statement that
the contract cannot receive individual screening links. Historical corpus
decisions and logs retain their original blocked state and bytes.

To unblock M16, supply at least one real Java and one real Python candidate:
existing clean checkouts at full anchor SHAs, complete first-parent history,
explicit production roots/exclusions, Dockerfiles/build contexts, non-root
users, full original-suite commands and timeouts. Java also needs the supplied
Maven/Gradle build command, class outputs and PIT command; Python needs the
per-mutant timeout. Supply the project list, individual screening evidence and
the responsible approval under the agreed preceding-task contract. Native
checks must support that approval; a declarative approval alone is insufficient.

After that task and real M13 acceptance, M16 can run the documented development
pipeline and manually compare filters/native samples against normalized mutants
in both languages. Official collection remains a later explicitly requested
task with three repetitions per condition. No official measurement or scientific
validation was performed here.

## Responsible screening and research approval

The preceding task authorized during M16 adds two optional fields to each
project configuration: `screening_reference` and `research_approval`. Each is
a local file path or `null`, resolved beside `PROJECT.json`. They may be omitted
for existing development inputs. Set their intended paths **before baseline**:
the normalized configuration freezes them, while the files themselves may be
supplied after native checks. Existing evidence without these fields retains
its original normalized format; changing a frozen configuration requires fresh
baseline/output evidence. The three example templates show `null`, which grants
no acceptance or research qualification.

`screening_reference` points to UTF-8 screening evidence containing the candidate's
individual record. `research_approval` points to a UTF-8 JSON object written by
the responsible researcher after reviewing real native evidence. This is an
explicit research decision, not a tool-generated approval or automatic conclusion
from passing tests. The tool never creates that file. It validates these exact
fields, without accepting extra fields or duplicate JSON keys:

| Approval field | Required value |
| --- | --- |
| `schema_version` | Integer `2` for `mutation-flow-v2`; integer `1` only for historical flow evidence. |
| `purpose`, `mutation_argv`, `workers` | New flow: `collection`, exact mutation test vector and frozen positive worker count. |
| `evidence_kind`, `decision` | `real-project`, `approved`. Other decisions block acceptance. |
| `responsible`, `decided_at` | Nonempty researcher identification and ISO 8601 timestamp with timezone. |
| `project_id`, `anchor_sha`, `image_digest` | Exact project, full SHA and frozen image digest. |
| `config` | Exact `config` object from `project.lock.json`, including commands, roots, exclusions, timeouts and research reference paths. |
| `profile` | Exact selected `tool`, `version`, ordered `operators`; no qualification override field. |
| `baseline_argv`, `production_roots`, `excluded_paths` | Exact supplied full-suite command and production selection. |
| `screening_reference` | Resolved absolute path from the project configuration. |
| `screening_record` | Exact nonempty physical line occurring once in the screening file; the researcher explicitly links that record to this project. No repository name/URL is inferred. |
| `screening_sha256`, `native_decision_sha256` | SHA-256 of the screening file bytes and `OUTPUT/<project_id>/qualification/decision.json` bytes. These bind reviewed evidence; they do not prove research validity. |

The responsible operator must supply every field with reviewed real evidence.
Use the preserved lock/profile/native decision to copy frozen values and compute
the two file digests. No approval template is populated automatically from a
fixture. A declaration alone cannot bypass missing, partial, failed, inconsistent
or tampered native evidence. The existing native audit still checks full inventory,
suite/environment, PIT XML or Cosmic Ray SQLite/dumps and structured timeout events.

For the new flow, `corpus` marks `ready-for-collection` after complete technical
checks and responsible authorization, writing `collection-readiness.json`.
It marks `accepted` only after complete official runs and their consensus are independently
audited against native evidence, writing `mutation-corpus.json`. Development is
optional. Complete historical runs can be reprocessed under the documented
consensus decision without rewriting native evidence. It preserves the approval object
and reference paths in the immutable corpus decision. Languages remain independent;
one accepted Python project does not make a Java/Python corpus ready.

`run --mode official` additionally requires responsible approval, even if someone
sets a native profile's qualification flag. It audits native prerequisites before
launching a condition and records
the complete approval in each immutable official `input.json`. Locks, native
profiles and decisions retain their original bytes. New official reports require
the preserved approval snapshot to match the referenced responsible decision;
changed/missing approvals block reconstruction without replacing the old projection.
Profiles remain selected in immutable native evidence. Collection authorization
does not itself constitute scientific acceptance. Development remains nonofficial.

Implementation changes are limited to configuration/reference normalization,
`research_approval.py`, corpus acceptance, approval consumption in the existing
runner/report, their tests, configuration examples and the corresponding documents.
No real candidate or profile was approved by this task. Verification used the
existing environment from `tools/mutation-analysis/`, with `PYTHONPATH=tests`
and optional `MUTATION_*` native-test variables unset in the child environment.
Exact argument vectors, paths and exit codes are in `approval-checks.json`;
logs and the post-change blocked corpus are in the M16 evidence directory.

```powershell
# A1: final focused approval/acceptance/native-audit/snapshot checks.
.venv\Scripts\python.exe -m unittest test_research_approval test_corpus.CorpusTests.test_explicit_synthetic_approval_and_complete_development_enable_acceptance_only_in_test test_corpus.CorpusTests.test_approval_alone_never_bypasses_missing_or_corrupted_native_evidence test_corpus.CorpusTests.test_java_complete_development_requires_separate_bound_responsible_approval test_corpus.CorpusTests.test_duplicate_approved_project_ids_are_blocked_in_both_entries test_runner.RunnerTests.test_qualified_flag_without_responsible_approval_never_opens_official_gate test_runner.RunnerTests.test_responsible_approval_is_separate_and_cannot_bypass_native_audit test_runner.RunnerTests.test_official_inputs_preserve_explicit_synthetic_approval_without_editing_native_decision test_report.ReportTests.test_official_projection_checks_preserved_responsible_approval_snapshot -v
# Exit 0; 14 tests, zero skips, OK, 79.508 seconds; approval-focused-2.log.

# A2: complete component regression.
.venv\Scripts\python.exe -m unittest discover -s tests -v
# Exit 0; 180 tests, 12 optional native skips, OK, 390.881 seconds.
# 168 local tests executed; approval-suite-1.log.

# A3: actual absence of supplied candidates after the input extension.
.venv\Scripts\python.exe -m mutation_analysis corpus --configs PROJECT-LIST.json --output ..\..\qualification-artifacts\mutation-m16\no-candidates-2026-10-03\post-prerequisite
# Exit 1; post-prerequisite-corpus.log and post-prerequisite-check.json.
# Preserved corpus has no candidates, Java/Python blocked, official readiness false.
```

An intermediate focused run also passed 36 tests, zero skips, exit 0, in
57.138 seconds (`approval-focused-1.log`), before final full-config binding,
duplicate-ID and official-input snapshot checks. A1/A2 are the final code checks.
All test approvals, accepted candidates and official inputs are explicitly
synthetic and confined to temporary test directories. They demonstrate contract
behavior, not real researcher approval, OCI qualification or scientific measurement.
No native optional test was run in A2; previously preserved fixture proof remains
separate. The original missing-list corpus and discovery/audit logs were preserved.

| Preceding-task acceptance | Command and observed result |
| --- | --- |
| Config/examples receive explicit screening and approval references without changing the project-list format or old normalized inputs. | A2 passes configuration cases for Python, Maven and Gradle, optional/null/absent/future references, malformed paths and unknown overrides. |
| Acceptance requires responsible approval and independently audited native/development evidence. | A1 passes bound approval, missing/changed/rejected decisions, duplicate/malformed JSON, wrong SHA/image/config/profile/suite/selection/digests, absent/ambiguous screening records, missing/corrupt native evidence, Java and Python audit paths and duplicate project IDs. A3 remains actually blocked without candidates. |
| Approvals do not rewrite immutable native evidence; official inputs retain their approval. | A1 verifies byte-preserved locks/native decisions, refusal of a qualification flag alone, 15 synthetic official inputs with approval snapshots and rejection of a changed report approval without replacing the previous projection. |

The preceding input task is implemented and locally tested. Real candidate input
preparation can begin; native M06/M08/M10 and development/M13 acceptance require
those inputs. M16 remains blocked until actual Java/Python candidates satisfy
those prerequisites. Official collection still requires a subsequent explicit
request. No commit, real research approval or scientific validation was made.

Final syntax/version checks ran with Python **3.12.14**:
`.venv\Scripts\python.exe --version`,
`.venv\Scripts\python.exe -m compileall -q mutation_analysis`,
`git diff --check`, `git rev-parse HEAD` and `git status --short` all exited 0
(`final-checks.json`/`final-checks.log`). HEAD remained
`822fbfee2cb7985879a5cd518cdc13feed62fbb8`, matching the initial inspection.
The pre-existing `.gitignore` and general-specification changes were not edited
by this task; the 15 affected code/test/example/document paths are listed in
`final-checks.json`.

The initial untracked-file whitespace check failed because Git could not open
`tools/mutation-analysis/NUL`; its diagnostics remain preserved. The check was
repeated against a real temporary empty file, using
`git -c core.autocrlf=false diff --no-index --check -- <empty-file> <absolute-path>`.
All 15 paths produced empty diagnostics (`whitespace-retry.json`/`.log`).
Each exit 1 denotes the difference against an empty file, not a whitespace
finding. No runtime/test code changed after the successful full suite.

## HTTPX official collection — accepted 11 October 2026

The preserved real-project evidence is
[`httpx-official-equivalent-2026-10-10-200925`](../../../qualification-artifacts/mutation-m16/httpx-official-equivalent-2026-10-10-200925).
It uses HTTPX at `b5addb64f0161ff6bfe94c124ef76f6a1fba5254`, Cosmic Ray
8.7.0, the authorized network-free suite and the authorized HTTPcore iterator
cleanup image.

All five windows (`full`, `3`, `6`, `9`, `12`) have three complete, stable
official repetitions. Full generated 285 mutants with 224 killed and 61
surviving; the restricted windows generated 7, 21, 23 and 118 mutants,
respectively. No official result contains timeout or error statuses.

The original corpus audit rejected a floating-point grouping difference in the
native timing sum. The responsible operator authorized an absolute tolerance of
one microsecond. The implementation uses `rel_tol=0` and `abs_tol=1e-6` and
continues to reject missing, nonfinite, negative or larger differences. The
[preserved revalidation](../../../qualification-artifacts/mutation-m16/httpx-official-equivalent-2026-10-10-200925/revalidation-2026-10-11-one-microsecond/candidate-validation.json)
records `decision=accepted`, no blocker reason and unchanged original evidence.

This acceptance applies only to the authorized reduced suite and patched image;
it does not claim validation of the original full suite. See the
[current status](status-pt-br.md), the
[optimized flow](optimized-flow-pt-br.md) and the
[evidence cleanup record](evidence-cleanup-2026-10-11.md).

## Git history and lineage handling

The authorized history audit uses one
`git cat-file --batch-check=%(objectname) %(objecttype)` process for all
first-parent commits. Returned identities/types, continuity to the real root,
UTC dates, complete history and the clean anchored checkout remain audited.
Each operation performs a fresh audit; there is no persistent history cache.
The executor separately verifies exact regular-file bytes with blob batch reads.

The selectively reused T06 approach reads first-parent raw diffs in one Git
log and moves production lineages together. It uses
`-M50% -C50% --find-copies-harder -l0 --no-rename-empty`. Empty files do not form
rename/copy pairs; copies begin independent destination lineages. Equal rename
alternatives block rather than silently assigning history. Raw blob identities
distinguish content changes from permission-only edits. Portable paths, literal
roots, exclusions and nesting remain enforced. No pilot mutation or coverage
adapter was imported into the standalone front.

## Cleanup authorized on 8 October 2026

The researcher requested deletion without archiving of three superseded
Werkzeug attempts: initial preparation, the old Docker-blocked qualification
and the first short attempt blocked by the sample adapter. Their raw logs and
receipts were removed and are no longer cited as available implementation proof.
The complete short qualification, candidate-selection records and harness
inputs remain available. `/qualification-artifacts/` is ignored by Git; the
ignore rule does not delete local evidence or hide source/configuration changes.

The frozen configuration retains its original reserved approval path, whose
file has not been supplied. The cleanup does not change that configuration,
rewrite the successful lock or authorize a complete validation/official run.
