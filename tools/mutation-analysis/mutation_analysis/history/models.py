"""Immutable history records, temporal scopes and lineage errors."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from types import MappingProxyType


WINDOWS = ("full", "3", "6", "9", "12")


_WINDOW_MONTHS = MappingProxyType({"3": 3, "6": 6, "9": 9, "12": 12})


_EMPTY_TREE_SHA = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"


_REGULAR_FILE_MODES = frozenset({"100644", "100755"})


_GIT_TIMEOUT_SECONDS = 300


_HISTORY_HEADER = b"\x01commit\x01"


_DIFF_OPTIONS = (
    "--raw", "-z", "--no-abbrev", "--no-color", "--no-ext-diff",
    "--no-textconv", "--no-relative", "-M50%", "-C50%",
    "--find-copies-harder", "-l0", "--no-rename-empty",
)


class HistoryScopesError(ValueError):
    """Raised when Git evidence cannot support a temporal-scope contract."""


class ShallowRepositoryError(HistoryScopesError):
    """Raised when the repository cannot provide its complete first-parent history."""


class AmbiguousLineageError(HistoryScopesError):
    """Raised when Git cannot demonstrate one lineage for an anchor file."""


class ScopeInvariantError(HistoryScopesError):
    """Raised when the five scopes do not satisfy the protocol's required invariants."""


@dataclass(frozen=True)
class ProductionFile:
    """One eligible production file in the anchor tree."""

    source_path: str
    source_loc: int


@dataclass(frozen=True)
class ScopeEvidence:
    """The closest first-parent modification that supports one scoped file."""

    source_path: str
    source_loc: int
    evidence_commit_sha: str
    evidence_committer_date_utc: datetime
    evidence_first_parent_distance: int


@dataclass(frozen=True)
class TemporalScopes:
    """A production inventory and the five validated scopes for one Git anchor."""

    anchor_sha: str
    anchor_committer_date_utc: datetime
    production_files: tuple[ProductionFile, ...]
    scopes: Mapping[str, tuple[ScopeEvidence, ...]]

    def source_paths(self, window: str) -> tuple[str, ...]:
        """Return the deterministic source-path set for one configured window."""
        _require_window(window)
        return tuple(evidence.source_path for evidence in self.scopes[window])


@dataclass(frozen=True)
class _HistoryCommit:
    sha: str
    first_parent_sha: str | None
    committer_date_utc: datetime
    distance: int


@dataclass(frozen=True)
class _DiffEntry:
    status: str
    old_path: str | None
    new_path: str | None
    old_blob: str | None = None
    new_blob: str | None = None

    @property
    def kind(self) -> str:
        return self.status[0]


@dataclass(frozen=True)
class _TreeEntry:
    mode: str
    object_type: str
    object_sha: str
    path: str


def _require_window(window: str) -> None:
    if window not in WINDOWS:
        raise ValueError(f"unknown temporal window: {window}")
