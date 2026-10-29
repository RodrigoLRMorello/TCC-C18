"""Screening links and result limitations should not add arbitrary rejection rates."""

import csv
import unittest

from mutation_analysis.acceptance.decisions import _screening_rows, _warnings
from mutation_analysis.evidence.run_receipts import RunBlockedError


class AutomaticPolicyTests(unittest.TestCase):
    def test_exact_url_supports_existing_csv_formats_and_duplicate_source_records(self):
        for delimiter in (",", ";"):
            with self.subTest(delimiter=delimiter):
                content = (f"\ufeffname{delimiter}url{delimiter}optional\n"
                           f"first{delimiter}https://example.invalid/project{delimiter}\n"
                           f"second{delimiter}https://example.invalid/project\n"
                           f"other{delimiter}https://example.invalid/other{delimiter}value\n").encode("utf-8")
                rows = _screening_rows(content, "https://example.invalid/project")
                self.assertEqual(len(rows), 2)
                with self.assertRaises(RunBlockedError):
                    _screening_rows(content, "https://example.invalid/proj")

    def test_large_screening_cells_are_supported_without_changing_global_csv_limits(self):
        previous = csv.field_size_limit()
        content = ("url,details\nhttps://example.invalid/project," + "x" * (previous + 1) + "\n").encode()
        self.assertEqual(len(_screening_rows(content, "https://example.invalid/project")), 1)
        self.assertEqual(csv.field_size_limit(), previous)

    def test_conflicts_inconclusive_and_undefined_score_are_warnings(self):
        condition = {"window": "full", "state": "unstable", "raw_score": None,
                     "consensus": {"recovered_count": 1, "conflicting_count": 2, "inconclusive_count": 3}}
        report = {"conditions": [condition, {**condition, "window": "3", "shared_measurement": True},
                                 {"window": "6", "state": "empty-scope", "raw_score": None}]}
        warnings = _warnings(report)
        self.assertEqual(len(warnings), 4)
        self.assertEqual({item["window"] for item in warnings}, {"full"})
