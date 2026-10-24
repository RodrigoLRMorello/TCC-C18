"""execution: conditions."""

from __future__ import annotations

import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from mutation_analysis.evidence.artifacts import write_json_once
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.adapters.cosmic_ray.execution import execute_cosmic_sessions
from mutation_analysis.adapters.pit.mapping import selected_classes
from mutation_analysis.execution.oci_executor import DockerOciExecutor
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.adapters.pit.audit import audit_pit_execution
from mutation_analysis.adapters.pit.execution import execute_pit
from mutation_analysis.execution.contracts import FLOW_CONTRACT
from mutation_analysis.results.normalization import normalize_cosmic, normalize_pit
from mutation_analysis.results.records import ordered_mutants
from mutation_analysis.evidence.run_receipts import (
    RunBlockedError,
    native_duration as _duration,
    require_native_receipt as _receipt,
)


def execute_condition(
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
