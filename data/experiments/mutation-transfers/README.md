# Mutation transport receipts

Verified S3 imports store `s3.json` locally under `<project-id>/<batch-id>/<attempt-id>/`,
matching the order in the sibling [mutation collection](../mutation/).
Remote S3 keys use the original `<batch-id>/<project-id>/<attempt-id>/` order.
The receipt binds a remote package to its verified manifest and location; it
does not grant scientific acceptance. These small receipts use ordinary Git
with exact bytes.

See the [S3 guide](../../../docs/tracks/mutation/s3-transport-pt-br.md).
