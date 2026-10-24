"""Five frozen conditions, independent OCI attempts and immutable results."""

from __future__ import annotations

import json
import math
import shlex
import time
from collections.abc import Mapping, Sequence
from pathlib import Path

from mutation_analysis.artifacts import write_json_once
from mutation_analysis.baseline import require_baseline
from mutation_analysis.config import ProjectConfig
from mutation_analysis.cosmic_ray import (
    audit_cosmic_dumps, audit_cosmic_sqlite, execute_cosmic_sessions, read_cosmic_dump,
)
from mutation_analysis.cosmic_timeout import (
    TIMEOUT_CONTRACT, TimeoutEvidenceError, observer_digest, read_timeout_evidence,
)
from mutation_analysis.history_scopes import _GitRepository, build_temporal_scopes, scopes_document, validate_checkout
from mutation_analysis.java_mapping import map_java_classes, selected_classes
from mutation_analysis.oci_executor import DockerOciExecutor, OciExecutionError
from mutation_analysis.paths import contained_path
from mutation_analysis.pit import audit_pit_execution, execute_pit, parse_pit_xml
from mutation_analysis.research_approval import ResearchApprovalError, read_research_approval
from mutation_analysis.python_mapping import map_python_sessions
from mutation_analysis.qualification import FLOW_CONTRACT, audit_technical, scope_groups
from mutation_analysis.results import (
    INSTABILITY_REASON, ResultValidationError, conclusive_consensus,
    normalize_cosmic, normalize_pit, ordered_mutants,
    repetitions_stable, summarize_mutants, write_mutants,
)


WINDOWS = ("full", "3", "6", "9", "12")


class RunBlockedError(ValueError):
    """A frozen prerequisite or a complete comparable condition is unavailable."""


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    data = {}
    for key, value in pairs:
        if key in data:
            raise RunBlockedError(f"duplicate evidence JSON field: {key}")
        data[key] = value
    return data


def _read(root: Path, relative: str) -> dict[str, object]:
    try:
        data = json.loads(contained_path(root, relative).read_text(encoding="utf-8"),
                          object_pairs_hook=_unique_object)
        if not isinstance(data, dict):
            raise RunBlockedError(f"evidence must be a JSON object: {relative}")
        return data
    except (OSError, ValueError) as error:
        raise RunBlockedError(f"evidence {relative}: {error}") from error


def _duration(value: object) -> float:
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise RunBlockedError("native duration is missing or invalid")
    return float(value)


def _receipt(config: ProjectConfig, root: Path, relative: str, digest: str) -> dict[str, object]:
    receipt = _read(root, relative)
    if (receipt.get("state") != "completed" or receipt.get("native_exit_code") != 0
            or receipt.get("timed_out") is not False or receipt.get("errors") != []
            or receipt.get("anchor_sha") != config.anchor_sha
            or receipt.get("image_digest") != digest):
        raise RunBlockedError(f"native receipt is incomplete or inconsistent: {relative}")
    _duration(receipt.get("duration_seconds"))
    return receipt


def require_run_prerequisites(
    config: ProjectConfig, output: Path, mode: str,
) -> tuple[dict[str, object], dict[str, object], dict[str, tuple[str, ...]]]:
    """Development accepts complete native checks; official also requires qualification."""
    try:
        return _run_prerequisites(config, output, mode)
    except (KeyError, TypeError) as error:
        raise RunBlockedError(f"partial or malformed run prerequisite: {error}") from error
    except (ResearchApprovalError, TimeoutEvidenceError) as error:
        raise RunBlockedError(str(error)) from error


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
    if mode == "official":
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


def _execute_condition(
    config: ProjectConfig, lock: Mapping[str, object], mapping: Mapping[str, Sequence[str]],
    paths: tuple[str, ...], eligible: tuple[str, ...], directory: Path, *,
    window: str, repetition: int, prefix: str, executor: DockerOciExecutor | None,
) -> tuple[tuple[dict[str, object], ...], float, dict[str, float]]:
    wall_started = time.perf_counter_ns()
    context = dict(project_id=config.project_id, anchor_sha=config.anchor_sha,
                   window=window, repetition=repetition)
    records = []
    measured = 0.0
    timings = {"dump": 0.0, "native_audit": 0.0, "normalization": 0.0, "catalog": 0.0}
    if config.language == "java":
        native = directory / "native/pit"
        parsed = execute_pit(config, lock["image_digest"], mapping, paths, native,
                             dry_run=False, executor=executor)
        started = time.perf_counter_ns()
        audit = audit_pit_execution(config, native, selected_classes(mapping, paths), parsed, dry_run=False)
        timings["native_audit"] = (time.perf_counter_ns() - started) / 1_000_000_000
        if audit["target_tests"] != lock["pit_target_tests"]:
            raise RunBlockedError("PIT changed available tests between qualification and run")
        receipt = _receipt(config, native, "execution/receipt.json", lock["image_digest"])
        measured = _duration(receipt["duration_seconds"])
        evidence = f"{prefix}/native/pit/execution/native/output/raw/mutations.xml"
        started = time.perf_counter_ns()
        records.extend(normalize_pit(native / "execution/native/output/raw/mutations.xml",
                                     mapping, paths, **context, evidence_path=evidence))
        timings["normalization"] = (time.perf_counter_ns() - started) / 1_000_000_000
    else:
        native = directory / "native/cosmic"
        sessions = execute_cosmic_sessions(config, lock["image_digest"], paths, eligible,
                                           native, executor=executor)
        for session in sessions:
            measured += _duration(session["duration_seconds"])
            stages = session["stage_durations_seconds"]
            # Audit timing stays outside init+exec even when a session is empty.
            timings["dump"] += _duration(stages["initial-dump"]) + _duration(stages["final-dump"])
            timings["catalog"] += _duration(stages["operators"])
            timings["native_audit"] += _duration(session["audit_duration_seconds"])
            relative = f"native/cosmic/{session['session_name']}/{session['final_dump_path']}"
            started = time.perf_counter_ns()
            records.extend(normalize_cosmic(contained_path(directory, relative), session["source_path"],
                                            **context, evidence_path=f"{prefix}/{relative}",
                                            timeout_evidence=contained_path(native / session["session_name"], session["test_events_path"]),
                                            timeout_evidence_path=f"{prefix}/native/cosmic/{session['session_name']}/{session['test_events_path']}"))
            timings["normalization"] += (time.perf_counter_ns() - started) / 1_000_000_000
    records = ordered_mutants(records)
    if lock.get("flow_contract") == FLOW_CONTRACT:
        elapsed = (time.perf_counter_ns() - wall_started) / 1_000_000_000
        timings.update(native_sum=measured, wall=elapsed)
        write_json_once(directory, "timing.json", {
            "contract": "condition-wall-v1", "wall_seconds": elapsed,
            "native_sum_seconds": measured, "workers": config.workers,
        })
        measured = elapsed
    return records, measured, timings


def run_project(
    config: ProjectConfig, output: Path, mode: str, *, executor: DockerOciExecutor | None = None,
) -> Path:
    """Run each condition once or three times; never resume or replace a prior attempt."""
    lock, scopes, mapping = require_run_prerequisites(config, output, mode)
    root = contained_path(output, config.project_id)
    for window in WINDOWS:
        if contained_path(root, f"runs/{window}/{mode}").exists():
            raise RunBlockedError("run evidence already exists; partial sessions cannot be resumed or overwritten")
    if config.language == "java":
        decision = _read(root, "qualification/decision.json")
        full_check = next(check for check in decision["native_checks"]
                          if check["stage"] == "mutation")
        lock = {**lock, "pit_target_tests": full_check["target_tests"]}
    eligible = tuple(item["source_path"] for item in scopes["production_files"])
    problems = []
    groups = scope_groups(scopes) if lock.get("flow_contract") == FLOW_CONTRACT else {window: window for window in WINDOWS}
    for window in WINDOWS:
        paths = tuple(item["source_path"] for item in scopes["windows"][window]["files"])
        group = contained_path(root, f"runs/{window}/{mode}")
        group.mkdir(parents=True, exist_ok=False)
        if groups[window] != window:
            write_json_once(group, "reference.json", {
                "flow_contract": FLOW_CONTRACT, "window": window, "mode": mode,
                "canonical_window": groups[window], "source_paths": list(paths),
                "shared_measurement": True,
            })
            continue
        attempts = []
        interrupted = False
        for repetition in range(1, (3 if mode == "official" and paths else 1) + 1):
            prefix = f"runs/{window}/{mode}/rep-{repetition}"
            directory = contained_path(root, prefix)
            write_json_once(directory, "input.json", {
                "project_id": config.project_id, "anchor_sha": config.anchor_sha,
                "window": window, "mode": mode, "repetition": repetition,
                "source_paths": list(paths), "config": lock["config"],
                "image_digest": lock["image_digest"], "profile": lock["profile"],
                "baseline_argv": lock["baseline_argv"],
                "qualification_decision_path": "qualification/decision.json",
                **({"flow_contract": FLOW_CONTRACT, "mutation_argv": list(config.mutation_argv)}
                   if lock.get("flow_contract") == FLOW_CONTRACT else {}),
                **({"research_approval": lock["research_approval"]} if "research_approval" in lock else {}),
            })
            records, duration, timings = (), None, None
            state, reason = ("empty-scope", None) if not paths else ("incomplete", None)
            try:
                if paths:
                    records, duration, timings = _execute_condition(
                        config, lock, mapping, paths, eligible, directory, window=window,
                        repetition=repetition, prefix=prefix, executor=executor,
                    )
                    validate_checkout(config.repository_path, config.anchor_sha)
                    state = "complete"
            except KeyboardInterrupt:
                reason, interrupted = "execution interrupted; no session may be resumed", True
            except (ValueError, OSError, OciExecutionError) as error:
                # The condition boundary retains native evidence and continues other windows.
                reason = str(error)
            attempts.append((directory, records, {
                "state": state, "reason": reason, "project_id": config.project_id,
                "anchor_sha": config.anchor_sha, "window": window, "mode": mode,
                "repetition": repetition, "tool_version": config.profile.version,
                "duration_seconds": duration, "auxiliary_durations_seconds": timings,
                "input_path": f"{prefix}/input.json", "mutants_path": f"{prefix}/mutants.jsonl",
                "native_evidence_directory": f"{prefix}/native" if paths else None,
                "status_limitations": [],
                "official_comparable": False,
            }))
            if interrupted:
                break
        complete = all(item[2]["state"] == "complete" for item in attempts)
        unstable = mode == "official" and paths and complete and len(attempts) == 3 and not repetitions_stable(
            [item[1] for item in attempts]
        )
        accepted_consensus = False
        if mode == "official" and paths and complete and len(attempts) == 3:
            try:
                conclusive_consensus([item[1] for item in attempts])
                accepted_consensus = True
            except ResultValidationError:
                # Retain raw instability; reports and corpus replay this check.
                pass
        for directory, records, result in attempts:
            if unstable:
                result.update(state="unstable", reason=INSTABILITY_REASON)
            result["official_comparable"] = bool(mode == "official" and len(attempts) == 3 and complete and not unstable)
            result.update(summarize_mutants(records, state=result["state"]))
            if result["state"] == "incomplete":
                # Failed normalization cannot establish the total native population.
                result["counts"] = None
            write_mutants(directory, records)
            write_json_once(directory, "result.json", result)
            if result["state"] in {"incomplete", "blocked"} or (result["state"] == "unstable" and not accepted_consensus):
                problems.append(f"{window}/rep-{result['repetition']}: {result['reason']}")
        if interrupted:
            break
    if problems:
        raise RunBlockedError(f"run has non-comparable conditions: {'; '.join(problems)}; evidence: {root / 'runs'}")
    return root / "runs"
