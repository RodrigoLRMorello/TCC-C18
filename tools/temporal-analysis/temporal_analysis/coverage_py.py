"""coverage.py source selection, line inventories, and JSON normalization.

The adapter consumes coverage.py's JSON report as the native authority for
executable, executed, missing, and excluded lines.  It deliberately does not
parse Python source code or derive executable lines from statement counters.
"""

from __future__ import annotations

import configparser
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from pathlib import Path

from temporal_analysis.artifacts import ArtifactStore
from temporal_analysis.contracts import validate_document
from temporal_analysis.csv_contracts import validate_csv_records
from temporal_analysis.jacoco import ValidatedZeroPolicy
from temporal_analysis.path_validation import is_relative_posix_path


COVERAGE_PY_VERSION = "7.13.4"
_COVERAGE_JSON_FORMAT = 3
_DECIMAL_QUANTUM = Decimal("0.000000000001")


class CoveragePyAdapterError(ValueError):
    """Raised when coverage.py evidence violates the pilot coverage contract."""


@dataclass(frozen=True)
class CoveragePyFilter:
    """The immutable native coverage.py collection/report configuration."""

    source_paths: tuple[str, ...]
    exclusion_patterns: tuple[str, ...]


@dataclass(frozen=True)
class CoveragePyCoverageContext:
    """Fixed condition fields needed to project a report into coverage CSV rows."""

    condition_id: str
    attempt_number: int
    unit_id: str
    anchor_sha: str
    window: str
    raw_artifact_path: str
    tool_version: str = COVERAGE_PY_VERSION


@dataclass(frozen=True)
class _SourceCoverage:
    source_path: str
    eligible_lines: tuple[int, ...]
    covered_lines: tuple[int, ...]
    excluded_lines: tuple[int, ...]


def coverage_py_command(timeout_seconds: int = 300) -> dict[str, object]:
    """Return the fixed argv recipe used by the Python coverage fixture profile.

    ``fixture_runner.py`` invokes coverage.py's native API, preserves the
    complete pytest suite, and writes its JSON report directly to the OCI
    output mount.  It is a fixture command, not a public pilot CLI command.
    """
    if not isinstance(timeout_seconds, int) or isinstance(timeout_seconds, bool) or timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be a positive integer")
    return {
        "argv": [
            "python",
            "fixture_runner.py",
            "--rcfile",
            "{filter}",
            "--output",
            "{output}",
        ],
        "cwd": "repo-root",
        "env": {},
        "timeout_seconds": timeout_seconds,
        "expected_exit_codes": [0],
        "expected_artifacts": ["raw/coverage.json", "raw/coverage-inventory.json"],
    }


def coverage_py_mapping_document(
    source_paths: Sequence[str],
    *,
    tool_version: str = COVERAGE_PY_VERSION,
) -> dict[str, object]:
    """Serialize the direct canonical-file mapping used by coverage.py."""
    _require_supported_version(tool_version)
    normalized = _normalized_paths(source_paths, "source_paths")
    return {
        "tool": "coverage.py",
        "tool_version": tool_version,
        "native_entity_type": "source-file",
        "mappings": [
            {
                "source_path": source_path,
                "native_entity": source_path,
                "mapping_relationship": "direct",
            }
            for source_path in normalized
        ],
    }


def write_coverage_py_mapping(
    artifacts: ArtifactStore,
    relative_path: str,
    source_paths: Sequence[str],
    *,
    tool_version: str = COVERAGE_PY_VERSION,
) -> Path:
    """Preserve the direct source mapping once without a mutable side file."""
    document = coverage_py_mapping_document(source_paths, tool_version=tool_version)
    content = (json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    return artifacts.write_immutable_bytes(relative_path, content)


def materialize_coverage_py_filter(
    artifacts: ArtifactStore,
    relative_path: str,
    source_paths: Sequence[str],
    exclusion_patterns: Sequence[str],
) -> Path:
    """Write the frozen coverage.py collection and exclusion configuration.

    ``[run] include`` filters collection itself.  The pytest command is left
    unchanged, so the complete repository test suite remains the executed
    suite for every temporal window.
    """
    sources = _normalized_paths(source_paths, "source_paths")
    exclusions = _normalized_exclusions(exclusion_patterns)
    lines = ["[run]", "relative_files = True", "include ="]
    lines.extend(f"    {source_path}" for source_path in sources)
    lines.extend(["", "[report]", "exclude_lines ="])
    lines.extend(f"    {pattern}" for pattern in exclusions)
    return artifacts.write_immutable_bytes(relative_path, ("\n".join(lines) + "\n").encode("utf-8"))


def read_coverage_py_filter(filter_path: Path) -> CoveragePyFilter:
    """Read and validate the exact coverage.py configuration used by a condition."""
    if not filter_path.is_file() or filter_path.is_symlink():
        raise CoveragePyAdapterError(f"coverage.py filter is not a regular file: {filter_path}")
    parser = configparser.ConfigParser(interpolation=None)
    try:
        with filter_path.open("r", encoding="utf-8") as stream:
            parser.read_file(stream)
    except (OSError, configparser.Error) as error:
        raise CoveragePyAdapterError(f"coverage.py filter is invalid: {filter_path}") from error
    if set(parser.sections()) != {"run", "report"}:
        raise CoveragePyAdapterError("coverage.py filter must contain only run and report sections")
    if set(parser["run"]) != {"relative_files", "include"}:
        raise CoveragePyAdapterError("coverage.py run filter has unexpected settings")
    if set(parser["report"]) != {"exclude_lines"}:
        raise CoveragePyAdapterError("coverage.py report filter has unexpected settings")
    if parser["run"].get("relative_files") != "True":
        raise CoveragePyAdapterError("coverage.py filter must enable relative_files")
    return CoveragePyFilter(
        source_paths=_normalized_paths(_multiline_values(parser["run"].get("include", "")), "filter sources"),
        exclusion_patterns=_normalized_exclusions(
            _multiline_values(parser["report"].get("exclude_lines", ""))
        ),
    )


def build_coverage_py_inventory(
    report_path: Path,
    source_paths: Sequence[str],
    *,
    unit_id: str,
    anchor_sha: str,
    raw_artifact_path: str,
    tool_version: str = COVERAGE_PY_VERSION,
) -> dict[str, object]:
    """Create an executable-line inventory from coverage.py native analysis JSON."""
    _require_supported_version(tool_version)
    normalized_sources = _normalized_paths(source_paths, "source_paths")
    coverage_by_source = _report_coverage(report_path, normalized_sources, tool_version=tool_version)
    missing = sorted(set(normalized_sources).difference(coverage_by_source))
    if missing:
        raise CoveragePyAdapterError(
            "coverage.py baseline report omits selected source files: " + ", ".join(missing)
        )
    document = {
        "unit_id": unit_id,
        "anchor_sha": anchor_sha,
        "tool": "coverage.py",
        "tool_version": tool_version,
        "raw_artifact_path": raw_artifact_path,
        "files": [
            {
                "source_path": source_path,
                "eligible_line_numbers": list(coverage_by_source[source_path].eligible_lines),
                "covered_line_numbers": list(coverage_by_source[source_path].covered_lines),
                "excluded_line_numbers": list(coverage_by_source[source_path].excluded_lines),
            }
            for source_path in normalized_sources
        ],
    }
    validate_document(document, "coverage-inventory")
    return document


def zero_executable_source_paths(
    report_path: Path,
    source_paths: Sequence[str],
    *,
    tool_version: str = COVERAGE_PY_VERSION,
) -> tuple[str, ...]:
    """Return sources proven by native coverage.py analysis to have no statements."""
    _require_supported_version(tool_version)
    normalized_sources = _normalized_paths(source_paths, "source_paths")
    coverage_by_source = _report_coverage(
        report_path,
        normalized_sources,
        tool_version=tool_version,
    )
    missing = sorted(set(normalized_sources).difference(coverage_by_source))
    if missing:
        raise CoveragePyAdapterError(
            "coverage.py analysis omits candidate source files: "
            + ", ".join(missing)
        )
    return tuple(
        source_path
        for source_path in normalized_sources
        if not coverage_by_source[source_path].eligible_lines
    )


def normalize_coverage_py_report(
    report_path: Path,
    source_paths: Sequence[str],
    inventory: Mapping[str, object],
    context: CoveragePyCoverageContext,
    *,
    validated_zero_policy: ValidatedZeroPolicy | None = None,
) -> tuple[dict[str, object], ...]:
    """Normalize a coverage.py JSON report into per-file coverage CSV rows."""
    _validate_context(context)
    _require_supported_version(context.tool_version)
    validate_document(inventory, "coverage-inventory")
    if inventory["tool"] != "coverage.py" or inventory["tool_version"] != context.tool_version:
        raise CoveragePyAdapterError("coverage inventory does not match the fixed coverage.py profile")
    if inventory["unit_id"] != context.unit_id or inventory["anchor_sha"] != context.anchor_sha:
        raise CoveragePyAdapterError("coverage inventory does not match the condition unit or anchor")

    selected_sources = _normalized_paths(source_paths, "source_paths")
    inventory_by_source = _inventory_by_source(inventory)
    if tuple(sorted(inventory_by_source)) != selected_sources:
        raise CoveragePyAdapterError("coverage.py mapping and coverage inventory have different source files")
    reported = _report_coverage(report_path, selected_sources, tool_version=context.tool_version)

    records: list[dict[str, object]] = []
    for source_path in selected_sources:
        expected = inventory_by_source[source_path]
        actual = reported.get(source_path)
        if actual is None:
            records.append(_omitted_source_record(context, source_path, expected, validated_zero_policy))
            continue
        if actual.eligible_lines != expected[0] or actual.excluded_lines != expected[2]:
            raise CoveragePyAdapterError(
                f"coverage.py executable-line inventory diverges for {source_path}"
            )
        records.append(_reported_source_record(context, actual))
    validate_csv_records("coverage-results", records)
    return tuple(records)


def _reported_source_record(
    context: CoveragePyCoverageContext,
    coverage: _SourceCoverage,
) -> dict[str, object]:
    eligible = len(coverage.eligible_lines)
    covered = len(coverage.covered_lines)
    return _coverage_record(
        context,
        coverage.source_path,
        "not-applicable" if eligible == 0 else "reported",
        eligible,
        covered,
        eligible - covered,
        None if eligible == 0 else _ratio(covered, eligible),
    )


def _omitted_source_record(
    context: CoveragePyCoverageContext,
    source_path: str,
    expected: tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]],
    policy: ValidatedZeroPolicy | None,
) -> dict[str, object]:
    eligible_lines = expected[0]
    if not eligible_lines:
        return _coverage_record(context, source_path, "not-applicable", 0, 0, 0, None)
    if policy is None or not policy.permits_omission:
        raise CoveragePyAdapterError(
            f"coverage.py omitted eligible source {source_path} without validated-zero evidence"
        )
    eligible = len(eligible_lines)
    return _coverage_record(
        context,
        source_path,
        "validated-zero",
        eligible,
        0,
        eligible,
        _ratio(0, eligible),
    )


def _coverage_record(
    context: CoveragePyCoverageContext,
    source_path: str,
    report_status: str,
    eligible_lines: int,
    covered_lines: int,
    missed_lines: int,
    line_coverage: Decimal | None,
) -> dict[str, object]:
    return {
        "condition_id": context.condition_id,
        "attempt_number": context.attempt_number,
        "unit_id": context.unit_id,
        "language": "python",
        "tool": "coverage.py",
        "tool_version": context.tool_version,
        "anchor_sha": context.anchor_sha,
        "window": context.window,
        "source_path": source_path,
        "report_status": report_status,
        "eligible_lines": eligible_lines,
        "covered_lines": covered_lines,
        "missed_lines": missed_lines,
        "line_coverage": line_coverage,
        "eligible_branches": None,
        "covered_branches": None,
        "missed_branches": None,
        "branch_coverage": None,
        "validation_status": "valid",
        "raw_artifact_path": context.raw_artifact_path,
    }


def _report_coverage(
    report_path: Path,
    source_paths: Sequence[str],
    *,
    tool_version: str,
) -> dict[str, _SourceCoverage]:
    document = _read_native_report(report_path, tool_version)
    files = document.get("files")
    if not isinstance(files, Mapping):
        raise CoveragePyAdapterError("coverage.py JSON report files must be an object")
    selected = set(source_paths)
    result: dict[str, _SourceCoverage] = {}
    for native_path, details in files.items():
        if not isinstance(native_path, str) or native_path not in selected:
            raise CoveragePyAdapterError(f"coverage.py report contains an unselected source: {native_path!r}")
        if not isinstance(details, Mapping):
            raise CoveragePyAdapterError(f"coverage.py report source is not an object: {native_path}")
        if native_path in result:
            raise CoveragePyAdapterError(f"coverage.py report repeats source file {native_path}")
        result[native_path] = _source_coverage(native_path, details)
    return result


def _read_native_report(report_path: Path, tool_version: str) -> Mapping[str, object]:
    if not report_path.is_file() or report_path.is_symlink():
        raise CoveragePyAdapterError(f"coverage.py JSON report is not a regular file: {report_path}")
    try:
        document = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise CoveragePyAdapterError(f"coverage.py JSON report is invalid: {report_path}") from error
    if not isinstance(document, Mapping):
        raise CoveragePyAdapterError("coverage.py JSON report must be an object")
    meta = document.get("meta")
    if not isinstance(meta, Mapping):
        raise CoveragePyAdapterError("coverage.py JSON report meta must be an object")
    if meta.get("version") != tool_version:
        raise CoveragePyAdapterError("coverage.py JSON report version does not match the fixed profile")
    if meta.get("format") != _COVERAGE_JSON_FORMAT:
        raise CoveragePyAdapterError("coverage.py JSON report has an unsupported format")
    if meta.get("branch_coverage") is not False:
        raise CoveragePyAdapterError("coverage.py JSON report must disable branch coverage for this profile")
    return document


def _source_coverage(source_path: str, details: Mapping[str, object]) -> _SourceCoverage:
    executed = _line_set(details.get("executed_lines"), source_path, "executed_lines")
    missing = _line_set(details.get("missing_lines"), source_path, "missing_lines")
    excluded = _line_set(details.get("excluded_lines"), source_path, "excluded_lines")
    if executed.intersection(missing):
        raise CoveragePyAdapterError(f"coverage.py report overlaps executed and missing lines in {source_path}")
    if excluded.intersection(executed.union(missing)):
        raise CoveragePyAdapterError(f"coverage.py report overlaps excluded and executable lines in {source_path}")
    eligible = executed.union(missing)
    return _SourceCoverage(
        source_path=source_path,
        eligible_lines=tuple(sorted(eligible)),
        covered_lines=tuple(sorted(executed)),
        excluded_lines=tuple(sorted(excluded)),
    )


def _line_set(value: object, source_path: str, field: str) -> set[int]:
    if not isinstance(value, list) or not all(
        isinstance(line, int) and not isinstance(line, bool) and line > 0 for line in value
    ):
        raise CoveragePyAdapterError(f"coverage.py {field} must be positive line numbers in {source_path}")
    result = set(value)
    if len(result) != len(value):
        raise CoveragePyAdapterError(f"coverage.py {field} repeats a line in {source_path}")
    return result


def _inventory_by_source(
    inventory: Mapping[str, object],
) -> dict[str, tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]]]:
    files = inventory["files"]
    if not isinstance(files, list):
        raise CoveragePyAdapterError("coverage inventory files must be an array")
    result: dict[str, tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]]] = {}
    for item in files:
        if not isinstance(item, Mapping):
            raise CoveragePyAdapterError("coverage inventory contains a non-object file")
        source_path = item.get("source_path")
        eligible = _ordered_inventory_lines(item.get("eligible_line_numbers"), "eligible")
        covered = _ordered_inventory_lines(item.get("covered_line_numbers"), "covered")
        excluded = _ordered_inventory_lines(item.get("excluded_line_numbers"), "excluded")
        if not isinstance(source_path, str) or not is_relative_posix_path(source_path):
            raise CoveragePyAdapterError("coverage inventory has an invalid source path")
        if not set(covered).issubset(eligible) or set(excluded).intersection(eligible):
            raise CoveragePyAdapterError(f"coverage inventory has inconsistent line sets for {source_path}")
        if source_path in result:
            raise CoveragePyAdapterError(f"coverage inventory repeats source path {source_path}")
        result[source_path] = (eligible, covered, excluded)
    return result


def _ordered_inventory_lines(value: object, label: str) -> tuple[int, ...]:
    if not isinstance(value, list) or not all(
        isinstance(line, int) and not isinstance(line, bool) and line > 0 for line in value
    ):
        raise CoveragePyAdapterError(f"coverage inventory has invalid {label} lines")
    result = tuple(value)
    if result != tuple(sorted(set(result))):
        raise CoveragePyAdapterError(f"coverage inventory {label} lines are not deterministic")
    return result


def _validate_context(context: CoveragePyCoverageContext) -> None:
    if not isinstance(context, CoveragePyCoverageContext):
        raise CoveragePyAdapterError("coverage.py normalization requires a coverage context")
    if not isinstance(context.attempt_number, int) or context.attempt_number <= 0:
        raise CoveragePyAdapterError("coverage.py context attempt number must be positive")
    for value in (context.condition_id, context.unit_id, context.anchor_sha, context.window, context.raw_artifact_path):
        if not isinstance(value, str) or not value:
            raise CoveragePyAdapterError("coverage.py context contains an empty field")
    if not is_relative_posix_path(context.raw_artifact_path):
        raise CoveragePyAdapterError("coverage.py context raw artifact path is unsafe")


def _normalized_paths(paths: Sequence[str], name: str) -> tuple[str, ...]:
    if isinstance(paths, (str, bytes)):
        raise CoveragePyAdapterError(f"{name} must be a sequence of repository paths")
    values = tuple(paths)
    if not values or not all(isinstance(path, str) and is_relative_posix_path(path) for path in values):
        raise CoveragePyAdapterError(f"{name} contains an unsafe repository path")
    if len(values) != len(set(values)):
        raise CoveragePyAdapterError(f"{name} must not contain duplicates")
    return tuple(sorted(values))


def _normalized_exclusions(patterns: Sequence[str]) -> tuple[str, ...]:
    if isinstance(patterns, (str, bytes)):
        raise CoveragePyAdapterError("exclusion patterns must be a sequence")
    values = tuple(patterns)
    if not values or not all(isinstance(pattern, str) and pattern.strip() == pattern and pattern for pattern in values):
        raise CoveragePyAdapterError("exclusion patterns must contain non-empty strings")
    if len(values) != len(set(values)):
        raise CoveragePyAdapterError("exclusion patterns must not contain duplicates")
    return tuple(sorted(values))


def _multiline_values(value: str) -> tuple[str, ...]:
    return tuple(line.strip() for line in value.splitlines() if line.strip())


def _require_supported_version(version: str) -> None:
    if version != COVERAGE_PY_VERSION:
        raise CoveragePyAdapterError(f"unsupported coverage.py version: {version!r}")


def _ratio(numerator: int, denominator: int) -> Decimal:
    with localcontext() as context:
        context.prec = 28
        return (Decimal(numerator) / Decimal(denominator)).quantize(
            _DECIMAL_QUANTUM,
            rounding=ROUND_HALF_EVEN,
        )
