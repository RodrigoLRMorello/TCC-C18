"""Attempt state machine: what a command may do after an interruption (plan, Section 4.4)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from temporal_analysis.csv_documents import parse_timestamp

# Plan, Section 2.1: an attempt is only 1 or 2, so a third attempt never exists.
MAXIMUM_ATTEMPTS = 2
ACTIONS = (
    "start",
    "reuse-result",
    "wait-for-container",
    "normalize-outputs",
    "seal-failed-technical",
    "seal-invalid",
)


@dataclass(frozen=True)
class AttemptEvidence:
    """What an attempt folder holds when a command resumes."""

    attempt_number: int
    has_attempt_record: bool = False
    result: Mapping[str, Any] | None = None
    result_is_unreadable: bool = False
    receipt: Mapping[str, Any] | None = None
    receipt_is_unreadable: bool = False
    missing_outputs: tuple[str, ...] = ()
    container_is_active: bool = False


@dataclass(frozen=True)
class RecoveryPlan:
    """The single action allowed for that evidence."""

    action: str
    reason: str
    may_run_tool: bool = False
    writes_result: bool = False
    allows_second_attempt: bool = False


def recovery_plan(evidence: AttemptEvidence) -> RecoveryPlan:
    """Translate the recovery table of Section 4.4 into the one allowed action."""
    if not evidence.has_attempt_record:
        return RecoveryPlan("start", "no attempt was recorded yet", may_run_tool=True)
    if evidence.result is not None:
        status = evidence.result["result_status"]
        return RecoveryPlan("reuse-result", f"the attempt already ended as {status!r}")
    if evidence.result_is_unreadable:
        # The preserved result is immutable, so an unreadable one only stops the flow.
        return RecoveryPlan("seal-invalid", "the preserved result.json cannot be read")
    if evidence.container_is_active:
        return RecoveryPlan("wait-for-container", "the container of the attempt is still running")
    if evidence.receipt_is_unreadable:
        return RecoveryPlan("seal-invalid", "the receipt cannot be read", writes_result=True)
    if evidence.receipt is not None:
        if evidence.missing_outputs:
            missing = ", ".join(evidence.missing_outputs)
            reason = f"the receipt was preserved, but these outputs are missing: {missing}"
            return RecoveryPlan("seal-invalid", reason, writes_result=True)
        return RecoveryPlan(
            "normalize-outputs",
            "the receipt and the expected outputs were preserved",
            writes_result=True,
        )
    return RecoveryPlan(
        "seal-failed-technical",
        "there is no result and no recoverable receipt",
        writes_result=True,
        allows_second_attempt=evidence.attempt_number == 1,
    )


def next_attempt_number(results: Sequence[Mapping[str, Any]]) -> int | None:
    """The attempt allowed next: 1 without attempts, 2 only after a technical failure, never 3."""
    if not results:
        return 1
    if len(results) >= MAXIMUM_ATTEMPTS:
        return None
    if results[-1]["result_status"] != "failed-technical":
        return None
    return len(results) + 1


def build_result(
    attempt: Mapping[str, Any],
    *,
    result_status: str,
    message: str,
    reason_code: str | None = None,
    receipt: Mapping[str, Any] | None = None,
    raw_artifact_paths: Sequence[str] = (),
    retry_reason: str | None = None,
) -> dict[str, Any]:
    """Build a result.json from the attempt record and, when it exists, the native receipt."""
    identity = "condition_id" if "condition_id" in attempt else "qualification_key"
    started = receipt["started_at_utc"] if receipt else None
    completed = receipt["completed_at_utc"] if receipt else None
    return {
        identity: attempt[identity],
        "attempt_number": attempt["attempt_number"],
        "result_status": result_status,
        "reason_code": reason_code,
        "message": message,
        "started_at_utc": started,
        "completed_at_utc": completed,
        "execution_duration_seconds": duration_seconds(started, completed),
        "native_exit_code": receipt["native_exit_code"] if receipt else None,
        "raw_artifact_paths": sorted(raw_artifact_paths),
        "retry_reason": retry_reason,
    }


def duration_seconds(started_at_utc: str | None, completed_at_utc: str | None) -> float | None:
    """Duration of the native command, in seconds, or None without recoverable timestamps."""
    started = parse_timestamp(started_at_utc) if started_at_utc else None
    completed = parse_timestamp(completed_at_utc) if completed_at_utc else None
    if started is None or completed is None:
        return None
    return round((completed - started).total_seconds(), 6)
