"""Pure mutation catalog validation and deterministic target selection.

This module deliberately consumes native enumeration and frozen coverage as
inputs.  It does not inspect source text, execute a mutation tool, or sample
mutants; those responsibilities belong to the later tool adapters.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType

from temporal_analysis.history_scopes import WINDOWS
from temporal_analysis.path_validation import is_relative_posix_path


_RESTRICTED_WINDOWS = ("3", "6", "9", "12")
_TARGET_GROUP_ORDER = ("full", "12", "9", "6")
_MUTATION_TOOLS = frozenset({"pit", "mutpy", "cosmic-ray", "mutmut"})


class MutationContractError(ValueError):
    """Raised when native mutation evidence cannot satisfy the pilot contract."""


class MutationTargetSelectionError(MutationContractError):
    """Raised when no deterministic mutation target can be constructed."""


@dataclass(frozen=True)
class OperatorFamily:
    """One native operator family and its complete native operator list."""

    native_name: str
    operators: tuple[str, ...]

    def __post_init__(self) -> None:
        _require_nonempty_string(self.native_name, "operator family native_name")
        if not self.operators:
            raise MutationContractError("operator family must declare at least one operator")
        if any(not isinstance(operator, str) or not operator for operator in self.operators):
            raise MutationContractError("operator family operators must be non-empty strings")
        if len(set(self.operators)) != len(self.operators):
            raise MutationContractError("operator family operators must be unique")


@dataclass(frozen=True)
class OperatorCatalog:
    """A complete, fixed native operator catalog for one selected tool version."""

    tool: str
    tool_version: str
    evidence_path: str
    families: tuple[OperatorFamily, ...]

    def __post_init__(self) -> None:
        if self.tool not in _MUTATION_TOOLS:
            raise MutationContractError(f"unsupported mutation tool: {self.tool!r}")
        _require_nonempty_string(self.tool_version, "tool_version")
        _require_artifact_path(self.evidence_path, "catalog evidence_path")
        if not self.families:
            raise MutationContractError("operator catalog must declare at least one family")
        names = tuple(family.native_name for family in self.families)
        if len(set(names)) != len(names):
            raise MutationContractError("operator catalog family names must be unique")
        operators = tuple(operator for family in self.families for operator in family.operators)
        if len(set(operators)) != len(operators):
            raise MutationContractError("native operators must belong to exactly one family")

    def document(self, opportunities: Sequence[MutationOpportunity]) -> dict[str, object]:
        """Return the contract document, retaining non-applicable families.

        A family is non-applicable only if native enumeration found no opportunity
        on a line covered by the frozen baseline.  The family and all of its
        native operators remain in the document in that case.
        """
        validated = validate_mutation_opportunities(self, opportunities)
        covered_families = {
            opportunity.operator_family
            for opportunity in validated
            if opportunity.covered_by_baseline
        }
        families: list[dict[str, object]] = []
        for family in sorted(self.families, key=lambda item: item.native_name):
            record: dict[str, object] = {
                "native_name": family.native_name,
                "operators": sorted(family.operators),
            }
            if family.native_name not in covered_families:
                record["status"] = "not-applicable"
                record["reason"] = (
                    "No opportunity on a baseline-covered line was enumerated for this family."
                )
            families.append(record)
        return {
            "tool": self.tool,
            "tool_version": self.tool_version,
            "evidence_path": self.evidence_path,
            "families": families,
        }


@dataclass(frozen=True)
class MutationOpportunity:
    """One transformation emitted by the native mutation enumerator."""

    source_path: str
    line_number: int
    operator_family: str
    operator_native: str
    native_mutant_key: str
    covered_by_baseline: bool
    evidence_path: str

    def __post_init__(self) -> None:
        _require_repo_path(self.source_path, "opportunity source_path")
        if (
            not isinstance(self.line_number, int)
            or isinstance(self.line_number, bool)
            or self.line_number < 1
        ):
            raise MutationContractError("opportunity line_number must be a positive integer")
        _require_nonempty_string(self.operator_family, "opportunity operator_family")
        _require_nonempty_string(self.operator_native, "opportunity operator_native")
        _require_nonempty_string(self.native_mutant_key, "opportunity native_mutant_key")
        if not isinstance(self.covered_by_baseline, bool):
            raise MutationContractError("opportunity covered_by_baseline must be a boolean")
        _require_artifact_path(self.evidence_path, "opportunity evidence_path")


@dataclass(frozen=True)
class MutationIdentity:
    """The stable identity of one mutant across windows and attempts."""

    language: str
    anchor_sha: str
    source_path: str
    line_number: int
    operator_native: str
    native_mutant_key: str

    def __post_init__(self) -> None:
        if self.language not in {"java", "python"}:
            raise MutationContractError("mutation identity language must be java or python")
        if not isinstance(self.anchor_sha, str) or len(self.anchor_sha) != 40 or any(
            character not in "0123456789abcdef" for character in self.anchor_sha
        ):
            raise MutationContractError("mutation identity anchor_sha must be a full lowercase SHA")
        _require_repo_path(self.source_path, "mutation identity source_path")
        if (
            not isinstance(self.line_number, int)
            or isinstance(self.line_number, bool)
            or self.line_number < 1
        ):
            raise MutationContractError("mutation identity line_number must be a positive integer")
        _require_nonempty_string(self.operator_native, "mutation identity operator_native")
        _require_nonempty_string(self.native_mutant_key, "mutation identity native_mutant_key")

    @classmethod
    def from_opportunity(
        cls,
        language: str,
        anchor_sha: str,
        opportunity: MutationOpportunity,
    ) -> MutationIdentity:
        """Build an identity without status, window, attempt, or family fields."""
        return cls(
            language=language,
            anchor_sha=anchor_sha,
            source_path=opportunity.source_path,
            line_number=opportunity.line_number,
            operator_native=opportunity.operator_native,
            native_mutant_key=opportunity.native_mutant_key,
        )


@dataclass(frozen=True)
class FrozenCoverage:
    """Baseline-covered line numbers keyed by canonical production file."""

    covered_lines_by_source: Mapping[str, tuple[int, ...]]

    def __post_init__(self) -> None:
        if not isinstance(self.covered_lines_by_source, Mapping):
            raise MutationContractError("frozen coverage must be keyed by source path")
        normalized: dict[str, tuple[int, ...]] = {}
        for source_path, lines in self.covered_lines_by_source.items():
            _require_repo_path(source_path, "coverage source_path")
            if not isinstance(lines, tuple):
                lines = tuple(lines)
            if any(
                not isinstance(line, int) or isinstance(line, bool) or line < 1
                for line in lines
            ):
                raise MutationContractError("covered line numbers must be positive integers")
            if len(set(lines)) != len(lines):
                raise MutationContractError("covered line numbers must not repeat")
            normalized[source_path] = tuple(sorted(lines))
        object.__setattr__(
            self,
            "covered_lines_by_source",
            MappingProxyType(dict(sorted(normalized.items()))),
        )

    @classmethod
    def from_coverage_inventory(cls, inventory: Mapping[str, object]) -> FrozenCoverage:
        """Extract frozen line coverage from the shared coverage inventory format."""
        files = inventory.get("files")
        if not isinstance(files, Sequence) or isinstance(files, (str, bytes)):
            raise MutationContractError("coverage inventory files must be an array")
        covered: dict[str, tuple[int, ...]] = {}
        for file_record in files:
            if not isinstance(file_record, Mapping):
                raise MutationContractError("coverage inventory file must be an object")
            source_path = file_record.get("source_path")
            line_numbers = file_record.get("covered_line_numbers")
            if (
                not isinstance(source_path, str)
                or not isinstance(line_numbers, Sequence)
                or isinstance(line_numbers, (str, bytes))
            ):
                raise MutationContractError("coverage inventory file has invalid coverage fields")
            if source_path in covered:
                raise MutationContractError("coverage inventory source paths must be unique")
            covered[source_path] = tuple(line_numbers)
        return cls(covered)

    def covers(self, source_path: str, line_number: int) -> bool:
        """Report whether a canonical source line is covered in the frozen baseline."""
        return line_number in self.covered_lines_by_source.get(source_path, ())


@dataclass(frozen=True)
class ScopeFileSets:
    """The five canonical production-file sets supplied by T06."""

    paths_by_window: Mapping[str, tuple[str, ...]]

    def __post_init__(self) -> None:
        if not isinstance(self.paths_by_window, Mapping):
            raise MutationContractError("scope file sets must be keyed by temporal window")
        if set(self.paths_by_window) != set(WINDOWS):
            raise MutationContractError(
                "scope file sets must contain exactly full, 3, 6, 9, and 12"
            )
        normalized: dict[str, tuple[str, ...]] = {}
        for window in WINDOWS:
            raw_paths = self.paths_by_window[window]
            if isinstance(raw_paths, (str, bytes)):
                raise MutationContractError(f"{window}-month scope paths must be an array")
            paths = tuple(raw_paths)
            if not paths:
                raise MutationContractError(f"{window}-month mutation scope must not be empty")
            if any(not isinstance(path, str) for path in paths):
                raise MutationContractError(f"{window}-month scope paths must be strings")
            for path in paths:
                _require_repo_path(path, f"{window}-month scope path")
            if len(set(paths)) != len(paths):
                raise MutationContractError(f"{window}-month scope paths must be unique")
            normalized[window] = tuple(sorted(paths))

        full_paths = set(normalized["full"])
        previous_paths: set[str] = set()
        for window in _RESTRICTED_WINDOWS:
            current_paths = set(normalized[window])
            if not current_paths.issubset(full_paths):
                raise MutationContractError("restricted mutation scope is not contained in full")
            if not previous_paths.issubset(current_paths):
                raise MutationContractError("restricted mutation scopes are not nested")
            previous_paths = current_paths
        object.__setattr__(self, "paths_by_window", MappingProxyType(normalized))

    def first_window_for(self, source_path: str) -> str:
        """Return the first temporal window containing a full-scope source file."""
        if source_path not in self.paths_by_window["full"]:
            raise MutationContractError(f"source path is absent from full scope: {source_path}")
        for window in _RESTRICTED_WINDOWS:
            if source_path in self.paths_by_window[window]:
                return window
        return "full"


@dataclass(frozen=True)
class MutationTarget:
    """The deterministic fixed production slice used by every mutation window."""

    source_paths: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.source_paths:
            raise MutationTargetSelectionError(
                "mutation target must contain at least one source path"
            )
        if tuple(sorted(self.source_paths)) != self.source_paths:
            raise MutationTargetSelectionError("mutation target paths must be lexically ordered")
        if len(set(self.source_paths)) != len(self.source_paths):
            raise MutationTargetSelectionError("mutation target paths must be unique")
        for source_path in self.source_paths:
            _require_repo_path(source_path, "mutation target source_path")

    def effective_paths(self, window: str, scopes: ScopeFileSets) -> tuple[str, ...]:
        """Return the fixed target intersected with one canonical temporal scope."""
        if window not in WINDOWS:
            raise MutationContractError(f"unsupported temporal window: {window!r}")
        scope_paths = set(scopes.paths_by_window[window])
        return tuple(path for path in self.source_paths if path in scope_paths)


def validate_mutation_opportunities(
    catalog: OperatorCatalog,
    opportunities: Sequence[MutationOpportunity],
    *,
    language: str | None = None,
    anchor_sha: str | None = None,
) -> tuple[MutationOpportunity, ...]:
    """Validate native opportunities against the complete fixed catalog.

    When both ``language`` and ``anchor_sha`` are supplied, duplicate stable
    mutant identities are rejected.  The identity intentionally has no status,
    window, attempt, or native-enumerator sequence number.
    """
    if (language is None) != (anchor_sha is None):
        raise MutationContractError("language and anchor_sha must be supplied together")
    family_by_operator = {
        operator: family.native_name
        for family in catalog.families
        for operator in family.operators
    }
    validated: list[MutationOpportunity] = []
    identities: set[MutationIdentity] = set()
    native_identities: set[tuple[str, int, str, str]] = set()
    for opportunity in opportunities:
        if not isinstance(opportunity, MutationOpportunity):
            raise MutationContractError(
                "mutation opportunities must use the internal opportunity contract"
            )
        expected_family = family_by_operator.get(opportunity.operator_native)
        if expected_family is None:
            raise MutationContractError(
                "opportunity uses an operator absent from the fixed catalog: "
                f"{opportunity.operator_native}"
            )
        if opportunity.operator_family != expected_family:
            raise MutationContractError(
                "opportunity operator family disagrees with the catalog: "
                f"{opportunity.operator_native}"
            )
        native_identity = (
            opportunity.source_path,
            opportunity.line_number,
            opportunity.operator_native,
            opportunity.native_mutant_key,
        )
        if native_identity in native_identities:
            raise MutationContractError("duplicate mutation identity in native enumeration")
        native_identities.add(native_identity)
        if language is not None and anchor_sha is not None:
            identity = MutationIdentity.from_opportunity(language, anchor_sha, opportunity)
            if identity in identities:
                raise MutationContractError("duplicate mutation identity in native enumeration")
            identities.add(identity)
        validated.append(opportunity)
    return tuple(validated)


def select_mutation_target(
    catalog: OperatorCatalog,
    opportunities: Sequence[MutationOpportunity],
    coverage: FrozenCoverage,
    scopes: ScopeFileSets,
    *,
    language: str | None = None,
    anchor_sha: str | None = None,
) -> MutationTarget:
    """Select the smallest deterministic target satisfying the pilot protocol."""
    validated = validate_mutation_opportunities(
        catalog,
        opportunities,
        language=language,
        anchor_sha=anchor_sha,
    )
    full_paths = set(scopes.paths_by_window["full"])
    covered_by_source: dict[str, list[MutationOpportunity]] = {}
    for opportunity in validated:
        if opportunity.source_path not in full_paths:
            raise MutationTargetSelectionError(
                f"opportunity source is absent from full scope: {opportunity.source_path}"
            )
        if opportunity.covered_by_baseline != coverage.covers(
            opportunity.source_path,
            opportunity.line_number,
        ):
            raise MutationContractError(
                "opportunity covered_by_baseline disagrees with frozen coverage"
            )
        if opportunity.covered_by_baseline:
            covered_by_source.setdefault(opportunity.source_path, []).append(opportunity)

    if not covered_by_source:
        raise MutationTargetSelectionError("no covered mutation opportunity exists in full scope")

    grouped_paths: dict[str, list[str]] = {window: [] for window in WINDOWS}
    for source_path in sorted(covered_by_source):
        grouped_paths[scopes.first_window_for(source_path)].append(source_path)

    recent_paths = grouped_paths["3"]
    if not recent_paths:
        raise MutationTargetSelectionError(
            "no covered mutation opportunity exists in the 3-month scope"
        )
    old_group = next((window for window in _TARGET_GROUP_ORDER if grouped_paths[window]), None)
    if old_group is None:
        raise MutationTargetSelectionError(
            "no covered mutation opportunity exists outside the 3-month scope"
        )

    selected = {recent_paths[0], grouped_paths[old_group][0]}
    required_families = {
        opportunity.operator_family
        for source_opportunities in covered_by_source.values()
        for opportunity in source_opportunities
    }
    represented_families = _represented_families(selected, covered_by_source)
    for source_path in sorted(covered_by_source):
        if required_families.issubset(represented_families):
            break
        source_families = {
            opportunity.operator_family for opportunity in covered_by_source[source_path]
        }
        if source_families.difference(represented_families):
            selected.add(source_path)
            represented_families.update(source_families)

    if not required_families.issubset(represented_families):
        raise MutationTargetSelectionError("mutation target cannot represent every covered family")
    return MutationTarget(tuple(sorted(selected)))


def _represented_families(
    source_paths: set[str],
    covered_by_source: Mapping[str, Sequence[MutationOpportunity]],
) -> set[str]:
    return {
        opportunity.operator_family
        for source_path in source_paths
        for opportunity in covered_by_source[source_path]
    }


def _require_nonempty_string(value: object, label: str) -> None:
    if not isinstance(value, str) or not value:
        raise MutationContractError(f"{label} must be a non-empty string")


def _require_repo_path(value: object, label: str) -> None:
    if not isinstance(value, str) or not is_relative_posix_path(value):
        raise MutationContractError(f"{label} must be a relative POSIX path")


def _require_artifact_path(value: object, label: str) -> None:
    _require_repo_path(value, label)
