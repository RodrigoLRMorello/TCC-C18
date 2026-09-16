from __future__ import annotations

import sys
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

TESTS_ROOT = Path(__file__).resolve().parent
PACKAGE_ROOT = TESTS_ROOT.parent
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(TESTS_ROOT))

from document_cases import InvalidCase, assert_invalid_cases, set_field
from temporal_analysis.csv_contracts import CONTRACTS, CONTRACTS_BY_NAME
from temporal_analysis.csv_documents import parse_csv, read_csv, serialize_csv

CSV_FIXTURES = TESTS_ROOT / "fixtures" / "csv"
# Number of columns of each table of Section 7 of the implementation plan.
PLAN_COLUMNS = {
    "repository-qualification": 15,
    "temporal-scopes": 9,
    "tool-scope-mappings": 16,
    "pilot-runs": 15,
    "coverage-results": 20,
    "mutation-results": 18,
    "sfl-results": 30,
    "validation-results": 15,
}


def rows_of(name: str) -> list[dict[str, Any]]:
    return read_csv(CSV_FIXTURES / f"{name}.csv", CONTRACTS_BY_NAME[name])


def serialize(rows: Any, contract_name: str, _source: str = "") -> None:
    serialize_csv(CONTRACTS_BY_NAME[contract_name], rows)


def moment(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


class ContractTestCase(unittest.TestCase):
    def assert_invalid(self, name: str, cases: list[InvalidCase]) -> None:
        assert_invalid_cases(self, rows_of(name), name, cases, validate=serialize)


class TestContracts(unittest.TestCase):
    def test_every_fixture_is_valid_and_canonical(self) -> None:
        for contract in CONTRACTS:
            with self.subTest(contract.name):
                path = CSV_FIXTURES / contract.file_name
                rows = read_csv(path, contract)

                self.assertEqual(serialize_csv(contract, rows), path.read_text(encoding="utf-8"))

    def test_columns_match_the_plan_tables(self) -> None:
        for contract in CONTRACTS:
            with self.subTest(contract.name):
                header = contract.header

                self.assertEqual(len(header), PLAN_COLUMNS[contract.name])
                self.assertEqual(len(set(header)), len(header))
                self.assertEqual([name for name in header if "statement" in name], [])
                self.assertTrue(set(contract.key) <= set(header))
                self.assertTrue(set(contract.order) <= set(header))

    def test_a_dataset_without_records_keeps_a_valid_header(self) -> None:
        for contract in CONTRACTS:
            with self.subTest(contract.name):
                text = serialize_csv(contract, [])

                self.assertEqual(text, ",".join(contract.header) + "\n")
                self.assertEqual(parse_csv(contract, text, "inline"), [])


class TestRepositoryQualification(ContractTestCase):
    def test_violations_report_column_and_reason(self) -> None:
        self.assert_invalid("repository-qualification", [
            ("executed stage with attempt 0", set_field((1, "attempt_number"), 0),
             "$[1].attempt_number", "must be 1 or 2 for an executed stage"),
            ("disposition with an attempt", set_field((3, "attempt_number"), 1),
             "$[3].attempt_number", "must be 0 for queue-disposition"),
            ("failure without a code", set_field((1, "failure_code"), None),
             "$[1].failure_code", "must be filled when status is failed"),
            ("code on a passed stage", set_field((2, "failure_code"), "fixture-code"),
             "$[2].failure_code", "must be empty unless status is failed"),
            ("executed stage without evidence", set_field((1, "evidence_path"), None),
             "$[1].evidence_path", "must be filled when a stage was executed"),
            ("bug id on the general subject", set_field((1, "benchmark_bug_id"), "1"),
             "$[1].benchmark_bug_id", "must be empty for the general subject"),
            ("bug id different from the subject", set_field((0, "benchmark_bug_id"), "2"),
             "$[0].benchmark_bug_id", "equal qualification_subject"),
            ("benchmark of another language", set_field((4, "benchmark"), "defects4j"),
             "$[4].benchmark", "a python family uses 'bugsinpy'"),
            ("repository as a path", set_field((0, "repository_url"), "../fixture-java"),
             "$[0].repository_url", "must be an https URL"),
            ("image tag instead of a digest", set_field((0, "image_digest"), "fixture:1"),
             "$[0].image_digest", "must be an immutable OCI digest"),
            ("repeated key", lambda rows: rows.append(dict(rows[1])),
             "$[5]", "repeats the key"),
        ])


class TestTemporalScopes(ContractTestCase):
    def test_violations_report_column_and_reason(self) -> None:
        self.assert_invalid("temporal-scopes", [
            ("full window with a cutoff",
             set_field((0, "cutoff_utc"), moment("2025-10-31T12:00:00")),
             "$[0].cutoff_utc", "must be empty for the full window"),
            ("restricted window without a cutoff", set_field((2, "cutoff_utc"), None),
             "$[2].cutoff_utc", "must be filled for a restricted window"),
            ("unknown unit", set_field((0, "unit_id"), "java-core"),
             "$[0].unit_id", "is not one of"),
            ("negative distance", set_field((0, "evidence_first_parent_distance"), -1),
             "$[0].evidence_first_parent_distance", "less than the minimum of 0"),
        ])


class TestToolScopeMappings(ContractTestCase):
    def test_a_failure_without_an_entity_is_representable(self) -> None:
        rows = rows_of("tool-scope-mappings")
        failed = [row for row in rows if row["mapping_status"] == "failed"]

        self.assertEqual(len(failed), 1)
        self.assertIsNone(failed[0]["native_entity_type"])
        self.assertIsNone(failed[0]["native_entity"])

    def test_violations_report_column_and_reason(self) -> None:
        self.assert_invalid("tool-scope-mappings", [
            ("mapped without an entity", set_field((0, "native_entity_type"), None),
             "$[0].native_entity_type", "must be filled when mapping_status is 'mapped'"),
            ("not applicable with an entity type", set_field((3, "native_entity_type"), "class"),
             "$[3].native_entity_type", "must be empty when mapping_status is 'not-applicable'"),
            ("entity without its type", set_field((0, "native_entity_type"), None),
             "$[0].native_entity", "must be filled exactly when native_entity_type is"),
            ("mapped with a reason", set_field((0, "mapping_reason"), "Fixture: reason."),
             "$[0].mapping_reason", "must be empty when mapping_status is 'mapped'"),
            ("failure without a reason", set_field((4, "mapping_reason"), None),
             "$[4].mapping_reason", "must be filled unless mapping_status is 'mapped'"),
            ("mapped without a filter", set_field((0, "filter_config_path"), None),
             "$[0].filter_config_path", "must be filled when mapping_status is 'mapped'"),
            ("derived without provenance", set_field((2, "provenance"), None),
             "$[2].provenance", "must be filled for a derived mapping"),
            ("direct with provenance", set_field((0, "provenance"), "Fixture: provenance."),
             "$[0].provenance", "must be empty unless the mapping is derived"),
            ("failure marked as not applicable",
             set_field((4, "track_scope_status"), "not-applicable"),
             "$[4].track_scope_status", "must be 'applicable' when mapping_status is 'failed'"),
            ("condition of another window", set_field((0, "window"), "3"),
             "$[0].condition_id", "must be 'java-general-coverage-jacoco-3m'"),
            ("python tool in a java condition", set_field((0, "tool"), "coverage.py"),
             "$[0].tool", "is a python tool"),
        ])


class TestPilotRuns(ContractTestCase):
    def test_violations_report_column_and_reason(self) -> None:
        self.assert_invalid("pilot-runs", [
            ("retry reason in attempt 1", set_field((0, "retry_reason"), "Fixture: retry."),
             "$[0].retry_reason", "must be empty in attempt 1"),
            ("attempt 2 without a retry reason", set_field((2, "retry_reason"), None),
             "$[2].retry_reason", "must be filled in attempt 2"),
            ("completed without an exit code", set_field((0, "native_exit_code"), None),
             "$[0].native_exit_code", "must be filled when result_status is 'completed'"),
            ("duration without a start", set_field((0, "started_at_utc"), None),
             "$[0].execution_duration_seconds", "must be empty when the native start or end"),
            ("end before the start",
             set_field((0, "completed_at_utc"), moment("2026-02-01T10:00:00")),
             "$[0].completed_at_utc", "must not be earlier than started_at_utc"),
            ("result path to another file",
             set_field((0, "result_path"), "conditions/x/attempts/attempt-1/attempt.json"),
             "$[0].result_path", "must point to a result.json file"),
            ("attempt 3", set_field((2, "attempt_number"), 3),
             "$[2].attempt_number", "greater than the maximum of 2"),
        ])


class TestCoverageResults(ContractTestCase):
    def test_violations_report_column_and_reason(self) -> None:
        self.assert_invalid("coverage-results", [
            ("counters that do not add up", set_field((1, "covered_lines"), 3),
             "$[1].missed_lines", "covered_lines + missed_lines must equal eligible_lines"),
            ("file without lines marked as reported", set_field((0, "report_status"), "reported"),
             "$[0].report_status", "must be 'not-applicable' exactly when eligible_lines is 0"),
            ("coverage without lines", set_field((0, "line_coverage"), Decimal("0")),
             "$[0].line_coverage", "must be empty when eligible_lines is 0"),
            ("validated zero with covered lines",
             lambda rows: rows[2].update(covered_lines=2, missed_lines=0),
             "$[2].covered_lines", "must be 0 when report_status is 'validated-zero'"),
            ("partial branch counters", set_field((1, "covered_branches"), None),
             "$[1].covered_branches", "branch counts must be all filled or all empty"),
            ("branch counters that do not add up", set_field((1, "covered_branches"), 4),
             "$[1].missed_branches", "covered_branches + missed_branches must equal"),
            ("branch coverage without branches", set_field((2, "branch_coverage"), Decimal("0.5")),
             "$[2].branch_coverage", "must be empty without branches"),
        ])


class TestMutationResults(ContractTestCase):
    def test_violations_report_column_and_reason(self) -> None:
        self.assert_invalid("mutation-results", [
            ("adapter status with a native token", set_field((2, "native_status"), "FIXTURE_X"),
             "$[2].native_status", "must be empty when status_source is 'adapter'"),
            ("native status missing", set_field((0, "native_status"), None),
             "$[0].native_status", "must be filled unless status_source is 'adapter'"),
            ("coverage derived without uncovered", set_field((1, "canonical_status"), "survived"),
             "$[1].canonical_status", "must be 'uncovered' when status_source is"),
            ("line 0", set_field((0, "line_number"), 0),
             "$[0].line_number", "less than the minimum of 1"),
        ])


class TestSflResults(ContractTestCase):
    def test_violations_report_column_and_reason(self) -> None:
        self.assert_invalid("sfl-results", [
            ("counts outside the scope", set_field((3, "ef"), 0),
             "$[3].ef", "must be empty outside the scope"),
            ("scope without counts", set_field((0, "ef"), None),
             "$[0].ef", "must be filled in the scope"),
            ("not ranked in the scope", set_field((0, "ranked"), False),
             "$[0].ranked", "must be true exactly in the scope"),
            ("instrumented outside the scope", set_field((3, "instrumented"), True),
             "$[3].instrumented", "must be false outside the scope"),
            ("top-n against the rank", set_field((0, "is_in_top_5"), False),
             "$[0].is_in_top_5", "must be true when window_rank is 2"),
            ("exam on a line that is not ground truth",
             lambda rows: rows[0].update(exam_numerator=2, exam_denominator=3,
                                         exam=Decimal("0.666666666667")),
             "$[0].exam_numerator", "must be empty unless the line is ground truth"),
            ("exam numerator different from the rank", set_field((2, "exam_numerator"), 2),
             "$[2].exam_numerator", "must equal window_rank"),
            ("exam with the wrong ratio", set_field((2, "exam"), Decimal("0.5")),
             "$[2].exam", "must be exam_numerator / exam_denominator = 0.333333333333"),
            ("ground truth in the scope without the exam", set_field((2, "exam_numerator"), None),
             "$[2].exam_numerator", "must be filled for a ground-truth line in the scope"),
        ])


class TestValidationResults(ContractTestCase):
    def test_the_six_track_status_rows_do_not_collide(self) -> None:
        template = rows_of("validation-results")[3]
        rows = [
            dict(template, language=language, track=track, message=f"Fixture: {language} {track}.")
            for language in ("java", "python")
            for track in ("coverage", "mutation", "sfl")
        ]

        text = serialize_csv(CONTRACTS_BY_NAME["validation-results"], rows)

        self.assertEqual(len(parse_csv(CONTRACTS_BY_NAME["validation-results"], text, "inline")), 6)

    def test_violations_report_column_and_reason(self) -> None:
        self.assert_invalid("validation-results", [
            ("condition scope without a window", set_field((2, "window"), None),
             "$[2].window", "must be filled in the condition scope"),
            ("window outside the condition scope", set_field((0, "window"), "full"),
             "$[0].window", "must be empty outside the condition scope"),
            ("condition id outside the condition scope",
             set_field((1, "condition_id"), "java-general-coverage-jacoco-full"),
             "$[1].condition_id", "must be empty outside the condition scope"),
            ("track scope without a language", set_field((3, "language"), None),
             "$[3].language", "must be filled in the track scope"),
            ("track-status in another scope", set_field((5, "rule"), "track-status"),
             "$[5].validation_scope", "must be 'track' for the rule 'track-status'"),
            ("track-status with another value", set_field((3, "observed_value"), "passed"),
             "$[3].observed_value", "must be one of ['validated', 'blocked', 'invalid']"),
            ("unit of another language", set_field((2, "unit_id"), "python-general"),
             "$[2].unit_id", "is not a unit of language 'java'"),
            ("condition id against unit and window", set_field((2, "window"), "6"),
             "$[2].condition_id", "does not match unit_id, track and window"),
        ])


if __name__ == "__main__":
    unittest.main()
