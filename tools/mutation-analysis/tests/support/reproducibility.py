"""Small synthetic collections and image-transport boundaries; never corpus evidence."""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from mutation_analysis.configuration.config import load_config
from mutation_analysis.execution.baseline import normalized_config, prepare_baseline
from mutation_analysis.execution.oci_executor import DockerOciExecutor
from mutation_analysis.execution.qualification_entrypoints import qualify_cosmic_ray, qualify_pit
from mutation_analysis.execution.runner import run_project
from mutation_analysis.history.scopes import build_temporal_scopes, scopes_document
from mutation_analysis.reporting.report import generate_report
from mutation_analysis.reproducibility.package import run_command
from mutation_analysis.acceptance.policy import POLICY_ID
from support.java_mapping import JavaBuildFixture
from support.oci_executor import DIGEST, FakeDocker
from support.optimized_flow import SyntheticCosmicExecutor, SyntheticPitExecutor
from support.python_mapping import python_fixture
from support.runner import write_json


class ImageTransport:
    """Fake only Docker save/load/inspect; Git and archived-controller audits stay real."""

    def __init__(self):
        self.loaded = False

    def run(self, argv, *, cwd=None):
        if argv[:3] == ["docker", "image", "inspect"]:
            return json.dumps([{"Id": DIGEST, "Os": "linux", "Architecture": "amd64"}]).encode()
        if argv[:3] == ["docker", "image", "save"]:
            Path(argv[4]).write_bytes(b"synthetic-image-transport-not-a-native-image")
            return b""
        if argv[:3] == ["docker", "image", "load"]:
            if Path(argv[4]).read_bytes() != b"synthetic-image-transport-not-a-native-image":
                raise ValueError("image transport corrupted")
            self.loaded = True
            return b""
        return run_command(argv, cwd=cwd)


def package_fixture(case, language="python", *, complete=True, automatic_decisions=False):
    temporary = tempfile.TemporaryDirectory()
    case.addCleanup(temporary.cleanup)
    parent = Path(temporary.name)
    workspace = parent / "workspace"
    workspace.mkdir()
    if language == "python":
        _, config = python_fixture(workspace)
        shutil.copytree(config.build_context, workspace / "build-context",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    else:
        JavaBuildFixture.setUp(case)
        shutil.move(str(case.git.repository), str(workspace / "repository"))
        config = replace(case.config, repository_path=workspace / "repository")
        (workspace / "build-context").mkdir()
        (workspace / "build-context/Dockerfile").write_text("FROM scratch\n", encoding="utf-8")
    inputs = workspace / "inputs"
    inputs.mkdir()
    reference, approval_path = inputs / "screening.csv", inputs / "approval.json"
    reference.write_text("synthetic-package-record\n", encoding="utf-8")
    config = replace(config, build_context=workspace / "build-context",
                     dockerfile=workspace / "build-context/Dockerfile",
                     screening_reference=reference, research_approval=approval_path)
    if automatic_decisions:
        reference.write_text("url\nhttps://example.invalid/synthetic-package\n", encoding="utf-8")
        config = replace(config, research_approval=None, decision_policy=POLICY_ID,
                         screening_record="https://example.invalid/synthetic-package")
    config_path = inputs / "config.json"
    write_json(config_path, {key: value for key, value in normalized_config(config).items() if value is not None})
    config = load_config(config_path)
    output = workspace / "output"
    project = output / config.project_id
    project.mkdir(parents=True)
    if complete:
        executor = DockerOciExecutor()
        with patch.object(executor, "_run", side_effect=FakeDocker().run):
            prepare_baseline(config, output, executor=executor)
        write_json(project / "scopes.json", scopes_document(config.project_id, build_temporal_scopes(
            config.repository_path, config.anchor_sha, config.production_roots, (), language)))
        native = SyntheticCosmicExecutor(config) if language == "python" else SyntheticPitExecutor(config)
        qualify = qualify_cosmic_ray if language == "python" else qualify_pit
        qualify(config, output, executor=native)
        if not automatic_decisions:
            write_fixture_approval(config, project)
        run_project(config, output, "official", executor=native)
        generate_report(config, output, "official")
    else:
        (project / "failure.log").write_text("synthetic interrupted attempt\n", encoding="utf-8")
    return parent, workspace, config_path, output, config


def write_fixture_approval(config, project):
    """Bind only temporary test fixtures; this never authorizes a research candidate."""
    lock = json.loads((project / "project.lock.json").read_text())
    reference, approval_path = config.screening_reference, config.research_approval
    write_json(approval_path, {
            "schema_version": 2, "purpose": "collection", "evidence_kind": "real-project",
            "project_id": config.project_id, "anchor_sha": config.anchor_sha,
            "config": lock["config"], "image_digest": lock["image_digest"],
            "profile": {key: value for key, value in lock["profile"].items() if key != "qualified"},
            "baseline_argv": list(config.baseline_argv), "mutation_argv": list(config.mutation_argv),
            "workers": config.workers, "production_roots": list(config.production_roots),
            "excluded_paths": [], "screening_reference": str(reference),
            "screening_sha256": hashlib.sha256(reference.read_bytes()).hexdigest(),
            "native_decision_sha256": hashlib.sha256((project / "qualification/decision.json").read_bytes()).hexdigest(),
            "decision": "approved", "responsible": "Synthetic package fixture",
            "decided_at": "2026-10-25T00:00:00Z", "screening_record": "synthetic-package-record",
    })
