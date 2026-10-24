"""Rebuild temporal projections from frozen, mode-specific mutation results."""

from __future__ import annotations

import json
import math
import re
from collections.abc import Sequence
from pathlib import Path
from statistics import median

from mutation_analysis.evidence.artifacts import write_report_projection
from mutation_analysis.execution.baseline import normalized_config
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.evidence.paths import contained_path, is_relative_posix_path
from mutation_analysis.research_approval import read_research_approval
from mutation_analysis.results import (
    CONSENSUS_POLICY, INSTABILITY_REASON, ResultValidationError, conclusive_consensus,
    ordered_mutants, repetitions_stable, summarize_mutants,
)
from mutation_analysis.history.models import WINDOWS
from mutation_analysis.execution.contracts import FLOW_CONTRACT, resolve_window


class ReportBlockedError(ValueError):
    """Preserved results cannot support the requested report."""


def _object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ReportBlockedError(f"duplicate JSON field: {key}")
        result[key] = value
    return result


def _json(text: str) -> object:
    def invalid(value: str) -> None:
        raise ReportBlockedError(f"invalid JSON number: {value}")

    return json.loads(text, object_pairs_hook=_object, parse_constant=invalid)


def _read(root: Path, relative: str) -> dict[str, object]:
    data = _json(contained_path(root, relative).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ReportBlockedError(f"expected JSON object: {relative}")
    return data


def _duration(value: object) -> float:
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ReportBlockedError("invalid mutation duration")
    return float(value)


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


def _comparison(
    full: dict[str, object], window: dict[str, object],
    full_records: tuple[dict[str, object], ...] | None,
    window_records: tuple[dict[str, object], ...] | None,
) -> dict[str, object]:
    comparable = full_records is not None and window_records is not None
    reference = {item["native_mutant_key"]: item for item in full_records or ()}
    selected = {item["native_mutant_key"]: item for item in window_records or ()}
    groups = {}
    changes = []
    for key in sorted(reference.keys() & selected.keys()):
        before, after = reference[key], selected[key]
        if any(before[field] != after[field] for field in ("source_path", "line_number", "operator_native")):
            raise ReportBlockedError("same mutant identity has inconsistent structural fields")
        if before["canonical_status"] in {"killed", "survived"} and (
            before["canonical_status"] != after["canonical_status"]
            or before["native_status"] != after["native_status"]
        ):
            changes.append({"native_mutant_key": key, "full_status": before["canonical_status"],
                            "window_status": after["canonical_status"],
                            "full_native_status": before["native_status"],
                            "window_native_status": after["native_status"],
                            "full_evidence_path": before["native_evidence_path"],
                            "window_evidence_path": after["native_evidence_path"]})
    for status in ("killed", "survived"):
        keys = {key for key, item in reference.items() if item["canonical_status"] == status}
        present = sorted(keys & selected.keys()) if comparable else []
        absent = sorted(keys - selected.keys()) if comparable else []
        non_mappable = sorted(keys) if not comparable else []
        groups[status] = {
            "full_count": len(keys) if full_records is not None else None,
            "present_identities": present, "absent_identities": absent,
            "non_mappable_identities": non_mappable,
            "present_count": len(present) if comparable else None,
            "absent_count": len(absent) if comparable else None,
            "non_mappable_count": len(non_mappable) if full_records is not None else None,
            "retained_fraction": len(present) / len(keys) if comparable and keys else None,
        }
    full_time = full["timing"]["median_seconds"]
    window_time = window["timing"]["median_seconds"]
    if len(full["timing"]["raw_seconds"]) == 1:
        full_time = full["timing"]["raw_seconds"][0]
    if len(window["timing"]["raw_seconds"]) == 1:
        window_time = window["timing"]["raw_seconds"][0]
    timed = comparable and full_time is not None and window_time is not None
    saved = full_time - window_time if timed else None
    return {
        "comparable": comparable,
        "reason": None if comparable else "full or window is blocked, incomplete or unstable",
        "groups": groups, "new_identities": sorted(selected.keys() - reference.keys()) if comparable else None,
        "status_changes": changes if comparable else None,
        "time_basis": "median of three repetitions" if len(full["repetitions"]) == 3 else "single development repetition",
        "time_saved_seconds": saved,
        "time_saved_fraction": saved / full_time if timed and full_time > 0 else None,
        "full_result_paths": [item["result_path"] for item in full["repetitions"]],
        "window_result_paths": [item["result_path"] for item in window["repetitions"]],
    }


def build_report(config: ProjectConfig, output: Path, mode: str) -> dict[str, object]:
    """Read frozen artifacts only; unavailable comparisons never become absence."""
    try:
        return _document(config, output, mode)
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as error:
        raise ReportBlockedError(f"report evidence blocked: {error}") from error


def _document(config: ProjectConfig, output: Path, mode: str) -> dict[str, object]:
    if mode not in {"development", "official"}:
        raise ReportBlockedError("unknown report mode")
    root = contained_path(output, config.project_id)
    lock = _read(root, "project.lock.json")
    expected_profile = {"tool": config.profile.tool, "version": config.profile.version,
                        "operators": list(config.profile.operators), "qualified": False}
    if (lock.get("state") != "baseline-completed" or lock.get("anchor_sha") != config.anchor_sha
            or lock.get("config") != normalized_config(config) or lock.get("profile") != expected_profile
            or lock.get("baseline_argv") != list(config.baseline_argv)
            or not isinstance(lock.get("image_digest"), str)
            or not re.fullmatch(r"sha256:[0-9a-f]{64}", lock["image_digest"])):
        raise ReportBlockedError("project lock differs from supplied config/profile or completed baseline")
    scopes = _read(root, "scopes.json")
    if scopes.get("project_id") != config.project_id or scopes.get("anchor_sha") != config.anchor_sha:
        raise ReportBlockedError("scopes differ from project/anchor")
    decision_path = root / "qualification/decision.json"
    contract = _read(root, "qualification/decision.json").get("flow_contract") if decision_path.is_file() else None
    if contract not in {None, FLOW_CONTRACT}:
        raise ReportBlockedError("unknown qualification flow contract")
    if contract == FLOW_CONTRACT:
        lock = {**lock, "flow_contract": FLOW_CONTRACT}
        if mode == "official":
            read_research_approval(config, root, lock)
    attempts = [_condition(config, root, lock, mode, window) for window in WINDOWS]
    for window, (condition, _) in zip(WINDOWS, attempts):
        paths = [item["source_path"] for item in scopes["windows"][window]["files"]]
        if condition["repetitions"][0]["source_paths"] != paths:
            raise ReportBlockedError(f"condition selection differs from frozen scopes: {window}")
    for condition, records in attempts[1:]:
        condition["comparison"] = _comparison(attempts[0][0], condition, attempts[0][1], records)
    return {
        "project_id": config.project_id, "anchor_sha": config.anchor_sha,
        "language": config.language, "tool": config.profile.tool, "tool_version": config.profile.version,
        "mode": mode, "label": "não oficial" if mode == "development" else "official",
        "equivalent_mutants": None, "source_paths": ["project.lock.json", "scopes.json"],
        "comparison_rule": "Complete conditions use structural identity; unavailable conditions are non-mappable.",
        "conditions": [item[0] for item in attempts],
        **({"acceptance_policy": CONSENSUS_POLICY} if mode == "official" else {}),
        **({"flow_contract": FLOW_CONTRACT, "duration_basis": "condition wall elapsed",
            "independent_conditions": sorted({item[0]["canonical_window"] for item in attempts}),
            "acceptance": "requires separate native corpus audit"}
           if lock.get("flow_contract") == FLOW_CONTRACT else {}),
    }


def generate_report(config: ProjectConfig, output: Path, mode: str) -> Path:
    """Publish replaceable JSON/Markdown after all requested-mode validation succeeds."""
    document = build_report(config, output, mode)
    markdown = _markdown(document)
    root = contained_path(output, config.project_id)
    path = write_report_projection(root, "report.json", document)
    write_report_projection(root, "report.md", markdown)
    if mode == "official":
        write_report_projection(root, "summary.json", _final_summary(config, document))
    return path


def _final_summary(config: ProjectConfig, document: dict[str, object]) -> dict[str, object]:
    """Summarize a validated complete official report without granting acceptance."""
    windows = []
    canonical = []
    for condition in document["conditions"]:
        shared = condition.get("shared_measurement", False)
        if not shared:
            canonical.append(condition)
        comparison = condition.get("comparison")
        compact_comparison = None
        if comparison is not None:
            compact_comparison = {
                "comparable": comparison["comparable"], "reason": comparison["reason"],
                "time_saved_seconds": comparison["time_saved_seconds"],
                "time_saved_fraction": comparison["time_saved_fraction"],
                "full_mutants_in_scope": {
                    status: {key: group[key] for key in (
                        "full_count", "present_count", "absent_count", "retained_fraction",
                    )}
                    for status, group in comparison["groups"].items()
                },
                "new_mutant_count": len(comparison["new_identities"]),
                "status_change_count": len(comparison["status_changes"]),
            }
        windows.append({
            "window": condition["window"], "state": condition["state"],
            "canonical_window": condition.get("canonical_window", condition["window"]),
            "shared_measurement": shared,
            "selected_file_count": len(condition["repetitions"][0]["source_paths"]),
            "repetition_count": len(condition["repetitions"]), "stable": condition["stable"],
            "counts": condition["counts"], "raw_score": condition["raw_score"],
            **({"consensus": {key: value for key, value in condition["consensus"].items()
                              if key != "mutants"}} if "consensus" in condition else {}),
            "timing_seconds": {key: value for key, value in condition["timing"].items()
                               if key != "raw_seconds"},
            "comparison_with_full": compact_comparison,
        })
    return {
        "schema_version": 1, "project_id": document["project_id"],
        "anchor_sha": document["anchor_sha"], "language": document["language"],
        "tool": {"name": document["tool"], "version": document["tool_version"]},
        "mode": "official", "execution_state": "complete",
        "acceptance_policy": CONSENSUS_POLICY,
        "acceptance": {"state": "not-evaluated", "required_command": "corpus"},
        "execution": {
            "independent_condition_count": len(canonical),
            "completed_repetition_count": sum(len(item["repetitions"]) for item in canonical
                                              if item["state"] != "empty-scope"),
            "conditions_duration_seconds": math.fsum(
                duration for item in canonical for duration in item["timing"]["raw_seconds"]),
            "duration_basis": document.get("duration_basis", "native effort sum"),
        },
        "configuration": {
            "baseline_argv": list(config.baseline_argv),
            "mutation_argv": list(config.mutation_argv), "workers": config.workers,
            "production_roots": list(config.production_roots),
            "excluded_production_paths": list(config.excluded_paths),
        },
        "windows": windows,
        "limitations": [
            "Execution completion does not establish scientific corpus acceptance.",
            "Conclusive consensus preserves observations; it does not assert strict repetition stability.",
            "Equivalent mutants are unknown; raw scores are uncorrected.",
            "Surviving mutants do not establish real defects.",
            "Test exclusions and image patches are not inferred from supplied commands.",
            "Shared windows are not independent measurements.",
        ],
        "details": {"report_json": "report.json", "report_markdown": "report.md",
                    "report_mode": "official", "frozen_configuration": "project.lock.json",
                    "scopes": "scopes.json", "runs": "runs"},
    }


def _markdown(document: dict[str, object]) -> str:
    def value(item: object) -> str:
        return "undefined" if item is None else str(item)

    lines = [f"# Mutation report: {document['project_id']}", "",
             f"Mode: **{document['mode']} — {document['label']}**", "",
             f"Language: {document['language']}; tool: {document['tool']} {document['tool_version']}.",
             f"Anchor: `{document['anchor_sha']}`. Equivalent mutants: unknown (`null`).", "",
             "Frozen sources: [project.lock.json](project.lock.json), [scopes.json](scopes.json).", "",
             "Raw score = killed / (killed + survived + uncovered).", "",
             "Single-project comparison. No universal acceptance threshold; scores are not combined across languages.", ""]
    for condition in document["conditions"]:
        lines.extend([f"## Scope {condition['window']}: {condition['state']}", "",
                      f"Counts: `{json.dumps(condition['counts'], sort_keys=True)}`.",
                      f"Raw score: {value(condition['raw_score'])}.", "",
                      "| Repetition | State | Duration (s) | Result source |",
                      "| --- | --- | --- | --- |"])
        if condition.get("shared_measurement"):
            lines[-2:-2] = [f"Shared measurement of scope {condition['canonical_window']}; no independent execution.", ""]
        for result in condition["repetitions"]:
            relative = result["result_path"]
            lines.append(f"| {result['repetition']} | {result['state']} | {value(result['duration_seconds'])} | [{relative}]({relative}) |")
        lines.append("")
        if "consensus" in condition:
            consensus = condition["consensus"]
            lines.extend([f"Acceptance policy: {CONSENSUS_POLICY}; strict stability: {condition['stable']}.",
                          f"Conclusive={consensus['conclusive_count']}; inconclusive={consensus['inconclusive_count']}; "
                          f"conflicting={consensus['conflicting_count']}; recovered={consensus['recovered_count']}.", ""])
        timing = condition["timing"]
        lines.extend([f"Raw durations (s): `{timing['raw_seconds']}`.",
                      f"Median/minimum/maximum/range (s): {value(timing['median_seconds'])} / "
                      f"{value(timing['minimum_seconds'])} / {value(timing['maximum_seconds'])} / {value(timing['range_seconds'])}.", ""])
        for result in condition["repetitions"]:
            if result.get("reason"):
                lines.extend([f"Preserved reason: {result['reason']}", ""])
            sources = [result["input_path"], result["mutants_path"], *result["native_evidence_paths"]]
            lines.extend(["Sources: " + ", ".join(f"[{path}]({path})" for path in sources), ""])
        comparison = condition.get("comparison")
        if comparison is not None:
            lines.extend(["### Comparison with full", "",
                          f"Time saved (s): {value(comparison['time_saved_seconds'])}; fraction: {value(comparison['time_saved_fraction'])}.", ""])
            for status in ("killed", "survived"):
                group = comparison["groups"][status]
                lines.append(f"Full {status}: present={group['present_count']}, absent={group['absent_count']}, "
                             f"non-mappable={group['non_mappable_count']}, retained fraction={value(group['retained_fraction'])}.")
            lines.extend([f"New identities: `{json.dumps(comparison['new_identities'], ensure_ascii=False)}`.",
                          f"Status changes: `{json.dumps(comparison['status_changes'], ensure_ascii=False, sort_keys=True)}`.", ""])
    return "\n".join(lines) + "\n"
