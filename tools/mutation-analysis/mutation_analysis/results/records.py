"""results: records."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from mutation_analysis.evidence.artifacts import write_immutable_bytes
from mutation_analysis.evidence.paths import is_relative_posix_path
from mutation_analysis.results.models import ResultValidationError, STATUSES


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


def write_mutants(root: Path, records: Sequence[Mapping[str, object]]) -> Path:
    content = "".join(_canonical(item) + "\n" for item in ordered_mutants(records))
    return write_immutable_bytes(root, "mutants.jsonl", content.encode("utf-8"))
