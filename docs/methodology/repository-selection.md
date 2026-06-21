# Project Methodology and Progress

> Prefer the HTML version for day-to-day reading: [`website/methodology-and-progress.html`](../../website/methodology-and-progress.html).

This document records, incrementally, the methodology adopted in the project and what has been completed so far. The intention is to keep this material as a living document throughout the TCC development, adding new stages, decisions, partial results, and process adjustments as the project evolves.

## Purpose of this document

This file complements the main repository documentation with a more operational focus. It describes:

- the methodology applied to repository selection and evaluation;
- the objectives of each stage completed so far;
- the role of the Python script created to support metadata collection;
- the current state of the project, so future stages can be added without rewriting the history.

## Methodology used

The methodology adopted so far follows an incremental repository mining and validation approach. Instead of moving directly to the execution of testing, debugging, and fault localization tools, the project started by building a reliable base of candidate repositories. This was done in three main stages.

First, an initial prospecting step was carried out with LLM support to identify repositories potentially aligned with the study criteria. This stage was used as an initial search and screening mechanism, accelerating the identification of open-source Java and Python projects with the potential to compose the dataset.

Next, the candidate repositories went through an automated metadata validation stage using a Python script. The goal was to reduce subjectivity in the initial screening and transform the raw list of candidates into a more structured, verifiable, and reproducible base.

After that, the generated validation spreadsheet became the input of a second automated inspection stage focused specifically on the test-suite criterion. This additional step was introduced because metadata alone is not enough to objectively verify whether the repositories actually contain automated test suites in the volume required by the project.

This methodology preserves traceability between:

- the initial search for candidates;
- the criteria defined by the project;
- the metadata effectively collected;
- the evidence collected from the repositories' test suites;
- the approval or rejection decisions for each repository.

## Stages completed so far

### Stage 1: use of an LLM to search for candidate repositories

The first stage of the work consisted of using a language model to support the search for candidate repositories. The goal of this phase was to accelerate the initial discovery of projects compatible with the TCC scope, especially considering the following general filters:

- open-source projects;
- repositories with a lifetime longer than two years;
- recent development activity;
- predominance of Java or Python;
- presence of automated tests in relevant volume.

### Objective of the stage

The main objective of this stage was to build a preliminary list of repositories for later analysis. At this point, the LLM was used as an exploratory aid, not as the final validation mechanism. In other words, the output of this stage represents an initial set of candidates that still needs to be verified with objective data.

### Result of the stage

The result was the consolidation of an initial candidate list in tabular format, serving as input for the next automated stage.

## Stage 2: use of the Python script to collect and validate metadata

The second stage, which is the most recent one so far, consisted of using a Python script to retrieve metadata from the candidate repositories and support their objective validation.

### Objective of the stage

The objective of this stage was to transform the preliminary candidate list into a repository base with structured information, sufficient to verify adherence to the project criteria. This made it possible to replace part of the manual screening with an automated, repeatable, and auditable process.

### Description of the Python script

The main command is located at [`tools/repository-screening/commands/validate-repositories.py`](../../tools/repository-screening/commands/validate-repositories.py) and its purpose is to validate candidate repositories from an input CSV or TSV file, query metadata from GitHub, and generate an output file with the consolidated results.

In summary, the script:

- reads a list of candidate repositories from an exported spreadsheet;
- parses command-line arguments to define validation thresholds;
- queries repository metadata from GitHub;
- calculates derived attributes, such as project age and time since the last commit;
- records the collected data in a structured output;
- indicates rejection reasons when criteria are not met;
- continues processing even when an individual repository produces an error.

### Tools and components used

The current process uses the following technical resources:

- `Python` as the main automation language;
- `argparse` for the command-line interface;
- `csv` and `pathlib` for reading and writing tabular files;
- `GitHub CLI (gh)` to query the GitHub GraphQL API;
- a `GraphQL` query to retrieve repository and default branch data;
- helper modules in `tools/repository-screening/repository_validation/` to separate input reading, metadata collection, validation, and output row generation.

### Metadata currently collected

In the current implementation, the script collects or derives the following fields for each repository:

- repository name with owner;
- default branch;
- creation date;
- date of the last commit on the default branch;
- project age in years;
- number of months since the last commit;
- number of stars;
- number of commits on the default branch.

It also preserves input data such as name, URL, language, and candidate source, in addition to error fields and validation reasons.

### Validation criteria currently supported

The script already supports configurable thresholds for:

- minimum repository age in years;
- maximum time since the last commit in months;
- minimum number of stars;
- minimum number of commits on the main branch.

In addition, it checks whether the informed language belongs to the expected set (`python` or `java`) and whether the candidate source is among the currently expected sources (`github`, `defects4j`, or `bugsinpy`).

## Stage 3: automated validation of the test-suite criterion

The third stage consists of post-processing the validation spreadsheet generated in Stage 2 to verify whether each repository satisfies the project requirement related to automated tests.

### Objective of the stage

The objective of this stage is to replace subjective inspection of test presence with a reproducible and auditable procedure based on repository contents. More specifically, this stage verifies whether each repository:

- contains evidence of a testing framework compatible with its language;
- contains a sufficient number of detected test cases;
- can be approved or rejected according to an explicit and documented rule.

### Description of the Python script

The command responsible for this stage is located at [`tools/repository-screening/commands/validate-repository-tests.py`](../../tools/repository-screening/commands/validate-repository-tests.py). It reads the CSV generated in the metadata validation stage, inspects the current contents of each GitHub repository on its default branch, and appends objective test-related evidence to a new output file.

In summary, the script:

- reads the structured CSV generated by the previous stage;
- reuses the repository URL information and default branch when available;
- falls back to querying the default branch when the spreadsheet row does not contain it;
- lists the repository tree through `GitHub CLI (gh)`;
- selects only configuration files and candidate test files relevant to the repository language;
- downloads those files and extracts evidence of testing frameworks;
- counts detected test cases and auxiliary test files;
- records rejection reasons or collection errors without interrupting the processing of the remaining repositories.
- reuses previously successful output rows when the output CSV already exists, allowing failed rows to be retried without repeating all successful collections.
- supports batch execution, allowing the candidate list to be processed in smaller groups, such as five repositories at a time, to reduce API-rate-limit pressure.

### Tools and components used

This stage extends the automation pipeline with the following technical resources:

- `Python` as the main automation language;
- `csv` and `pathlib` for reading the previous spreadsheet and generating the enriched output;
- `GitHub CLI (gh)` to inspect repository trees and file contents through the REST API;
- helper modules in `tools/repository-screening/repository_validation/` dedicated to:
  - reading and writing the second-stage CSV;
  - retrieving repository trees and file contents;
  - detecting testing framework evidence;
  - counting test cases according to language-specific heuristics.

### Test-related fields currently collected

The test validation stage appends the following fields to the output CSV:

- `test_framework_detected`;
- `test_framework_evidence`;
- `test_case_count`;
- `test_files_count`;
- `test_validation_reasons`;
- `tests_approved`;
- `test_collection_error`.

### Validation rule currently adopted

At the current stage of the project, a repository satisfies the automated test criterion only when both conditions below are met:

- there is evidence of a testing framework compatible with the repository language;
- at least `500` test cases are detected.

The current heuristics are:

- for Python, detect `pytest` and `unittest` based on test-file naming conventions, test directories, imports, and configuration files such as `pyproject.toml`, `pytest.ini`, `tox.ini`, and `setup.cfg`;
- for Java, detect `JUnit` and `TestNG` based on conventional test paths and filenames, imports, annotations, and build configuration files such as `pom.xml`, `build.gradle`, and `build.gradle.kts`;
- count Python test cases from functions or methods named `test_*`;
- count Java test cases from methods annotated with `@Test`.

## What has been done so far

So far, the work completed in this front can be summarized as follows:

1. Definition of the general criteria for repository selection.
2. Use of an LLM to assemble an initial list of candidate repositories.
3. Organization of this list in tabular format for later processing.
4. Development of a Python script for candidate reading and automated metadata collection.
5. Structuring of initial validation rules to support candidate approval or rejection.
6. Generation of a structured output that can be reused in the next project stages.
7. Development of a second Python script to enrich the validation spreadsheet with objective test-suite evidence.
8. Definition of a reproducible approval rule for the test criterion based on framework detection and minimum test-case volume.

## Role of this documentation in the rest of the project

This document should continue to be updated throughout the project. At each new phase, the idea is to record:

- which stage was executed;
- what the goal of the stage was;
- which tools, scripts, or pipelines were used;
- which data were produced;
- which methodological decisions were made;
- how the stage connects to the following TCC phases.

This file therefore acts as an incremental history of the applied methodology, facilitating traceability, thesis writing, and reproducibility of the experimental process.
