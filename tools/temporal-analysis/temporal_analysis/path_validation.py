"""Portable path validation shared by pilot contracts."""

from __future__ import annotations

import re
from pathlib import PurePosixPath


_URI_SCHEME_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


def is_relative_posix_path(value: object) -> bool:
    """Return whether a contract path is relative, portable, and contained."""
    if not isinstance(value, str) or not value or "\\" in value:
        return False
    if value.startswith(("/", "//")) or _URI_SCHEME_PATTERN.match(value):
        return False
    if any(segment in {"", ".", ".."} for segment in value.split("/")):
        return False
    return not PurePosixPath(value).is_absolute()
