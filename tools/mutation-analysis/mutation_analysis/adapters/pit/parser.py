"""adapters: pit: parser."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from xml.etree import ElementTree
from mutation_analysis.configuration.profiles import load_profile
from mutation_analysis.adapters.pit.mapping import selected_classes
from mutation_analysis.adapters.pit.models import (
    PitBlockedError,
    PitMutation,
    _STATUSES,
)


def parse_pit_xml(
    path: Path, mapping: Mapping[str, Sequence[str]], source_paths: Sequence[str],
    *, dry_run: bool = False,
) -> tuple[PitMutation, ...]:
    """Audit every record; never discard out-of-scope classes or unwanted mutators."""
    native_operators = load_profile("java").native_operators
    allowed = set(selected_classes(mapping, source_paths))
    by_class: dict[str, str] = {}
    for source in sorted(mapping):
        for name in mapping[source]:
            if name in by_class:
                raise PitBlockedError(f"class has multiple source mappings: {name}")
            by_class[name] = source
    if path.is_symlink() or not path.is_file():
        raise PitBlockedError("PIT XML must be a regular preserved file")
    try:
        data = path.read_bytes()
        if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
            raise PitBlockedError("PIT XML must not declare entities")
        root = ElementTree.fromstring(data)
    except (OSError, ElementTree.ParseError) as error:
        raise PitBlockedError(f"PIT XML is missing or truncated: {path}") from error
    # In PIT 1.24.0, partial is XMLReportListener.partialCoverage, not completion.
    # Command/summary/status/identity checks below establish report completeness.
    if root.tag != "mutations" or root.get("partial") not in {"false", "true"}:
        raise PitBlockedError("PIT XML requires a known native partial-coverage flag")
    records = []
    keys: set[str] = set()
    for element in root:
        if element.tag != "mutation":
            raise PitBlockedError(f"unexpected PIT report element: {element.tag}")
        children = list(element)
        if len({child.tag for child in children}) != len(children):
            raise PitBlockedError("duplicate PIT mutation field")

        def text(name: str) -> str:
            value = element.findtext(name)
            if value is None or not value.strip():
                raise PitBlockedError(f"PIT mutation missing field: {name}")
            return value.strip()

        def integer(value: str | None, label: str, minimum: int = 0) -> int:
            if value is None or not value.isdecimal() or int(value) < minimum:
                raise PitBlockedError(f"PIT mutation invalid integer: {label}")
            return int(value)

        def numbers(name: str, child_name: str) -> tuple[int, ...]:
            parent = element.find(name)
            if parent is None or not len(parent) or any(child.tag != child_name for child in parent):
                raise PitBlockedError(f"PIT mutation missing structural location: {name}")
            return tuple(integer(child.text, child_name) for child in parent)

        name, operator = text("mutatedClass"), text("mutator")
        if name not in allowed:
            raise PitBlockedError(f"PIT class outside selected map: {name}")
        if Path(by_class[name]).name != text("sourceFile"):
            raise PitBlockedError("PIT SourceFile conflicts with the verified mapping")
        if operator not in native_operators:
            raise PitBlockedError(f"PIT mutator outside selected profile: {operator}")
        status = element.get("status")
        if status not in _STATUSES or (not dry_run and status in {"STARTED", "NOT_STARTED"}):
            raise PitBlockedError(f"PIT unknown or unfinished native status: {status}")
        record = PitMutation(
            by_class[name], name, text("mutatedMethod"), text("methodDescription"),
            integer(text("lineNumber"), "lineNumber", 1), operator,
            numbers("indexes", "index"), numbers("blocks", "block"), status,
            integer(element.get("numberOfTestsRun"), "numberOfTestsRun"), text("description"),
        )
        if record.native_mutant_key in keys:
            raise PitBlockedError("duplicate PIT native mutant identity")
        keys.add(record.native_mutant_key)
        records.append(record)
    if not records:
        raise PitBlockedError("PIT report has no mutation opportunities")
    return tuple(sorted(records, key=lambda record: (
        record.source_path, record.line_number, record.operator_native, record.native_mutant_key,
    )))
