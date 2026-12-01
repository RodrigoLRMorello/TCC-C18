"""Verified S3 transport of sealed packages; scientific contracts stay unchanged."""

from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path

from mutation_analysis.evidence.artifacts import write_immutable_bytes
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.infrastructure.aws_s3 import AwsS3, S3Error, split_uri
from mutation_analysis.reproducibility.archive import verify_package
from mutation_analysis.reproducibility.catalog import import_package, local_package_path
from mutation_analysis.reproducibility.manifest import (
    file_digest, identifier, json_bytes, read_manifest,
)


def _identity(manifest: dict[str, object]) -> str:
    return "/".join(manifest[key] for key in ("batch_id", "project_id", "attempt_id"))


def _files(package: Path, manifest: dict[str, object]) -> list[dict[str, object]]:
    return [*manifest["files"], {"path": "manifest.json", "size": (package / "manifest.json").stat().st_size,
                                 "sha256": file_digest(package / "manifest.json")}]


def _receipt(base: str, package: Path, manifest: dict[str, object]) -> dict[str, object]:
    files = _files(package, manifest)
    digest = files[-1]["sha256"]
    return {"schema_version": 1, "state": "verified", "verification": "sha256-readback",
            **{key: manifest[key] for key in ("batch_id", "project_id", "attempt_id")},
            "manifest_sha256": digest, "package_uri": f"{base}/packages/{digest}",
            "file_count": len(files), "package_bytes": sum(record["size"] for record in files)}


def _load_receipt(client: AwsS3, uri: str) -> dict[str, object]:
    split_uri(uri)
    content = client.read_small(uri)
    try:
        document = json.loads(content)
    except (ValueError, UnicodeError) as error:
        raise S3Error("invalid JSON in S3 transfer receipt") from error
    fields = {"schema_version", "state", "verification", "batch_id", "project_id", "attempt_id",
              "manifest_sha256", "package_uri", "file_count", "package_bytes"}
    if not isinstance(document, dict) or set(document) != fields:
        raise S3Error("unsupported S3 receipt fields")
    for key in ("batch_id", "project_id", "attempt_id"):
        identifier(document[key])
    digest = document["manifest_sha256"]
    if (type(document["schema_version"]) is not int or document["schema_version"] != 1
            or document["state"] != "verified" or document["verification"] != "sha256-readback"
            or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
            or not uri.endswith(f"/{_identity(document)}/transfer.json")
            or document["package_uri"] != f"{uri.rsplit('/', 1)[0]}/packages/{digest}"
            or any(type(document[key]) is not int or document[key] < 1
                   for key in ("file_count", "package_bytes"))
            or json_bytes(document) != content):
        raise S3Error("S3 receipt differs from its identity, location or canonical contract")
    return document


def _check_local_receipt(path: Path, content: bytes) -> None:
    target = contained_path(path.parent, path.name)
    if target.exists() and target.read_bytes() != content:
        raise S3Error("local transfer receipt already exists with different content")


def _save_receipt(path: Path, content: bytes) -> None:
    _check_local_receipt(path, content)
    if not path.exists():
        try:
            write_immutable_bytes(path.parent, path.name, content)
        except FileExistsError:
            _check_local_receipt(path, content)


def _match(observed: tuple[str, int], record: dict[str, object]) -> None:
    if observed != (record["sha256"], record["size"]):
        raise S3Error(f"S3 bytes differ from manifest: {record['path']}; preserved files were not removed")


def upload_package(package: Path, destination: str, receipt: Path,
                   *, profile: str | None = None, region: str | None = None) -> str:
    """Publish confirmation only after a full readback; retries never rerun mutation."""
    split_uri(destination)
    package, receipt = package.absolute(), receipt.absolute()
    if receipt.resolve().is_relative_to(package.resolve()):
        raise S3Error("transport receipt must be outside the immutable package")
    manifest = verify_package(package)
    base = f"{destination.rstrip('/')}/{_identity(manifest)}"
    uri = f"{base}/transfer.json"
    document = _receipt(base, package, manifest)
    content = json_bytes(document)
    _check_local_receipt(receipt, content)
    client = AwsS3(profile=profile, region=region)
    if client.exists(uri) and _load_receipt(client, uri) != document:
        raise S3Error("S3 attempt identity already has a different transfer receipt")
    for record in _files(package, manifest):
        remote = f"{document['package_uri']}/{record['path']}"
        if not client.exists(remote):
            client.upload(contained_path(package, record["path"]), remote)
        _match(client.digest(remote, record["size"]), record)
    if file_digest(package / "manifest.json") != document["manifest_sha256"]:
        raise S3Error("local manifest changed during transfer; no confirmation issued")
    client.publish_receipt(content, uri)
    if _load_receipt(client, uri) != document:
        raise S3Error("S3 transfer receipt conflicts with a concurrent publication")
    _save_receipt(receipt, content)
    return uri


def import_s3_package(source: str, destination: Path,
                      *, profile: str | None = None, region: str | None = None) -> Path:
    """Download to staging and reuse the canonical local verifier and single-writer importer."""
    client = AwsS3(profile=profile, region=region)
    document = _load_receipt(client, source)
    destination = destination.absolute()
    receipts = destination.with_name(destination.name + "-transfers")
    receipt = contained_path(receipts, f"{local_package_path(document)}/s3.json")
    content = json_bytes(document)
    _check_local_receipt(receipt, content)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".mutation-s3-import-", dir=destination.parent) as temporary:
        package = Path(temporary)
        manifest_path = package / "manifest.json"
        digest, _ = client.download(f"{document['package_uri']}/manifest.json", manifest_path, document["package_bytes"])
        if digest != document["manifest_sha256"]:
            raise S3Error("downloaded manifest differs from S3 transfer receipt")
        manifest = read_manifest(package)
        expected = _receipt(source.rsplit("/", 1)[0], package, manifest)
        if expected != document:
            raise S3Error("downloaded package identity or totals differ from S3 transfer receipt")
        for record in manifest["files"]:
            target = contained_path(package, record["path"])
            _match(client.download(f"{document['package_uri']}/{record['path']}", target, record["size"]), record)
        verify_package(package)
        imported = import_package(package, destination)
    _save_receipt(receipt, content)
    return imported
