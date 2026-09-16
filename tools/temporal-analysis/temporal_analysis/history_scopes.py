"""Git-backed production inventories and temporal file scopes for the pilot."""

from __future__ import annotations

import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from types import MappingProxyType

from temporal_analysis.path_validation import is_relative_posix_path


WINDOWS = ("full", "3", "6", "9", "12")
_WINDOW_MONTHS = MappingProxyType({"3": 3, "6": 6, "9": 9, "12": 12})
_EMPTY_TREE_SHA = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
_REGULAR_FILE_MODES = frozenset({"100644", "100755"})
_GIT_TIMEOUT_SECONDS = 30


class HistoryScopesError(ValueError):
    """Raised when Git evidence cannot support a temporal-scope contract."""


class ShallowRepositoryError(HistoryScopesError):
    """Raised when the repository cannot provide its complete first-parent history."""


class AmbiguousLineageError(HistoryScopesError):
    """Raised when Git cannot demonstrate one lineage for an anchor file."""


class ScopeInvariantError(HistoryScopesError):
    """Raised when the five scopes do not satisfy the pilot's required invariants."""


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

    @property
    def kind(self) -> str:
        return self.status[0]


@dataclass(frozen=True)
class _TreeEntry:
    mode: str
    object_type: str
    object_sha: str
    path: str


class _GitRepository:
    """Small Git boundary that preserves the first-parent mining rules."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._tree_cache: dict[str, tuple[_TreeEntry, ...]] = {}
        self._diff_cache: dict[tuple[str, str], tuple[_DiffEntry, ...]] = {}

    def resolve_commit(self, revision: str) -> str:
        """Resolve a caller-supplied revision to its immutable full commit SHA."""
        return self._text("rev-parse", "--verify", f"{revision}^{{commit}}")

    def ensure_complete_first_parent_history(self, anchor_sha: str) -> tuple[_HistoryCommit, ...]:
        """Read every commit from the anchor through the real root by first parent."""
        if self._text("rev-parse", "--is-shallow-repository").lower() == "true":
            raise ShallowRepositoryError(
                "repository is shallow; complete first-parent history is required"
            )

        output = self._text(
            "log",
            "--first-parent",
            "--format=%H%x09%P%x09%cI",
            anchor_sha,
        )
        commits: list[_HistoryCommit] = []
        for distance, line in enumerate(output.splitlines()):
            fields = line.split("\t")
            if len(fields) != 3:
                raise HistoryScopesError("Git returned an invalid first-parent history record")
            sha, parents, timestamp = fields
            parent_shas = tuple(parent for parent in parents.split(" ") if parent)
            first_parent = parent_shas[0] if parent_shas else None
            if first_parent is not None:
                self._run("cat-file", "-e", f"{first_parent}^{{commit}}")
            commits.append(
                _HistoryCommit(
                    sha=sha,
                    first_parent_sha=first_parent,
                    committer_date_utc=_parse_git_timestamp(timestamp),
                    distance=distance,
                )
            )

        if not commits:
            raise HistoryScopesError("Git returned an empty first-parent history")
        for index, commit in enumerate(commits[:-1]):
            if commit.first_parent_sha != commits[index + 1].sha:
                raise HistoryScopesError("first-parent history is incomplete or discontinuous")
        if commits[-1].first_parent_sha is not None:
            raise HistoryScopesError("first-parent history did not reach a root commit")
        return tuple(commits)

    def tree_entries(self, commit_sha: str) -> tuple[_TreeEntry, ...]:
        """Return all tree entries in a commit using unambiguous NUL-delimited paths."""
        cached = self._tree_cache.get(commit_sha)
        if cached is not None:
            return cached

        entries: list[_TreeEntry] = []
        for raw_entry in _split_nul(self._run("ls-tree", "-r", "-z", commit_sha)):
            metadata, separator, raw_path = raw_entry.partition(b"\t")
            if not separator:
                raise HistoryScopesError("Git returned a malformed tree entry")
            fields = metadata.split()
            if len(fields) != 3:
                raise HistoryScopesError("Git returned malformed tree metadata")
            path = _decode_git_path(raw_path)
            entries.append(
                _TreeEntry(
                    mode=fields[0].decode("ascii"),
                    object_type=fields[1].decode("ascii"),
                    object_sha=fields[2].decode("ascii"),
                    path=path,
                )
            )
        result = tuple(entries)
        self._tree_cache[commit_sha] = result
        return result

    def diff_entries(self, parent_sha: str, commit_sha: str) -> tuple[_DiffEntry, ...]:
        """Compare a commit with its first parent using the documented 50% policy."""
        cache_key = (parent_sha, commit_sha)
        cached = self._diff_cache.get(cache_key)
        if cached is not None:
            return cached

        output = self._run(
            "diff",
            "--name-status",
            "-z",
            "--find-renames=50%",
            "--find-copies=50%",
            "--find-copies-harder",
            parent_sha,
            commit_sha,
        )
        tokens = _split_nul(output)
        entries: list[_DiffEntry] = []
        index = 0
        while index < len(tokens):
            status = tokens[index].decode("ascii")
            index += 1
            if not status or status[0] not in {"A", "M", "D", "R", "C", "T"}:
                raise HistoryScopesError(f"unsupported Git change status: {status!r}")
            if status[0] in {"R", "C"}:
                if index + 1 >= len(tokens):
                    raise HistoryScopesError("Git returned an incomplete rename or copy record")
                old_path = _decode_git_path(tokens[index])
                new_path = _decode_git_path(tokens[index + 1])
                index += 2
                entries.append(_DiffEntry(status, old_path, new_path))
                continue
            if index >= len(tokens):
                raise HistoryScopesError("Git returned an incomplete change record")
            path = _decode_git_path(tokens[index])
            index += 1
            if status[0] == "A":
                entries.append(_DiffEntry(status, None, path))
            elif status[0] == "D":
                entries.append(_DiffEntry(status, path, None))
            else:
                entries.append(_DiffEntry(status, path, path))

        result = tuple(entries)
        self._diff_cache[cache_key] = result
        return result

    def blob_sha(self, commit_sha: str, path: str) -> str:
        """Return a blob object SHA for a path in one commit."""
        return self._text("rev-parse", "--verify", f"{commit_sha}:{path}")

    def file_bytes(self, commit_sha: str, path: str) -> bytes:
        """Read one anchor-tree file without consulting the working tree."""
        return self._run("show", f"{commit_sha}:{path}")

    def _text(self, *arguments: str) -> str:
        output = self._run(*arguments)
        try:
            return output.decode("utf-8").strip()
        except UnicodeDecodeError as error:
            raise HistoryScopesError("Git returned non-UTF-8 text output") from error

    def _run(self, *arguments: str) -> bytes:
        command = ["git", "-C", str(self.path), *arguments]
        try:
            completed = subprocess.run(
                command,
                check=False,
                capture_output=True,
                timeout=_GIT_TIMEOUT_SECONDS,
            )
        except FileNotFoundError as error:
            raise HistoryScopesError("Git is required to mine temporal scopes") from error
        except subprocess.TimeoutExpired as error:
            raise HistoryScopesError("Git timed out while mining temporal scopes") from error
        if completed.returncode != 0:
            detail = completed.stderr.decode("utf-8", errors="replace").strip()
            raise HistoryScopesError(
                f"Git command failed while mining temporal scopes: {detail or arguments[0]}"
            )
        return completed.stdout


def inventory_production_files(
    repository_path: Path,
    anchor_revision: str,
    production_roots: Sequence[str],
    excluded_paths: Sequence[str],
) -> tuple[ProductionFile, ...]:
    """Inventory anchor-tree Java and Python production files with physical LOC."""
    repository = _GitRepository(repository_path)
    anchor_sha = repository.resolve_commit(anchor_revision)
    return _inventory_production_files(
        repository,
        anchor_sha,
        production_roots,
        excluded_paths,
    )


def build_temporal_scopes(
    repository_path: Path,
    anchor_revision: str,
    production_roots: Sequence[str],
    excluded_paths: Sequence[str],
) -> TemporalScopes:
    """Build and validate the `full`, 3, 6, 9 and 12-month file scopes.

    The function is deliberately Git-backed: it compares each commit with the
    empty tree at the root or its first parent otherwise, preserving Git's 50%
    rename/copy detection. It does not invoke scientific tools or read working
    tree timestamps.
    """
    repository = _GitRepository(repository_path)
    anchor_sha = repository.resolve_commit(anchor_revision)
    history = repository.ensure_complete_first_parent_history(anchor_sha)
    inventory = _inventory_production_files(
        repository,
        anchor_sha,
        production_roots,
        excluded_paths,
    )
    if not inventory:
        raise ScopeInvariantError("anchor tree has no eligible production files")

    anchor_date = history[0].committer_date_utc
    changes_by_commit = {
        commit.sha: repository.diff_entries(
            commit.first_parent_sha or _EMPTY_TREE_SHA,
            commit.sha,
        )
        for commit in history
    }
    scopes: dict[str, tuple[ScopeEvidence, ...]] = {"full": ()}
    cutoff_by_window = {
        window: subtract_calendar_months(anchor_date, months)
        for window, months in _WINDOW_MONTHS.items()
    }
    restricted_evidence: dict[str, list[ScopeEvidence]] = {
        window: [] for window in _WINDOW_MONTHS
    }
    full_evidence: list[ScopeEvidence] = []

    for production_file in inventory:
        events = _lineage_events(
            repository,
            production_file.source_path,
            history,
            changes_by_commit,
        )
        if not events:
            raise HistoryScopesError(
                f"no eligible Git modification found for {production_file.source_path}"
            )
        full_evidence.append(_scope_evidence(production_file, events[0]))
        for window, cutoff in cutoff_by_window.items():
            event = next(
                (
                    candidate
                    for candidate in events
                    if cutoff <= candidate.committer_date_utc <= anchor_date
                ),
                None,
            )
            if event is not None:
                restricted_evidence[window].append(_scope_evidence(production_file, event))

    scopes["full"] = tuple(full_evidence)
    for window in _WINDOW_MONTHS:
        scopes[window] = tuple(restricted_evidence[window])
    _validate_scope_sets(scopes)
    return TemporalScopes(
        anchor_sha=anchor_sha,
        anchor_committer_date_utc=anchor_date,
        production_files=inventory,
        scopes=MappingProxyType(scopes),
    )


def temporal_scope_records(
    unit_id: str,
    temporal_scopes: TemporalScopes,
) -> tuple[dict[str, object], ...]:
    """Project validated scopes into the version-2 `temporal-scopes.csv` rows."""
    if not isinstance(unit_id, str) or not unit_id:
        raise ValueError("unit_id must be a non-empty string")
    records: list[dict[str, object]] = []
    for window in WINDOWS:
        cutoff = None if window == "full" else subtract_calendar_months(
            temporal_scopes.anchor_committer_date_utc,
            _WINDOW_MONTHS[window],
        )
        for evidence in temporal_scopes.scopes[window]:
            records.append(
                {
                    "unit_id": unit_id,
                    "window": window,
                    "source_path": evidence.source_path,
                    "anchor_sha": temporal_scopes.anchor_sha,
                    "cutoff_utc": cutoff,
                    "evidence_commit_sha": evidence.evidence_commit_sha,
                    "evidence_committer_date_utc": evidence.evidence_committer_date_utc,
                    "evidence_first_parent_distance": evidence.evidence_first_parent_distance,
                    "source_loc": evidence.source_loc,
                }
            )
    return tuple(records)


def subtract_calendar_months(value: datetime, months: int) -> datetime:
    """Subtract calendar months, clamping to the target month's final UTC day."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("value must be timezone-aware")
    if months < 0:
        raise ValueError("months must be nonnegative")
    utc_value = value.astimezone(timezone.utc)
    month_index = utc_value.year * 12 + utc_value.month - 1 - months
    year, zero_based_month = divmod(month_index, 12)
    month = zero_based_month + 1
    day = min(utc_value.day, _last_day_of_month(year, month))
    return utc_value.replace(year=year, month=month, day=day)


def _inventory_production_files(
    repository: _GitRepository,
    anchor_sha: str,
    production_roots: Sequence[str],
    excluded_paths: Sequence[str],
) -> tuple[ProductionFile, ...]:
    roots = _validated_paths("production_roots", production_roots)
    exclusions = _validated_paths("excluded_paths", excluded_paths)
    files: list[ProductionFile] = []
    for entry in repository.tree_entries(anchor_sha):
        if entry.object_type != "blob" or entry.mode not in _REGULAR_FILE_MODES:
            continue
        if not entry.path.endswith((".java", ".py")):
            continue
        if not _is_in_any_root(entry.path, roots) or _is_excluded(entry.path, exclusions):
            continue
        files.append(
            ProductionFile(
                source_path=entry.path,
                source_loc=_physical_line_count(repository.file_bytes(anchor_sha, entry.path)),
            )
        )
    return tuple(sorted(files, key=lambda item: item.source_path))


def _lineage_events(
    repository: _GitRepository,
    anchor_path: str,
    history: Sequence[_HistoryCommit],
    changes_by_commit: Mapping[str, Sequence[_DiffEntry]],
) -> tuple[_HistoryCommit, ...]:
    current_path: str | None = anchor_path
    events: list[_HistoryCommit] = []
    for commit in history:
        if current_path is None:
            continue
        candidates = [
            entry
            for entry in changes_by_commit[commit.sha]
            if entry.new_path == current_path
        ]
        if len(candidates) > 1:
            raise AmbiguousLineageError(
                f"multiple Git changes lead to {current_path} at {commit.sha}"
            )
        if not candidates:
            continue

        entry = candidates[0]
        parent_sha = commit.first_parent_sha
        if entry.kind in {"M", "T"}:
            if parent_sha is None or entry.old_path is None:
                raise HistoryScopesError(
                    f"Git reported an invalid modification for {current_path} at {commit.sha}"
                )
            if repository.blob_sha(parent_sha, entry.old_path) != repository.blob_sha(
                commit.sha,
                entry.new_path,
            ):
                events.append(commit)
        elif entry.kind == "R":
            if entry.old_path is None:
                raise HistoryScopesError(f"Git reported a rename without a source at {commit.sha}")
            events.append(commit)
            current_path = entry.old_path
        elif entry.kind == "C":
            if parent_sha is None or entry.old_path is None or entry.new_path is None:
                raise HistoryScopesError(f"Git reported an invalid copy at {commit.sha}")
            _assert_unambiguous_copy_origin(repository, parent_sha, commit.sha, entry)
            events.append(commit)
            current_path = None
        elif entry.kind == "A":
            events.append(commit)
            current_path = None
        else:
            raise HistoryScopesError(f"unsupported lineage change at {commit.sha}")
    return tuple(events)


def _assert_unambiguous_copy_origin(
    repository: _GitRepository,
    parent_sha: str,
    commit_sha: str,
    entry: _DiffEntry,
) -> None:
    assert entry.old_path is not None
    assert entry.new_path is not None
    source_blob = repository.blob_sha(parent_sha, entry.old_path)
    destination_blob = repository.blob_sha(commit_sha, entry.new_path)
    if source_blob != destination_blob:
        return
    matching_paths = tuple(
        tree_entry.path
        for tree_entry in repository.tree_entries(parent_sha)
        if tree_entry.object_type == "blob"
        and tree_entry.mode in _REGULAR_FILE_MODES
        and tree_entry.object_sha == destination_blob
    )
    if matching_paths != (entry.old_path,):
        raise AmbiguousLineageError(
            "copy origin is ambiguous or cannot be demonstrated for "
            f"{entry.new_path} at {commit_sha}"
        )


def _scope_evidence(
    production_file: ProductionFile,
    commit: _HistoryCommit,
) -> ScopeEvidence:
    return ScopeEvidence(
        source_path=production_file.source_path,
        source_loc=production_file.source_loc,
        evidence_commit_sha=commit.sha,
        evidence_committer_date_utc=commit.committer_date_utc,
        evidence_first_parent_distance=commit.distance,
    )


def _validate_scope_sets(scopes: Mapping[str, Sequence[ScopeEvidence]]) -> None:
    full_paths = {evidence.source_path for evidence in scopes["full"]}
    if not full_paths:
        raise ScopeInvariantError("full scope must contain production files")

    previous_paths: set[str] = set()
    for window in ("3", "6", "9", "12"):
        current_paths = {evidence.source_path for evidence in scopes[window]}
        if not current_paths:
            raise ScopeInvariantError(f"{window}-month scope must not be empty")
        if previous_paths and not previous_paths.issubset(current_paths):
            raise ScopeInvariantError("restricted scopes are not nested")
        if not current_paths.issubset(full_paths):
            raise ScopeInvariantError(f"{window}-month scope is not a subset of full")
        previous_paths = current_paths
    if all(
        {evidence.source_path for evidence in scopes[window]} == full_paths
        for window in ("3", "6", "9", "12")
    ):
        raise ScopeInvariantError(
            "at least one restricted scope must be a proper subset of full"
        )


def _validated_paths(name: str, paths: Sequence[str]) -> tuple[str, ...]:
    if isinstance(paths, (str, bytes)):
        raise ValueError(f"{name} must be a sequence of repository paths")
    values = tuple(paths)
    if name == "production_roots" and not values:
        raise ValueError("production_roots must not be empty")
    if len(values) != len(set(values)):
        raise ValueError(f"{name} must not contain duplicate paths")
    for path in values:
        if not is_relative_posix_path(path):
            raise ValueError(f"{name} contains an invalid repository path: {path!r}")
    return values


def _is_in_any_root(path: str, roots: Sequence[str]) -> bool:
    return any(path == root or path.startswith(f"{root}/") for root in roots)


def _is_excluded(path: str, exclusions: Sequence[str]) -> bool:
    return any(path == exclusion or path.startswith(f"{exclusion}/") for exclusion in exclusions)


def _split_nul(output: bytes) -> tuple[bytes, ...]:
    if not output:
        return ()
    if not output.endswith(b"\0"):
        raise HistoryScopesError("Git did not return NUL-terminated path output")
    return tuple(token for token in output[:-1].split(b"\0"))


def _decode_git_path(value: bytes) -> str:
    try:
        path = value.decode("utf-8")
    except UnicodeDecodeError as error:
        raise HistoryScopesError("Git path is not valid UTF-8") from error
    if not is_relative_posix_path(path):
        raise HistoryScopesError(f"Git returned an unsafe repository path: {path!r}")
    return path


def _parse_git_timestamp(value: str) -> datetime:
    try:
        timestamp = datetime.fromisoformat(value)
    except ValueError as error:
        raise HistoryScopesError(f"Git returned an invalid committer timestamp: {value!r}") from error
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise HistoryScopesError("Git returned a committer timestamp without an offset")
    return timestamp.astimezone(timezone.utc)


def _physical_line_count(content: bytes) -> int:
    if not content:
        return 0
    return content.count(b"\n") + (0 if content.endswith(b"\n") else 1)


def _last_day_of_month(year: int, month: int) -> int:
    if month == 12:
        next_month = datetime(year + 1, 1, 1, tzinfo=timezone.utc)
    else:
        next_month = datetime(year, month + 1, 1, tzinfo=timezone.utc)
    return (next_month - datetime(year, month, 1, tzinfo=timezone.utc)).days


def _require_window(window: str) -> None:
    if window not in WINDOWS:
        raise ValueError(f"unknown temporal window: {window}")
