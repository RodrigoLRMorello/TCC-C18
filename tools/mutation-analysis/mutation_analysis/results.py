"""Structural mutation identities and conservative, explicit status normalization."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path

from mutation_analysis.evidence.artifacts import write_immutable_bytes
from mutation_analysis.adapters.cosmic_ray.audit import read_cosmic_dump
from mutation_analysis.adapters.cosmic_ray.timeout_observer import (
    TimeoutEvidenceError,
    read_timeout_evidence,
)
from mutation_analysis.evidence.paths import is_relative_posix_path
from mutation_analysis.adapters.pit.models import PitMutation
from mutation_analysis.adapters.pit.parser import parse_pit_xml


class ResultValidationError(ValueError):
    """A mutation cannot be normalized without losing or inventing evidence."""


COSMIC_TIMEOUT_LIMITATION = (
    "Cosmic Ray 8.7.0 records mutant timeout as normal/killed with output 'timeout'; "
    "test stdout can have the same value. Structured timeout evidence is required; "
    "historical sessions without that evidence remain blocked."
)
STATUSES = ("killed", "survived", "uncovered", "timeout", "invalid", "error", "excluded")
CONSENSUS_POLICY = "conclusive-consensus-v1"
INSTABILITY_REASON = "identity set or native/canonical status differs between repetitions"
PIT_STATUSES = {
    "KILLED": "killed", "SURVIVED": "survived", "NO_COVERAGE": "uncovered",
    "TIMED_OUT": "timeout", "NON_VIABLE": "invalid",
    "MEMORY_ERROR": "error", "RUN_ERROR": "error",
}


def _canonical(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _context(
    project_id: str, anchor_sha: str, window: str, repetition: int, evidence_path: str,
) -> dict[str, object]:
    if not isinstance(project_id, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", project_id):
        raise ResultValidationError("invalid project_id")
    if not isinstance(anchor_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", anchor_sha):
        raise ResultValidationError("anchor_sha must be a full commit SHA")
    if window not in {"full", "3", "6", "9", "12"}:
        raise ResultValidationError("unknown window")
    if type(repetition) is not int or repetition not in {1, 2, 3}:
        raise ResultValidationError("repetition must be 1, 2 or 3")
    if not is_relative_posix_path(evidence_path):
        raise ResultValidationError("native evidence must be a relative POSIX path")
    return {
        "project_id": project_id, "anchor_sha": anchor_sha, "window": window,
        "repetition": repetition, "native_evidence_path": evidence_path,
    }


def normalize_pit(
    path: Path, mapping: Mapping[str, Sequence[str]], source_paths: Sequence[str], *,
    project_id: str, anchor_sha: str, window: str, repetition: int, evidence_path: str,
) -> tuple[dict[str, object], ...]:
    """Read audited XML; retain the entire bytecode location, including source line."""
    context = _context(project_id, anchor_sha, window, repetition, evidence_path)
    records = []
    for item in parse_pit_xml(path, mapping, source_paths):
        records.append(_pit_record(item, context))
    return ordered_mutants(records)


def _pit_record(item: PitMutation, context: Mapping[str, object]) -> dict[str, object]:
    status = PIT_STATUSES.get(item.native_status)
    if status is None:
        raise ResultValidationError(f"unknown PIT status: {item.native_status}")
    key = _canonical([
        item.source_path, item.binary_class_name, item.mutated_method, item.method_description,
        item.line_number, item.operator_native, list(item.indexes), list(item.blocks),
    ])
    return {
        **context, "source_path": item.source_path, "line_number": item.line_number,
        "operator_native": item.operator_native, "native_mutant_key": key,
        "native_status": item.native_status, "canonical_status": status,
    }


def normalize_cosmic(
    path: Path, source_path: str, *, project_id: str, anchor_sha: str,
    window: str, repetition: int, evidence_path: str, official: bool = False,
    timeout_evidence: Path | None = None, timeout_evidence_path: str | None = None,
) -> tuple[dict[str, object], ...]:
    """Keep native outcomes; distinguish timeout using the observer's per-job receipts."""
    context = _context(project_id, anchor_sha, window, repetition, evidence_path)
    jobs = read_cosmic_dump(path, source_path, completed=True)
    if timeout_evidence is None or not is_relative_posix_path(timeout_evidence_path):
        raise ResultValidationError(COSMIC_TIMEOUT_LIMITATION)
    try:
        statuses = read_timeout_evidence(timeout_evidence, jobs, source_path)
    except TimeoutEvidenceError as error:
        raise ResultValidationError(str(error)) from error
    records = []
    for job, (mutation, result) in jobs.items():
        if result["worker_outcome"] != "normal" or result["test_outcome"] not in {"killed", "survived"}:
            raise ResultValidationError(
                f"unproved Cosmic Ray status pair: {result['worker_outcome']}/{result['test_outcome']}"
            )
        key = _canonical([
            source_path, mutation["operator_name"], mutation["occurrence"],
            mutation["start_pos"], mutation["end_pos"], mutation["operator_args"],
        ])
        records.append({
            **context, "source_path": source_path, "line_number": mutation["start_pos"][0],
            "operator_native": mutation["operator_name"], "native_mutant_key": key,
            "native_job_id": job,
            "native_status": {name: result[name] for name in ("worker_outcome", "test_outcome")},
            "canonical_status": statuses[job],
            "timeout_evidence_path": timeout_evidence_path,
        })
    return ordered_mutants(records)


def ordered_mutants(records: Sequence[Mapping[str, object]]) -> tuple[dict[str, object], ...]:
    """Reject collisions across sessions before publishing a deterministic JSONL."""
    identities = set()
    result = []
    for item in records:
        try:
            required = {
                "project_id", "anchor_sha", "window", "repetition", "source_path", "line_number",
                "operator_native", "native_mutant_key", "native_status", "canonical_status",
                "native_evidence_path",
            }
            if not required <= item.keys():
                raise ResultValidationError("partial normalized mutation")
            _context(item["project_id"], item["anchor_sha"], item["window"], item["repetition"],
                     item["native_evidence_path"])
            if (not is_relative_posix_path(item["source_path"])
                    or type(item["line_number"]) is not int or item["line_number"] <= 0
                    or not isinstance(item["operator_native"], str) or not item["operator_native"]
                    or not isinstance(item["native_status"], (str, dict))):
                raise ResultValidationError("invalid normalized mutation fields")
            identity = (item["project_id"], item["anchor_sha"], item["native_mutant_key"])
            if not isinstance(identity[2], str) or not identity[2]:
                raise ResultValidationError("missing structural identity")
            if identity in identities:
                raise ResultValidationError("duplicate structural mutant identity")
            if item["canonical_status"] not in STATUSES:
                raise ResultValidationError("unknown canonical status")
            identities.add(identity)
            result.append(dict(item))
        except (KeyError, TypeError) as error:
            raise ResultValidationError(f"partial normalized mutation: {error}") from error
    return tuple(sorted(result, key=lambda item: item["native_mutant_key"]))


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


def write_mutants(root: Path, records: Sequence[Mapping[str, object]]) -> Path:
    content = "".join(_canonical(item) + "\n" for item in ordered_mutants(records))
    return write_immutable_bytes(root, "mutants.jsonl", content.encode("utf-8"))
