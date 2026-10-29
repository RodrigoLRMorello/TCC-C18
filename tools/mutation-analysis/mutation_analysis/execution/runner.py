"""execution: runner."""

from __future__ import annotations

from mutation_analysis.history.models import WINDOWS
from pathlib import Path
from mutation_analysis.evidence.artifacts import write_json_once
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.history.git import validate_checkout
from mutation_analysis.execution.oci_executor import DockerOciExecutor
from mutation_analysis.execution.models import OciExecutionError
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.execution.contracts import FLOW_CONTRACT, scope_groups
from mutation_analysis.results.models import INSTABILITY_REASON, ResultValidationError
from mutation_analysis.results.consensus import conclusive_consensus
from mutation_analysis.results.statistics import repetitions_stable, summarize_mutants
from mutation_analysis.results.records import write_mutants
from mutation_analysis.evidence.run_receipts import (
    RunBlockedError,
    read_run_evidence as _read,
)
from mutation_analysis.execution.conditions import execute_condition as _execute_condition
from mutation_analysis.execution.prerequisites import require_run_prerequisites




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
                **({"collection_decision": lock["collection_decision"]} if "collection_decision" in lock else {}),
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
