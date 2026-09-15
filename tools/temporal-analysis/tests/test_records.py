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

from document_cases import (
    InvalidCase,
    assert_invalid_cases,
    assert_valid_cases,
    remove_field,
    set_field,
)
from temporal_analysis.json_documents import InvalidDocumentError, load_document, validate_document

RECORDS = TESTS_ROOT / "fixtures" / "records"
TIMESTAMP_RULE = "must be a UTC timestamp"
ONE_KEY_RULE = "must have exactly one of condition_id and qualification_key"
NOT_NULL_WHEN_COMPLETED = "must not be null when result_status is 'completed'"


def fixture(name: str) -> Any:
    return json.loads((RECORDS / name).read_text(encoding="utf-8"))


class TestRecordFixtures(unittest.TestCase):
    def test_fixtures_are_valid(self) -> None:
        for name, schema in (
            ("attempt-condition.json", "attempt"),
            ("attempt-qualification.json", "attempt"),
            ("native-exit.json", "native-exit"),
            ("result-completed.json", "result"),
            ("result-without-native-start.json", "result"),
            ("decision-request-environment-correction.json", "decision-request"),
            ("decision-request-pilot-go.json", "decision-request"),
            ("decisions.json", "decisions"),
        ):
            with self.subTest(name):
                load_document(RECORDS / name, schema)


class TestAttempt(unittest.TestCase):
    def test_invalid_attempts_report_field_and_reason(self) -> None:
        key = fixture("attempt-qualification.json")["qualification_key"]
        assert_invalid_cases(self, fixture("attempt-condition.json"), "attempt", [
            ("condition and qualification key", set_field(("qualification_key",), key),
             "$", ONE_KEY_RULE),
            ("neither condition nor qualification key", remove_field(("condition_id",)),
             "$", ONE_KEY_RULE),
            ("attempt 3", set_field(("attempt_number",), 3), "$.attempt_number", "is not one of"),
            ("condition without filter", set_field(("filter_config_path",), None),
             "$.filter_config_path", "must not be null in an official condition"),
            ("image tag", set_field(("image_digest",), "fixture:1"),
             "$.image_digest", "must be an immutable OCI digest"),
            ("container name with spaces", set_field(("container_name",), "fixture container"),
             "$.container_name", "must be a slug"),
            ("missing record time", remove_field(("recorded_at_utc",)),
             "$.recorded_at_utc", "required field is missing"),
        ])

    def test_invalid_qualification_keys_report_field_and_reason(self) -> None:
        assert_invalid_cases(self, fixture("attempt-qualification.json"), "attempt", [
            ("unknown stage", set_field(("qualification_key", "stage"), "report"),
             "$.qualification_key.stage", "is not one of"),
            ("rank 0", set_field(("qualification_key", "candidate_rank"), 0),
             "$.qualification_key.candidate_rank", "less than the minimum of 1"),
            ("subject with spaces",
             set_field(("qualification_key", "qualification_subject"), "a b"),
             "$.qualification_key.qualification_subject", "must be a slug"),
        ])


class TestNativeExitReceipt(unittest.TestCase):
    def test_invalid_receipts_report_field_and_reason(self) -> None:
        assert_invalid_cases(self, fixture("native-exit.json"), "native-exit", [
            ("exit code above 255", set_field(("native_exit_code",), 256),
             "$.native_exit_code", "greater than the maximum of 255"),
            ("missing output paths", remove_field(("output_paths",)),
             "$.output_paths", "required field is missing"),
            ("start without seconds", set_field(("started_at_utc",), "2026-02-01T10:00Z"),
             "$.started_at_utc", TIMESTAMP_RULE),
            ("absolute output path", set_field(("output_paths",), ["/tmp/report.xml"]),
             "$.output_paths[0]", "must be a relative path"),
        ])


class TestResult(unittest.TestCase):
    def test_valid_variations_are_accepted(self) -> None:
        assert_valid_cases(self, fixture("result-without-native-start.json"), "result", [
            ("attempt 2 after a technical failure",
             lambda d: d.update(attempt_number=2, retry_reason="Fixture: runtime restarted.")),
            ("tool failure with native evidence",
             lambda d: d.update(result_status="failed-tool", native_exit_code=1,
                                raw_artifact_paths=["conditions/x/attempts/attempt-1/stderr.log"])),
        ])

    def test_completed_results_need_native_evidence(self) -> None:
        assert_invalid_cases(self, fixture("result-completed.json"), "result", [
            ("without start", set_field(("started_at_utc",), None),
             "$.started_at_utc", NOT_NULL_WHEN_COMPLETED),
            ("without end", set_field(("completed_at_utc",), None),
             "$.completed_at_utc", NOT_NULL_WHEN_COMPLETED),
            ("without duration", set_field(("execution_duration_seconds",), None),
             "$.execution_duration_seconds", NOT_NULL_WHEN_COMPLETED),
            ("without exit code", set_field(("native_exit_code",), None),
             "$.native_exit_code", NOT_NULL_WHEN_COMPLETED),
            ("without artifacts", set_field(("raw_artifact_paths",), []),
             "$.raw_artifact_paths", "should be non-empty"),
        ])

    def test_invalid_results_report_field_and_reason(self) -> None:
        assert_invalid_cases(self, fixture("result-without-native-start.json"), "result", [
            ("failure without reason code", set_field(("reason_code",), None),
             "$.reason_code", "must not be null unless result_status is 'completed'"),
            ("attempt 2 without retry reason", set_field(("attempt_number",), 2),
             "$.retry_reason", "must be filled in attempt 2"),
            ("attempt 1 with retry reason", set_field(("retry_reason",), "Fixture: retry."),
             "$.retry_reason", "must be null outside attempt 2"),
            ("negative duration", set_field(("execution_duration_seconds",), -1),
             "$.execution_duration_seconds", "less than the minimum of 0"),
            ("duration as text", set_field(("execution_duration_seconds",), "12.5"),
             "$.execution_duration_seconds", "is not of type 'null'"),
            ("unknown status", set_field(("result_status",), "blocked"),
             "$.result_status", "is not one of"),
            ("missing retry reason field", remove_field(("retry_reason",)),
             "$.retry_reason", "required field is missing"),
            ("reason code with spaces", set_field(("reason_code",), "not started"),
             "$.reason_code", "must be a slug"),
        ])


class TestDecisionRequest(unittest.TestCase):
    def test_invalid_correction_requests_report_field_and_reason(self) -> None:
        request = fixture("decision-request-environment-correction.json")
        assert_invalid_cases(self, request, "decision-request", [
            ("correction without commands", remove_field(("proposed_commands",)),
             "$.proposed_commands", "required field is missing"),
            ("correction with no command", set_field(("proposed_commands",), []),
             "$.proposed_commands", "should be non-empty"),
            ("correction without corrected profile", remove_field(("corrected_profile_path",)),
             "$.corrected_profile_path", "required field is missing"),
            ("unknown kind", set_field(("kind",), "tool-replacement"), "$.kind", "is not one of"),
            ("decision id not a slug", set_field(("decision_id",), "Fixture Decision"),
             "$.decision_id", "must be a slug"),
            ("no evidence", set_field(("evidence_paths",), []),
             "$.evidence_paths", "should be non-empty"),
        ])

    def test_go_requests_have_no_commands(self) -> None:
        commands = fixture("decision-request-environment-correction.json")["proposed_commands"]
        assert_invalid_cases(self, fixture("decision-request-pilot-go.json"), "decision-request", [
            ("go with commands", set_field(("proposed_commands",), commands),
             "$.proposed_commands", "only allowed when kind is 'environment-correction'"),
            ("go without manifest", remove_field(("manifest_path",)),
             "$.manifest_path", "required field is missing"),
        ])


class TestDecisions(unittest.TestCase):
    def test_an_empty_record_is_valid(self) -> None:
        validate_document([], "decisions", "inline")

    def test_invalid_decisions_report_field_and_reason(self) -> None:
        assert_invalid_cases(self, fixture("decisions.json"), "decisions", [
            ("unknown decision", set_field((0, "decision"), "maybe"),
             "$[0].decision", "is not one of"),
            ("missing person", remove_field((0, "approved_by")),
             "$[0].approved_by", "required field is missing"),
            ("date without Z", set_field((0, "decided_at_utc"), "2026-02-10T18:30:00"),
             "$[0].decided_at_utc", TIMESTAMP_RULE),
        ])

    def test_a_single_object_is_not_a_record(self) -> None:
        with self.assertRaises(InvalidDocumentError) as context:
            validate_document(fixture("decisions.json")[0], "decisions", "inline")

        self.assertIn("is not of type 'array'", context.exception.problems[0].reason)


if __name__ == "__main__":
    unittest.main()
