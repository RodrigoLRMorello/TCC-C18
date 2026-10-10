"""Git-backed production inventories and temporal file scopes for the independent mutation track."""

from __future__ import annotations

import io
import os
import re
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from types import MappingProxyType

from mutation_analysis.paths import is_relative_posix_path


WINDOWS = ("full", "3", "6", "9", "12")
_WINDOW_MONTHS = MappingProxyType({"3": 3, "6": 6, "9": 9, "12": 12})
_EMPTY_TREE_SHA = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
_REGULAR_FILE_MODES = frozenset({"100644", "100755"})
_GIT_TIMEOUT_SECONDS = 30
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


class _GitRepository:
    """Small Git boundary that preserves the first-parent mining rules."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._tree_cache: dict[str, tuple[_TreeEntry, ...]] = {}
        self._diff_cache: dict[tuple[str, str], tuple[_DiffEntry, ...]] = {}

    def resolve_commit(self, revision: str) -> str:
        """Resolve a caller-supplied revision to its immutable full commit SHA."""
        return self._text("rev-parse", "--verify", f"{revision}^{{commit}}")

    def ensure_complete_first_parent_history(
        self, anchor_sha: str, *, include_changes: bool = False,
    ) -> tuple[_HistoryCommit, ...]:
        """Read every commit from the anchor through the real root by first parent."""
        if self._text("rev-parse", "--is-shallow-repository").lower() == "true":
            raise ShallowRepositoryError(
                "repository is shallow; complete first-parent history is required"
            )

        configuration = self._text("config", "--local", "--list").splitlines()
        if any(line.startswith("extensions.partialclone=") or re.match(
            r"remote\..*\.promisor=", line,
        ) for line in configuration):
            raise HistoryScopesError("partial clone cannot prove complete history without fetching")
        if include_changes:
            version = self._text("--version")
            match = re.search(r"git version (\d+)\.(\d+)", version)
            if match is None or tuple(map(int, match.groups())) < (2, 31):
                raise HistoryScopesError("Git >=2.31 is required for first-parent merge diffs")
            records = _history_records(self._run(
                "log", "--first-parent", "--diff-merges=first-parent",
                "--format=%x01commit%x01%H%x09%P%x09%cI", *_DIFF_OPTIONS,
                "--end-of-options", anchor_sha, "--",
            ))
        else:
            output = self._text(
                "log", "--first-parent", "--format=%H%x09%P%x09%cI", anchor_sha, "--",
            )
            records = [(line, ()) for line in output.splitlines()]
        commits: list[_HistoryCommit] = []
        for distance, (line, changes) in enumerate(records):
            fields = line.split("\t")
            if len(fields) != 3:
                raise HistoryScopesError("Git returned an invalid first-parent history record")
            sha, parents, timestamp = fields
            parent_shas = tuple(parent for parent in parents.split(" ") if parent)
            if any(not re.fullmatch(r"[0-9a-f]{40}", value) for value in (sha, *parent_shas)):
                raise HistoryScopesError("Git returned an invalid first-parent commit identity")
            first_parent = parent_shas[0] if parent_shas else None
            commits.append(
                _HistoryCommit(
                    sha=sha,
                    first_parent_sha=first_parent,
                    committer_date_utc=_parse_git_timestamp(timestamp),
                    distance=distance,
                )
            )
            if include_changes:
                self._diff_cache[(first_parent or _EMPTY_TREE_SHA, sha)] = changes

        if not commits:
            raise HistoryScopesError("Git returned an empty first-parent history")
        if commits[0].sha != anchor_sha:
            raise HistoryScopesError("first-parent history diverges from the requested anchor")
        for index, commit in enumerate(commits[:-1]):
            if commit.first_parent_sha != commits[index + 1].sha:
                raise HistoryScopesError("first-parent history is incomplete or discontinuous")
        if commits[-1].first_parent_sha is not None:
            raise HistoryScopesError("first-parent history did not reach a root commit")
        identities = [commit.sha for commit in commits]
        verified = self._run(
            "cat-file", "--batch-check=%(objectname) %(objecttype)",
            input_data=("\n".join(identities) + "\n").encode("ascii"),
        ).splitlines()
        expected = [f"{sha} commit".encode("ascii") for sha in identities]
        if verified != expected:
            # cat-file returns exit zero even when an input object is missing.
            raise HistoryScopesError("first-parent commit objects are missing or inconsistent")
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

        result = _raw_changes(self._run(
            "diff-tree", "-r", "--no-commit-id", *_DIFF_OPTIONS,
            parent_sha, commit_sha, "--",
        ))
        self._diff_cache[cache_key] = result
        return result

    def changes_without_source(
        self, commit: _HistoryCommit, source: str,
    ) -> tuple[_DiffEntry, ...]:
        """Ask Git for its alternative pairing using the same similarity policy."""
        return _raw_changes(self._run(
            "diff-tree", "-r", "--no-commit-id", *_DIFF_OPTIONS,
            commit.first_parent_sha or _EMPTY_TREE_SHA, commit.sha, "--",
            f":(exclude,literal){source}",
        ))

    def file_bytes(self, commit_sha: str, path: str) -> bytes:
        """Read one anchor-tree file without consulting the working tree."""
        return self._run("show", f"{commit_sha}:{path}")

    def blob_bytes(self, identities: Sequence[str]) -> dict[str, bytes]:
        """Read exact immutable blobs in one checked batch, without filters or textconv."""
        ordered = sorted(set(identities))
        if not all(re.fullmatch(r"[0-9a-f]{40}", identity) for identity in ordered):
            raise HistoryScopesError("batch blob IDs must be complete Git object IDs")
        if not ordered:
            return {}
        stream = io.BytesIO(self._run("cat-file", "--batch", input_data=(
            "\n".join(ordered) + "\n"
        ).encode("ascii")))
        contents = {}
        for identity in ordered:
            header = stream.readline().rstrip(b"\n").split(b" ")
            if (len(header) != 3 or header[0] != identity.encode("ascii")
                    or header[1] != b"blob" or not header[2].isdigit()):
                raise HistoryScopesError("batch blob identity, type or size differs")
            size = int(header[2])
            content = stream.read(size)
            if len(content) != size or stream.read(1) != b"\n":
                raise HistoryScopesError("batch blob content is truncated")
            contents[identity] = content
        if stream.read():
            raise HistoryScopesError("unexpected trailing batch blob data")
        return contents

    def _text(self, *arguments: str) -> str:
        output = self._run(*arguments)
        try:
            return output.decode("utf-8").strip()
        except UnicodeDecodeError as error:
            raise HistoryScopesError("Git returned non-UTF-8 text output") from error

    def _run(self, *arguments: str, input_data: bytes | None = None) -> bytes:
        command = ["git", "--no-replace-objects", "-C", str(self.path),
                   "-c", "log.showRoot=true", "-c", "log.showSignature=false", *arguments]
        environment = {key: value for key, value in os.environ.items()
                       if not key.upper().startswith("GIT_")}
        environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                           GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0",
                           LANG="C", LC_ALL="C")
        try:
            completed = subprocess.run(
                command,
                check=False,
                shell=False,
                capture_output=True,
                input=input_data,
                timeout=_GIT_TIMEOUT_SECONDS,
                env=environment,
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
        if any(marker in completed.stderr for marker in (
            b"rename detection was skipped", b"only found copies from modified paths", b"renameLimit",
        )):
            raise HistoryScopesError("Git skipped part of the rename/copy detection")
        return completed.stdout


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
                              history, changes_by_commit)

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


def _raw_entry(tokens: Sequence[bytes], index: int) -> tuple[_DiffEntry, int]:
    """Parse one raw diff, consuming paths by position even when they resemble metadata."""
    metadata = tokens[index].lstrip(b"\n")
    fields = metadata[1:].split() if metadata.startswith(b":") else []
    if len(fields) != 5:
        raise HistoryScopesError("Git returned malformed raw diff metadata")
    old_mode, new_mode, old_blob, new_blob, status = fields
    if (not all(re.fullmatch(rb"[0-7]{6}", mode) for mode in (old_mode, new_mode))
            or not all(re.fullmatch(rb"[0-9a-f]{40}", blob) for blob in (old_blob, new_blob))
            or not re.fullmatch(rb"(?:[RC]\d{1,3}|[AMDT])", status)
            or (status[:1] in (b"R", b"C") and int(status[1:]) > 100)):
        raise HistoryScopesError("Git returned invalid raw diff fields")
    kind = status[:1]
    count = 2 if kind in (b"R", b"C") else 1
    raw_paths = tokens[index + 1:index + 1 + count]
    if len(raw_paths) != count or not all(raw_paths):
        raise HistoryScopesError("Git returned an incomplete raw diff path record")
    paths = [_decode_git_path(path) for path in raw_paths]
    return _DiffEntry(
        status.decode("ascii"), None if kind == b"A" else paths[0],
        None if kind == b"D" else paths[-1], old_blob.decode("ascii"), new_blob.decode("ascii"),
    ), index + 1 + count


def _raw_changes(output: bytes) -> tuple[_DiffEntry, ...]:
    if output and not output.endswith(b"\0"):
        raise HistoryScopesError("Git did not terminate its raw diff output")
    tokens = output.split(b"\0")
    changes = []
    index = 0
    while index < len(tokens):
        if tokens[index] in (b"", b"\n"):
            index += 1
            continue
        entry, index = _raw_entry(tokens, index)
        changes.append(entry)
    return tuple(changes)


def _history_records(output: bytes) -> list[tuple[str, tuple[_DiffEntry, ...]]]:
    """Read one first-parent log containing commit headers and raw NUL-delimited diffs."""
    if output and not output.endswith(b"\0"):
        raise HistoryScopesError("Git did not terminate its raw history output")
    records = []
    header = None
    changes = []
    tokens = output.split(b"\0")
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token.startswith(_HISTORY_HEADER):
            if header is not None:
                records.append((header, tuple(changes)))
            try:
                header = token[len(_HISTORY_HEADER):].decode("ascii")
            except UnicodeDecodeError as error:
                raise HistoryScopesError("Git returned a non-ASCII history header") from error
            changes = []
            index += 1
        elif token in (b"", b"\n"):
            index += 1
        elif header is None:
            raise HistoryScopesError("Git returned a diff before its commit header")
        else:
            entry, index = _raw_entry(tokens, index)
            changes.append(entry)
    if header is not None:
        records.append((header, tuple(changes)))
    return records


def _trace_lineages(
    repository: _GitRepository,
    anchor_paths: Sequence[str],
    history: Sequence[_HistoryCommit],
    changes_by_commit: Mapping[str, Sequence[_DiffEntry]],
) -> Mapping[str, tuple[_HistoryCommit, ...]]:
    """Move all anchor names together, stopping copies at their destination event."""
    names = {path: path for path in anchor_paths}
    events: dict[str, list[_HistoryCommit]] = {path: [] for path in names}
    for commit in history:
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
        raise HistoryScopesError(
            f"Git returned an invalid committer timestamp: {value!r}"
        ) from error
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


def validate_checkout(repository_path: Path, anchor_revision: str) -> str:
    """Require a clean repository root at the full anchor, without changing HEAD."""
    return _validate_checkout(_GitRepository(repository_path), anchor_revision)[0]


def _validate_checkout(
    repository: _GitRepository, anchor_revision: str, *, include_changes: bool = False,
) -> tuple[str, tuple[_HistoryCommit, ...]]:
    """Return one fresh integrity audit; share its history only inside this operation."""
    repository_path = repository.path
    if not re.fullmatch(r"[0-9a-fA-F]{40}", anchor_revision):
        raise HistoryScopesError("anchor_sha: expected a complete commit SHA")
    graft_path = Path(repository._text("rev-parse", "--git-path", "info/grafts"))
    if not graft_path.is_absolute():
        graft_path = repository_path / graft_path
    if graft_path.is_file() and graft_path.read_bytes().strip():
        raise HistoryScopesError("grafted history cannot prove complete first-parent lineage")
    checkout_root = Path(repository._text("rev-parse", "--show-toplevel")).resolve()
    if checkout_root != repository_path.resolve():
        raise HistoryScopesError("repository_path: expected the checkout root")
    anchor_sha = repository.resolve_commit(anchor_revision)
    if repository.resolve_commit("HEAD") != anchor_sha:
        raise HistoryScopesError("checkout HEAD diverges from anchor_sha")
    if repository._run("status", "--porcelain=v1", "--untracked-files=all"):
        raise HistoryScopesError("checkout must be clean, including untracked files")
    history = repository.ensure_complete_first_parent_history(anchor_sha, include_changes=include_changes)
    return anchor_sha, history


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
