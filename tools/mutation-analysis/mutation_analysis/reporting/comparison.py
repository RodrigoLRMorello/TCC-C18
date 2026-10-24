"""reporting: comparison."""

from __future__ import annotations

from mutation_analysis.reporting.models import ReportBlockedError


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
