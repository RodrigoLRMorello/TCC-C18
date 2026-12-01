"""results: statistics."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from mutation_analysis.results.models import ResultValidationError, STATUSES
from mutation_analysis.results.records import ordered_mutants


def summarize_mutants(
    records: Sequence[Mapping[str, object]], *, state: str = "complete",
) -> dict[str, object]:
    """Only a complete condition has a raw score; equivalence stays unknown."""
    if state not in {"complete", "empty-scope", "incomplete", "blocked"}:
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
