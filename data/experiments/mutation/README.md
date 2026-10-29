# Mutation research packages

This collection stores compact, immutable experiment packages, separate from
screening inputs and historical qualification attempts. No historical evidence
is moved or promoted automatically.

Import a locally available package with:

```sh
mutation-analysis import-package --package PACKAGE --destination data/experiments/mutation
```

The importer verifies the package and generates `catalog.csv`. Packages use
`<batch-id>/<project-id>/<attempt-id>/`. Read each package's `README.md`, summary
and decision first; detailed native evidence remains in `evidence.tar.gz`.
`reproduction.tar.gz` preserves controller, sources, inputs and tool image.
Diagnostic packages intentionally do not contain official summaries or metrics.

Only one local importer may write the collection at a time. Imported packages
must remain immutable. Run `verify-package` for a fresh byte-integrity check;
the catalog is an index, not a replacement for verification or scientific audit.
The importer performs no Git commit, push, S3 transfer or new scientific acceptance.
Schema 2 packages preserve the fixed automatic decision already audited during
collection. Historical schema 1 packages retain their original acceptance state.

`import-s3-package` downloads and verifies a confirmed remote package before
calling this importer. Transport receipts stay in `../mutation-transfers/`.
The two `.tar.gz` archives use Git LFS; other package documents use ordinary Git
without line-ending conversion. Materialize LFS objects before verification or
restoration. See the [S3/LFS guide](../../../docs/tracks/mutation/s3-transport-pt-br.md).

The published collection contains the real `mutation-pilot-2026-10-28`
packages for HTTPX and Commons CSV. Both are complete official attempts,
accepted by `automatic-decisions-v1`. Start with their summaries and metrics;
the detailed inventories and native logs are intended for auditing.

Infrastructure fixtures were removed from this scientific collection during
the 29 October cleanup. Their small validation records are under
[`../mutation-validation/`](../mutation-validation/README.md); historical local
fixture packages remain in ignored qualification evidence. They must not enter
the scientific corpus or its aggregate metrics. No sealed scientific package
was changed by the cleanup.

Format, rationale, restoration, limits and examples:
[reproducibility guide](../../../docs/tracks/mutation/reproducibility-pt-br.md).
