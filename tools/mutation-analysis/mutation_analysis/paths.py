"""Portable POSIX contract paths and contained local artifact destinations."""

from __future__ import annotations

import re
import stat
from pathlib import Path


class PathValidationError(ValueError):
    """A path is unsafe or not contained by the output root."""


def is_relative_posix_path(value: object, *, allow_root: bool = False) -> bool:
    """Accept literal files/directories, with '.' only for production roots."""
    if allow_root and value == ".":
        return True
    if not isinstance(value, str) or not value:
        return False
    if any(character in value for character in '\\:*?"<>|'):
        return False
    if any(ord(character) < 32 for character in value):
        return False
    for part in value.split("/"):
        if part in {"", ".", ".."} or part.endswith((".", " ")):
            return False
        if re.fullmatch(r"(?i:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])", part.split(".")[0]):
            return False
    return True


def contained_path(root: Path, relative_path: str) -> Path:
    """Reject traversal, symlinks and Windows junctions, including at the root."""
    if not is_relative_posix_path(relative_path):
        raise PathValidationError(f"artifact path: unsafe relative POSIX path {relative_path!r}")
    absolute_root = root.absolute()
    destination = absolute_root.joinpath(*relative_path.split("/"))
    for candidate in (*destination.parents, destination):
        if candidate.is_symlink() or _is_junction(candidate):
            raise PathValidationError(f"artifact path: link is not allowed: {candidate}")
    if not destination.resolve().is_relative_to(absolute_root.resolve()):
        raise PathValidationError("artifact path: destination escapes output root")
    return destination


def _is_junction(path: Path) -> bool:
    """Use reparse metadata also available on supported Python 3.11 hosts."""
    mount_point_tag = getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", None)
    if mount_point_tag is None:
        return False
    try:
        metadata = path.lstat()
    except FileNotFoundError:
        return False
    return getattr(metadata, "st_reparse_tag", 0) == mount_point_tag
