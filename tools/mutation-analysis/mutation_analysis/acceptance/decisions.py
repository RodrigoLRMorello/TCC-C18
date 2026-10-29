"""Small immutable decisions bound to the evidence audited by the existing core."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path

from mutation_analysis.acceptance.policy import POLICY_ID, policy_document
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.evidence.artifacts import write_json_once
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.evidence.run_receipts import RunBlockedError, read_run_evidence
from mutation_analysis.execution.baseline import normalized_config
from mutation_analysis.resources import controller_digest


POLICY_PATH = "decisions/policy.json"
COLLECTION_PATH = "decisions/collection.json"
ACCEPTANCE_PATH = "decisions/acceptance.json"


def automatic(config: ProjectConfig) -> bool:
    return getattr(config, "decision_policy", None) == POLICY_ID


def file_digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _publish(root: Path, relative: str, document: dict[str, object]) -> dict[str, object]:
    """Repeated evaluation is harmless; a changed decision needs a fresh attempt."""
    if contained_path(root, relative).exists():
        if read_run_evidence(root, relative) != document:
            raise RunBlockedError(f"decision differs from preserved evidence: {relative}; use a fresh output")
    else:
        write_json_once(root, relative, document)
    return document


def _evidence(root: Path, names: list[str], *, required: bool = True) -> dict[str, str]:
    return {name: file_digest(contained_path(root, name)) for name in sorted(set(names))
            if required or contained_path(root, name).is_file()}


def _subject(config: ProjectConfig) -> dict[str, object]:
    return {"schema_version": 1, "policy": POLICY_ID, "project_id": config.project_id,
            "anchor_sha": config.anchor_sha, "controller_sha256": controller_digest()}


def _screening_rows(content: bytes, repository_url: str) -> list[dict[str, object]]:
    text = content.decode("utf-8-sig")
    delimiter = ";" if ";" in text.partition("\n")[0] else ","
    previous_limit = csv.field_size_limit()
    try:
        csv.field_size_limit(max(previous_limit, len(content)))
        rows = [row for row in csv.DictReader(io.StringIO(text), delimiter=delimiter)
                if row.get("url") == repository_url]
    except csv.Error as error:
        raise RunBlockedError(f"invalid screening CSV: {error}") from error
    finally:
        csv.field_size_limit(previous_limit)
    if not rows or any(None in row for row in rows):
        raise RunBlockedError("screening_record must match an existing url in the screening CSV")
    return rows


def _collection(config: ProjectConfig, root: Path) -> dict[str, object]:
    subject = _subject(config)
    lock = read_run_evidence(root, "project.lock.json")
    qualification = read_run_evidence(root, "qualification/decision.json")
    if (lock.get("state") != "baseline-completed"
            or lock.get("config") != normalized_config(config)
            or lock.get("controller_sha256") != subject["controller_sha256"]
            or qualification.get("state") != "complete"
            or qualification.get("flow_contract") != "mutation-flow-v2"):
        raise RunBlockedError("automatic collection requires a fresh baseline and complete native qualification")
    if config.screening_reference is None or not config.screening_record:
        raise RunBlockedError("automatic collection requires an individual screening reference and record")
    screening = config.screening_reference.read_bytes()
    rows = _screening_rows(screening, config.screening_record)
    selected = json.dumps(rows, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return {**subject, "phase": "collection", "decision": "ready-for-collection",
            "reasons": [], "screening_record": config.screening_record,
            "screening_sha256": hashlib.sha256(screening).hexdigest(),
            "screening_rows_sha256": hashlib.sha256(selected).hexdigest(),
            "evidence": _evidence(root, ["project.lock.json", "scopes.json", POLICY_PATH,
                                        "baseline/receipt.json", "baseline/verification/receipt.json",
                                        "image-build/receipt.json", "qualification/decision.json",
                                        "qualification/profile.json"])}


def publish_collection_failure(config: ProjectConfig, root: Path, reason: str) -> None:
    """Keep failures without replacing an earlier valid authorization."""
    if not contained_path(root, COLLECTION_PATH).exists():
        _publish(root, POLICY_PATH, policy_document())
        _publish(root, COLLECTION_PATH, {**_subject(config), "phase": "collection", "decision": "blocked",
                                       "reasons": [reason], "evidence": _evidence(root, ["project.lock.json",
                                           "scopes.json", "qualification/decision.json", POLICY_PATH], required=False)})


def ensure_collection(config: ProjectConfig, root: Path) -> dict[str, object]:
    """Called only after the canonical technical prerequisites have passed."""
    _publish(root, POLICY_PATH, policy_document())
    try:
        document = _collection(config, root)
    except (ValueError, OSError) as error:
        publish_collection_failure(config, root, str(error))
        raise RunBlockedError(str(error)) from error
    return _publish(root, COLLECTION_PATH, document)


def read_collection(config: ProjectConfig, root: Path) -> dict[str, object]:
    if read_run_evidence(root, POLICY_PATH) != policy_document():
        raise RunBlockedError("automatic policy differs from its fixed version")
    expected = _collection(config, root)
    if read_run_evidence(root, COLLECTION_PATH) != expected:
        raise RunBlockedError("collection decision differs from frozen configuration, screening or qualification")
    return expected


def _warnings(report: dict[str, object]) -> list[dict[str, object]]:
    warnings = []
    for condition in report["conditions"]:
        if condition.get("shared_measurement") or condition["state"] == "empty-scope":
            continue
        consensus = condition.get("consensus", {})
        for key in ("recovered_count", "conflicting_count", "inconclusive_count"):
            if consensus.get(key, 0):
                warnings.append({"window": condition["window"], "kind": key, "count": consensus[key]})
        if condition["raw_score"] is None:
            warnings.append({"window": condition["window"], "kind": "undefined-score"})
    return warnings


def acceptance_document(config: ProjectConfig, root: Path, report: dict[str, object] | None,
                        reasons: list[str]) -> dict[str, object]:
    """Describe an existing native audit; do not add score or stability thresholds."""
    names = [COLLECTION_PATH, POLICY_PATH, "report.json"]
    if report is not None:
        for condition in report["conditions"]:
            if condition.get("shared_measurement"):
                continue
            for repetition in condition["repetitions"]:
                prefix = repetition["result_path"].rsplit("/", 1)[0]
                names.extend(f"{prefix}/{name}" for name in ("input.json", "result.json", "mutants.jsonl"))
    return {**_subject(config), "phase": "acceptance", "decision": "blocked" if reasons else "accepted",
            "reasons": reasons, "warnings": _warnings(report) if report is not None else [],
            "evidence": _evidence(root, names, required=not reasons)}


def publish_acceptance(config: ProjectConfig, root: Path, report: dict[str, object] | None,
                       reasons: list[str]) -> dict[str, object]:
    return _publish(root, ACCEPTANCE_PATH, acceptance_document(config, root, report, reasons))


def read_acceptance(config: ProjectConfig, root: Path, report: dict[str, object]) -> dict[str, object]:
    read_collection(config, root)
    expected = acceptance_document(config, root, report, [])
    if read_run_evidence(root, ACCEPTANCE_PATH) != expected:
        raise RunBlockedError("acceptance decision differs from the audited official results")
    return expected
