"""Explicit native package proofs, separate from the existing 14-case refactoring gate."""

from __future__ import annotations

import json
import os
import unittest
from dataclasses import replace
from pathlib import Path

from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.acceptance.policy import POLICY_ID
from mutation_analysis.execution.baseline import normalized_config, prepare_baseline
from mutation_analysis.execution.qualification_entrypoints import qualify_cosmic_ray, qualify_pit
from mutation_analysis.execution.runner import run_project
from mutation_analysis.history.scopes import build_temporal_scopes, scopes_document
from mutation_analysis.reporting.report import generate_report
from mutation_analysis.reproducibility.archive import verify_package
from mutation_analysis.reproducibility.catalog import import_package
from mutation_analysis.reproducibility.manifest import inventory, json_bytes, tree_sources
from mutation_analysis.reproducibility.package import create_package, run_command
from mutation_analysis.reproducibility.restore import restore_package
from support.history_scopes import GitFixture
from support.paths import FIXTURES
from support.reproducibility import write_fixture_approval
from support.runner import write_json


@unittest.skipUnless(os.environ.get("MUTATION_REPRODUCIBILITY_EVIDENCE"),
                     "set MUTATION_REPRODUCIBILITY_EVIDENCE for real package roundtrips")
class NativeReproducibilityTests(unittest.TestCase):
    def test_python_native_roundtrip(self):
        self.prove("python")

    def test_java_native_roundtrip(self):
        self.prove("java")

    def test_automatic_python_native_roundtrip(self):
        self.prove("python", automatic_decisions=True)

    def test_automatic_java_native_roundtrip(self):
        self.prove("java", automatic_decisions=True)

    def prove(self, language, *, automatic_decisions=False):
        name = f"automatic-{language}" if automatic_decisions else language
        parent = Path(os.environ["MUTATION_REPRODUCIBILITY_EVIDENCE"]) / name
        parent.mkdir(parents=True, exist_ok=False)
        workspace = parent / "workspace"
        workspace.mkdir()
        fixture = FIXTURES / ("python-project" if language == "python" else "java-maven")
        image = os.environ[f"MUTATION_REPRODUCIBILITY_{language.upper()}_IMAGE"]
        run_command(["docker", "image", "inspect", image])
        git = GitFixture(workspace)
        for path in sorted(fixture.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                git.write(path.relative_to(fixture).as_posix(), path.read_text(encoding="utf-8"))
        if language == "python":
            # Exercise a Dockerfile tracked by the target repository as well as a separate context.
            git.write("Dockerfile", f"FROM {image}\n")
        sha = git.commit("2026-01-01T00:00:00Z")
        context = workspace / "build-context"
        context.mkdir()
        (context / "Dockerfile").write_text(f"FROM {image}\n", encoding="utf-8", newline="\n")
        inputs = workspace / "inputs"
        inputs.mkdir()
        reference = inputs / "screening.csv"
        reference.write_text("synthetic-package-record\n", encoding="utf-8")
        extra = {"mutant_timeout_seconds": 10}
        baseline = ("python", "-m", "unittest", "discover", "-s", "tests", "-v")
        roots = ("production",)
        if language == "java":
            command = ("mvn", "--offline", "-Dmaven.repo.local=/opt/mutation-m2")
            baseline, roots = (*command, "test"), ("src/main/java",)
            extra = {"build_system": "maven", "build_argv": (*command, "test-compile"),
                     "class_output_paths": ("target/classes",),
                     "pit_argv": (*command, "--settings", "{filter}", "test-compile",
                                  "org.pitest:pitest-maven:1.24.0:mutationCoverage")}
        dockerfile = git.repository / "Dockerfile" if language == "python" else context / "Dockerfile"
        config = ProjectConfig(f"native-{language}-package-fixture", language, git.repository, sha, roots, (),
                               dockerfile, context, "65532:65532", baseline, 180, 300,
                               screening_reference=reference, research_approval=inputs / "approval.json", **extra)
        if automatic_decisions:
            reference.write_text("url\nhttps://example.invalid/synthetic-package\n", encoding="utf-8")
            config = replace(config, research_approval=None, decision_policy=POLICY_ID,
                             screening_record="https://example.invalid/synthetic-package")
        config_path = inputs / "config.json"
        write_json(config_path, {key: value for key, value in normalized_config(config).items() if value is not None})
        output = workspace / "output"
        prepare_baseline(config, output)
        project = output / config.project_id
        write_json(project / "scopes.json", scopes_document(config.project_id, build_temporal_scopes(
            config.repository_path, sha, roots, (), language)))
        (qualify_cosmic_ray if language == "python" else qualify_pit)(config, output)
        if not automatic_decisions:
            write_fixture_approval(config, project)
        run_project(config, output, "official")
        generate_report(config, output, "official")
        before = inventory(tree_sources(project))
        package = create_package(config_path, output, workspace, parent / "package",
                                 batch_id="native-fixtures", attempt_id=f"{language}-attempt-1")
        verify_package(package)
        import_package(package, parent / "catalog")
        workspace.rename(parent / "original")
        receipt = restore_package(package, workspace)
        report = json.loads(receipt.read_text())
        self.assertEqual(report["state"], "verified")
        expected_acceptance = "accepted" if automatic_decisions else "not-evaluated"
        self.assertEqual(report["scientific_acceptance"], expected_acceptance)
        self.assertEqual(inventory(tree_sources(project)), before)
        (parent / "validation.json").write_bytes(json_bytes({
            "kind": "fresh-native-package-fixture", "language": language, "state": "passed",
            "native_evidence_unchanged": True, "scientific_acceptance": expected_acceptance,
            "restoration_receipt": str(receipt), "source_sha": sha,
        }))
