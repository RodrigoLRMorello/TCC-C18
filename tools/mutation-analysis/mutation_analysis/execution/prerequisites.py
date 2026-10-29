"""execution: prerequisites."""

from __future__ import annotations

import shlex
from pathlib import Path
from mutation_analysis.execution.baseline import require_baseline
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.adapters.cosmic_ray.audit import (
    audit_cosmic_dumps,
    audit_cosmic_sqlite,
    read_cosmic_dump,
)
from mutation_analysis.adapters.cosmic_ray.timeout_observer import (
    TIMEOUT_CONTRACT,
    TimeoutEvidenceError,
    observer_digest,
    read_timeout_evidence,
)
from mutation_analysis.history.git import GitRepository as _GitRepository
from mutation_analysis.history.scopes import build_temporal_scopes, scopes_document
from mutation_analysis.adapters.pit.mapping import map_java_classes, selected_classes
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.adapters.pit.audit import audit_pit_execution
from mutation_analysis.adapters.pit.parser import parse_pit_xml
from mutation_analysis.acceptance.approval import (
    ResearchApprovalError,
    read_research_approval,
)
from mutation_analysis.acceptance.decisions import automatic, ensure_collection, publish_collection_failure
from mutation_analysis.adapters.cosmic_ray.mapping import map_python_sessions
from mutation_analysis.execution.contracts import FLOW_CONTRACT
from mutation_analysis.execution.qualification_audit import audit_technical
from mutation_analysis.evidence.run_receipts import (
    RunBlockedError,
    read_run_evidence as _read,
    require_native_receipt as _receipt,
)
from mutation_analysis.history.models import WINDOWS


def require_run_prerequisites(
    config: ProjectConfig, output: Path, mode: str,
) -> tuple[dict[str, object], dict[str, object], dict[str, tuple[str, ...]]]:
    """Development accepts complete native checks; official also requires qualification."""
    try:
        return _run_prerequisites(config, output, mode)
    except (ValueError, OSError, KeyError, TypeError) as error:
        if mode == "official" and automatic(config):
            publish_collection_failure(config, contained_path(output, config.project_id), str(error))
        if isinstance(error, (KeyError, TypeError)):
            raise RunBlockedError(f"partial or malformed run prerequisite: {error}") from error
        if isinstance(error, (ResearchApprovalError, TimeoutEvidenceError)):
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
    if decision.get("flow_contract") not in {None, FLOW_CONTRACT}:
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
    approval = None
    if mode == "official" and not automatic(config):
        try:
            approval = read_research_approval(config, root, lock)
        except ResearchApprovalError as error:
            raise RunBlockedError(f"official run requires a research-qualified profile and responsible approval: {error}") from error
        if decision.get("flow_contract") != FLOW_CONTRACT:
            profile = {**profile, "qualified": True}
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
    if decision.get("flow_contract") == FLOW_CONTRACT:
        if profile != lock["profile"] or lock.get("mutation_argv") != list(config.mutation_argv):
            raise RunBlockedError("optimized qualification must retain the frozen selected profile and test command")
        audit_technical(config, root, lock, scopes, mapping, decision)
        effective = {**lock, "profile": profile, "flow_contract": FLOW_CONTRACT}
        if approval is not None:
            effective["research_approval"] = approval
        if mode == "official" and automatic(config):
            effective["collection_decision"] = ensure_collection(config, root)
        return effective, scopes, mapping
    checks = decision.get("native_checks")
    if not isinstance(checks, list) or not checks:
        raise RunBlockedError("qualification has no preserved native checks")
    for check in checks:
        if not isinstance(check, dict):
            raise RunBlockedError("partial qualification check")
        if config.language == "java":
            window, stage = check.get("window"), check.get("stage")
            if window not in WINDOWS or stage not in {"enumeration", "mutation"}:
                raise RunBlockedError("unknown qualification condition/stage")
            relative = check.get("evidence_directory")
            expected = f"qualification/native/{window}/{stage}"
            if relative != expected:
                raise RunBlockedError("qualification evidence path differs from its condition")
            paths = actual.source_paths(window)
            directory = contained_path(root, relative)
            records = parse_pit_xml(
                contained_path(directory, "execution/native/output/raw/mutations.xml"),
                mapping, paths, dry_run=stage == "enumeration",
            )
            _receipt(config, directory, "execution/receipt.json", lock["image_digest"])
            audit = audit_pit_execution(config, directory, selected_classes(mapping, paths), records,
                                        dry_run=stage == "enumeration")
            if any(check.get(key) != value for key, value in audit.items()):
                raise RunBlockedError("PIT qualification decision differs from native audit")
        else:
            relative = check.get("native_evidence_directory")
            directory = contained_path(root, relative)
            if check.get("state") != "complete" or check.get("source_path") not in actual.source_paths("full"):
                raise RunBlockedError("Python qualification check is incomplete or outside inventory")
            session = next(session for session in map_python_sessions(actual.source_paths("full"), actual.source_paths("full"))
                           if session.source_path == check["source_path"])
            if relative != f"qualification/native/sessions/{session.session_name}":
                raise RunBlockedError("Python qualification session path differs from its canonical file")
            for stage in ("operators", "init", "initial-dump", "exec", "final-dump"):
                _receipt(config, directory, f"{stage}/receipt.json", lock["image_digest"])
            audit_cosmic_sqlite(
                contained_path(directory, check["session_path"]),
                contained_path(directory, check["final_dump_path"]), check["source_path"], completed=True,
            )
            audit_cosmic_dumps(directory / "initial-dump/stdout.log", directory / "final-dump/stdout.log",
                               check["source_path"])
            if (decision.get("timeout_observer_contract") != TIMEOUT_CONTRACT
                    or decision.get("timeout_observer_sha256") != observer_digest()
                    or check.get("timeout_observer_contract") != TIMEOUT_CONTRACT
                    or check.get("timeout_observer_sha256") != observer_digest()):
                raise RunBlockedError("qualification lacks the current structured timeout observer contract")
            read_timeout_evidence(
                contained_path(directory, check["test_events_path"]),
                read_cosmic_dump(directory / "final-dump/stdout.log", check["source_path"], completed=True),
                check["source_path"], timeout=config.mutant_timeout_seconds,
                test_command=shlex.join(config.baseline_argv),
            )
    if config.language == "java" and not any(
        check.get("window") == "full" and check.get("stage") == "mutation" for check in checks
    ):
        raise RunBlockedError("qualification lacks a full native mutation execution")
    if config.language == "python" and {check["source_path"] for check in checks} != set(actual.source_paths("full")):
        raise RunBlockedError("qualification lacks sessions for the full production inventory")
    if config.language == "python" and len(checks) != len(actual.source_paths("full")):
        raise RunBlockedError("qualification duplicates a native Python session")
    effective = {**lock, "profile": profile}
    if approval is not None:
        effective["research_approval"] = approval
    return effective, scopes, mapping
