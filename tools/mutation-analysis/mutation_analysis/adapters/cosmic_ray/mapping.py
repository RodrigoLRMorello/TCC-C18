"""Exact Python file targets; tests and imports remain in the disposable checkout."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from mutation_analysis.evidence.artifacts import write_json_once
from mutation_analysis.execution.baseline import require_baseline
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.history.scopes import build_temporal_scopes
from mutation_analysis.evidence.paths import contained_path, is_relative_posix_path


class PythonMappingError(ValueError):
    """A target is not one canonical eligible Python source file."""


@dataclass(frozen=True)
class PythonSession:
    source_path: str
    session_name: str


def map_python_sessions(
    source_paths: Sequence[str], eligible_paths: Sequence[str],
) -> tuple[PythonSession, ...]:
    """Return one session per sorted file, and no session for an empty scope."""
    for label, paths in (("source_paths", source_paths), ("eligible_paths", eligible_paths)):
        if isinstance(paths, (str, bytes)) or not all(
            is_relative_posix_path(path) and path.endswith(".py") for path in paths
        ):
            raise PythonMappingError(f"{label}: expected relative canonical .py files")
        if len(set(paths)) != len(paths):
            raise PythonMappingError(f"{label}: duplicate source file")
    eligible = set(eligible_paths)
    sessions = []
    for index, path in enumerate(sorted(source_paths), start=1):
        if path not in eligible:
            raise PythonMappingError(f"selected file is outside the eligible inventory: {path}")
        sessions.append(PythonSession(path, f"session-{index:04d}"))
    return tuple(sessions)


def build_python_mapping(config: ProjectConfig, output: Path) -> tuple[PythonSession, ...]:
    """Preserve full and window mappings using only canonical Git scopes."""
    if config.language != "python":
        raise PythonMappingError("Python mapping requires a Python configuration")
    lock = require_baseline(config, output)
    scopes = build_temporal_scopes(
        config.repository_path, config.anchor_sha, config.production_roots,
        config.excluded_paths, config.language,
    )
    full = scopes.source_paths("full")
    windows = {}
    for window in ("full", "3", "6", "9", "12"):
        windows[window] = [
            {"source_path": session.source_path, "session_name": session.session_name}
            for session in map_python_sessions(scopes.source_paths(window), full)
        ]
    root = contained_path(output, config.project_id)
    write_json_once(root, "qualification/native/python-mapping.json", {
        "anchor_sha": config.anchor_sha, "image_digest": lock["image_digest"],
        "baseline_argv": list(config.baseline_argv), "windows": windows,
    })
    return map_python_sessions(full, full)
