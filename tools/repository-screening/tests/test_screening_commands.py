from __future__ import annotations

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from repository_validation import validate_repositories, validate_repository_tests


class TestScreeningCommands(unittest.TestCase):
    @mock.patch.object(validate_repositories, "write_results")
    @mock.patch.object(validate_repositories, "read_candidates", return_value=[])
    @mock.patch.object(validate_repositories, "parse_args")
    def test_metadata_validation_writes_results(
        self,
        parse_args: mock.Mock,
        read_candidates: mock.Mock,
        write_results: mock.Mock,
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

        read_candidates.assert_called_once_with(input_path)
        write_results.assert_called_once_with(output_path, [])

    @mock.patch.object(validate_repository_tests, "write_test_validation_results")
    @mock.patch.object(
        validate_repository_tests,
        "read_validation_results",
        return_value=(["name", "url"], []),
    )
    @mock.patch.object(validate_repository_tests, "parse_args")
    def test_test_validation_writes_results(
        self,
        parse_args: mock.Mock,
        read_results: mock.Mock,
        write_results: mock.Mock,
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

        read_results.assert_called_once_with(input_path)
        write_results.assert_called_once_with(output_path, ["name", "url"], [])


if __name__ == "__main__":
    unittest.main()
