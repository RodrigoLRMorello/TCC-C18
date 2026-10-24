"""Synthetic constructors only; these fixtures never establish qualification."""

from __future__ import annotations

from pathlib import Path
from mutation_analysis.config import ProjectConfig
from support.history_scopes import GitFixture
from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT


def python_fixture(root: Path) -> tuple[GitFixture, ProjectConfig]:
    git = GitFixture(root)
    fixture = (FIXTURES / "python-project").resolve()
    for path in sorted(fixture.rglob("*")):
        if path.is_file():
            git.write(path.relative_to(fixture).as_posix(), path.read_text(encoding="utf-8"))
    git.commit("2024-01-01T00:00:00Z")
    source = "production/selected.py"
    git.write(source, (git.repository / source).read_text(encoding="utf-8") + "\n")
    sha = git.commit("2026-01-01T00:00:00Z")
    config = ProjectConfig(
        "python-fixture", "python", git.repository, sha, ("production",), (),
        fixture / "Dockerfile", fixture, "65532:65532",
        ("python", "-m", "unittest", "discover", "-s", "tests", "-v"), 120, 120,
        mutant_timeout_seconds=10,
    )
    return git, config
