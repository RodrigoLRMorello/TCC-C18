"""results: statistics."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from mutation_analysis.results.models import ResultValidationError, STATUSES
from mutation_analysis.results.records import _canonical, ordered_mutants


def summarize_mutants(
    records: Sequence[Mapping[str, object]], *, state: str = "complete",
) -> dict[str, object]:
    """Only a complete condition has a raw score; equivalence stays unknown."""
    if state not in {"complete", "empty-scope", "incomplete", "unstable", "blocked"}:
        raise ResultValidationError("unknown condition state")
    counts = {name: 0 for name in STATUSES}
    for item in ordered_mutants(records):
        counts[item["canonical_status"]] += 1
    counts["generated"] = len(records)
    denominator = counts["killed"] + counts["survived"] + counts["uncovered"]
    return {
        "counts": counts,
        "raw_score": counts["killed"] / denominator if state == "complete" and denominator else None,
        "equivalent_mutants": None,
    }


def repetitions_stable(repetitions: Sequence[Sequence[Mapping[str, object]]]) -> bool:
    """Three runs must have exactly the same identities and canonical/native statuses."""
    if len(repetitions) != 3:
        raise ResultValidationError("official stability requires three repetitions")
    signatures = [tuple(
        (item["project_id"], item["anchor_sha"], item["native_mutant_key"],
         item["canonical_status"], _canonical(item["native_status"]))
        for item in ordered_mutants(records)
    ) for records in repetitions]
    return signatures[0] == signatures[1] == signatures[2]
