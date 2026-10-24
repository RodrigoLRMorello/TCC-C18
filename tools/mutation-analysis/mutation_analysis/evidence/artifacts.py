"""Atomic publication of immutable evidence and rebuildable reports only."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Mapping

from mutation_analysis.evidence.paths import contained_path


class ImmutableArtifactError(FileExistsError):
    """An artifact was already published and must not be replaced."""


_REPORTS = {"report.json", "report.md", "summary.json"}


def _serialize_json(document: Mapping[str, object]) -> bytes:
    return (json.dumps(
        dict(document), ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False,
    ) + "\n").encode("utf-8")


def _publish(destination: Path, content: bytes, *, replace: bool) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent,
    )
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as output:
            output.write(content)
            output.flush()
            os.fsync(output.fileno())
        if replace:
            os.replace(temporary_path, destination)
        else:
            try:
                os.link(temporary_path, destination)
            except FileExistsError as error:
                raise ImmutableArtifactError(
                    f"immutable artifact already exists: {destination}"
                ) from error
    finally:
        temporary_path.unlink(missing_ok=True)
    if os.name != "nt":
        directory_descriptor = os.open(destination.parent, os.O_RDONLY)
        try:
            os.fsync(directory_descriptor)
        finally:
            os.close(directory_descriptor)
    return destination


def write_immutable_bytes(root: Path, relative_path: str, content: bytes) -> Path:
    """Publish fully written bytes with an exclusive hard link, as in the pilot."""
    destination = contained_path(root, relative_path)
    if relative_path in _REPORTS:
        raise ValueError("report paths require write_report_projection")
    return _publish(destination, content, replace=False)


def write_json_once(root: Path, relative_path: str, document: Mapping[str, object]) -> Path:
    return write_immutable_bytes(root, relative_path, _serialize_json(document))


def write_file_once(root: Path, relative_path: str, source: Path) -> Path:
    """Preserve a regular native file independently of subsequent source changes."""
    if source.is_symlink() or not source.is_file():
        raise ValueError(f"native artifact is not a regular file: {source}")
    return write_immutable_bytes(root, relative_path, source.read_bytes())


def write_report_projection(
    root: Path, relative_path: str, content: Mapping[str, object] | str,
) -> Path:
    """Replace only project-root reporting projections; generation belongs to M14."""
    destination = contained_path(root, relative_path)
    if relative_path in {"report.json", "summary.json"} and isinstance(content, Mapping):
        encoded = _serialize_json(content)
    elif relative_path == "report.md" and isinstance(content, str):
        encoded = content.encode("utf-8")
    else:
        raise ValueError("projection: only report.json/summary.json objects and report.md text are allowed")
    return _publish(destination, encoded, replace=True)
