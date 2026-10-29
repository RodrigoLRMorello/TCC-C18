"""Restore exact paths and audit using the preserved controller, without tool reruns."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_analysis.acceptance.candidate import audit_candidate
from mutation_analysis.acceptance.decisions import automatic, read_acceptance
from mutation_analysis.configuration.config import load_config
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.execution.workspace import verify_git_bytes
from mutation_analysis.history.git import GitRepository, validate_checkout
from mutation_analysis.reproducibility.archive import check_archive, verify_package
from mutation_analysis.reproducibility.manifest import (
    PackageError, inventory, json_bytes, read_json, read_manifest, tree_sources,
)
from mutation_analysis.reproducibility.package import audit_official, inspect_image, metrics_csv, run_command
from mutation_analysis.reporting.summary import final_summary
from mutation_analysis.resources import controller_digest


def audit_restored(metadata: Path, workspace: Path) -> dict[str, object]:
    """Executed in a subprocess selected by the archived PYTHONPATH."""
    manifest = read_manifest(metadata)
    layout = manifest["workspace"]
    if controller_digest() != manifest["controller_sha256"]:
        raise PackageError("restoration did not load the preserved controller")
    config = load_config(contained_path(workspace, layout["config"]))
    if (config.project_id, config.language, config.anchor_sha) != (
        manifest["project_id"], manifest["language"], manifest["anchor_sha"],
    ):
        raise PackageError("restored configuration differs from package identity")
    output = contained_path(workspace, layout["output"])
    root = contained_path(output, manifest["project_id"])
    if inventory(tree_sources(root)) != manifest["archives"]["evidence.tar.gz"]:
        raise PackageError("restored evidence differs from original inventory")
    validate_checkout(config.repository_path, config.anchor_sha)
    verify_git_bytes(config.repository_path, config.repository_path, config.anchor_sha)
    acceptance = None
    if manifest["kind"] == "official":
        audit, report = audit_official(config, output)
        acceptance = read_acceptance(config, root, report) if automatic(config) else None
        if audit != read_json(metadata / "decision.json")["native_audit"]:
            raise PackageError("restored native audit differs from original audit")
        if (report != read_json(root / "report.json")
                or final_summary(config, report, acceptance=acceptance) != read_json(metadata / "summary.json")
                or metrics_csv(report) != (metadata / "metrics.csv").read_bytes()):
            raise PackageError("restored projections differ from original evidence")
        if acceptance is not None and read_json(metadata / "decision.json").get("automatic_decision") != acceptance:
            raise PackageError("restored automatic acceptance differs from package decision")
    else:
        audit = audit_candidate(config, output)
    return {"state": "verified" if manifest["kind"] == "official" else "diagnostic-restored",
            "scientific_acceptance": acceptance["decision"] if acceptance else "not-evaluated", "native_audit": audit,
            "controller_sha256": controller_digest(), "evidence_unchanged": True}


def restore_package(package: Path, destination: Path) -> Path:
    """Use a clean compatible host and the recorded absolute root; never overwrite."""
    package = package.absolute()
    manifest = verify_package(package)
    layout = manifest["workspace"]
    destination = destination.absolute()
    contained_path(destination.parent, destination.name)
    if layout["platform"] != os.name or str(destination) != layout["root"]:
        raise PackageError("restore requires the original absolute workspace path and compatible host platform")
    if destination.exists():
        raise PackageError("restore destination must not exist; use a clean host or preserve/move the old workspace")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".mutation-restore-", dir=destination.parent) as temporary:
        temporary_root = Path(temporary)
        restored = temporary_root / "workspace"
        restored.mkdir()
        capture = temporary_root / "reproduction"
        capture.mkdir()
        check_archive(package / "reproduction.tar.gz", manifest["archives"]["reproduction.tar.gz"], capture)
        repository = contained_path(restored, layout["repository"])
        hooks = temporary_root / "empty-hooks"
        hooks.mkdir()
        git = ["git", "-c", "core.autocrlf=false", "-c", f"core.hooksPath={hooks}"]
        run_command([*git, "clone", "--no-checkout", str(capture / "repository.bundle"), str(repository)])
        # Unsupported Git link/submodule modes must not be materialized during restoration.
        if any(entry.mode not in {"100644", "100755"}
               for entry in GitRepository(repository).tree_entries(manifest["anchor_sha"])):
            raise PackageError("Git bundle contains unsupported links or submodules")
        run_command([*git, "-C", str(repository), "checkout", "--detach", manifest["anchor_sha"]])
        project = contained_path(contained_path(restored, layout["output"]), manifest["project_id"])
        project.mkdir(parents=True)
        check_archive(package / "evidence.tar.gz", manifest["archives"]["evidence.tar.gz"], project)
        # A declared Dockerfile may belong to the Git tree or preserved output.
        # Materialize inputs after both trees, then check that Git bytes still match.
        shutil.copytree(capture / "workspace", restored, dirs_exist_ok=True)
        verify_git_bytes(repository, repository, manifest["anchor_sha"])
        preservation = restored / ".reproduction"
        preservation.mkdir()
        shutil.copytree(capture / "controller", preservation / "controller")
        if controller_digest(preservation / "controller/mutation_analysis") != manifest["controller_sha256"]:
            raise PackageError("preserved controller inventory differs from its digest")
        if (capture / "documentation").exists():
            shutil.copytree(capture / "documentation", preservation / "documentation")
        metadata = preservation / "package"
        metadata.mkdir()
        for name in ("manifest.json", "decision.json", "README.md", "summary.json", "metrics.csv"):
            if (package / name).is_file():
                shutil.copy2(package / name, metadata / name)
        image = manifest["environment"].get("image")
        if image is not None:
            run_command(["docker", "image", "load", "--input", str(capture / "images/tool.tar")])
            if inspect_image(image["id"]) != image:
                raise PackageError("loaded image differs from original image identity/platform")
        if destination.exists():
            raise PackageError("restore destination appeared during extraction")
        restored.rename(destination)
    preservation = destination / ".reproduction"
    environment = dict(os.environ)
    environment.update(PYTHONPATH=str(preservation / "controller"), PYTHONDONTWRITEBYTECODE="1")
    argv = [sys.executable, "-B", "-m", "mutation_analysis.reproducibility.restore",
            "--metadata", str(preservation / "package"), "--workspace", str(destination)]
    receipt = preservation / "restoration.json"
    try:
        result = subprocess.run(argv, cwd=preservation, env=environment, capture_output=True,
                                check=False, timeout=3600)
        (preservation / "audit.stdout.log").write_bytes(result.stdout)
        (preservation / "audit.stderr.log").write_bytes(result.stderr)
        if result.returncode:
            raise PackageError("restored native audit blocked; inspect .reproduction/audit.stderr.log")
        report = json.loads(result.stdout)
        if report.get("state") not in {"verified", "diagnostic-restored"}:
            raise PackageError("restoration audit did not return a terminal state")
    except (OSError, subprocess.TimeoutExpired, ValueError) as error:
        receipt.write_bytes(json_bytes({"state": "blocked", "scientific_acceptance": "not-evaluated",
                                        "reason": str(error)}))
        raise PackageError(f"restoration preserved for diagnosis at {destination}: {error}") from error
    receipt.write_bytes(json_bytes(report))
    return receipt


def _main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    args = parser.parse_args()
    try:
        sys.stdout.buffer.write(json_bytes(audit_restored(args.metadata, args.workspace)))
        return 0
    except (OSError, ValueError) as error:
        print(f"restoration audit blocked: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(_main())
