"""execution: qualification."""

from __future__ import annotations

import time
from collections.abc import Mapping
from pathlib import Path
from mutation_analysis.evidence.artifacts import write_json_once
from mutation_analysis.execution.baseline import require_baseline
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.adapters.cosmic_ray.models import CosmicRayBlockedError
from mutation_analysis.adapters.cosmic_ray.execution import (
    execute_cosmic_session,
    execute_cosmic_sessions,
)
from mutation_analysis.adapters.cosmic_ray.capabilities import (
    probe_cosmic_ray,
    require_supported_profile,
)
from mutation_analysis.adapters.cosmic_ray.timeout_observer import (
    TIMEOUT_CONTRACT,
    observer_digest,
)
from mutation_analysis.history.scopes import build_temporal_scopes, scopes_document
from mutation_analysis.history.git import validate_checkout
from mutation_analysis.adapters.pit.mapping import build_java_mapping, selected_classes
from mutation_analysis.execution.oci_executor import DockerOciExecutor
from mutation_analysis.execution.models import OciExecutionError
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.adapters.pit.models import PitBlockedError
from mutation_analysis.adapters.pit.audit import audit_pit_execution
from mutation_analysis.adapters.pit.execution import execute_pit
from mutation_analysis.adapters.cosmic_ray.mapping import build_python_mapping
from mutation_analysis.execution.contracts import FLOW_CONTRACT, scope_groups
from mutation_analysis.execution.samples import java_next_fallback, java_sample, java_uncovered_operators, python_sample


def _decision(
    config: ProjectConfig, root: Path, lock: Mapping[str, object], checks: list[dict[str, object]],
    sample: dict[str, object], state: str, reason: str | None, started: int, **extra: object,
) -> Path:
    profile = lock["profile"]
    return write_json_once(root, "qualification/decision.json", {
        "flow_contract": FLOW_CONTRACT, "state": state, "reason": reason,
        "anchor_sha": config.anchor_sha, "image_digest": lock["image_digest"], "profile": profile,
        "tool_version": config.profile.version if state == "complete" else None, "native_checks": checks, "sample": sample,
        "mutation_argv": list(config.mutation_argv), "workers": config.workers,
        "wall_seconds": (time.perf_counter_ns() - started) / 1_000_000_000,
        "candidate_acceptance": "not-evaluated",
        **extra,
    })


def qualify_python(
    config: ProjectConfig, output: Path, *, executor: DockerOciExecutor | None = None,
) -> Path:
    lock = require_baseline(config, output)
    root = contained_path(output, config.project_id)
    if (root / "qualification").exists():
        raise CosmicRayBlockedError("qualification evidence already exists; use a fresh baseline/output")
    write_json_once(root, "qualification/profile.json", lock["profile"])
    checks, sample, state, reason = [], {}, "blocked", None
    started = time.perf_counter_ns()
    capabilities = {}
    try:
        sessions = build_python_mapping(config, output)
        capabilities = probe_cosmic_ray(config, lock["image_digest"], root / "qualification/native", executor=executor)
        require_supported_profile(capabilities)
        paths = tuple(session.source_path for session in sessions)
        execute_cosmic_sessions(config, lock["image_digest"], paths, paths,
                                root / "qualification/native/sessions", executor=executor, enumerate_only=True)
        sample = python_sample(config, root, paths)
        if not sample["selected"]:
            raise CosmicRayBlockedError("profile has no native opportunities")
        for session in sessions:
            jobs = tuple(entry["job_id"] for entry in sample["selected"] if entry["source_path"] == session.source_path)
            if not jobs:
                continue
            relative = f"qualification/native/sessions/{session.session_name}"
            check = execute_cosmic_session(config, lock["image_digest"], session, root / relative,
                executor=executor, selected_jobs=jobs, prepared=True)
            if any(item["opportunity_count"] and not item["executed_count"]
                   for item in check["operator_observations"]):
                raise CosmicRayBlockedError("technical sample has an unexecuted operator")
            checks.append({**check, "native_evidence_directory": relative})
        validate_checkout(config.repository_path, config.anchor_sha)
        state = "complete"
    except (ValueError, OSError, OciExecutionError) as error:
        reason = str(error)
    decision = _decision(config, root, lock, checks, sample, state, reason, started,
                         timeout_observer_contract=TIMEOUT_CONTRACT, timeout_observer_sha256=observer_digest(),
                         native_catalog_count=len(capabilities.get("operators", [])),
                         adapter_sha256=checks[0]["adapter_sha256"] if checks else None)
    if state != "complete":
        raise CosmicRayBlockedError(f"{reason}; evidence: {decision}")
    return decision


def qualify_java(
    config: ProjectConfig, output: Path, *, executor: DockerOciExecutor | None = None,
) -> Path:
    lock = require_baseline(config, output)
    root = contained_path(output, config.project_id)
    if (root / "qualification").exists():
        raise PitBlockedError("qualification evidence already exists; use a fresh baseline/output")
    write_json_once(root, "qualification/profile.json", lock["profile"])
    checks, sample, state, reason = [], {}, "blocked", None
    started = time.perf_counter_ns()
    try:
        scopes = build_temporal_scopes(config.repository_path, config.anchor_sha, config.production_roots,
                                       config.excluded_paths, config.language)
        mapping = build_java_mapping(config, output, executor=executor, scopes=scopes)
        groups = scope_groups(scopes_document(config.project_id, scopes))
        full_records, tests = (), None
        for window in dict.fromkeys(groups.values()):
            paths = scopes.source_paths(window)
            if not paths:
                continue
            relative = f"qualification/native/{window}/enumeration"
            records = execute_pit(config, lock["image_digest"], mapping, paths, root / relative,
                                  dry_run=True, executor=executor)
            audit = audit_pit_execution(config, root / relative, selected_classes(mapping, paths), records, dry_run=True)
            if tests is not None and tests != audit["target_tests"]:
                raise PitBlockedError("PIT changed available tests with the production filter")
            tests = audit["target_tests"]
            checks.append({**audit, "window": window, "stage": "enumeration", "evidence_directory": relative})
            if window == "full":
                full_records = records
        sample = java_sample(full_records)
        paths = tuple(sample["source_paths"])
        relative = "qualification/native/sample/mutation"
        records = execute_pit(config, lock["image_digest"], mapping, paths, root / relative,
                              dry_run=False, executor=executor)
        audit = audit_pit_execution(config, root / relative, selected_classes(mapping, paths), records, dry_run=False)
        expected = {record.native_mutant_key for record in full_records if record.source_path in paths}
        if expected != {record.native_mutant_key for record in records} or tests != audit["target_tests"]:
            raise PitBlockedError("PIT sample differs from native enumeration or complete available suite")
        checks.append({**audit, "window": "sample", "stage": "mutation", "evidence_directory": relative})
        observed = list(records)
        attempted = list(paths)
        fallbacks = []
        while choice := java_next_fallback(full_records, observed, attempted):
            operator, source = choice
            window = f"fallback-{len(fallbacks) + 1:04d}"
            relative = f"qualification/native/{window}/mutation"
            fallback_records = execute_pit(config, lock["image_digest"], mapping, (source,), root / relative,
                                           dry_run=False, executor=executor)
            audit = audit_pit_execution(config, root / relative, selected_classes(mapping, (source,)),
                                        fallback_records, dry_run=False)
            expected = {record.native_mutant_key for record in full_records if record.source_path == source}
            if expected != {record.native_mutant_key for record in fallback_records} or tests != audit["target_tests"]:
                raise PitBlockedError("PIT fallback differs from native enumeration or complete available suite")
            checks.append({**audit, "window": window, "stage": "mutation", "evidence_directory": relative})
            fallbacks.append({"operator": operator, "source_path": source})
            attempted.append(source)
            observed.extend(fallback_records)
        if fallbacks:
            sample["fallbacks"] = fallbacks
        uncovered = java_uncovered_operators(full_records, observed)
        if uncovered:
            sample["uncovered_operators"] = uncovered
        validate_checkout(config.repository_path, config.anchor_sha)
        state = "complete"
    except (ValueError, OSError, OciExecutionError) as error:
        reason = str(error)
    decision = _decision(config, root, lock, checks, sample, state, reason, started)
    if state != "complete":
        raise PitBlockedError(f"{reason}; evidence: {decision}")
    return decision
