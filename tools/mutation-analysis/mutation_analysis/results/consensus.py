"""results: consensus."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from mutation_analysis.results.models import CONSENSUS_POLICY, ResultValidationError
from mutation_analysis.results.records import _canonical, ordered_mutants


def conclusive_consensus(
    repetitions: Sequence[Sequence[Mapping[str, object]]],
) -> tuple[tuple[dict[str, object], ...], dict[str, object]]:
    """Derive a population from three complete runs without changing observations."""
    if len(repetitions) != 3:
        raise ResultValidationError("consensus requires three repetitions")
    populations = [ordered_mutants(records) for records in repetitions]
    for repetition, records in enumerate(populations, 1):
        if any(item["repetition"] != repetition for item in records):
            raise ResultValidationError("consensus requires independent repetition contexts 1, 2, 3")
    identities = [{(r["project_id"], r["anchor_sha"], r["native_mutant_key"]) for r in records}
                  for records in populations]
    if identities[0] != identities[1] or identities[0] != identities[2]:
        raise ResultValidationError("consensus requires identical mutant identities")
    derived, details = [], []
    inconclusive = conflicts = recovered = 0
    for observations in zip(*populations):
        first = observations[0]
        for item in observations:
            if any(item[field] != first[field] for field in
                   ("source_path", "line_number", "operator_native", "window")):
                raise ResultValidationError("consensus structural context differs")
        valid = {item["canonical_status"] for item in observations} & {"killed", "survived"}
        signatures = {(item["canonical_status"], _canonical(item["native_status"]))
                      for item in observations}
        # A native representation changing within a conclusive status is not a
        # timeout/error recovery; preserve the block on unexplained evidence.
        for status in valid:
            native = {_canonical(item["native_status"]) for item in observations
                      if item["canonical_status"] == status}
            if len(native) != 1:
                raise ResultValidationError("unstable conclusive native representation")
        if len(valid) == 1:
            status = next(iter(valid))
            chosen = next(item for item in observations if item["canonical_status"] == status)
            if any(item["canonical_status"] not in {status, "timeout", "error"} for item in observations):
                raise ResultValidationError("unsupported conclusive status disagreement")
            recovered += len(signatures) > 1
            classification = "conclusive"
        elif len(valid) == 2:
            chosen = {**first, "canonical_status": "excluded"}
            classification = "conflicting"
            conflicts += 1
        else:
            if len(signatures) > 1 and not all(item["canonical_status"] in {"timeout", "error"}
                                              for item in observations):
                raise ResultValidationError("unsupported nonconclusive status disagreement")
            chosen = first if len(signatures) == 1 else {**first, "canonical_status": "error"}
            classification = "inconclusive"
            inconclusive += 1
        evidence = [{key: item[key] for key in
                     ("repetition", "canonical_status", "native_status", "native_evidence_path", "timeout_evidence_path")
                     if key in item}
                    for item in observations]
        detail = {"native_mutant_key": first["native_mutant_key"], "classification": classification,
                  "canonical_status": chosen["canonical_status"],
                  "support_count": sum(item["canonical_status"] == chosen["canonical_status"]
                                       for item in observations) if classification == "conclusive" else 0,
                  "observations": evidence}
        details.append(detail)
        derived.append({**chosen, "consensus": detail})
    return tuple(derived), {
        "policy": CONSENSUS_POLICY, "conclusive_count": len(derived) - inconclusive - conflicts,
        "inconclusive_count": inconclusive, "conflicting_count": conflicts,
        "recovered_count": recovered, "mutants": details,
    }
