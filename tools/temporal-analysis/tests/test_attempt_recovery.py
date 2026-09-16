from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from typing import Any

TESTS_ROOT = Path(__file__).resolve().parent
PACKAGE_ROOT = TESTS_ROOT.parent
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(TESTS_ROOT))

from temporal_analysis.attempt_recovery import (
    AttemptEvidence,
    build_result,
    next_attempt_number,
    recovery_plan,
)
from temporal_analysis.document_rules import check_document

RECORDS = TESTS_ROOT / "fixtures" / "records"


def record(name: str) -> dict[str, Any]:
    return json.loads((RECORDS / name).read_text(encoding="utf-8"))


def evidence(**changes: Any) -> AttemptEvidence:
    return AttemptEvidence(attempt_number=1, has_attempt_record=True, **changes)


class TestRecoveryPlan(unittest.TestCase):
    def test_each_situation_of_the_recovery_table_has_one_action(self) -> None:
        result = record("result-completed.json")
        receipt = record("native-exit.json")
        cases = {
            "nothing started": (AttemptEvidence(attempt_number=1), "start"),
            "result preserved": (evidence(result=result), "reuse-result"),
            "unreadable result": (evidence(result_is_unreadable=True), "seal-invalid"),
            "container still running": (evidence(container_is_active=True), "wait-for-container"),
            "receipt and outputs": (evidence(receipt=receipt), "normalize-outputs"),
            "receipt without outputs": (
                evidence(receipt=receipt, missing_outputs=("fixture-report.xml",)),
                "seal-invalid",
            ),
            "unreadable receipt": (evidence(receipt_is_unreadable=True), "seal-invalid"),
            "no result and no receipt": (evidence(), "seal-failed-technical"),
        }
        for label, (attempt_evidence, action) in cases.items():
            with self.subTest(label):
                self.assertEqual(recovery_plan(attempt_evidence).action, action)

    def test_only_a_fresh_attempt_may_run_the_tool(self) -> None:
        receipt = record("native-exit.json")
        resumed = [
            evidence(result=record("result-completed.json")),
            evidence(result_is_unreadable=True),
            evidence(container_is_active=True),
            evidence(receipt=receipt),
            evidence(receipt_is_unreadable=True),
            evidence(),
        ]

        self.assertTrue(recovery_plan(AttemptEvidence(attempt_number=1)).may_run_tool)
        self.assertEqual([recovery_plan(item).may_run_tool for item in resumed], [False] * 6)

    def test_a_second_attempt_follows_only_a_technical_failure(self) -> None:
        first = recovery_plan(evidence())
        second = recovery_plan(AttemptEvidence(attempt_number=2, has_attempt_record=True))

        self.assertTrue(first.allows_second_attempt)
        self.assertFalse(second.allows_second_attempt)
        self.assertFalse(recovery_plan(evidence(container_is_active=True)).allows_second_attempt)


class TestNextAttemptNumber(unittest.TestCase):
    def test_the_third_attempt_never_exists(self) -> None:
        technical = {"result_status": "failed-technical"}
        cases = {
            "no attempt": ([], 1),
            "technical failure": ([technical], 2),
            "completed": ([{"result_status": "completed"}], None),
            "tool failure": ([{"result_status": "failed-tool"}], None),
            "invalid": ([{"result_status": "invalid"}], None),
            "two technical failures": ([technical, technical], None),
            "technical failure and success": ([technical, {"result_status": "completed"}], None),
        }
        for label, (results, expected) in cases.items():
            with self.subTest(label):
                self.assertEqual(next_attempt_number(results), expected)


class TestBuildResult(unittest.TestCase):
    def test_a_result_from_the_receipt_keeps_the_native_evidence(self) -> None:
        attempt = record("attempt-condition.json")
        receipt = record("native-exit.json")
        folder = "conditions/x/attempts/attempt-1/raw"
        outputs = [f"{folder}/b.xml", f"{folder}/a.xml"]

        result = build_result(
            attempt,
            result_status="completed",
            message="Fixture: the report was normalized.",
            receipt=receipt,
            raw_artifact_paths=outputs,
        )
        check_document(result, "result", "inline")

        self.assertEqual(result["condition_id"], attempt["condition_id"])
        self.assertEqual(result["started_at_utc"], receipt["started_at_utc"])
        self.assertEqual(result["execution_duration_seconds"], 12.5)
        self.assertEqual(result["raw_artifact_paths"], sorted(outputs))
        self.assertIsNone(result["retry_reason"])

    def test_a_result_without_a_receipt_keeps_the_native_fields_null(self) -> None:
        attempt = record("attempt-qualification.json")

        result = build_result(
            attempt,
            result_status="failed-technical",
            reason_code="container-not-started",
            message="Fixture: the container ended before the command.",
        )
        check_document(result, "result", "inline")

        self.assertEqual(result["qualification_key"], attempt["qualification_key"])
        self.assertIsNone(result["started_at_utc"])
        self.assertIsNone(result["execution_duration_seconds"])
        self.assertIsNone(result["native_exit_code"])
        self.assertEqual(result["raw_artifact_paths"], [])

    def test_the_retry_reason_belongs_to_the_second_attempt(self) -> None:
        attempt = dict(record("attempt-condition.json"), attempt_number=2)

        result = build_result(
            attempt,
            result_status="failed-technical",
            reason_code="container-lost",
            message="Fixture: the container was lost again.",
            retry_reason="Fixture: the runtime restarted.",
        )
        check_document(result, "result", "inline")

        self.assertEqual(result["attempt_number"], 2)


if __name__ == "__main__":
    unittest.main()
