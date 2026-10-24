"""Read execution evidence and validate native receipts without orchestration."""

from __future__ import annotations

import json
import math
from pathlib import Path

from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.evidence.paths import contained_path


class RunBlockedError(ValueError):
    """A frozen prerequisite or a complete comparable condition is unavailable."""


def unique_evidence_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    data = {}
    for key, value in pairs:
        if key in data:
            raise RunBlockedError(f"duplicate evidence JSON field: {key}")
        data[key] = value
    return data


def read_run_evidence(root: Path, relative: str) -> dict[str, object]:
    try:
        data = json.loads(contained_path(root, relative).read_text(encoding="utf-8"),
                          object_pairs_hook=unique_evidence_object)
        if not isinstance(data, dict):
            raise RunBlockedError(f"evidence must be a JSON object: {relative}")
        return data
    except (OSError, ValueError) as error:
        raise RunBlockedError(f"evidence {relative}: {error}") from error


def native_duration(value: object) -> float:
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise RunBlockedError("native duration is missing or invalid")
    return float(value)


def require_native_receipt(
    config: ProjectConfig, root: Path, relative: str, digest: str,
) -> dict[str, object]:
    receipt = read_run_evidence(root, relative)
    if (receipt.get("state") != "completed" or receipt.get("native_exit_code") != 0
            or receipt.get("timed_out") is not False or receipt.get("errors") != []
            or receipt.get("anchor_sha") != config.anchor_sha
            or receipt.get("image_digest") != digest):
        raise RunBlockedError(f"native receipt is incomplete or inconsistent: {relative}")
    native_duration(receipt.get("duration_seconds"))
    return receipt
