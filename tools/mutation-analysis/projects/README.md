# Project inputs

[httpx.json](httpx.json) and [commons-csv.json](commons-csv.json) contain project
configuration. The corresponding httpx/ and commons-csv/ folders contain reusable
build recipes, not experiment results. The two source archives use Git LFS.

The worker clones the target and fixes its anchor. Build contexts prepare the
dependencies separately from that checkout. HTTPX keeps a pinned HTTPcore cleanup
adaptation, its source patch and regression checks. Commons CSV keeps the
project-specific POM and PIT wrapper required for the original suite.

The configurations use repository as a portable checkout placeholder. Batch
freezing resolves it inside the worker workspace. Config files remain outside
build contexts so that package capture has unambiguous input paths. Use a fresh
batch identity and output for each independent collection.

[anchor-selection.json](anchor-selection.json) records the common cutoff
2026-10-31T19:41:33+00:00 and the default-branch anchors resolved through Git.
HTTPX remains at b5addb64f0161ff6bfe94c124ef76f6a1fba5254; Commons CSV selects
b34eae57d98f48824794f42de504f0a13b19ec9f. Batch start applies this record to its
frozen configs through --anchors. Existing config files and source archives are
templates from the validated pilot; they have not been silently rewritten to
match the new Commons CSV version. Its build inputs must be prepared before a
new collection. This selection has not triggered new EC2 runs.

The observed default-branch commit dates are 2026-02-23 for HTTPX and 2026-10-31
for Commons CSV. A common cutoff does not imply commits on the same day, nor
does anchor selection re-evaluate the dataset's screening criteria.
