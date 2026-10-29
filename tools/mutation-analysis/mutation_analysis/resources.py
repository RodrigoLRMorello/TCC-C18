"""Explicit package resources and deterministic controller identification."""

from __future__ import annotations

import hashlib
from importlib.resources import files
from pathlib import Path


PACKAGE_ROOT = Path(__file__).resolve().parent
COMPONENT_ROOT = PACKAGE_ROOT.parent
_RUNTIME_SUFFIXES = frozenset({".py", ".json", ".toml", ".xml", ".gradle", ".sh"})
_CACHE_DIRECTORIES = frozenset({"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"})


def controller_files(package_root: Path | None = None) -> tuple[Path, ...]:
    """List the exact runtime inventory used for identification and preservation."""
    root = PACKAGE_ROOT if package_root is None else package_root
    return tuple(sorted(
        (path for path in root.rglob("*") if path.is_file()
         and path.suffix in _RUNTIME_SUFFIXES
         and not _CACHE_DIRECTORIES.intersection(path.relative_to(root).parts)),
        key=lambda path: path.relative_to(root).as_posix(),
    ))


def controller_digest(package_root: Path | None = None) -> str:
    """Hash runtime bytes and relative names recursively; exclude generated caches."""
    root = PACKAGE_ROOT if package_root is None else package_root
    digest = hashlib.sha256()
    for path in controller_files(root):
        name = f"mutation_analysis/{path.relative_to(root).as_posix()}"
        digest.update(name.encode("utf-8") + b"\0")
        digest.update(path.read_bytes() + b"\0")
    return digest.hexdigest()


def timeout_observer_bytes() -> bytes:
    """Load the executable observer independently of caller or checkout paths."""
    return files("mutation_analysis.adapters.cosmic_ray").joinpath("timeout_observer.py").read_bytes()


def checkout_root() -> Path | None:
    """Return repository context only for this component's source checkout."""
    component = COMPONENT_ROOT
    root = component.parent.parent
    if (component.name == "mutation-analysis" and component.parent.name == "tools"
            and (component / "pyproject.toml").is_file()
            and (root / "docs/tracks/mutation/protocol-proposal-pt-br.md").is_file()):
        return root
    return None
