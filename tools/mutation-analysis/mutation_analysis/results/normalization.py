"""results: normalization."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from mutation_analysis.adapters.cosmic_ray.audit import read_cosmic_dump
from mutation_analysis.adapters.cosmic_ray.timeout_observer import (
    TimeoutEvidenceError,
    read_timeout_evidence,
)
from mutation_analysis.evidence.paths import is_relative_posix_path
from mutation_analysis.adapters.pit.models import PitMutation
from mutation_analysis.adapters.pit.parser import parse_pit_xml
from mutation_analysis.results.models import (
    COSMIC_TIMEOUT_LIMITATION,
    PIT_STATUSES,
    ResultValidationError,
)
from mutation_analysis.results.records import _canonical, _context, ordered_mutants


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
