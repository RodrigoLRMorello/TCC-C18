"""JSON Schema validation for the temporal-analysis pilot contracts."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import ValidationError

from temporal_analysis.path_validation import is_relative_posix_path as _is_relative_posix_path


SCHEMA_PATH = Path(__file__).with_name("contracts.schema.json")

SCHEMA_DEFINITIONS = {
    "manifest-preliminary": "manifestPreliminary",
    "manifest-qualified": "manifestQualified",
    "manifest-locked": "manifestLocked",
    "project-profile": "projectProfile",
    "coverage-inventory": "coverageInventory",
    "sfl-inventory": "sflInventory",
    "operator-catalog": "operatorCatalog",
    "mutation-opportunities": "mutationOpportunities",
    "decision-request": "decisionRequest",
    "decisions": "decisions",
    "attempt": "attempt",
    "native-exit": "nativeExit",
    "result": "result",
}

ALLOWED_COMMAND_TOKENS = frozenset({"{repo}", "{output}", "{filter}"})
PLACEHOLDER_PATTERN = re.compile(r"\{[^{}]+\}|\$\{[^{}]+\}")
FORMAT_CHECKER = FormatChecker()


@FORMAT_CHECKER.checks("artifact-path")
@FORMAT_CHECKER.checks("repo-path")
def is_relative_posix_path(value: object) -> bool:
    """Return whether a contract path is relative and safely portable."""
    return _is_relative_posix_path(value)


@FORMAT_CHECKER.checks("fixed-version")
def is_fixed_version(value: object) -> bool:
    """Reject floating versions and version-range syntax in declared profiles."""
    if not isinstance(value, str) or not value:
        return False
    forbidden_tokens = ("latest", "*", "<", ">", "=", "~", "^")
    return not any(token in value.lower() for token in forbidden_tokens)


@dataclass(frozen=True)
class ValidationIssue:
    """A field-specific contract validation failure."""

    field: str
    reason: str


class ContractValidationError(ValueError):
    """Raised when a JSON document violates a pilot contract."""

    def __init__(self, issues: Sequence[ValidationIssue]) -> None:
        self.issues = tuple(issues)
        message = "; ".join(f"{issue.field}: {issue.reason}" for issue in self.issues)
        super().__init__(message)


class DuplicateJsonKeyError(ContractValidationError):
    """Raised when a JSON object contains the same key more than once."""


def load_json(path: Path) -> object:
    """Load UTF-8 JSON while rejecting duplicate object keys."""
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object)
    except json.JSONDecodeError as error:
        raise ContractValidationError(
            [ValidationIssue("$", f"malformed JSON: {error.msg}")]
        ) from error


def validate_file(path: Path, document_kind: str) -> object:
    """Load and validate a contract document, including local profile references."""
    document = load_json(path)
    validate_document(document, document_kind, document_path=path)
    return document


def validate_document(
    document: object,
    document_kind: str,
    *,
    document_path: Path | None = None,
) -> None:
    """Validate one document against its JSON Schema and semantic constraints."""
    definition = SCHEMA_DEFINITIONS.get(document_kind)
    if definition is None:
        raise ValueError(f"unknown contract document kind: {document_kind}")

    validator = Draft202012Validator(
        _schema_for(definition),
        format_checker=FORMAT_CHECKER,
    )
    issues = [_issue_from_jsonschema_error(error) for error in validator.iter_errors(document)]
    if not issues:
        issues.extend(_placeholder_issues(document))
        issues.extend(_semantic_issues(document, document_kind, document_path))

    if issues:
        raise ContractValidationError(sorted(issues, key=lambda issue: (issue.field, issue.reason)))


def _schema_for(definition: str) -> dict[str, object]:
    master_schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$defs": master_schema["$defs"],
        "$ref": f"#/$defs/{definition}",
    }


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateJsonKeyError(
                [ValidationIssue(f"$.{key}", "duplicate object key")]
            )
        result[key] = value
    return result


def _issue_from_jsonschema_error(error: ValidationError) -> ValidationIssue:
    field = "$" + "".join(
        f"[{part}]" if isinstance(part, int) else f".{part}"
        for part in error.absolute_path
    )
    return ValidationIssue(field, error.message)


def _placeholder_issues(document: object, field: str = "$") -> list[ValidationIssue]:
    if isinstance(document, str):
        matches = PLACEHOLDER_PATTERN.findall(document)
        if not matches or document in ALLOWED_COMMAND_TOKENS:
            return []
        return [ValidationIssue(field, "unresolved placeholder")]

    if isinstance(document, list):
        return [
            issue
            for index, value in enumerate(document)
            for issue in _placeholder_issues(value, f"{field}[{index}]")
        ]

    if isinstance(document, Mapping):
        return [
            issue
            for key, value in document.items()
            for issue in _placeholder_issues(value, f"{field}.{key}")
        ]

    return []


def _semantic_issues(
    document: object,
    document_kind: str,
    document_path: Path | None,
) -> list[ValidationIssue]:
    if not isinstance(document, Mapping):
        return []

    issues: list[ValidationIssue] = []
    if document_kind == "manifest-preliminary" and document_path is not None:
        for index, profile_path in enumerate(document["project_profiles"]):
            expected_path = document_path.parent / str(profile_path)
            if not expected_path.is_file():
                issues.append(
                    ValidationIssue(
                        f"$.project_profiles[{index}]",
                        "referenced project profile does not exist",
                    )
                )

    if document_kind in {"manifest-qualified", "manifest-locked"}:
        units = document["units"]
        unit_ids = [unit["unit_id"] for unit in units]
        issues.extend(_duplicate_identifier_issues("$.units", unit_ids))

        environment_ids = {
            environment["environment_id"] for environment in document["environments"]
        }
        for index, unit in enumerate(units):
            if unit["environment_id"] not in environment_ids:
                issues.append(
                    ValidationIssue(
                        f"$.units[{index}].environment_id",
                        "does not reference an environment",
                    )
                )

        prepared_unit_ids = [
            prepared_unit["unit_id"] for prepared_unit in document["prepared_units"]
        ]
        issues.extend(_duplicate_identifier_issues("$.prepared_units", prepared_unit_ids))
        for index, unit_id in enumerate(prepared_unit_ids):
            if unit_id not in unit_ids:
                issues.append(
                    ValidationIssue(
                        f"$.prepared_units[{index}].unit_id",
                        "does not reference a unit",
                    )
                )

    if document_kind == "manifest-locked":
        conditions = document["conditions"]
        condition_ids = [condition["condition_id"] for condition in conditions]
        issues.extend(_duplicate_identifier_issues("$.conditions", condition_ids))
        unit_ids = {unit["unit_id"] for unit in document["units"]}
        environment_ids = {
            environment["environment_id"] for environment in document["environments"]
        }
        tool_profile_ids = {
            profile["tool_profile_id"] for profile in document["tool_profiles"]
        }
        for index, condition in enumerate(conditions):
            if condition["unit_id"] not in unit_ids:
                issues.append(
                    ValidationIssue(
                        f"$.conditions[{index}].unit_id",
                        "does not reference a unit",
                    )
                )
            if condition["environment_id"] not in environment_ids:
                issues.append(
                    ValidationIssue(
                        f"$.conditions[{index}].environment_id",
                        "does not reference an environment",
                    )
                )
            if condition["tool_profile_id"] not in tool_profile_ids:
                issues.append(
                    ValidationIssue(
                        f"$.conditions[{index}].tool_profile_id",
                        "does not reference a tool profile",
                    )
                )

    return issues


def _duplicate_identifier_issues(
    field: str,
    identifiers: Sequence[str],
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    seen: set[str] = set()
    for index, identifier in enumerate(identifiers):
        if identifier in seen:
            issues.append(ValidationIssue(f"{field}[{index}]", "duplicate identifier"))
        seen.add(identifier)
    return issues
