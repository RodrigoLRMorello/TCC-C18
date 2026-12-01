"""Git process boundary, raw parsers and checkout integrity checks."""

from __future__ import annotations

import io
import os
import re
import subprocess
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from mutation_analysis.history.models import (
    HistoryScopesError,
    ShallowRepositoryError,
    _DIFF_OPTIONS,
    _DiffEntry,
    _EMPTY_TREE_SHA,
    _GIT_TIMEOUT_SECONDS,
    _HISTORY_HEADER,
    _HistoryCommit,
    _TreeEntry,
)


class GitRepository:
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
    # Git history contains literal names that need not be portable filenames.
    # Artifact writers still enforce their separate portable path contract.
    if (not path or any(ord(character) < 32 for character in path)
            or any(part in {"", ".", ".."} for part in path.split("/"))):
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


def validate_checkout(repository_path: Path, anchor_revision: str) -> str:
    """Require a clean repository root at the full anchor, without changing HEAD."""
    return _validate_checkout(GitRepository(repository_path), anchor_revision)[0]


def _validate_checkout(
    repository: GitRepository, anchor_revision: str, *, include_changes: bool = False,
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
