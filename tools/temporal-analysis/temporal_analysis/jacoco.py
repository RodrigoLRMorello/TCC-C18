"""JaCoCo mapping, filter materialization, and XML coverage normalization.

The adapter deliberately keeps Maven/Docker orchestration at its boundaries.
It receives an already materialized filter through the common OCI executor and
normalizes only the recorded XML report; it never invokes Maven or the network
while parsing a report.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from pathlib import Path
from xml.etree import ElementTree

from temporal_analysis.artifacts import ArtifactStore
from temporal_analysis.contracts import validate_document
from temporal_analysis.csv_contracts import validate_csv_records
from temporal_analysis.path_validation import is_relative_posix_path


JACOCO_VERSION = "0.8.16"
_DECIMAL_QUANTUM = Decimal("0.000000000001")
_FILTER_PROFILE_ID = "temporal-analysis-jacoco-filter"


class JacocoAdapterError(ValueError):
    """Raised when JaCoCo evidence cannot meet the pilot coverage contract."""


@dataclass(frozen=True, order=True)
class JacocoClassMapping:
    """One unambiguous JaCoCo internal class name for a canonical source file."""

    source_path: str
    class_name: str


@dataclass(frozen=True)
class JacocoCoverageContext:
    """Fixed condition fields needed to project a report into coverage CSV rows."""

    condition_id: str
    attempt_number: int
    unit_id: str
    anchor_sha: str
    window: str
    raw_artifact_path: str
    tool_version: str = JACOCO_VERSION


@dataclass(frozen=True)
class ValidatedZeroPolicy:
    """Evidence required before an omitted eligible source may receive zeros."""

    command_completed: bool
    filter_verified: bool
    mapping_verified: bool
    report_structure_verified: bool
    tool_version_supports_omission: bool

    @property
    def permits_omission(self) -> bool:
        """Return whether all documented preconditions for validated zero hold."""
        return all(
            (
                self.command_completed,
                self.filter_verified,
                self.mapping_verified,
                self.report_structure_verified,
                self.tool_version_supports_omission,
            )
        )


@dataclass(frozen=True)
class _SourceCoverage:
    source_path: str
    eligible_lines: tuple[int, ...]
    covered_lines: tuple[int, ...]
    branches_provided: bool
    eligible_branches: int
    covered_branches: int


def jacoco_maven_command(timeout_seconds: int = 300) -> dict[str, object]:
    """Return the fixed argv recipe used by the Java JaCoCo fixture profile."""
    if not isinstance(timeout_seconds, int) or isinstance(timeout_seconds, bool) or timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be a positive integer")
    return {
        "argv": [
            "mvn",
            "--offline",
            "--batch-mode",
            "--settings",
            "{filter}",
            "-Dmaven.repo.local=/opt/temporal-analysis-m2",
            "test",
            "jacoco:report",
        ],
        "cwd": "repo-root",
        "env": {},
        "timeout_seconds": timeout_seconds,
        "expected_exit_codes": [0],
        "expected_artifacts": ["raw/jacoco.xml"],
    }


def map_jacoco_source_classes(
    report_path: Path,
    source_paths: Sequence[str],
    source_roots: Sequence[str],
) -> tuple[JacocoClassMapping, ...]:
    """Map baseline JaCoCo classes to canonical Java files without expansion."""
    normalized_sources = _normalized_source_paths(source_paths, source_roots)
    root = _parse_report(report_path)
    mapped: list[JacocoClassMapping] = []
    seen_classes: set[str] = set()

    for package in _children_named(root, "package"):
        package_name = _required_attribute(package, "name", "package")
        for class_element in _children_named(package, "class"):
            class_name = _required_attribute(class_element, "name", "class")
            _validate_class_name(class_name)
            if class_name in seen_classes:
                raise JacocoAdapterError(f"JaCoCo report repeats class {class_name!r}")
            seen_classes.add(class_name)
            source_name = _required_attribute(class_element, "sourcefilename", "class")
            source_path = _source_path_for_report(
                package_name,
                source_name,
                normalized_sources,
            )
            mapped.append(JacocoClassMapping(source_path, class_name))

    if not mapped:
        raise JacocoAdapterError("JaCoCo baseline report does not contain source-mapped classes")
    mapped.sort()
    mapped_sources = {item.source_path for item in mapped}
    unmapped_sources = sorted(set(normalized_sources).difference(mapped_sources))
    if unmapped_sources:
        raise JacocoAdapterError(
            "canonical source files have no JaCoCo class mapping: "
            + ", ".join(unmapped_sources)
        )
    return tuple(mapped)


def jacoco_mapping_document(
    mappings: Sequence[JacocoClassMapping],
    *,
    tool_version: str = JACOCO_VERSION,
) -> dict[str, object]:
    """Serialize the controlled source-to-class mapping as immutable evidence."""
    _require_supported_version(tool_version)
    normalized = _normalized_mappings(mappings)
    return {
        "tool": "jacoco",
        "tool_version": tool_version,
        "native_entity_type": "class",
        "mappings": [
            {
                "source_path": mapping.source_path,
                "native_entity": mapping.class_name,
                "mapping_relationship": "direct",
            }
            for mapping in normalized
        ],
    }


def write_jacoco_mapping(
    artifacts: ArtifactStore,
    relative_path: str,
    mappings: Sequence[JacocoClassMapping],
    *,
    tool_version: str = JACOCO_VERSION,
) -> Path:
    """Preserve a source-to-class mapping once without a mutable side file."""
    document = jacoco_mapping_document(mappings, tool_version=tool_version)
    content = (json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    return artifacts.write_immutable_bytes(relative_path, content)


def materialize_jacoco_filter(
    artifacts: ArtifactStore,
    relative_path: str,
    mappings: Sequence[JacocoClassMapping],
) -> Path:
    """Write an immutable Maven settings filter from exactly the selected classes."""
    classes = tuple(mapping.class_name for mapping in _normalized_mappings(mappings))
    if not classes:
        raise JacocoAdapterError("JaCoCo filter cannot be materialized without mapped classes")
    settings = ElementTree.Element("settings")
    profiles = ElementTree.SubElement(settings, "profiles")
    profile = ElementTree.SubElement(profiles, "profile")
    ElementTree.SubElement(profile, "id").text = _FILTER_PROFILE_ID
    properties = ElementTree.SubElement(profile, "properties")
    ElementTree.SubElement(properties, "jacoco.includes").text = ":".join(classes)
    active_profiles = ElementTree.SubElement(settings, "activeProfiles")
    ElementTree.SubElement(active_profiles, "activeProfile").text = _FILTER_PROFILE_ID
    ElementTree.indent(settings, space="  ")
    content = ElementTree.tostring(settings, encoding="utf-8", xml_declaration=True) + b"\n"
    return artifacts.write_immutable_bytes(relative_path, content)


def read_jacoco_filter(filter_path: Path) -> tuple[str, ...]:
    """Read and validate the exact Maven settings serialization used by this adapter."""
    root = _parse_xml(filter_path, "JaCoCo filter")
    if _local_name(root.tag) != "settings":
        raise JacocoAdapterError("JaCoCo filter root must be settings")
    profiles = _single_child(root, "profiles", "JaCoCo filter")
    profile = _single_child(profiles, "profile", "JaCoCo filter profiles")
    profile_id = _text_of(_single_child(profile, "id", "JaCoCo filter profile"))
    if profile_id != _FILTER_PROFILE_ID:
        raise JacocoAdapterError("JaCoCo filter uses an unexpected Maven profile")
    properties = _single_child(profile, "properties", "JaCoCo filter profile")
    includes = _text_of(_single_child(properties, "jacoco.includes", "JaCoCo filter properties"))
    active_profiles = _single_child(root, "activeProfiles", "JaCoCo filter")
    active_profile = _text_of(_single_child(active_profiles, "activeProfile", "JaCoCo filter"))
    if active_profile != _FILTER_PROFILE_ID:
        raise JacocoAdapterError("JaCoCo filter does not activate its Maven profile")
    classes = tuple(item for item in includes.split(":") if item)
    if not classes or len(classes) != len(set(classes)):
        raise JacocoAdapterError("JaCoCo filter must contain unique class names")
    for class_name in classes:
        _validate_class_name(class_name)
    return classes


def build_jacoco_coverage_inventory(
    report_path: Path,
    mappings: Sequence[JacocoClassMapping],
    *,
    unit_id: str,
    anchor_sha: str,
    raw_artifact_path: str,
    tool_version: str = JACOCO_VERSION,
) -> dict[str, object]:
    """Create the native executable-line inventory from a baseline XML report."""
    _require_supported_version(tool_version)
    normalized_mappings = _normalized_mappings(mappings)
    source_paths = tuple(sorted({mapping.source_path for mapping in normalized_mappings}))
    coverage_by_source = _report_coverage(report_path, source_paths, require_all_sources=True)
    document = {
        "unit_id": unit_id,
        "anchor_sha": anchor_sha,
        "tool": "jacoco",
        "tool_version": tool_version,
        "raw_artifact_path": raw_artifact_path,
        "files": [
            {
                "source_path": source_path,
                "eligible_line_numbers": list(coverage_by_source[source_path].eligible_lines),
                "covered_line_numbers": list(coverage_by_source[source_path].covered_lines),
                "excluded_line_numbers": [],
            }
            for source_path in source_paths
        ],
    }
    validate_document(document, "coverage-inventory")
    return document


def normalize_jacoco_report(
    report_path: Path,
    mappings: Sequence[JacocoClassMapping],
    inventory: Mapping[str, object],
    context: JacocoCoverageContext,
    *,
    validated_zero_policy: ValidatedZeroPolicy | None = None,
) -> tuple[dict[str, object], ...]:
    """Normalize one JaCoCo XML report into validated per-file coverage records."""
    _validate_context(context)
    validate_document(inventory, "coverage-inventory")
    _require_supported_version(context.tool_version)
    if inventory["tool"] != "jacoco" or inventory["tool_version"] != context.tool_version:
        raise JacocoAdapterError("coverage inventory does not match the fixed JaCoCo profile")
    if inventory["unit_id"] != context.unit_id or inventory["anchor_sha"] != context.anchor_sha:
        raise JacocoAdapterError("coverage inventory does not match the condition unit or anchor")

    normalized_mappings = _normalized_mappings(mappings)
    mapping_paths = tuple(sorted({mapping.source_path for mapping in normalized_mappings}))
    inventory_by_source = _inventory_by_source(inventory)
    if tuple(sorted(inventory_by_source)) != mapping_paths:
        raise JacocoAdapterError("JaCoCo mapping and coverage inventory have different source files")

    reported = _report_coverage(report_path, mapping_paths, require_all_sources=False)
    records: list[dict[str, object]] = []
    for source_path in mapping_paths:
        expected_lines = inventory_by_source[source_path]
        actual = reported.get(source_path)
        if actual is None:
            records.append(
                _omitted_source_record(
                    context,
                    source_path,
                    expected_lines,
                    validated_zero_policy,
                )
            )
            continue
        if actual.eligible_lines != expected_lines:
            raise JacocoAdapterError(
                f"JaCoCo line denominator diverges for {source_path}: "
                f"expected {expected_lines}, observed {actual.eligible_lines}"
            )
        records.append(_reported_source_record(context, actual))

    validate_csv_records("coverage-results", records)
    return tuple(records)


def _reported_source_record(
    context: JacocoCoverageContext,
    coverage: _SourceCoverage,
) -> dict[str, object]:
    eligible = len(coverage.eligible_lines)
    covered = len(coverage.covered_lines)
    if eligible == 0:
        report_status = "not-applicable"
        line_coverage: Decimal | None = None
    else:
        report_status = "reported"
        line_coverage = _ratio(covered, eligible)
    if coverage.branches_provided:
        eligible_branches: int | None = coverage.eligible_branches
        covered_branches: int | None = coverage.covered_branches
        missed_branches: int | None = eligible_branches - covered_branches
        branch_coverage = (
            None
            if eligible_branches == 0
            else _ratio(covered_branches, eligible_branches)
        )
    else:
        eligible_branches = None
        covered_branches = None
        missed_branches = None
        branch_coverage = None
    return _coverage_record(
        context,
        coverage.source_path,
        report_status,
        eligible,
        covered,
        eligible - covered,
        line_coverage,
        eligible_branches,
        covered_branches,
        missed_branches,
        branch_coverage,
    )


def _omitted_source_record(
    context: JacocoCoverageContext,
    source_path: str,
    expected_lines: tuple[int, ...],
    policy: ValidatedZeroPolicy | None,
) -> dict[str, object]:
    if not expected_lines:
        return _coverage_record(
            context,
            source_path,
            "not-applicable",
            0,
            0,
            0,
            None,
            None,
            None,
            None,
            None,
        )
    if policy is None or not policy.permits_omission:
        raise JacocoAdapterError(
            f"JaCoCo omitted eligible source {source_path} without validated-zero evidence"
        )
    eligible = len(expected_lines)
    return _coverage_record(
        context,
        source_path,
        "validated-zero",
        eligible,
        0,
        eligible,
        _ratio(0, eligible),
        None,
        None,
        None,
        None,
    )


def _coverage_record(
    context: JacocoCoverageContext,
    source_path: str,
    report_status: str,
    eligible_lines: int,
    covered_lines: int,
    missed_lines: int,
    line_coverage: Decimal | None,
    eligible_branches: int | None,
    covered_branches: int | None,
    missed_branches: int | None,
    branch_coverage: Decimal | None,
) -> dict[str, object]:
    return {
        "condition_id": context.condition_id,
        "attempt_number": context.attempt_number,
        "unit_id": context.unit_id,
        "language": "java",
        "tool": "jacoco",
        "tool_version": context.tool_version,
        "anchor_sha": context.anchor_sha,
        "window": context.window,
        "source_path": source_path,
        "report_status": report_status,
        "eligible_lines": eligible_lines,
        "covered_lines": covered_lines,
        "missed_lines": missed_lines,
        "line_coverage": line_coverage,
        "eligible_branches": eligible_branches,
        "covered_branches": covered_branches,
        "missed_branches": missed_branches,
        "branch_coverage": branch_coverage,
        "validation_status": "valid",
        "raw_artifact_path": context.raw_artifact_path,
    }


def _inventory_by_source(inventory: Mapping[str, object]) -> dict[str, tuple[int, ...]]:
    files = inventory["files"]
    if not isinstance(files, list):
        raise JacocoAdapterError("coverage inventory files must be an array")
    result: dict[str, tuple[int, ...]] = {}
    for item in files:
        if not isinstance(item, Mapping):
            raise JacocoAdapterError("coverage inventory contains a non-object file")
        source_path = item["source_path"]
        lines = item["eligible_line_numbers"]
        if not isinstance(source_path, str) or not isinstance(lines, list):
            raise JacocoAdapterError("coverage inventory has invalid file fields")
        normalized = tuple(lines)
        if not all(isinstance(line, int) and not isinstance(line, bool) and line > 0 for line in normalized):
            raise JacocoAdapterError("coverage inventory has invalid executable lines")
        if normalized != tuple(sorted(set(normalized))):
            raise JacocoAdapterError("coverage inventory executable lines are not deterministic")
        if source_path in result:
            raise JacocoAdapterError(f"coverage inventory repeats source path {source_path}")
        result[source_path] = normalized
    return result


def _report_coverage(
    report_path: Path,
    source_paths: Sequence[str],
    *,
    require_all_sources: bool,
) -> dict[str, _SourceCoverage]:
    normalized_sources = _normalized_paths(source_paths, "source_paths")
    root = _parse_report(report_path)
    coverage_by_source: dict[str, _SourceCoverage] = {}
    for package in _children_named(root, "package"):
        package_name = _required_attribute(package, "name", "package")
        for source_file in _children_named(package, "sourcefile"):
            source_name = _required_attribute(source_file, "name", "sourcefile")
            source_path = _source_path_for_report(package_name, source_name, normalized_sources)
            if source_path in coverage_by_source:
                raise JacocoAdapterError(f"JaCoCo report repeats source file {source_path}")
            coverage_by_source[source_path] = _source_coverage(source_path, source_file)
    if require_all_sources:
        missing = sorted(set(normalized_sources).difference(coverage_by_source))
        if missing:
            raise JacocoAdapterError(
                "JaCoCo report omits mapped source files: " + ", ".join(missing)
            )
    return coverage_by_source


def _source_coverage(source_path: str, source_file: ElementTree.Element) -> _SourceCoverage:
    eligible_lines: list[int] = []
    covered_lines: list[int] = []
    branches_provided = False
    eligible_branches = 0
    covered_branches = 0
    seen_lines: set[int] = set()
    for line in _children_named(source_file, "line"):
        number = _nonnegative_attribute(line, "nr", "line")
        if number <= 0:
            raise JacocoAdapterError(f"JaCoCo line number must be positive in {source_path}")
        if number in seen_lines:
            raise JacocoAdapterError(f"JaCoCo report repeats line {number} in {source_path}")
        seen_lines.add(number)
        missed_instructions = _nonnegative_attribute(line, "mi", "line")
        covered_instructions = _nonnegative_attribute(line, "ci", "line")
        missed_branches = _nonnegative_attribute(line, "mb", "line")
        covered_line_branches = _nonnegative_attribute(line, "cb", "line")
        branches_provided = True
        if missed_instructions + covered_instructions == 0:
            raise JacocoAdapterError(
                f"JaCoCo line {number} in {source_path} has no native instruction denominator"
            )
        eligible_lines.append(number)
        if covered_instructions > 0:
            covered_lines.append(number)
        eligible_branches += missed_branches + covered_line_branches
        covered_branches += covered_line_branches
    return _SourceCoverage(
        source_path=source_path,
        eligible_lines=tuple(sorted(eligible_lines)),
        covered_lines=tuple(sorted(covered_lines)),
        branches_provided=branches_provided,
        eligible_branches=eligible_branches,
        covered_branches=covered_branches,
    )


def _normalized_mappings(mappings: Sequence[JacocoClassMapping]) -> tuple[JacocoClassMapping, ...]:
    if isinstance(mappings, (str, bytes)):
        raise JacocoAdapterError("JaCoCo mappings must be a sequence")
    normalized = tuple(mappings)
    if not normalized:
        raise JacocoAdapterError("JaCoCo mappings must not be empty")
    if not all(isinstance(item, JacocoClassMapping) for item in normalized):
        raise JacocoAdapterError("JaCoCo mappings must contain JacocoClassMapping records")
    if tuple(sorted(normalized)) != normalized:
        raise JacocoAdapterError("JaCoCo mappings must use deterministic source/class order")
    pairs = {(item.source_path, item.class_name) for item in normalized}
    if len(pairs) != len(normalized):
        raise JacocoAdapterError("JaCoCo mappings must not repeat a source/class pair")
    class_names = [item.class_name for item in normalized]
    if len(class_names) != len(set(class_names)):
        raise JacocoAdapterError("JaCoCo class maps to more than one canonical source file")
    for mapping in normalized:
        if not is_relative_posix_path(mapping.source_path):
            raise JacocoAdapterError(f"invalid canonical source path: {mapping.source_path!r}")
        _validate_class_name(mapping.class_name)
    return normalized


def _normalized_source_paths(
    source_paths: Sequence[str],
    source_roots: Sequence[str],
) -> tuple[str, ...]:
    normalized_sources = _normalized_paths(source_paths, "source_paths")
    normalized_roots = _normalized_paths(source_roots, "source_roots")
    for source_path in normalized_sources:
        if not any(source_path.startswith(f"{root}/") for root in normalized_roots):
            raise JacocoAdapterError(
                f"source path is outside every declared Java production root: {source_path}"
            )
    return normalized_sources


def _normalized_paths(paths: Sequence[str], name: str) -> tuple[str, ...]:
    if isinstance(paths, (str, bytes)):
        raise JacocoAdapterError(f"{name} must be a sequence of repository paths")
    normalized = tuple(paths)
    if not normalized:
        raise JacocoAdapterError(f"{name} must not be empty")
    if not all(isinstance(path, str) and is_relative_posix_path(path) for path in normalized):
        raise JacocoAdapterError(f"{name} contains an unsafe repository path")
    if len(normalized) != len(set(normalized)):
        raise JacocoAdapterError(f"{name} must not contain duplicates")
    return tuple(sorted(normalized))


def _source_path_for_report(
    package_name: str,
    source_name: str,
    source_paths: Sequence[str],
) -> str:
    if not source_name or "/" in source_name or "\\" in source_name:
        raise JacocoAdapterError(f"JaCoCo source file name is invalid: {source_name!r}")
    package_segments = tuple(segment for segment in package_name.split("/") if segment)
    if package_name and "/".join(package_segments) != package_name:
        raise JacocoAdapterError(f"JaCoCo package name is invalid: {package_name!r}")
    suffix = "/".join((*package_segments, source_name))
    candidates = [
        source_path
        for source_path in source_paths
        if source_path == suffix or source_path.endswith(f"/{suffix}")
    ]
    if len(candidates) != 1:
        raise JacocoAdapterError(
            f"JaCoCo source {suffix!r} does not map unambiguously to a canonical file"
        )
    return candidates[0]


def _parse_report(report_path: Path) -> ElementTree.Element:
    root = _parse_xml(report_path, "JaCoCo report")
    if _local_name(root.tag) != "report":
        raise JacocoAdapterError("JaCoCo XML root must be report")
    return root


def _parse_xml(path: Path, label: str) -> ElementTree.Element:
    if not path.is_file() or path.is_symlink():
        raise JacocoAdapterError(f"{label} is not a regular file: {path}")
    try:
        return ElementTree.parse(path).getroot()
    except (ElementTree.ParseError, OSError) as error:
        raise JacocoAdapterError(f"{label} is not valid XML: {path}") from error


def _children_named(element: ElementTree.Element, name: str) -> tuple[ElementTree.Element, ...]:
    return tuple(child for child in element if _local_name(child.tag) == name)


def _single_child(element: ElementTree.Element, name: str, label: str) -> ElementTree.Element:
    matches = _children_named(element, name)
    if len(matches) != 1:
        raise JacocoAdapterError(f"{label} must contain exactly one {name} element")
    return matches[0]


def _required_attribute(element: ElementTree.Element, attribute: str, label: str) -> str:
    value = element.get(attribute)
    if value is None or not value:
        raise JacocoAdapterError(f"JaCoCo {label} is missing {attribute}")
    return value


def _nonnegative_attribute(element: ElementTree.Element, attribute: str, label: str) -> int:
    value = _required_attribute(element, attribute, label)
    try:
        parsed = int(value)
    except ValueError as error:
        raise JacocoAdapterError(f"JaCoCo {label} attribute {attribute} is not an integer") from error
    if parsed < 0:
        raise JacocoAdapterError(f"JaCoCo {label} attribute {attribute} is negative")
    return parsed


def _text_of(element: ElementTree.Element) -> str:
    value = element.text
    if value is None or not value.strip():
        raise JacocoAdapterError(f"JaCoCo filter element {_local_name(element.tag)} is empty")
    return value.strip()


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _validate_class_name(value: str) -> None:
    if not value or value.startswith("/") or value.endswith("/") or "//" in value:
        raise JacocoAdapterError(f"JaCoCo class name is invalid: {value!r}")
    if any(character in value for character in "\r\n:=*?"):
        raise JacocoAdapterError(f"JaCoCo class name is unsafe for the fixed filter: {value!r}")


def _validate_context(context: JacocoCoverageContext) -> None:
    if not isinstance(context, JacocoCoverageContext):
        raise JacocoAdapterError("context must be a JacocoCoverageContext")
    if not context.condition_id or not context.unit_id:
        raise JacocoAdapterError("JaCoCo context requires condition_id and unit_id")
    if context.attempt_number not in {1, 2}:
        raise JacocoAdapterError("JaCoCo context attempt_number must be 1 or 2")
    if context.window not in {"full", "3", "6", "9", "12"}:
        raise JacocoAdapterError("JaCoCo context has an unsupported temporal window")
    if not is_relative_posix_path(context.raw_artifact_path):
        raise JacocoAdapterError("JaCoCo context raw_artifact_path is unsafe")


def _require_supported_version(tool_version: str) -> None:
    if tool_version != JACOCO_VERSION:
        raise JacocoAdapterError(
            f"JaCoCo adapter supports fixed version {JACOCO_VERSION}, not {tool_version!r}"
        )


def _ratio(numerator: int, denominator: int) -> Decimal:
    with localcontext() as context:
        context.prec = 28
        return (Decimal(numerator) / Decimal(denominator)).quantize(
            _DECIMAL_QUANTUM,
            rounding=ROUND_HALF_EVEN,
        )
