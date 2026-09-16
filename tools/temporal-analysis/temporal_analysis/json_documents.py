"""Reading and schema validation of the JSON documents used by the pilot."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError
from referencing import Registry, Resource

SCHEMA_ID_PREFIX = "urn:tcc-c18:temporal-analysis:"
SCHEMA_FILE_SUFFIX = ".schema.json"
ROOT_FIELD = "$"


@dataclass(frozen=True)
class DocumentProblem:
    """One reason why a JSON document is invalid, located by a JSONPath-like field."""

    field: str
    reason: str


class InvalidDocumentError(Exception):
    """Raised when a JSON document cannot be read or does not match its schema."""

    def __init__(self, source: str, problems: Iterable[DocumentProblem]) -> None:
        self.source = source
        # Sorted and without duplicates, so the same document always reports the same way.
        self.problems = tuple(sorted(set(problems), key=_problem_order))
        details = "\n".join(f"  {problem.field}: {problem.reason}" for problem in self.problems)
        super().__init__(f"{source} is invalid:\n{details}")


class _DuplicateKeyError(ValueError):
    def __init__(self, key: str) -> None:
        super().__init__(key)
        self.key = key


class _NonStandardValueError(ValueError):
    def __init__(self, value: str) -> None:
        super().__init__(value)
        self.value = value


def read_json_document(path: Path) -> Any:
    """Read a UTF-8 JSON file, rejecting duplicate keys and non-standard values."""
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        problem = DocumentProblem(ROOT_FIELD, f"file is not valid UTF-8: {error.reason}")
        raise InvalidDocumentError(str(path), [problem]) from error
    return parse_json_document(text, str(path))


def parse_json_document(text: str, source: str) -> Any:
    """Parse JSON text with the same rules as read_json_document."""
    try:
        return json.loads(
            text,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_non_standard_value,
        )
    except _DuplicateKeyError as error:
        # The standard parser does not expose where the object is, so "$.." means "somewhere".
        problem = DocumentProblem(
            f"{ROOT_FIELD}..{error.key}", "key appears more than once in the same object"
        )
        raise InvalidDocumentError(source, [problem]) from error
    except _NonStandardValueError as error:
        problem = DocumentProblem(
            ROOT_FIELD, f"non-standard JSON value {error.value} is not allowed"
        )
        raise InvalidDocumentError(source, [problem]) from error
    except json.JSONDecodeError as error:
        problem = DocumentProblem(
            ROOT_FIELD, f"malformed JSON at line {error.lineno}, column {error.colno}: {error.msg}"
        )
        raise InvalidDocumentError(source, [problem]) from error


def validate_document(document: Any, schema_name: str, source: str) -> None:
    """Validate a parsed document against a package schema, reporting every problem."""
    validator = _validator(schema_name)
    problems = [
        problem
        for error in validator.iter_errors(document)
        for problem in _problems_from(error)
    ]
    if problems:
        raise InvalidDocumentError(source, problems)


def load_document(path: Path, schema_name: str) -> Any:
    """Read a JSON file and validate it against a package schema."""
    document = read_json_document(path)
    validate_document(document, schema_name, str(path))
    return document


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    document: dict[str, Any] = {}
    for key, value in pairs:
        if key in document:
            raise _DuplicateKeyError(key)
        document[key] = value
    return document


def _reject_non_standard_value(value: str) -> Any:
    raise _NonStandardValueError(value)


@lru_cache(maxsize=None)
def _registry() -> Registry:
    """Load every package schema, keyed by its $id, so schemas can reference each other."""
    schema_directory = resources.files("temporal_analysis").joinpath("schemas")
    loaded = []
    for entry in sorted(schema_directory.iterdir(), key=lambda item: item.name):
        if not entry.name.endswith(SCHEMA_FILE_SUFFIX):
            continue
        contents = json.loads(entry.read_text(encoding="utf-8"))
        expected_id = SCHEMA_ID_PREFIX + entry.name.removesuffix(SCHEMA_FILE_SUFFIX)
        if contents.get("$id") != expected_id:
            raise ValueError(f"schema {entry.name} must declare $id {expected_id!r}")
        loaded.append((expected_id, Resource.from_contents(contents)))
    return Registry().with_resources(loaded)


def schema_contents(schema_name: str) -> dict[str, Any]:
    """Contents of a package schema, for rules that reuse its definitions outside JSON."""
    registry = _registry()
    schema_id = SCHEMA_ID_PREFIX + schema_name
    if schema_id not in registry:
        raise ValueError(f"unknown schema: {schema_name!r}")
    return registry[schema_id].contents


@lru_cache(maxsize=None)
def _validator(schema_name: str) -> Draft202012Validator:
    return Draft202012Validator(schema_contents(schema_name), registry=_registry())


def _problems_from(error: ValidationError) -> list[DocumentProblem]:
    """Translate a jsonschema error into problems that name the exact field."""
    location = _field_path(error.absolute_path)
    if error.validator == "required":
        missing = [name for name in error.validator_value if name not in error.instance]
        return [
            DocumentProblem(f"{location}.{name}", "required field is missing") for name in missing
        ]
    if error.validator == "additionalProperties":
        known = set(error.schema.get("properties", {}))
        unknown = sorted(set(error.instance) - known)
        return [DocumentProblem(f"{location}.{name}", "unknown field") for name in unknown]
    if error.validator == "pattern" and "description" in error.schema:
        # A readable rule instead of the raw regular expression.
        return [DocumentProblem(location, f"{error.instance!r} {error.schema['description']}")]
    if error.validator in ("not", "oneOf") and "description" in error.schema:
        # A rule about the context of the field; the raw message would print whole schemas.
        return [DocumentProblem(location, error.schema["description"])]
    return [DocumentProblem(location, error.message)]


def _problem_order(problem: DocumentProblem) -> tuple[list[str | int], str]:
    # Numbers compare as numbers, so $.conditions[2] comes before $.conditions[10].
    parts = re.split(r"(\d+)", problem.field)
    return [int(part) if part.isdigit() else part for part in parts], problem.reason


def _field_path(path: Iterable[str | int]) -> str:
    text = ROOT_FIELD
    for part in path:
        text += f"[{part}]" if isinstance(part, int) else f".{part}"
    return text
