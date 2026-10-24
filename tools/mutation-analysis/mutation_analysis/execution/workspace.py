"""Disposable checkout integrity and immutable native artifact capture."""

from __future__ import annotations

import os
from pathlib import Path

from mutation_analysis.history.git import GitRepository as _GitRepository
from mutation_analysis.evidence.artifacts import write_immutable_bytes
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.execution.models import OciExecutionError


def check_checkout_links(root: Path) -> None:
    for path in root.rglob("*"):
        if path.is_symlink() and not path.resolve().is_relative_to(root.resolve()):
            raise OciExecutionError(f"checkout symlink escapes disposable copy: {path}")
        if getattr(path.lstat(), "st_reparse_tag", 0) == 0xA0000003:
            raise OciExecutionError(f"checkout junction is unsupported: {path}")


def verify_git_bytes(
    repository_path: Path, workspace: Path, sha: str,
) -> tuple[str, ...]:
    repository = _GitRepository(repository_path)
    executable: list[str] = []
    entries = repository.tree_entries(sha)
    contents = repository.blob_bytes([
        entry.object_sha for entry in entries if entry.mode in {"100644", "100755"}
    ])
    for entry in entries:
        if entry.mode == "160000":
            raise OciExecutionError("submodule checkout requires explicit support")
        if entry.mode not in {"100644", "100755"}:
            continue
        path = contained_path(workspace, entry.path)
        if not path.is_file() or path.read_bytes() != contents[entry.object_sha]:
            raise OciExecutionError(f"Git bytes (including LF) were not preserved: {entry.path}")
        if entry.mode == "100755":
            executable.append(entry.path)
            if os.name != "nt" and not path.stat().st_mode & 0o111:
                raise OciExecutionError(f"Git executable mode was not preserved: {entry.path}")
    return tuple(executable)


def preserve_native_tree(source: Path, output: Path, prefix: str) -> list[str]:
    files = [source] if source.is_file() else sorted(source.rglob("*"))
    paths: list[str] = []
    for path in files:
        if path.is_symlink() or getattr(path.lstat(), "st_reparse_tag", 0):
            raise OciExecutionError(f"native evidence cannot be a link: {path}")
        if path.is_file():
            relative = prefix if source.is_file() else (
                f"{prefix}/{path.relative_to(source).as_posix()}"
            )
            # Overlapping configured capture directories must not overwrite evidence.
            if not contained_path(output, relative).exists():
                write_immutable_bytes(output, relative, path.read_bytes())
            paths.append(relative)
    return paths
