"""coverage.py adapter of the coverage track (plan, Sections 6.1 and 6.2; proposal, 4.3 and 5.1).

The native entity is the source file itself, so the mapping is one to one and the filter is the
list of files of the window. The denominator is the native analysis of each file, never a count
read from a name: the report states which statements exist, which ran and which the frozen
configuration excluded, and the adapter checks that its own summary agrees with those lists.

Two behaviours of the pinned version shape everything here and were measured on the fixture:
a run restricted with `--include` leaves out a file the suite never imports, and a run given
`--source` ignores `--include` altogether, so the two are never combined.
"""

from __future__ import annotations

import json
import re
from collections.abc import Collection, Mapping, Sequence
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
    probe_target,
    reconcile,
    suite_summary,
)

TOOL = "coverage.py"
NATIVE_ENTITY_TYPE = "python-module"
REPORT_FILE = "coverage.json"
MEASURED_FILE = "measured.txt"
SUITE_FOLDER = "junit/"
REPORT_FORMAT = 3
# Verified with 7.16.1 on the Python fixture: a file the suite never imports is absent from a
# report restricted with --include, and present when the run is given --source.
REPORT_OMITS_UNEXECUTED = True
# coverage.py reads its scope as fnmatch patterns, and the driver joins the entries with commas.
FORBIDDEN_IN_PATH = re.compile(r"[*?\[\],]")
MEASURED_HEADER = re.compile(r"(\d+) files?:")
MEASURED_ROW = re.compile(r"(?P<path>.+): (?P<lines>\d+) lines?")


@dataclass(frozen=True)
class NativeFile:
    """One file of the JSON report, with the lines its analysis found."""

    path: str
    executed: frozenset[int]
    missing: frozenset[int]
    excluded: frozenset[int]
    covered_branches: int
    missing_branches: int

    @property
    def statements(self) -> frozenset[int]:
        """The executable statements: what ran plus what did not, never what was excluded."""
        return self.executed | self.missing


@dataclass(frozen=True)
class CoverageReport:
    version: str
    files: tuple[NativeFile, ...]

    @property
    def by_path(self) -> dict[str, NativeFile]:
        return {file.path: file for file in self.files}


@dataclass(frozen=True)
class ModuleMap:
    """Every production file the baseline analysed; each one is its own native entity."""

    analysed_paths: tuple[str, ...]
    production_paths: frozenset[str]


@dataclass(frozen=True)
class WindowMapping:
    """The files of a window, which are also the entities of the filter."""

    entities: tuple[str, ...]

    @property
    def paths(self) -> tuple[str, ...]:
        return self.entities

    @property
    def filter_text(self) -> str:
        """The filter file: one repository path per line, sorted, with LF."""
        return "".join(f"{path}\n" for path in self.entities)


def parse_report(data: bytes) -> CoverageReport:
    """Read a JSON report of coverage.py, checking the structure the adapter relies on."""
    try:
        document = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise CoverageError("malformed-report", f"invalid JSON report: {error}") from error
    if not isinstance(document, dict) or "meta" not in document or "files" not in document:
        raise CoverageError("malformed-report", "not a JSON report of coverage.py")
    meta = document["meta"]
    if meta.get("format") != REPORT_FORMAT:
        raise CoverageError("malformed-report", f"report format {meta.get('format')!r}")
    if meta.get("branch_coverage") is not True:
        raise CoverageError("malformed-report", "the run did not measure branches")
    files = [_read_file(path, entry) for path, entry in sorted(document["files"].items())]
    return CoverageReport(version=str(meta.get("version", "")), files=tuple(files))


def parse_measured(text: str) -> frozenset[str]:
    """The files the collection reached, from `coverage debug data`."""
    lines = [line.strip() for line in text.splitlines()]
    headers = [index for index, line in enumerate(lines) if MEASURED_HEADER.fullmatch(line)]
    if not headers:
        raise CoverageError("malformed-report", "not a listing of measured files")
    start = headers[0]
    declared = int(MEASURED_HEADER.fullmatch(lines[start])[1])
    measured = set()
    for line in lines[start + 1:]:
        if not line:
            continue
        match = MEASURED_ROW.fullmatch(line)
        if match is None:
            raise CoverageError("malformed-report", f"unexpected measured file: {line!r}")
        measured.add(match["path"])
    if len(measured) != declared:
        reason = f"the listing declares {declared} files and has {len(measured)}"
        raise CoverageError("malformed-report", reason)
    return frozenset(measured)


def map_modules(
    report: CoverageReport, *, production_paths: Collection[str]
) -> ModuleMap:
    """Every file the baseline analysed; a production file it did not analyse is a problem."""
    analysed = tuple(file.path for file in report.files)
    missing = sorted(set(production_paths) - set(analysed))
    if missing:
        reason = f"the baseline did not analyse {missing[:3]}"
        raise CoverageError("untraceable-file", reason)
    return ModuleMap(analysed_paths=analysed, production_paths=frozenset(production_paths))


def observed_lines(report: CoverageReport) -> dict[str, FileLines]:
    """The lines of each file of the report, as its own analysis states them."""
    return {
        file.path: FileLines(
            eligible=file.statements,
            covered=file.executed,
            missed_branches=file.missing_branches,
            covered_branches=file.covered_branches,
        )
        for file in report.files
    }


def baseline_inventory(
    report: CoverageReport,
    module_map: ModuleMap,
    *,
    unit_id: str,
    anchor_sha: str,
    tool_version: str,
    raw_artifact_path: str,
) -> dict[str, Any]:
    """The coverage-inventory document: the statements and the frozen exclusions of each file."""
    files = []
    for path in sorted(module_map.production_paths):
        file = report.by_path[path]
        files.append(
            {
                "source_path": path,
                "eligible_line_numbers": sorted(file.statements),
                "covered_line_numbers": sorted(file.executed),
                "excluded_line_numbers": sorted(file.excluded),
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


def map_window(module_map: ModuleMap, window_paths: Collection[str]) -> WindowMapping:
    """The entities of a window: its own files, which the filter names one per line."""
    entities = []
    for path in sorted(window_paths):
        if path not in module_map.production_paths:
            raise CoverageError("unmapped-file", f"{path} is not a production file")
        if FORBIDDEN_IN_PATH.search(path):
            raise CoverageError("unsupported-file-name", f"{path!r} cannot be a filter entry")
        entities.append(path)
    if not entities:
        raise CoverageError("empty-filter", "the window has no file to measure")
    return WindowMapping(entities=tuple(entities))


def check_filter(data: bytes, mapping: WindowMapping) -> None:
    """The registered filter must be exactly the one the mapping materialized."""
    if data != mapping.filter_text.encode("utf-8"):
        raise CoverageError("filter-mismatch", "the filter file differs from the mapping")


def normalize_run(
    report: CoverageReport,
    measured: Collection[str],
    mapping: WindowMapping,
    inventory: Mapping[str, Any],
) -> list[FileCoverage]:
    """Coverage of the files of a window, after proving that the filter held (Section 6.5)."""
    outside = sorted(set(measured) - set(mapping.paths))
    if outside:
        reason = f"files outside the filter were measured: {outside[:3]}"
        raise CoverageError("filter-not-applied", reason)
    # A file of the report outside the window is refused by the reconciliation, which compares
    # the same paths: here the entity of the tool is the file itself.
    _check_exclusions(report, inventory)
    return reconcile(
        mapping.paths, inventory, observed_lines(report),
        omits_unexecuted=REPORT_OMITS_UNEXECUTED,
    )


def mapping_rows(
    context: ConditionContext, mapping: WindowMapping, filter_config_path: str
) -> list[dict[str, Any]]:
    """Rows of the tool-scope-mappings contract (plan, Section 7.4).

    Every file of the window is applicable and maps to itself: coverage.py measures files, so
    there is no file of the language that has no entity.
    """
    common = {
        "condition_id": context.condition_id,
        "unit_id": context.unit_id,
        "language": context.language,
        "track": "coverage",
        "tool": context.tool,
        "tool_version": context.tool_version,
        "window": context.window,
    }
    return [
        {
            **common,
            "source_path": path,
            "track_scope_status": "applicable",
            "native_entity_type": NATIVE_ENTITY_TYPE,
            "native_entity": path,
            "mapping_relationship": "direct",
            "mapping_status": "mapped",
            "mapping_reason": None,
            "provenance": None,
            "filter_config_path": filter_config_path,
        }
        for path in mapping.entities
    ]


def read_evidence(raw: Path, expected: Sequence[str]) -> NativeEvidence:
    """Parse the outputs the attempt declared: report, measured files and test reports."""
    declared = set(expected)
    missing = [name for name in (REPORT_FILE, MEASURED_FILE) if name not in declared]
    suites = sorted(name for name in declared if name.startswith(SUITE_FOLDER))
    if missing or not suites:
        reason = f"the attempt does not declare {missing or [f'{SUITE_FOLDER}*.xml']}"
        raise CoverageError("missing-output", reason)
    return NativeEvidence(
        report=parse_report((raw / REPORT_FILE).read_bytes()),
        entities=parse_measured((raw / MEASURED_FILE).read_text(encoding="utf-8")),
        suite=suite_summary((raw / name).read_bytes() for name in suites),
    )


def qualify(
    evidence: NativeEvidence, unit: CoverageUnit, *, tool_version: str, raw_artifact_path: str
) -> Baseline:
    """`qualify` of Section 6.1: check the pinned version and build the inventory."""
    check_tool_version(evidence.report.version, tool_version)
    module_map = map_modules(evidence.report, production_paths=unit.scopes.windows["full"])
    inventory = baseline_inventory(
        evidence.report,
        module_map,
        unit_id=unit.unit_id,
        anchor_sha=unit.anchor_sha,
        tool_version=tool_version,
        raw_artifact_path=raw_artifact_path,
    )
    return Baseline(inventory=inventory, entity_map=module_map)


def baseline_scope(unit: CoverageUnit) -> str:
    """The production roots the baseline measures, one per line.

    Without them coverage.py only reports the files the suite imported, and the inventory would
    silently lose every file the suite never reaches.
    """
    return "".join(f"{root}\n" for root in unit.roots.production)


def normalize(
    evidence: NativeEvidence,
    mapping: WindowMapping,
    inventory: Mapping[str, Any],
    unit: CoverageUnit,
) -> list[FileCoverage]:
    """`normalize` of Section 6.1; the paths of coverage.py are already repository paths."""
    return normalize_run(evidence.report, evidence.entities, mapping, inventory)


def check_tool_version(printed: str, tool_version: str) -> None:
    """The report states the version that produced it, which must be the pinned one."""
    if printed != tool_version:
        raise CoverageError("unexpected-version", f"coverage.py reports {printed!r}")


def _check_exclusions(report: CoverageReport, inventory: Mapping[str, Any]) -> None:
    """The frozen configuration must exclude in the run exactly what it excluded in the baseline."""
    excluded = {
        file["source_path"]: frozenset(file["excluded_line_numbers"])
        for file in inventory["files"]
    }
    for file in report.files:
        if file.path in excluded and file.excluded != excluded[file.path]:
            reason = (
                f"{file.path} excludes {sorted(file.excluded)} and the baseline excluded "
                f"{sorted(excluded[file.path])}"
            )
            raise CoverageError("exclusions-changed", reason)


def _read_file(path: str, entry: Mapping[str, Any]) -> NativeFile:
    """One file of the report, with its summary checked against the lists it summarizes."""
    executed = _line_numbers(path, entry, "executed_lines")
    missing = _line_numbers(path, entry, "missing_lines")
    excluded = _line_numbers(path, entry, "excluded_lines")
    if executed & missing:
        raise CoverageError("inconsistent-lines", f"{path} has lines both executed and missing")
    if (executed | missing) & excluded:
        reason = f"{path} has an excluded line that is also a statement"
        raise CoverageError("inconsistent-lines", reason)
    summary = entry.get("summary")
    if not isinstance(summary, dict):
        raise CoverageError("malformed-report", f"{path} has no summary")
    executed_branches = _arcs(path, entry, "executed_branches")
    missing_branches = len(_arcs(path, entry, "missing_branches"))
    counted = {
        "covered_lines": len(executed),
        "missing_lines": len(missing),
        "excluded_lines": len(excluded),
        "num_statements": len(executed | missing),
        "missing_branches": missing_branches,
    }
    for name, value in counted.items():
        if summary.get(name) != value:
            reason = f"{path} summarizes {name} as {summary.get(name)!r} and its lists give {value}"
            raise CoverageError("malformed-report", reason)
    # coverage.py counts a branch as covered unless it is missing, so an arc from a line marked
    # "no branch" is covered without being executed: the executed arcs fit inside the covered ones.
    covered_branches = summary.get("covered_branches")
    num_branches = summary.get("num_branches")
    if (
        not isinstance(covered_branches, int) or not isinstance(num_branches, int)
        or covered_branches + missing_branches != num_branches
        or covered_branches < len(executed_branches)
    ):
        reason = (
            f"{path} summarizes {covered_branches!r} covered of {num_branches!r} branches with "
            f"{missing_branches} missing, and its lists give {len(executed_branches)} executed"
        )
        raise CoverageError("malformed-report", reason)
    return NativeFile(
        path=path,
        executed=executed,
        missing=missing,
        excluded=excluded,
        covered_branches=covered_branches,
        missing_branches=missing_branches,
    )


def _line_numbers(path: str, entry: Mapping[str, Any], name: str) -> frozenset[int]:
    values = entry.get(name)
    if not isinstance(values, list) or any(
        not isinstance(value, int) or isinstance(value, bool) or value < 1 for value in values
    ):
        raise CoverageError("malformed-report", f"{path} has an invalid {name}")
    if len(set(values)) != len(values):
        raise CoverageError("malformed-report", f"{path} repeats a line in {name}")
    return frozenset(values)


def _arcs(path: str, entry: Mapping[str, Any], name: str) -> list[tuple[int, int]]:
    values = entry.get(name)
    if not isinstance(values, list) or any(
        not isinstance(arc, list) or len(arc) != 2 for arc in values
    ):
        raise CoverageError("malformed-report", f"{path} has an invalid {name}")
    return [(arc[0], arc[1]) for arc in values]


ADAPTER = CoverageAdapter(
    tool=TOOL,
    native_report=REPORT_FILE,
    read_evidence=read_evidence,
    qualify=qualify,
    baseline_scope=baseline_scope,
    probe_target=probe_target,
    map_window=map_window,
    check_filter=check_filter,
    mapping_rows=mapping_rows,
    normalize=normalize,
)
