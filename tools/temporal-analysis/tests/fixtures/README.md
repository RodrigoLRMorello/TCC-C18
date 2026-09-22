# Test fixtures

Documents used only by the tests of this package. All of them are fictitious,
except the Java coverage environment described at the end.

They are **not** qualified profiles. Versions (`0.0.0-fixture`), commands
(`fixture-command`, `fixture-benchmark`), URLs (`example.invalid`) and native
tokens are invented, the referenced recipes, schemas and catalogs do not exist,
and no evidence backs them. The implementation plan (task T02) requires that
fictitious scientific examples are identified as fixtures and never presented as
qualified profiles.

Real profiles of the candidate families, with verified versions, commands and
evidence, are delivered by the integration tasks (T10 and T12 to T19) and by the
qualification (T21).

| File | Document |
|---|---|
| `profiles/java-project-profile.json` | Project profile with one coverage, one mutation and one SFL tool |
| `manifests/manifest-qualified.json` | Qualified manifest written by `../manifest_fixtures.py` |
| `manifests/manifest-locked.json` | Locked manifest with the 30 conditions, written by `../manifest_fixtures.py` |
| `records/attempt-condition.json`, `records/attempt-qualification.json` | Attempt of an official condition and of a qualification proof |
| `records/native-exit.json` | Native exit receipt |
| `records/result-completed.json`, `records/result-without-native-start.json` | Completed result, and a technical failure before the native process started |
| `records/decision-request-environment-correction.json` | Environment correction request without a decision (pending) |
| `records/decision-request-pilot-go.json`, `records/decisions.json` | Go confirmation request and its approval |
| `records/history-evidence.json` | How the temporal scopes of a unit were mined |
| `inventories/*.json` | Coverage, test, entity and ground-truth inventories, operator catalog and mutation opportunities |
| `csv/*.csv` | One canonical example of each of the eight CSV datasets, written by hand |
| `oci/fixture.Dockerfile` | Minimal environment recipe used only by the container tests |

After changing `../manifest_fixtures.py`, rewrite the manifests from the
repository root with `python tools/temporal-analysis/tests/manifest_fixtures.py`.

The Git repositories of the history tests are not stored here: `../git_fixtures.py`
builds them in temporary folders, from snapshots declared in the tests.

## Java coverage environment (task T07)

`java-coverage/` is **verified**, not fictitious: it runs the small Java fixture
repository of `../java_fixture.py` under JaCoCo 0.8.15. That repository is a
test fixture and never a candidate of the real queues.

| File | Content |
|---|---|
| `java-coverage/recipe/java-coverage.Dockerfile` | Temurin 21 image and the JaCoCo and JUnit jars, each pinned by digest or SHA-256 |
| `java-coverage/recipe/coverage.sh` | Driver: compiles, runs the whole suite under the agent and writes the native artifacts |
| `java-coverage/jacoco-tool-profile.json` | Tool profile of JaCoCo for the fixture |
| `java-coverage/jacoco-report-1.1.dtd` | Official DTD of the JaCoCo XML report (EPL-2.0), copied unchanged from the jar |
| `java-coverage/native/baseline/` | Real baseline output: report, execution data and JUnit report |
| `java-coverage/native/probe/` | Real restricted probe of `Recent.java`: only its class was instrumented |
| `java-coverage/native/outer/` | Real run filtered to `Outer.java` and its nested classes |
| `java-coverage/.gitattributes` | Keeps LF in the recipe and the native examples byte for byte |

## Python coverage environment (task T10)

`python-coverage/` is **verified** as well: it runs the small Python fixture
repository of `../python_fixture.py` under coverage.py 7.16.1. That repository
has the dates of the Java one, so both produce the same five windows, and it is
never a candidate of the real queues.

| File | Content |
|---|---|
| `python-coverage/recipe/python-coverage.Dockerfile` | Python 3.12 image pinned by digest; every wheel installed with its SHA-256 |
| `python-coverage/recipe/requirements.txt` | coverage.py, pytest and their transitive dependencies, pinned by version and hash |
| `python-coverage/recipe/coveragerc` | Frozen configuration: branch measurement, relative paths and the exclusion pattern |
| `python-coverage/recipe/coverage.sh` | Driver: runs the whole suite, with `--source` in the baseline and `--include` in a restricted run |
| `python-coverage/coverage-py-tool-profile.json` | Tool profile of coverage.py for the fixture |
| `python-coverage/coverage-py-json-3.schema.json` | The JSON report format the adapter relies on; coverage.py publishes no schema |
| `python-coverage/native/baseline/` | Real baseline output: report, measured files and JUnit report |
| `python-coverage/native/probe/` | Real restricted probe of `recent.py`: only that file was collected |
| `python-coverage/native/window9/` | Real run filtered to the nine-month window; `tiny.py` is absent because the suite never imports it |
| `python-coverage/.gitattributes` | Keeps LF in the recipe and the native examples byte for byte |
