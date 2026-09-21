"""Artifacts root: layout, atomic writing and preserved evidence (plan, Sections 4.1 to 4.4)."""

from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

from temporal_analysis.attempt_recovery import AttemptEvidence, RecoveryPlan, recovery_plan
from temporal_analysis.csv_contracts import CONTRACTS, PILOT_RUNS
from temporal_analysis.csv_documents import (
    CsvContract,
    Row,
    parse_timestamp,
    read_csv,
    serialize_csv,
)
from temporal_analysis.document_rules import check_document, load_checked_document
from temporal_analysis.json_documents import InvalidDocumentError

ATTEMPT_RECORD = "attempt.json"
RESULT_RECORD = "result.json"
RECEIPT_RECORD = "native-exit.json"
RAW_FOLDER = "raw"
SUMMARY = "pilot-summary.md"
# Plan, Section 4.1: decisions.json is a human record; commands never write it.
HUMAN_RECORD = "decisions.json"
# Plan, Section 4.4: the eight datasets and the summary are reconstructible projections.
PROJECTIONS = frozenset({contract.file_name for contract in CONTRACTS} | {SUMMARY})


class ArtifactRuleError(Exception):
    """Raised when a write would break the rules of the artifacts root."""


@dataclass(frozen=True)
class ArtifactsRoot:
    """The single root given by --artifacts, with the layout of Section 4.1."""

    path: Path

    def file(self, relative: str) -> Path:
        return self.path / relative

    def relative(self, path: Path) -> str:
        """Artifact path of a file inside the root, always with '/'."""
        return path.resolve().relative_to(self.path.resolve()).as_posix()

    def condition_attempt(self, condition_id: str, attempt_number: int) -> Path:
        return self.path / "conditions" / condition_id / "attempts" / f"attempt-{attempt_number}"

    def preflight_unit(self, language: str, candidate_rank: int, subject: str) -> Path:
        """Folder of one qualification subject, which holds its stages and its own evidence."""
        return self.path / RAW_FOLDER / "preflight" / language / str(candidate_rank) / subject

    def qualification_attempt(self, key: Mapping[str, Any], attempt_number: int) -> Path:
        """Folder of a qualification proof: language, candidate rank, subject and stage."""
        folder = self.preflight_unit(
            key["language"], key["candidate_rank"], key["qualification_subject"]
        )
        return folder / key["stage"] / f"attempt-{attempt_number}"

    def is_projection(self, relative: str) -> bool:
        return Path(relative).as_posix() in PROJECTIONS

    def write_text(self, relative: str, text: str) -> Path:
        """Write a text file, preserving sources and replacing projections."""
        return self.write_bytes(relative, text.encode("utf-8"))

    def write_bytes(self, relative: str, data: bytes) -> Path:
        name = Path(relative).as_posix()
        path = self.path / name
        if name == HUMAN_RECORD:
            raise ArtifactRuleError(f"{name} is a human record; commands never write it")
        if not self.is_projection(name) and path.exists():
            if path.read_bytes() == data:
                return path
            raise ArtifactRuleError(f"{name} is preserved evidence and cannot be overwritten")
        _write_atomically(path, data)
        return path

    def write_json(self, relative: str, document: Any, schema_name: str) -> Path:
        """Validate a document and preserve it as a source."""
        check_document(document, schema_name, Path(relative).as_posix())
        text = json.dumps(document, indent=2, ensure_ascii=False) + "\n"
        return self.write_text(relative, text)

    def write_dataset(self, contract: CsvContract, rows: Sequence[Mapping[str, Any]]) -> Path:
        """Rewrite a dataset projection from its rows."""
        return self.write_text(contract.file_name, serialize_csv(contract, rows))

    def copy_into(self, origin: Path, relative: str) -> Path:
        """Preserve a byte-for-byte copy of a file produced outside the root."""
        return self.write_bytes(relative, origin.read_bytes())

    def read_json(self, relative: str, schema_name: str) -> Any:
        return load_checked_document(self.file(relative), schema_name)

    def read_dataset(self, contract: CsvContract) -> list[Row]:
        return read_csv(self.file(contract.file_name), contract)

    def attempt_evidence(
        self, folder: Path, container_is_active: Callable[[str], bool]
    ) -> AttemptEvidence:
        """Read what the attempt folder preserved, asking about the container only when needed."""
        attempt_path = folder / ATTEMPT_RECORD
        if not attempt_path.exists():
            return AttemptEvidence(attempt_number=_attempt_number_of(folder))
        attempt = load_checked_document(attempt_path, "attempt")
        result, result_is_unreadable = self._read_optional(folder / RESULT_RECORD, "result")
        receipt, receipt_is_unreadable = self._read_optional(folder / RECEIPT_RECORD, "native-exit")
        active = False
        if result is None and not result_is_unreadable:
            active = container_is_active(attempt["container_name"])
        expected = attempt["command"]["expected_artifacts"] if receipt is not None else []
        missing = tuple(name for name in expected if not (folder / RAW_FOLDER / name).exists())
        return AttemptEvidence(
            attempt_number=attempt["attempt_number"],
            has_attempt_record=True,
            result=result,
            result_is_unreadable=result_is_unreadable,
            receipt=receipt,
            receipt_is_unreadable=receipt_is_unreadable,
            missing_outputs=missing,
            container_is_active=active,
        )

    def plan_recovery(
        self, folder: Path, container_is_active: Callable[[str], bool]
    ) -> RecoveryPlan:
        """The single action allowed for an attempt folder after an interruption."""
        return recovery_plan(self.attempt_evidence(folder, container_is_active))

    def seal_result(self, folder: Path, result: Mapping[str, Any]) -> Path:
        """Write result.json once, for the attempt of that folder; it is never replaced."""
        attempt = load_checked_document(folder / ATTEMPT_RECORD, "attempt")
        identity = "condition_id" if "condition_id" in attempt else "qualification_key"
        if result.get(identity) != attempt.get(identity):
            raise ArtifactRuleError(f"the result is not the one of {self.relative(folder)}")
        if result.get("attempt_number") != attempt["attempt_number"]:
            raise ArtifactRuleError(f"the result is not the attempt of {self.relative(folder)}")
        return self.write_json(self.relative(folder / RESULT_RECORD), dict(result), "result")

    def rebuild_runs_dataset(self, manifest: Mapping[str, Any]) -> list[Row]:
        """Rebuild pilot-runs.csv from the preserved results, without running any tool."""
        rows = []
        for condition in manifest["conditions"]:
            for attempt_number in (1, 2):
                folder = self.condition_attempt(condition["condition_id"], attempt_number)
                result_path = folder / RESULT_RECORD
                if not result_path.exists():
                    continue
                result = load_checked_document(result_path, "result")
                belongs = result.get("condition_id") == condition["condition_id"]
                if not belongs or result["attempt_number"] != attempt_number:
                    relative = self.relative(result_path)
                    raise ArtifactRuleError(f"{relative} is not the result of that attempt")
                rows.append(run_row(condition, result, self.relative(result_path)))
        self.write_dataset(PILOT_RUNS, rows)
        return rows

    def _read_optional(self, path: Path, schema_name: str) -> tuple[Any | None, bool]:
        if not path.exists():
            return None, False
        try:
            return load_checked_document(path, schema_name), False
        except InvalidDocumentError:
            return None, True


def run_row(
    condition: Mapping[str, Any], result: Mapping[str, Any], result_path: str
) -> dict[str, Any]:
    """One pilot-runs record, built from the condition of the manifest and a preserved result."""
    duration = result["execution_duration_seconds"]
    return {
        "condition_id": condition["condition_id"],
        "unit_id": condition["unit_id"],
        "language": condition["language"],
        "track": condition["track"],
        "tool": condition["tool"],
        "tool_version": condition["tool_version"],
        "window": condition["window"],
        "attempt_number": result["attempt_number"],
        "result_status": result["result_status"],
        "retry_reason": result["retry_reason"],
        "started_at_utc": _timestamp(result["started_at_utc"]),
        "completed_at_utc": _timestamp(result["completed_at_utc"]),
        # str() keeps the decimal digits of the JSON number, without a binary detour.
        "execution_duration_seconds": None if duration is None else Decimal(str(duration)),
        "native_exit_code": result["native_exit_code"],
        "result_path": result_path,
    }


def _timestamp(value: str | None) -> Any:
    return None if value is None else parse_timestamp(value)


def _attempt_number_of(folder: Path) -> int:
    number = folder.name.removeprefix("attempt-")
    return int(number) if number.isdigit() else 1


def _write_atomically(path: Path, data: bytes) -> None:
    """Write into a temporary file of the same folder, sync it and rename it (Section 4.4)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", delete=False
    )
    temporary = Path(handle.name)
    try:
        with handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
