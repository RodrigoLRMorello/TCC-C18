# commons-csv: official research package

Anchor: `33a8b59e82c49b10add9c40c771836a4d54788a9`. Tool: pit 1.24.0.
Scientific acceptance: **accepted by automatic-decisions-v1**. Inspect `decision.json` for native audit reasons.

| File | Purpose |
| --- | --- |
| manifest.json | Exact inventory, sizes, permissions and SHA-256; no self-hash. |
| decision.json | Native audit snapshot and policy; never a new approval. |
| summary.json / metrics.csv | Official packages only: compact summary / canonical raw repetitions. |
| evidence.tar.gz | Complete original project output, including logs and native XML/SQLite/dumps. |
| reproduction.tar.gz | Controller, Git bundle, declared inputs, controls, documentation and tool image when available. |

In `evidence.tar.gz`, `project.lock.json`, `scopes.json`, `baseline/`, `qualification/`
and `runs/` retain their original relative paths. Detailed `report.json` and `report.md`
are there when produced. The unchanged summary's `details` paths refer to this archive.
In `reproduction.tar.gz`, `workspace/` mirrors the declared input/control paths;
`controller/` contains the captured runtime; `repository.bundle` retains Git history;
`images/tool.tar` retains the exact tool image when available. Caches are excluded;
native evidence is not filtered or shortened.

Verify: `mutation-analysis verify-package --package PACKAGE`.
Restore in a clean, compatible host at the original absolute workspace:
`mutation-analysis restore --package PACKAGE --destination "/opt/tcc-mutation/mutation-pilot-2026-10-28/commons-csv/attempt-1"`.
The destination must not exist. Restoration loads the preserved image when available
and audits with the archived controller. It never reruns mutation or edits approvals.
Diagnostic packages preserve failures; they do not assert a completed official collection.
Python >=3.11, Git >=2.31 and Docker Linux (for image loading/execution) remain host prerequisites.
