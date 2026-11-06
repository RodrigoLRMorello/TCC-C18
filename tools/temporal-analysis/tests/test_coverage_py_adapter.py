"""Tests of the coverage.py adapter against the native examples preserved from real runs."""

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

import flow_fixtures
from python_fixture import EXPECTED_WINDOWS, MAIN
from temporal_analysis import coverage_py_adapter as cov
from temporal_analysis.coverage_results import (
    ConditionContext,
    CoverageError,
    FileCoverage,
    check_suite_passed,
    suite_summary,
)
from temporal_analysis.csv_contracts import TOOL_SCOPE_MAPPINGS
from temporal_analysis.csv_documents import serialize_csv
from temporal_analysis.document_rules import load_checked_document

PYTHON = TESTS_ROOT / "fixtures" / "python-coverage"
NATIVE = PYTHON / "native"
ANCHOR_SHA = "c" * 40
VERSION = "7.16.1"
UNIT = flow_fixtures.python_unit(ANCHOR_SHA)
GENERATED = (f"{MAIN}/generated/__init__.py", f"{MAIN}/generated/stub.py")


def native(run: str, name: str) -> bytes:
    return (NATIVE / run / name).read_bytes()


def report_of(run: str) -> cov.CoverageReport:
    return cov.parse_report(native(run, "coverage.json"))


def edited(run: str, change: Any) -> cov.CoverageReport:
    """Parse a native report after changing its document, for the negative cases."""
    document = json.loads(native(run, "coverage.json").decode("utf-8"))
    change(document)
    return cov.parse_report(json.dumps(document).encode("utf-8"))


class AdapterTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.baseline = report_of("baseline")
        cls.module_map = cov.map_modules(
            cls.baseline, production_paths=UNIT.scopes.windows["full"]
        )
        cls.inventory = cov.baseline_inventory(
            cls.baseline, cls.module_map, unit_id=UNIT.unit_id, anchor_sha=ANCHOR_SHA,
            tool_version=VERSION, raw_artifact_path="raw/preflight/python/1/general/report.json",
        )

    def assert_error(self, code: str, action: Any) -> CoverageError:
        with self.assertRaises(CoverageError) as context:
            action()
        self.assertEqual(context.exception.code, code, context.exception)
        return context.exception

    def window(self, name: str) -> cov.WindowMapping:
        return cov.map_window(self.module_map, EXPECTED_WINDOWS[name])

    def file_of(self, path: str) -> dict[str, Any]:
        return next(file for file in self.inventory["files"] if file["source_path"] == path)


class TestReport(AdapterTestCase):
    def test_the_baseline_report_is_read_with_its_version(self) -> None:
        self.assertEqual(self.baseline.version, VERSION)
        self.assertEqual(len(self.baseline.files), 12)
        self.assertIn(f"{MAIN}/generated/stub.py", self.baseline.by_path)

    def test_a_report_of_another_format_or_without_branches_is_refused(self) -> None:
        self.assert_error("malformed-report",
                          lambda: edited("baseline", lambda d: d["meta"].update(format=2)))
        self.assert_error(
            "malformed-report",
            lambda: edited("baseline", lambda d: d["meta"].update(branch_coverage=False)),
        )
        self.assert_error("malformed-report", lambda: cov.parse_report(b"{}"))
        self.assert_error("malformed-report", lambda: cov.parse_report(b"not json"))

    def test_a_summary_that_disagrees_with_its_lists_is_refused(self) -> None:
        for name, value in (("covered_lines", 99), ("num_statements", 99), ("num_branches", 99),
                            ("excluded_lines", 99), ("missing_branches", 99)):
            with self.subTest(name):
                self.assert_error("malformed-report", lambda: edited(
                    "baseline",
                    lambda d: d["files"][f"{MAIN}/partial.py"]["summary"].update({name: value}),
                ))

    def test_a_branch_covered_by_a_no_branch_pragma_counts_as_covered(self) -> None:
        # coverage.py keeps the arcs of a "no branch" line out of the missing list, and counts them
        # as covered: the summary says 2 covered of 3, with one arc executed and one not.
        def pragma(document: dict) -> None:
            summary = document["files"][f"{MAIN}/partial.py"]["summary"]
            summary.update({"num_branches": 3, "covered_branches": 2})

        report = edited("baseline", pragma)
        partial = next(f for f in report.files if f.path == f"{MAIN}/partial.py")
        self.assertEqual((partial.covered_branches, partial.missing_branches), (2, 1))

    def test_fewer_covered_branches_than_executed_arcs_is_refused(self) -> None:
        def inconsistent(document: dict) -> None:
            summary = document["files"][f"{MAIN}/partial.py"]["summary"]
            summary.update({"num_branches": 2, "covered_branches": 0, "missing_branches": 2})
            document["files"][f"{MAIN}/partial.py"]["missing_branches"].append([5, 8])

        self.assert_error("malformed-report", lambda: edited("baseline", inconsistent))

    def test_a_line_that_is_executed_and_missing_at_once_is_refused(self) -> None:
        self.assert_error("inconsistent-lines", lambda: edited(
            "baseline", lambda d: d["files"][f"{MAIN}/partial.py"]["missing_lines"].append(4),
        ))

    def test_an_excluded_line_that_is_also_a_statement_is_refused(self) -> None:
        self.assert_error("inconsistent-lines", lambda: edited(
            "baseline", lambda d: d["files"][f"{MAIN}/partial.py"]["excluded_lines"].append(4),
        ))

    def test_an_invalid_line_number_is_refused(self) -> None:
        # The list keeps its length, so only the check of the numbers themselves can refuse it.
        for value in (0, -3, "4", True):
            with self.subTest(value):
                error = self.assert_error("malformed-report", lambda: edited(
                    "baseline",
                    lambda d: d["files"][f"{MAIN}/recent.py"].update(executed_lines=[value, 5]),
                ))
                self.assertIn("executed_lines", error.message)


class TestMeasuredFiles(AdapterTestCase):
    def test_the_listing_of_each_run_names_what_the_collection_reached(self) -> None:
        baseline = cov.parse_measured(native("baseline", "measured.txt").decode("utf-8"))
        probe = cov.parse_measured(native("probe", "measured.txt").decode("utf-8"))
        window = cov.parse_measured(native("window9", "measured.txt").decode("utf-8"))

        self.assertEqual(len(baseline), 12)
        self.assertEqual(probe, {f"{MAIN}/recent.py"})
        self.assertEqual(window, {f"{MAIN}/{name}.py"
                                  for name in ("counter", "outer", "partial", "recent")})

    def test_a_listing_that_does_not_match_its_own_count_is_refused(self) -> None:
        text = native("window9", "measured.txt").decode("utf-8")

        wrong_count = text.replace("4 files", "5 files")
        self.assert_error("malformed-report", lambda: cov.parse_measured(wrong_count))
        self.assert_error("malformed-report", lambda: cov.parse_measured(text + "garbage\n"))
        self.assert_error("malformed-report", lambda: cov.parse_measured("no header at all\n"))


class TestInventory(AdapterTestCase):
    def test_the_inventory_holds_the_production_files_of_the_anchor(self) -> None:
        paths = [file["source_path"] for file in self.inventory["files"]]

        self.assertEqual(set(paths), EXPECTED_WINDOWS["full"])
        self.assertEqual(paths, sorted(paths))
        for path in GENERATED:
            self.assertNotIn(path, paths)
        self.assertEqual(self.inventory["tool"], "coverage.py")
        self.assertEqual(self.inventory["tool_version"], VERSION)

    def test_the_frozen_exclusion_leaves_the_denominator(self) -> None:
        partial = self.file_of(f"{MAIN}/partial.py")

        self.assertEqual(partial["eligible_line_numbers"], [4, 5, 6, 7])
        self.assertEqual(partial["covered_line_numbers"], [4, 5, 6])
        self.assertEqual(partial["excluded_line_numbers"], [10, 11])

    def test_a_file_without_executable_statements_is_kept_with_no_lines(self) -> None:
        empty = self.file_of(f"{MAIN}/__init__.py")

        self.assertEqual(empty["eligible_line_numbers"], [])
        self.assertEqual(empty["excluded_line_numbers"], [])

    def test_a_production_file_the_baseline_did_not_analyse_is_refused(self) -> None:
        error = self.assert_error("untraceable-file", lambda: cov.map_modules(
            self.baseline, production_paths=[*EXPECTED_WINDOWS["full"], f"{MAIN}/absent.py"],
        ))

        self.assertIn("absent.py", error.message)


class TestWindowMapping(AdapterTestCase):
    def test_the_filter_lists_the_files_of_the_window_sorted_with_lf(self) -> None:
        mapping = self.window("9")

        self.assertEqual(mapping.paths, tuple(sorted(EXPECTED_WINDOWS["9"])))
        self.assertEqual(
            mapping.filter_text,
            "".join(f"{MAIN}/{name}.py\n" for name in ("counter", "outer", "partial", "recent",
                                                       "tiny")),
        )

    def test_the_windows_are_nested_and_never_leave_the_production_files(self) -> None:
        windows = {name: set(self.window(name).paths) for name in ("3", "6", "9", "12", "full")}

        for smaller, larger in (("3", "6"), ("6", "9"), ("9", "12"), ("12", "full")):
            self.assertLess(windows[smaller], windows[larger], f"{smaller} in {larger}")
        self.assert_error("unmapped-file",
                          lambda: cov.map_window(self.module_map, [f"{MAIN}/generated/stub.py"]))
        self.assert_error("empty-filter", lambda: cov.map_window(self.module_map, []))

    def test_a_path_the_scope_syntax_cannot_carry_is_refused(self) -> None:
        for path in (f"{MAIN}/star*.py", f"{MAIN}/comma,name.py", f"{MAIN}/set[1].py"):
            with self.subTest(path):
                module_map = cov.ModuleMap((path,), frozenset({path}))
                self.assert_error("unsupported-file-name",
                                  lambda: cov.map_window(module_map, [path]))

    def test_the_registered_filter_must_be_the_one_of_the_mapping(self) -> None:
        mapping = self.window("9")

        cov.check_filter(mapping.filter_text.encode("utf-8"), mapping)
        self.assert_error("filter-mismatch",
                          lambda: cov.check_filter(b"src/fixture/recent.py\n", mapping))


class TestNormalization(AdapterTestCase):
    def normalize(
        self,
        run: str,
        window: str,
        report: cov.CoverageReport | None = None,
        measured: Any = None,
    ) -> Any:
        mapping = self.window(window)
        if measured is None:
            measured = cov.parse_measured(native(run, "measured.txt").decode("utf-8"))
        return cov.normalize_run(report or report_of(run), measured, mapping, self.inventory)

    def test_a_window_run_reconciles_every_file_with_the_inventory(self) -> None:
        results = {result.source_path: result for result in self.normalize("window9", "9")}

        self.assertEqual(set(results), EXPECTED_WINDOWS["9"])
        self.assertEqual(results[f"{MAIN}/counter.py"],
                         FileCoverage(f"{MAIN}/counter.py", "reported", 8, 8, 0, 0))
        partial = results[f"{MAIN}/partial.py"]
        self.assertEqual((partial.eligible_lines, partial.covered_lines), (4, 3))
        self.assertEqual((partial.eligible_branches, partial.covered_branches), (2, 1))

    def test_a_file_the_suite_never_imports_is_a_validated_zero(self) -> None:
        results = {result.source_path: result for result in self.normalize("window9", "9")}

        tiny = results[f"{MAIN}/tiny.py"]
        self.assertEqual(tiny, FileCoverage(f"{MAIN}/tiny.py", "validated-zero", 2, 0))
        self.assertNotIn(f"{MAIN}/tiny.py", report_of("window9").by_path)
        self.assertEqual(tiny.line_coverage, 0)

    def test_a_file_without_statements_is_not_applicable(self) -> None:
        # The baseline measured the whole tree, so its evidence also holds the excluded root.
        report = edited("baseline", lambda d: [d["files"].pop(path) for path in GENERATED])
        measured = cov.parse_measured(
            native("baseline", "measured.txt").decode("utf-8")) - set(GENERATED)

        results = {result.source_path: result for result in self.normalize(
            "baseline", "full", report, measured)}

        self.assertEqual(results[f"{MAIN}/__init__.py"],
                         FileCoverage(f"{MAIN}/__init__.py", "not-applicable", 0, 0, 0, 0))
        self.assertIsNone(results[f"{MAIN}/__init__.py"].line_coverage)
        self.assertEqual(results[f"{MAIN}/shape.py"].covered_lines, 3)

    def test_a_collection_that_left_the_filter_invalidates_the_run(self) -> None:
        error = self.assert_error("filter-not-applied", lambda: self.normalize("baseline", "9"))

        self.assertIn("generated", error.message)

    def test_a_report_with_a_file_outside_the_window_is_refused(self) -> None:
        report = edited("window9", lambda d: d["files"].update(
            {f"{MAIN}/old.py": d["files"][f"{MAIN}/recent.py"]}))

        # The collection stayed inside the filter, so only the reconciliation can refuse it.
        error = self.assert_error("unexpected-entity",
                                  lambda: self.normalize("window9", "9", report))

        self.assertIn("old.py", error.message)

    def test_a_run_that_changed_the_exclusions_is_refused(self) -> None:
        report = edited("window9", lambda d: d["files"][f"{MAIN}/partial.py"].update(
            excluded_lines=[], missing_lines=[7, 10, 11],
            summary={**d["files"][f"{MAIN}/partial.py"]["summary"],
                     "excluded_lines": 0, "missing_lines": 3, "num_statements": 6},
        ))

        error = self.assert_error("exclusions-changed",
                                  lambda: self.normalize("window9", "9", report))

        self.assertIn("partial.py", error.message)


class TestEvidenceAndRows(AdapterTestCase):
    def test_the_evidence_reads_only_the_declared_outputs(self) -> None:
        profile = load_checked_document(PYTHON / "coverage-py-tool-profile.json", "tool-profile")
        declared = profile["run_command"]["expected_artifacts"]

        evidence = cov.read_evidence(NATIVE / "window9", declared)

        self.assertEqual(len(evidence.report.files), 4)
        self.assertEqual(evidence.suite.tests, 7)
        check_suite_passed(evidence.suite)
        for missing in (["coverage.json", "measured.txt"], ["coverage.json", "junit/report.xml"]):
            with self.subTest(missing):
                self.assert_error("missing-output",
                                  lambda: cov.read_evidence(NATIVE / "window9", missing))

    def test_the_suite_of_pytest_is_read_from_its_testsuites_element(self) -> None:
        summary = suite_summary([native("window9", "junit/report.xml")])

        self.assertEqual((summary.tests, summary.failures, summary.errors), (7, 0, 0))
        self.assert_error("malformed-report",
                          lambda: suite_summary([b"<testsuites></testsuites>"]))

    def test_every_file_of_the_window_maps_to_itself(self) -> None:
        context = ConditionContext(
            "python-general-coverage-coverage-py-9m", 1, UNIT.unit_id, "python", "coverage.py",
            VERSION, ANCHOR_SHA, "9",
        )

        rows = cov.mapping_rows(context, self.window("9"), "filters/window.txt")

        self.assertEqual(len(rows), 5)
        self.assertEqual({row["native_entity"] for row in rows}, EXPECTED_WINDOWS["9"])
        self.assertEqual({row["native_entity_type"] for row in rows}, {"python-module"})
        self.assertEqual({row["track_scope_status"] for row in rows}, {"applicable"})
        self.assertEqual({row["native_entity"] == row["source_path"] for row in rows}, {True})
        serialize_csv(TOOL_SCOPE_MAPPINGS, rows)

    def test_the_baseline_is_given_the_production_roots(self) -> None:
        self.assertEqual(cov.baseline_scope(UNIT), f"{MAIN}\n")

    def test_the_report_must_come_from_the_pinned_version(self) -> None:
        cov.check_tool_version(VERSION, VERSION)
        self.assert_error("unexpected-version", lambda: cov.check_tool_version("7.16.0", VERSION))


class TestProfileAndRecipe(unittest.TestCase):
    def test_the_tool_profile_is_valid_and_its_files_exist(self) -> None:
        profile = load_checked_document(PYTHON / "coverage-py-tool-profile.json", "tool-profile")

        schema = json.loads((PYTHON / profile["native_schema_path"]).read_text(encoding="utf-8"))
        self.assertEqual(schema["$defs"]["file"]["required"][0], "executed_lines")
        for path in profile["evidence_paths"]:
            self.assertTrue((PYTHON / path).is_file(), path)
        for name in ("baseline_command", "restricted_probe_command", "run_command"):
            self.assertEqual(profile[name]["argv"][-1], "{filter}")
            self.assertEqual(sorted(profile[name]["expected_artifacts"]),
                             ["coverage.json", "junit/report.xml", "measured.txt"])
        self.assertEqual(profile["baseline_command"]["argv"][1], "baseline")
        self.assertEqual(profile["run_command"]["argv"][1], "restricted")

    def test_every_download_of_the_recipe_is_pinned(self) -> None:
        recipe = (PYTHON / "recipe" / "python-coverage.Dockerfile").read_text(encoding="utf-8")
        requirements = (PYTHON / "recipe" / "requirements.txt").read_text(encoding="utf-8")

        (base,) = [line for line in recipe.splitlines() if line.startswith("FROM ")]
        self.assertRegex(base, r"@sha256:[0-9a-f]{64}$")
        self.assertIn("--require-hashes", recipe)
        self.assertIn("--no-deps", recipe)
        pinned = [line for line in requirements.splitlines() if "==" in line]
        hashes = [line for line in requirements.splitlines() if "--hash=sha256:" in line]
        self.assertEqual(len(pinned), 6)
        self.assertEqual(len(hashes), 6)
        self.assertIn("coverage==7.16.1", requirements)

    def test_the_frozen_configuration_really_excludes(self) -> None:
        text = (PYTHON / "recipe" / "coveragerc").read_text(encoding="utf-8")

        # A line that starts with '#' inside a value is a comment of the INI file, and the list
        # would be empty: the pattern must reach coverage.py through a character class.
        self.assertIn("[#]", text)
        self.assertNotIn("\n    #", text)
        self.assertIn("branch = True", text)
        self.assertIn("relative_files = True", text)
        self.assertNotIn("\r", (PYTHON / "recipe" / "coverage.sh").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
