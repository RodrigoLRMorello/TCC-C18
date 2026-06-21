from __future__ import annotations

import csv
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from repository_validation.test_validation_csv_files import (
    read_validation_results,
    write_test_validation_results,
)
from repository_validation.test_validation_models import TestValidationThresholds
from repository_validation.test_validation_rows import build_test_validation_row
from repository_validation.validate_repository_tests import (
    build_resume_cache,
    build_existing_result_cache,
    is_row_in_batch,
    validate_batch_arguments,
)


class TestValidationCsvFiles(unittest.TestCase):
    def test_reads_existing_validation_csv(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            csv_path = Path(temporary_directory) / "input.csv"
            csv_path.write_text(
                "name,url,language,source,default_branch\n"
                "repo,https://github.com/example/repo,Python,GitHub,main\n",
                encoding="utf-8",
            )

            fieldnames, rows = read_validation_results(csv_path)

            self.assertEqual(
                fieldnames, ["name", "url", "language", "source", "default_branch"]
            )
            self.assertEqual(rows[0]["default_branch"], "main")

    def test_writes_output_with_appended_columns(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            csv_path = Path(temporary_directory) / "output.csv"

            write_test_validation_results(
                csv_path,
                ["name", "url"],
                [
                    {
                        "name": "repo",
                        "url": "https://github.com/example/repo",
                        "tests_approved": "approved",
                    }
                ],
            )

            with csv_path.open("r", encoding="utf-8", newline="") as csv_file:
                reader = csv.DictReader(csv_file, delimiter=";")
                self.assertIn("tests_approved", reader.fieldnames or [])
                first_row = next(reader)

            self.assertEqual(first_row["tests_approved"], "approved")

            raw_output = csv_path.read_text(encoding="utf-8")
            self.assertIn('";"', raw_output)
            self.assertIn('"approved"', raw_output)

    def test_resume_cache_reuses_only_successful_rows(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            csv_path = Path(temporary_directory) / "output.csv"
            csv_path.write_text(
                "url,language,default_branch,test_framework_detected,test_framework_evidence,"
                "test_case_count,test_files_count,test_validation_reasons,tests_approved,"
                "test_collection_error\n"
                "https://github.com/example/ok,Python,main,pytest,evidence,10,1,,approved,\n"
                "https://github.com/example/fail,Python,main,,,,,failed,rejected,boom\n",
                encoding="utf-8",
            )

            cache = build_resume_cache(csv_path, enabled=True)

            self.assertIn(1, cache)
            self.assertNotIn(2, cache)

    def test_resume_cache_does_not_reuse_unprocessed_blank_rows(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            csv_path = Path(temporary_directory) / "output.csv"
            csv_path.write_text(
                "url,language,default_branch,test_framework_detected,test_framework_evidence,"
                "test_case_count,test_files_count,test_validation_reasons,tests_approved,"
                "test_collection_error\n"
                "https://github.com/example/pending,Python,main,,,,,,,\n",
                encoding="utf-8",
            )

            cache = build_resume_cache(csv_path, enabled=True)

            self.assertNotIn(1, cache)

    def test_resume_cache_preserves_duplicate_repositories_by_row_index(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            csv_path = Path(temporary_directory) / "output.csv"
            csv_path.write_text(
                "url,language,default_branch,test_framework_detected,test_framework_evidence,"
                "test_case_count,test_files_count,test_validation_reasons,tests_approved,"
                "test_collection_error\n"
                "https://github.com/example/repo,Python,main,pytest,first,10,1,,approved,\n"
                "https://github.com/example/repo,Python,main,pytest,second,12,2,,approved,\n",
                encoding="utf-8",
            )

            cache = build_resume_cache(csv_path, enabled=True)

            self.assertEqual(cache[1]["test_framework_evidence"], "first")
            self.assertEqual(cache[2]["test_framework_evidence"], "second")

    def test_existing_result_cache_is_available_for_batch_preservation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            csv_path = Path(temporary_directory) / "output.csv"
            csv_path.write_text(
                "url,language,default_branch,test_framework_detected,test_framework_evidence,"
                "test_case_count,test_files_count,test_validation_reasons,tests_approved,"
                "test_collection_error\n"
                "https://github.com/example/repo,Python,main,pytest,evidence,10,1,,approved,\n",
                encoding="utf-8",
            )

            cache = build_existing_result_cache(csv_path, enabled=True)

            self.assertEqual(cache[1]["tests_approved"], "approved")

    def test_row_batch_selection_uses_one_based_batch_numbers(self) -> None:
        self.assertTrue(is_row_in_batch(1, batch_size=5, batch_number=1))
        self.assertTrue(is_row_in_batch(5, batch_size=5, batch_number=1))
        self.assertFalse(is_row_in_batch(6, batch_size=5, batch_number=1))
        self.assertTrue(is_row_in_batch(6, batch_size=5, batch_number=2))
        self.assertTrue(is_row_in_batch(10, batch_size=5, batch_number=2))
        self.assertFalse(is_row_in_batch(11, batch_size=5, batch_number=2))

    def test_batch_argument_validation_rejects_non_positive_values(self) -> None:
        with self.assertRaises(ValueError):
            validate_batch_arguments(0, 1)
        with self.assertRaises(ValueError):
            validate_batch_arguments(5, 0)


class TestValidationRows(unittest.TestCase):
    @mock.patch("repository_validation.test_validation_rows.get_raw_file_content")
    @mock.patch("repository_validation.test_validation_rows.get_blob_content")
    @mock.patch("repository_validation.test_validation_rows.get_file_content")
    @mock.patch("repository_validation.test_validation_rows.list_repository_tree")
    def test_builds_row_with_detected_tests(
        self,
        list_repository_tree: mock.Mock,
        get_file_content: mock.Mock,
        get_blob_content: mock.Mock,
        get_raw_file_content: mock.Mock,
    ) -> None:
        list_repository_tree.return_value = [
            {"path": "pyproject.toml", "type": "blob", "sha": "config-sha", "size": 32},
            {"path": "tests/test_api.py", "type": "blob", "sha": "test-sha", "size": 40},
        ]
        get_raw_file_content.side_effect = lambda owner, repo, path, ref: {
            "pyproject.toml": "[tool.pytest.ini_options]",
            "tests/test_api.py": "def test_value():\n    assert True\n",
        }[path]

        row = build_test_validation_row(
            {
                "name": "repo",
                "url": "https://github.com/example/repo",
                "language": "Python",
                "default_branch": "main",
            },
            TestValidationThresholds(min_test_cases=1),
        )

        self.assertEqual(row["test_framework_detected"], "pytest")
        self.assertEqual(row["test_case_count"], 1)
        self.assertEqual(row["tests_approved"], "approved")
        self.assertEqual(row["test_collection_error"], "")
        get_blob_content.assert_not_called()
        get_file_content.assert_not_called()

    @mock.patch("repository_validation.test_validation_rows.get_raw_file_content")
    @mock.patch("repository_validation.test_validation_rows.get_blob_content")
    @mock.patch("repository_validation.test_validation_rows.get_file_content")
    @mock.patch("repository_validation.test_validation_rows.list_repository_tree")
    def test_falls_back_to_contents_api_when_blob_auth_fails(
        self,
        list_repository_tree: mock.Mock,
        get_file_content: mock.Mock,
        get_blob_content: mock.Mock,
        get_raw_file_content: mock.Mock,
    ) -> None:
        list_repository_tree.return_value = [
            {"path": "pyproject.toml", "type": "blob", "sha": "config-sha", "size": 32},
            {"path": "tests/test_api.py", "type": "blob", "sha": "test-sha", "size": 40},
        ]
        get_raw_file_content.side_effect = RuntimeError("raw download failed")
        get_blob_content.side_effect = RuntimeError("gh: Bad credentials (HTTP 401)")
        get_file_content.side_effect = lambda owner, repo, path, ref: {
            "pyproject.toml": "[tool.pytest.ini_options]",
            "tests/test_api.py": "def test_value():\n    assert True\n",
        }[path]

        row = build_test_validation_row(
            {
                "name": "repo",
                "url": "https://github.com/example/repo",
                "language": "Python",
                "default_branch": "main",
            },
            TestValidationThresholds(min_test_cases=1),
        )

        self.assertEqual(row["test_framework_detected"], "pytest")
        self.assertEqual(row["test_case_count"], 1)
        self.assertEqual(row["tests_approved"], "approved")
        self.assertEqual(row["test_collection_error"], "")

    @mock.patch("repository_validation.test_validation_rows.get_raw_file_content")
    @mock.patch("repository_validation.test_validation_rows.get_blob_content")
    @mock.patch("repository_validation.test_validation_rows.get_file_content")
    @mock.patch("repository_validation.test_validation_rows.list_repository_tree")
    def test_empty_blobs_do_not_fail_collection(
        self,
        list_repository_tree: mock.Mock,
        get_file_content: mock.Mock,
        get_blob_content: mock.Mock,
        get_raw_file_content: mock.Mock,
    ) -> None:
        list_repository_tree.return_value = [
            {
                "path": "tests/test_empty.py",
                "type": "blob",
                "sha": "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
                "size": 0,
            },
            {"path": "tests/test_api.py", "type": "blob", "sha": "test-sha", "size": 40},
        ]
        get_raw_file_content.return_value = "def test_value():\n    assert True\n"

        row = build_test_validation_row(
            {
                "name": "repo",
                "url": "https://github.com/example/repo",
                "language": "Python",
                "default_branch": "main",
            },
            TestValidationThresholds(min_test_cases=1),
        )

        self.assertEqual(row["test_case_count"], 1)
        self.assertEqual(row["test_collection_error"], "")
        get_blob_content.assert_not_called()
        get_file_content.assert_not_called()

    @mock.patch("repository_validation.test_validation_rows.list_repository_tree")
    def test_collects_error_without_stopping(self, list_repository_tree: mock.Mock) -> None:
        list_repository_tree.side_effect = RuntimeError("boom")

        row = build_test_validation_row(
            {
                "name": "repo",
                "url": "https://github.com/example/repo",
                "language": "Python",
                "default_branch": "main",
            },
            TestValidationThresholds(min_test_cases=1),
        )

        self.assertEqual(row["test_collection_error"], "boom")
        self.assertEqual(row["test_framework_detected"], "")


if __name__ == "__main__":
    unittest.main()
