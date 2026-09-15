"""Helpers shared by the schema tests: changes applied to copies of valid documents."""

from __future__ import annotations

import copy
import unittest
from collections.abc import Callable, Iterable
from typing import Any

from temporal_analysis.json_documents import InvalidDocumentError, validate_document

Change = Callable[[Any], None]
# (label, change applied to a copy of a valid document, field expected, text expected in the reason)
InvalidCase = tuple[str, Change, str, str]


def set_field(path: tuple[str | int, ...], value: Any) -> Change:
    """Return a change that sets the value at path, for example ("environment", "user")."""

    def change(document: Any) -> None:
        _parent_of(document, path)[path[-1]] = value

    return change


def remove_field(path: tuple[str | int, ...]) -> Change:
    """Return a change that removes the value at path."""

    def change(document: Any) -> None:
        del _parent_of(document, path)[path[-1]]

    return change


def assert_valid_cases(
    test: unittest.TestCase, base: Any, schema_name: str, cases: Iterable[tuple[str, Change]]
) -> None:
    """Check that each change keeps a copy of base valid."""
    for label, change in cases:
        with test.subTest(label):
            document = copy.deepcopy(base)
            change(document)

            validate_document(document, schema_name, label)


def assert_invalid_cases(
    test: unittest.TestCase,
    base: Any,
    schema_name: str,
    cases: Iterable[InvalidCase],
    validate: Callable[[Any, str, str], None] = validate_document,
) -> None:
    """Check that each change makes a copy of base invalid, with the expected field and reason."""
    for label, change, field, reason in cases:
        with test.subTest(label):
            document = copy.deepcopy(base)
            change(document)

            with test.assertRaises(InvalidDocumentError) as context:
                validate(document, schema_name, label)

            problems = context.exception.problems
            reasons = [problem.reason for problem in problems if problem.field == field]
            test.assertTrue(
                any(reason in text for text in reasons),
                f"expected {reason!r} at {field}, got {context.exception.problems}",
            )


def _parent_of(document: Any, path: tuple[str | int, ...]) -> Any:
    target = document
    for part in path[:-1]:
        target = target[part]
    return target
