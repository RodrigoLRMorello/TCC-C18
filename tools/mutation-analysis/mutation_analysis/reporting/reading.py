"""reporting: reading."""

from __future__ import annotations

import json
import math
from pathlib import Path
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.reporting.models import ReportBlockedError


def _object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ReportBlockedError(f"duplicate JSON field: {key}")
        result[key] = value
    return result


def _json(text: str) -> object:
    def invalid(value: str) -> None:
        raise ReportBlockedError(f"invalid JSON number: {value}")

    return json.loads(text, object_pairs_hook=_object, parse_constant=invalid)


def _read(root: Path, relative: str) -> dict[str, object]:
    data = _json(contained_path(root, relative).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ReportBlockedError(f"expected JSON object: {relative}")
    return data


def _duration(value: object) -> float:
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ReportBlockedError("invalid mutation duration")
    return float(value)
