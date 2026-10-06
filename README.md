# Temporal Evaluation of Software Repositories for Automated Testing and Debugging Tasks

[![Language: English](https://img.shields.io/badge/Language-English-blue.svg)](#)
[![Language: Português](https://img.shields.io/badge/Idioma-Portugu%C3%AAs-green.svg)](README.pt-BR.md)

> This is the primary documentation in English. Para a versão deste documento em Português, acesse o [README.pt-BR.md](README.pt-BR.md).

Developer-facing HTML documentation lives in:
* [`website/index.html`](website/index.html)
* [`dashboard/index.html`](dashboard/index.html)
* [`website/methodology-and-progress.html`](website/methodology-and-progress.html)
* [`website/temporal-analysis-pilot.html`](website/temporal-analysis-pilot.html)
* [`website/data-collection-pipeline.html`](website/data-collection-pipeline.html)

Serve the repository root over HTTP to let the dashboard poll the current CSV files. Both validation scripts update
the bundled snapshot automatically after saving results. Run `python tools/repository-screening/commands/generate-dashboard-data.py` to regenerate
it manually when needed.

This repository contains the ongoing development, automated pipelines, and predictive models for our Graduation Project (TCC) in Computer Engineering at the Escola Politécnica of the University of São Paulo (USP).

The current Python implementation under [`tools/repository-screening/`](tools/repository-screening/) is auxiliary research tooling used to construct the dataset. It is not the implementation of the main temporal-analysis experiments. The integrated temporal-analysis pilot under `tools/temporal-analysis/` is historical for mutation. The active mutation front is independent under `tools/mutation-analysis/`; its [current status](docs/tracks/mutation/status-pt-br.md) separates implementation evidence from incomplete real qualification. Research data, human-maintained documentation, the static website, and the dashboard are kept in `data/`, `docs/`, `website/`, and `dashboard/` respectively.

---

## 1. Project Overview & Objectives
In large-scale software engineering, long-lived repositories accumulate massive historical data (commits, branches, refactorings). Running heavy validation tools across the entire code evolution history drastically increases computational overhead and can lead to a higher rate of false positives.

The core objective of this research is to **determine optimal commit time windows** (measured in months) to restrict and streamline the scope of source code analyzed by automated testing, debugging, and fault localization tools. 

* **The Core Hypothesis:** Restricting analysis to more recent monthly time windows slashes the volume of processed code and execution time (computational cost) without significantly compromising the quality, accuracy, and effectiveness of validation results.

---

## 2. Research Tracks & Tech Stack
The project is built around three parallel automated validation tracks applied to both **Java** and **Python** open-source ecosystems, backed by software repository mining and machine learning:

```
                  ┌───────────────────────────────┐
                  │ Repository Mining (PyDriller) │
                  └───────────────┬───────────────┘
                                  │ (Applies Time Windows)
         ┌────────────────────────┼────────────────────────┐
         ▼                        ▼                        ▼
┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐
│ Fault Loc. (SFL) │    │  Test Coverage   │    │ Mutation Testing │
│  Java: Jaguar    │    │   Java: JaCoCo   │    │   Java: pitest   │
│  Python: CharmFL │    │ Python: coverage │    │ Python: Cosmic Ray│
└──────────────────┘    └──────────────────┘    └──────────────────┘
         │                        │                        │
         └────────────────────────┼────────────────────────┘
                                  ▼
                ┌───────────────────────────────────┐
                │ Predictive Modeling / Forecasting │
                │     (ARIMA, SARIMA, Prophet)      │
                └───────────────────────────────────┘
```

### A. Spectrum-based Fault Localization (SFL)
Automates debugging by analyzing code coverage data across passing and failing test cases to compute suspicion scores for code entities, producing a ranked list of likely defect locations.
* **Java Engine:** `Jaguar` (Java Coverage Fault Localization Ranking – developed by USP researchers).
* **Python Engine:** `CharmFL`.
* **Statistical Coefficients:** Ochiai, Tarantula, and Jaccard.

### B. Test Coverage Analysis
Monitors test suites to identify which parts of the source code are exercised, focusing on verifying whether recent changes and newly introduced modules are properly tested before reaching production.
* **Java Library:** `JaCoCo` (Java Code Coverage).
* **Python Tool:** `coverage.py`.

### C. Mutation Testing
Evaluates the quality and robustness of an existing test suite by injecting small, artificial syntactic faults (mutants) into the source code and verifying if the test suite is capable of detecting ("killing") them.
* **Java Framework:** `pitest`.
* **Python Tool:** Cosmic Ray 8.7.0. MutPy belongs to the historical pilot.

The independent mutation implementation is in [`tools/mutation-analysis/`](tools/mutation-analysis/), with PIT 1.24.0 for Java and direct Git temporal extraction. See the [current track status](docs/tracks/mutation/status-pt-br.md): M16 remains blocked; implementation and fixture evidence do not establish scientific qualification.

### D. Mining Software Repositories (MSR)
* **Framework:** `PyDriller` (Python). Used to clone repositories and programmatically extract structured Git metadata, including commit hashes, timestamps, authors, modified files, and lines added/deleted. This framework handles the segmentation of code into different time windows.

### E. Dynamic Threshold Optimization (Machine Learning)
Instead of enforcing a rigid time window across all software systems, the project implements time-series forecasting models to predict an optimal, tailored threshold window for any given repository based on its history (commit frequency, churn rates, metric trends).
* **Models Evaluated:** ARIMA, SARIMA, and Meta's Prophet.

---

## 3. Dataset & Repository Selection Criteria
The experiments are conducted on a carefully curated dataset of **30 to 50 Git repositories** satisfying the following parameters:
* Open-source codebases.
* Repository lifetime greater than 2 years.
* Active development with recent commits within a 6-month window.
* Core codebase written primarily in Java or Python.
* Equipped with structured automated test suites (hundreds or thousands of test cases).

⚠️ **SFL Baseline Restriction:** Because SFL evaluation requires an absolute ground truth of real bugs to build confusion matrices and calculate accuracy metrics, the SFL track exclusively utilizes stable, verified bug benchmarks:
* **Defects4J** for the Java ecosystem.
* **BugsInPy** for the Python ecosystem.

---

## 4. Repository Validation Script
The repository includes the auxiliary Python command [`validate-repositories.py`](tools/repository-screening/commands/validate-repositories.py) to support the repository selection stage. It reads a CSV or TSV candidate list with the columns `name`, `url`, `language`, and `source`, then uses the GitHub CLI (`gh`) to collect repository metadata.

The generated output file includes:
* repository age in years (`age_years`);
* months since the last commit (`last_commit_months_ago`);
* star count;
* number of commits in the default branch;
* validation reasons and collection errors, when applicable.

### How to run
Prerequisites:
* GitHub CLI installed and authenticated with `gh auth login`;
* Python 3 available in the terminal.

Example:

```powershell
python tools/repository-screening/commands/validate-repositories.py data/input/candidate-repositories-with-benchmarks.csv `
  -o data/intermediate/repository-validation-results.csv `
  --min-age-years 2 `
  --max-last-commit-months 6 `
  --min-stars 100 `
  --min-commits 500
```

If no numeric thresholds are provided, the script still collects the metadata and writes the output CSV.

### Test-Suite Validation Step
The repository also includes the auxiliary command [`validate-repository-tests.py`](tools/repository-screening/commands/validate-repository-tests.py) to post-process the generated repository validation CSV and verify whether each repository satisfies the automated test-suite criterion.

This second step:
* reads the existing CSV generated by the metadata validation stage;
* inspects the current contents of each GitHub repository on its default branch;
* detects testing framework evidence for Python (`pytest`, `unittest`) and Java (`JUnit`, `TestNG`);
* counts detected test cases and auxiliary test files;
* appends the columns `test_framework_detected`, `test_framework_evidence`, `test_case_count`, `test_files_count`, `test_validation_reasons`, `tests_approved`, and `test_collection_error`.

Approval in this step requires:
* framework evidence compatible with the repository language; and
* at least 500 detected test cases by default.

Example:

```powershell
python tools/repository-screening/commands/validate-repository-tests.py data/intermediate/repository-validation-results.csv `
  -o data/processed/repository-test-validation-results.csv `
  --min-test-cases 500
```

If the output CSV already exists, the script reuses rows that were previously collected without `test_collection_error` and retries only rows that failed. Use `--no-resume` to force a full collection.

To collect repositories in batches of 5, run one batch number at a time:

```powershell
python tools/repository-screening/commands/validate-repository-tests.py data/intermediate/repository-validation-results.csv `
  -o data/processed/repository-test-validation-results.csv `
  --min-test-cases 500 `
  --batch-size 5 `
  --batch-number 1
```

Then repeat with `--batch-number 2`, `--batch-number 3`, and so on. Rows outside the selected batch are kept in the output file, preserving any previous successful or failed collection results.

---

## 5. Evaluation Metrics

### SFL Performance
Based on the Confusion Matrix classification (True Positive, True Negative, False Positive, False Negative):
* Precision = TP / (TP + FP)
* Recall = TP / (TP + FN)
* F1-score = 2 × Precision × Recall / (Precision + Recall)
* **Ranking Metrics:** Absolute bug position, Top-$n$ inclusion (Top-5, 10, 20, 30), and *exam score* (percentage of code that must be inspected to find the fault).

### Coverage Metrics
* Percentage variation of statement/branch coverage compared between the full repository baseline and the time-restricted windows.

### Mutation Quality
* Number of generated, killed, and surviving mutants.
* **Mutation Score (ms):**
  * ms(P, T) = DM(P, T) / (M(P) - EM(P))
  *(Where DM is killed mutants, M is total generated mutants, and EM is equivalent mutants).*

### Computational Cost
* Execution time tracking (seconds/hours).
* Total volume of code entities and artifacts processed (e.g., total mutants generated vs. code lines ran).

---

## 6. Timeline & Milestones
The project is organized according to the following academic engineering roadmap:
* **April:** Initial study and comprehensive literature review.
* **May:** Dataset filtering, MSR criteria definition, and selection of the 30-50 target repositories.
* **June:** Tooling environment setup, local CLI configurations, and `PyDriller` automation baseline.
* **July:** Batch data collection, historical repository mining, and structured database population.
* **September:** Time window execution experiments (3, 6, 9, 12 months) and manual discovery of preliminary optimal thresholds.
* **November:** Machine Learning pipeline integration (ARIMA/SARIMA/Prophet forecasting) for dynamic threshold calculation.
* **November:** Final statistical data cross-examination, cost-benefit analysis, and Monograph writing.

---

## 7. Academic Context & Authors
* **Authors:** * Nicholas Sasaki Ogata
  * Rodrigo Leal Reis Morello
  * Vitor Thompson Borges
* **Advisor:** Prof. Dr. Higor Amario de Souza
* **Institution:** University of São Paulo (USP) — Escola Politécnica — Department of Computer and Digital Systems Engineering (PCS)
* **Target Year:** 2026
