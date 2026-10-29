"""reporting: conditions."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from statistics import median
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.evidence.paths import contained_path, is_relative_posix_path
from mutation_analysis.acceptance.approval import read_research_approval
from mutation_analysis.acceptance.decisions import automatic
from mutation_analysis.results.models import (
    CONSENSUS_POLICY,
    INSTABILITY_REASON,
    ResultValidationError,
)
from mutation_analysis.results.consensus import conclusive_consensus
from mutation_analysis.results.records import ordered_mutants
from mutation_analysis.results.statistics import repetitions_stable, summarize_mutants
from mutation_analysis.execution.contracts import FLOW_CONTRACT, resolve_window
from mutation_analysis.reporting.models import ReportBlockedError
from mutation_analysis.reporting.reading import _duration, _json, _read


def duration_summary(values: Sequence[float]) -> dict[str, object]:
    """Keep raw durations; aggregate three accepted complete official repetitions."""
    durations = [_duration(value) for value in values]
    aggregate = len(durations) == 3
    return {
        "raw_seconds": durations,
        "median_seconds": median(durations) if aggregate else None,
        "minimum_seconds": min(durations) if aggregate else None,
        "maximum_seconds": max(durations) if aggregate else None,
        "range_seconds": max(durations) - min(durations) if aggregate else None,
    }


def _attempt(
    config: ProjectConfig, root: Path, lock: dict[str, object], mode: str,
    window: str, repetition: int,
) -> tuple[dict[str, object], tuple[dict[str, object], ...]]:
    prefix = f"runs/{window}/{mode}/rep-{repetition}"
    input_path, result_path, mutants_path = (
        f"{prefix}/{name}" for name in ("input.json", "result.json", "mutants.jsonl")
    )
    condition_input = _read(root, input_path)
    result = _read(root, result_path)
    required = {"state", "reason", "tool_version", "counts", "raw_score", "equivalent_mutants",
                "duration_seconds", "input_path", "mutants_path", "status_limitations", "official_comparable"}
    if not required <= result.keys():
        raise ReportBlockedError(f"partial result: {prefix}")
    context = {"project_id": config.project_id, "anchor_sha": config.anchor_sha,
               "mode": mode, "window": window, "repetition": repetition}
    if (any(condition_input.get(key) != value or result.get(key) != value
            for key, value in context.items())
            or type(condition_input.get("repetition")) is not int
            or type(result.get("repetition")) is not int):
        raise ReportBlockedError(f"result/input context differs from directory: {prefix}")
    profile = condition_input.get("profile")
    optimized = lock.get("flow_contract") == FLOW_CONTRACT
    if mode == "official" and automatic(config):
        if condition_input.get("collection_decision") != lock.get("collection_decision"):
            raise ReportBlockedError("official input differs from automatic collection decision")
    if mode == "official" and config.research_approval is not None:
        approval = read_research_approval(config, root, lock)
        if condition_input.get("research_approval") != approval:
            raise ReportBlockedError("official input differs from responsible research approval")
    if (not isinstance(profile, dict) or type(profile.get("qualified")) is not bool
            or {**profile, "qualified": False} != lock["profile"]
            or condition_input.get("config") != lock["config"]
            or condition_input.get("image_digest") != lock["image_digest"]
            or condition_input.get("baseline_argv") != lock["baseline_argv"]
            or condition_input.get("qualification_decision_path") != "qualification/decision.json"
            or result.get("tool_version") != config.profile.version
            or result.get("input_path") != input_path or result.get("mutants_path") != mutants_path):
        raise ReportBlockedError(f"result/input differs from frozen environment: {prefix}")
    if optimized and (condition_input.get("flow_contract") != FLOW_CONTRACT
                      or condition_input.get("mutation_argv") != list(config.mutation_argv)
                      or profile != lock["profile"]):
        raise ReportBlockedError("optimized input differs from technical collection policy")
    paths = condition_input.get("source_paths")
    if (not isinstance(paths, list) or not all(is_relative_posix_path(path) for path in paths)
            or paths != sorted(set(paths))):
        raise ReportBlockedError(f"invalid source selection: {prefix}")
    lines = contained_path(root, mutants_path).read_text(encoding="utf-8").splitlines()
    data = [_json(line) for line in lines]
    if not all(isinstance(item, dict) for item in data):
        raise ReportBlockedError(f"invalid mutant object: {prefix}")
    records = ordered_mutants(data)
    for item in records:
        if (any(item[key] != context[key] for key in ("project_id", "anchor_sha", "window", "repetition"))
                or item["source_path"] not in paths
                or not item["native_evidence_path"].startswith(f"{prefix}/native/")):
            raise ReportBlockedError(f"mutant differs from its condition: {prefix}")
        if config.language == "python" and "timeout_evidence_path" not in item:
            raise ReportBlockedError("Python result lacks structured timeout evidence")
        for field in ("native_evidence_path", "timeout_evidence_path"):
            if field in item:
                relative = item[field]
                if (not relative.startswith(f"{prefix}/native/")
                        or not contained_path(root, relative).is_file()):
                    raise ReportBlockedError(f"missing or misplaced native evidence: {relative}")
    state = result.get("state")
    summary = summarize_mutants(records, state=state)
    if result.get("equivalent_mutants") is not None:
        raise ReportBlockedError("equivalent mutants must remain unknown")
    if state == "incomplete":
        if result.get("counts") is not None or result.get("raw_score") is not None:
            raise ReportBlockedError("incomplete result cannot establish counts or score")
    elif (result.get("counts") != summary["counts"]
          or not isinstance(result.get("counts"), dict)
          or any(type(value) is not int for value in result["counts"].values())
          or type(result.get("raw_score")) is bool
          or result.get("raw_score") != summary["raw_score"]):
        raise ReportBlockedError(f"counts/score differ from normalized mutants: {prefix}")
    if state == "empty-scope":
        if paths or records or result.get("duration_seconds") is not None:
            raise ReportBlockedError("empty scope must have no files, mutants or duration")
    elif not paths:
        raise ReportBlockedError("nonempty condition requires selected source files")
    if state == "complete":
        _duration(result.get("duration_seconds"))
        if result.get("reason") is not None or result.get("status_limitations") != []:
            raise ReportBlockedError("complete result retains a failure or status limitation")
    elif state != "empty-scope" and not isinstance(result.get("reason"), str):
        raise ReportBlockedError("non-comparable result requires its preserved reason")
    recoverable = (state == "unstable" and result.get("reason") == INSTABILITY_REASON
                   and result.get("status_limitations") == []
                   and result.get("official_comparable") is False)
    if recoverable:
        _duration(result.get("duration_seconds"))
    if mode == "official" and (
        (state not in {"complete", "empty-scope"} and not recoverable) or (not optimized and not profile["qualified"])
        or (state == "complete" and result.get("official_comparable") is not True)
    ):
        raise ReportBlockedError(f"official report refuses non-comparable condition: {prefix}")
    evidence_paths = sorted({item[field] for item in records
                             for field in ("native_evidence_path", "timeout_evidence_path") if field in item})
    return {**result, "result_path": result_path, "source_paths": paths,
            "native_evidence_paths": evidence_paths}, records


def _condition(
    config: ProjectConfig, root: Path, lock: dict[str, object], mode: str, window: str,
) -> tuple[dict[str, object], tuple[dict[str, object], ...] | None]:
    if lock.get("flow_contract") == FLOW_CONTRACT:
        canonical = resolve_window(root, _read(root, "scopes.json"), window, mode)
        if canonical != window:
            condition, records = _condition(config, root, lock, mode, canonical)
            return {**condition, "window": window, "canonical_window": canonical,
                    "shared_measurement": True, "independent_condition": False}, records
    directory = contained_path(root, f"runs/{window}/{mode}")
    names = {item.name for item in directory.iterdir()}
    if names not in ({"rep-1"}, {"rep-1", "rep-2", "rep-3"}):
        raise ReportBlockedError(f"missing or unexpected repetitions: {window}/{mode}")
    if mode == "development" and names != {"rep-1"}:
        raise ReportBlockedError("development requires exactly one repetition")
    attempts = [_attempt(config, root, lock, mode, window, repetition)
                for repetition in range(1, len(names) + 1)]
    results = [item[0] for item in attempts]
    if any(item["source_paths"] != results[0]["source_paths"] for item in results):
        raise ReportBlockedError(f"source selection differs between repetitions: {window}")
    states = {item["state"] for item in results}
    if states == {"empty-scope"} and len(attempts) != 1:
        raise ReportBlockedError("empty scope requires one marker")
    if mode == "official" and states == {"complete"} and len(attempts) != 3:
        raise ReportBlockedError("official complete condition requires three repetitions")
    complete = states <= {"complete", "unstable"} if mode == "official" else states == {"complete"}
    stable = complete and (len(attempts) == 1 or repetitions_stable([item[1] for item in attempts]))
    consensus = None
    records = attempts[0][1] if stable or states == {"empty-scope"} else None
    if mode == "official" and states != {"empty-scope"}:
        if not complete or len(attempts) != 3:
            raise ReportBlockedError(f"official consensus requires three complete repetitions: {window}")
        try:
            records, consensus = conclusive_consensus([item[1] for item in attempts])
        except ResultValidationError as error:
            raise ReportBlockedError(str(error)) from error
    state = next(iter(states)) if len(states) == 1 else "incomplete"
    if consensus is not None:
        state = "complete"
    elif complete and not stable:
        state = "unstable"
    timings = duration_summary([item["duration_seconds"] for item in results]) if stable or consensus is not None else duration_summary([])
    summary = summarize_mutants(records) if consensus is not None else None
    return {
        "window": window, "state": state, "repetitions": results,
        "stable": stable if len(attempts) == 3 else None, "timing": timings,
        "counts": summary["counts"] if summary is not None else results[0]["counts"] if stable or state == "empty-scope" else None,
        "raw_score": summary["raw_score"] if summary is not None else results[0]["raw_score"] if stable else None,
        "equivalent_mutants": None,
        **({"consensus": consensus, "acceptance_policy": CONSENSUS_POLICY} if consensus is not None else {}),
        **({"canonical_window": window, "shared_measurement": False, "independent_condition": True}
           if lock.get("flow_contract") == FLOW_CONTRACT else {}),
    }, records
