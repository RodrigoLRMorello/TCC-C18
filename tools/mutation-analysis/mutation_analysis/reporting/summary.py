"""reporting: summary."""

from __future__ import annotations

import math
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.results.models import CONSENSUS_POLICY


def final_summary(config: ProjectConfig, document: dict[str, object], *,
                  acceptance: dict[str, object] | None = None) -> dict[str, object]:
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
        "acceptance": ({"state": acceptance["decision"], "policy": acceptance["policy"],
                        "decision_path": "decisions/acceptance.json", "warnings": acceptance["warnings"]}
                       if acceptance is not None else {"state": "not-evaluated", "required_command": "corpus"}),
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


# Preserve historical imports while exposing the projection to the packager.
_final_summary = final_summary
