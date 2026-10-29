# Mutation package transport receipts

S3 imports preserve `s3.json` under `<batch-id>/<project-id>/<attempt-id>/`.
The receipt identifies the verified remote manifest and package location; it
does not grant scientific acceptance. Read the corresponding package under
`../mutation/` for its summary, decision and reproducible evidence.

Receipts stay outside sealed packages and use ordinary Git with exact bytes.
Only the package archives use Git LFS. Importing performs no commit or push.
See the [transport guide](../../../docs/tracks/mutation/s3-transport-pt-br.md).

Technical LFS and controlled coordinator validation records are kept under
[`../mutation-validation/`](../mutation-validation/README.md), separate from
these actual package transport receipts. Fixture receipts were retired with
their non-scientific packages during the branch cleanup.
