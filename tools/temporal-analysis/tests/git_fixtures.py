"""Deterministic Git repositories for the history tests, built with git fast-import.

Each commit declares its whole tree, so a test reads as a sequence of snapshots and Git computes
the diffs. The repositories have no checkout: the history code reads objects only.
"""

from __future__ import annotations

import io
import os
import shutil
import subprocess
import tarfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from temporal_analysis.git_history import ENVIRONMENT

GIT_AVAILABLE = shutil.which("git") is not None
IDENTITY = "Fixture <fixture@example.invalid>"
# Characters that C-style quoting of fast-import paths must escape.
PATH_ESCAPES = str.maketrans({"\\": "\\\\", '"': '\\"', "\n": "\\n", "\t": "\\t"})
# A file is its text, or its text and mode, such as ("#!/bin/sh\n", "100755").
Content = str | tuple[str, str]


@dataclass(frozen=True)
class FixtureCommit:
    """One commit: label, committer date, first parent first, and the complete tree after it."""

    label: str
    date: str
    files: Mapping[str, Content]
    parents: tuple[str, ...] = ()
    author_date: str | None = None


def git(folder: Path, *arguments: str, input: bytes | None = None) -> bytes:
    environment = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    environment.update(ENVIRONMENT)
    finished = subprocess.run(
        ["git", "-C", str(folder), *arguments],
        input=input,
        capture_output=True,
        env=environment,
        check=False,
    )
    if finished.returncode != 0:
        detail = finished.stderr.decode("utf-8", "replace")
        raise RuntimeError(f"git {' '.join(arguments[:2])} failed: {detail}")
    return finished.stdout


def build_repository(
    folder: Path, commits: Sequence[FixtureCommit], head: str
) -> dict[str, str]:
    """Create the repository with main at head; return the SHA of each label."""
    git(folder.parent, "init", "--quiet", "--initial-branch=main", str(folder))
    marks = {commit.label: number for number, commit in enumerate(commits, start=1)}
    stream = io.BytesIO()
    for commit in commits:
        number = marks[commit.label]
        # A ref per commit, so that no commit inherits a parent it did not declare.
        stream.write(f"commit refs/fixtures/{number}\nmark :{number}\n".encode())
        author = _signature(commit.author_date or commit.date)
        committer = _signature(commit.date)
        stream.write(f"author {IDENTITY} {author}\ncommitter {IDENTITY} {committer}\n".encode())
        _data(stream, commit.label.encode())
        for position, parent in enumerate(commit.parents):
            keyword = "from" if position == 0 else "merge"
            stream.write(f"{keyword} :{marks[parent]}\n".encode())
        stream.write(b"deleteall\n")
        for path, content in sorted(commit.files.items()):
            text, mode = (content, "100644") if isinstance(content, str) else content
            stream.write(f"M {mode} inline {_quoted(path)}\n".encode())
            _data(stream, text.encode())
        stream.write(b"\n")
    stream.write(f"reset refs/heads/main\nfrom :{marks[head]}\n\n".encode())
    marks_file = folder / ".git" / "fixture-marks"
    git(folder, "fast-import", "--quiet", f"--export-marks={marks_file}", input=stream.getvalue())
    sha_by_mark = dict(line.split(" ") for line in marks_file.read_text().splitlines())
    marks_file.unlink()
    deletions = "".join(f"delete refs/fixtures/{number}\n" for number in marks.values())
    git(folder, "update-ref", "--stdin", input=deletions.encode())
    return {label: sha_by_mark[f":{number}"] for label, number in marks.items()}


def clone(origin: Path, target: Path, *options: str) -> Path:
    """A clone through the file protocol, which honors --depth and --filter."""
    git(
        target.parent,
        "-c",
        "uploadpack.allowFilter=true",
        "clone",
        "--quiet",
        "--no-checkout",
        "--no-local",
        *options,
        origin.as_uri(),
        str(target),
    )
    return target


def export_tree(repository: Path, sha: str, target: Path) -> Path:
    """The files of a commit, as a checkout would write them, without the .git folder."""
    archive = git(repository, "archive", "--format=tar", sha)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(target, filter="data")
    return target


def write_commit_object(folder: Path, tree_of: str, parents: Sequence[str]) -> str:
    """A commit written without any check of its parents, as a damaged clone would hold."""
    tree = git(folder, "rev-parse", f"{tree_of}^{{tree}}").decode().strip()
    body = f"tree {tree}\n" + "".join(f"parent {parent}\n" for parent in parents)
    signature = f"{IDENTITY} 1767312000 +0000"
    body += f"author {signature}\ncommitter {signature}\n\ndamaged\n"
    output = git(folder, "hash-object", "-t", "commit", "-w", "--stdin", input=body.encode())
    return output.decode().strip()


def _signature(date: str) -> str:
    moment = datetime.fromisoformat(date.replace("Z", "+00:00"))
    offset = moment.utcoffset()
    minutes = int(offset.total_seconds()) // 60
    sign = "-" if minutes < 0 else "+"
    return f"{int(moment.timestamp())} {sign}{abs(minutes) // 60:02d}{abs(minutes) % 60:02d}"


def _data(stream: io.BytesIO, payload: bytes) -> None:
    stream.write(f"data {len(payload)}\n".encode() + payload + b"\n")


def _quoted(path: str) -> str:
    return f'"{path.translate(PATH_ESCAPES)}"'
