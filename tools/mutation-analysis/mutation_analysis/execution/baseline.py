"""Freeze one project environment and preserve its declared full-suite baseline."""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from dataclasses import fields
from pathlib import Path

from mutation_analysis.evidence.artifacts import write_json_once
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.history.models import HistoryScopesError
from mutation_analysis.history.git import validate_checkout
from mutation_analysis.execution.oci_executor import DockerOciExecutor
from mutation_analysis.execution.models import OciExecutionError
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.resources import controller_digest


class BaselineBlockedError(ValueError):
    """A candidate lacks a complete successful frozen baseline."""


def normalized_config(config: ProjectConfig) -> dict[str, object]:
    """Keep every supplied command, path and limit; do not infer a test subset."""
    data: dict[str, object] = {}
    for item in fields(config):
        value = getattr(config, item.name)
        if item.name in {"screening_reference", "screening_record"} and value is None:
            continue
        if isinstance(value, Path):
            value = str(value)
        elif isinstance(value, tuple):
            value = list(value)
        elif isinstance(value, Mapping):
            value = dict(value)
        data[item.name] = value
    return data


def prepare_baseline(
    config: ProjectConfig, output: Path, *, executor: DockerOciExecutor | None = None,
) -> Path:
    """Build once and execute exactly baseline_argv, or publish a blocked lock."""
    root = contained_path(output, config.project_id)
    if root.exists() and any(
        (root / name).exists() for name in ("project.lock.json", "image-build", "baseline")
    ):
        raise BaselineBlockedError("baseline evidence already exists; use a fresh output root")
    digest = None
    source_digest = controller_digest()
    state = "blocked"
    reason = None
    try:
        validate_checkout(config.repository_path, config.anchor_sha)
        runner = executor or DockerOciExecutor(user=config.container_user)
        build = runner.build_image(
            dockerfile=config.dockerfile, build_context=config.build_context,
            output_dir=root / "image-build",
        )
        digest = build.image_digest
        if build.state != "completed" or not digest:
            raise BaselineBlockedError(
                "image build failed or incomplete; see image-build/receipt.json"
            )
        # Recheck after building: no command may use a checkout that drifted from the anchor.
        validate_checkout(config.repository_path, config.anchor_sha)
        baseline = runner.execute(
            image_digest=digest, checkout_path=config.repository_path,
            argv=config.baseline_argv, cwd=".", env={},
            timeout=config.baseline_timeout_seconds, input_files={}, capture_paths=(),
            output_dir=root / "baseline",
        )
        if (
            baseline.state != "completed"
            or baseline.native_exit_code != 0
            or baseline.timed_out
        ):
            raise BaselineBlockedError(
                "baseline failed, timed out or incomplete; see baseline/receipt.json"
            )
        validate_checkout(config.repository_path, config.anchor_sha)
        _require_native_baseline(config, root, digest)
        if controller_digest() != source_digest:
            raise BaselineBlockedError("controller changed during baseline")
        state = "baseline-completed"
    except (HistoryScopesError, OciExecutionError, BaselineBlockedError, OSError) as error:
        reason = str(error)
        if not (root / "baseline/receipt.json").exists():
            write_json_once(root, "baseline/receipt.json", {
                "state": "blocked", "anchor_sha": config.anchor_sha,
                "image_digest": digest, "argv": list(config.baseline_argv),
                "native_exit_code": None, "timed_out": False,
                "duration_seconds": None, "errors": [reason],
            })
    lock = {
        "config": normalized_config(config), "anchor_sha": config.anchor_sha,
        "image_digest": digest, "state": state, "reason": reason,
        "controller_sha256": source_digest,
        "baseline_argv": list(config.baseline_argv),
        "suite_contract": "complete original suite supplied by responsible operator",
        "mutation_argv": list(config.mutation_argv),
        "profile": _selected_profile(config),
        "baseline_receipt_path": "baseline/receipt.json",
        "image_build_receipt_path": "image-build/receipt.json" if (
            root / "image-build/receipt.json"
        ).exists() else None,
    }
    path = write_json_once(root, "project.lock.json", lock)
    if state != "baseline-completed":
        raise BaselineBlockedError(f"{reason}; evidence: {path}")
    return path


def _selected_profile(config: ProjectConfig) -> dict[str, object]:
    profile = config.profile
    return {"tool": profile.tool, "version": profile.version,
            "operators": list(profile.operators), "qualified": False}


def _require_native_baseline(config: ProjectConfig, root: Path, digest: str) -> None:
    """Check native evidence before completing a lock and before later commands."""
    try:
        DockerOciExecutor._validate_digest(digest)
        documents = {}
        for name in ("baseline/receipt.json", "image-build/receipt.json",
                     "baseline/verification/receipt.json"):
            documents[name] = json.loads(contained_path(root, name).read_text(encoding="utf-8"))
        receipt = documents["baseline/receipt.json"]
        build = documents["image-build/receipt.json"]
        verification = documents["baseline/verification/receipt.json"]
        if (
            receipt["state"] != "completed"
            or receipt["native_exit_code"] != 0
            or receipt["timed_out"]
            or receipt["image_digest"] != digest
            or receipt["anchor_sha"] != config.anchor_sha
            or receipt["argv"] != list(config.baseline_argv)
            or receipt["errors"]
            or build["state"] != "completed"
            or build["image_digest"] != digest
            or build["native_exit_code"] != 0
            or build["timed_out"]
            or verification["state"] != "completed"
            or receipt["container_inspection"]["State"]["Running"]
            or receipt["container_inspection"]["State"]["ExitCode"] != 0
            or receipt["container_inspection"]["HostConfig"]["NetworkMode"] != "none"
            or not receipt["container_inspection"]["HostConfig"]["ReadonlyRootfs"]
            or receipt["container_inspection"]["Config"]["User"] != config.container_user
            or receipt["container_inspection"]["Image"] != digest
        ):
            raise BaselineBlockedError("baseline missing, blocked, incomplete or inconsistent")
        for document in (receipt, build, verification):
            duration = document["duration_seconds"]
            if (type(duration) not in (int, float) or not math.isfinite(duration)
                    or duration < 0):
                raise BaselineBlockedError("native duration is missing or invalid")
        for directory in ("baseline", "image-build", "baseline/verification"):
            for name in ("stdout.log", "stderr.log"):
                if not contained_path(root, f"{directory}/{name}").is_file():
                    raise BaselineBlockedError("native logs are missing")
        iid = contained_path(root, "image-build/image-id.txt").read_text(encoding="utf-8")
        if iid.strip() != digest:
            raise BaselineBlockedError("image iidfile and receipts disagree")
    except (OSError, ValueError, KeyError, TypeError, OciExecutionError) as error:
        raise BaselineBlockedError(f"native baseline evidence: {error}") from error


def require_baseline(config: ProjectConfig, output: Path) -> dict[str, object]:
    """Gate later commands on matching, complete native baseline evidence."""
    root = contained_path(output, config.project_id)
    try:
        lock = json.loads(contained_path(root, "project.lock.json").read_text(encoding="utf-8"))
        if (
            lock["state"] != "baseline-completed"
            or lock["config"] != normalized_config(config)
            or lock["profile"] != _selected_profile(config)
            or lock["anchor_sha"] != config.anchor_sha
            or lock["baseline_argv"] != list(config.baseline_argv)
            or lock.get("mutation_argv") != list(config.mutation_argv)
            or lock.get("controller_sha256") != controller_digest()
        ):
            raise BaselineBlockedError("baseline lock is blocked or inconsistent")
        _require_native_baseline(config, root, lock["image_digest"])
        validate_checkout(config.repository_path, config.anchor_sha)
        return lock
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise BaselineBlockedError(f"baseline prerequisite: {error}") from error
