from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from temporal_analysis.artifacts import ArtifactStore
from temporal_analysis.csv_contracts import read_csv_records
from temporal_analysis.report import TRACK_COMBINATIONS, generate_partial_report


CHECKED_AT = datetime(2026, 9, 13, 12, 0, tzinfo=timezone.utc)


def preliminary_manifest() -> dict[str, object]:
    return {
        "manifest_schema_version": 1,
        "stage": "preliminary",
        "queue_version": 1,
        "screening": {
            "minimum_age_months": 24,
            "maximum_inactivity_months": 6,
            "minimum_collected_tests": 100,
        },
        "project_profiles": [
            "profiles/java-csv.json",
            "profiles/java-jsoup.json",
            "profiles/java-codec.json",
            "profiles/python-tornado.json",
            "profiles/python-luigi.json",
            "profiles/python-scrapy.json",
        ],
    }


def invalid_pilot_run() -> dict[str, object]:
    return {
        "condition_id": "java-general-coverage-jacoco-full",
        "unit_id": "java-general",
        "language": "java",
        "track": "coverage",
        "tool": "jacoco",
        "tool_version": "1.0.0",
        "window": "full",
        "attempt_number": 1,
        "result_status": "invalid",
        "retry_reason": None,
        "started_at_utc": None,
        "completed_at_utc": None,
        "execution_duration_seconds": None,
        "native_exit_code": None,
        "result_path": "conditions/java-general-coverage-jacoco-full/attempts/attempt-1/result.json",
    }


class PartialReportTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.artifacts_root = Path(self.temporary_directory.name) / "artifacts"

    def write_valid_preliminary_manifest(self) -> Path:
        profiles = self.artifacts_root / "profiles"
        profiles.mkdir(parents=True)
        for profile_name in preliminary_manifest()["project_profiles"]:
            profile_path = self.artifacts_root / str(profile_name)
            profile_path.write_text("{}\n", encoding="utf-8")
        manifest_path = self.artifacts_root / "manifest.input.json"
        manifest_path.write_text(
            json.dumps(preliminary_manifest()) + "\n",
            encoding="utf-8",
        )
        return manifest_path

    def generate(self, manifest_path: Path):
        return generate_partial_report(
            manifest_path,
            self.artifacts_root,
            checked_at_utc=CHECKED_AT,
        )

    def validation_records(self) -> tuple[dict[str, object], ...]:
        return read_csv_records(
            self.artifacts_root / "validation-results.csv",
            "validation-results",
        )

    def test_preliminary_manifest_writes_a_conservative_six_track_no_go(self) -> None:
        outcome = self.generate(self.write_valid_preliminary_manifest())
        summary = outcome.summary_path.read_text(encoding="utf-8")
        track_records = [
            record
            for record in self.validation_records()
            if record["rule"] == "track-status"
        ]

        self.assertEqual(outcome.decision, "no-go")
        self.assertEqual(outcome.reason_code, "manifest-not-locked")
        self.assertEqual(len(track_records), 6)
        self.assertEqual(
            {(record["language"], record["track"]) for record in track_records},
            set(TRACK_COMBINATIONS),
        )
        self.assertTrue(all(record["status"] == "blocked" for record in track_records))
        self.assertIn("not materialized", summary)
        self.assertIn("[manifest.input.json](manifest.input.json)", summary)
        self.assertIn("[validation-results.csv](validation-results.csv)", summary)
        self.assertNotIn("cross-check", summary.lower())
        self.assertTrue((self.artifacts_root / "manifest.input.json").is_file())
        self.assertTrue((self.artifacts_root / "validation-results.csv").is_file())

    def test_malformed_manifest_is_diagnosed_without_running_a_pilot_stage(self) -> None:
        self.artifacts_root.mkdir(parents=True)
        manifest_path = self.artifacts_root / "broken.json"
        manifest_path.write_text("{\n", encoding="utf-8")

        outcome = self.generate(manifest_path)
        summary = outcome.summary_path.read_text(encoding="utf-8")
        manifest_record = next(
            record
            for record in self.validation_records()
            if record["rule"] == "manifest-schema"
        )

        self.assertEqual(outcome.decision, "no-go")
        self.assertEqual(outcome.reason_code, "manifest-invalid")
        self.assertEqual(manifest_record["status"], "invalid")
        self.assertIn("cannot be read", str(manifest_record["message"]))
        self.assertIn("manifest-invalid", summary)

    def test_header_only_csv_is_absent_data_not_a_zero_metric(self) -> None:
        manifest_path = self.write_valid_preliminary_manifest()
        ArtifactStore(self.artifacts_root).rebuild_csv("coverage-results", [])

        outcome = self.generate(manifest_path)
        summary = outcome.summary_path.read_text(encoding="utf-8")
        coverage_validation = next(
            record
            for record in self.validation_records()
            if record["artifact"] == "coverage-results.csv"
        )

        self.assertEqual(outcome.decision, "no-go")
        self.assertEqual(coverage_validation["status"], "valid")
        self.assertEqual(coverage_validation["observed_value"], "0 record(s)")
        self.assertIn("not a zero scientific result", summary)
        self.assertIn("[coverage-results.csv](coverage-results.csv)", summary)

    def test_invalid_recorded_condition_remains_visible_and_invalidates_its_track(self) -> None:
        manifest_path = self.write_valid_preliminary_manifest()
        ArtifactStore(self.artifacts_root).rebuild_csv("pilot-runs", [invalid_pilot_run()])

        outcome = self.generate(manifest_path)
        summary = outcome.summary_path.read_text(encoding="utf-8")
        condition_record = next(
            record
            for record in self.validation_records()
            if record["validation_scope"] == "condition"
        )
        track_record = next(
            record
            for record in self.validation_records()
            if record["rule"] == "track-status"
            and record["language"] == "java"
            and record["track"] == "coverage"
        )

        self.assertEqual(outcome.decision, "no-go")
        self.assertEqual(outcome.reason_code, "condition-invalid")
        self.assertEqual(condition_record["status"], "invalid")
        self.assertEqual(condition_record["observed_value"], "invalid")
        self.assertEqual(track_record["status"], "invalid")
        self.assertIn("java-general-coverage-jacoco-full", summary)
        self.assertIn("condition-invalid", summary)


if __name__ == "__main__":
    unittest.main()
