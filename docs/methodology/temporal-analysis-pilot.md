# Temporal Analysis Pilot Methodology

## 1. Document status

This document defines the methodology for the pilot of the temporal repository analysis workflow. The pilot precedes the main confirmatory experiment and is intended to validate feasibility, tool compatibility, data integrity, execution stability, and the observability of the selected metrics.

The pilot does not, by itself, confirm or reject the central research hypothesis. Its results will be used to calibrate and freeze the non-inferiority margins and the execution protocol before the main experiment begins.

This document covers only the approved methodological decisions and the operational flow derived from them. Repository names, benchmark bug identifiers, final quality margins, and any fallback mutation tool remain to be selected explicitly before execution.

---

## 2. Pilot objective

The pilot must demonstrate that the project can reproducibly:

1. select and prepare representative Java and Python experimental units;
2. mine their histories without losing commit-to-file traceability;
3. construct nested temporal scopes of 3, 6, 9, and 12 months from a fixed snapshot;
4. execute coverage, mutation testing, and spectrum-based fault localization under controlled conditions;
5. collect comparable quality and computational-cost metrics;
6. repeat executions sufficiently to estimate runtime variability;
7. evaluate whether MutPy is compatible with the selected Python targets;
8. produce the evidence required to define the confirmatory experiment.

---

## 3. Approved methodological decisions

| Decision | Approved choice | Consequence for the pilot |
|---|---|---|
| Experimental design | Hybrid | Run a feasibility pilot, followed by a single-snapshot confirmatory experiment and, only if justified, a longitudinal phase on a subset. |
| Corpus organization | Shared and stratified | Benchmark projects may participate in coverage and mutation when they also satisfy the general criteria, but benchmark and general-project results remain distinguishable. |
| Temporal granularity | Hierarchical | Use production source files as the primary unit and method/line scopes only in a sensitivity analysis. |
| Temporal date | Committer date | Use `committer_date`, normalized to UTC, to construct every window. |
| Author date | Do not store | `author_date` must not be included in the mined dataset or used in any temporal calculation. |
| Quality-loss margins | Pilot-calibrated | Use the pilot to calibrate margins, then freeze them before the confirmatory experiment. |
| Equivalent mutants | Stratified sampling | Report the raw mutation score for all runs and estimate an equivalence-adjusted score from a manually classified sample of surviving mutants. |
| Python mutation tool | MutPy with compatibility gate | Keep MutPy only if it completes valid runs for at least 80% of the eligible Python compatibility targets and presents no systematic incompatibility. |
| Optimal-window output | Per repository and track | Determine separate optimal windows for coverage, mutation, and SFL instead of producing a single global window. |
| Pilot size | Four primary units | Use one general Java project, one general Python project, one Defects4J bug, and one BugsInPy bug. |
| SFL binary cutoff | Top-10 primary | Use Top-10 for the primary confusion matrix and Top-5, Top-20, and Top-30 for sensitivity analysis. |
| Pilot repetitions | Five | Execute five repetitions during the pilot and use the observed variability to define the number of repetitions in the main experiment. |

---

## 4. Experimental units

The pilot contains four primary experimental units.

| Unit | Origin | Language | Mandatory track |
|---|---|---|---|
| General Java project | Approved general corpus | Java | Coverage and mutation testing |
| General Python project | Approved general corpus | Python | Coverage and mutation testing |
| Known Java defect | Defects4J | Java | SFL |
| Known Python defect | BugsInPy | Python | SFL |

The exact projects and bug identifiers are not defined in this document. They must be selected and recorded in the pilot manifest before any experimental execution.

### 4.1. Selection criteria for general projects

The Java and Python general projects must:

- be open source;
- have a lifetime greater than two years;
- have a commit within the accepted six-month activity interval at the corpus reference date;
- use the expected primary language;
- have an approved automated test-suite validation result;
- have a reproducible build and test command in the pilot environment;
- represent different build and dependency-management ecosystems when possible.

### 4.2. Selection criteria for benchmark defects

The Defects4J and BugsInPy units must:

- provide a reproducible buggy checkout;
- provide at least one fault-triggering test;
- provide sufficient passing tests for spectrum construction;
- provide the corresponding fixed version or patch for ground-truth extraction;
- compile and execute through the benchmark framework in the pilot environment.

Benchmark projects may additionally participate in coverage or mutation testing if they satisfy the general-project criteria. Such participation must be declared in the pilot manifest and analyzed under the benchmark stratum. It does not create an additional primary pilot unit.

---

## 5. Pilot manifest and version freezing

Before mining or tool execution, create an immutable pilot manifest containing, at minimum:

- experimental unit identifier;
- repository URL and origin;
- language;
- selected commit SHA or benchmark bug identifier;
- default or benchmark branch information;
- `committer_date` in UTC;
- build system;
- language runtime version;
- dependency installation command;
- build command;
- test command;
- selected tool versions;
- expected baseline test outcome;
- inclusion or exclusion decision and its justification.

General projects use one fixed source snapshot throughout all temporal conditions. Benchmark units use the buggy revision supplied by the corresponding framework. No temporal window may change the checked-out program version, dependency set, or test suite.

---

## 6. Environment qualification

Each unit must pass an environment preflight before entering the experiment.

### 6.1. General-project preflight

1. Perform a clean checkout of the frozen SHA.
2. Install dependencies using the recorded command.
3. Compile or otherwise prepare the project.
4. Execute the complete original test suite.
5. Confirm that the test result is compatible with the project's expected baseline.
6. Confirm that the coverage tool can generate a machine-readable report.
7. Confirm that the mutation tool can execute a smoke run against a small declared target.

### 6.2. Benchmark preflight

1. Check out the buggy revision through Defects4J or BugsInPy.
2. Compile or prepare the checked-out project.
3. execute the fault-triggering test and confirm the expected failure.
4. Execute the required passing tests.
5. Confirm that coverage spectra can distinguish passing and failing executions.
6. Extract the fixed revision or patch used as the defect ground truth.

An environmental or infrastructure failure must not be interpreted as an experimental quality result. All failures must be classified and recorded.

---

## 7. Historical data mining

PyDriller will mine the history reachable from each fixed general-project snapshot and the history required to interpret each benchmark revision.

For every relevant commit and modified production file, collect:

- repository and experimental unit identifiers;
- commit SHA and parent SHA;
- `committer_date` normalized to UTC;
- branch membership required by the protocol;
- merge indicator;
- change type;
- previous and current paths;
- production, test, or configuration classification;
- added and deleted line counts;
- modified line ranges when available;
- changed methods when available.

The mined schema must not contain `author_date`.

Rename and copy operations must preserve the connection between previous and current paths. Deleted entities may remain part of historical provenance, but they cannot be eligible for tool execution if they do not exist in the fixed snapshot.

---

## 8. Temporal-scope construction

For an anchor commit `A` and a window of `w` months, a production file is eligible when:

1. it exists in snapshot `A`; and
2. it has at least one eligible modification with `committer_date` between `A - w months` and `A`.

The pilot must generate five scope manifests per applicable experimental unit:

- `full`;
- `3-month`;
- `6-month`;
- `9-month`;
- `12-month`.

The following invariant must be checked automatically:

```text
scope-3-month ⊆ scope-6-month ⊆ scope-9-month ⊆ scope-12-month ⊆ scope-full
```

Each scope manifest must record the selected files and their translation to tool-specific entities, such as Java classes or Python modules. The manifests must be versioned as experimental artifacts and must not be produced by deleting source code from the repository.

### 8.1. Sensitivity granularity

File-level scope is the primary treatment. A later sensitivity run may refine selected files to methods or lines. The subset and mapping procedure for that sensitivity run must be specified before its results are collected.

---

## 9. Execution modes

The pilot separates effectiveness from operational cost.

### 9.1. Effectiveness mode

Collect the complete coverage or spectrum for the fixed snapshot and apply the temporal manifests during result normalization. This mode isolates the information lost when older entities are excluded.

### 9.2. Cost mode

Configure the tool to process only the entities in each temporal manifest and execute the tool again. This mode measures whether the reduced scope produces an actual reduction in runtime, memory, analyzed entities, or generated artifacts.

Filtering a previously generated report is not sufficient evidence of computational-cost reduction.

---

## 10. Coverage protocol

For each applicable Java or Python project:

1. use the same frozen snapshot and complete test suite in every condition;
2. run the full baseline;
3. run or derive the 3-, 6-, 9-, and 12-month conditions according to the execution mode;
4. collect machine-readable line and branch coverage reports;
5. preserve the raw report for each run;
6. normalize file paths against the corresponding scope manifest.

The coverage dataset must record:

- eligible files, statements, and branches;
- covered and missed statements;
- covered and missed branches;
- statement and branch coverage percentages;
- fraction of the full source scope retained;
- fraction of baseline-covered statements retained by the window;
- execution time, CPU time, and maximum memory when available.

Coverage percentages from different windows must not be interpreted without their denominators. Both absolute counts and percentages are required.

---

## 11. Mutation-testing protocol

For each applicable Java or Python project:

1. preserve the same snapshot, test suite, mutation operators, seed policy, and timeout policy across all windows;
2. use PIT for Java;
3. initially use MutPy for Python;
4. restrict mutation targets through the corresponding temporal manifest;
5. collect generated, killed, surviving, uncovered, timed-out, invalid, and errored mutants when supported;
6. preserve a machine-readable mutation report and execution log.

The raw mutation score must be reported independently of manual equivalent-mutant classification. The exact formula and treatment of tool-specific statuses must be frozen before the main experiment.

### 11.1. Equivalent-mutant analysis

Surviving mutants will be sampled using a stratified procedure. Candidate strata include:

- language;
- project origin;
- mutation operator;
- temporal window;
- source module or package.

The sample size, allocation across strata, manual classification procedure, number of reviewers, and disagreement-resolution rule remain to be defined before manual analysis begins. The adjusted score must include an uncertainty estimate and must remain separate from the fully reproducible raw score.

### 11.2. MutPy compatibility gate

A Python compatibility target is valid only when MutPy:

- installs in the frozen environment;
- recognizes the selected production target and test suite;
- completes a declared mutation run;
- emits a parseable result;
- does not fail because of a systematic syntax, runtime, or test-runner incompatibility.

MutPy passes the pilot gate when:

```text
valid Python compatibility targets / eligible Python compatibility targets >= 0.80
```

and no systematic incompatibility is observed.

Because the approved pilot contains very few Python units, the 80% threshold may effectively require every eligible Python target to succeed. The denominator and eligible targets must therefore be declared in the pilot manifest before the gate is evaluated.

If MutPy fails the gate, Python mutation execution must stop before the main experiment. The team must then approve a fallback tool and a protocol amendment. Different mutation tools must not be mixed within the same primary comparison without an explicit calibration study.

---

## 12. SFL protocol

For each selected Defects4J and BugsInPy defect:

1. use the frozen buggy revision;
2. execute fault-triggering and passing tests;
3. collect statement or method spectra;
4. calculate Ochiai, Tarantula, and Jaccard suspiciousness scores;
5. identify defective entities using the fixed-version patch;
6. generate the full ranking;
7. apply each temporal scope to the ranked entities;
8. record whether every ground-truth entity remains in scope.

If a temporal scope excludes the real defective entity, the defect must be recorded as not retained and as a false negative under the binary evaluation.

### 12.1. Ranking metrics

Collect:

- absolute defect rank;
- Top-5, Top-10, Top-20, and Top-30 presence;
- EXAM score;
- number of ranked entities;
- suspiciousness score;
- explicit treatment of ranking ties;
- explicit treatment of multi-line and multi-file defects.

### 12.2. Binary metrics

Top-10 is the primary cutoff for producing TP, FP, TN, FN, precision, recall, and F1-score. Top-5, Top-20, and Top-30 are sensitivity cutoffs and must not replace the primary result after results are observed.

The EXAM score must be reported with clearly identified full-scope and restricted-scope denominators so that an apparent improvement caused only by a smaller denominator is visible.

---

## 13. Repetition and execution control

Every pilot condition must be executed five times. The execution order of windows must be randomized or balanced to reduce ordering effects.

For each repetition, record:

- run identifier;
- repetition number;
- experimental unit and track;
- tool and version;
- snapshot or bug identifier;
- temporal window;
- manifest hash;
- start and end timestamps;
- wall-clock time;
- CPU time when available;
- maximum resident memory when available;
- exit code;
- result status;
- infrastructure or tool error classification.

The pilot analysis must report the median, dispersion, and coefficient of variation of runtime. The number of repetitions for the main experiment will be selected from the pilot variability and frozen before confirmatory execution.

Only infrastructure failures may be retried outside the five planned repetitions. A valid unfavorable result must not be discarded or repeated selectively.

---

## 14. Result normalization

Tool-specific reports must be converted into a common long-form dataset containing, at minimum:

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
```

Raw artifacts must remain immutable. Normalized rows must retain a reference and hash for the source artifact from which they were produced.

Validation must confirm:

- temporal-scope nesting;
- identical snapshots across windows;
- identical test suites and tool configurations where required;
- internal consistency of coverage counts;
- internal consistency of mutant-status totals;
- presence of the benchmark ground truth;
- absence of `author_date` from the mined and normalized schemas.

---

## 15. Pilot analysis and margin calibration

The pilot analysis is descriptive and methodological. It must determine:

- whether each tool can execute in batch mode;
- whether raw outputs can be normalized;
- runtime variability across five repetitions;
- the observed scale of cost reduction;
- the observed scale and variability of quality loss;
- whether file-level temporal manifests are sufficiently discriminative;
- whether the method/line sensitivity analysis is feasible;
- whether MutPy passes its compatibility gate;
- which metrics can support stable non-inferiority margins.

Provisional quality-loss margins may guide the pilot analysis, but final margins must be approved and frozen only after the pilot and before any confirmatory execution. The final protocol must record the rationale for each margin and must not change it in response to confirmatory results.

The pilot does not select a global optimal window. When the main experiment is performed, the optimal window will be determined independently for each repository and track.

---

## 16. Pilot completion criteria

The pilot is complete when:

- all four primary units have a documented inclusion or exclusion result;
- the accepted units have frozen environments and manifests;
- historical mining produces traceable, nested temporal scopes;
- every applicable track has at least one valid full and restricted execution;
- five planned repetitions have been attempted and their outcomes classified;
- raw and normalized artifacts pass integrity validation;
- the MutPy gate has a recorded pass or fail decision;
- runtime variability is sufficient to define the main-experiment repetition policy;
- proposed non-inferiority margins are ready for explicit approval;
- all deviations and exclusions have written justifications.

Possible pilot outcomes are:

- **Go:** proceed to the confirmatory experiment with the validated protocol;
- **Go with amendment:** approve documented tool or procedure changes before continuing;
- **Repeat pilot:** resolve an identified methodological or environmental limitation and rerun the affected portion;
- **Stop a track:** suspend a track whose tools or metrics cannot support a valid comparison.

---

## 17. Decisions still required before execution

The following items are intentionally unresolved:

1. names and SHAs of the general Java and Python projects;
2. Defects4J and BugsInPy bug identifiers;
3. exact branch-reachability and merge-diff policy;
4. provisional quality-loss margins used during the pilot;
5. cache, warm-up, and machine-isolation policy;
6. exact method/line sensitivity subset;
7. equivalent-mutant sampling size and review procedure;
8. exact set of Python targets used in the MutPy gate denominator;
9. fallback mutation tool if MutPy fails;
10. whether pilot units may later be included in the confirmatory result set.

These decisions must be recorded before their respective data are produced. They must not be inferred during result analysis.
