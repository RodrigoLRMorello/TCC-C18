# Project inputs

The [44-project campaign preparation](campaign-2026-10-31/README.md) contains the
full inventory, all anchors at the common cutoff, inspected build groups and
pending batch models. Use its anchor-selection.json for the complete corpus;
the two-project selection below remains preserved as the earlier record.

Project JSON files contain configuration; matching directories contain standalone
Docker build inputs, not experiment results. Source archives use Git LFS. HTTPX
retains the validated pilot recipe. Commons CSV, Jinja, Commons Codec, Werkzeug,
Commons Text and FastAPI are being prepared at the campaign anchors; consult the
campaign record for their actual verification state before dispatch.

The worker clones the target and fixes its anchor. Build contexts prepare the
dependencies separately from that checkout. HTTPX keeps a pinned HTTPcore cleanup
adaptation, its source patch and regression checks. The three Commons recipes
preserve each original POM and add PIT 1.24.0 with the JUnit 5 plugin 1.2.3 in
pit-pom.xml. Original dependencies, Surefire settings and upstream exclusions
remain intact. The class and test named in each Dockerfile are a dependency-cache
warmup using PIT dry-run mode. The original suite also runs during the image
build; these warmup arguments do not restrict official mutation scope or tests.

Commons Text has three authorized [method-level test adaptations](commons-text/README.md):
one memory stress test and two external DNS/HTTPS tests. Its wrapper supplies
local hostname resolution to the JVM while keeping Docker networking disabled.
The same patches and resolver apply before baseline and PIT; all other tests
and production sources remain unchanged. The build context preserves patches,
hashes, helper and justification for reproduction.

Each new recipe records its source URL, selected SHA and archive SHA-256 in
source.json. Archives contain the exact GitHub source version; Docker strips the
single top-level archive directory. Python recipes install requirements.lock,
which freezes the upstream test group and Cosmic Ray 8.7.0, then build the target
with its declared backend. upstream-requirements.txt records the upstream uv.lock
export. The source .pth file points imports at the worker checkout, including
during mutation. No host Python dependencies are installed by these recipes.

Jinja and Werkzeug use the default pytest suite declared by each project.
FastAPI retains both tests/ and scripts/tests/ and PYTHONPATH=docs_src from its
test script, including the test dependency group and the all extra from CI.
Its config uses -n 0 to serialize pytest instead of upstream -n auto; this changes
parallelism, without dropping test directories or adding a new test exclusion.
The same command is frozen for all windows. Build/baseline/qualification evidence
is technical preparation; it is not a new official collection or acceptance.

Python configurations specify the timeout for the complete test command per
mutant. Java uses PIT's native test timeout, with factor 1.25 and constant
4,000 ms, for Maven and Gradle. Baseline and native-stage timeouts remain separate.
Freeze the applicable settings across each project's temporal windows. Existing
snapshots and archived attempts retain their original settings; changed controllers
or configurations require fresh preparation and qualification before collection.
Timeouts are inconclusive and do not prevent memory exhaustion.

The configurations use repository as a portable checkout placeholder. Batch
freezing resolves it inside the worker workspace. Config files remain outside
build contexts so that package capture has unambiguous input paths. Use a fresh
batch identity and output for each independent collection.

[anchor-selection.json](anchor-selection.json) records the common cutoff
2026-10-31T19:41:33+00:00 and the default-branch anchors resolved through Git.
HTTPX remains at b5addb64f0161ff6bfe94c124ef76f6a1fba5254; Commons CSV selects
b34eae57d98f48824794f42de504f0a13b19ec9f. Batch start applies this record to its
frozen configs through --anchors. Commons CSV's source archive, POM and config now
follow the newly selected SHA; the sealed pilot packages remain unchanged. This
selection and the local environment preparation have not triggered new EC2 runs.

The observed default-branch commit dates are 2026-02-23 for HTTPX and 2026-10-31
for Commons CSV. A common cutoff does not imply commits on the same day, nor
does anchor selection re-evaluate the dataset's screening criteria.
