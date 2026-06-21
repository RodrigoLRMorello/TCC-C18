from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from repository_validation.dashboard_data import update_dashboard_snapshot
from repository_validation import validate_repositories, validate_repository_tests


class TestDashboardData(unittest.TestCase):
    def test_generates_compact_snapshot_from_mixed_csv_delimiters(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            candidates = directory / "candidates.csv"
            metadata = directory / "metadata.csv"
            tests = directory / "tests.csv"
            output = directory / "dashboard-data.js"
            candidates.write_text(
                "name,url,language,source\nRepo,https://example.test/repo,Python,GitHub\n",
                encoding="utf-8",
            )
            metadata.write_text(
                '"name","url","github_name_with_owner","error"\n'
                '"Repo","https://example.test/repo","owner/repo",""\n',
                encoding="utf-8",
            )
            tests.write_text(
                '"name";"url";"test_framework_detected";"test_case_count";'
                '"tests_approved";"test_framework_evidence"\n'
                '"Repo";"https://example.test/repo";"pytest";"42";'
                '"approved";"large evidence excluded from snapshot"\n',
                encoding="utf-8",
            )

            update_dashboard_snapshot(
                candidates_path=candidates,
                metadata_path=metadata,
                tests_path=tests,
                output_path=output,
            )

            prefix = "window.DASHBOARD_SNAPSHOT = "
            contents = output.read_text(encoding="utf-8")
            payload = json.loads(contents.removeprefix(prefix).removesuffix(";\n"))
            self.assertEqual(payload["candidates"][0]["language"], "Python")
            self.assertEqual(payload["metadata"][0]["github_name_with_owner"], "owner/repo")
            self.assertEqual(payload["tests"][0]["test_case_count"], "42")
            self.assertNotIn("test_framework_evidence", payload["tests"][0])

    def test_does_not_replace_existing_snapshot_when_input_is_invalid(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            valid = directory / "valid.csv"
            missing = directory / "missing.csv"
            output = directory / "dashboard-data.js"
            valid.write_text("name,url\nRepo,https://example.test/repo\n", encoding="utf-8")
            output.write_text("existing snapshot\n", encoding="utf-8")

            with self.assertRaises(FileNotFoundError):
                update_dashboard_snapshot(
                    candidates_path=valid,
                    metadata_path=missing,
                    tests_path=valid,
                    output_path=output,
                )

            self.assertEqual(output.read_text(encoding="utf-8"), "existing snapshot\n")

    @mock.patch.object(validate_repositories, "update_dashboard_snapshot")
    @mock.patch.object(validate_repositories, "write_results")
    @mock.patch.object(validate_repositories, "read_candidates", return_value=[])
    @mock.patch.object(validate_repositories, "parse_args")
    def test_metadata_validation_refreshes_dashboard_after_writing_results(
        self,
        parse_args: mock.Mock,
        read_candidates: mock.Mock,
        write_results: mock.Mock,
        refresh_dashboard: mock.Mock,
    ) -> None:
        input_path = Path("candidates.csv")
        output_path = Path("metadata.csv")
        parse_args.return_value = SimpleNamespace(
            input=input_path,
            output=output_path,
            min_age_years=2,
            max_last_commit_months=6,
            min_stars=100,
            min_commits=500,
        )

        self.assertEqual(validate_repositories.main(), 0)

        write_results.assert_called_once_with(output_path, [])
        refresh_dashboard.assert_called_once_with(
            candidates_path=input_path,
            metadata_path=output_path,
        )

    @mock.patch.object(validate_repository_tests, "update_dashboard_snapshot")
    @mock.patch.object(validate_repository_tests, "write_test_validation_results")
    @mock.patch.object(
        validate_repository_tests,
        "read_validation_results",
        return_value=(["name", "url"], []),
    )
    @mock.patch.object(validate_repository_tests, "parse_args")
    def test_test_validation_refreshes_dashboard_after_writing_results(
        self,
        parse_args: mock.Mock,
        read_results: mock.Mock,
        write_results: mock.Mock,
        refresh_dashboard: mock.Mock,
    ) -> None:
        input_path = Path("metadata.csv")
        output_path = Path("tests.csv")
        parse_args.return_value = SimpleNamespace(
            input=input_path,
            output=output_path,
            min_test_cases=500,
            batch_size=None,
            batch_number=1,
            no_resume=False,
        )

        self.assertEqual(validate_repository_tests.main(), 0)

        write_results.assert_called_once_with(output_path, ["name", "url"], [])
        refresh_dashboard.assert_called_once_with(
            metadata_path=input_path,
            tests_path=output_path,
        )


if __name__ == "__main__":
    unittest.main()
