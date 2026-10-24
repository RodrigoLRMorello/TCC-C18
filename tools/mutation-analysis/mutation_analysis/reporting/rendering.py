"""reporting: rendering."""

from __future__ import annotations

import json
from mutation_analysis.results.models import CONSENSUS_POLICY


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
