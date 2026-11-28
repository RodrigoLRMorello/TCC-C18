"""Single-writer local import and a deterministic index of immutable packages."""

from __future__ import annotations

import csv
import io
import os
import shutil
import tempfile
from pathlib import Path

from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.reproducibility.archive import verify_package
from mutation_analysis.reproducibility.manifest import PackageError, file_digest, read_manifest


def local_package_path(identity: dict[str, object]) -> str:
    """Return the project-first path shared by imported packages and local receipts."""
    return "/".join(identity[key] for key in ("project_id", "batch_id", "attempt_id"))


def _catalog_bytes(root: Path, imported: Path) -> bytes:
    output = io.StringIO(newline="")
    fields = ("batch_id", "project_id", "attempt_id", "kind", "language", "anchor_sha",
              "manifest_sha256", "package_path", "package_bytes")
    previous = {}
    catalog = contained_path(root, "catalog.csv")
    if catalog.exists():
        with catalog.open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != list(fields):
                raise PackageError("existing catalog has an unsupported header")
            for row in reader:
                name = row["package_path"]
                if name in previous or None in row or any(value is None for value in row.values()):
                    raise PackageError("existing catalog contains duplicate or malformed rows")
                contained_path(root, name)
                previous[name] = row["manifest_sha256"]
    writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    seen = set()
    for path in sorted(root.glob("*/*/*/manifest.json")):
        package = path.parent
        contained_path(root, path.relative_to(root).as_posix())
        manifest = read_manifest(package)
        relative = local_package_path(manifest)
        if package.relative_to(root).as_posix() != relative:
            raise PackageError(f"catalog path differs from package identity; expected {relative}")
        digest = file_digest(path)
        if relative in previous:
            if digest != previous[relative]:
                raise PackageError(f"previously imported manifest changed: {relative}")
        elif package != imported:
            # A recovered local package without a catalog entry needs a complete first audit.
            verify_package(package)
        seen.add(relative)
        writer.writerow({**{key: manifest[key] for key in fields[:6]},
                         "manifest_sha256": digest, "package_path": relative,
                         "package_bytes": path.stat().st_size + sum(r["size"] for r in manifest["files"])})
    if set(previous) - seen:
        raise PackageError("previously catalogued packages are missing; catalog not replaced")
    return output.getvalue().encode("utf-8")


def import_package(package: Path, destination: Path) -> Path:
    """Import verified local bytes. Identical imports are idempotent; conflicts fail."""
    manifest = verify_package(package)
    destination = destination.absolute()
    relative = local_package_path(manifest)
    target = contained_path(destination, relative)
    if destination.exists():
        _catalog_bytes(destination, target)
    if target.exists():
        verify_package(target)
        if (target / "manifest.json").read_bytes() != (package / "manifest.json").read_bytes():
            raise PackageError("package identity already exists with different content")
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".mutation-import-", dir=target.parent) as temporary:
            stage = Path(temporary) / "package"
            shutil.copytree(package, stage)
            verify_package(stage)
            if target.exists():
                raise PackageError("package identity appeared during import; only one importer may write")
            stage.rename(target)
    catalog = contained_path(destination, "catalog.csv")
    content = _catalog_bytes(destination, target)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(prefix=".catalog-", dir=destination, delete=False) as stream:
            temporary_path = Path(stream.name)
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        temporary_path.replace(catalog)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    return target
