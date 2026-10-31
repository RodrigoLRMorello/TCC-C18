# Mutation research packages

This collection receives verified official or diagnostic packages from the final
collection. The catalog is an index, not scientific acceptance. A package lives at
`<batch-id>/<project-id>/<attempt-id>/` and remains immutable after publication.

Start with README.md, summary.json and decision.json. Native evidence and the
reproduction inputs are in evidence.tar.gz and reproduction.tar.gz, managed by
Git LFS. Materialize LFS objects before verifying or restoring.

```sh
mutation-analysis import-package --package PACKAGE --destination data/experiments/mutation
mutation-analysis verify-package --package PACKAGE
```

Only one importer writes the catalog at a time. S3 receipts are stored separately
in mutation-transfers. Publication of commits and LFS objects is a separate step.
The collection currently awaits the final project runs. Technical validation
fixtures are recorded under mutation-validation and are not scientific observations.

See the [reproduction guide](../../../docs/tracks/mutation/reproducibility-pt-br.md).
