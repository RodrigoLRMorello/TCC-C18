"""Reading of the Git history of a frozen repository (proposal, Section 4.1; plan, task T06).

This is the only module that runs git. It reads Git objects only: the working tree of the clone
is never used, so the clone may even have no checkout.
"""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

# --diff-merges=first-parent exists since Git 2.31.
MINIMUM_GIT_VERSION = (2, 31)
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
GIT_SHA = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
HEADER = b"\x01commit\x01"
LOG_FORMAT = "--format=%x01commit%x01%H%x01%P%x01%ct"
# The configuration of the host must not change what git prints.
CONFIG_OVERRIDES = ("-c", "log.showRoot=true", "-c", "log.showSignature=false")
ENVIRONMENT = {
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_NO_REPLACE_OBJECTS": "1",
    "GIT_NO_LAZY_FETCH": "1",
    "GIT_TERMINAL_PROMPT": "0",
    "LANG": "C",
    "LC_ALL": "C",
}
# Section 4.1: renames and copies at 50%, unmodified files as copy sources, and no rename limit,
# so that Git never skips the detection. An empty file has no provenance to demonstrate, so it
# is never paired with another empty file.
DIFF_OPTIONS = (
    "--raw",
    "-z",
    "--no-abbrev",
    "--no-color",
    "--no-ext-diff",
    "--no-textconv",
    "--no-relative",
    "-M50%",
    "-C50%",
    "--find-copies-harder",
    "-l0",
    "--no-rename-empty",
)
LOG_ARGUMENTS = ("log", "--first-parent", "--diff-merges=first-parent", LOG_FORMAT, *DIFF_OPTIONS)
# Git warns, and still exits with 0, when it skips or narrows the detection.
SKIPPED_DETECTION = (
    b"rename detection was skipped",
    b"only found copies from modified paths",
    b"renameLimit",
)
UNREADABLE_PARENT = ("Could not read", "Failed to traverse parents", "bad object")


class HistoryError(Exception):
    """The history cannot support the temporal scopes; the code becomes the failure code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


@dataclass(frozen=True)
class Change:
    """One entry of the raw diff of a commit against its first parent."""

    status: str
    score: int | None
    old_mode: str
    new_mode: str
    old_blob: str
    new_blob: str
    path: str
    source_path: str | None = None

    @property
    def changes_content(self) -> bool:
        return self.old_blob != self.new_blob


@dataclass(frozen=True)
class Commit:
    """One commit of the first-parent line, with its diff against the first parent."""

    sha: str
    parents: tuple[str, ...]
    committer_date: datetime
    changes: tuple[Change, ...]

    @property
    def first_parent(self) -> str | None:
        return self.parents[0] if self.parents else None


@dataclass(frozen=True)
class TreeFile:
    """One blob of a commit tree."""

    path: str
    mode: str
    blob: str


@dataclass(frozen=True)
class GitRepository:
    """A clone read through the git command line."""

    path: Path
    executable: str = "git"

    def run(self, *arguments: str, input: bytes | None = None) -> bytes:
        finished = self._run(*arguments, input=input)
        if finished.returncode != 0:
            detail = finished.stderr.decode("utf-8", "replace").strip()
            raise HistoryError("git-failed", f"git {arguments[0]} failed: {detail}")
        if any(marker in finished.stderr for marker in SKIPPED_DETECTION):
            raise HistoryError(
                "undemonstrable-provenance", "git skipped part of the rename and copy detection"
            )
        return finished.stdout

    def version(self) -> str:
        """Version of git, which must support the first-parent diff of merges."""
        return supported_version(self.run("--version").decode("utf-8", "replace"))

    def check_complete(self) -> None:
        """Refuse a clone whose history is cut, rewritten or fetched on demand."""
        if self.run("rev-parse", "--is-shallow-repository").strip() == b"true":
            raise HistoryError("shallow-history", "the clone is shallow")
        grafts = Path(os.fsdecode(self.run("rev-parse", "--git-path", "info/grafts").strip()))
        if (grafts if grafts.is_absolute() else self.path / grafts).exists():
            raise HistoryError("rewritten-history", "the clone has a grafts file")
        pattern = r"^remote\..*\.promisor$|^extensions\.partialclone$"
        promisor = self._run("config", "--get-regexp", pattern).stdout.strip()
        if promisor:
            raise HistoryError("incomplete-history", "the clone is partial and fetches on demand")

    def resolve_commit(self, sha: str) -> str:
        """The anchor must be the full SHA of a commit of the clone."""
        if not GIT_SHA.fullmatch(sha):
            raise HistoryError("invalid-anchor", f"{sha!r} is not a full lowercase Git SHA")
        finished = self._run(
            "rev-parse", "--verify", "--quiet", "--end-of-options", f"{sha}^{{commit}}"
        )
        resolved = finished.stdout.decode("ascii", "replace").strip()
        if finished.returncode != 0 or resolved != sha:
            raise HistoryError("invalid-anchor", f"{sha} is not a commit of the clone")
        return resolved

    def first_parent_history(self, anchor: str) -> list[Commit]:
        """Every commit from the anchor to the root, following the first parent (Section 4.1)."""
        try:
            output = self.run(*LOG_ARGUMENTS, "--end-of-options", anchor, "--")
        except HistoryError as error:
            # LC_ALL=C keeps these git messages in English.
            if error.code == "git-failed" and any(m in error.message for m in UNREADABLE_PARENT):
                raise HistoryError("missing-parent", error.message) from error
            raise
        commits = parse_log(output)
        if not commits or commits[0].sha != anchor:
            raise HistoryError("invalid-anchor", f"the history does not start at {anchor}")
        for newer, older in zip(commits, commits[1:]):
            if newer.first_parent != older.sha:
                reason = f"{newer.sha} is followed by {older.sha}, not by its first parent"
                raise HistoryError("missing-parent", reason)
        last = commits[-1]
        if last.parents:
            reason = f"the walk stopped at {last.sha}, whose parent {last.first_parent} is absent"
            raise HistoryError("missing-parent", reason)
        missing = self.missing_objects(parent for commit in commits for parent in commit.parents)
        if missing:
            raise HistoryError("missing-parent", f"parent commits are absent: {missing[:3]}")
        return commits

    def changes_without_source(self, commit: Commit, source_path: str) -> tuple[Change, ...]:
        """The diff of a commit when one path cannot be the source of a rename or copy."""
        if commit.first_parent is None:
            raise HistoryError("inconsistent-history", f"the root {commit.sha} has no sources")
        output = self.run(
            "diff-tree",
            "-r",
            "--no-commit-id",
            *DIFF_OPTIONS,
            "--end-of-options",
            commit.first_parent,
            commit.sha,
            "--",
            f":(exclude,literal){source_path}",
        )
        return tuple(parse_changes(output))

    def tree_files(self, commit: str) -> list[TreeFile]:
        """The blobs of a commit tree, read from the object database."""
        output = self.run("ls-tree", "-r", "-z", "--full-tree", "--end-of-options", commit)
        return parse_tree(output)

    def line_counts(self, blobs: Iterable[str]) -> dict[str, int]:
        """Physical lines of each blob, counted on the stored object."""
        wanted = sorted(set(blobs))
        if not wanted:
            return {}
        request = "".join(f"{blob}\n" for blob in wanted).encode("ascii")
        output = self.run("cat-file", "--batch", input=request)
        counts, position = {}, 0
        for blob in wanted:
            end = output.index(b"\n", position)
            header = output[position:end].decode("ascii", "replace").split()
            if len(header) != 3 or header[0] != blob or header[1] != "blob":
                raise HistoryError("incomplete-history", f"the blob {blob} cannot be read")
            size = int(header[2])
            counts[blob] = count_lines(output[end + 1 : end + 1 + size])
            position = end + 1 + size + 1
        return counts

    def missing_objects(self, shas: Iterable[str]) -> list[str]:
        wanted = sorted(set(shas))
        if not wanted:
            return []
        request = "".join(f"{sha}\n" for sha in wanted).encode("ascii")
        lines = self.run("cat-file", "--batch-check", input=request).decode("ascii").splitlines()
        return [line.split()[0] for line in lines if line.endswith(" missing")]

    def _run(self, *arguments: str, input: bytes | None = None) -> subprocess.CompletedProcess:
        # Inherited GIT_* variables could point git at another repository or configuration.
        environment = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        environment.update(ENVIRONMENT)
        command = [self.executable, "-C", str(self.path), *CONFIG_OVERRIDES, *arguments]
        try:
            return subprocess.run(
                command, input=input, capture_output=True, env=environment, check=False
            )
        except OSError as error:
            raise HistoryError("git-unavailable", f"git could not be started: {error}") from error


def supported_version(text: str) -> str:
    """The version printed by `git --version`, if it is recent enough."""
    text = text.strip()
    # Some builds add a suffix, as in "git version 2.39.3 (Apple Git-145)".
    match = re.fullmatch(r"git version (\d+)\.(\d+)\S*(?: \([^()]*\))?", text)
    if match is None:
        raise HistoryError("unsupported-git", f"unknown git version: {text!r}")
    if (int(match[1]), int(match[2])) < MINIMUM_GIT_VERSION:
        minimum = ".".join(map(str, MINIMUM_GIT_VERSION))
        raise HistoryError("unsupported-git", f"{text} is older than Git {minimum}")
    return text.removeprefix("git version ")


def recorded_command(anchor: str) -> list[str]:
    """The history command as the evidence records it, without host paths."""
    return ["git", *CONFIG_OVERRIDES, *LOG_ARGUMENTS, "--end-of-options", anchor, "--"]


def parse_log(output: bytes) -> list[Commit]:
    """Commits of `git log -z --raw` with the header of LOG_FORMAT."""
    tokens = output.split(b"\0")
    commits: list[Commit] = []
    header: bytes | None = None
    changes: list[Change] = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token.startswith(HEADER):
            if header is not None:
                commits.append(_commit(header, changes))
            header, changes = token, []
            index += 1
        elif token in (b"", b"\n"):
            index += 1
        elif header is None:
            raise HistoryError("git-failed", "git log printed a change before any commit")
        else:
            change, index = _change(tokens, index)
            changes.append(change)
    if header is not None:
        commits.append(_commit(header, changes))
    return commits


def parse_changes(output: bytes) -> list[Change]:
    """Changes of `git diff-tree -z --raw`."""
    tokens = output.split(b"\0")
    changes, index = [], 0
    while index < len(tokens):
        if tokens[index] in (b"", b"\n"):
            index += 1
            continue
        change, index = _change(tokens, index)
        changes.append(change)
    return changes


def parse_tree(output: bytes) -> list[TreeFile]:
    """Blobs of `git ls-tree -r -z`; submodules are not files of the repository."""
    files = []
    for entry in output.split(b"\0"):
        if not entry:
            continue
        metadata, _, path = entry.partition(b"\t")
        mode, kind, sha = metadata.decode("ascii").split(" ")
        if kind == "blob":
            files.append(TreeFile(path=_path(path), mode=mode, blob=sha))
    return files


def count_lines(content: bytes) -> int:
    """Physical lines: line feeds, plus a last line without one."""
    return content.count(b"\n") + (1 if content and not content.endswith(b"\n") else 0)


def _commit(header: bytes, changes: list[Change]) -> Commit:
    _, _, sha, parents, timestamp = header.decode("ascii").split("\x01")
    return Commit(
        sha=sha,
        parents=tuple(parents.split()),
        committer_date=EPOCH + timedelta(seconds=int(timestamp)),
        changes=tuple(changes),
    )


def _change(tokens: list[bytes], index: int) -> tuple[Change, int]:
    metadata = tokens[index].lstrip(b"\n")
    fields = metadata[1:].decode("ascii", "replace").split(" ")
    if not metadata.startswith(b":") or len(fields) != 5:
        raise HistoryError("git-failed", f"unexpected diff entry: {metadata[:80]!r}")
    old_mode, new_mode, old_blob, new_blob, status = fields
    letter = status[:1]
    score = int(status[1:]) if status[1:] else None
    paths = 2 if letter in ("R", "C") else 1
    raw_names = tokens[index + 1 : index + 1 + paths]
    if len(raw_names) != paths or not all(raw_names):
        raise HistoryError("git-failed", f"a diff entry lacks a path: {metadata[:80]!r}")
    names = [_path(token) for token in raw_names]
    change = Change(
        status=letter,
        score=score,
        old_mode=old_mode,
        new_mode=new_mode,
        old_blob=old_blob,
        new_blob=new_blob,
        path=names[-1],
        source_path=names[0] if paths == 2 else None,
    )
    return change, index + 1 + paths


def _path(raw: bytes) -> str:
    # Lossless: a path that is not UTF-8 survives until something needs to write it.
    return raw.decode("utf-8", "surrogateescape")
