"""Synthetic constructors only; these fixtures never establish qualification."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT


class GitFixture:
    """Real commits exist only in temporary test repositories, never in TCC-C18."""

    def __init__(self, root: Path) -> None:
        self.repository = root / "repository"
        self.repository.mkdir(parents=True)
        self.run("init", "--initial-branch=main")
        self.run("config", "user.name", "Mutation Fixture")
        self.run("config", "user.email", "fixture@example.invalid")
        self.run("config", "core.autocrlf", "false")
        self.run("config", "core.fileMode", "false")

    def run(self, *args: str, date: str | None = None) -> str:
        environment = os.environ.copy()
        if date:
            environment.update(GIT_COMMITTER_DATE=date, GIT_AUTHOR_DATE="2000-01-01T00:00:00Z")
        return subprocess.run(
            ["git", "-C", str(self.repository), *args], check=True, shell=False,
            capture_output=True, text=True, encoding="utf-8", env=environment, timeout=30,
        ).stdout.strip()

    def write(self, path: str, content: str) -> None:
        destination = self.repository / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content, encoding="utf-8", newline="\n")

    def commit(self, date: str, *, stage: bool = True) -> str:
        if stage:
            self.run("add", "--all")
        self.run("commit", "--allow-empty", "-m", "Test fixture event", date=date)
        return self.run("rev-parse", "HEAD")
