from __future__ import annotations

from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT
from support.runner import write_json, write_session, FixturePitExecutor, RunnerFixture
import copy
import io
import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing, redirect_stderr, redirect_stdout
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree
from mutation_analysis.baseline import normalized_config, prepare_baseline
from mutation_analysis.cli import main
from mutation_analysis.config import ProjectConfig
from mutation_analysis.cosmic_timeout import TIMEOUT_CONTRACT, observer_digest
from mutation_analysis.history_scopes import build_temporal_scopes, scopes_document
from mutation_analysis.oci_executor import DockerOciExecutor, NativeExecution
from mutation_analysis.runner import RunBlockedError, require_run_prerequisites, run_project
from support.cosmic_ray import dump_record
from support.cosmic_timeout import write_events
from support.history_scopes import GitFixture
from support.oci_executor import DIGEST, FakeDocker
from support.pit import mutation_xml
from support.python_mapping import python_fixture


@unittest.skipUnless(os.environ.get("MUTATION_RUNNER_EVIDENCE"),
                     "set MUTATION_RUNNER_EVIDENCE for actual fixture development runs")
class NativeRunnerTests(unittest.TestCase):
    def test_native_python_development_cli_five_conditions(self):
        self.prove("python")

    def test_native_maven_development_cli_five_conditions(self):
        self.prove("maven")

    def prove(self, language):
        from mutation_analysis.cosmic_ray import qualify_cosmic_ray
        from mutation_analysis.pit import qualify_pit

        with tempfile.TemporaryDirectory() as temporary:
            if language == "python":
                git, config = python_fixture(Path(temporary))
            else:
                git = GitFixture(Path(temporary))
                fixture = (FIXTURES / "java-maven").resolve()
                for path in sorted(fixture.rglob("*")):
                    if path.is_file():
                        git.write(path.relative_to(fixture).as_posix(), path.read_text(encoding="utf-8"))
                git.commit("2024-01-01T00:00:00Z")
                source = "src/main/java/a/Foo.java"
                git.write(source, (git.repository / source).read_text() + "\n")
                sha = git.commit("2026-01-01T00:00:00Z")
                command = ("mvn", "--offline", "-Dmaven.repo.local=/opt/mutation-m2")
                config = ProjectConfig("java-maven-fixture", "java", git.repository, sha, ("src/main/java",), (),
                                       fixture / "Dockerfile", fixture, "65532:65532", (*command, "test"), 180, 300,
                                       "maven", (*command, "test-compile"), ("target/classes",),
                                       (*command, "--settings", "{filter}", "test-compile",
                                        "org.pitest:pitest-maven:1.24.0:mutationCoverage"))
            output = Path(os.environ["MUTATION_RUNNER_EVIDENCE"]) / language
            config_path = output / "fixture-config.json"
            write_json(config_path, {name: value for name, value in normalized_config(config).items()
                                     if value is not None})
            original = {path.relative_to(git.repository).as_posix(): path.read_bytes()
                        for path in git.repository.rglob("*") if path.is_file() and ".git" not in path.parts}
            prepare_baseline(config, output)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["scopes", "--config", str(config_path), "--output", str(output)]), 0)
            (qualify_cosmic_ray if language == "python" else qualify_pit)(config, output)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["run", "--config", str(config_path), "--output", str(output),
                                       "--mode", "development"]), 0)
            project = output / config.project_id
            decision = json.loads((project / "qualification/decision.json").read_text())
            self.assertFalse(decision["profile"]["qualified"])
            from mutation_analysis.qualification import resolve_window
            scopes = json.loads((project / "scopes.json").read_text())
            for window in ("full", "3", "6", "9", "12"):
                canonical = resolve_window(project, scopes, window, "development")
                result = json.loads((project / f"runs/{canonical}/development/rep-1/result.json").read_text())
                self.assertEqual(result["state"], "complete")
                self.assertGreater(result["counts"]["generated"], 0)
                self.assertGreater(result["duration_seconds"], 0)
                self.assertFalse(result["official_comparable"])
            with self.assertRaises(RunBlockedError):
                run_project(config, output, "official")
            self.assertEqual(git.run("status", "--porcelain"), "")
            self.assertEqual(original, {path.relative_to(git.repository).as_posix(): path.read_bytes()
                                       for path in git.repository.rglob("*") if path.is_file() and ".git" not in path.parts})
