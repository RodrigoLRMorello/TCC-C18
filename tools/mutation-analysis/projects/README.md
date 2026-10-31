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
