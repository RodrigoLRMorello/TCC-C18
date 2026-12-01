"""Capture a stopped attempt without rewriting its scientific evidence."""

from __future__ import annotations

import csv
import io
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_analysis.acceptance.candidate import audit_candidate
from mutation_analysis.acceptance.decisions import read_acceptance
from mutation_analysis.configuration.config import ProjectConfig, load_config
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.history.git import GitRepository, validate_checkout
from mutation_analysis.execution.workspace import verify_git_bytes
from mutation_analysis.reporting.report import build_report
from mutation_analysis.reporting.summary import final_summary
from mutation_analysis.resources import PACKAGE_ROOT, checkout_root, controller_digest, controller_files
from mutation_analysis.results.models import STATUSES
from mutation_analysis.reproducibility.archive import create_archive, verify_package
from mutation_analysis.reproducibility.manifest import (
    PackageError, identifier, inventory, json_bytes, read_json, tree_sources, validate_layout,
)


_CACHES = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".venv", "venv"}
_SECRETS = {".aws", ".ssh", ".env", "credentials", "id_rsa", "id_ed25519"}
_DOCUMENTS = ("architecture-pt-br.md", "protocol-pt-br.md", "optimized-flow-pt-br.md",
              "reproducibility-pt-br.md", "automatic-decisions-pt-br.md",
              "operator-profiles-pt-br.md", "s3-transport-pt-br.md")


def run_command(argv: list[str], *, cwd: Path | None = None) -> bytes:
    """Infrastructure only; project commands remain owned by the existing OCI executor."""
    try:
        result = subprocess.run(argv, cwd=cwd, capture_output=True, check=False, timeout=3600)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise PackageError(f"{argv[0]} infrastructure command unavailable or timed out") from error
    if result.returncode:
        raise PackageError(f"{argv[0]} infrastructure command failed: {result.stderr.decode(errors='replace')[-2000:]}")
    return result.stdout


def inspect_image(image_id: str) -> dict[str, str]:
    if not isinstance(image_id, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", image_id):
        raise PackageError("a complete tool image ID is required")
    try:
        data = json.loads(run_command(["docker", "image", "inspect", image_id]))[0]
        if data["Id"] != image_id or data["Os"] != "linux":
            raise PackageError("expected the frozen Linux tool image")
        return {"id": data["Id"], "os": data["Os"], "architecture": data["Architecture"]}
    except (ValueError, KeyError, IndexError, TypeError) as error:
        raise PackageError("invalid tool image inspection") from error


def metrics_csv(report: dict[str, object]) -> bytes:
    """Export raw canonical repetitions, without recomputing scientific quantities."""
    output = io.StringIO(newline="")
    fields = ("window", "repetition", "state", "duration_seconds", "generated", *STATUSES, "raw_score")
    writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for condition in report["conditions"]:
        if condition.get("shared_measurement", False):
            continue
        for repetition, result in enumerate(condition["repetitions"], 1):
            writer.writerow({"window": condition["window"], "repetition": repetition,
                             "state": result["state"], "duration_seconds": result["duration_seconds"],
                             "raw_score": result["raw_score"], **(result["counts"] or {})})
    return output.getvalue().encode("utf-8")


def validate_git_links(repository: GitRepository, sha: str, *, checkout: Path | None = None) -> None:
    """Allow only relative Git symlinks whose complete resolution stays in the tree."""
    entries = repository.tree_entries(sha)
    if any(entry.mode not in {"100644", "100755", "120000"} for entry in entries):
        raise PackageError("Git submodules or unsupported tree modes are not supported")
    links = {entry.path: entry.object_sha for entry in entries if entry.mode == "120000"}
    blobs = repository.blob_bytes(tuple(links.values()))
    targets: dict[str, str] = {}
    for path, blob in links.items():
        try:
            target = blobs[blob].decode("utf-8")
        except UnicodeDecodeError as error:
            raise PackageError(f"Git symlink target is not UTF-8: {path}") from error
        if (not target or target.startswith("/") or "\\" in target or ":" in target
                or any(ord(character) < 32 or ord(character) == 127 for character in target)):
            raise PackageError(f"unsafe Git symlink target: {path}")
        targets[path] = target
        if checkout is not None:
            link = checkout.joinpath(*path.split("/"))
            if not link.is_symlink() or os.readlink(link) != target:
                raise PackageError(f"checkout symlink differs from Git: {path}")
    for path, target in targets.items():
        resolved = path.split("/")[:-1]
        pending = target.split("/")
        followed = 0
        while pending:
            part = pending.pop(0)
            if part in {"", "."}:
                continue
            if part == "..":
                if not resolved:
                    raise PackageError(f"Git symlink escapes repository: {path}")
                resolved.pop()
                continue
            if part.lower() == ".git":
                raise PackageError(f"Git symlink targets repository metadata: {path}")
            resolved.append(part)
            nested = targets.get("/".join(resolved))
            if nested is not None:
                followed += 1
                if followed > len(targets):
                    raise PackageError(f"cyclic Git symlink: {path}")
                resolved.pop()
                pending = nested.split("/") + pending


def audit_official(config: ProjectConfig, output: Path) -> tuple[dict[str, object], dict[str, object]]:
    audit = audit_candidate(config, output)
    if audit["reasons"] or not audit.get("collection_complete"):
        raise PackageError(f"official evidence is incomplete: {audit['reasons']}; use a diagnostic package")
    report = build_report(config, output, "official")
    read_acceptance(config, contained_path(output, config.project_id), report)
    return audit, report


def _layout(workspace: Path, config_path: Path, config: ProjectConfig, output: Path,
            controls: tuple[Path, ...]) -> dict[str, object]:
    def relative(path: Path) -> str:
        try:
            name = path.absolute().relative_to(workspace).as_posix()
        except ValueError as error:
            raise PackageError(f"all declared inputs/output/control must be inside workspace: {path}") from error
        contained_path(workspace, name)
        if name.split("/")[0] == ".reproduction":
            raise PackageError(".reproduction is reserved for restoration metadata")
        return name

    paths = {"config": config_path, "repository": config.repository_path, "output": output,
             "build_context": config.build_context, "dockerfile": config.dockerfile,
             "screening_reference": config.screening_reference}
    layout = {name: relative(path) if path is not None else None for name, path in paths.items()}
    layout.update(root=str(workspace), platform=os.name, controls=[relative(path) for path in controls])
    validate_layout(layout)
    return layout


def _inputs(config: ProjectConfig, config_path: Path, workspace: Path,
            controls: tuple[Path, ...]) -> dict[str, Path]:
    inputs = {}
    for root in (config.build_context, *controls):
        for name, path in tree_sources(root).items():
            parts = Path(name).parts
            if set(parts) & _CACHES:
                continue
            if set(parts) & (_SECRETS | {".git"}) or any(part.endswith((".pem", ".key")) for part in parts):
                raise PackageError(f"undeclared secret or Git metadata in build/control inputs: {name}")
            inputs["workspace/" + path.relative_to(workspace).as_posix()] = path
        inputs["workspace/" + root.relative_to(workspace).as_posix()] = root
    for path in (config_path, config.dockerfile, config.screening_reference):
        if path is not None and path.is_file():
            inputs["workspace/" + path.relative_to(workspace).as_posix()] = path
    for path in controller_files():
        inputs["controller/mutation_analysis/" + path.relative_to(PACKAGE_ROOT).as_posix()] = path
    repository = checkout_root()
    if repository is not None:
        for name in _DOCUMENTS:
            path = repository / "docs/tracks/mutation" / name
            if path.is_file():
                inputs["documentation/" + name] = path
    return inputs


def create_package(config_path: Path, output: Path, workspace: Path, destination: Path, *,
                   batch_id: str, attempt_id: str, kind: str = "official",
                   controls: tuple[Path, ...] = ()) -> Path:
    """Seal one terminal attempt; failed capture never publishes a final package."""
    identifier(batch_id)
    identifier(attempt_id)
    if kind not in {"official", "diagnostic"}:
        raise PackageError("unknown package kind")
    workspace, config_path, output = workspace.absolute(), config_path.absolute(), output.absolute()
    controls = tuple(path.absolute() for path in controls)
    destination = destination.absolute()
    contained_path(workspace, "layout-probe")
    if workspace != workspace.resolve():
        raise PackageError("workspace must use its canonical absolute path, without aliases")
    contained_path(destination.parent, destination.name)
    if destination.exists() or destination == workspace or workspace in destination.parents:
        raise PackageError("package destination must be new and outside the captured workspace")
    config = load_config(config_path)
    layout = _layout(workspace, config_path, config, output, controls)
    root = contained_path(output, config.project_id)
    validate_checkout(config.repository_path, config.anchor_sha)
    validate_git_links(GitRepository(config.repository_path), config.anchor_sha, checkout=config.repository_path)
    verify_git_bytes(config.repository_path, config.repository_path, config.anchor_sha)
    evidence = tree_sources(root)
    if kind == "official" and any(name.endswith(("-wal", "-shm", "-journal")) for name in evidence):
        raise PackageError("official packaging requires closed SQLite sessions without sidecars")
    source_digest = controller_digest()
    lock = read_json(root / "project.lock.json") if (root / "project.lock.json").is_file() else {}
    if kind == "official" and lock.get("controller_sha256") != source_digest:
        raise PackageError("official package requires the controller binding from a fresh baseline")
    for control in controls:
        status_path = control / "status.json"
        if kind == "official" and (
            not status_path.is_file() or read_json(status_path).get("state") != "completed"
        ):
            raise PackageError(f"official package requires terminal completed launcher controls: {status_path}")
    if (root / "aws-vm.json").is_file() and kind == "official":
        if read_json(root / "aws-vm.json").get("controller_sha256") != source_digest:
            raise PackageError("executed EC2 controller differs from packaging controller")
    audit, report = audit_official(config, output) if kind == "official" else (audit_candidate(config, output), None)
    image, image_error = None, None
    if lock.get("image_digest"):
        try:
            image = inspect_image(lock["image_digest"])
        except PackageError as error:
            if kind == "official":
                raise
            image_error = str(error)
    before_evidence = inventory(evidence)
    inputs = _inputs(config, config_path, workspace, controls)
    before_inputs = inventory(inputs)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".mutation-package-", dir=destination.parent) as temporary:
        stage = Path(temporary) / "package"
        stage.mkdir()
        capture = Path(temporary) / "capture"
        capture.mkdir()
        bundle = capture / "repository.bundle"
        run_command(["git", "-C", str(config.repository_path), "bundle", "create", str(bundle), "HEAD"])
        run_command(["git", "-C", str(config.repository_path), "bundle", "verify", str(bundle)])
        inputs["repository.bundle"] = bundle
        if image is not None:
            image_file = capture / "tool.tar"
            try:
                run_command(["docker", "image", "save", "--output", str(image_file), image["id"]])
                inputs["images/tool.tar"] = image_file
            except PackageError as error:
                if kind == "official":
                    raise
                image, image_error = None, str(error)
        archives = {"evidence.tar.gz": create_archive(stage / "evidence.tar.gz", evidence),
                    "reproduction.tar.gz": create_archive(stage / "reproduction.tar.gz", inputs)}
        if report is not None:
            acceptance = read_acceptance(config, root, report)
            expected_summary = final_summary(config, report, acceptance=acceptance)
            if read_json(root / "report.json") != report or read_json(root / "summary.json") != expected_summary:
                raise PackageError("stored report/summary differs from current validated evidence; generate report first")
            (stage / "summary.json").write_bytes((root / "summary.json").read_bytes())
            (stage / "metrics.csv").write_bytes(metrics_csv(report))
        acceptance = read_acceptance(config, root, report) if (report is not None) else None
        version = 3
        decision = {"schema_version": version, "kind": kind,
                    "scientific_acceptance": acceptance["decision"] if acceptance else "not-evaluated",
                    "native_audit": audit, "repetition_count": 1,
                    "limitations": ["Integrity and native audit do not grant scientific acceptance.",
                                    "A new execution requires a fresh output and authorization."]}
        if acceptance is not None:
            decision["automatic_decision"] = acceptance
        (stage / "decision.json").write_bytes(json_bytes(decision))
        (stage / "README.md").write_text(_readme(config, layout, kind), encoding="utf-8", newline="\n")
        if inventory(tree_sources(root)) != before_evidence or inventory(_inputs(config, config_path, workspace, controls)) != before_inputs:
            raise PackageError("attempt inputs/evidence changed during capture; package not published")
        validate_checkout(config.repository_path, config.anchor_sha)
        if controller_digest() != source_digest:
            raise PackageError("controller changed during capture")
        manifest = {"schema_version": version, "kind": kind, "batch_id": batch_id, "attempt_id": attempt_id,
                    "project_id": config.project_id, "language": config.language, "anchor_sha": config.anchor_sha,
                    "controller_sha256": source_digest, "workspace": layout,
                    "environment": {"python": sys.version, "git": run_command(["git", "--version"]).decode().strip(),
                                    "system": platform.system(), "machine": platform.machine(), "image": image,
                                    "image_capture_error": image_error},
                    "archives": archives, "files": inventory(tree_sources(stage))}
        (stage / "manifest.json").write_bytes(json_bytes(manifest))
        verify_package(stage)
        if destination.exists():
            raise PackageError("package destination appeared during capture")
        stage.rename(destination)
    return destination


def _readme(config: ProjectConfig, layout: dict[str, object], kind: str) -> str:
    acceptance = "accepted automatically" if (kind == "official") else "not evaluated"
    return f"""# {config.project_id}: {kind} research package

Anchor: `{config.anchor_sha}`. Tool: {config.profile.tool} {config.profile.version}.
Scientific acceptance: **{acceptance}**. Inspect `decision.json` for native audit reasons.

| File | Purpose |
| --- | --- |
| manifest.json | Exact inventory, sizes, permissions and SHA-256; no self-hash. |
| decision.json | Native audit snapshot and automatic decision. |
| summary.json / metrics.csv | Official packages only: compact summary / canonical raw repetitions. |
| evidence.tar.gz | Complete original project output, including logs and native XML/SQLite/dumps. |
| reproduction.tar.gz | Controller, Git bundle, declared inputs, controls, documentation and tool image when available. |

In `evidence.tar.gz`, `project.lock.json`, `scopes.json`, `baseline/`, `qualification/`
and `runs/` retain their original relative paths. Detailed `report.json` and `report.md`
are there when produced, including configuration omitted from the summary.
In `reproduction.tar.gz`, `workspace/` mirrors the declared input/control paths;
`controller/` contains the captured runtime; `repository.bundle` retains Git history;
`images/tool.tar` retains the exact tool image when available. Caches are excluded;
native evidence is not filtered or shortened.

Verify: `mutation-analysis verify-package --package PACKAGE`.
Restore in a clean, compatible host at the original absolute workspace:
`mutation-analysis restore --package PACKAGE --destination "{layout['root']}"`.
The destination must not exist. Restoration loads the preserved image when available
and audits with the archived controller. It never reruns mutation or changes acceptance receipts.
Diagnostic packages preserve failures; they do not assert a completed official collection.
Python >=3.11, Git >=2.31 and Docker Linux (for image loading/execution) remain host prerequisites.
"""
