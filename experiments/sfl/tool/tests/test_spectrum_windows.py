"""Spectrum construction (P7, P8) and window arithmetic (A2) on small hand-made inputs."""

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from sfltool.spectrum import (SpectrumError, is_production, load_spectrum, test_id,
                              with_excluded_as_passing)
from sfltool.windows import in_window, months_before, smallest_window


def write_json(folder, name, data):
    path = Path(folder) / name
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


OUTCOMES = {"tests": [
    {"nodeid": "t.py::a", "outcome": "failed"},
    {"nodeid": "t.py::b", "outcome": "passed"},
    {"nodeid": "t.py::c[x|y]", "outcome": "passed"},
    {"nodeid": "t.py::d", "outcome": "skipped"},
]}

COVERAGE = {"meta": {"show_contexts": True}, "files": {"pkg/m.py": {
    "executed_lines": [1, 2, 4], "missing_lines": [6],
    "contexts": {
        "1": [""],                                  # import time: ignored
        "2": ["t.py::a|run", "t.py::b|setup"],      # phases of different tests
        "3": ["t.py::a|run"],                       # continuation of statement 2
        "4": ["t.py::b|run", "t.py::c[x|y]|run", "t.py::d|setup"],
    }}}}


class SpectrumTest(unittest.TestCase):
    def load(self, coverage=COVERAGE, outcomes=OUTCOMES):
        with tempfile.TemporaryDirectory() as folder:
            return load_spectrum(write_json(folder, "coverage.json", coverage),
                                 write_json(folder, "outcomes.json", outcomes))

    def test_rule_p10_test_folders_inside_the_package_stay_out(self):
        files = dict(COVERAGE["files"])
        files["pkg/test/m_test.py"] = {
            "executed_lines": [1], "missing_lines": [],
            "contexts": {"1": ["t.py::a|run"]}}
        spectrum = self.load({**COVERAGE, "files": files})
        self.assertNotIn("pkg/test/m_test.py", spectrum.statements)
        self.assertEqual({path for path, _ in spectrum.executions}, {"pkg/m.py"})
        self.assertTrue(is_production("pkg/testing.py"))

    def test_rules_p7_p8(self):
        spectrum = self.load()
        self.assertEqual(spectrum.failed, {"t.py::a"})
        self.assertEqual(spectrum.passed, {"t.py::b", "t.py::c[x|y]"})
        self.assertEqual(spectrum.executions, {
            ("pkg/m.py", 2): {"t.py::a", "t.py::b"},           # line 3 folded into 2
            ("pkg/m.py", 4): {"t.py::b", "t.py::c[x|y]"},      # skipped d left out
        })
        self.assertEqual(spectrum.statements["pkg/m.py"], (1, 2, 4, 6))

    def test_phase_is_the_text_after_the_last_bar(self):
        self.assertEqual(test_id("t.py::c[x|y]|teardown"), "t.py::c[x|y]")
        with self.assertRaises(SpectrumError):
            test_id("t.py::a")

    def test_test_missing_from_the_report_stops(self):
        coverage = json.loads(json.dumps(COVERAGE))
        coverage["files"]["pkg/m.py"]["contexts"]["4"].append("t.py::ghost|run")
        with self.assertRaises(SpectrumError):
            self.load(coverage=coverage)

    def test_error_outcome_stops(self):
        outcomes = {"tests": OUTCOMES["tests"] + [{"nodeid": "t.py::e", "outcome": "error"}]}
        with self.assertRaises(SpectrumError):
            self.load(outcomes=outcomes)

    def test_failed_call_with_failed_teardown_is_a_failure(self):
        outcomes = {"tests": OUTCOMES["tests"] + [
            {"nodeid": "t.py::e", "outcome": "error", "call": {"outcome": "failed"}}]}
        self.assertIn("t.py::e", self.load(outcomes=outcomes).failed)

    def test_contexts_are_required(self):
        with self.assertRaises(SpectrumError):
            self.load(coverage={"meta": {}, "files": {}})

    def test_excluded_tests_counted_as_passing(self):
        # Sensitivity of rule P6: excluded test x ran statements 2 (via line 3) and 4.
        excluded = {"meta": {"show_contexts": True}, "files": {"pkg/m.py": {
            "executed_lines": [2, 4], "missing_lines": [],
            "contexts": {"3": ["t.py::x|run"], "4": ["t.py::x|run", "t.py::b|run"]}}}}
        with tempfile.TemporaryDirectory() as folder:
            base = load_spectrum(write_json(folder, "coverage.json", COVERAGE),
                                 write_json(folder, "outcomes.json", OUTCOMES))
            wide = with_excluded_as_passing(base, write_json(folder, "p6.json", excluded))
        self.assertEqual(wide.failed, base.failed)
        self.assertEqual(wide.passed, base.passed | {"t.py::x"})
        self.assertEqual(wide.executions[("pkg/m.py", 2)], {"t.py::a", "t.py::b", "t.py::x"})
        self.assertEqual(wide.executions[("pkg/m.py", 4)], {"t.py::b", "t.py::c[x|y]",
                                                            "t.py::x"})


def utc(*parts):
    return datetime(*parts, tzinfo=timezone.utc)


class WindowsTest(unittest.TestCase):
    def test_calendar_months_with_clamp(self):
        self.assertEqual(months_before(utc(2012, 5, 31, 10, 0), 3), utc(2012, 2, 29, 10, 0))
        self.assertEqual(months_before(utc(2013, 5, 31), 3), utc(2013, 2, 28))
        self.assertEqual(months_before(utc(2019, 1, 17, 8, 23, 49), 3),
                         utc(2018, 10, 17, 8, 23, 49))
        self.assertEqual(months_before(utc(2019, 1, 17), 12), utc(2018, 1, 17))

    def test_same_as_the_triage_script(self):
        # triage-eligibility.py uses pandas.DateOffset; both must give the same cutoffs.
        try:
            import pandas as pd
        except ImportError:
            self.skipTest("pandas not installed")
        start = utc(2015, 1, 1)
        for day in range(0, 800, 7):
            anchor = start + (utc(2015, 1, 2) - utc(2015, 1, 1)) * day
            for months in (3, 6, 9, 12):
                expected = (pd.Timestamp(anchor) - pd.DateOffset(months=months)).to_pydatetime()
                self.assertEqual(months_before(anchor, months), expected)

    def test_smallest_window_limits_are_included(self):
        anchor = utc(2019, 1, 17, 8, 23, 49)
        self.assertEqual(smallest_window(anchor, utc(2018, 10, 17, 8, 23, 49)), 3)
        self.assertEqual(smallest_window(anchor, utc(2018, 10, 17, 8, 23, 48)), 6)
        self.assertEqual(smallest_window(anchor, utc(2017, 1, 1)), "completa")

    def test_windows_are_nested(self):
        for file_window in (3, 6, 9, 12, "completa"):
            inside = [w for w in ("completa", 12, 9, 6, 3) if in_window(file_window, w)]
            self.assertEqual(inside[0], "completa")  # always in the full ranking
        self.assertTrue(in_window(3, 12))
        self.assertFalse(in_window(9, 6))
        self.assertFalse(in_window("completa", 12))


if __name__ == "__main__":
    unittest.main()
