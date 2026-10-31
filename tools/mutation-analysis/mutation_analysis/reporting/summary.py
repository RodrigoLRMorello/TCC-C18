"""reporting: summary."""

from __future__ import annotations

from mutation_analysis.configuration.config import ProjectConfig


def final_summary(config: ProjectConfig, document: dict[str, object], *,
                  acceptance: dict[str, object] | None = None) -> dict[str, object]:
    """Summarize a validated complete official report without granting acceptance."""
    windows = []
    for condition in document["conditions"]:
        shared = condition.get("shared_measurement", False)
        comparison = condition.get("comparison")
        compact_comparison = None
        if comparison is not None:
            compact_comparison = {
                "comparable": comparison["comparable"], "reason": comparison["reason"],
                "time_saved_fraction": comparison["time_saved_fraction"],
                "full_mutants_in_scope": {
                    status: {key: group[key] for key in (
                        "present_count", "retained_fraction",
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
            "repetition_count": len(condition["repetitions"]),
            "counts": condition["counts"], "raw_score": condition["raw_score"],
            "duration_seconds": condition["timing"]["duration_seconds"],
            "comparison_with_full": compact_comparison,
        })
    return {
        "schema_version": 3, "project_id": document["project_id"],
        "anchor_sha": document["anchor_sha"], "language": document["language"],
        "tool": {"name": document["tool"], "version": document["tool_version"]},
        "acceptance": {"state": acceptance["decision"] if acceptance is not None else "not-evaluated"},
        "windows": windows,
    }


# Expose the same projection to the packager.
_final_summary = final_summary
