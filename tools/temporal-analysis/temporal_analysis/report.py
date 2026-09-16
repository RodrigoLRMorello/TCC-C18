"""Offline partial reporting for the temporal-analysis pilot."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from temporal_analysis.artifacts import ArtifactStore
from temporal_analysis.contracts import ContractValidationError, load_json, validate_document
from temporal_analysis.csv_contracts import (
    CSV_FILENAMES,
    CsvContractError,
    read_csv_records,
)
from temporal_analysis.path_validation import is_relative_posix_path


TRACK_COMBINATIONS = (
    ("java", "coverage"),
    ("java", "mutation"),
    ("java", "sfl"),
    ("python", "coverage"),
    ("python", "mutation"),
    ("python", "sfl"),
)

_MANIFEST_KINDS = {
    "preliminary": "manifest-preliminary",
    "qualified": "manifest-qualified",
    "locked": "manifest-locked",
}


@dataclass(frozen=True)
class ManifestEvidence:
    """The available manifest and its contract-validation outcome."""

    stage: str
    document: Mapping[str, object] | None
    status: str
    message: str
    evidence_path: str | None


@dataclass(frozen=True)
class DatasetEvidence:
    """The offline validation outcome of one persisted public dataset."""

    dataset: str
    filename: str
    records: tuple[dict[str, object], ...]
    status: str
    message: str


@dataclass(frozen=True)
class ConditionObservation:
    """One condition that is absent or represented by a recorded attempt."""

    condition_id: str
    unit_id: str
    language: str
    track: str
    window: str
    tool: str
    observed_status: str
    attempt_number: int | None
    result_path: str | None


@dataclass(frozen=True)
class TrackStatus:
    """The conservative partial state of one required language/track pair."""

    language: str
    track: str
    unit_id: str | None
    tool: str | None
    available_conditions: str
    status: str
    reason: str


@dataclass(frozen=True)
class PartialReport:
    """Paths and decision produced by the offline report core."""

    decision: str
    reason_code: str
    stage: str
    validation_results_path: Path
    summary_path: Path


def generate_partial_report(
    manifest_path: Path,
    artifacts_root: Path,
    *,
    checked_at_utc: datetime | None = None,
) -> PartialReport:
    """Write a conservative diagnostic without invoking native tools or Docker.

    This T08 core deliberately validates only evidence that is already local. It
    does not calculate aggregates, derive restricted runs, or apply cross-checks;
    those final-report responsibilities remain in T24.
    """
    artifacts = ArtifactStore(artifacts_root)
    checked_at = _checked_at(checked_at_utc)
    manifest = _read_manifest(manifest_path, artifacts)
    condition_order = _condition_order(manifest.document)
    datasets = _read_available_datasets(artifacts, condition_order)
    dataset_by_name = {dataset.dataset: dataset for dataset in datasets}
    observations = _condition_observations(
        manifest.document,
        dataset_by_name["pilot-runs"].records,
    )
    tracks = _track_statuses(manifest, observations)
    reason_code = _reason_code(manifest, datasets, observations)
    validation_records = _validation_records(
        manifest,
        datasets,
        observations,
        tracks,
        reason_code,
        artifacts,
        checked_at,
    )
    validation_path = artifacts.rebuild_csv(
        "validation-results",
        validation_records,
        condition_order=condition_order or _observed_condition_order(observations),
    )
    summary_path = artifacts.write_projection_text(
        "pilot-summary.md",
        _render_summary(
            manifest,
            datasets,
            observations,
            tracks,
            reason_code,
            artifacts,
        ),
    )
    return PartialReport(
        decision="no-go",
        reason_code=reason_code,
        stage=manifest.stage,
        validation_results_path=validation_path,
        summary_path=summary_path,
    )


def _checked_at(value: datetime | None) -> datetime:
    if value is None:
        return datetime.now(timezone.utc)
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("checked_at_utc must be timezone-aware")
    return value.astimezone(timezone.utc)


def _read_manifest(path: Path, artifacts: ArtifactStore) -> ManifestEvidence:
    evidence_path = _artifact_relative_path(path, artifacts)
    if not path.is_file():
        return ManifestEvidence(
            stage="unavailable",
            document=None,
            status="unavailable",
            message="The supplied manifest file does not exist.",
            evidence_path=evidence_path,
        )

    try:
        document = load_json(path)
    except (ContractValidationError, OSError) as error:
        return ManifestEvidence(
            stage="unavailable",
            document=None,
            status="invalid",
            message=f"The supplied manifest cannot be read: {error}",
            evidence_path=evidence_path,
        )

    if not isinstance(document, Mapping):
        return ManifestEvidence(
            stage="unavailable",
            document=None,
            status="invalid",
            message="The supplied manifest must be a JSON object.",
            evidence_path=evidence_path,
        )
    stage = document.get("stage")
    document_kind = _MANIFEST_KINDS.get(stage) if isinstance(stage, str) else None
    if document_kind is None:
        return ManifestEvidence(
            stage="unavailable",
            document=None,
            status="invalid",
            message="The supplied manifest does not declare a supported stage.",
            evidence_path=evidence_path,
        )

    try:
        validate_document(document, document_kind, document_path=path)
    except ContractValidationError as error:
        return ManifestEvidence(
            stage=stage,
            document=None,
            status="invalid",
            message=f"The {stage} manifest is invalid: {error}",
            evidence_path=evidence_path,
        )
    return ManifestEvidence(
        stage=stage,
        document=document,
        status="valid",
        message=f"The {stage} manifest is valid.",
        evidence_path=evidence_path,
    )


def _read_available_datasets(
    artifacts: ArtifactStore,
    condition_order: Sequence[str],
) -> tuple[DatasetEvidence, ...]:
    datasets: list[DatasetEvidence] = []
    for dataset, filename in CSV_FILENAMES.items():
        if dataset == "validation-results":
            continue
        path = artifacts.path(filename)
        if not path.is_file():
            datasets.append(
                DatasetEvidence(
                    dataset=dataset,
                    filename=filename,
                    records=(),
                    status="missing",
                    message="The dataset has not been materialized.",
                )
            )
            continue
        try:
            records = read_csv_records(
                path,
                dataset,
                condition_order=condition_order or None,
            )
        except (CsvContractError, OSError) as error:
            datasets.append(
                DatasetEvidence(
                    dataset=dataset,
                    filename=filename,
                    records=(),
                    status="invalid",
                    message=f"The dataset is invalid: {error}",
                )
            )
            continue
        if records:
            message = f"The dataset is valid and contains {len(records)} record(s)."
        else:
            message = (
                "The dataset has a valid header but no records; this is absent data, "
                "not a zero scientific result."
            )
        datasets.append(
            DatasetEvidence(
                dataset=dataset,
                filename=filename,
                records=records,
                status="valid",
                message=message,
            )
        )
    return tuple(datasets)


def _condition_order(document: Mapping[str, object] | None) -> tuple[str, ...]:
    if document is None or document.get("stage") != "locked":
        return ()
    conditions = document["conditions"]
    assert isinstance(conditions, list)
    return tuple(str(condition["condition_id"]) for condition in conditions)


def _condition_observations(
    document: Mapping[str, object] | None,
    run_records: Sequence[Mapping[str, object]],
) -> tuple[ConditionObservation, ...]:
    runs_by_condition: dict[str, list[Mapping[str, object]]] = defaultdict(list)
    for record in run_records:
        condition_id = record["condition_id"]
        assert isinstance(condition_id, str)
        runs_by_condition[condition_id].append(record)

    observations: list[ConditionObservation] = []
    if document is not None and document.get("stage") == "locked":
        conditions = document["conditions"]
        assert isinstance(conditions, list)
        for condition in conditions:
            assert isinstance(condition, Mapping)
            observations.append(
                _observation_from_condition(condition, runs_by_condition.get(str(condition["condition_id"]), ()))
            )
        return tuple(observations)

    for condition_id in sorted(runs_by_condition):
        records = runs_by_condition[condition_id]
        selected = _select_run(records)
        observations.append(
            ConditionObservation(
                condition_id=condition_id,
                unit_id=str(selected["unit_id"]),
                language=str(selected["language"]),
                track=str(selected["track"]),
                window=str(selected["window"]),
                tool=str(selected["tool"]),
                observed_status=str(selected["result_status"]),
                attempt_number=_attempt_number(selected),
                result_path=_result_path(selected),
            )
        )
    return tuple(observations)


def _observation_from_condition(
    condition: Mapping[str, object],
    run_records: Sequence[Mapping[str, object]],
) -> ConditionObservation:
    selected = _select_run(run_records)
    return ConditionObservation(
        condition_id=str(condition["condition_id"]),
        unit_id=str(condition["unit_id"]),
        language=str(condition["language"]),
        track=str(condition["track"]),
        window=str(condition["window"]),
        tool=str(condition["tool"]),
        observed_status="absent" if selected is None else str(selected["result_status"]),
        attempt_number=None if selected is None else _attempt_number(selected),
        result_path=None if selected is None else _result_path(selected),
    )


def _select_run(
    records: Sequence[Mapping[str, object]],
) -> Mapping[str, object] | None:
    if not records:
        return None
    invalid = [record for record in records if record["result_status"] == "invalid"]
    completed = [record for record in records if record["result_status"] == "completed"]
    selected_records = invalid or completed or list(records)
    return max(selected_records, key=lambda record: _attempt_number(record) or 0)


def _attempt_number(record: Mapping[str, object]) -> int | None:
    value = record.get("attempt_number")
    return value if isinstance(value, int) else None


def _result_path(record: Mapping[str, object]) -> str | None:
    value = record.get("result_path")
    return value if isinstance(value, str) else None


def _track_statuses(
    manifest: ManifestEvidence,
    observations: Sequence[ConditionObservation],
) -> tuple[TrackStatus, ...]:
    observations_by_track: dict[tuple[str, str], list[ConditionObservation]] = defaultdict(list)
    for observation in observations:
        observations_by_track[(observation.language, observation.track)].append(observation)

    selected_units = _selected_units(manifest.document)
    statuses: list[TrackStatus] = []
    for language, track in TRACK_COMBINATIONS:
        track_observations = observations_by_track[(language, track)]
        unit_id = selected_units.get((language, _role_for_track(track)))
        tool = None
        if track_observations:
            tool = track_observations[0].tool
        if any(observation.observed_status == "invalid" for observation in track_observations):
            statuses.append(
                TrackStatus(
                    language=language,
                    track=track,
                    unit_id=unit_id or track_observations[0].unit_id,
                    tool=tool,
                    available_conditions="an invalid recorded condition",
                    status="invalid",
                    reason="condition-invalid",
                )
            )
            continue
        if manifest.status != "valid":
            statuses.append(
                TrackStatus(
                    language=language,
                    track=track,
                    unit_id=None,
                    tool=None,
                    available_conditions="not materialized",
                    status="blocked",
                    reason="manifest-invalid",
                )
            )
            continue
        if manifest.stage != "locked":
            statuses.append(
                TrackStatus(
                    language=language,
                    track=track,
                    unit_id=unit_id,
                    tool=None,
                    available_conditions="not materialized",
                    status="blocked",
                    reason="not-executed",
                )
            )
            continue
        completed = sum(
            observation.observed_status == "completed" for observation in track_observations
        )
        if not track_observations:
            statuses.append(
                TrackStatus(
                    language=language,
                    track=track,
                    unit_id=unit_id,
                    tool=None,
                    available_conditions="not materialized",
                    status="blocked",
                    reason="not-executed",
                )
            )
            continue
        statuses.append(
            TrackStatus(
                language=language,
                track=track,
                unit_id=unit_id or track_observations[0].unit_id,
                tool=tool,
                available_conditions=(
                    f"{completed}/{len(track_observations)} completed; detailed validation pending"
                ),
                status="blocked",
                reason="detailed-validation-pending",
            )
        )
    return tuple(statuses)


def _role_for_track(track: str) -> str:
    return "benchmark-defect" if track == "sfl" else "general"


def _selected_units(document: Mapping[str, object] | None) -> dict[tuple[str, str], str]:
    if document is None or document.get("stage") == "preliminary":
        return {}
    units = document["units"]
    assert isinstance(units, list)
    return {
        (str(unit["language"]), str(unit["role"])): str(unit["unit_id"])
        for unit in units
        if isinstance(unit, Mapping)
    }


def _reason_code(
    manifest: ManifestEvidence,
    datasets: Sequence[DatasetEvidence],
    observations: Sequence[ConditionObservation],
) -> str:
    if manifest.status == "unavailable":
        return "manifest-unavailable"
    if manifest.status == "invalid":
        return "manifest-invalid"
    if any(dataset.status == "invalid" for dataset in datasets):
        return "dataset-invalid"
    if any(observation.observed_status == "invalid" for observation in observations):
        return "condition-invalid"
    if manifest.stage != "locked":
        return "manifest-not-locked"
    return "conditions-incomplete"


def _validation_records(
    manifest: ManifestEvidence,
    datasets: Sequence[DatasetEvidence],
    observations: Sequence[ConditionObservation],
    tracks: Sequence[TrackStatus],
    reason_code: str,
    artifacts: ArtifactStore,
    checked_at: datetime,
) -> list[dict[str, object]]:
    records = [_manifest_validation_record(manifest, checked_at)]
    records.extend(_dataset_validation_record(dataset, artifacts, checked_at) for dataset in datasets)
    records.extend(
        _condition_validation_record(observation, artifacts, checked_at)
        for observation in observations
    )
    records.extend(_track_validation_record(track, checked_at) for track in tracks)
    records.append(
        _validation_record(
            validation_scope="pilot",
            artifact="pilot-summary.md",
            rule="main-study-readiness",
            observed_value="no-go",
            expected_value="go",
            status="invalid" if reason_code.endswith("invalid") else "blocked",
            message=(
                f"The partial offline report is conservatively no-go: {reason_code}. "
                f"{_next_action(reason_code)}"
            ),
            checked_at=checked_at,
        )
    )
    return records


def _manifest_validation_record(
    manifest: ManifestEvidence,
    checked_at: datetime,
) -> dict[str, object]:
    return _validation_record(
        validation_scope="manifest",
        artifact="manifest",
        rule="manifest-schema",
        observed_value=manifest.stage if manifest.status == "valid" else None,
        expected_value="valid manifest",
        status="valid" if manifest.status == "valid" else "invalid",
        message=manifest.message,
        evidence_path=manifest.evidence_path,
        checked_at=checked_at,
    )


def _dataset_validation_record(
    dataset: DatasetEvidence,
    artifacts: ArtifactStore,
    checked_at: datetime,
) -> dict[str, object]:
    if dataset.status == "valid":
        observed_value = f"{len(dataset.records)} record(s)"
        status = "valid"
    elif dataset.status == "missing":
        observed_value = "missing"
        status = "blocked"
    else:
        observed_value = "invalid"
        status = "invalid"
    return _validation_record(
        validation_scope="dataset",
        artifact=dataset.filename,
        rule="dataset-schema",
        observed_value=observed_value,
        expected_value="valid CSV",
        status=status,
        message=dataset.message,
        evidence_path=_existing_artifact_path(artifacts, dataset.filename),
        checked_at=checked_at,
    )


def _condition_validation_record(
    observation: ConditionObservation,
    artifacts: ArtifactStore,
    checked_at: datetime,
) -> dict[str, object]:
    status = "invalid" if observation.observed_status == "invalid" else "blocked"
    if observation.observed_status == "absent":
        message = "No attempt record is available; absence is not a zero result."
    elif observation.observed_status == "completed":
        message = "A completed attempt is available, but detailed validation is pending."
    else:
        message = (
            f"The recorded attempt has result_status={observation.observed_status}; "
            "it cannot support a validated condition."
        )
    return _validation_record(
        validation_scope="condition",
        condition_id=observation.condition_id,
        attempt_number=observation.attempt_number,
        unit_id=observation.unit_id,
        language=observation.language,
        track=observation.track,
        window=observation.window,
        artifact="pilot-runs.csv",
        rule="condition-completeness",
        observed_value=observation.observed_status,
        expected_value="completed valid result",
        status=status,
        message=message,
        evidence_path=(
            _existing_artifact_path(artifacts, observation.result_path)
            if observation.result_path is not None
            else None
        ),
        checked_at=checked_at,
    )


def _track_validation_record(
    track: TrackStatus,
    checked_at: datetime,
) -> dict[str, object]:
    return _validation_record(
        validation_scope="track",
        unit_id=track.unit_id,
        language=track.language,
        track=track.track,
        artifact="pilot-summary.md",
        rule="track-status",
        observed_value=track.status,
        expected_value="validated",
        status=track.status,
        message=track.reason,
        checked_at=checked_at,
    )


def _validation_record(
    *,
    validation_scope: str,
    artifact: str,
    rule: str,
    observed_value: str | None,
    expected_value: str | None,
    status: str,
    message: str,
    checked_at: datetime,
    condition_id: str | None = None,
    attempt_number: int | None = None,
    unit_id: str | None = None,
    language: str | None = None,
    track: str | None = None,
    window: str | None = None,
    evidence_path: str | None = None,
) -> dict[str, object]:
    return {
        "validation_scope": validation_scope,
        "condition_id": condition_id,
        "attempt_number": attempt_number,
        "unit_id": unit_id,
        "language": language,
        "track": track,
        "window": window,
        "artifact": artifact,
        "rule": rule,
        "observed_value": observed_value,
        "expected_value": expected_value,
        "status": status,
        "message": message,
        "evidence_path": evidence_path,
        "checked_at_utc": checked_at,
    }


def _render_summary(
    manifest: ManifestEvidence,
    datasets: Sequence[DatasetEvidence],
    observations: Sequence[ConditionObservation],
    tracks: Sequence[TrackStatus],
    reason_code: str,
    artifacts: ArtifactStore,
) -> str:
    manifest_reference = _link_or_text(
        artifacts,
        manifest.evidence_path,
        "outside the artifacts root",
    )
    lines = [
        "# Partial Temporal-analysis Pilot Report",
        "",
        "## Decision",
        "",
        "- Decision: `no-go`",
        "- Technical readiness: `false`",
        "- Human confirmation: `not-requested`",
        f"- Stage reached: `{manifest.stage}`",
        f"- Reason: `{reason_code}`",
        f"- Next allowed action: {_next_action(reason_code)}",
        f"- Manifest evidence: {manifest_reference}",
        f"- Validation evidence: {_link_or_text(artifacts, 'validation-results.csv', 'missing')}",
        "",
        "## Matrix of Required Combinations",
        "",
        "| Language | Track | Unit | Tool | Available conditions | Status | Reason |",
        "|---|---|---|---|---|---|---|",
    ]
    for track in tracks:
        lines.append(
            "| "
            + " | ".join(
                (
                    track.language,
                    track.track,
                    _markdown_cell(track.unit_id or "not selected"),
                    _markdown_cell(track.tool or "not resolved"),
                    _markdown_cell(track.available_conditions),
                    track.status,
                    track.reason,
                )
            )
            + " |"
        )

    lines.extend(
        [
            "",
            "## Conditions",
            "",
        ]
    )
    if not observations:
        lines.append(
            "Official conditions are not materialized. No absent result is treated as a zero result."
        )
    else:
        lines.extend(
            [
                "| Condition | Window | Attempt | Recorded status | Evidence |",
                "|---|---|---:|---|---|",
            ]
        )
        for observation in observations:
            evidence = _link_or_text(
                artifacts,
                observation.result_path,
                "no local result evidence",
            )
            lines.append(
                "| "
                + " | ".join(
                    (
                        _markdown_cell(observation.condition_id),
                        observation.window,
                        str(observation.attempt_number or "N/A"),
                        observation.observed_status,
                        evidence,
                    )
                )
                + " |"
            )

    lines.extend(
        [
            "",
            "## Available Results",
            "",
            "No metric is calculated from an absent or header-only dataset in this partial report.",
            "",
            "| Dataset | Availability | Meaning |",
            "|---|---|---|",
        ]
    )
    for dataset in datasets:
        if dataset.status == "valid":
            availability = f"{len(dataset.records)} record(s)"
        elif dataset.status == "missing":
            availability = "not materialized"
        else:
            availability = "invalid"
        lines.append(
            "| "
            + " | ".join(
                (
                    _link_or_text(artifacts, dataset.filename, dataset.filename),
                    availability,
                    _markdown_cell(dataset.message),
                )
            )
            + " |"
        )

    lines.extend(
        [
            "",
            "## Validation and Limits",
            "",
            "The report validates only local manifest and CSV contracts available at this stage. "
            "Detailed aggregates, derived comparisons, and human confirmation remain pending later tasks.",
            "",
            f"The report remains `no-go` because `{reason_code}`.",
            "",
        ]
    )
    return "\n".join(lines)


def _next_action(reason_code: str) -> str:
    actions = {
        "manifest-unavailable": "Provide a readable manifest and rerun report.",
        "manifest-invalid": "Correct the manifest contract and rerun report.",
        "dataset-invalid": "Rebuild the invalid CSV from preserved evidence before rerunning report.",
        "condition-invalid": "Investigate the immutable condition evidence; do not edit it in place.",
        "manifest-not-locked": "Complete the permitted qualification and preparation stages.",
        "conditions-incomplete": "Complete the permitted pending conditions and their detailed validation.",
    }
    return actions[reason_code]


def _observed_condition_order(
    observations: Sequence[ConditionObservation],
) -> tuple[str, ...]:
    return tuple(observation.condition_id for observation in observations)


def _artifact_relative_path(path: Path, artifacts: ArtifactStore) -> str | None:
    try:
        relative = path.resolve().relative_to(artifacts.root.resolve())
    except (OSError, ValueError):
        return None
    value = relative.as_posix()
    return value if is_relative_posix_path(value) else None


def _existing_artifact_path(artifacts: ArtifactStore, relative_path: str | None) -> str | None:
    if relative_path is None or not is_relative_posix_path(relative_path):
        return None
    return relative_path if artifacts.path(relative_path).is_file() else None


def _link_or_text(artifacts: ArtifactStore, relative_path: str | None, fallback: str) -> str:
    existing_path = _existing_artifact_path(artifacts, relative_path)
    if existing_path is None:
        return _markdown_cell(fallback)
    return f"[{existing_path}]({existing_path})"


def _markdown_cell(value: str) -> str:
    return value.replace("\\", "\\\\").replace("|", "\\|").replace("\r", " ").replace("\n", " ")
