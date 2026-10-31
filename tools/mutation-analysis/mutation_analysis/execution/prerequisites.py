"""execution: prerequisites."""

from __future__ import annotations

import shlex
from pathlib import Path
from mutation_analysis.execution.baseline import require_baseline
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.adapters.cosmic_ray.timeout_observer import TimeoutEvidenceError
from mutation_analysis.history.git import GitRepository as _GitRepository
from mutation_analysis.history.scopes import build_temporal_scopes, scopes_document
from mutation_analysis.adapters.pit.mapping import map_java_classes, selected_classes
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.acceptance.decisions import ensure_collection, publish_collection_failure
from mutation_analysis.execution.contracts import FLOW_CONTRACT
from mutation_analysis.execution.qualification_audit import audit_technical
from mutation_analysis.evidence.run_receipts import RunBlockedError, read_run_evidence as _read


def require_run_prerequisites(
    config: ProjectConfig, output: Path, mode: str,
) -> tuple[dict[str, object], dict[str, object], dict[str, tuple[str, ...]]]:
    """Development accepts complete native checks; official also requires qualification."""
    try:
        return _run_prerequisites(config, output, mode)
    except (ValueError, OSError, KeyError, TypeError) as error:
        if (mode == "official"):
            publish_collection_failure(config, contained_path(output, config.project_id), str(error))
        if isinstance(error, (KeyError, TypeError)):
            raise RunBlockedError(f"partial or malformed run prerequisite: {error}") from error
        if isinstance(error, (TimeoutEvidenceError,)):
            raise RunBlockedError(str(error)) from error
        raise


def _run_prerequisites(
    config: ProjectConfig, output: Path, mode: str,
) -> tuple[dict[str, object], dict[str, object], dict[str, tuple[str, ...]]]:
    if mode not in {"development", "official"}:
        raise RunBlockedError("unknown run mode")
    lock = require_baseline(config, output)
    root = contained_path(output, config.project_id)
    actual = build_temporal_scopes(
        config.repository_path, config.anchor_sha, config.production_roots,
        config.excluded_paths, config.language,
    )
    scopes = _read(root, "scopes.json")
    if scopes != scopes_document(config.project_id, actual):
        raise RunBlockedError("scopes.json differs from the frozen canonical Git history")
    decision = _read(root, "qualification/decision.json")
    if decision.get("flow_contract") != FLOW_CONTRACT:
        raise RunBlockedError("unknown qualification flow contract")
    profile = decision.get("profile")
    if (decision.get("state") != "complete" or decision.get("reason") is not None
            or decision.get("anchor_sha") != config.anchor_sha
            or decision.get("image_digest") != lock["image_digest"]
            or decision.get("tool_version") != config.profile.version
            or not isinstance(profile, dict)
            or set(profile) != set(lock["profile"])
            or type(profile.get("qualified")) is not bool
            or {**profile, "qualified": False} != lock["profile"]
            or _read(root, "qualification/profile.json") != profile):
        raise RunBlockedError("qualification decision differs from the frozen environment/profile")
    mapping = {}
    if config.language == "java":
        document = _read(root, "qualification/native/java-mapping.json")
        if (document.get("anchor_sha") != config.anchor_sha
                or document.get("image_digest") != lock["image_digest"]
                or not isinstance(document.get("source_classes"), dict)
                or not all(isinstance(names, list) and names and all(isinstance(name, str) for name in names)
                           for names in document["source_classes"].values())):
            raise RunBlockedError("Java mapping differs from the frozen environment")
        mapping = {path: tuple(names) for path, names in document["source_classes"].items()}
        if set(mapping) != set(actual.source_paths("full")):
            raise RunBlockedError("Java mapping does not contain the complete production inventory")
        selected_classes(mapping, actual.source_paths("full"))
        git = _GitRepository(config.repository_path)
        canonical = map_java_classes(
            {path: git.file_bytes(config.anchor_sha, path) for path in actual.source_paths("full")},
            contained_path(root, "qualification/native/build/native/workspace"), config.class_output_paths,
        )
        if mapping != canonical:
            raise RunBlockedError("Java mapping differs from preserved bytecode and canonical sources")
    if profile != lock["profile"] or lock.get("mutation_argv") != list(config.mutation_argv):
        raise RunBlockedError("qualification differs from the frozen profile and test command")
    audit_technical(config, root, lock, scopes, mapping, decision)
    effective = {**lock, "profile": profile, "flow_contract": FLOW_CONTRACT}
    if mode == "official":
        effective["collection_decision"] = ensure_collection(config, root)
    return effective, scopes, mapping
