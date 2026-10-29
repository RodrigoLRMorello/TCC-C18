# Mutation validation records

These records document technical validation and recovery. They are separate
from scientific observations in [`../mutation/`](../mutation/README.md) and
S3 import receipts in [`../mutation-transfers/`](../mutation-transfers/README.md).

| Directory | Scope |
|---|---|
| `transport-2026-10-25/` | Historical remote Git LFS upload and independent recovery proof. |
| `coordinator-2026-10-28/` | Controlled coordinator tests, not a real experiment. |
| `mutation-pilot-2026-10-28/` | Real Linux restoration receipts and closure of the two-VM pilot. |

The pilot restoration receipts preserve the archived controller's native
audit, accepted automatic decision and `evidence_unchanged=true`. Restoration
does not rerun mutation. Read the
[pilot validation report](../../../docs/tracks/mutation/two-vm-pilot-validation-2026-10-29.md)
for scope, limitations and branch cleanup.
