# Mutation research packages

This collection receives verified official or diagnostic packages from the final
collection. The catalog is an index, not scientific acceptance. A package lives at
`<batch-id>/<project-id>/<attempt-id>/` and remains immutable after publication.

Start with README.md, summary.json and decision.json. Native evidence and the
reproduction inputs are in evidence.tar.gz and reproduction.tar.gz, managed by
Git LFS. Materialize LFS objects before verifying or restoring.

For analysis, read `metrics.csv` and `summary.json` directly. To clone without
downloading the archives, set `GIT_LFS_SKIP_SMUDGE=1` for the clone. From the
repository root, download just the published attempt you need:

```sh
git lfs pull --include="data/experiments/mutation/BATCH/PROJECT/ATTEMPT/*.tar.gz" --exclude=""
```

If the objects are already in the local cache, use `git lfs checkout` with the
same path pattern for a tracked attempt. To materialize a pointer in a local
import that is still untracked, run the following in Git Bash with ARCHIVE set
to the repository-relative archive path. The temporary file keeps the pointer
intact if materialization fails.

```sh
git lfs smudge < "$ARCHIVE" > "$ARCHIVE.tmp" &&
  git lfs pointer --file="$ARCHIVE.tmp" | cmp - "$ARCHIVE" &&
  mv -- "$ARCHIVE.tmp" "$ARCHIVE"
```

Use `verify-package` after materializing both archives. If a local object
pending LFS publication is missing, recover the complete package from its
verified backup.

```sh
mutation-analysis import-package --package PACKAGE --destination data/experiments/mutation
mutation-analysis verify-package --package PACKAGE
```

Only one importer writes the catalog at a time. S3 receipts are stored separately
in mutation-transfers. Publication of commits and LFS objects is a separate step.
The catalog currently includes the integration pilot mutation-pilot-2026-10-31,
whose original anchors remain preserved. These observations precede the
common-cutoff anchor selection and are not the final campaign. Its import and
restoration closure is documented under mutation-validation/pilot-2026-10-31.
Technical fixtures are recorded separately under mutation-validation/flow-validation.

See the [reproduction guide](../../../docs/tracks/mutation/reproducibility-pt-br.md).
