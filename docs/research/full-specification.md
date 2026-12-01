# Temporal Evaluation of Software Repositories for Automated Testing and Debugging Tasks

**Authors:**  
Nicholas Sasaki Ogata  
Rodrigo Leal Reis Morello  
Vitor Thompson Borges  

**University of São Paulo – USP**  
**Polytechnic School**  
**Department of Computer Engineering and Digital Systems (PCS)**  

**Advisor:** Prof. Dr. Higor Amario de Souza  

São Paulo, SP  
2026

---

## Table of Contents

1. [Introduction](#1-introduction)  
2. [Theoretical Background](#2-theoretical-background)  
   1. [Mining Software Repositories](#21-mining-software-repositories)  
   2. [Spectrum-based Fault Localization (SFL)](#22-spectrum-based-fault-localization-sfl)  
      1. [Definition](#221-definition)  
      2. [Tools](#222-tools)  
      3. [Evaluation Metrics](#223-evaluation-metrics)  
   3. [Test Coverage](#23-test-coverage)  
      1. [Definition](#231-definition)  
      2. [Tools](#232-tools)  
      3. [Evaluation Metrics](#233-evaluation-metrics)  
   4. [Mutation Testing](#24-mutation-testing)  
      1. [Definition](#241-definition)  
      2. [Tools](#242-tools)  
      3. [Evaluation Metrics](#243-evaluation-metrics)  
3. [Project Stage Specification](#3-project-stage-specification)  
   1. [Initial Study](#31-initial-study)  
   2. [Definition of Criteria and Repository Search](#32-definition-of-criteria-and-repository-search)  
   3. [Study of Tools](#33-study-of-tools)  
   4. [Repository Data Collection](#34-repository-data-collection)  
   5. [Definition of Temporal Windows](#35-definition-of-temporal-windows)  
   6. [Dynamic Calculation of Temporal Windows Using Machine Learning](#36-dynamic-calculation-of-temporal-windows-using-machine-learning)  
   7. [Analysis of Obtained Results and Thesis Writing](#37-analysis-of-obtained-results-and-thesis-writing)  
   8. [Activity Schedule](#38-activity-schedule)  
4. [References](#references)

---

# 1. Introduction

Software Engineering can be defined as a systematic approach to software development, operation, and maintenance. To this end, this engineering discipline encompasses several areas of knowledge, such as requirements, construction, testing, and software maintenance (BOURQUE et al., 1999).

In this context, one area that has shown significant growth is Mining Software Repositories (MSR), in which the extraction and analysis of data from software code repositories can provide important information for identifying opportunities to improve software system development, as well as for solving challenging problems, such as defect identification and code reuse (HASSAN, 2008). Thus, when conducting studies based on MSR, researchers usually follow a general sequence of defined steps, which consist of selecting repositories that meet the desired requirements, extracting relevant data, and finally analyzing such data in order to draw conclusions for their research (VIDONI, 2022).

Repository data mining has already achieved several relevant results, including supporting the automation of defect prediction and identification tasks in code (HASSAN, 2008). However, its application to large-scale projects may be limited by the large volume of data present in repositories, which makes the extraction, processing, and analysis of historical information more complex. Techniques used in the context of software testing and debugging, such as Spectrum-based Fault Localization (SFL), mutation testing, and automated testing, may have high computational cost when executed over repositories with large amounts of code. In addition, analyzing a large volume of data may reduce the precision of the obtained results, since it increases the probability of including code sections that are less relevant to the investigated problem, which may contribute to the occurrence of false positives and make accurate defect identification more difficult.

Another essential stage in software development is the testing phase. This activity is defined as a dynamic practice within the Verification, Validation, and Testing (VV&T) set, whose main objective is to execute the program with specific inputs in order to verify whether the observed behavior matches the expected behavior (DELAMARO; MALDONADO; JINO, 2016). Thus, the goal is to reveal the presence of errors in the code during development. Testing and debugging activities may represent up to 75% of development costs (TASSEY, 2002). Therefore, this stage may become a bottleneck in large-scale projects, in which the amount of code to be tested is significant.

The objective of this work is to develop a study to determine temporal commit windows to support the execution of software testing, debugging, and defect localization tools. In this context, a temporal window corresponds to the time interval, measured in months, used to select only the most recently modified code sections in the repository that will be considered in the analysis. The central hypothesis of this work is that restricting the analysis to more recent monthly temporal windows can reduce the volume of processed code and, consequently, the computational cost of the tools, without significantly compromising the quality of the obtained results.

Therefore, the project aims to determine the most appropriate temporal limits, in number of months, to capture the subset of code most relevant to debugging and testing tasks, in order to maintain the effectiveness of these activities while achieving efficiency gains.

---

# 2. Theoretical Background

The study to determine critical temporal windows will be based on open-source repositories in the Java and Python programming languages. This choice is due to the greater availability of testing tools for these languages, considering the scope of the project. The application of this study aims to present results regarding the initial hypothesis in three automated testing and debugging fronts, which will be developed in parallel. These are: Spectrum-based Fault Localization (SFL), software test coverage, and mutation testing.

---

## 2.1. Mining Software Repositories

Mining Software Repositories (MSR) is an area of Software Engineering focused on extracting and analyzing historical data from code repositories, version control systems, defect trackers, and other sources related to the development process. Its objective is to transform these data into useful information for understanding project evolution, supporting decision-making, and identifying patterns that contribute to improving software quality (HASSAN, 2008).

In the context of this work, MSR constitutes the theoretical basis that enables the definition and analysis of the temporal windows used in the experiments. From repository history, it will be possible to identify which files and code sections were modified within specific time intervals, allowing the analysis to be restricted to the most recent parts of the system. This approach is relevant because MSR studies usually follow a process involving repository selection, extraction of relevant historical data, and subsequent analysis of these data with the objective of answering specific research questions (VIDONI, 2022).

The use of MSR in this project contributes to data collection and serves as the methodological foundation for the proposed temporal scope optimization. Based on information extracted from the history of commits, authors, and modified files, the project seeks to investigate whether delimiting monthly temporal windows can reduce the volume of analyzed code and the computational cost of the employed tools, without significantly compromising the quality of the results obtained in the fronts of defect localization, test coverage, and mutation testing.

---

## 2.2. Spectrum-based Fault Localization (SFL)

### 2.2.1. Definition

SFL is a defect detection technique that seeks to automate code debugging by using test execution data to identify which parts of a program are more likely to contain defects (MALDONADO; DELAMARO; VINCENZI, 2018). It takes as input a set of executed tests and information about which code elements were covered by each test. This technique assumes that code elements that appear more frequently in failing tests are more suspicious than the others; therefore, classification is based on the calculation of suspiciousness scores for each element. In this context, the ranking of code elements uses heuristics or metrics that seek to detect errors based on statistical correlations. As output, SFL produces a list of program entities ordered according to their calculated suspiciousness level. The elements at the top of this list are the most likely candidates to contain defects. Tools such as Jaguar improve developer interaction because they provide color-based code visualization, highlighting suspicious sections and allowing direct navigation to these points (RIBEIRO et al., 2018).

In general, the operation of SFL can be described in three main steps. First, the program’s test suite is executed, and for each test, the covered code elements, such as lines, methods, or instructions, are recorded. Then, this information is related to the result of each test, that is, whether it passed or failed. For each covered element, a suspiciousness score is calculated using a statistical heuristic, producing as output a ranked list of program elements. The elements positioned at the top of this list are considered the most likely candidates to contain defects.

As a simplified example, consider three code elements, `e1`, `e2`, and `e3`, and three executed tests, `t1`, `t2`, and `t3`. Suppose that `t1` and `t2` fail and that `t3` passes. Also consider that `e1` is executed in `t1` and `t2`, `e2` is executed in `t2` and `t3`, and `e3` is executed only in `t3`. In this scenario, `e1` tends to receive higher suspiciousness, because it appears only in failing tests. Element `e2` tends to receive intermediate suspiciousness, since it appears in both a failing test and a passing test. Element `e3`, in turn, tends to receive low suspiciousness, because it is associated only with a successful test. The calculation of this score depends on the adopted heuristic. Among the best-known heuristics are Ochiai, Tarantula, and Jaccard. In general, all of them use information about how frequently each element is executed in failing and passing tests. The Ochiai heuristic measures the similarity between the occurrence of a code element and the occurrence of failures; the Tarantula heuristic compares the proportion of executions of the element in failing tests with its proportion of executions in passing tests; and the Jaccard heuristic relates the number of failing tests that execute the element to the total number of relevant executions of that element. Although they produce different values, these heuristics have the same objective: assigning higher suspiciousness to the elements most associated with the observed failures (RIBEIRO et al., 2018).

Therefore, in this front, based on the expected results of this project, the objective is to reduce the volume of code analyzed by this technique in order to reduce false positives, increase accuracy, and obtain computational efficiency gains.

---

### 2.2.2. Tools

For this track, the Jaguar tool will be used for the Java language and CharmFL for the Python language.

Jaguar (*Java Coverage Fault Localization Ranking*) is an open-source tool for debugging Java programs that implements the SFL technique. It collects test execution data and generates an ordered list of program elements considered suspicious of containing defects, assigning each element a suspiciousness score. In the context of this work, Jaguar will be used to execute the SFL technique on selected Java repositories, allowing comparison between the results obtained from analyzing the complete repository and those obtained from analyzing only the code sections selected by a monthly temporal window. From its output, metrics such as precision, recall, F1-score, defect position in the ranking, top-n measures, exam score, and the computational cost associated with tool execution will be analyzed. Jaguar was developed by professors and researchers from the University of São Paulo (USP) (RIBEIRO et al., 2018) and is currently in its second version, being usable both through the command line and through integration with the Eclipse IDE (SAEG, 2025).

CharmFL is a defect localization tool designed specifically for the Python ecosystem. Similarly to Jaguar, it analyzes the execution of unit tests to build ranked lists of code elements, such as statements, methods, and classes, based on their suspiciousness levels (SARHAN et al., 2021). In this project, CharmFL will be applied to selected Python repositories in order to compare defect localization performance when applied to the complete repository and when applied only to code sections covered by the defined monthly temporal window. Its results will be used to assess the ability of the proposed strategy to reduce the analyzed scope without significantly compromising the quality of defect detection, considering metrics equivalent to those used for Jaguar, as well as the computational cost of its execution.

---

### 2.2.3. Evaluation Metrics

In the context of SFL, metrics based on the confusion matrix will be used to evaluate the results obtained when using different defined temporal windows. The analyzed elements will be classified as:

- **True Positive (TP):** code sections with defects that were classified as defective.
- **True Negative (TN):** code sections without defects that were not classified as defective.
- **False Positive (FP):** code sections without defects that were classified as defective.
- **False Negative (FN):** code sections with defects that were not classified as defective.

Thus, the goal is to minimize the number of false positives (FP) and, if possible, increase the number of true positives (TP). To relate these two measures, the precision equation is used: the closer the precision value is to 1, the smaller the number of code sections classified as false positives. In other words, this metric measures the proportion of sections classified as defective that actually contain defects.

$$
Precision = \frac{TP}{TP + FP}
$$

In addition to precision, recall will be used. Recall measures the proportion of truly defective sections that were correctly identified and can be calculated using the following equation. This metric is relevant for verifying whether reducing the temporal scope does not compromise the technique’s ability to locate existing defects in the code.

$$
Recall = \frac{TP}{TP + FN}
$$

Finally, the F1-score will be used, which corresponds to the harmonic mean between precision and recall. This metric enables a balanced evaluation of the technique’s performance by simultaneously considering the reduction of false positives and the ability to identify real defects.

$$
F1 = 2 \cdot \frac{Precision \cdot Recall}{Precision + Recall}
$$

As a complementary metric, the ordered lists generated by the SFL tools will also be analyzed. Since these tools use rankings of code elements with their respective suspiciousness levels, the evaluation will be based on the probability of defect assigned by the tools, called the score, and on the position occupied by actually defective elements within the list. Thus, metrics such as the absolute position of the defect in the ranking, the presence of the defect among the first suspicious elements, top-n, such as top-5, top-10, top-20, and top-30, and the percentage of code that needs to be analyzed until the defect is found, measured by the exam score, will be analyzed. These metrics allow a more practical and detailed assessment of tool usefulness, as they indicate the level of inspection required to locate the real defect.

---

## 2.3. Test Coverage

### 2.3.1. Definition

Software testing is an important part of project development whose objective is to evaluate product quality and reduce the risks of failure in production environments. In a large and old project in operation, previously developed code sections generally already have several programmed tests, in addition to having already been directly tested in production. However, when developing new code sections, it is necessary to ensure that new modules and components are properly tested before entering production. Therefore, in this front, the objective of this work is to reduce the code analyzed by test coverage tools in order to focus on the most recent sections and verify whether they are covered by tests.

---

### 2.3.2. Tools

To evaluate software test coverage, the JaCoCo tool will be used for the Java language and coverage.py for the Python language.

JaCoCo (*Java Code Coverage*) is an open-source library aimed at measuring code coverage in Java applications. It is used to generate detailed reports indicating which parts of the source code were exercised during test execution (ECLIPSE, 2025).

coverage.py is a tool for measuring code coverage in the Python language, monitoring programs to identify which parts of the source code were executed and which were ignored during a test suite run (BATCHELDER, 2026).

In the context of this work, both tools will be used to measure test coverage in the selected Java and Python repositories, respectively, allowing comparison between the results obtained when considering the complete repository and when considering only the code sections selected by a temporal window. Thus, with the use of these libraries, the goal is to evaluate whether temporal scope reduction makes it possible to focus the analysis on the most recent sections of the code without significantly compromising test coverage.

---

### 2.3.3. Evaluation Metrics

To evaluate test coverage within the specified temporal windows, the direct output of the tools will be used, which indicates the percentage of code covered by the tests. Thus, it will be possible to perform a comparison by analyzing test coverage over the complete repository and over the temporally delimited repository.

---

## 2.4. Mutation Testing

### 2.4.1. Definition

Mutation testing is a “white-box” software testing technique, meaning that the internal structure of the code is known, used to evaluate the effectiveness and quality of a test suite (DELAMARO; MALDONADO; JINO, 2016). This evaluation is performed through the generation of mutants, which consist of modified versions of the original program obtained by applying mutation operators that introduce small syntactic changes into the code in order to simulate programming defects. These changes may include, for example, replacing relational, arithmetic, or logical operators, as well as changing constant values, Boolean values, or method calls.

After mutants are generated, the test suite is executed on each of these modified versions of the original program. When at least one test fails for a given mutant, that mutant is classified as killed, indicating that the tests were able to detect the change made. On the other hand, when a mutant is not detected by the tests, it is classified as surviving, which may indicate that the test suite is insufficient to detect that type of change. Thus, the effectiveness of the test suite can be evaluated by its ability to kill mutants, while its quality can be analyzed by the proportion of detected mutants and by the type of mutants that remain surviving.

In addition, some mutants may be equivalent to the original program, meaning that although they contain changes, they do not produce observable changes in program behavior. In such cases, these mutants should not be considered failures of the test suite and should be treated separately in the evaluation metrics.

One of the main problems of this technique is its high computational cost, especially in repositories with a large volume of code. This occurs because each generated mutant corresponds to a new modified version of the original program, over which the test suite must be executed again. Therefore, as the amount of analyzed code increases, the number of generated mutants also tends to increase, which raises execution time and demand for computational resources. In large-scale scenarios, this process may even become financially costly, depending on the infrastructure required for its execution. This front seeks to investigate whether delimiting a temporal scope for selecting code sections eligible for mutation can reduce the cost of applying mutation tests without significantly compromising the test suite’s ability to detect simulated defects.

Thus, the goal is to compare the application of the mutation technique to the complete repository with its application only to the sections selected from the defined temporal window, evaluating the impacts on metrics such as the number of killed mutants, surviving mutants, and mutation score.

---

### 2.4.2. Tools

The independent mutation track uses PIT 1.24.0 for Java and Cosmic Ray 8.7.0
for Python, with separate selected native operator profiles. MutPy belongs to
the historical integrated pilot and is not an active tool or fallback. The
[mutation protocol](../tracks/mutation/protocol-pt-br.md) defines the
methodology; the [operation guide](../../tools/mutation-analysis/README.md)
documents the independent CLI. The same anchor SHA, full original suite,
dependencies, image and profile are used for `full` and the 3, 6, 9 and 12-month
windows. Only the eligible production-file filter changes, before native
mutation generation and execution. Profiles and real candidates require
qualification; parser fixtures and local or native fixture checks do not grant it.

---

### 2.4.3. Evaluation Metrics

To evaluate test quality through mutation testing, the mutation score can be used (DELAMARO; MALDONADO; JINO, 2016). Considering a program `P` and a test suite `T`, this metric can be defined by the following equation:

$$
ms(P,T) = \frac{DM(P,T)}{M(P) - EM(P)}
$$

Where:

- **DM(P,T):** number of killed mutants, that is, mutants detected by the test suite `T`;
- **M(P):** total number of generated mutants;
- **EM(P):** number of mutants equivalent to `P`.

The theoretical equivalence-adjusted formula above remains a reference. In
the independent mutation protocol, `EM(P)` is unknown (`null`), and no adjusted
score or automatic equivalence estimate is produced. The raw score is
`killed / (killed + survived + uncovered)`, or undefined when the denominator
is zero. Mutant timeouts, invalid, error and excluded outcomes remain separate
and outside that denominator; uncovered requires native evidence. Command
timeout makes a condition incomplete. Cosmic Ray timeout normalization requires
the authorized structured per-job observer evidence, never stdout text.
Survival alone proves neither equivalence nor a test gap.

Temporal reports compare structural mutant identities within each project,
showing killed/surviving mutants retained or lost and status changes alongside
time savings. Empty scopes have no score or measured duration. Official
measurement uses one complete execution per distinct nonempty source selection,
including full. Identical source selections share one measurement. Runtime and
mutant classifications are single observations, without a variability estimate.
Development uses one repetition and is explicitly non-official. Java and Python
scores are reported separately, without a universal acceptance threshold.

---

# 3. Project Stage Specification

## 3.1. Initial Study

This first stage, which is already under development, consists of studying and reading articles and documents related to the theoretical aspects addressed in this work, such as Mining Software Repositories, defect localization via SFL, software testing, test coverage, and mutation testing.

---

## 3.2. Definition of Criteria and Repository Search

Next, it is necessary to search for the repositories that will be used as the study basis for applying temporal scope optimization to the automation tasks described previously. For this study, a set of 30 to 50 Git repositories will be selected. To this end, the chosen repositories must meet the following requirements:

- Be open-source projects;
- Have a lifetime greater than 2 years;
- Present recent updates within a period of 6 months;
- Have code mostly developed in Java or Python;
- Present hundreds or thousands of automated tests.

It is important to highlight that applying the SFL technique requires prior knowledge of the defects in the project being studied. This information is essential for evaluating the resulting metrics, since, in addition to allowing the ranking of detected defects to be analyzed, it also makes it possible to identify false positives and build the confusion matrix. Therefore, specifically for the repositories used in this front, the following requirement must be met:

- Be open-source projects;
- Present known defects.

In this context, examples include the Defects4J repositories for the Java language (JUST; JALALI; ERNST, 2014) and BugsInPy for the Python language (WIDYASARI et al., 2020), which serve as benchmarks for validating the temporal optimization of the tools.

---

## 3.3. Study of Tools

In this stage, the focus will be on studying the tools presented in subsections 2.2.2, 2.3.2, and 2.4.2, with the objective of understanding their operation, inputs and outputs, limitations, and form of application in the context of the study proposed in this work. This analysis will be important for defining how each tool will be integrated into the experiments and how the results produced by them can be compared when considering the complete repository and the code sections delimited by monthly temporal windows.

In addition to these tools, PyDriller will also be used, a Python library focused on Mining Software Repositories (MSR), which allows structured extraction of historical data from Git repositories, such as commits, authors, modified files, and code metrics. In the context of this work, PyDriller will be employed to support the collection and organization of the data necessary for defining and analyzing the temporal windows used in the experiments.

The use of PyDriller in this work will initially occur through cloning or accessing the selected repositories and extracting their historical versioning data. From this, information such as commit dates, authors, modified files, number of added and removed lines, and modification frequency in specific code sections will be collected. These data will be organized into a structured database to allow analysis of the temporal evolution of the repositories. As a result, it will be possible to define monthly temporal windows, identifying which files or code sections were modified in each analyzed interval. Thus, PyDriller will be used as support to delimit the subset of code that will be submitted to the defect localization, test coverage, and mutation testing tools in each experiment.

Repository-controlled commands, including dependency installation, build,
tests, coverage, mutation testing, and fault-localization collection, must run
in reproducible OCI containers rather than directly on the host. Images are
identified by immutable digests and executions use non-root users, disposable
workspaces, explicit resource limits, controlled mounts, and no host
credentials or container-runtime socket. Network access is restricted to a
recorded dependency-preparation stage; accepted experimental executions use a
verified dependency bundle with networking disabled. The pilot uses its CLI,
immutable manifests, and artifacts as orchestration state without requiring a
database-backed service.

Each planned tool/window condition may retain multiple failed or diagnostic
attempts, but only one validated attempt can become its official result. Tool
completion, normalization, validation, and acceptance are separate recorded
states. Final datasets reference both the planned condition and the accepted
attempt, preventing retries or partially processed artifacts from entering the
analysis.

The preceding attempt rule describes the historical integrated pilot. The
independent mutation track uses one execution per distinct source selection for
official conditions; development is optional. Its immutable per-project evidence
and rebuildable reports follow the mutation protocol, without resuming or
overwriting partial sessions.

For the historical integrated pilot, execution completion and main-study
readiness were separate decisions. The pilot could be execution-complete after
every planned condition reached an
accepted or documented terminal state, including blocked or invalid tracks.
The original integrated main experiment required a `go` decision only when
pilot execution was complete and all required Java and Python coverage,
mutation, and SFL tracks were validated. A blocked or invalid required track
produced `no-go` until the affected stage passed or a formal research-protocol
amendment defined and validated a changed study.

That integrated `go`/`no-go` gate does not govern the independent mutation
track. Mutation does not wait for coverage or SFL; it requires its own frozen
environment, complete original suite, native profile/candidate qualification
and Java/Python end-to-end development proof. Official collection needs a
subsequent explicit task. No profile is currently research-qualified by the
fixture evidence, and scientific validation remains pending.

---

## 3.4. Repository Data Collection

With the repositories defined and the tools studied, the stage of collecting historical data from the selected projects will begin. In this stage, information mainly related to the repositories’ versioning history will be extracted, such as commits, dates, authors, modified files, and number of added and removed lines in each modification. The objective of this collection is to build a structured database that allows analysis of the temporal evolution of each project and identification of the code sections that were modified in different time intervals.

This database will be used as support for defining monthly temporal windows and selecting the code sections that will be considered in the defect localization, test coverage, and mutation testing experiments. Thus, it will be possible to compare the results obtained from analyzing the complete repository with those obtained from the analysis restricted to the sections modified in each temporal window.

Since the number of analyzed repositories will be significant, this process will be carried out in an automated manner, with the support of programs developed to collect, organize, and store the data extracted from the repositories. The expectation is to ensure greater scalability, agility, and reproducibility of the experiments.

---

## 3.5. Definition of Temporal Windows

This stage is one of the most important parts of the work, because it is where the temporal windows that will serve as the basis for the experiments will be defined and evaluated. In this project, a temporal window corresponds to a time interval, measured in months, used to select the files or code sections that underwent the most recent modifications in the repository. The definition of these windows will be made based on the analysis of collected historical data, considering different monthly intervals, such as the last 3, 6, 9, and 12 months.

For each defined temporal window, the code sections modified within the corresponding interval will be identified, and only this subset will be submitted to the defect localization, test coverage, and mutation testing tools. Then, the obtained results will be compared with those produced from the analysis of the complete repository, in order to verify to what extent scope reduction influences the quality metrics and computational cost of the experiments.

From this comparison, it will be possible to manually determine a balance point between reducing the volume of analyzed code and maintaining the quality of the results. This point will be considered the preliminary optimal point for each repository, that is, the monthly temporal window that provides computational efficiency gains without significantly compromising the performance of the evaluated tools and the final test results. Thus, this stage will allow an initial conclusion regarding the work’s hypothesis and will serve as the basis for the subsequent stage of dynamic temporal window calculation.

---

## 3.6. Dynamic Calculation of Temporal Windows Using Machine Learning

This phase consists of applying machine learning techniques and time series models to automate the search for the percentage of code used depending on the analyzed repository, since this threshold is expected to vary for each project according to its details and peculiarities, which will be confirmed in the previous phase based on the obtained results. Therefore, if the initial hypothesis is confirmed, this stage seeks to consolidate the research results in the form of a tool capable of calculating the ideal testing temporal window for any repository, based on characteristics extracted from its history, such as commit frequency, number of changes, and behavior of the metrics observed in previous experimental stages.

Among the algorithms that may be used in this stage are ARIMA (*AutoRegressive Integrated Moving Average*), SARIMA (*Seasonal AutoRegressive Integrated Moving Average*), and Prophet. ARIMA is a statistical model used to analyze and forecast the behavior of time series based on past values and variation patterns over time. SARIMA extends ARIMA by incorporating seasonal components, being suitable for series that present periodic behavior. Prophet is a time series forecasting model designed to flexibly handle trends, seasonality, and variations over time, facilitating the modeling of historical data with nonlinear behavior. In this work, such algorithms may be evaluated as alternatives to estimate, from the evolution history of each repository, which monthly temporal window tends to provide the best balance between computational cost and result quality.

---

## 3.7. Analysis of Obtained Results and Thesis Writing

After the experiments are executed, the obtained results will be analyzed in order to verify whether restricting the temporal scope of the analyzed code contributes to reducing the costs of software debugging and testing tasks without significantly compromising the quality of the results. To this end, the collected data will be organized and compared with the results obtained from analyzing the complete repository, considering the metrics defined for each project front.

In the fault localization front, metrics such as precision, recall, F1-score, defect position in the ranking, top-n measures, and exam score will be analyzed. In the test coverage front, the variation in coverage obtained with and without temporal restriction will be observed. In the mutation testing front, indicators such as number of generated mutants, number of killed mutants, number of surviving mutants, and mutation score will be compared. In addition, the computational costs associated with experiment execution will also be considered. These costs will be evaluated by measuring execution times, the number of code elements analyzed, and, when applicable, the number of artifacts processed by each tool, such as generated mutants or ranked entities, allowing comparison between the cost of the complete analysis and that of the analysis restricted to the temporal scope.

Based on these results, the data will be interpreted in light of the work’s hypothesis, seeking to understand to what extent the proposed strategy enables optimization of the execution of the evaluated tools. Finally, the thesis will be written, containing the consolidation of the theoretical background, adopted methodology, performed experiments, and results analysis, followed by the final revision of the text.

---

## 3.8. Activity Schedule

The following table presents the project stages and their respective estimated delivery deadlines.

| Stage | Delivery deadline |
|---|---|
| Initial Study | April |
| Definition of Criteria and Repository Search | May |
| Study of Tools | June |
| Repository Data Collection | July |
| Definition of Temporal Windows | September |
| Dynamic Calculation with Machine Learning | November |
| Analysis of Results and Thesis Writing | November |

---

# References

BATCHELDER, N. *Coverage.py*. 2026. Available at: <https://coverage.readthedocs.io/en/7.13.4/>. Accessed on: Mar. 15, 2026.

BOURQUE, P. et al. The guide to the software engineering body of knowledge. *IEEE Software*, v. 16, n. 6, p. 35–44, 1999.

DELAMARO, M. E.; MALDONADO, J. C.; JINO, M. *Introdução ao Teste de Software*. 2nd ed. Rio de Janeiro: Elsevier Editora Ltda, 2016. Accessed on: Mar. 15, 2026.

ECLIPSE. *JaCoCo: Java Code Coverage Library*. 2025. Available at: <https://www.eclemma.org/jacoco/>. Accessed on: Mar. 15, 2026.

HASSAN, A. E. The road ahead for mining software repositories. In: *2008 Frontiers of Software Maintenance*. [S.l.: s.n.], 2008. p. 48–57.

JUST, R.; JALALI, D.; ERNST, M. D. Defects4J: a database of existing faults to enable controlled testing studies for Java programs. In: *Proceedings of the 2014 International Symposium on Software Testing and Analysis*. New York, NY, USA: Association for Computing Machinery, 2014. (ISSTA 2014), p. 437–440. ISBN 9781450326452. Available at: <https://doi.org/10.1145/2610384.2628055>. Accessed on: Apr. 7, 2026.

MALDONADO, J. C.; DELAMARO, M. E.; VINCENZI, A. M. R. *Automatização de Teste de Software com Ferramentas de Software Livre*. 1st ed. Rio de Janeiro: Elsevier, 2018. ISBN 9788535288162.

RIBEIRO, H. L. et al. Jaguar: A spectrum-based fault localization tool for real-world software. In: *2018 IEEE 11th International Conference on Software Testing, Verification and Validation (ICST)*. [S.l.: s.n.], 2018. p. 404–409.

SAEG. *Jaguar2*. 2025. Available at: <https://github.com/saeg/jaguar2>. Accessed on: Mar. 15, 2026.

SARHAN, Q. I. et al. CharmFL: A fault localization tool for Python. In: *2021 IEEE 21st International Working Conference on Source Code Analysis and Manipulation (SCAM)*. [S.l.: s.n.], 2021. p. 114–119.

TASSEY, G. *The Economic Impacts of Inadequate Infrastructure for Software Testing*. 2002. RTI Project, 7007(011).

VIDONI, M. A systematic process for mining software repositories: Results from a systematic literature review. *Information and Software Technology*, v. 144, p. 106791, 2022. ISSN 0950-5849. Available at: <https://www.sciencedirect.com/science/article/pii/S0950584921002317>.

WIDYASARI, R. et al. BugsInPy: a database of existing bugs in Python programs to enable controlled testing and debugging studies. In: *Proceedings of the 28th ACM Joint Meeting on European Software Engineering Conference and Symposium on the Foundations of Software Engineering*. New York, NY, USA: Association for Computing Machinery, 2020. (ESEC/FSE 2020), p. 1556–1560. Available at: <https://doi.org/10.1145/3368089.3417943>. Accessed on: Apr. 7, 2026.
