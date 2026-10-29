"""Deterministic, streaming archives with explicit member validation."""

from __future__ import annotations

import gzip
import hashlib
import tarfile
from pathlib import Path

from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.reproducibility.manifest import (
    ARCHIVES, PackageError, inventory, read_json, read_manifest, tree_sources,
)


def create_archive(destination: Path, sources: dict[str, Path]) -> list[dict[str, object]]:
    records = inventory(sources)
    with destination.open("xb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w|", format=tarfile.PAX_FORMAT) as archive:
            for record in records:
                entry = tarfile.TarInfo(record["path"])
                entry.mode = record["mode"]
                entry.size = record["size"]
                if record["type"] == "directory":
                    entry.type = tarfile.DIRTYPE
                    archive.addfile(entry)
                else:
                    with sources[record["path"]].open("rb") as source:
                        archive.addfile(entry, source)
    if inventory(sources) != records:
        raise PackageError("source changed while archiving; stop writers and use a fresh package destination")
    check_archive(destination, records)
    return records


def check_archive(path: Path, records: list[dict[str, object]], destination: Path | None = None) -> None:
    """Check every member before streaming bytes; never use extractall or follow links."""
    expected = {record["path"]: record for record in records}
    seen = set()
    try:
        with tarfile.open(path, "r|gz") as archive:
            for entry in archive:
                name = entry.name
                record = expected.get(name)
                if name in seen or record is None:
                    raise PackageError(f"duplicate or unexpected archive member: {name}")
                seen.add(name)
                directory = record["type"] == "directory"
                if (entry.isdir() != directory or (not directory and not entry.isreg())
                        or entry.size != record["size"] or entry.mode != record["mode"]
                        or entry.linkname or entry.issparse()):
                    raise PackageError(f"archive member differs from inventory: {name}")
                target = contained_path(destination, name) if destination is not None else None
                if directory:
                    if target is not None:
                        target.mkdir(parents=True, exist_ok=True)
                    continue
                digest = hashlib.sha256()
                if target is not None:
                    target.parent.mkdir(parents=True, exist_ok=True)
                source = archive.extractfile(entry)
                with source:
                    if target is None:
                        while block := source.read(1024 * 1024):
                            digest.update(block)
                    else:
                        with target.open("xb") as output:
                            while block := source.read(1024 * 1024):
                                digest.update(block)
                                output.write(block)
                        target.chmod(record["mode"])
                if digest.hexdigest() != record["sha256"]:
                    raise PackageError(f"archive member checksum differs: {name}")
    except (tarfile.TarError, EOFError, gzip.BadGzipFile) as error:
        raise PackageError(f"invalid archive: {path}") from error
    if seen != set(expected):
        raise PackageError(f"archive members missing: {sorted(set(expected) - seen)[:3]}")


def verify_package(package: Path) -> dict[str, object]:
    """Verify transport bytes and internal inventories; never grant acceptance."""
    manifest = read_manifest(package)
    sources = tree_sources(package)
    sources.pop("manifest.json")
    if inventory(sources) != manifest["files"]:
        raise PackageError("package files or SHA-256 checksums differ from manifest")
    for name in ARCHIVES:
        check_archive(package / name, manifest["archives"][name])
    decision = read_json(package / "decision.json")
    acceptance = "accepted" if manifest["schema_version"] == 2 and manifest["kind"] == "official" else "not-evaluated"
    if (decision.get("kind") != manifest["kind"]
            or decision.get("scientific_acceptance") != acceptance
            or not isinstance(decision.get("native_audit"), dict)):
        raise PackageError("package decision differs from its declared kind or audit contract")
    if acceptance == "accepted":
        automatic_decision = decision.get("automatic_decision")
        if (not isinstance(automatic_decision, dict) or automatic_decision.get("decision") != "accepted"
                or automatic_decision.get("policy") != manifest["decision_policy"]):
            raise PackageError("automatic package requires its accepted decision")
    return manifest
