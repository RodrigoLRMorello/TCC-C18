"""Production inventory and the five temporal scopes of a unit (proposal, Sections 4.1 and 4.2).

Everything here is a pure function of the history read by git_history, except mine_unit, which
reads the history, and preserve_scopes, which writes the result.
"""

from __future__ import annotations

import calendar
import re
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from temporal_analysis.artifacts import ArtifactsRoot
from temporal_analysis.csv_contracts import TEMPORAL_SCOPES, WINDOWS
from temporal_analysis.csv_documents import format_timestamp, serialize_csv
from temporal_analysis.git_history import (
    ENVIRONMENT,
    Change,
    Commit,
    GitRepository,
    HistoryError,
    TreeFile,
    recorded_command,
)
from temporal_analysis.json_documents import schema_contents

LANGUAGE_EXTENSIONS = {"java": ".java", "python": ".py"}
# Symbolic links and submodules are not source files.
REGULAR_FILE_MODES = frozenset({"100644", "100755"})
RESTRICTED_WINDOWS = tuple(window for window in WINDOWS if window != "full")
# Proposal, Section 4.2: 3 ⊆ 6 ⊆ 9 ⊆ 12 ⊆ full.
NESTING = (*RESTRICTED_WINDOWS, "full")
SCOPES_FILE = "temporal-scopes.csv"
EVIDENCE_FILE = "history-evidence.json"
RELATIVE_PATH = re.compile(schema_contents("common")["$defs"]["relative-path"]["pattern"])


@dataclass(frozen=True)
class Modification:
    """An eligible modification of a lineage, with its distance along the first parent."""

    distance: int
    commit_sha: str
    committer_date: datetime


@dataclass(frozen=True)
class ProvenanceEvent:
    """A rename or copy that decides where a production lineage continues or begins."""

    commit: Commit
    change: Change


@dataclass(frozen=True)
class Lineages:
    """Eligible modifications of each anchor file, nearest first, and the events to check."""

    modifications: Mapping[str, tuple[Modification, ...]]
    provenance_events: tuple[ProvenanceEvent, ...]


@dataclass(frozen=True)
class ScopeFile:
    """A production file in a window, with the evidence that put it there."""

    path: str
    evidence: Modification
    loc: int


@dataclass(frozen=True)
class ScopeProblem:
    """A rule of Section 4.2 that the scopes break; the code becomes the failure code."""

    code: str
    message: str


@dataclass(frozen=True)
class Roots:
    """Roots and exclusions of the project profile."""

    production: tuple[str, ...]
    tests: tuple[str, ...]
    excluded: tuple[str, ...]


@dataclass(frozen=True)
class TemporalScopes:
    """The five scopes of a unit and the evidence of how they were mined."""

    unit_id: str
    anchor_sha: str
    anchor_committer_date: datetime
    cutoffs: Mapping[str, datetime]
    windows: Mapping[str, Mapping[str, ScopeFile]]
    git_version: str
    first_parent_commits: int
    root_commit_sha: str
    provenance_checks: int
    roots: Roots
    unmatched_excluded_paths: tuple[str, ...]

    def path_sets(self) -> dict[str, set[str]]:
        return {window: set(files) for window, files in self.windows.items()}


def is_under(path: str, root: str) -> bool:
    """A root names a folder or a single file."""
    return path == root or path.startswith(f"{root}/")


def production_files(tree: Iterable[TreeFile], language: str, roots: Roots) -> list[TreeFile]:
    """Tracked files of the language inside the production roots, minus tests and exclusions."""
    extension = LANGUAGE_EXTENSIONS[language]
    removed = (*roots.tests, *roots.excluded)
    selected = []
    for file in tree:
        if file.mode not in REGULAR_FILE_MODES or not file.path.endswith(extension):
            continue
        if not any(is_under(file.path, root) for root in roots.production):
            continue
        if any(is_under(file.path, root) for root in removed):
            continue
        _check_representable(file.path)
        selected.append(file)
    return sorted(selected, key=lambda file: file.path)


def calendar_cutoff(anchor_date: datetime, months: int) -> datetime:
    """Subtract calendar months; a day missing in the target month becomes its last day."""
    year, month_index = divmod(anchor_date.year * 12 + anchor_date.month - 1 - months, 12)
    month = month_index + 1
    day = min(anchor_date.day, calendar.monthrange(year, month)[1])
    return anchor_date.replace(year=year, month=month, day=day)


def trace_lineages(history: Sequence[Commit], anchor_paths: Iterable[str]) -> Lineages:
    """Follow each anchor file back to the commit that created or copied it (Section 4.1)."""
    names = {path: path for path in anchor_paths}  # name after the commit -> path in the anchor
    found: dict[str, list[Modification]] = {path: [] for path in names}
    events: list[ProvenanceEvent] = []
    for distance, commit in enumerate(history):
        older_names: dict[str, str] = {}
        ended: set[str] = set()
        for change in commit.changes:
            if change.status == "D":
                if change.path in names:
                    reason = f"{change.path} is deleted in {commit.sha} but exists after it"
                    raise HistoryError("inconsistent-history", reason)
                continue
            if change.status not in ("A", "C", "M", "R", "T"):
                reason = f"unexpected status {change.status!r} in {commit.sha}"
                raise HistoryError("inconsistent-history", reason)
            anchor_path = names.get(change.path)
            if anchor_path is None:
                continue
            if change.status in ("M", "T") and not change.changes_content:
                continue  # only the permission changed
            if change.status == "R":
                if change.source_path in older_names:
                    reason = f"{change.source_path} is renamed twice in {commit.sha}"
                    raise HistoryError("inconsistent-history", reason)
                older_names[change.source_path] = anchor_path
            if change.status in ("R", "C"):
                events.append(ProvenanceEvent(commit, change))
            if change.status in ("A", "C", "R"):
                ended.add(change.path)
            found[anchor_path].append(Modification(distance, commit.sha, commit.committer_date))
        # Every change of a commit is read against the names after it, then the names move.
        for name in ended:
            del names[name]
        for older_name, anchor_path in older_names.items():
            if older_name in names:
                reason = f"{older_name} is renamed in {commit.sha} but still exists after it"
                raise HistoryError("inconsistent-history", reason)
            names[older_name] = anchor_path
    if names:
        reason = f"lineages without a beginning: {sorted(names.values())[:3]}"
        raise HistoryError("inconsistent-history", reason)
    return Lineages(
        modifications={path: tuple(items) for path, items in found.items()},
        provenance_events=tuple(events),
    )


def needs_tie_check(event: ProvenanceEvent) -> bool:
    """A tie can involve a rename only when the commit deletes or renames a file.

    A rename always qualifies, since its own commit renames a file; a copy qualifies only when
    the same commit also deletes or renames one.
    """
    return any(change.status in ("D", "R") for change in event.commit.changes)


def is_source_tie(chosen: Change, alternative: Change | None) -> bool:
    """Another source is exactly as similar as the chosen one, and the choice changes the lineage.

    Two copies end the lineage in the same commit whatever their source, so only a tie that
    involves a rename leaves the provenance undemonstrable.
    """
    if alternative is None or alternative.status not in ("R", "C"):
        return False
    if alternative.score != chosen.score:
        return False
    return "R" in (chosen.status, alternative.status)


def evidence_for(
    modifications: Sequence[Modification], anchor_date: datetime, cutoff: datetime | None
) -> Modification | None:
    """The nearest eligible modification inside [cutoff, anchor]; without a cutoff, the nearest."""
    for modification in modifications:
        if cutoff is None or cutoff <= modification.committer_date <= anchor_date:
            return modification
    return None


def scope_problems(
    scopes: Mapping[str, Collection[str]], within: Collection[str] | None = None
) -> list[ScopeProblem]:
    """Nesting, non-empty restricted windows and at least one proper subset of full.

    With `within`, the rules apply to the intersection with it, as the mutation target requires.
    """
    sets = {window: set(scopes[window]) for window in WINDOWS}
    if within is not None:
        sets = {window: files & set(within) for window, files in sets.items()}
    problems = []
    for smaller, larger in zip(NESTING, NESTING[1:]):
        outside = sorted(sets[smaller] - sets[larger])
        if outside:
            message = f"the window {smaller} has files outside the window {larger}: {outside[:3]}"
            problems.append(ScopeProblem("window-not-nested", message))
    for window in RESTRICTED_WINDOWS:
        if not sets[window]:
            problems.append(ScopeProblem("empty-window", f"the window {window} has no file"))
    if not any(sets[window] < sets["full"] for window in RESTRICTED_WINDOWS):
        message = "no restricted window is a proper subset of the window full"
        problems.append(ScopeProblem("no-restricted-difference", message))
    return problems


def mine_unit(
    repository: GitRepository, *, unit_id: str, anchor_sha: str, language: str, roots: Roots
) -> TemporalScopes:
    """Read the history of a unit and build its five scopes."""
    git_version = repository.version()
    repository.check_complete()
    anchor = repository.resolve_commit(anchor_sha)
    tree = repository.tree_files(anchor)
    production = production_files(tree, language, roots)
    if not production:
        raise HistoryError("empty-production", "no production file matches the project profile")
    history = repository.first_parent_history(anchor)
    lineages = trace_lineages(history, [file.path for file in production])
    anchor_date = history[0].committer_date
    cutoffs = {window: calendar_cutoff(anchor_date, int(window)) for window in RESTRICTED_WINDOWS}
    checks = 0
    for event in lineages.provenance_events:
        if not needs_tie_check(event):
            continue
        checks += 1
        alternatives = repository.changes_without_source(event.commit, event.change.source_path)
        alternative = next((item for item in alternatives if item.path == event.change.path), None)
        if alternative is None:
            reason = f"{event.change.path} disappears from {event.commit.sha} without its source"
            raise HistoryError("inconsistent-history", reason)
        if is_source_tie(event.change, alternative):
            # Amendment of Section 4.1 (see the methodology document of the coverage batch): a tie
            # refuses the candidate only when the choice of origin moves a file to another window.
            if tie_changes_windows(repository, event, alternative, lineages, anchor_date, cutoffs):
                reason = (
                    f"{event.change.path} in {event.commit.sha} is as similar to "
                    f"{alternative.source_path} as to {event.change.source_path}, and the choice "
                    "moves the file to another window"
                )
                raise HistoryError("ambiguous-provenance", reason)
    loc = repository.line_counts(file.blob for file in production)
    windows: dict[str, dict[str, ScopeFile]] = {}
    for window in WINDOWS:
        selected = {}
        for file in production:
            modifications = lineages.modifications[file.path]
            evidence = evidence_for(modifications, anchor_date, cutoffs.get(window))
            if evidence is not None:
                selected[file.path] = ScopeFile(file.path, evidence, loc[file.blob])
        windows[window] = selected
    unmatched = tuple(
        path for path in roots.excluded if not any(is_under(file.path, path) for file in tree)
    )
    return TemporalScopes(
        unit_id=unit_id,
        anchor_sha=anchor,
        anchor_committer_date=anchor_date,
        cutoffs=cutoffs,
        windows=windows,
        git_version=git_version,
        first_parent_commits=len(history),
        root_commit_sha=history[-1].sha,
        provenance_checks=checks,
        roots=roots,
        unmatched_excluded_paths=unmatched,
    )


def scope_rows(scopes: TemporalScopes) -> list[dict[str, Any]]:
    """Rows of the temporal-scopes contract (plan, Section 7.3)."""
    return [
        {
            "unit_id": scopes.unit_id,
            "window": window,
            "source_path": path,
            "anchor_sha": scopes.anchor_sha,
            "cutoff_utc": scopes.cutoffs.get(window),
            "evidence_commit_sha": file.evidence.commit_sha,
            "evidence_committer_date_utc": file.evidence.committer_date,
            "evidence_first_parent_distance": file.evidence.distance,
            "source_loc": file.loc,
        }
        for window in WINDOWS
        for path, file in sorted(scopes.windows[window].items())
    ]


def evidence_document(scopes: TemporalScopes) -> dict[str, Any]:
    """The history-evidence document: how the scopes were mined."""
    windows = []
    for window in WINDOWS:
        files = scopes.windows[window].values()
        cutoff = scopes.cutoffs.get(window)
        windows.append(
            {
                "window": window,
                "cutoff_utc": None if cutoff is None else format_timestamp(cutoff),
                "files": len(files),
                "loc": sum(file.loc for file in files),
            }
        )
    return {
        "unit_id": scopes.unit_id,
        "anchor_sha": scopes.anchor_sha,
        "anchor_committer_date_utc": format_timestamp(scopes.anchor_committer_date),
        "git_version": scopes.git_version,
        "git_command": recorded_command(scopes.anchor_sha),
        "git_environment": dict(sorted(ENVIRONMENT.items())),
        "first_parent_commits": scopes.first_parent_commits,
        "root_commit_sha": scopes.root_commit_sha,
        "provenance_checks": scopes.provenance_checks,
        "production_roots": list(scopes.roots.production),
        "test_roots": list(scopes.roots.tests),
        "excluded_paths": list(scopes.roots.excluded),
        "unmatched_excluded_paths": list(scopes.unmatched_excluded_paths),
        "windows": windows,
    }


def preserve_scopes(root: ArtifactsRoot, folder: Path, scopes: TemporalScopes) -> list[Path]:
    """Preserve the scopes of a unit and their evidence as sources."""
    rows = serialize_csv(TEMPORAL_SCOPES, scope_rows(scopes))
    evidence = evidence_document(scopes)
    return [
        root.write_json(root.relative(folder / EVIDENCE_FILE), evidence, "history-evidence"),
        root.write_text(root.relative(folder / SCOPES_FILE), rows),
    ]


def _check_representable(path: str) -> None:
    try:
        path.encode("utf-8")
    except UnicodeEncodeError as error:
        raise HistoryError("unrepresentable-path", f"{path!r} is not UTF-8") from error
    if not RELATIVE_PATH.search(path):
        reason = f"{path!r} cannot be written as a repository path of the datasets"
        raise HistoryError("unrepresentable-path", reason)


def tie_changes_windows(
    repository: GitRepository,
    event: ProvenanceEvent,
    alternative: Change,
    lineages: Lineages,
    anchor_date: datetime,
    cutoffs: Mapping[str, datetime],
) -> bool:
    """Whether the choice between two equally similar origins changes the window of a file.

    Each anchor file continued through the tie is compared under both origins: the newest eligible
    modification decides the window, so the choice matters when some cutoff separates the two.
    An alternative with no history to compare is treated as a change, since it cannot be shown
    to be harmless.
    """
    if event.commit.first_parent is None:
        return True
    owners = [
        path for path, mods in lineages.modifications.items()
        if any(m.commit_sha == event.commit.sha for m in mods)
    ]
    if not owners:
        return True
    older = repository.run(
        "log", "--first-parent", "--format=%cI", event.commit.first_parent, "--",
        alternative.source_path or alternative.path,
    ).decode().split()
    older_dates = [datetime.fromisoformat(value) for value in older]
    for path in owners:
        mods = lineages.modifications[path]
        distance = next(m.distance for m in mods if m.commit_sha == event.commit.sha)
        chosen = [m.committer_date for m in mods]
        alternative_dates = [m.committer_date for m in mods if m.distance <= distance] + older_dates
        if not alternative_dates:
            return True
        for cutoff in cutoffs.values():
            if (max(chosen) >= cutoff) != (max(alternative_dates) >= cutoff):
                return True
    return False
