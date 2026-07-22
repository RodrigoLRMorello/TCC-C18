# Temporal Analysis Pilot Implementation Plan

## 1. Document status

This document defines the implementation plan for the temporal analysis pilot described in [`temporal-analysis-pilot.md`](temporal-analysis-pilot.md).

The approved implementation architecture is:

- a modular Python pipeline controlled by a central orchestrator;
- containerized execution for official experimental runs;
- four primary pilot units;
- automated mining, scope construction, tool execution, normalization, and validation;
- human approval for methodological decisions and manual review for equivalent mutants.

This is an implementation plan, not an execution record. Items explicitly marked as pending must be decided before the corresponding phase begins.

---

## 2. Implementation goals

The implementation must provide a reproducible system that can:

1. describe experimental units through validated manifests;
2. prepare isolated Java, Python, Defects4J, and BugsInPy environments;
3. mine repository history using `committer_date` in UTC;
4. construct `full`, 3-, 6-, 9-, and 12-month temporal scopes;
5. execute coverage, mutation, and SFL tools through a common orchestration interface;
6. perform five controlled repetitions during the pilot;
7. preserve immutable raw artifacts and normalized results;
8. resume interrupted work without overwriting valid results;
9. validate experimental integrity before analysis;
10. produce the evidence needed to approve the main experiment.

The implementation must not:

- select repositories or benchmark defects without human approval;
- change the source snapshot between temporal windows;
- remove source files to simulate a temporal scope;
- store or use `author_date`;
- automatically select a replacement for MutPy;
- automatically approve non-inferiority margins;
- classify equivalent mutants without human review;
- mix mutation tools in a primary comparison without an approved calibration study.

---

## 3. Automation boundary

### 3.1. Manual activities

The following activities require human decisions or review:

- selection of the four primary pilot units;
- approval of repository SHAs and benchmark bug identifiers;
- initial repository-specific build configuration;
- approval of exclusions and protocol deviations;
- manual classification of sampled surviving mutants;
- resolution of reviewer disagreements;
- approval of a fallback tool if MutPy fails its gate;
- approval and freezing of non-inferiority margins;
- decision to proceed to the main experiment.

### 3.2. Semi-automated activities

The pipeline may assist with, but must not decide:

- suggesting eligible repositories and benchmark defects;
- generating an initial repository manifest;
- detecting likely source and test directories;
- identifying build systems and testing frameworks;
- generating a stratified equivalent-mutant sample;
- preparing a pilot summary for methodological approval.

### 3.3. Automated activities

The pipeline must automate:

- manifest validation;
- checkout and workspace preparation;
- container execution;
- environment preflight;
- historical mining;
- temporal-scope generation;
- scope nesting validation;
- execution-matrix generation;
- repetition scheduling;
- tool invocation;
- resource measurement;
- artifact collection and hashing;
- result normalization;
- integrity validation;
- descriptive pilot analysis;
- MutPy gate calculation.

---

## 4. Target architecture

```text
Command-line interface
          |
          v
Central Python orchestrator -------- State store
          |                              |
          |                              +-- status
          |                              +-- attempts
          |                              +-- resume data
          |
          +-- manifest service
          +-- history miner
          +-- temporal-scope builder
          +-- execution scheduler
          |
          v
Container execution service
          |
          +-- general Java adapter
          +-- general Python adapter
          +-- Defects4J adapter
          +-- BugsInPy adapter
          |
          v
Tool adapters
          |
          +-- JaCoCo
          +-- coverage.py
          +-- PIT
          +-- MutPy
          +-- Jaguar
          +-- CharmFL
          |
          v
Raw artifacts --> normalizers --> validators --> pilot analysis
```

The orchestrator is responsible for workflow state and dependency ordering. Tool-specific behavior belongs in adapters and must not be embedded directly in the orchestration logic.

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
      orchestrator.py
      state.py
      manifests.py
      artifacts.py
      containers.py
      failures.py
      mining/
      scopes/
      adapters/
        java/
        python/
        benchmarks/
      runners/
      normalization/
      validation/
      analysis/
    tests/
      fixtures/
      unit/
      integration/

containers/
  temporal-analysis/
    java-base/
      Dockerfile
    python-base/
      Dockerfile
    defects4j/
      Dockerfile
    bugsinpy/
      Dockerfile
```

Project-facing files and directories use `kebab-case`. The importable Python package and its modules use `snake_case` as required by Python imports.

The final location of pilot manifests, generated artifacts, and orchestration state remains pending. Generated experimental artifacts must not be added to version control by default.

---

## 6. Command-line interface

The implementation should expose one entry point with subcommands rather than requiring users to coordinate independent scripts manually.

Proposed command surface:

```text
temporal-analysis pilot init
temporal-analysis pilot status
temporal-analysis pilot preflight
temporal-analysis pilot mine
temporal-analysis pilot build-scopes
temporal-analysis pilot run
temporal-analysis pilot normalize
temporal-analysis pilot validate
temporal-analysis pilot analyze
temporal-analysis pilot resume
temporal-analysis pilot run-all
```

Each subcommand must support explicit manifest and output paths. `run-all` must call the same internal services used by the individual subcommands rather than implement a separate code path.

---

## 7. Implementation sequence alternatives

### 7.1. Layer-first sequence

Implement the complete orchestration framework, followed by all miners, runners, adapters, normalizers, and analysis modules.

Advantages:

- establishes the full architecture early;
- reduces later structural refactoring.

Risks:

- real integration failures may be discovered late;
- a large amount of infrastructure may exist before the first valid experiment.

### 7.2. Vertical-slice sequence

Define shared contracts, then implement one complete track at a time:

1. Java coverage;
2. Python coverage;
3. Java and Python mutation;
4. Defects4J SFL;
5. BugsInPy SFL.

Advantages:

- validates the full artifact flow early;
- makes each milestone independently executable;
- exposes container, state, and normalization problems before all adapters exist.

Risks:

- shared abstractions may require refinement as later tools are integrated.

The vertical-slice sequence is recommended, but it is not considered approved until explicitly selected.

---

## 8. Phase 0: operational decisions

Before implementation begins, decide and record:

- four pilot units;
- anchor SHAs and benchmark bug identifiers;
- Docker or Podman as the container runtime;
- state storage format;
- artifact directory layout;
- CPU and memory limits;
- dependency and build-cache policy;
- warm-up policy;
- cost-measurement boundary;
- Python targets included in the MutPy gate denominator.

Two cost-measurement boundaries are available:

- **tool-only:** measure only the validation tool execution;
- **decomposed end-to-end:** measure preparation, build, tests, and tool execution separately.

The decomposed end-to-end approach is recommended because it preserves both operational and tool-only cost views. It remains pending approval.

### Completion criteria

- every required operational decision has an owner and recorded outcome;
- pilot units and identifiers are frozen;
- no implementation depends on an unstated environment assumption.

---

## 9. Phase 1: package scaffold

Create the Python package, command entry point, configuration loading, test layout, and base exception hierarchy.

### Deliverables

- installable package;
- working `--help` output;
- base configuration loader;
- initial unit-test suite;
- development instructions.

### Completion criteria

- the package imports successfully;
- the command entry point returns predictable exit codes;
- unit tests execute without requiring external repositories or containers.

---

## 10. Phase 2: manifests and schemas

Implement validated schemas for:

- experimental units;
- source snapshots;
- benchmark defects;
- build and test commands;
- container environments;
- temporal scopes;
- execution requests;
- raw artifact references;
- normalized results.

The unit manifest must include, at minimum:

```yaml
id: general-java-01
kind: general
language: java
repository-url: <pending>
anchor-sha: <pending>
committer-date-utc: <pending>
container-image: <pending>
build:
  system: maven
  command: <pending>
tests:
  command: <pending>
source-paths:
  - <pending>
test-paths:
  - <pending>
```

Schemas must reject:

- missing SHAs or benchmark identifiers;
- dates without an explicit timezone;
- any `author_date` field;
- duplicate identifiers;
- an incompatible language and adapter combination;
- missing commands required by the selected track.

### Completion criteria

- all four pilot unit types can be represented;
- invalid manifests produce actionable messages;
- serialization and deserialization preserve all approved fields;
- tests prove that `author_date` is rejected.

---

## 11. Phase 3: state and artifact management

Implement an execution state machine:

```text
pending
preparing
ready
running
succeeded
failed-infrastructure
failed-tool
invalid-result
skipped
```

Two storage options remain available:

- JSON state files per execution;
- SQLite for indexed state plus files for large artifacts.

SQLite plus file-based artifacts is recommended, but remains pending approval.

Every execution must have a unique `run_id` associated with:

- unit;
- snapshot;
- track;
- tool and version;
- temporal window;
- repetition;
- manifest hash.

### Completion criteria

- interrupted work can resume from the last valid state;
- successful results are not overwritten silently;
- retries are limited to allowed failure classes;
- every state transition is logged;
- raw artifacts remain available after a tool failure.

---

## 12. Phase 4: container execution service

Implement a container abstraction with operations equivalent to:

```text
build_image()
prepare_workspace()
run_command()
collect_metrics()
collect_artifacts()
terminate()
cleanup()
```

Official experimental containers must:

- run without host credentials;
- never mount the container runtime socket;
- mount source as read-only when compatible with the tool;
- write only to declared workspace and artifact mounts;
- use UTC;
- enforce CPU, memory, and timeout limits;
- record image tags and immutable digests;
- disable network access during measured execution when dependencies are already available;
- preserve exit codes, stdout, stderr, and resource metrics.

### Completion criteria

- a Java and a Python image can execute a controlled command;
- wall-clock time and resource usage are captured;
- timeout termination works;
- artifacts are preserved after success and failure;
- repeated execution uses the same image digest.

---

## 13. Phase 5: preflight and adapter contracts

Define a shared adapter interface:

```text
prepare()
build()
run_tests()
run_coverage(scope)
run_mutation(scope)
run_sfl(scope)
collect_artifacts()
```

Planned adapters:

- Maven;
- Gradle;
- Python package installation and pytest;
- Defects4J;
- BugsInPy;
- JaCoCo;
- coverage.py;
- PIT;
- MutPy;
- Jaguar;
- CharmFL.

Not every adapter must implement every operation. Unsupported operations must fail explicitly rather than be silently skipped.

### Completion criteria

- baseline build and tests can run for one Java and one Python general project;
- expected failing tests can be reproduced for both benchmark units;
- build, test, environment, infrastructure, and tool failures remain distinguishable.

---

## 14. Phase 6: historical mining

Implement the PyDriller-based mining service.

Required output fields include:

- experimental unit and repository identifiers;
- commit and parent SHAs;
- `committer_date` in UTC;
- relevant branch membership;
- merge indicator;
- change type;
- previous and current file paths;
- production, test, or configuration classification;
- added and deleted line counts;
- modified line ranges when available;
- changed methods when available.

Rename and copy operations must retain historical path relationships. Deleted entities remain historical records but cannot be selected if they do not exist in the anchor snapshot.

### Completion criteria

- mining is deterministic for a frozen SHA;
- renames preserve traceability;
- the same input produces the same normalized mining output;
- no mined schema or output contains `author_date`.

---

## 15. Phase 7: temporal-scope generation

Generate the following manifests for each applicable unit:

- `full`;
- `3-month`;
- `6-month`;
- `9-month`;
- `12-month`.

Validate:

```text
scope-3-month ⊆ scope-6-month ⊆ scope-9-month ⊆ scope-12-month ⊆ scope-full
```

The scope service must translate selected production files to:

- Java classes and packages;
- Python modules and packages;
- JaCoCo include filters;
- coverage.py include or source filters;
- PIT target-class filters;
- MutPy targets;
- SFL ranking entities.

### Completion criteria

- source code is never removed to implement a scope;
- every selected entity has historical evidence;
- manifests are deterministic and hashable;
- mapping failures are reported before tool execution;
- scope nesting tests pass.

---

## 16. Phase 8: coverage vertical slices

Implement coverage first because it provides a lower-cost validation of the complete orchestration path.

### Java slice

- execute the complete test suite with JaCoCo;
- generate machine-readable line and branch reports;
- apply the five scopes;
- preserve complete and restricted denominators.

### Python slice

- execute the complete test suite with coverage.py;
- generate machine-readable line and branch reports;
- apply the five scopes;
- preserve complete and restricted denominators.

Both effectiveness and cost modes must be supported:

- post-filter complete measurement for information-retention analysis;
- restricted tool execution for computational-cost analysis.

### Completion criteria

- raw reports are preserved;
- normalized line and branch counts are internally consistent;
- baseline-covered entity retention can be calculated;
- five repetitions can be scheduled and resumed;
- cost and effectiveness modes remain distinguishable.

---

## 17. Phase 9: mutation testing

### Java mutation

Integrate PIT and translate temporal manifests to target-class filters.

### Python mutation

Integrate MutPy in a pinned environment and calculate its compatibility gate:

```text
valid Python compatibility targets / eligible Python compatibility targets >= 0.80
```

The gate also requires the absence of a systematic syntax, runtime, or test-runner incompatibility.

If the gate fails:

1. stop Python mutation execution before the main experiment;
2. preserve all failure evidence;
3. request a human decision on the fallback tool;
4. record any change as a protocol amendment;
5. do not mix tool results without an approved calibration design.

### Completion criteria

- mutant statuses are normalized;
- tool version, operators, seeds, and timeouts are recorded;
- the same configuration is used across windows;
- the MutPy gate is computed from a frozen denominator;
- gate failure triggers a controlled stop rather than an automatic substitution.

---

## 18. Phase 10: spectrum-based fault localization

### Defects4J and Jaguar

- check out the selected buggy revision;
- reproduce the fault-triggering test;
- execute required passing tests;
- collect spectra;
- run Jaguar;
- derive ground truth from the fixed patch.

### BugsInPy and CharmFL

- check out the selected buggy revision;
- reproduce the fault-triggering test;
- execute required passing tests;
- collect spectra;
- run CharmFL;
- derive ground truth from the fixed patch.

Calculate:

- Ochiai;
- Tarantula;
- Jaccard;
- absolute defect rank;
- Top-5, Top-10, Top-20, and Top-30;
- EXAM score;
- TP, FP, TN, FN, precision, recall, and F1-score using Top-10 as the primary cutoff.

### Completion criteria

- the ranking is reproducible;
- tie behavior is explicit;
- multi-line and multi-file ground truths are preserved;
- defects excluded by a window are recorded as not retained and as false negatives in the binary evaluation;
- full and restricted EXAM denominators are both available.

---

## 19. Phase 11: scheduling and repetitions

Generate an execution matrix:

```text
unit x track x temporal window x repetition
```

The pilot requires five repetitions per applicable condition.

The scheduler must:

- randomize or balance window order;
- prevent concurrent measured runs on the same machine unless isolation is demonstrated;
- record the available resources;
- distinguish planned repetitions from technical retries;
- calculate median, dispersion, and coefficient of variation;
- preserve every valid unfavorable result.

### Completion criteria

- five planned attempts exist for each condition;
- all failures are classified;
- ordering information is retained;
- the repetition recommendation for the main experiment can be derived from observed variability.

---

## 20. Phase 12: normalization and validation

Implement one normalizer per tool and convert outputs to a common long-form schema.

Minimum normalized fields:

```text
run_id
experimental_unit_id
repository_id
bug_id
anchor_sha
committer_date_utc
language
corpus_stratum
track
tool
tool_version
window_months
repetition
scope_files
scope_entities
scope_loc
quality_metric
cost_metric
status
raw_artifact_hash
```

Validators must check:

- identical snapshots across windows;
- identical test suites and required tool settings;
- nested scopes;
- consistent coverage counts;
- consistent mutant-status totals;
- presence of benchmark ground truth;
- parseable raw artifacts;
- valid artifact hashes;
- absence of `author_date`.

### Completion criteria

- invalid results cannot enter analysis;
- every normalized result references an immutable raw artifact;
- repeated normalization produces identical output;
- validation errors identify the responsible run and rule.

---

## 21. Phase 13: equivalent-mutant review support

Automate:

- stratified survivor selection;
- sample export;
- original and mutated code context;
- association with operator, window, and project;
- reviewer input import;
- adjusted-score calculation;
- uncertainty estimation.

Keep manual:

- equivalent/non-equivalent classification;
- reviewer justification;
- disagreement resolution.

The sample size, strata allocation, reviewer count, and agreement procedure remain pending methodological decisions.

### Completion criteria

- the sample is reproducible from a recorded seed and population hash;
- reviewers can work without modifying raw mutation results;
- raw and adjusted scores remain separate;
- disagreements are visible in the imported data.

---

## 22. Phase 14: pilot analysis

Generate a descriptive pilot report containing:

- selected units and environments;
- completed and failed runs;
- tool compatibility results;
- MutPy gate outcome;
- runtime and variability by condition;
- memory and processed-entity counts;
- quality changes by temporal window;
- scope-retention statistics;
- data-integrity validation results;
- equivalent-mutant review status;
- proposed non-inferiority margins;
- proposed repetition count for the main experiment;
- deviations, exclusions, and unresolved risks.

The pipeline may calculate proposals but must not automatically approve margins or the transition to the confirmatory experiment.

### Completion criteria

- every reported statistic traces to normalized rows and raw artifacts;
- proposed margins are ready for human review;
- the pilot has a documented go, amend, repeat, or stop decision.

---

## 23. Testing strategy

### Unit tests

- manifest validation;
- UTC date handling;
- rejection of `author_date`;
- temporal cutoffs;
- scope nesting;
- path rename handling;
- metric calculations;
- state transitions;
- failure classification.

### Fixture-based tests

- small Git repositories with controlled histories;
- rename, copy, deletion, and merge cases;
- Java and Python source layouts;
- synthetic coverage, mutation, and SFL reports.

### Container contract tests

- fixed runtime versions;
- expected mount permissions;
- network policy;
- timeout behavior;
- resource-metric capture;
- artifact persistence.

### Integration tests

- one minimal Java coverage flow;
- one minimal Python coverage flow;
- PIT and MutPy smoke runs;
- Defects4J and BugsInPy checkout and test reproduction;
- interruption and resume;
- raw-to-normalized artifact traceability.

### Reproducibility tests

- execute the same manifest twice;
- compare manifest hashes, scope outputs, normalized metrics, and tool configuration;
- explain any expected runtime variation separately from semantic result variation.

---

## 24. Milestones

| Milestone | Main output | Depends on |
|---|---|---|
| M1 | CLI, schemas, and package scaffold | Phase 0 decisions |
| M2 | State, artifacts, and container service | M1 |
| M3 | Preflight adapters | M2 |
| M4 | Mining and temporal scopes | M1, M3 |
| M5 | Java and Python coverage slices | M2, M3, M4 |
| M6 | PIT, MutPy, and compatibility gate | M2, M3, M4 |
| M7 | Defects4J and BugsInPy SFL | M2, M3, M4 |
| M8 | Scheduling, normalization, and validation | M5, M6, M7 |
| M9 | Equivalent-mutant review support | M6, M8 |
| M10 | Complete pilot execution and report | M8, M9 |

Each milestone must be independently verifiable and must include automated tests proportional to its risk.

---

## 25. Main implementation risks

| Risk | Impact | Planned control |
|---|---|---|
| Legacy project dependencies | Build or test failure | Pinned container images and repository-specific adapters |
| MutPy incompatibility | Python mutation unavailable | Compatibility gate and controlled protocol amendment |
| CharmFL batch limitations | Python SFL automation blocked | Early benchmark preflight and adapter spike |
| Jaguar/JDK incompatibility | Java SFL blocked | Dedicated Defects4J/Jaguar image with pinned toolchain |
| Inconsistent file-to-entity mapping | Invalid temporal scopes | Scope manifests, mapping validation, and sensitivity analysis |
| Runtime contamination | Incorrect cost comparison | Isolated measured runs and randomized order |
| Tool-specific metric semantics | Invalid cross-tool aggregation | Per-tool normalizers and stratified analysis |
| Equivalent mutants | Biased mutation score | Reproducible stratified manual sample and adjusted estimate |
| Partial or overwritten artifacts | Loss of reproducibility | Immutable artifact directories, hashes, and state transitions |
| Temporal leakage | Invalid windows or prediction data | Fixed anchors, UTC committer dates, and nesting checks |

---

## 26. Decisions pending before implementation

The following choices remain unresolved and must not be assumed:

1. vertical-slice or layer-first implementation sequence;
2. Docker or Podman runtime;
3. SQLite or file-only state storage;
4. tool-only or decomposed end-to-end cost measurement;
5. exact pilot projects, SHAs, and bug identifiers;
6. artifact and generated-data directory layout;
7. CPU, memory, timeout, network, cache, and warm-up policies;
8. MutPy gate denominator;
9. equivalent-mutant sample and review design;
10. whether pilot units may later enter the confirmatory result set.

Implementation may begin only on phases that do not depend on an unresolved choice. When a choice is approved, it must be recorded in the implementation plan or an associated decision record before dependent work starts.
