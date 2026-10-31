# Mutation transport receipts

Verified S3 imports store s3.json under `<batch-id>/<project-id>/<attempt-id>/`.
The receipt binds a remote package to its verified manifest and location; it
does not grant scientific acceptance. Packages live in the sibling mutation
collection, while these small receipts use ordinary Git with exact bytes.

See the [S3 guide](../../../docs/tracks/mutation/s3-transport-pt-br.md).
