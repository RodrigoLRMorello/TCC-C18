from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from temporal_analysis.csv_contracts import (
    CSV_CONTRACTS,
    CsvContractError,
    csv_headers,
    parse_csv_records,
    read_csv_records,
    serialize_csv_records,
    validate_csv_records,
    write_csv_records,
)


SHA = "a" * 40
TIMESTAMP = "2026-09-12T12:00:00Z"


def qualification_record(**changes: object) -> dict[str, object]:
    record: dict[str, object] = {
        "language": "java",
        "candidate_rank": 1,
        "repository_family_id": "csv",
        "repository_url": "https://example.invalid/apache/commons-csv",
        "benchmark": "defects4j",
        "qualification_subject": "general",
        "benchmark_bug_id": None,
        "stage": "screening-recheck",
        "attempt_number": 1,
        "status": "passed",
        "failure_code": None,
        "message": "Candidate passed the recheck.",
        "evidence_path": "raw/preflight/java/1/general/screening/result.json",
        "image_digest": None,
        "checked_at_utc": TIMESTAMP,
    }
    record.update(changes)
    return record


def mapping_failure_record(**changes: object) -> dict[str, object]:
    record: dict[str, object] = {
        "condition_id": "java-general-coverage-jacoco-full",
        "unit_id": "java-general",
        "language": "java",
        "track": "coverage",
        "tool": "jacoco",
        "tool_version": "0.8.12",
        "window": "full",
        "source_path": "src/main/java/Example.java",
        "track_scope_status": "applicable",
        "native_entity_type": None,
        "native_entity": None,
        "mapping_relationship": None,
        "mapping_status": "failed",
        "mapping_reason": "No native entity could be identified.",
        "provenance": None,
        "filter_config_path": None,
    }
    record.update(changes)
    return record


def temporal_scope_record(**changes: object) -> dict[str, object]:
    record: dict[str, object] = {
        "unit_id": "java-general",
        "window": "full",
        "source_path": "src/main/java/Example.java",
        "anchor_sha": SHA,
        "cutoff_utc": None,
        "evidence_commit_sha": SHA,
        "evidence_committer_date_utc": TIMESTAMP,
        "evidence_first_parent_distance": 0,
        "source_loc": 24,
    }
    record.update(changes)
    return record


def pilot_run_record(**changes: object) -> dict[str, object]:
    record: dict[str, object] = {
        "condition_id": "java-general-coverage-jacoco-full",
        "unit_id": "java-general",
        "language": "java",
        "track": "coverage",
        "tool": "jacoco",
        "tool_version": "0.8.12",
        "window": "full",
        "attempt_number": 1,
        "result_status": "completed",
        "retry_reason": None,
        "started_at_utc": TIMESTAMP,
        "completed_at_utc": "2026-09-12T12:00:01Z",
        "execution_duration_seconds": Decimal("1.2500000000005"),
        "native_exit_code": 0,
        "result_path": "conditions/java-general-coverage-jacoco-full/attempts/attempt-1/result.json",
    }
    record.update(changes)
    return record


def mutation_record(**changes: object) -> dict[str, object]:
    record: dict[str, object] = {
        "condition_id": "java-general-mutation-pit-full",
        "attempt_number": 1,
        "unit_id": "java-general",
        "language": "java",
        "tool": "pit",
        "tool_version": "1.17.3",
        "anchor_sha": SHA,
        "window": "full",
        "native_mutant_key": "MATH:7:1",
        "source_path": "src/main/java/Example.java",
        "line_number": 7,
        "operator_family": "MATH",
        "operator_native": "MATH",
        "native_status": "KILLED",
        "canonical_status": "killed",
        "status_source": "native",
        "status_detail": "Killed by the original test suite.",
        "raw_artifact_path": "conditions/java-general-mutation-pit-full/attempts/attempt-1/raw/mutations.xml",
    }
    record.update(changes)
    return record


def coverage_record(**changes: object) -> dict[str, object]:
    record: dict[str, object] = {
        "condition_id": "java-general-coverage-jacoco-full",
        "attempt_number": 1,
        "unit_id": "java-general",
        "language": "java",
        "tool": "jacoco",
        "tool_version": "0.8.12",
        "anchor_sha": SHA,
        "window": "full",
        "source_path": "src/main/java/Example.java",
        "report_status": "reported",
        "eligible_lines": 3,
        "covered_lines": 1,
        "missed_lines": 2,
        "line_coverage": Decimal("0.333333333333"),
        "eligible_branches": 3,
        "covered_branches": 1,
        "missed_branches": 2,
        "branch_coverage": Decimal("0.333333333333"),
        "validation_status": "valid",
        "raw_artifact_path": "conditions/java-general-coverage-jacoco-full/attempts/attempt-1/raw/report.xml",
    }
    record.update(changes)
    return record


def sfl_record(**changes: object) -> dict[str, object]:
    record: dict[str, object] = {
        "condition_id": "java-benchmark-defect-sfl-jaguar-full",
        "attempt_number": 1,
        "unit_id": "java-benchmark-defect",
        "bug_id": "1",
        "language": "java",
        "collector_tool": "jaguar",
        "collector_tool_version": "2.0.0",
        "formula": "ochiai",
        "window": "full",
        "source_path": "src/main/java/Example.java",
        "line_number": 7,
        "in_scope": True,
        "instrumented": True,
        "ranked": True,
        "ef": 1,
        "ep": 0,
        "nf": 0,
        "np": 1,
        "suspiciousness": Decimal("1"),
        "window_rank": 1,
        "tie_size": 1,
        "is_ground_truth": True,
        "is_in_top_5": True,
        "is_in_top_10": True,
        "is_in_top_20": True,
        "is_in_top_30": True,
        "exam_numerator": 1,
        "exam_denominator": 1,
        "exam": Decimal("1"),
        "raw_artifact_path": "conditions/java-benchmark-defect-sfl-jaguar-full/attempts/attempt-1/raw/spectrum.json",
    }
    record.update(changes)
    return record


def track_status_record(language: str, track: str) -> dict[str, object]:
    return {
        "validation_scope": "track",
        "condition_id": None,
        "attempt_number": None,
        "unit_id": None,
        "language": language,
        "track": track,
        "window": None,
        "artifact": "pilot-summary.md",
        "rule": "track-status",
        "observed_value": "blocked",
        "expected_value": None,
        "status": "blocked",
        "message": "The track has not been executed.",
        "evidence_path": None,
        "checked_at_utc": TIMESTAMP,
    }


class CsvContractTests(unittest.TestCase):
    def test_every_contract_writes_and_reads_a_header_only_file(self) -> None:
        for dataset, contract in CSV_CONTRACTS.items():
            with self.subTest(dataset=dataset):
                serialized = serialize_csv_records(dataset, [])

                self.assertEqual(serialized, ",".join(contract.headers) + "\n")
                self.assertEqual(parse_csv_records(serialized, dataset), ())

    def test_each_contract_accepts_a_representative_valid_record(self) -> None:
        records_by_dataset = {
            "repository-qualification": qualification_record(),
            "temporal-scopes": temporal_scope_record(),
            "tool-scope-mappings": mapping_failure_record(),
            "pilot-runs": pilot_run_record(),
            "coverage-results": coverage_record(),
            "mutation-results": mutation_record(),
            "sfl-results": sfl_record(),
            "validation-results": track_status_record("java", "coverage"),
        }
        for dataset, record in records_by_dataset.items():
            with self.subTest(dataset=dataset):
                serialized = serialize_csv_records(dataset, [record])
                parsed = parse_csv_records(serialized, dataset)

                self.assertEqual(len(parsed), 1)

    def test_round_trip_preserves_unicode_quotes_commas_nulls_and_order(self) -> None:
        first = qualification_record(
            candidate_rank=1,
            message='Café, "quoted" evidence is valid.',
        )
        second = qualification_record(
            candidate_rank=2,
            qualification_subject="benchmark-1",
            benchmark_bug_id="1",
            message="A second candidate.",
        )

        serialized = serialize_csv_records("repository-qualification", [second, first])
        records = parse_csv_records(serialized, "repository-qualification")

        self.assertIn('"Café, ""quoted"" evidence is valid."', serialized)
        self.assertEqual([record["candidate_rank"] for record in records], [1, 2])
        self.assertIsNone(records[0]["benchmark_bug_id"])
        self.assertEqual(records[0]["message"], first["message"])
        self.assertEqual(
            records[0]["checked_at_utc"],
            datetime(2026, 9, 12, 12, 0, tzinfo=timezone.utc),
        )

    def test_decimal_serialization_rounds_half_even_and_parses_as_decimal(self) -> None:
        serialized = serialize_csv_records("pilot-runs", [pilot_run_record()])
        records = parse_csv_records(serialized, "pilot-runs")

        self.assertIn(",1.25,0,", serialized)
        self.assertEqual(records[0]["execution_duration_seconds"], Decimal("1.25"))

    def test_write_uses_utf8_without_bom_and_reader_returns_typed_values(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "coverage-results.csv"
            write_csv_records(path, "coverage-results", [coverage_record()])
            raw = path.read_bytes()
            records = read_csv_records(path, "coverage-results")

        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
        self.assertNotIn(b"\r", raw)
        self.assertEqual(records[0]["line_coverage"], Decimal("0.333333333333"))
        self.assertIsInstance(records[0]["attempt_number"], int)

    def test_validator_rejects_duplicate_key_and_invalid_nullability(self) -> None:
        duplicate = coverage_record(raw_artifact_path="raw/another-report.xml")
        with self.assertRaises(CsvContractError) as duplicate_context:
            serialize_csv_records("coverage-results", [coverage_record(), duplicate])
        self.assertIn("duplicates key", str(duplicate_context.exception))

        invalid_null = coverage_record(covered_lines=None)
        with self.assertRaises(CsvContractError) as null_context:
            serialize_csv_records("coverage-results", [invalid_null])
        self.assertIn("covered_lines", str(null_context.exception))
        self.assertIn("must not be null", str(null_context.exception))

    def test_validator_rejects_records_that_are_not_in_documented_order(self) -> None:
        first = qualification_record(candidate_rank=1)
        second = qualification_record(candidate_rank=2)

        with self.assertRaises(CsvContractError) as context:
            validate_csv_records("repository-qualification", [second, first])

        self.assertIn("deterministic order", str(context.exception))

    def test_mapping_failure_without_native_entity_is_representable(self) -> None:
        serialized = serialize_csv_records("tool-scope-mappings", [mapping_failure_record()])
        record = parse_csv_records(serialized, "tool-scope-mappings")[0]

        self.assertEqual(record["mapping_status"], "failed")
        self.assertIsNone(record["native_entity_type"])
        self.assertIsNone(record["native_entity"])
        self.assertIsNone(record["filter_config_path"])

    def test_six_track_status_rows_without_units_have_distinct_keys(self) -> None:
        records = [
            track_status_record(language, track)
            for language in ("java", "python")
            for track in ("coverage", "mutation", "sfl")
        ]

        serialized = serialize_csv_records("validation-results", records)
        parsed = parse_csv_records(serialized, "validation-results")

        self.assertEqual(len(parsed), 6)
        self.assertEqual(
            {(record["language"], record["track"]) for record in parsed},
            {
                ("java", "coverage"),
                ("java", "mutation"),
                ("java", "sfl"),
                ("python", "coverage"),
                ("python", "mutation"),
                ("python", "sfl"),
            },
        )

    def test_condition_order_is_explicit_when_records_span_conditions(self) -> None:
        java = pilot_run_record(condition_id="java-general-coverage-jacoco-full")
        python = pilot_run_record(
            condition_id="python-general-coverage-coverage-py-full",
            unit_id="python-general",
            language="python",
            tool="coverage.py",
        )
        order = [python["condition_id"], java["condition_id"]]

        serialized = serialize_csv_records("pilot-runs", [java, python], condition_order=order)
        records = parse_csv_records("".join(serialized), "pilot-runs", condition_order=order)

        self.assertEqual(records[0]["condition_id"], python["condition_id"])
        with self.assertRaises(CsvContractError) as context:
            serialize_csv_records("pilot-runs", [java, python])
        self.assertIn("condition_order", str(context.exception))

    def test_contract_rejects_unsafe_paths_and_noncanonical_decimal_input(self) -> None:
        with self.assertRaises(CsvContractError) as path_context:
            serialize_csv_records(
                "coverage-results",
                [coverage_record(source_path="src//main/java/Example.java")],
            )
        self.assertIn("source_path", str(path_context.exception))

        serialized = serialize_csv_records("coverage-results", [coverage_record()])
        noncanonical = serialized.replace("0.333333333333", "0.3333333333330", 1)
        with self.assertRaises(CsvContractError) as decimal_context:
            parse_csv_records(noncanonical, "coverage-results")
        self.assertIn("canonical decimal", str(decimal_context.exception))

    def test_headers_match_contract_and_never_include_statements(self) -> None:
        self.assertEqual(
            csv_headers("coverage-results"),
            CSV_CONTRACTS["coverage-results"].headers,
        )
        self.assertFalse(
            any("statement" in header for header in csv_headers("coverage-results"))
        )

    def test_reader_rejects_wrong_headers_bom_and_missing_final_lf(self) -> None:
        header = ",".join(csv_headers("temporal-scopes"))
        with self.assertRaises(CsvContractError) as header_context:
            parse_csv_records(header.replace("unit_id", "wrong") + "\n", "temporal-scopes")
        self.assertIn("header", str(header_context.exception))

        with self.assertRaises(CsvContractError) as bom_context:
            parse_csv_records(b"\xef\xbb\xbf" + header.encode("utf-8") + b"\n", "temporal-scopes")
        self.assertIn("BOM", str(bom_context.exception))

        with self.assertRaises(CsvContractError) as newline_context:
            parse_csv_records(header, "temporal-scopes")
        self.assertIn("end with LF", str(newline_context.exception))


if __name__ == "__main__":
    unittest.main()
