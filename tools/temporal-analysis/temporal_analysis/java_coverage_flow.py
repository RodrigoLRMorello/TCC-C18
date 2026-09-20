"""Reusable Java coverage services for the pilot's first integrated flow.

This module deliberately exposes no command-line entry point.  It composes the
JaCoCo adapter, immutable evidence store, OCI executor, CSV projections, and
partial report so later CLI stages can reuse the same operations.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

from temporal_analysis.artifacts import ArtifactStore, AttemptRecovery, RecoveryDisposition
from temporal_analysis.csv_contracts import CsvContractError, WINDOWS, validate_csv_records
from temporal_analysis.path_validation import is_relative_posix_path
from temporal_analysis.jacoco import (
    JACOCO_VERSION,
    JacocoAdapterError,
    JacocoClassMapping,
    JacocoCoverageContext,
    build_jacoco_coverage_inventory,
    jacoco_maven_command,
    map_jacoco_source_classes,
    materialize_jacoco_filter,
    normalize_jacoco_report,
    write_jacoco_mapping,
)
from temporal_analysis.oci_executor import NativeExecution, OciEnvironment
from temporal_analysis.report import PartialReport, generate_partial_report


class JavaCoverageFlowError(RuntimeError):
    """Raised when the integrated Java coverage flow cannot preserve its contract."""


class OciExecutor(Protocol):
    """The minimal OCI operation shared by production and test executors."""

    def execute(
        self,
        *,
        artifacts: ArtifactStore,
        attempt_path: str,
        checkout_path: Path,
        environment: OciEnvironment,
    ) -> NativeExecution:
        """Execute the immutable attempt recorded at ``attempt_path``."""


@dataclass(frozen=True)
class JavaCoverageQualification:
    """Validated JaCoCo mapping and executable-line inventory for one unit."""

    unit_id: str
    anchor_sha: str
    source_paths: tuple[str, ...]
    mappings: tuple[JacocoClassMapping, ...]
    inventory: Mapping[str, object]


@dataclass(frozen=True)
class JavaCoverageCondition:
    """One prepared Java/JaCoCo coverage condition outside the public CLI."""

    condition_id: str
    unit_id: str
    anchor_sha: str
    window: str
    mappings: tuple[JacocoClassMapping, ...]
    inventory: Mapping[str, object]
    mapping_path: str
    filter_config_path: str
    inventory_path: str
    attempt_path: str
    raw_artifact_path: str
    manifest_path: str
    tool_profile_id: str


@dataclass(frozen=True)
class JavaCoverageRun:
    """Reconstructible CSV projections from a set of prepared conditions."""

    conditions: tuple[JavaCoverageCondition, ...]
    coverage_records: tuple[dict[str, object], ...]


def qualify_java_coverage(
    report_path: Path,
    *,
    source_paths: Sequence[str],
    source_roots: Sequence[str],
    unit_id: str,
    anchor_sha: str,
    raw_artifact_path: str,
) -> JavaCoverageQualification:
    """Validate one JaCoCo baseline and retain the facts needed by preparation."""
    mappings = map_jacoco_source_classes(report_path, source_paths, source_roots)
    inventory = build_jacoco_coverage_inventory(
        report_path,
        mappings,
        unit_id=unit_id,
        anchor_sha=anchor_sha,
        raw_artifact_path=raw_artifact_path,
    )
    return JavaCoverageQualification(
        unit_id=unit_id,
        anchor_sha=anchor_sha,
        source_paths=tuple(sorted(source_paths)),
        mappings=mappings,
        inventory=inventory,
    )


def derive_jacoco_coverage_from_full(
    full_records: Sequence[Mapping[str, object]],
    source_paths: Sequence[str],
) -> tuple[dict[str, object], ...]:
    """Select an expected restricted coverage view from an official ``full`` result.

    The returned rows keep the full condition's provenance intentionally.  They
    are an in-memory comparator input, not a result for a restricted attempt.
    """
    selected_paths = tuple(sorted(set(source_paths)))
    if not selected_paths or any(not is_relative_posix_path(path) for path in selected_paths):
        raise JavaCoverageFlowError("derived coverage requires non-empty source paths")

    records = tuple(dict(record) for record in full_records)
    if not records:
        raise JavaCoverageFlowError("cannot derive coverage from an empty full result")
    try:
        validate_csv_records("coverage-results", records)
    except CsvContractError as error:
        raise JavaCoverageFlowError(f"full coverage result is invalid: {error}") from error
    if any(record.get("window") != "full" for record in records):
        raise JavaCoverageFlowError("coverage derivation requires only full-window records")

    by_path = {record.get("source_path"): record for record in records}
    if len(by_path) != len(records):
        raise JavaCoverageFlowError("full coverage result repeats a source path")
    missing = sorted(set(selected_paths).difference(by_path))
    if missing:
        raise JavaCoverageFlowError(
            "derived coverage scope is absent from full result: " + ", ".join(missing)
        )
    return tuple(dict(by_path[source_path]) for source_path in selected_paths)


class JavaCoverageFlow:
    """Coordinate prepared JaCoCo conditions without adding a temporary CLI."""

    def __init__(
        self,
        *,
        artifacts: ArtifactStore,
        executor: OciExecutor,
        checkout_path: Path,
        environment: OciEnvironment,
    ) -> None:
        self.artifacts = artifacts
        self.executor = executor
        self.checkout_path = checkout_path
        self.environment = environment

    def consolidate(
        self,
        qualification: JavaCoverageQualification,
        *,
        condition_ids: Mapping[str, str],
        scoped_source_paths: Mapping[str, Sequence[str]],
        manifest_path: str,
        tool_profile_id: str,
    ) -> tuple[JavaCoverageCondition, ...]:
        """Materialize immutable mappings, filters, and inventories for five windows."""
        windows = _validate_window_inputs(condition_ids, scoped_source_paths)
        mappings_by_source = _mappings_by_source(qualification.mappings)
        all_sources = frozenset(qualification.source_paths)
        if set(scoped_source_paths["full"]) != all_sources:
            raise JavaCoverageFlowError("full coverage scope must contain the qualified Java inventory")
        conditions: list[JavaCoverageCondition] = []

        for window in windows:
            source_paths = tuple(sorted(set(scoped_source_paths[window])))
            if not source_paths or not set(source_paths).issubset(all_sources):
                raise JavaCoverageFlowError(
                    f"window {window} has sources outside the qualified Java inventory"
                )
            mappings = tuple(
                mapping
                for source_path in source_paths
                for mapping in mappings_by_source[source_path]
            )
            condition_id = condition_ids[window]
            attempt_path = f"conditions/{condition_id}/attempts/attempt-1"
            mapping_path = f"filters/{condition_id}-mapping.json"
            filter_path = f"filters/{condition_id}.xml"
            inventory_path = f"inventories/{condition_id}-coverage.json"
            inventory = _scoped_inventory(qualification.inventory, source_paths)

            write_jacoco_mapping(self.artifacts, mapping_path, mappings)
            materialize_jacoco_filter(self.artifacts, filter_path, mappings)
            self.artifacts.write_immutable_json(
                inventory_path,
                inventory,
                "coverage-inventory",
            )
            conditions.append(
                JavaCoverageCondition(
                    condition_id=condition_id,
                    unit_id=qualification.unit_id,
                    anchor_sha=qualification.anchor_sha,
                    window=window,
                    mappings=mappings,
                    inventory=inventory,
                    mapping_path=mapping_path,
                    filter_config_path=filter_path,
                    inventory_path=inventory_path,
                    attempt_path=attempt_path,
                    raw_artifact_path=f"{attempt_path}/raw/jacoco.xml",
                    manifest_path=manifest_path,
                    tool_profile_id=tool_profile_id,
                )
            )

        result = tuple(conditions)
        self.artifacts.rebuild_csv(
            "tool-scope-mappings",
            _mapping_records(result),
            condition_order=tuple(condition.condition_id for condition in result),
        )
        return result

    def run(self, conditions: Sequence[JavaCoverageCondition]) -> JavaCoverageRun:
        """Execute pending conditions once, normalize them, and rebuild projections."""
        prepared = _validated_conditions(conditions)
        coverage_records: list[dict[str, object]] = []
        run_records: list[dict[str, object]] = []
        for condition in prepared:
            coverage_records.extend(self._run_condition(condition))
            run_records.append(_pilot_run_record(self.artifacts, condition))

        condition_order = tuple(condition.condition_id for condition in prepared)
        self.artifacts.rebuild_csv("pilot-runs", run_records, condition_order=condition_order)
        self.artifacts.rebuild_csv(
            "coverage-results",
            coverage_records,
            condition_order=condition_order,
        )
        return JavaCoverageRun(prepared, tuple(coverage_records))

    def report(
        self,
        manifest_path: Path,
        *,
        checked_at_utc: datetime | None = None,
    ) -> PartialReport:
        """Generate the existing offline partial report from preserved projections."""
        return generate_partial_report(
            manifest_path,
            self.artifacts.root,
            checked_at_utc=checked_at_utc,
        )

    def _run_condition(self, condition: JavaCoverageCondition) -> tuple[dict[str, object], ...]:
        result_path = f"{condition.attempt_path}/result.json"
        if not self.artifacts.path(result_path).exists():
            attempt_path = f"{condition.attempt_path}/attempt.json"
            if not self.artifacts.path(attempt_path).exists():
                self.artifacts.write_attempt(condition.attempt_path, _attempt_document(condition, self.environment))
                self.executor.execute(
                    artifacts=self.artifacts,
                    attempt_path=condition.attempt_path,
                    checkout_path=self.checkout_path,
                    environment=self.environment,
                )
        else:
            outcome = AttemptRecovery(self.artifacts).inspect(
                condition.attempt_path,
                is_container_active=lambda _: False,
            )
            if outcome.disposition != RecoveryDisposition.REUSE_RESULT:
                raise JavaCoverageFlowError(
                    f"condition {condition.condition_id} cannot be reused: {outcome.message}"
                )

        result = self._seal_and_read_result(condition)
        if result["result_status"] != "completed":
            return ()
        try:
            return normalize_jacoco_report(
                self.artifacts.path(condition.raw_artifact_path),
                condition.mappings,
                condition.inventory,
                JacocoCoverageContext(
                    condition_id=condition.condition_id,
                    attempt_number=1,
                    unit_id=condition.unit_id,
                    anchor_sha=condition.anchor_sha,
                    window=condition.window,
                    raw_artifact_path=condition.raw_artifact_path,
                ),
            )
        except JacocoAdapterError as error:
            raise JavaCoverageFlowError(
                f"cannot normalize condition {condition.condition_id}: {error}"
            ) from error

    def _seal_and_read_result(self, condition: JavaCoverageCondition) -> Mapping[str, object]:
        result_path = f"{condition.attempt_path}/result.json"
        if self.artifacts.path(result_path).exists():
            return self.artifacts.read_result(condition.attempt_path)

        receipt = self.artifacts.read_native_exit(condition.attempt_path)
        expected_codes = _expected_exit_codes(receipt["command"])
        exit_code = receipt["native_exit_code"]
        assert isinstance(exit_code, int)
        result_status = "completed" if exit_code in expected_codes else "failed-tool"
        reason_code = None if result_status == "completed" else f"native-exit-{exit_code}"
        message = (
            "The native JaCoCo command completed with an expected exit code."
            if result_status == "completed"
            else "The native JaCoCo command returned an unexpected exit code."
        )
        started = receipt["started_at_utc"]
        completed = receipt["completed_at_utc"]
        assert isinstance(started, str) and isinstance(completed, str)
        raw_paths = receipt["raw_artifact_paths"]
        assert isinstance(raw_paths, list)
        result = {
            "condition_id": condition.condition_id,
            "attempt_number": 1,
            "result_status": result_status,
            "reason_code": reason_code,
            "message": message,
            "started_at_utc": started,
            "completed_at_utc": completed,
            "execution_duration_seconds": _duration_seconds(started, completed),
            "native_exit_code": exit_code,
            "raw_artifact_paths": raw_paths,
            "retry_reason": None,
        }
        self.artifacts.write_result(condition.attempt_path, result)
        return self.artifacts.read_result(condition.attempt_path)


def _validate_window_inputs(
    condition_ids: Mapping[str, str],
    scoped_source_paths: Mapping[str, Sequence[str]],
) -> tuple[str, ...]:
    expected = set(WINDOWS)
    if set(condition_ids) != expected or set(scoped_source_paths) != expected:
        raise JavaCoverageFlowError("conditions and scopes must define full, 3, 6, 9, and 12")
    for window in WINDOWS:
        identifier = condition_ids[window]
        if not isinstance(identifier, str) or not identifier:
            raise JavaCoverageFlowError(f"window {window} has an invalid condition ID")
        source_paths = scoped_source_paths[window]
        if isinstance(source_paths, (str, bytes)) or not all(
            is_relative_posix_path(path) for path in source_paths
        ):
            raise JavaCoverageFlowError(f"window {window} has invalid source paths")
        if len(tuple(source_paths)) != len(set(source_paths)):
            raise JavaCoverageFlowError(f"window {window} repeats a source path")
    if len(set(condition_ids.values())) != len(WINDOWS):
        raise JavaCoverageFlowError("condition IDs must be unique")

    scopes = {window: set(scoped_source_paths[window]) for window in WINDOWS}
    if any(not scope for scope in scopes.values()):
        raise JavaCoverageFlowError("each coverage window must select at least one source file")
    for narrower, wider in (("3", "6"), ("6", "9"), ("9", "12"), ("12", "full")):
        if not scopes[narrower].issubset(scopes[wider]):
            raise JavaCoverageFlowError(f"coverage scope {narrower} is not contained in {wider}")
    return tuple(WINDOWS)


def _mappings_by_source(
    mappings: Sequence[JacocoClassMapping],
) -> dict[str, tuple[JacocoClassMapping, ...]]:
    result: dict[str, list[JacocoClassMapping]] = {}
    for mapping in mappings:
        result.setdefault(mapping.source_path, []).append(mapping)
    return {source_path: tuple(items) for source_path, items in result.items()}


def _scoped_inventory(
    inventory: Mapping[str, object],
    source_paths: Sequence[str],
) -> dict[str, object]:
    files = inventory["files"]
    assert isinstance(files, list)
    selected = set(source_paths)
    return {
        **inventory,
        "files": [file for file in files if file["source_path"] in selected],
    }


def _mapping_records(
    conditions: Sequence[JavaCoverageCondition],
) -> tuple[dict[str, object], ...]:
    return tuple(
        {
            "condition_id": condition.condition_id,
            "unit_id": condition.unit_id,
            "language": "java",
            "track": "coverage",
            "tool": "jacoco",
            "tool_version": JACOCO_VERSION,
            "window": condition.window,
            "source_path": mapping.source_path,
            "track_scope_status": "applicable",
            "native_entity_type": "class",
            "native_entity": mapping.class_name,
            "mapping_relationship": "direct",
            "mapping_status": "mapped",
            "mapping_reason": None,
            "provenance": None,
            "filter_config_path": condition.filter_config_path,
        }
        for condition in conditions
        for mapping in condition.mappings
    )


def _validated_conditions(
    conditions: Sequence[JavaCoverageCondition],
) -> tuple[JavaCoverageCondition, ...]:
    prepared = tuple(conditions)
    if not prepared or any(not isinstance(item, JavaCoverageCondition) for item in prepared):
        raise JavaCoverageFlowError("run requires prepared Java coverage conditions")
    identifiers = tuple(condition.condition_id for condition in prepared)
    if len(set(identifiers)) != len(identifiers):
        raise JavaCoverageFlowError("prepared Java coverage conditions repeat a condition ID")
    windows = tuple(condition.window for condition in prepared)
    if "full" in windows and windows[0] != "full":
        raise JavaCoverageFlowError("full Java coverage must execute before restricted windows")
    return prepared


def _attempt_document(
    condition: JavaCoverageCondition,
    environment: OciEnvironment,
) -> dict[str, object]:
    return {
        "condition_id": condition.condition_id,
        "attempt_number": 1,
        "manifest_path": condition.manifest_path,
        "mapping_path": condition.mapping_path,
        "filter_config_path": condition.filter_config_path,
        "tool_profile_id": condition.tool_profile_id,
        "command": jacoco_maven_command(),
        "image_digest": environment.image_digest,
        "container_name": f"temporal-analysis-{condition.condition_id}",
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(timespec="microseconds").replace(
            "+00:00", "Z"
        ),
    }


def _expected_exit_codes(command: object) -> tuple[int, ...]:
    if not isinstance(command, Mapping):
        raise JavaCoverageFlowError("recorded command is not an object")
    values = command.get("expected_exit_codes")
    if not isinstance(values, list) or not all(isinstance(value, int) for value in values):
        raise JavaCoverageFlowError("recorded command has invalid expected exit codes")
    return tuple(values)


def _duration_seconds(started: str, completed: str) -> float:
    start = datetime.fromisoformat(started.replace("Z", "+00:00"))
    finish = datetime.fromisoformat(completed.replace("Z", "+00:00"))
    duration = (finish - start).total_seconds()
    if duration < 0:
        raise JavaCoverageFlowError("native receipt completion precedes its start")
    return duration


def _pilot_run_record(
    artifacts: ArtifactStore,
    condition: JavaCoverageCondition,
) -> dict[str, object]:
    result = artifacts.read_result(condition.attempt_path)
    return {
        "condition_id": condition.condition_id,
        "unit_id": condition.unit_id,
        "language": "java",
        "track": "coverage",
        "tool": "jacoco",
        "tool_version": JACOCO_VERSION,
        "window": condition.window,
        "attempt_number": result["attempt_number"],
        "result_status": result["result_status"],
        "retry_reason": result["retry_reason"],
        "started_at_utc": result["started_at_utc"],
        "completed_at_utc": result["completed_at_utc"],
        "execution_duration_seconds": result["execution_duration_seconds"],
        "native_exit_code": result["native_exit_code"],
        "result_path": f"{condition.attempt_path}/result.json",
    }
