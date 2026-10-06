"""Load the literal selected profiles, without implying native qualification."""

from __future__ import annotations

import json
from dataclasses import dataclass
from importlib.resources import files
from typing import Mapping


class ProfileValidationError(ValueError):
    """A profile differs from the selected methodological contract."""


@dataclass(frozen=True)
class MutationProfile:
    tool: str
    version: str
    operators: tuple[str, ...]


_SELECTED = {
    "java": MutationProfile(
        "pit", "1.24.0", ("CONDITIONALS_BOUNDARY", "NEGATE_CONDITIONALS", "MATH")
    ),
    "python": MutationProfile(
        "cosmic-ray",
        "8.7.0",
        (
            "core/ReplaceComparisonOperator_Lt_LtE",
            "core/ReplaceComparisonOperator_LtE_Lt",
            "core/ReplaceComparisonOperator_Gt_GtE",
            "core/ReplaceComparisonOperator_GtE_Gt",
            "core/ReplaceComparisonOperator_Eq_NotEq",
            "core/ReplaceComparisonOperator_NotEq_Eq",
            "core/ReplaceAndWithOr",
            "core/ReplaceOrWithAnd",
            "core/ReplaceBinaryOperator_Add_Sub",
            "core/ReplaceBinaryOperator_Sub_Add",
        ),
    ),
}


def validate_profile(language: str, data: Mapping[str, object]) -> MutationProfile:
    """Reject changed versions, duplicate IDs, additions and reordered profiles."""
    if language not in _SELECTED:
        raise ProfileValidationError(f"language: unknown profile {language!r}")
    selected = _SELECTED[language]
    if set(data) != {"tool", "version", "operators"}:
        raise ProfileValidationError("profile: expected tool, version and operators")
    for field in ("tool", "version"):
        if data[field] != getattr(selected, field):
            raise ProfileValidationError(f"profile.{field}: differs from selected profile")
    operators = data["operators"]
    if not isinstance(operators, list) or not all(
        isinstance(operator, str) for operator in operators
    ):
        raise ProfileValidationError("profile.operators: expected a list of native IDs")
    if len(operators) != len(set(operators)):
        raise ProfileValidationError("profile.operators: duplicate native ID")
    if tuple(operators) != selected.operators:
        raise ProfileValidationError("profile.operators: expected the exact selected order")
    return selected


def load_profile(language: str) -> MutationProfile:
    """Read packaged JSON independently of the current working directory."""
    if language not in _SELECTED:
        raise ProfileValidationError(f"language: unknown profile {language!r}")
    selected = _SELECTED[language]
    resource = files("mutation_analysis").joinpath(
        "profiles", f"{selected.tool}-{selected.version}-v1.json"
    )
    data = json.loads(resource.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ProfileValidationError("profile: expected a JSON object")
    return validate_profile(language, data)
