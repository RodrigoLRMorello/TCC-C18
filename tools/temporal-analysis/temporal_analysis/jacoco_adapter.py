"""JaCoCo adapter of the coverage track (plan, Sections 6.1, 6.2 and 6.5; proposal, 4.3 and 5.1).

The native entity is the JVM class. The baseline report traces every class to one source file;
the filter of a window lists the classes of its files; a run is normalized only after its report
and its execution data prove that nothing outside the filter was instrumented or reported.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ElementTree
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from temporal_analysis.coverage_results import (
    Baseline,
    ConditionContext,
    CoverageAdapter,
    CoverageError,
    CoverageUnit,
    FileCoverage,
    FileLines,
    NativeEvidence,
    reconcile,
    suite_summary,
)
from temporal_analysis.temporal_scopes import TemporalScopes

TOOL = "jacoco"
NATIVE_ENTITY_TYPE = "jvm-class"
REPORT_FILE = "jacoco.xml"
EXECINFO_FILE = "execinfo.txt"
SUITE_FOLDER = "junit/"
REPORT_DOCTYPE = '<!DOCTYPE report PUBLIC "-//JACOCO//DTD Report 1.1//EN"'
COUNTER_TYPES = frozenset({"INSTRUCTION", "BRANCH", "LINE", "COMPLEXITY", "METHOD", "CLASS"})
# Verified on 0.8.15 with the Java fixture: a class given to the report is always listed, even
# when never executed (with every line missed) or without code (as an empty element).
REPORT_OMITS_UNEXECUTED = False
EXECINFO_HEADER = "CLASS ID"
EXECINFO_ROW = re.compile(r"([0-9a-f]{16})\s+(\d+) of\s+(\d+)\s+(\S+)")
# A JVM binary name: Java identifiers separated by dots, nested classes after '$'.
BINARY_NAME = re.compile(r"[^\s.:*?/\\]+(?:\.[^\s.:*?/\\]+)*")
NO_CLASS_REASON = "the file compiles to no class"


@dataclass(frozen=True)
class NativeLine:
    """One <line> of a <sourcefile>: instructions and branches, missed and covered."""

    number: int
    missed_instructions: int
    covered_instructions: int
    missed_branches: int
    covered_branches: int


@dataclass(frozen=True)
class NativeSourceFile:
    package: str
    name: str
    lines: tuple[NativeLine, ...]
    counters: Mapping[str, tuple[int, int]]


@dataclass(frozen=True)
class NativeClass:
    name: str
    package: str
    source_file_name: str | None

    @property
    def binary_name(self) -> str:
        return self.name.replace("/", ".")


@dataclass(frozen=True)
class JacocoReport:
    classes: tuple[NativeClass, ...]
    source_files: tuple[NativeSourceFile, ...]


@dataclass(frozen=True)
class ClassMap:
    """Every class of the baseline report, traced to exactly one file of the repository."""

    path_by_class: Mapping[str, str]
    classes_by_path: Mapping[str, tuple[str, ...]]
    production_paths: frozenset[str]


@dataclass(frozen=True)
class WindowMapping:
    """The classes of each file of a window, and the files that compile to no class."""

    entities: Mapping[str, tuple[str, ...]]
    not_applicable: tuple[str, ...]

    @property
    def paths(self) -> tuple[str, ...]:
        return tuple(sorted([*self.entities, *self.not_applicable]))

    @property
    def classes(self) -> tuple[str, ...]:
        return tuple(sorted(name for names in self.entities.values() for name in names))

    @property
    def filter_text(self) -> str:
        """The filter file: one binary class name per line, sorted, with LF."""
        return "".join(f"{name}\n" for name in self.classes)


def parse_report(data: bytes) -> JacocoReport:
    """Read a JaCoCo XML report, checking the structure the adapter relies on."""
    if REPORT_DOCTYPE.encode() not in data[:500]:
        raise CoverageError("malformed-report", "not a JaCoCo 1.1 XML report")
    try:
        root = ElementTree.fromstring(data)
    except ElementTree.ParseError as error:
        raise CoverageError("malformed-report", f"invalid XML: {error}") from error
    if root.tag != "report":
        raise CoverageError("malformed-report", f"the root element is {root.tag!r}")
    classes: list[NativeClass] = []
    source_files: list[NativeSourceFile] = []
    for child in root:
        if child.tag == "package":
            _read_package(child, classes, source_files)
        elif child.tag == "counter":
            _read_counter(child)
        elif child.tag != "sessioninfo":
            # Groups come from multi-module reports, which this adapter does not produce.
            raise CoverageError("malformed-report", f"unexpected element <{child.tag}>")
    names = [cls.name for cls in classes]
    if len(set(names)) != len(names):
        raise CoverageError("malformed-report", "a class appears twice in the report")
    return JacocoReport(tuple(classes), tuple(source_files))


def parse_execinfo(text: str) -> frozenset[str]:
    """Binary names of the classes with execution data, from `jacococli execinfo`."""
    lines = text.splitlines()
    if not any(line.startswith(EXECINFO_HEADER) for line in lines):
        raise CoverageError("malformed-report", "not an execinfo listing")
    names = set()
    for line in lines:
        match = EXECINFO_ROW.fullmatch(line.strip())
        if match is not None:
            names.add(match[4].replace("/", "."))
    return frozenset(names)


def resolve_path(
    package: str, file_name: str, roots: Sequence[str], known_paths: Collection[str]
) -> str:
    """The one repository file a package and source file name can come from."""
    relative = f"{package}/{file_name}" if package else file_name
    candidates = [f"{root}/{relative}" for root in roots if f"{root}/{relative}" in known_paths]
    if not candidates:
        raise CoverageError("untraceable-class", f"{relative} is not a file of the repository")
    if len(candidates) > 1:
        raise CoverageError("ambiguous-class", f"{relative} exists under {candidates}")
    return candidates[0]


def map_classes(
    report: JacocoReport,
    *,
    roots: Sequence[str],
    known_paths: Collection[str],
    production_paths: Collection[str],
) -> ClassMap:
    """Trace every class of the baseline report to its source file (proposal, Section 4.3)."""
    path_by_class = {}
    for cls in report.classes:
        if cls.source_file_name is None:
            reason = f"{cls.binary_name} has no source file; compile with debug information"
            raise CoverageError("untraceable-class", reason)
        path = resolve_path(cls.package, cls.source_file_name, roots, known_paths)
        path_by_class[cls.binary_name] = path
    production = frozenset(production_paths)
    grouped: dict[str, list[str]] = {}
    for name, path in path_by_class.items():
        if path in production:
            grouped.setdefault(path, []).append(name)
    return ClassMap(
        path_by_class=dict(sorted(path_by_class.items())),
        classes_by_path={path: tuple(sorted(names)) for path, names in sorted(grouped.items())},
        production_paths=production,
    )


def observed_lines(
    report: JacocoReport, *, roots: Sequence[str], known_paths: Collection[str]
) -> dict[str, FileLines]:
    """The lines of each source file, counted once per file (proposal, Section 5.1).

    A line shared by an outer and an inner class appears once in the source file; the class
    counters would count it twice, so they are never added.
    """
    observed = {}
    for source in report.source_files:
        path = resolve_path(source.package, source.name, roots, known_paths)
        if path in observed:
            raise CoverageError("malformed-report", f"{path} appears twice in the report")
        eligible = frozenset(
            line.number for line in source.lines
            if line.missed_instructions + line.covered_instructions > 0
        )
        # JaCoCo counts a line as covered when one of its instructions ran, even partly.
        covered = frozenset(line.number for line in source.lines if line.covered_instructions)
        _check_counter(source, "LINE", len(eligible) - len(covered), len(covered))
        missed_branches = sum(line.missed_branches for line in source.lines)
        covered_branches = sum(line.covered_branches for line in source.lines)
        _check_counter(source, "BRANCH", missed_branches, covered_branches)
        observed[path] = FileLines(eligible, covered, missed_branches, covered_branches)
    return observed


def baseline_inventory(
    report: JacocoReport,
    class_map: ClassMap,
    *,
    roots: Sequence[str],
    known_paths: Collection[str],
    unit_id: str,
    anchor_sha: str,
    tool_version: str,
    raw_artifact_path: str,
) -> dict[str, Any]:
    """The coverage-inventory document of the baseline: every production file and its lines."""
    observed = observed_lines(report, roots=roots, known_paths=known_paths)
    files = []
    for path in sorted(class_map.production_paths):
        lines = observed.get(path)
        if lines is None and class_map.classes_by_path.get(path):
            reason = f"{path} has classes but no source file element"
            raise CoverageError("malformed-report", reason)
        files.append(
            {
                "source_path": path,
                "eligible_line_numbers": sorted(lines.eligible) if lines else [],
                "covered_line_numbers": sorted(lines.covered) if lines else [],
                "excluded_line_numbers": [],
            }
        )
    return {
        "unit_id": unit_id,
        "anchor_sha": anchor_sha,
        "tool": TOOL,
        "tool_version": tool_version,
        "raw_artifact_path": raw_artifact_path,
        "files": files,
    }


def map_window(class_map: ClassMap, window_paths: Iterable[str]) -> WindowMapping:
    """The classes of each file of a window; the filter never reaches another file."""
    entities, not_applicable = {}, []
    for path in sorted(window_paths):
        if path not in class_map.production_paths:
            raise CoverageError("unmapped-file", f"{path} is not a production file")
        classes = class_map.classes_by_path.get(path, ())
        for name in classes:
            # The JVM allows ':', '*' and '?' in class names; the agent reads them as patterns.
            if not BINARY_NAME.fullmatch(name):
                reason = f"{name!r} cannot be a filter entry"
                raise CoverageError("unsupported-class-name", reason)
        if classes:
            entities[path] = classes
        else:
            not_applicable.append(path)
    if not entities:
        raise CoverageError("empty-filter", "no file of the window compiles to a class")
    return WindowMapping(entities, tuple(not_applicable))


def check_filter(data: bytes, mapping: WindowMapping) -> None:
    """The registered filter must be exactly the one the mapping materialized."""
    if data != mapping.filter_text.encode("utf-8"):
        raise CoverageError("filter-mismatch", "the filter file differs from the mapping")


def normalize_run(
    report: JacocoReport,
    executed_classes: Collection[str],
    mapping: WindowMapping,
    inventory: Mapping[str, Any],
    *,
    roots: Sequence[str],
    known_paths: Collection[str],
) -> list[FileCoverage]:
    """Coverage of the files of a window, after proving that the filter held (Section 6.5)."""
    allowed = set(mapping.classes)
    instrumented = sorted(set(executed_classes) - allowed)
    if instrumented:
        reason = f"classes outside the filter were instrumented: {instrumented[:3]}"
        raise CoverageError("filter-not-applied", reason)
    reported = {cls.binary_name for cls in report.classes}
    outside = sorted(reported - allowed)
    if outside:
        reason = f"the report has classes outside the filter: {outside[:3]}"
        raise CoverageError("unexpected-entity", reason)
    absent = sorted(allowed - reported)
    if absent:
        reason = f"classes of the filter are not reported: {absent[:3]}"
        raise CoverageError("missing-entity", reason)
    observed = observed_lines(report, roots=roots, known_paths=known_paths)
    return reconcile(
        mapping.paths, inventory, observed, omits_unexecuted=REPORT_OMITS_UNEXECUTED
    )


def probe_target(scopes: TemporalScopes, inventory: Mapping[str, Any]) -> str:
    """The smallest covered file of the 3-month window (plan, Section 6.5)."""
    covered = {
        file["source_path"] for file in inventory["files"] if file["covered_line_numbers"]
    }
    candidates = [file for path, file in scopes.windows["3"].items() if path in covered]
    if not candidates:
        raise CoverageError("no-probe-target", "no file of the 3-month window is covered")
    return min(candidates, key=lambda file: (file.loc, file.path)).path


def mapping_rows(
    context: ConditionContext, mapping: WindowMapping, filter_config_path: str
) -> list[dict[str, Any]]:
    """Rows of the tool-scope-mappings contract (plan, Section 7.4)."""
    common = {
        "condition_id": context.condition_id,
        "unit_id": context.unit_id,
        "language": context.language,
        "track": "coverage",
        "tool": context.tool,
        "tool_version": context.tool_version,
        "window": context.window,
    }
    rows = []
    for path, classes in mapping.entities.items():
        for name in classes:
            rows.append(
                {
                    **common,
                    "source_path": path,
                    "track_scope_status": "applicable",
                    "native_entity_type": NATIVE_ENTITY_TYPE,
                    "native_entity": name,
                    "mapping_relationship": "direct",
                    "mapping_status": "mapped",
                    "mapping_reason": None,
                    "provenance": None,
                    "filter_config_path": filter_config_path,
                }
            )
    for path in mapping.not_applicable:
        rows.append(
            {
                **common,
                "source_path": path,
                "track_scope_status": "not-applicable",
                "native_entity_type": None,
                "native_entity": None,
                "mapping_relationship": None,
                "mapping_status": "not-applicable",
                "mapping_reason": NO_CLASS_REASON,
                "provenance": None,
                "filter_config_path": None,
            }
        )
    return rows


def read_evidence(raw: Path, expected: Sequence[str]) -> NativeEvidence:
    """Parse the outputs the attempt declared: report, execution data and test reports.

    Plan, Section 4.3: the normalizer reads only the expected paths of `attempt.json`, so a
    profile that does not declare them all has nothing to normalize.
    """
    declared = set(expected)
    missing = [name for name in (REPORT_FILE, EXECINFO_FILE) if name not in declared]
    suites = sorted(name for name in declared if name.startswith(SUITE_FOLDER))
    if missing or not suites:
        reason = f"the attempt does not declare {missing or [f'{SUITE_FOLDER}*.xml']}"
        raise CoverageError("missing-output", reason)
    return NativeEvidence(
        report=parse_report((raw / REPORT_FILE).read_bytes()),
        entities=parse_execinfo((raw / EXECINFO_FILE).read_text(encoding="utf-8")),
        suite=suite_summary((raw / name).read_bytes() for name in suites),
    )


def qualify(
    evidence: NativeEvidence, unit: CoverageUnit, *, tool_version: str, raw_artifact_path: str
) -> Baseline:
    """`qualify` of Section 6.1: trace every class of the baseline and build the inventory."""
    class_map = map_classes(
        evidence.report,
        roots=unit.roots.production,
        known_paths=unit.known_paths,
        production_paths=unit.scopes.windows["full"],
    )
    inventory = baseline_inventory(
        evidence.report,
        class_map,
        roots=unit.roots.production,
        known_paths=unit.known_paths,
        unit_id=unit.unit_id,
        anchor_sha=unit.anchor_sha,
        tool_version=tool_version,
        raw_artifact_path=raw_artifact_path,
    )
    return Baseline(inventory=inventory, entity_map=class_map)


def normalize(
    evidence: NativeEvidence,
    mapping: WindowMapping,
    inventory: Mapping[str, Any],
    unit: CoverageUnit,
) -> list[FileCoverage]:
    """`normalize` of Section 6.1, with the roots and the files of the anchor of the unit."""
    return normalize_run(
        evidence.report,
        evidence.entities,
        mapping,
        inventory,
        roots=unit.roots.production,
        known_paths=unit.known_paths,
    )


def check_tool_version(output: str, tool_version: str) -> None:
    """`jacococli version` prints the version followed by a build qualifier."""
    printed = output.strip()
    if printed != tool_version and not printed.startswith(f"{tool_version}."):
        raise CoverageError("unexpected-version", f"JaCoCo reports {printed!r}")


def _read_package(
    element: ElementTree.Element,
    classes: list[NativeClass],
    source_files: list[NativeSourceFile],
) -> None:
    package = _attribute(element, "name")
    for child in element:
        if child.tag == "class":
            name = _attribute(child, "name")
            if package and not name.startswith(f"{package}/"):
                raise CoverageError("malformed-report", f"{name} is outside package {package}")
            _read_members(child)
            classes.append(NativeClass(name, package, child.get("sourcefilename")))
        elif child.tag == "sourcefile":
            source_files.append(_read_source_file(child, package))
        elif child.tag == "counter":
            _read_counter(child)
        else:
            raise CoverageError("malformed-report", f"unexpected element <{child.tag}>")


def _read_members(element: ElementTree.Element) -> None:
    """Methods and counters of a class; the adapter does not use them, but checks them."""
    for child in element:
        if child.tag == "method" and element.tag == "class":
            _attribute(child, "name")
            _attribute(child, "desc")
            _read_members(child)
        elif child.tag == "counter":
            _read_counter(child)
        else:
            raise CoverageError("malformed-report", f"unexpected element <{child.tag}>")


def _read_source_file(element: ElementTree.Element, package: str) -> NativeSourceFile:
    lines, counters, numbers = [], {}, set()
    for child in element:
        if child.tag == "line":
            number = _number(child, "nr", minimum=1)
            if number in numbers:
                raise CoverageError("malformed-report", f"line {number} appears twice")
            numbers.add(number)
            lines.append(
                NativeLine(
                    number,
                    _number(child, "mi"),
                    _number(child, "ci"),
                    _number(child, "mb"),
                    _number(child, "cb"),
                )
            )
        elif child.tag == "counter":
            kind, missed, covered = _read_counter(child)
            counters[kind] = (missed, covered)
        else:
            raise CoverageError("malformed-report", f"unexpected element <{child.tag}>")
    return NativeSourceFile(package, _attribute(element, "name"), tuple(lines), counters)


def _read_counter(element: ElementTree.Element) -> tuple[str, int, int]:
    kind = _attribute(element, "type")
    if kind not in COUNTER_TYPES:
        raise CoverageError("malformed-report", f"unknown counter {kind!r}")
    return kind, _number(element, "missed"), _number(element, "covered")


def _check_counter(source: NativeSourceFile, kind: str, missed: int, covered: int) -> None:
    # A file without code has no counters at all; a file with code must agree with its lines.
    expected = source.counters.get(kind, (0, 0))
    if expected != (missed, covered):
        reason = (
            f"{source.package}/{source.name}: the {kind} counter says {expected} and the lines "
            f"say {(missed, covered)}"
        )
        raise CoverageError("inconsistent-counter", reason)


def _attribute(element: ElementTree.Element, name: str) -> str:
    value = element.get(name)
    if value is None:
        raise CoverageError("malformed-report", f"<{element.tag}> has no {name}")
    return value


def _number(element: ElementTree.Element, name: str, minimum: int = 0) -> int:
    text = element.get(name, "0")
    if not text.isdigit() or int(text) < minimum:
        raise CoverageError("malformed-report", f"<{element.tag}> has {name}={text!r}")
    return int(text)


ADAPTER = CoverageAdapter(
    tool=TOOL,
    native_report=REPORT_FILE,
    read_evidence=read_evidence,
    qualify=qualify,
    probe_target=probe_target,
    map_window=map_window,
    check_filter=check_filter,
    mapping_rows=mapping_rows,
    normalize=normalize,
)
