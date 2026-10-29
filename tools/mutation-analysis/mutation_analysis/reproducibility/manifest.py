"""Versioned inventories and byte integrity, independent of scientific acceptance."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path, PurePosixPath, PureWindowsPath

from mutation_analysis.evidence.paths import contained_path, is_relative_posix_path
from mutation_analysis.acceptance.policy import POLICY_ID


class PackageError(ValueError):
    """A research package cannot be safely published, verified or restored."""


ARCHIVES = ("evidence.tar.gz", "reproduction.tar.gz")
_FIELDS = {
    "schema_version", "kind", "batch_id", "attempt_id", "project_id", "language",
    "anchor_sha", "controller_sha256", "workspace", "environment", "archives", "files",
}
_LAYOUT_FIELDS = {
    "root", "platform", "config", "repository", "output", "build_context", "dockerfile",
    "screening_reference", "research_approval", "controls",
}


def identifier(value: str) -> str:
    """Use the same literal kebab-case identifiers as project configurations."""
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value):
        raise PackageError("package identifiers must use kebab-case")
    if not is_relative_posix_path(value):
        raise PackageError("unsafe package identifier")
    return value


def file_digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def json_bytes(document: object) -> bytes:
    return (json.dumps(document, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode("utf-8")


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise PackageError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def read_json(path: Path) -> dict[str, object]:
    try:
        document = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique,
                              parse_constant=_invalid_constant)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise PackageError(f"invalid JSON: {path}") from error
    if not isinstance(document, dict):
        raise PackageError(f"expected a JSON object: {path}")
    return document


def _invalid_constant(value: str) -> None:
    raise PackageError(f"invalid JSON constant: {value}")


def inventory(sources: dict[str, Path]) -> list[dict[str, object]]:
    """Hash regular files; explicitly preserve empty directories and executable bits."""
    records = []
    for name, path in sorted(sources.items()):
        contained_path(path.parent, path.name)
        if not is_relative_posix_path(name):
            raise PackageError(f"unsafe inventory name: {name}")
        metadata = path.stat()
        if not (path.is_file() or path.is_dir()):
            raise PackageError(f"only regular files and directories are supported: {path}")
        directory = path.is_dir()
        digest = None if directory else file_digest(path)
        after = path.stat()
        if (after.st_size, after.st_mtime_ns, after.st_mode, after.st_ino) != (
            metadata.st_size, metadata.st_mtime_ns, metadata.st_mode, metadata.st_ino,
        ):
            raise PackageError(f"source changed while hashing: {path}")
        records.append({"path": name, "type": "directory" if directory else "file",
                        "size": 0 if directory else metadata.st_size,
                        "sha256": digest, "mode": 0o755 if directory or metadata.st_mode & 0o111 else 0o644})
    return records


def tree_sources(root: Path, prefix: str = "") -> dict[str, Path]:
    """Inventory every entry without following links or junctions."""
    contained_path(root, "inventory-probe")
    if not root.is_dir():
        raise PackageError(f"expected an existing directory: {root}")
    sources = {}
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).as_posix()
        contained_path(root, relative)
        sources[f"{prefix}/{relative}" if prefix else relative] = path
    return sources


def _check_records(records: object) -> None:
    if not isinstance(records, list):
        raise PackageError("inventory must be a list")
    names = []
    files = set()
    for record in records:
        if not isinstance(record, dict) or set(record) != {"path", "type", "size", "sha256", "mode"}:
            raise PackageError("invalid inventory record fields")
        name = record["path"]
        if not is_relative_posix_path(name):
            raise PackageError(f"unsafe inventory path: {name!r}")
        if record["type"] not in {"file", "directory"} or type(record["size"]) is not int or record["size"] < 0:
            raise PackageError(f"invalid inventory type/size: {name}")
        if type(record["mode"]) is not int or record["mode"] not in {0o644, 0o755}:
            raise PackageError(f"invalid inventory permissions: {name}")
        if record["type"] == "directory":
            if record["size"] != 0 or record["sha256"] is not None or record["mode"] != 0o755:
                raise PackageError(f"invalid directory record: {name}")
        elif not isinstance(record["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", record["sha256"]):
            raise PackageError(f"invalid SHA-256: {name}")
        if any(parent.as_posix() in files for parent in Path(name).parents):
            raise PackageError(f"inventory file/directory collision: {name}")
        names.append(name)
        if record["type"] == "file":
            files.add(name)
    if names != sorted(set(names)):
        raise PackageError("inventory paths must be unique and sorted")


def validate_layout(layout: dict[str, object]) -> None:
    """Share the fixed-path layout contract between capture and external manifests."""
    if not isinstance(layout, dict) or set(layout) != _LAYOUT_FIELDS:
        raise PackageError("invalid workspace layout")
    if layout["platform"] not in {"nt", "posix"} or not isinstance(layout["root"], str) or not layout["root"]:
        raise PackageError("invalid workspace platform/root")
    path_type = PureWindowsPath if layout["platform"] == "nt" else PurePosixPath
    if not path_type(layout["root"]).is_absolute():
        raise PackageError("workspace root must be absolute")
    for key in _LAYOUT_FIELDS - {"root", "platform", "controls"}:
        if layout[key] is None and key in {"screening_reference", "research_approval"}:
            continue
        if not is_relative_posix_path(layout[key]) or layout[key].split("/")[0] == ".reproduction":
            raise PackageError(f"unsafe workspace reference: {key}")
    if not isinstance(layout["controls"], list) or not all(is_relative_posix_path(p) for p in layout["controls"]):
        raise PackageError("invalid control references")
    if len(set(layout["controls"])) != len(layout["controls"]) or any(
        path.split("/")[0] == ".reproduction" for path in layout["controls"]
    ):
        raise PackageError("duplicate or reserved control reference")
    directories = [PurePosixPath(layout[key]) for key in ("repository", "build_context", "output")]
    directories.extend(PurePosixPath(p) for p in layout["controls"])
    for index, first in enumerate(directories):
        for second in directories[index + 1:]:
            if first == second or first in second.parents or second in first.parents:
                raise PackageError("workspace directory references overlap")
    for key in ("config", "screening_reference", "research_approval"):
        if layout[key] is not None:
            path = PurePosixPath(layout[key])
            if any(tree == path or tree in path.parents for tree in directories):
                raise PackageError(f"workspace input overlaps captured trees: {key}")


def _validated_manifest(package: Path) -> dict[str, object]:
    manifest = read_json(contained_path(package, "manifest.json"))
    version = manifest.get("schema_version")
    fields = _FIELDS | {"decision_policy"} if version == 2 else _FIELDS
    if set(manifest) != fields or type(version) is not int or version not in {1, 2}:
        raise PackageError("unsupported package manifest fields/version")
    if version == 2 and manifest["decision_policy"] != POLICY_ID:
        raise PackageError("unsupported automatic decision policy")
    if manifest["kind"] not in {"official", "diagnostic"} or manifest["language"] not in {"java", "python"}:
        raise PackageError("invalid package kind/language")
    for key in ("batch_id", "attempt_id", "project_id"):
        identifier(manifest[key])
    for key, length in (("anchor_sha", 40), ("controller_sha256", 64)):
        if not isinstance(manifest[key], str) or not re.fullmatch(f"[0-9a-f]{{{length}}}", manifest[key]):
            raise PackageError(f"invalid {key}")
    layout = manifest["workspace"]
    validate_layout(layout)
    environment = manifest["environment"]
    if not isinstance(environment, dict) or set(environment) != {"python", "git", "system", "machine", "image", "image_capture_error"}:
        raise PackageError("invalid environment metadata")
    if not all(isinstance(environment[key], str) and environment[key] for key in ("python", "git", "system", "machine")):
        raise PackageError("invalid environment identity")
    if environment["image_capture_error"] is not None and not isinstance(environment["image_capture_error"], str):
        raise PackageError("invalid image capture error")
    image = environment["image"]
    if image is not None:
        if (not isinstance(image, dict) or set(image) != {"id", "os", "architecture"}
                or not re.fullmatch(r"sha256:[0-9a-f]{64}", image["id"])
                or image["os"] != "linux" or not isinstance(image["architecture"], str) or not image["architecture"]):
            raise PackageError("invalid frozen image identity")
    if manifest["kind"] == "official" and (image is None or environment["image_capture_error"] is not None):
        raise PackageError("official package requires the preserved tool image")
    if not isinstance(manifest["archives"], dict) or set(manifest["archives"]) != set(ARCHIVES):
        raise PackageError("missing package archives")
    for records in (*manifest["archives"].values(), manifest["files"]):
        _check_records(records)
    expected = {"README.md", "decision.json", *ARCHIVES}
    if manifest["kind"] == "official":
        expected.update(("summary.json", "metrics.csv"))
    if {r["path"] for r in manifest["files"]} != expected or any(r["type"] != "file" for r in manifest["files"]):
        raise PackageError("unexpected or missing package files")
    reproduction = {r["path"] for r in manifest["archives"]["reproduction.tar.gz"] if r["type"] == "file"}
    required = {"repository.bundle", "controller/mutation_analysis/__init__.py",
                f"workspace/{layout['config']}", f"workspace/{layout['dockerfile']}"}
    if manifest["kind"] == "official":
        if layout["screening_reference"] is None or (version == 1 and layout["research_approval"] is None):
            raise PackageError("official package requires research references")
        required.update(("images/tool.tar", f"workspace/{layout['screening_reference']}"))
        if version == 1:
            required.add(f"workspace/{layout['research_approval']}")
        elif layout["research_approval"] is not None:
            raise PackageError("automatic package must not declare a responsible approval")
        evidence = {r["path"] for r in manifest["archives"]["evidence.tar.gz"] if r["type"] == "file"}
        if not {"project.lock.json", "scopes.json", "qualification/decision.json",
                "report.json", "report.md", "summary.json"} <= evidence:
            raise PackageError("official package is missing required evidence")
        if version == 2 and not {"decisions/policy.json", "decisions/collection.json",
                                 "decisions/acceptance.json"} <= evidence:
            raise PackageError("automatic package is missing its policy or decisions")
    if not required <= reproduction:
        raise PackageError("reproduction inputs are missing")
    return manifest


def read_manifest(package: Path) -> dict[str, object]:
    """Reject malformed external values at the boundary with a package error."""
    try:
        return _validated_manifest(package)
    except (KeyError, TypeError, AttributeError) as error:
        raise PackageError(f"malformed package manifest: {error}") from error
