"""PIT mapping, native enumeration, filtering, and XML normalization.

The adapter accepts only PIT's native XML and the catalog emitted by the
version-pinned Java helper.  It never infers mutations from Java source text.
Dry-run enumeration is intentionally separate from an execution report: PIT's
``dryRun`` mode generates mutations without executing tests against them.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from pathlib import Path
from typing import TYPE_CHECKING
from xml.etree import ElementTree

from temporal_analysis.csv_contracts import validate_csv_records
from temporal_analysis.mutation import (
    FrozenCoverage,
    MutationContractError,
    MutationIdentity,
    MutationOpportunity,
    OperatorCatalog,
    OperatorFamily,
    validate_mutation_opportunities,
)
from temporal_analysis.path_validation import is_relative_posix_path

if TYPE_CHECKING:
    from temporal_analysis.artifacts import ArtifactStore


PIT_VERSION = "1.24.0"
_FILTER_PROFILE_ID = "temporal-analysis-pit-filter"
_STATUS_MAPPING = {
    "KILLED": "killed",
    "SURVIVED": "survived",
    "NO_COVERAGE": "uncovered",
    "TIMED_OUT": "timeout",
    "NON_VIABLE": "invalid",
    "MEMORY_ERROR": "error",
    "RUN_ERROR": "error",
}
_DECIMAL_QUANTUM = Decimal("0.000000000001")


class PitAdapterError(ValueError):
    """Raised when PIT evidence cannot satisfy the pilot mutation contract."""


@dataclass(frozen=True, order=True)
class PitClassMapping:
    """One unambiguous PIT binary class mapped to a canonical Java file."""

    source_path: str
    class_name: str

    def __post_init__(self) -> None:
        if not is_relative_posix_path(self.source_path) or not self.source_path.endswith(".java"):
            raise PitAdapterError("PIT source_path must be a relative Java source path")
        if (
            not self.class_name
            or self.class_name.startswith(".")
            or self.class_name.endswith(".")
            or "/" in self.class_name
            or "\\" in self.class_name
            or any(character.isspace() for character in self.class_name)
        ):
            raise PitAdapterError("PIT class_name must be a dot-separated binary class name")


@dataclass(frozen=True)
class PitMutationContext:
    """Fixed condition fields required to project PIT XML into CSV records."""

    condition_id: str
    attempt_number: int
    unit_id: str
    anchor_sha: str
    window: str
    raw_artifact_path: str
    tool_version: str = PIT_VERSION


@dataclass(frozen=True)
class PitFilter:
    """The immutable native PIT settings consumed by the Maven command."""

    target_classes: tuple[str, ...]
    dry_run: bool


@dataclass(frozen=True)
class PitNativeMutation:
    """One structurally complete mutation record from PIT's XML report."""

    source_file: str
    mutated_class: str
    mutated_method: str
    method_description: str
    line_number: int
    operator_native: str
    indexes: tuple[int, ...]
    blocks: tuple[int, ...]
    native_status: str
    description: str

    @property
    def native_mutant_key(self) -> str:
        """Return a canonical, status-free structural key stable across windows."""
        return json.dumps(
            {
                "blocks": self.blocks,
                "indexes": self.indexes,
                "method_description": self.method_description,
                "mutated_class": self.mutated_class,
                "mutated_method": self.mutated_method,
                "operator_native": self.operator_native,
            },
            ensure_ascii=True,
            separators=(",", ":"),
            sort_keys=True,
        )


def pit_maven_command(*, dry_run: bool, timeout_seconds: int = 900) -> dict[str, object]:
    """Return the fixed Maven recipe for a PIT enumeration or execution.

    The enumeration invokes the version-pinned helper before PIT.  That helper
    calls PIT's native mutator registry and writes the complete catalog; PIT's
    native ``dryRun`` then emits opportunities without running mutant tests.
    """
    if not isinstance(timeout_seconds, int) or isinstance(timeout_seconds, bool) or timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be a positive integer")
    argv = [
        "mvn",
        "--offline",
        "--batch-mode",
        "--settings",
        "{filter}",
        "-Dmaven.repo.local=/opt/temporal-analysis-m2",
    ]
    expected_artifacts = ["raw/mutations.xml"]
    if dry_run:
        argv.append("-Dpit.dryRun=true")
        argv.extend(["test-compile", "org.codehaus.mojo:exec-maven-plugin:3.5.0:java"])
        expected_artifacts.insert(0, "raw/pit-operator-catalog.json")
    else:
        argv.extend(["-Dpit.dryRun=false", "test-compile"])
    argv.append("org.pitest:pitest-maven:mutationCoverage")
    return {
        "argv": argv,
        "cwd": "repo-root",
        "env": {},
        "timeout_seconds": timeout_seconds,
        "expected_exit_codes": [0],
        "expected_artifacts": expected_artifacts,
    }


def pit_mapping_document(
    mappings: Sequence[PitClassMapping],
    *,
    tool_version: str = PIT_VERSION,
) -> dict[str, object]:
    """Serialize the controlled source-to-PIT-class mapping."""
    _require_supported_version(tool_version)
    normalized = _normalized_mappings(mappings)
    return {
        "tool": "pit",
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


def write_pit_mapping(
    artifacts: ArtifactStore,
    relative_path: str,
    mappings: Sequence[PitClassMapping],
    *,
    tool_version: str = PIT_VERSION,
) -> Path:
    """Write immutable PIT mapping evidence."""
    document = pit_mapping_document(mappings, tool_version=tool_version)
    content = (json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    return artifacts.write_immutable_bytes(relative_path, content)


def materialize_pit_filter(
    artifacts: ArtifactStore,
    relative_path: str,
    mappings: Sequence[PitClassMapping],
    *,
    dry_run: bool,
) -> Path:
    """Write the Maven settings used directly to constrain PIT generation.

    ``ALL`` is explicit rather than PIT's default operator set.  The native
    helper records the resolved operator IDs before this settings file is used.
    """
    normalized = _normalized_mappings(mappings)
    target_classes = tuple(sorted({f"{mapping.class_name}*" for mapping in normalized}))
    root = ElementTree.Element("settings")
    profiles = ElementTree.SubElement(root, "profiles")
    profile = ElementTree.SubElement(profiles, "profile")
    ElementTree.SubElement(profile, "id").text = _FILTER_PROFILE_ID
    properties = ElementTree.SubElement(profile, "properties")
    ElementTree.SubElement(properties, "pitest.targetClasses").text = ",".join(target_classes)
    ElementTree.SubElement(properties, "pitest.mutators").text = "ALL"
    ElementTree.SubElement(properties, "pit.dryRun").text = str(dry_run).lower()
    ElementTree.SubElement(properties, "pitest.reportDirectory").text = "/output/raw"
    ElementTree.SubElement(properties, "pitest.catalogPath").text = "/output/raw/pit-operator-catalog.json"
    active_profiles = ElementTree.SubElement(root, "activeProfiles")
    ElementTree.SubElement(active_profiles, "activeProfile").text = _FILTER_PROFILE_ID
    ElementTree.indent(root, space="  ")
    content = ElementTree.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"
    return artifacts.write_immutable_bytes(relative_path, content)


def read_pit_filter(filter_path: Path) -> PitFilter:
    """Read and validate the exact settings serialization used by PIT."""
    root = _parse_xml(filter_path, "PIT filter")
    if _local_name(root.tag) != "settings":
        raise PitAdapterError("PIT filter root must be settings")
    profile = _single_child(_single_child(root, "profiles", "PIT filter"), "profile", "PIT filter profiles")
    if _text_of(_single_child(profile, "id", "PIT filter profile")) != _FILTER_PROFILE_ID:
        raise PitAdapterError("PIT filter uses an unexpected Maven profile")
    properties = _single_child(profile, "properties", "PIT filter profile")
    values = {_local_name(item.tag): _text_of(item) for item in properties}
    required = {
        "pitest.targetClasses",
        "pitest.mutators",
        "pit.dryRun",
        "pitest.reportDirectory",
        "pitest.catalogPath",
    }
    if set(values) != required:
        raise PitAdapterError("PIT filter has unexpected settings")
    if values["pitest.mutators"] != "ALL":
        raise PitAdapterError("PIT filter must explicitly enable all native mutators")
    if values["pitest.reportDirectory"] != "/output/raw":
        raise PitAdapterError("PIT filter has an unexpected report directory")
    if values["pitest.catalogPath"] != "/output/raw/pit-operator-catalog.json":
        raise PitAdapterError("PIT filter has an unexpected catalog path")
    if values["pit.dryRun"] not in {"true", "false"}:
        raise PitAdapterError("PIT filter dry-run value must be true or false")
    target_classes = tuple(item for item in values["pitest.targetClasses"].split(",") if item)
    if not target_classes or tuple(sorted(set(target_classes))) != target_classes:
        raise PitAdapterError("PIT filter target classes must be unique and ordered")
    if any(not item.endswith("*") or "/" in item or "\\" in item for item in target_classes):
        raise PitAdapterError("PIT filter contains an unsafe target class")
    active_profiles = _single_child(root, "activeProfiles", "PIT filter")
    if _text_of(_single_child(active_profiles, "activeProfile", "PIT active profiles")) != _FILTER_PROFILE_ID:
        raise PitAdapterError("PIT filter does not activate its Maven profile")
    return PitFilter(target_classes=target_classes, dry_run=values["pit.dryRun"] == "true")


def operator_catalog_from_pit_helper(
    catalog_path: Path,
    *,
    evidence_path: str,
    tool_version: str = PIT_VERSION,
) -> OperatorCatalog:
    """Read the complete operator catalog emitted by the pinned Java helper."""
    _require_supported_version(tool_version)
    try:
        document = json.loads(catalog_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise PitAdapterError(f"PIT operator catalog is not valid JSON: {catalog_path}") from error
    if not isinstance(document, Mapping) or set(document) != {"pit_version", "operators"}:
        raise PitAdapterError("PIT helper catalog has an unexpected structure")
    if document["pit_version"] != tool_version:
        raise PitAdapterError("PIT helper catalog version does not match the fixed profile")
    operators = document["operators"]
    if not isinstance(operators, list) or not operators:
        raise PitAdapterError("PIT helper catalog must declare native operators")
    grouped: dict[str, list[str]] = {}
    for record in operators:
        if not isinstance(record, Mapping) or set(record) != {"family", "operator"}:
            raise PitAdapterError("PIT helper catalog operator has an unexpected structure")
        family = record["family"]
        operator = record["operator"]
        if not isinstance(family, str) or not family or not isinstance(operator, str) or not operator:
            raise PitAdapterError("PIT helper catalog family and operator must be non-empty strings")
        grouped.setdefault(family, []).append(operator)
    families = tuple(
        OperatorFamily(family, tuple(sorted(values)))
        for family, values in sorted(grouped.items())
    )
    try:
        return OperatorCatalog("pit", tool_version, evidence_path, families)
    except MutationContractError as error:
        raise PitAdapterError(str(error)) from error


def extract_pit_opportunities(
    report_path: Path,
    mappings: Sequence[PitClassMapping],
    catalog: OperatorCatalog,
    coverage: FrozenCoverage,
    *,
    evidence_path: str,
    language: str | None = None,
    anchor_sha: str | None = None,
) -> tuple[MutationOpportunity, ...]:
    """Extract native dry-run opportunities, without executing mutant tests."""
    _require_pit_catalog(catalog)
    mapping_by_class = _mapping_by_class(mappings)
    opportunities: list[MutationOpportunity] = []
    for mutation in _parse_pit_report(report_path):
        source_path = _source_path_for_mutation(mutation, mapping_by_class)
        family = _family_for_operator(catalog, mutation.operator_native)
        opportunities.append(
            MutationOpportunity(
                source_path=source_path,
                line_number=mutation.line_number,
                operator_family=family,
                operator_native=mutation.operator_native,
                native_mutant_key=mutation.native_mutant_key,
                covered_by_baseline=coverage.covers(source_path, mutation.line_number),
                evidence_path=evidence_path,
            )
        )
    try:
        return validate_mutation_opportunities(
            catalog,
            tuple(sorted(opportunities, key=_opportunity_sort_key)),
            language=language,
            anchor_sha=anchor_sha,
        )
    except MutationContractError as error:
        raise PitAdapterError(str(error)) from error


def normalize_pit_report(
    report_path: Path,
    mappings: Sequence[PitClassMapping],
    catalog: OperatorCatalog,
    coverage: FrozenCoverage,
    context: PitMutationContext,
    *,
    command_timed_out: bool = False,
) -> tuple[dict[str, object], ...]:
    """Normalize a complete PIT report into shared mutation-result rows.

    ``TIMED_OUT`` is a completed per-mutant outcome.  A timeout reported by the
    OCI executor instead makes the whole attempt ``failed-technical`` and must
    never be normalized as a mutant result.
    """
    _validate_context(context)
    _require_pit_catalog(catalog)
    if command_timed_out:
        raise PitAdapterError("PIT command timeout is failed-technical, not a mutant timeout")
    mapping_by_class = _mapping_by_class(mappings)
    records: list[dict[str, object]] = []
    identities: set[MutationIdentity] = set()
    for mutation in _parse_pit_report(report_path):
        source_path = _source_path_for_mutation(mutation, mapping_by_class)
        family = _family_for_operator(catalog, mutation.operator_native)
        canonical_status, status_source, status_detail = _canonical_status(
            mutation,
            covered_by_baseline=coverage.covers(source_path, mutation.line_number),
        )
        identity = MutationIdentity(
            language="java",
            anchor_sha=context.anchor_sha,
            source_path=source_path,
            line_number=mutation.line_number,
            operator_native=mutation.operator_native,
            native_mutant_key=mutation.native_mutant_key,
        )
        if identity in identities:
            raise PitAdapterError("PIT report repeats a stable mutation identity")
        identities.add(identity)
        records.append(
            {
                "condition_id": context.condition_id,
                "attempt_number": context.attempt_number,
                "unit_id": context.unit_id,
                "language": "java",
                "tool": "pit",
                "tool_version": context.tool_version,
                "anchor_sha": context.anchor_sha,
                "window": context.window,
                "native_mutant_key": mutation.native_mutant_key,
                "source_path": source_path,
                "line_number": mutation.line_number,
                "operator_family": family,
                "operator_native": mutation.operator_native,
                "native_status": mutation.native_status,
                "canonical_status": canonical_status,
                "status_source": status_source,
                "status_detail": status_detail,
                "raw_artifact_path": context.raw_artifact_path,
            }
        )
    records.sort(
        key=lambda record: (
            str(record["source_path"]),
            int(record["line_number"]),
            str(record["operator_native"]),
            str(record["native_mutant_key"]),
        )
    )
    return validate_csv_records("mutation-results", records)


def calculate_pit_score(records: Sequence[Mapping[str, object]]) -> dict[str, object]:
    """Calculate the pilot's raw mutation score from normalized PIT statuses."""
    statuses = Counter()
    for record in records:
        if record.get("tool") != "pit":
            raise PitAdapterError("PIT score accepts only PIT mutation records")
        status = record.get("canonical_status")
        if status not in {"killed", "survived", "uncovered", "timeout", "invalid", "error", "excluded"}:
            raise PitAdapterError("PIT score received an unknown canonical status")
        statuses[str(status)] += 1
    denominator = statuses["killed"] + statuses["survived"] + statuses["uncovered"]
    if denominator == 0:
        raise PitAdapterError("PIT mutation score denominator is zero")
    with localcontext() as decimal_context:
        decimal_context.prec = 28
        score = (Decimal(statuses["killed"]) / Decimal(denominator)).quantize(
            _DECIMAL_QUANTUM,
            rounding=ROUND_HALF_EVEN,
        )
    return {
        "killed": statuses["killed"],
        "survived": statuses["survived"],
        "uncovered": statuses["uncovered"],
        "timeout": statuses["timeout"],
        "invalid": statuses["invalid"],
        "error": statuses["error"],
        "excluded": statuses["excluded"],
        "score_numerator": statuses["killed"],
        "score_denominator": denominator,
        "mutation_score": score,
    }


def _parse_pit_report(report_path: Path) -> tuple[PitNativeMutation, ...]:
    root = _parse_xml(report_path, "PIT report")
    if _local_name(root.tag) != "mutations":
        raise PitAdapterError("PIT XML root must be mutations")
    mutations: list[PitNativeMutation] = []
    for element in _children_named(root, "mutation"):
        status = _required_attribute(element, "status", "mutation")
        children = {_local_name(child.tag): child for child in element}
        required = {
            "sourceFile",
            "mutatedClass",
            "mutatedMethod",
            "methodDescription",
            "lineNumber",
            "mutator",
            "indexes",
            "blocks",
            "description",
        }
        if not required.issubset(children):
            raise PitAdapterError("PIT mutation is missing structural fields")
        mutations.append(
            PitNativeMutation(
                source_file=_text_of(children["sourceFile"]),
                mutated_class=_text_of(children["mutatedClass"]),
                mutated_method=_text_of(children["mutatedMethod"]),
                method_description=_text_of(children["methodDescription"]),
                line_number=_positive_int(_text_of(children["lineNumber"]), "PIT line number"),
                operator_native=_text_of(children["mutator"]),
                indexes=_integer_children(children["indexes"], "index"),
                blocks=_integer_children(children["blocks"], "block"),
                native_status=status,
                description=_text_of(children["description"]),
            )
        )
    if not mutations:
        raise PitAdapterError("PIT report does not contain mutations")
    return tuple(mutations)


def _canonical_status(
    mutation: PitNativeMutation,
    *,
    covered_by_baseline: bool,
) -> tuple[str, str, str]:
    mapped = _STATUS_MAPPING.get(mutation.native_status)
    if mapped is None:
        raise PitAdapterError(f"PIT report uses an unknown status: {mutation.native_status}")
    if mutation.native_status == "SURVIVED" and not covered_by_baseline:
        return (
            "uncovered",
            "coverage-derived",
            "PIT reported SURVIVED, but frozen baseline coverage is zero at this location.",
        )
    return mapped, "native", mutation.description


def _source_path_for_mutation(
    mutation: PitNativeMutation,
    mapping_by_class: Mapping[str, PitClassMapping],
) -> str:
    mapping = mapping_by_class.get(mutation.mutated_class)
    if mapping is None:
        raise PitAdapterError(
            f"PIT mutation class is outside the controlled mapping: {mutation.mutated_class}"
        )
    if Path(mapping.source_path).name != mutation.source_file:
        raise PitAdapterError("PIT source filename conflicts with the controlled class mapping")
    return mapping.source_path


def _mapping_by_class(mappings: Sequence[PitClassMapping]) -> dict[str, PitClassMapping]:
    return {mapping.class_name: mapping for mapping in _normalized_mappings(mappings)}


def _normalized_mappings(mappings: Sequence[PitClassMapping]) -> tuple[PitClassMapping, ...]:
    if isinstance(mappings, (str, bytes)):
        raise PitAdapterError("PIT mappings must be a sequence")
    normalized = tuple(mappings)
    if not normalized or not all(isinstance(item, PitClassMapping) for item in normalized):
        raise PitAdapterError("PIT mappings must contain at least one class mapping")
    if tuple(sorted(normalized)) != normalized:
        raise PitAdapterError("PIT mappings must use deterministic source/class order")
    if len({item.class_name for item in normalized}) != len(normalized):
        raise PitAdapterError("PIT class maps to more than one canonical source file")
    return normalized


def _family_for_operator(catalog: OperatorCatalog, operator: str) -> str:
    for family in catalog.families:
        if operator in family.operators:
            return family.native_name
    raise PitAdapterError(f"PIT report uses an operator absent from the native catalog: {operator}")


def _require_pit_catalog(catalog: OperatorCatalog) -> None:
    if not isinstance(catalog, OperatorCatalog) or catalog.tool != "pit":
        raise PitAdapterError("PIT adapter requires a PIT operator catalog")
    _require_supported_version(catalog.tool_version)


def _validate_context(context: PitMutationContext) -> None:
    if not isinstance(context, PitMutationContext):
        raise PitAdapterError("context must be a PitMutationContext")
    if not context.condition_id or not context.unit_id:
        raise PitAdapterError("PIT context requires condition_id and unit_id")
    if context.attempt_number not in {1, 2}:
        raise PitAdapterError("PIT context attempt_number must be 1 or 2")
    if context.window not in {"full", "3", "6", "9", "12"}:
        raise PitAdapterError("PIT context has an unsupported temporal window")
    if not is_relative_posix_path(context.raw_artifact_path):
        raise PitAdapterError("PIT context raw_artifact_path is unsafe")
    _require_supported_version(context.tool_version)


def _require_supported_version(tool_version: str) -> None:
    if tool_version != PIT_VERSION:
        raise PitAdapterError(f"PIT adapter supports fixed version {PIT_VERSION}, not {tool_version!r}")


def _parse_xml(path: Path, label: str) -> ElementTree.Element:
    if not path.is_file() or path.is_symlink():
        raise PitAdapterError(f"{label} is not a regular file: {path}")
    try:
        return ElementTree.parse(path).getroot()
    except (ElementTree.ParseError, OSError) as error:
        raise PitAdapterError(f"{label} is not valid XML: {path}") from error


def _children_named(element: ElementTree.Element, name: str) -> tuple[ElementTree.Element, ...]:
    return tuple(child for child in element if _local_name(child.tag) == name)


def _single_child(element: ElementTree.Element, name: str, label: str) -> ElementTree.Element:
    children = _children_named(element, name)
    if len(children) != 1:
        raise PitAdapterError(f"{label} must contain exactly one {name} element")
    return children[0]


def _required_attribute(element: ElementTree.Element, name: str, label: str) -> str:
    value = element.get(name)
    if value is None or not value:
        raise PitAdapterError(f"PIT {label} is missing {name}")
    return value


def _text_of(element: ElementTree.Element) -> str:
    value = element.text
    if value is None or not value.strip():
        raise PitAdapterError(f"PIT element {_local_name(element.tag)} is empty")
    return value.strip()


def _integer_children(element: ElementTree.Element, name: str) -> tuple[int, ...]:
    values = tuple(_positive_int(_text_of(child), f"PIT {name}", allow_zero=True) for child in _children_named(element, name))
    if not values:
        raise PitAdapterError(f"PIT mutation must contain at least one {name}")
    return values


def _positive_int(value: str, label: str, *, allow_zero: bool = False) -> int:
    try:
        parsed = int(value)
    except ValueError as error:
        raise PitAdapterError(f"{label} is not an integer") from error
    if parsed < 0 or (parsed == 0 and not allow_zero):
        raise PitAdapterError(f"{label} must be positive")
    return parsed


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _opportunity_sort_key(opportunity: MutationOpportunity) -> tuple[str, int, str, str]:
    return (
        opportunity.source_path,
        opportunity.line_number,
        opportunity.operator_native,
        opportunity.native_mutant_key,
    )
