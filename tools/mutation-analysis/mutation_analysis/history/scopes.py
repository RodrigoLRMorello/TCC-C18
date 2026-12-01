"""Production inventories, calendar windows and rename lineage selection."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from types import MappingProxyType
from mutation_analysis.evidence.paths import is_relative_posix_path
from mutation_analysis.history.git import GitRepository as _GitRepository, _validate_checkout
from mutation_analysis.history.models import (
    AmbiguousLineageError,
    HistoryScopesError,
    ProductionFile,
    ScopeEvidence,
    ScopeInvariantError,
    TemporalScopes,
    WINDOWS,
    _DiffEntry,
    _EMPTY_TREE_SHA,
    _HistoryCommit,
    _REGULAR_FILE_MODES,
    _WINDOW_MONTHS,
)


def inventory_production_files(
    repository_path: Path,
    anchor_revision: str,
    production_roots: Sequence[str],
    excluded_paths: Sequence[str],
    language: str,
) -> tuple[ProductionFile, ...]:
    """Inventory anchor-tree production files for the configured language with physical LOC."""
    repository = _GitRepository(repository_path)
    anchor_sha, _ = _validate_checkout(repository, anchor_revision)
    return _inventory_production_files(
        repository,
        anchor_sha,
        production_roots,
        excluded_paths,
        language,
    )


def build_temporal_scopes(
    repository_path: Path,
    anchor_revision: str,
    production_roots: Sequence[str],
    excluded_paths: Sequence[str],
    language: str,
) -> TemporalScopes:
    """Build and validate the `full`, 3, 6, 9 and 12-month file scopes.

    The function is deliberately Git-backed: it compares each commit with the
    empty tree at the root or its first parent otherwise, preserving Git's 50%
    rename/copy detection. It does not invoke scientific tools or read working
    tree timestamps.
    """
    repository = _GitRepository(repository_path)
    anchor_sha, history = _validate_checkout(repository, anchor_revision, include_changes=True)
    inventory = _inventory_production_files(
        repository,
        anchor_sha,
        production_roots,
        excluded_paths,
        language,
    )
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
    lineages = _trace_lineages(repository, tuple(item.source_path for item in inventory),
                              history, changes_by_commit,
                              min(cutoff_by_window.values()), anchor_date)

    for production_file in inventory:
        events = lineages[production_file.source_path]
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


def subtract_calendar_months(value: datetime, months: int) -> datetime:
    """Subtract calendar months, clamping to the target month's final UTC day."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("value must be timezone-aware")
    if type(months) is not int or months < 0:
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
    language: str,
) -> tuple[ProductionFile, ...]:
    if language not in {"java", "python"}:
        raise HistoryScopesError("language: expected java or python")
    extension = ".java" if language == "java" else ".py"
    roots = _validated_paths("production_roots", production_roots)
    exclusions = _validated_paths("excluded_paths", excluded_paths)
    files: list[ProductionFile] = []
    for entry in repository.tree_entries(anchor_sha):
        if entry.object_type != "blob" or entry.mode not in _REGULAR_FILE_MODES:
            continue
        if not entry.path.endswith(extension):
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


def _trace_lineages(
    repository: _GitRepository,
    anchor_paths: Sequence[str],
    history: Sequence[_HistoryCommit],
    changes_by_commit: Mapping[str, Sequence[_DiffEntry]],
    oldest_cutoff: datetime,
    anchor_date: datetime,
) -> Mapping[str, tuple[_HistoryCommit, ...]]:
    """Move all anchor names together, stopping copies at their destination event."""
    names = {path: path for path in anchor_paths}
    events: dict[str, list[_HistoryCommit]] = {path: [] for path in names}
    relevant_suffix: list[bool] = [False] * len(history)
    relevant = False
    for index in range(len(history) - 1, -1, -1):
        relevant |= oldest_cutoff <= history[index].committer_date_utc <= anchor_date
        relevant_suffix[index] = relevant
    for index, commit in enumerate(history):
        older_names: dict[str, str] = {}
        ended: set[str] = set()
        seen: set[str] = set()
        changes = changes_by_commit[commit.sha]
        for entry in changes:
            if entry.kind == "D":
                if entry.old_path in names:
                    raise HistoryScopesError("deleted lineage unexpectedly exists after its deletion")
                continue
            anchor_path = names.get(entry.new_path)
            if anchor_path is None:
                continue
            if entry.new_path in seen:
                raise AmbiguousLineageError(f"multiple changes lead to {entry.new_path} at {commit.sha}")
            seen.add(entry.new_path)
            if entry.kind in {"M", "T"} and entry.old_blob == entry.new_blob:
                continue  # Permission-only changes do not modify a lineage.
            if entry.kind in {"R", "C"}:
                assert entry.old_path is not None
                if any(change.kind in {"D", "R"} for change in changes):
                    alternatives = repository.changes_without_source(commit, entry.old_path)
                    alternative = next((item for item in alternatives
                                        if item.new_path == entry.new_path), None)
                    if alternative is None:
                        raise HistoryScopesError("destination disappeared in provenance cross-check")
                    if (alternative.kind in {"R", "C"}
                            and alternative.status[1:] == entry.status[1:]
                            and "R" in {entry.kind, alternative.kind}):
                        if not relevant_suffix[index]:
                            # This event is sufficient for full-scope evidence;
                            # no older event can contribute to a temporal window.
                            events[anchor_path].append(commit)
                            ended.add(entry.new_path)
                            continue
                        raise AmbiguousLineageError(
                            f"rename/copy lineage is ambiguous for {entry.new_path} at {commit.sha}"
                        )
            if entry.kind == "R":
                if entry.old_path in older_names:
                    raise AmbiguousLineageError("a source is renamed twice in the same commit")
                older_names[entry.old_path] = anchor_path
            if entry.kind in {"A", "R", "C"}:
                ended.add(entry.new_path)
            events[anchor_path].append(commit)
        for name in ended:
            del names[name]
        for older_name, anchor_path in older_names.items():
            if older_name in names:
                raise HistoryScopesError("renamed lineage also exists under its previous name")
            names[older_name] = anchor_path
    if names:
        raise HistoryScopesError("production lineages did not reach their creation event")
    return {path: tuple(items) for path, items in events.items()}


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
    previous_paths: set[str] = set()
    for window in ("3", "6", "9", "12"):
        current_paths = {evidence.source_path for evidence in scopes[window]}
        if previous_paths and not previous_paths.issubset(current_paths):
            raise ScopeInvariantError("restricted scopes are not nested")
        if not current_paths.issubset(full_paths):
            raise ScopeInvariantError(f"{window}-month scope is not a subset of full")
        previous_paths = current_paths


def _validated_paths(name: str, paths: Sequence[str]) -> tuple[str, ...]:
    if isinstance(paths, (str, bytes)):
        raise HistoryScopesError(f"{name} must be a sequence of repository paths")
    values = tuple(paths)
    if name == "production_roots" and not values:
        raise HistoryScopesError("production_roots must not be empty")
    if len(values) != len(set(values)):
        raise HistoryScopesError(f"{name} must not contain duplicate paths")
    for path in values:
        if not is_relative_posix_path(path, allow_root=name == "production_roots"):
            raise HistoryScopesError(f"{name} contains an invalid repository path: {path!r}")
    return values


def _is_in_any_root(path: str, roots: Sequence[str]) -> bool:
    return any(root == "." or path == root or path.startswith(f"{root}/") for root in roots)


def _is_excluded(path: str, exclusions: Sequence[str]) -> bool:
    return any(path == exclusion or path.startswith(f"{exclusion}/") for exclusion in exclusions)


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


def scopes_document(project_id: str, scopes: TemporalScopes) -> dict[str, object]:
    """Serialize ordered inventory and event evidence, including empty windows."""
    def utc(value: datetime) -> str:
        return value.isoformat().replace("+00:00", "Z")

    return {
        "project_id": project_id,
        "anchor_sha": scopes.anchor_sha,
        "anchor_committer_date_utc": utc(scopes.anchor_committer_date_utc),
        "production_files": [
            {"source_path": item.source_path, "source_loc": item.source_loc}
            for item in scopes.production_files
        ],
        "windows": {
            window: {
                "cutoff_utc": None if window == "full" else utc(subtract_calendar_months(
                    scopes.anchor_committer_date_utc, _WINDOW_MONTHS[window]
                )),
                "files": [
                    {
                        "source_path": item.source_path,
                        "source_loc": item.source_loc,
                        "evidence_commit_sha": item.evidence_commit_sha,
                        "evidence_committer_date_utc": utc(item.evidence_committer_date_utc),
                        "evidence_first_parent_distance": item.evidence_first_parent_distance,
                    }
                    for item in scopes.scopes[window]
                ],
            }
            for window in WINDOWS
        },
    }
