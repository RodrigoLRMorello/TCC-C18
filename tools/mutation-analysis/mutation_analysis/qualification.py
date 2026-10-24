"""Short technical validation; complete independent runs establish acceptance."""

from __future__ import annotations

import json
import shlex
import time
from collections.abc import Mapping, Sequence
from pathlib import Path

from mutation_analysis.evidence.artifacts import write_json_once
from mutation_analysis.evidence.run_receipts import (
    RunBlockedError,
    read_run_evidence as _read,
    require_native_receipt as _receipt,
)
from mutation_analysis.baseline import require_baseline
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.adapters.cosmic_ray.models import CosmicRayBlockedError
from mutation_analysis.adapters.cosmic_ray.audit import (
    audit_cosmic_sqlite,
    read_cosmic_dump,
)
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
    read_timeout_evidence,
)
from mutation_analysis.history.scopes import build_temporal_scopes, scopes_document
from mutation_analysis.history.git import validate_checkout
from mutation_analysis.adapters.pit.mapping import build_java_mapping, selected_classes
from mutation_analysis.oci_executor import DockerOciExecutor, OciExecutionError
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.adapters.pit.models import (
    _NATIVE_OPERATORS,
    PitBlockedError,
    PitMutation,
)
from mutation_analysis.adapters.pit.audit import audit_pit_execution
from mutation_analysis.adapters.pit.execution import execute_pit
from mutation_analysis.adapters.pit.parser import parse_pit_xml
from mutation_analysis.adapters.cosmic_ray.mapping import (
    build_python_mapping,
    map_python_sessions,
)


FLOW_CONTRACT = "mutation-flow-v2"
WINDOWS = ("full", "3", "6", "9", "12")


def scope_groups(scopes: Mapping[str, object]) -> dict[str, str]:
    """Select the first condition for identical production file sets."""
    seen = {}
    groups = {}
    for window in WINDOWS:
        paths = tuple(item["source_path"] for item in scopes["windows"][window]["files"])
        groups[window] = seen.setdefault(paths, window)
    return groups


def resolve_window(root: Path, scopes: dict, window: str, mode: str) -> str:
    """Only explicit, exact, immutable aliases may share a native measurement."""
    canonical = scope_groups(scopes)[window]
    directory = contained_path(root, f"runs/{window}/{mode}")
    if canonical == window:
        if (directory / "reference.json").exists():
            raise RunBlockedError("canonical condition cannot be an alias")
        return window
    expected = {"flow_contract": FLOW_CONTRACT, "window": window, "mode": mode,
                "canonical_window": canonical, "shared_measurement": True,
                "source_paths": [item["source_path"] for item in scopes["windows"][window]["files"]]}
    if ({item.name for item in directory.iterdir()} != {"reference.json"}
            or _read(root, f"runs/{window}/{mode}/reference.json") != expected):
        raise RunBlockedError("scope alias differs from canonical frozen file set")
    return canonical


def python_sample(config: ProjectConfig, root: Path, paths: tuple[str, ...]) -> dict[str, object]:
    """Select one structural opportunity per available operator, independent of UUIDs."""
    opportunities = {operator: [] for operator in config.profile.operators}
    counts = {}
    for session in map_python_sessions(paths, paths):
        directory = root / f"qualification/native/sessions/{session.session_name}"
        jobs = read_cosmic_dump(directory / "initial-dump/stdout.log", session.source_path, completed=False)
        counts[session.source_path] = len(jobs)
        for job, (mutation, _) in jobs.items():
            opportunities[mutation["operator_name"]].append({
                "source_path": session.source_path, "session_name": session.session_name,
                "job_id": job, "mutation": mutation,
            })
    selected = []
    for operator, entries in opportunities.items():
        entries.sort(key=lambda entry: (entry["source_path"], json.dumps(entry["mutation"], sort_keys=True)))
        if entries:
            selected.append(entries[0])
    return {"strategy": "first-structural-opportunity-per-available-operator",
            "enumerated_counts": counts, "opportunity_counts": {key: len(value) for key, value in opportunities.items()},
            "selected": selected, "absent_operators": [key for key, value in opportunities.items() if not value]}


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
        "candidate_acceptance": "not-evaluated; complete stable official runs required",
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


def java_sample(records: Sequence[PitMutation]) -> dict[str, object]:
    """PIT filters classes: select source files covering all available operators."""
    selected = {}
    for record in records:
        selected.setdefault(record.operator_native, record.source_path)
    return {"strategy": "first-source-per-available-operator",
            "source_paths": sorted(set(selected.values())), "operator_sources": selected,
            "opportunity_counts": {operator: sum(item.operator_native == operator for item in records)
                                   for operator in sorted(_NATIVE_OPERATORS)},
            "absent_operators": sorted(set(_NATIVE_OPERATORS) - selected.keys())}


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
        for operator in sample["operator_sources"]:
            if not any(record.operator_native == operator and record.number_of_tests_run > 0
                       and record.native_status in {"KILLED", "SURVIVED", "TIMED_OUT"} for record in records):
                raise PitBlockedError(f"technical sample has an unexecuted operator: {operator}")
        checks.append({**audit, "window": "sample", "stage": "mutation", "evidence_directory": relative})
        validate_checkout(config.repository_path, config.anchor_sha)
        state = "complete"
    except (ValueError, OSError, OciExecutionError) as error:
        reason = str(error)
    decision = _decision(config, root, lock, checks, sample, state, reason, started)
    if state != "complete":
        raise PitBlockedError(f"{reason}; evidence: {decision}")
    return decision


def audit_technical(
    config: ProjectConfig, root: Path, lock: Mapping[str, object], scopes: Mapping[str, object],
    mapping: Mapping[str, Sequence[str]], decision: Mapping[str, object],
) -> None:
    """Rebuild the sample and audit preserved native evidence before any collection."""
    if decision.get("mutation_argv") != list(config.mutation_argv) or decision.get("workers") != config.workers:
        raise RunBlockedError("technical policy differs from frozen configuration")
    paths = tuple(item["source_path"] for item in scopes["production_files"])
    checks = decision.get("native_checks")
    if not isinstance(checks, list) or not checks:
        raise RunBlockedError("technical sample has no preserved native execution")
    if config.language == "python":
        native = root / "qualification/native"
        for stage in ("operators", "capabilities"):
            _receipt(config, native, f"{stage}/receipt.json", lock["image_digest"])
        capabilities = _read(native, "capabilities/native/output/raw/capabilities.json")
        require_supported_profile(capabilities)
        if capabilities["operators"] != (native / "operators/stdout.log").read_text(encoding="utf-8").splitlines():
            raise RunBlockedError("native CLI catalog disagrees with capabilities")
        sample = python_sample(config, root, paths)
        if sample != decision.get("sample") or not sample["selected"]:
            raise RunBlockedError("technical selection differs from complete enumeration")
        expected_checks = {}
        for session in map_python_sessions(paths, paths):
            relative = f"qualification/native/sessions/{session.session_name}"
            directory = root / relative
            for stage in ("operators", "init", "initial-dump"):
                _receipt(config, directory, f"{stage}/receipt.json", lock["image_digest"])
            audit_cosmic_sqlite(directory / "initial-dump/native/output/raw/session.sqlite",
                               directory / "initial-dump/stdout.log", session.source_path, completed=False)
            jobs = [entry["job_id"] for entry in sample["selected"] if entry["source_path"] == session.source_path]
            if not jobs:
                continue
            expected_checks[session.source_path] = relative
            for stage in ("exec", "final-dump"):
                _receipt(config, directory, f"{stage}/receipt.json", lock["image_digest"])
            if json.loads((directory / "selection.json").read_text(encoding="utf-8")) != {"job_ids": jobs}:
                raise RunBlockedError("native sample selection changed")
            initial = read_cosmic_dump(directory / "initial-dump/stdout.log", session.source_path, completed=False)
            final = read_cosmic_dump(directory / "final-dump/stdout.log", session.source_path, completed=True, allow_pending=True)
            audit_cosmic_sqlite(directory / "final-dump/native/output/raw/session.sqlite",
                               directory / "final-dump/stdout.log", session.source_path, completed=True, allow_pending=True)
            if ({job: item[0] for job, item in initial.items()} != {job: item[0] for job, item in final.items()}
                    or {job for job, item in final.items() if item[1] is not None} != set(jobs)):
                raise RunBlockedError("technical sample has missing or unexpected results")
            statuses = read_timeout_evidence(directory / "exec/native/output/raw/test-events.jsonl",
                {job: final[job] for job in jobs}, session.source_path, timeout=config.mutant_timeout_seconds,
                test_command=shlex.join(config.mutation_argv))
            if any(status not in {"killed", "survived", "timeout"} for status in statuses.values()):
                raise RunBlockedError("technical sample has an invalid execution")
        if ({check.get("source_path"): check.get("native_evidence_directory") for check in checks} != expected_checks
                or len(checks) != len(expected_checks)
                or decision.get("timeout_observer_contract") != TIMEOUT_CONTRACT
                or decision.get("timeout_observer_sha256") != observer_digest()):
            raise RunBlockedError("technical sample checks or observer contract disagree")
    else:
        build = _receipt(config, root, "qualification/native/build/receipt.json", lock["image_digest"])
        if build.get("argv") != list(config.build_argv):
            raise RunBlockedError("Java compilation differs from the frozen build command")
        enumerated = {}
        groups = scope_groups(scopes)
        expected = {(window, "enumeration") for window in set(groups.values())
                    if scopes["windows"][window]["files"]} | {("sample", "mutation")}
        if {(check.get("window"), check.get("stage")) for check in checks} != expected or len(checks) != len(expected):
            raise RunBlockedError("PIT technical checks do not cover distinct filters and sample")
        for check in checks:
            window, stage = check["window"], check["stage"]
            selected = tuple(decision["sample"]["source_paths"]) if window == "sample" else tuple(
                item["source_path"] for item in scopes["windows"][window]["files"])
            relative = f"qualification/native/{window}/{stage}"
            if check.get("evidence_directory") != relative:
                raise RunBlockedError("PIT technical evidence path changed")
            directory = root / relative
            request = _read(directory, "request.json")
            if (request.get("workers") != config.workers or request.get("full_mutation_matrix") is not False
                    or request.get("dry_run") is not (stage == "enumeration")):
                raise RunBlockedError("PIT technical request differs from frozen execution policy")
            _receipt(config, directory, "execution/receipt.json", lock["image_digest"])
            records = parse_pit_xml(directory / "execution/native/output/raw/mutations.xml", mapping, selected,
                                    dry_run=stage == "enumeration")
            audit = audit_pit_execution(config, directory, selected_classes(mapping, selected), records,
                                        dry_run=stage == "enumeration")
            if any(check.get(key) != value for key, value in audit.items()):
                raise RunBlockedError("PIT technical check differs from native evidence")
            enumerated[window] = records
        sample = java_sample(enumerated["full"])
        if sample != decision["sample"]:
            raise RunBlockedError("PIT technical selection differs from full enumeration")
        if {record.native_mutant_key for record in enumerated["full"] if record.source_path in sample["source_paths"]} != {
            record.native_mutant_key for record in enumerated["sample"]}:
            raise RunBlockedError("PIT sample changed native mutation identities")
        for operator in sample["operator_sources"]:
            if not any(record.operator_native == operator and record.number_of_tests_run > 0
                       and record.native_status in {"KILLED", "SURVIVED", "TIMED_OUT"} for record in enumerated["sample"]):
                raise RunBlockedError("PIT sample lacks an executed available operator")
        if len({tuple(check["target_tests"]) for check in checks}) != 1:
            raise RunBlockedError("PIT changed available tests during technical validation")
