# Mutation research packages

Find packages by project in `<project-id>/<batch-id>/<attempt-id>/`. For example,
[Commons CSV](commons-csv/) contains both the campaign and pilot batches, and
[Pydantic](pydantic/) contains its accepted campaign package. The
[catalog](catalog.csv) lists the paths and identities for all imported packages.
Check `decision.json` for scientific acceptance.

The local folder order differs from the order used in S3 and in the original
execution workspaces. Use the original workspace recorded in the package when
restoring it. The files inside each package are immutable.

Start with README.md, summary.json and decision.json. Native evidence and the
reproduction inputs are in evidence.tar.gz and reproduction.tar.gz, managed by
Git LFS. Materialize LFS objects before verifying or restoring.

For analysis, read `metrics.csv` and `summary.json` directly. To clone without
downloading the archives, set `GIT_LFS_SKIP_SMUDGE=1` for the clone. From the
repository root, download just the published attempt you need:

```sh
git lfs pull --include="data/experiments/mutation/PROJECT/BATCH/ATTEMPT/*.tar.gz" --exclude=""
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

Packages containing safe Git symlinks require a restoration tool with the
link-validation support in `mutation_analysis.reproducibility.package` and
`restore`. The original scientific controller remains preserved in the package
and is used for the post-restoration audit; older restoration tools reject these
Git links. Restoration of the imported Spring Session package has not been run.

```sh
mutation-analysis import-package --package PACKAGE --destination data/experiments/mutation
mutation-analysis verify-package --package PACKAGE
```

Only one importer writes the catalog at a time. Local S3 receipts follow the
same project-first order in [mutation-transfers](../mutation-transfers/).
Publication of commits and LFS objects is a separate step.
The catalog currently includes the integration pilot mutation-pilot-2026-10-31,
whose original anchors remain preserved. These observations precede the
common-cutoff anchor selection and are not the final campaign. Its import and
restoration closure is available in the [validation archive](../mutation-validation/README.md#arquivo-historico) under `pilot-2026-10-31/`.
The latest [HTTPX record](../mutation-validation/httpx/README.md) includes its restoration receipt.
[Technical fixture validation](../mutation-validation/tool-validation/README.md) is recorded separately.

See the [reproduction guide](../../../docs/tracks/mutation/reproducibility-pt-br.md).
