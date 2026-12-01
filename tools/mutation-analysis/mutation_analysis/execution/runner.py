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
from mutation_analysis.results.statistics import summarize_mutants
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
    """Execute each distinct scope once; never resume or overwrite an attempt."""
    lock, scopes, mapping = require_run_prerequisites(config, output, mode)
    root = contained_path(output, config.project_id)
    if any(contained_path(root, f"runs/{window}/{mode}").exists() for window in WINDOWS):
        raise RunBlockedError("run evidence already exists; partial sessions cannot be resumed or overwritten")
    if config.language == "java":
        decision = _read(root, "qualification/decision.json")
        sample = next(check for check in decision["native_checks"] if check["stage"] == "mutation")
        lock = {**lock, "pit_target_tests": sample["target_tests"]}
    eligible = tuple(item["source_path"] for item in scopes["production_files"])
    groups = scope_groups(scopes)
    problems = []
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
        prefix = f"runs/{window}/{mode}/rep-1"
        directory = contained_path(root, prefix)
        write_json_once(directory, "input.json", {
            "project_id": config.project_id, "anchor_sha": config.anchor_sha,
            "window": window, "mode": mode, "repetition": 1,
            "source_paths": list(paths), "config": lock["config"],
            "image_digest": lock["image_digest"], "profile": lock["profile"],
            "baseline_argv": lock["baseline_argv"],
            "qualification_decision_path": "qualification/decision.json",
            "flow_contract": FLOW_CONTRACT, "mutation_argv": list(config.mutation_argv),
            **({"collection_decision": lock["collection_decision"]} if mode == "official" else {}),
        })
        records, duration, timings = (), None, None
        state, reason = ("empty-scope", None) if not paths else ("incomplete", None)
        interrupted = False
        try:
            if paths:
                records, duration, timings = _execute_condition(
                    config, lock, mapping, paths, eligible, directory, window=window,
                    repetition=1, prefix=prefix, executor=executor,
                )
                validate_checkout(config.repository_path, config.anchor_sha)
                state = "complete"
        except KeyboardInterrupt:
            reason, interrupted = "execution interrupted; no session may be resumed", True
        except (ValueError, OSError, OciExecutionError) as error:
            # Preserve diagnostics and allow the remaining conditions to be inspected.
            reason = str(error)
        result = {
            "state": state, "reason": reason, "project_id": config.project_id,
            "anchor_sha": config.anchor_sha, "window": window, "mode": mode,
            "repetition": 1, "tool_version": config.profile.version,
            "duration_seconds": duration, "auxiliary_durations_seconds": timings,
            "input_path": f"{prefix}/input.json", "mutants_path": f"{prefix}/mutants.jsonl",
            "native_evidence_directory": f"{prefix}/native" if paths else None,
            "status_limitations": [], "official_comparable": mode == "official" and state == "complete",
            **summarize_mutants(records, state=state),
        }
        if state == "incomplete":
            result["counts"] = None
        write_mutants(directory, records)
        write_json_once(directory, "result.json", result)
        if state in {"incomplete", "blocked"}:
            problems.append(f"{window}: {reason}")
        if interrupted:
            break
    if problems:
        raise RunBlockedError(f"run has incomplete conditions: {'; '.join(problems)}; evidence: {root / 'runs'}")
    return root / "runs"
