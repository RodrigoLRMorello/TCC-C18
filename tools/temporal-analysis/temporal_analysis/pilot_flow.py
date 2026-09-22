"""Services of the stages that qualify, consolidate and execute one unit (plan, Sections 4 to 6).

The commands of the coordinator call these functions, and so does the integration test of the
first complete flow: the pilot has one path, not an experimental one beside it. Nothing here
decides `go`, writes a manifest or reaches the network. Every tool call goes through the
container executor, and a resumed flow reuses what is preserved instead of running the tool
again; only a folder without evidence may start a container.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from temporal_analysis.artifacts import (
    ATTEMPT_RECORD,
    RAW_FOLDER,
    RECEIPT_RECORD,
    RESULT_RECORD,
    ArtifactsRoot,
)
from temporal_analysis.attempt_recovery import build_result
from temporal_analysis.coverage_results import (
    Baseline,
    ConditionContext,
    CoverageAdapter,
    CoverageError,
    CoverageUnit,
    FileCoverage,
    check_suite_passed,
    coverage_rows,
)
from temporal_analysis.csv_contracts import TOOL_SCOPE_MAPPINGS, WINDOWS
from temporal_analysis.csv_documents import format_timestamp, serialize_csv
from temporal_analysis.document_rules import condition_id_for
from temporal_analysis.json_documents import InvalidDocumentError
from temporal_analysis.oci_executor import (
    ExecutionRequest,
    container_is_active,
    execute,
    preserve_execution,
)
from temporal_analysis.temporal_scopes import EVIDENCE_FILE, SCOPES_FILE, preserve_scopes

CONTAINER_PREFIX = "tcc-c18"
# Plan, Section 4.1: the qualification stages this flow writes evidence for.
BASELINE_STAGE = "coverage"
PROBE_STAGE = "scope-mapping"
SCOPES_STAGE = "history-scopes"
FILTER_FILE = "filter.txt"
SCOPE_FILE = "scope.txt"
MAPPING_FILE = "tool-scope-mappings.csv"
INVENTORY_FILE = "coverage.json"
# Plan, Section 4.3: the tool ran and produced no valid native result, so the status is not
# `invalid`; a suite that fails is the tool failing, not evidence that broke a rule.
TOOL_FAILURE_CODES = frozenset({"suite-failed"})


class FlowError(Exception):
    """A flow that stops and waits for a human decision (plan, Sections 4.3 and 4.4)."""


@dataclass(frozen=True)
class Environment:
    """The frozen environment of a unit and the snapshot of the anchor the container copies."""

    environment_id: str
    image_digest: str
    user: str
    network: str
    locale: str
    timezone: str
    repository: Path

    @classmethod
    def of(cls, document: Mapping[str, Any], repository: Path) -> Environment:
        """Read an environment of the manifest; the digest is the one recorded there."""
        return cls(
            environment_id=document["environment_id"],
            image_digest=document["image_digest"],
            user=document["user"],
            network=document["network"],
            locale=document["locale"],
            timezone=document["timezone"],
            repository=repository,
        )

    @property
    def isolation(self) -> dict[str, str]:
        """The isolation flags the executor applies (plan, Section 5)."""
        return {
            "user": self.user,
            "network": self.network,
            "locale": self.locale,
            "timezone": self.timezone,
        }


@dataclass(frozen=True)
class Attempt:
    """One attempt after the flow reached its single result."""

    folder: Path
    action: str
    ran_tool: bool
    record: Mapping[str, Any]
    result: Mapping[str, Any]
    payload: Any = None

    @property
    def completed(self) -> bool:
        return self.result["result_status"] == "completed"


@dataclass(frozen=True)
class Qualification:
    """What the qualification of a coverage unit proved and preserved."""

    unit_id: str
    inventory: Mapping[str, Any]
    inventory_path: str
    entity_map: Any
    probe_target: str
    probe_results: tuple[FileCoverage, ...]
    baseline: Attempt
    probe: Attempt
    evidence_paths: tuple[str, ...]


@dataclass(frozen=True)
class Consolidation:
    """The five windows of a unit, materialized as filters, mappings and conditions."""

    unit_id: str
    prepared_unit: Mapping[str, Any]
    conditions: tuple[Mapping[str, Any], ...]
    mappings: Mapping[str, Any]
    rows: tuple[Mapping[str, Any], ...]


@dataclass(frozen=True)
class ConditionRun:
    """One condition of the manifest after the flow ran or recovered its attempt."""

    condition_id: str
    window: str
    attempt: Attempt
    results: tuple[FileCoverage, ...]
    rows: tuple[Mapping[str, Any], ...]
    raw_artifact_path: str | None

    @property
    def ran_tool(self) -> bool:
        return self.attempt.ran_tool


def qualify_coverage(
    docker: Callable[..., Any],
    root: ArtifactsRoot,
    *,
    unit: CoverageUnit,
    environment: Environment,
    adapter: CoverageAdapter,
    profile: Mapping[str, Any],
    manifest_path: str,
    now: datetime,
) -> Qualification:
    """Prove the tool over the whole unit and then over one file (plan, Section 6.5).

    The baseline gives the inventory that every window is reconciled against; the probe runs
    the same command restricted to the smallest covered file of the three-month window, so the
    filter is proved before any official condition exists.
    """
    baseline_key = unit.qualification_key(BASELINE_STAGE)
    baseline_folder = root.qualification_attempt(baseline_key, 1)
    report_path = root.relative(baseline_folder / RAW_FOLDER / adapter.native_report)
    # A tool that only measures what it is pointed at needs the roots of the unit; one that
    # instruments everything it loads needs nothing, and then the baseline has no filter.
    scope_text = adapter.baseline_scope(unit)
    scope_file = None if scope_text is None else root.write_text(
        root.relative(baseline_folder / SCOPE_FILE), scope_text
    )

    def qualify(raw: Path, expected: Sequence[str]) -> Baseline:
        evidence = adapter.read_evidence(raw, expected)
        check_suite_passed(evidence.suite)
        return adapter.qualify(
            evidence, unit, tool_version=profile["tool_version"], raw_artifact_path=report_path
        )

    baseline = _attempt(
        docker,
        root,
        baseline_folder,
        identity={"qualification_key": baseline_key},
        manifest_path=manifest_path,
        mapping_path=None,
        filter_config_path=None if scope_file is None else root.relative(scope_file),
        tool_profile_id=profile["tool_profile_id"],
        command=profile["baseline_command"],
        environment=environment,
        filter_file=scope_file,
        normalize=qualify,
        now=now,
    )
    if not baseline.completed:
        raise FlowError(f"the baseline of {unit.unit_id} is {baseline.result['result_status']}: "
                        f"{baseline.result['message']}")
    inventory = baseline.payload.inventory
    entity_map = baseline.payload.entity_map
    inventory_path = f"inventories/{unit.unit_id}/{INVENTORY_FILE}"
    root.write_json(inventory_path, dict(inventory), "coverage-inventory")

    target = adapter.probe_target(unit.scopes, inventory)
    probe_key = unit.qualification_key(PROBE_STAGE)
    probe_folder = root.qualification_attempt(probe_key, 1)
    mapping = adapter.map_window(entity_map, [target])
    filter_path = root.write_text(
        root.relative(probe_folder / FILTER_FILE), mapping.filter_text
    )
    probe = _attempt(
        docker,
        root,
        probe_folder,
        identity={"qualification_key": probe_key},
        manifest_path=manifest_path,
        mapping_path=None,
        filter_config_path=root.relative(filter_path),
        tool_profile_id=profile["tool_profile_id"],
        command=profile["restricted_probe_command"],
        environment=environment,
        filter_file=filter_path,
        normalize=_normalizer(adapter, unit, mapping, inventory, filter_path),
        now=now,
    )
    if not probe.completed:
        raise FlowError(f"the restricted probe of {unit.unit_id} is "
                        f"{probe.result['result_status']}: {probe.result['message']}")
    check_probe(target, probe.payload, inventory)
    evidence_paths = (
        *baseline.result["raw_artifact_paths"],
        *probe.result["raw_artifact_paths"],
        *([] if scope_file is None else [root.relative(scope_file)]),
        root.relative(filter_path),
        inventory_path,
    )
    return Qualification(
        unit_id=unit.unit_id,
        inventory=inventory,
        inventory_path=inventory_path,
        entity_map=entity_map,
        probe_target=target,
        probe_results=tuple(probe.payload),
        baseline=baseline,
        probe=probe,
        evidence_paths=tuple(sorted(evidence_paths)),
    )


def consolidate_coverage(
    root: ArtifactsRoot,
    *,
    unit: CoverageUnit,
    qualification: Qualification,
    adapter: CoverageAdapter,
    profile: Mapping[str, Any],
    environment: Environment,
) -> Consolidation:
    """Materialize the five windows of a unit: scopes, filters, mapping and conditions.

    The mapping and the filters are preserved evidence: a repeated consolidation writes the
    same bytes, and the conditions point to the files that were written here, never to a
    filter regenerated at execution time.
    """
    folder = root.preflight_unit(unit.language, unit.candidate_rank, unit.qualification_subject)
    preserve_scopes(root, folder, unit.scopes)
    conditions, mappings, rows = [], {}, []
    for window in WINDOWS:
        identifier = condition_id_for(unit.unit_id, "coverage", adapter.tool, window)
        mapping = adapter.map_window(qualification.entity_map, unit.scopes.windows[window])
        filter_path = root.relative(
            root.write_text(f"filters/{identifier}.txt", mapping.filter_text)
        )
        context = ConditionContext(
            condition_id=identifier,
            attempt_number=1,
            unit_id=unit.unit_id,
            language=unit.language,
            tool=adapter.tool,
            tool_version=profile["tool_version"],
            anchor_sha=unit.anchor_sha,
            window=window,
        )
        rows += adapter.mapping_rows(context, mapping, filter_path)
        mappings[identifier] = mapping
        conditions.append({
            "condition_id": identifier,
            "unit_id": unit.unit_id,
            "language": unit.language,
            "role": unit.role,
            "track": "coverage",
            "tool": adapter.tool,
            "tool_version": profile["tool_version"],
            "window": window,
            "environment_id": environment.environment_id,
            "tool_profile_id": profile["tool_profile_id"],
            "mapping_path": root.relative(folder / MAPPING_FILE),
            "filter_config_path": filter_path,
            "command": profile["run_command"],
            "inventory_path": qualification.inventory_path,
        })
    root.write_text(root.relative(folder / MAPPING_FILE), serialize_csv(TOOL_SCOPE_MAPPINGS, rows))
    prepared_unit = {
        "unit_id": unit.unit_id,
        "scopes_path": root.relative(folder / SCOPES_FILE),
        "mapping_path": root.relative(folder / MAPPING_FILE),
        "evidence_path": root.relative(folder / EVIDENCE_FILE),
        "coverage_inventory_path": qualification.inventory_path,
    }
    return Consolidation(
        unit_id=unit.unit_id,
        prepared_unit=prepared_unit,
        conditions=tuple(conditions),
        mappings=mappings,
        rows=tuple(rows),
    )


def run_condition(
    docker: Callable[..., Any],
    root: ArtifactsRoot,
    *,
    condition: Mapping[str, Any],
    unit: CoverageUnit,
    environment: Environment,
    adapter: CoverageAdapter,
    qualification: Qualification,
    mapping: Any,
    manifest_path: str,
    now: datetime,
    attempt_number: int = 1,
) -> ConditionRun:
    """Run one condition of the locked manifest, or recover the attempt it left behind."""
    folder = root.condition_attempt(condition["condition_id"], attempt_number)
    filter_path = root.file(condition["filter_config_path"])
    if not filter_path.is_file():
        raise FlowError(f"{condition['filter_config_path']} was not materialized")
    context = ConditionContext(
        condition_id=condition["condition_id"],
        attempt_number=attempt_number,
        unit_id=condition["unit_id"],
        language=condition["language"],
        tool=condition["tool"],
        tool_version=condition["tool_version"],
        anchor_sha=unit.anchor_sha,
        window=condition["window"],
    )
    attempt = _attempt(
        docker,
        root,
        folder,
        identity={"condition_id": condition["condition_id"]},
        manifest_path=manifest_path,
        mapping_path=condition["mapping_path"],
        filter_config_path=condition["filter_config_path"],
        tool_profile_id=condition["tool_profile_id"],
        command=condition["command"],
        environment=environment,
        filter_file=filter_path,
        normalize=_normalizer(
            adapter, unit, mapping, qualification.inventory, filter_path
        ),
        now=now,
        attempt_number=attempt_number,
    )
    results = tuple(attempt.payload or ())
    raw_artifact_path = (
        root.relative(folder / RAW_FOLDER / adapter.native_report) if results else None
    )
    rows = coverage_rows(context, results, raw_artifact_path) if results else []
    return ConditionRun(
        condition_id=condition["condition_id"],
        window=condition["window"],
        attempt=attempt,
        results=results,
        rows=tuple(rows),
        raw_artifact_path=raw_artifact_path,
    )


def run_unit_coverage(
    docker: Callable[..., Any],
    root: ArtifactsRoot,
    *,
    manifest: Mapping[str, Any],
    manifest_path: str,
    unit: CoverageUnit,
    environment: Environment,
    adapter: CoverageAdapter,
    qualification: Qualification,
    consolidation: Consolidation,
    now: datetime,
) -> list[ConditionRun]:
    """Run the coverage conditions of one unit, in the order of the manifest."""
    runs = []
    for condition in manifest["conditions"]:
        if condition["unit_id"] != unit.unit_id or condition["track"] != "coverage":
            continue
        mapping = consolidation.mappings.get(condition["condition_id"])
        if mapping is None:
            raise FlowError(f"{condition['condition_id']} has no consolidated mapping")
        runs.append(run_condition(
            docker,
            root,
            condition=condition,
            unit=unit,
            environment=environment,
            adapter=adapter,
            qualification=qualification,
            mapping=mapping,
            manifest_path=manifest_path,
            now=now,
        ))
    return runs


def check_probe(
    target: str, results: Sequence[FileCoverage], inventory: Mapping[str, Any]
) -> None:
    """The restricted probe must measure the file exactly as the baseline measured it.

    Proposal, Section 4.3: restricting the instrumentation cannot change what the same suite
    executes, so a probe that disagrees with the baseline did not restrict what it claims.
    """
    measured = next((result for result in results if result.source_path == target), None)
    if measured is None:
        raise FlowError(f"the probe did not measure {target}")
    file = next(item for item in inventory["files"] if item["source_path"] == target)
    expected = (len(file["eligible_line_numbers"]), len(file["covered_line_numbers"]))
    if (measured.eligible_lines, measured.covered_lines) != expected:
        raise FlowError(
            f"the probe of {target} measured {measured.covered_lines}/{measured.eligible_lines} "
            f"lines and the baseline measured {expected[1]}/{expected[0]}"
        )


def coverage_dataset_rows(runs: Sequence[ConditionRun]) -> list[Mapping[str, Any]]:
    """Rows of coverage-results from the runs, rebuilt from preserved artifacts alone."""
    return [row for run in runs for row in run.rows]


def _normalizer(
    adapter: CoverageAdapter,
    unit: CoverageUnit,
    mapping: Any,
    inventory: Mapping[str, Any],
    filter_path: Path,
) -> Callable[[Path, Sequence[str]], list[FileCoverage]]:
    """Normalize a restricted run after proving that it used the registered filter."""

    def normalize(raw: Path, expected: Sequence[str]) -> list[FileCoverage]:
        adapter.check_filter(filter_path.read_bytes(), mapping)
        evidence = adapter.read_evidence(raw, expected)
        check_suite_passed(evidence.suite)
        return adapter.normalize(evidence, mapping, inventory, unit)

    return normalize


def _attempt(
    docker: Callable[..., Any],
    root: ArtifactsRoot,
    folder: Path,
    *,
    identity: Mapping[str, Any],
    manifest_path: str,
    mapping_path: str | None,
    filter_config_path: str | None,
    tool_profile_id: str,
    command: Mapping[str, Any],
    environment: Environment,
    filter_file: Path | None,
    normalize: Callable[[Path, Sequence[str]], Any],
    now: datetime,
    attempt_number: int = 1,
) -> Attempt:
    """Take the one action Section 4.4 allows for this folder, and seal its result."""
    plan = root.plan_recovery(folder, lambda name: container_is_active(docker, name))
    if plan.action == "reuse-result":
        result = root.read_json(root.relative(folder / RESULT_RECORD), "result")
        payload = None
        if result["result_status"] == "completed":
            # Section 4.4: the rows are rebuilt from the preserved artifacts, never by running
            # the tool again.
            payload = normalize(folder / RAW_FOLDER, command["expected_artifacts"])
        record = root.read_json(root.relative(folder / ATTEMPT_RECORD), "attempt")
        return Attempt(folder, plan.action, False, record, result, payload)
    if plan.action != "start" and not plan.writes_result:
        # An active container or an unreadable result stops the flow; a human decides.
        raise FlowError(f"{root.relative(folder)}: {plan.reason}")
    if plan.action == "start":
        record = _record_attempt(
            root,
            folder,
            identity=identity,
            attempt_number=attempt_number,
            manifest_path=manifest_path,
            mapping_path=mapping_path,
            filter_config_path=filter_config_path,
            tool_profile_id=tool_profile_id,
            command=command,
            environment=environment,
            now=now,
        )
        outcome = execute(docker, ExecutionRequest(
            container_name=record["container_name"],
            image_digest=record["image_digest"],
            command=record["command"],
            environment=environment.isolation,
            repository=environment.repository,
            output_folder=folder / RAW_FOLDER,
            filter_file=filter_file,
        ))
        preserve_execution(root, folder, outcome)
    else:
        record = root.read_json(root.relative(folder / ATTEMPT_RECORD), "attempt")
    result, payload = _seal(root, folder, record, normalize=normalize)
    return Attempt(folder, plan.action, plan.action == "start", record, result, payload)


def _record_attempt(
    root: ArtifactsRoot,
    folder: Path,
    *,
    identity: Mapping[str, Any],
    attempt_number: int,
    manifest_path: str,
    mapping_path: str | None,
    filter_config_path: str | None,
    tool_profile_id: str,
    command: Mapping[str, Any],
    environment: Environment,
    now: datetime,
) -> Mapping[str, Any]:
    """Write attempt.json before the container exists (plan, Section 4.3)."""
    record = {
        **identity,
        "attempt_number": attempt_number,
        "manifest_path": manifest_path,
        "mapping_path": mapping_path,
        "filter_config_path": filter_config_path,
        "tool_profile_id": tool_profile_id,
        "command": dict(command),
        "image_digest": environment.image_digest,
        "container_name": _container_name(identity, attempt_number),
        "recorded_at_utc": format_timestamp(now),
    }
    root.write_json(root.relative(folder / ATTEMPT_RECORD), record, "attempt")
    return record


def _seal(
    root: ArtifactsRoot,
    folder: Path,
    record: Mapping[str, Any],
    *,
    normalize: Callable[[Path, Sequence[str]], Any],
) -> tuple[Mapping[str, Any], Any]:
    """Read the preserved evidence of the attempt and write its single result."""
    command = record["command"]
    raw = folder / RAW_FOLDER
    payload, receipt = None, None
    if not (folder / RECEIPT_RECORD).is_file():
        status, code, message = ("failed-technical", "no-receipt",
                                 "the native process left no receipt")
    else:
        try:
            receipt = root.read_json(root.relative(folder / RECEIPT_RECORD), "native-exit")
        except InvalidDocumentError:
            status, code, message = ("invalid", "unreadable-receipt",
                                     "the preserved receipt cannot be read")
    if receipt is not None:
        missing = [name for name in command["expected_artifacts"] if not (raw / name).is_file()]
        if receipt["native_exit_code"] not in command["expected_exit_codes"]:
            status, code = "failed-tool", "unexpected-exit-code"
            message = f"the native command ended with {receipt['native_exit_code']}"
        elif missing:
            status, code = "invalid", "missing-output"
            message = f"the attempt did not produce {missing}"
        else:
            try:
                payload = normalize(raw, command["expected_artifacts"])
            except CoverageError as error:
                status, code, message = _failure(error)
            else:
                status, code = "completed", None
                message = "the native artifacts were normalized"
    result = build_result(
        record,
        result_status=status,
        reason_code=code,
        message=message,
        receipt=receipt,
        raw_artifact_paths=_preserved(root, raw, command["expected_artifacts"]),
    )
    root.seal_result(folder, result)
    return result, payload


def _failure(error: CoverageError) -> tuple[str, str, str]:
    status = "failed-tool" if error.code in TOOL_FAILURE_CODES else "invalid"
    return status, error.code, error.message


def _preserved(root: ArtifactsRoot, raw: Path, expected: Sequence[str]) -> list[str]:
    return [root.relative(raw / name) for name in expected if (raw / name).is_file()]


def _container_name(identity: Mapping[str, Any], attempt_number: int) -> str:
    """A readable container name, unique in the root and safe as a slug."""
    if "condition_id" in identity:
        name = identity["condition_id"]
    else:
        key = identity["qualification_key"]
        name = (f"{key['language']}-{key['candidate_rank']}-{key['qualification_subject']}"
                f"-{key['stage']}")
    return f"{CONTAINER_PREFIX}-{name}-attempt-{attempt_number}"
