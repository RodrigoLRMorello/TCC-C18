"""Generate fresh native reference fixtures; never impersonate historical bundles."""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

from mutation_analysis.artifacts import write_json_once
from mutation_analysis.baseline import prepare_baseline, require_baseline
from mutation_analysis.config import ProjectConfig
from mutation_analysis.cosmic_ray import execute_cosmic_sessions
from mutation_analysis.java_mapping import build_java_mapping
from mutation_analysis.pit import execute_pit
from support.history_scopes import GitFixture
from support.paths import FIXTURES
from support.python_mapping import python_fixture


@dataclass(frozen=True)
class NativeResultsReference:
    pit: dict[str, Path]
    cosmic: Path
    image_digest: str


def prepare_results_reference(output: Path) -> NativeResultsReference:
    """Run the original small source fixtures with frozen tool profiles."""
    output.mkdir(parents=True, exist_ok=False)
    pit_roots = {}
    with tempfile.TemporaryDirectory() as temporary:
        temporary_root = Path(temporary)
        for system in ("maven", "gradle"):
            fixture = FIXTURES / f"java-{system}"
            git = GitFixture(temporary_root / system)
            for path in sorted(fixture.rglob("*")):
                if path.is_file():
                    git.write(path.relative_to(fixture).as_posix(), path.read_text(encoding="utf-8"))
            sha = git.commit("2026-01-01T00:00:00Z")
            if system == "maven":
                command = ("mvn", "--offline", "-Dmaven.repo.local=/opt/mutation-m2")
                baseline, build = (*command, "test"), (*command, "test-compile")
                pit = (*command, "--settings", "{filter}", "test-compile",
                       "org.pitest:pitest-maven:1.24.0:mutationCoverage")
                outputs = ("target/classes",)
            else:
                command = ("mutation-gradle", "--offline", "--no-daemon")
                baseline, build = (*command, "test"), (*command, "testClasses")
                pit = (*command, "--init-script", "{filter}", "pitest")
                outputs = ("build/classes/java/main",)
            config = ProjectConfig(
                f"java-{system}-fixture", "java", git.repository, sha,
                ("src/main/java",), (), fixture / "Dockerfile", fixture,
                "65532:65532", baseline, 180, 300, system, build, outputs, pit,
            )
            evidence = output / system
            prepare_baseline(config, evidence)
            mapping = build_java_mapping(config, evidence)
            lock = require_baseline(config, evidence)
            root = evidence / config.project_id
            for window, paths in (("full", tuple(mapping)), ("3", ("src/main/java/a/Foo.java",))):
                execute_pit(config, lock["image_digest"], mapping, paths,
                            root / f"qualification/native/{window}/mutation", dry_run=False)
            pit_roots[system] = root

        git, config = python_fixture(temporary_root / "python")
        evidence = output / "python"
        prepare_baseline(config, evidence)
        lock = require_baseline(config, evidence)
        root = evidence / config.project_id
        source = "production/selected.py"
        for name in ("sessions", "restricted"):
            execute_cosmic_sessions(config, lock["image_digest"], (source,),
                                    (source, "production/support.py"),
                                    root / "qualification/native" / name)
        reference = NativeResultsReference(pit_roots, root / "qualification/native", lock["image_digest"])
    write_json_once(output, "reference.json", {
        "kind": "fresh-native-fixtures", "historical_bundles_recovered": False,
        "pit": {system: str(path) for system, path in pit_roots.items()},
        "cosmic": str(reference.cosmic), "image_digest": reference.image_digest,
    })
    return reference
