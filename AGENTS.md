# AGENTS.md - AI Agents Context

This document serves as a context guide for AI agents configured to assist in development, automation, mining, and statistical analysis for the Final Course Project (TCC).

---

## 1. General Project Information
* **Title:** Temporal evaluation of software repositories for automated testing and debugging tasks
* **Authors:** Nicholas Sasaki Ogata, Rodrigo Leal Reis Morello, Vitor Thompson Borges
* **Advisor:** Prof. Dr. Higor Amario de Souza
* **Institution:** University of São Paulo (USP) - Polytechnic School - Department of Computer Engineering and Digital Systems (PCS)
* **Year:** 2026

---

## 2. Overview and Objective
The main objective of this work is to determine **commit time windows** (measured in months) to support and optimize the execution of software testing, debugging, and fault localization tools.

* **Time Window Definition:** Time interval used to select only the most recently modified code segments in the repository.
* **Main Hypothesis:** Restricting analysis to the most recent monthly time windows reduces the volume of code processed and computational cost of the tools, without significantly compromising result quality and effectiveness.
* **Problem to Solve:** In large-scale projects, the high volume of historical data increases computational cost and encourages false positives, reducing the precision of validation tools.

---

## 3. Focus Areas and Technology Stack
The project evaluates the hypothesis across three main automated testing and debugging tracks, applied in parallel to the **Java** and **Python** ecosystems:

### A. Spectrum-based Fault Localization (SFL)
Technique that uses test execution data to identify code segments prone to defects based on suspiciousness scores and statistical heuristics (Ochiai, Tarantula, and Jaccard).
* **Java tool:** Jaguar (Java Coverage Fault Localization Ranking - v2, CLI/Eclipse)
* **Python tool:** CharmFL

### B. Test Coverage
Maps which parts of the source code are executed by the test suite, focusing the analysis on the most recent segments.
* **Java tool:** JaCoCo (Java Code Coverage Library)
* **Python tool:** coverage.py

### C. Mutation Testing
Introducing syntactic changes (mutants) to test the robustness of the existing test suite (measuring killed vs. surviving mutants).
* **Java tool:** pitest
* **Python tool:** mutpy

### D. Software Repository Mining (MSR)
* **Primary tool:** `PyDriller` (Python). Used to clone/inspect Git repositories and extract structured historical data: commits, dates, authors, modified files, lines added, and lines removed.

### E. Machine Learning and Time Series
Predictive modeling to dynamically determine the ideal custom time window threshold for each project.
* **Algorithms:** ARIMA, SARIMA, and Prophet.

---

## 4. Dataset and Repository Selection Criteria
For the experiments, agents should assist in screening **30 to 50 Git repositories** using the following criteria:
1. Open source projects.
2. More than 2 years of lifetime.
3. Recent updates (commits) within a 6-month period.
4. Primarily developed in Java or Python.
5. Have hundreds or thousands of structured automated tests.

> ⚠️ **Restriction for the SFL track:** Fault localization requires prior knowledge of real defects for metric validation and confusion matrix assembly. Therefore, this track must use stable benchmark repositories:
> * **Defects4J** (for Java)
> * **BugsInPy** (for Python)

---

## 5. Evaluation Metrics and Success Targets

### SFL Metrics (Based on Confusion Matrix)
* **Elements:** True Positive (TP), True Negative (TN), False Positive (FP), False Negative (FN).
* **Formulas:**
  * Precision = TP / (TP + FP)
  * Recall = TP / (TP + FN)
  * F1-score = 2 × Precision × Recall / (Precision + Recall)
* **Ranking Metrics:** Absolute defect position, presence in the *top-n* (top-5, top-10, top-20, top-30), and *exam score* (% of code inspected until the defect is found).

### Coverage Metrics
* Variation in the percentage of code covered with and without the application of the temporal restriction.

### Mutation Metrics
* Count of generated mutants (M), killed mutants (DM), surviving mutants, and equivalent mutants (EM).
* **Mutation Score (ms):**
  * ms(P, T) = DM(P, T) / (M(P) - EM(P))

### Computational Cost Metrics
* Total execution time of the tools.
* Quantity of code elements and artifacts processed (e.g. generated mutants, ranked entities).

---

## 6. Project Rules
* Use `kebab-case` for project file and directory names.
* Keep code and file names in English.
* Adopt Conventional Commits for commit history:
  * `feat:` for new features
  * `fix:` for bug fixes
  * `docs:` for documentation
  * `chore:` for maintenance tasks
  * `refactor:` for refactoring changes
  * `test:` for tests
* Use commit messages in English.
* Name branches in English.
* Always create Pull Requests against the `main` branch.
* Submit PRs with a clear description, work scope, and review checklist.
* Keep the commit history clean and use meaningful commit messages.

---

## 7. Timeline and Deliverables

| Project Phase | Main ActivityE | Delivery Deadline |
| :--- | :--- | :--- |
| **Initial Study** | Literature review and core concepts. | April |
| **Criteria Definition** | Selection of 30 to 50 Git repositories and benchmarks. | May |
| **Tool Study** | Ecosystem setup and integration with `PyDriller`. | June |
| **Data Collection** | Batch extraction and automation of the historical dataset. | July |
| **Window Definition** | Testing and manual comparison of windows (3, 6, 9, 12 months). | September |
| **Dynamic Calculation** | ML implementation (ARIMA, SARIMA, Prophet). | November |
| **Thesis Writing** | Final comparative analysis and thesis writing. | November |

---

## AI Instruction Guidelines
1. **Batch Automation Focus:** Generated scripts for collection, testing, and mutation should anticipate automatic and scalable batch processing due to the large dataset volume.
2. **Environment Equivalence:** Always provide equivalent or integrated solutions for the Java (Maven/Gradle) and Python (pip/pytest) ecosystems.
3. **Integrity Preservation:** Ensure that temporal filters applied through `PyDriller` preserve the historical data correlation.
