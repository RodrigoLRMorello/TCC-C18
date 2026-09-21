"""Offline tests of the JaCoCo adapter, on native reports written by JaCoCo 0.8.15."""

from __future__ import annotations

import re
import sys
import unittest
import xml.etree.ElementTree as ElementTree
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

TESTS_ROOT = Path(__file__).resolve().parent
PACKAGE_ROOT = TESTS_ROOT.parent
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(TESTS_ROOT))

from java_fixture import ANCHOR, EXPECTED_WINDOWS, MAIN, ROOTS
from temporal_analysis import jacoco_adapter as jacoco
from temporal_analysis.coverage_results import (
    ConditionContext,
    CoverageError,
    FileCoverage,
    FileLines,
    coverage_rows,
    reconcile,
)
from temporal_analysis.csv_contracts import COVERAGE_RESULTS, TOOL_SCOPE_MAPPINGS
from temporal_analysis.csv_documents import parse_csv, serialize_csv
from temporal_analysis.document_rules import check_document, load_checked_document
from temporal_analysis.temporal_scopes import Modification, ScopeFile, TemporalScopes

JAVA = TESTS_ROOT / "fixtures" / "java-coverage"
NATIVE = JAVA / "native"
KNOWN_PATHS = frozenset(ANCHOR)
PRODUCTION = frozenset(EXPECTED_WINDOWS["full"])
SOURCE_ROOTS = ROOTS.production
ANCHOR_SHA = "1" * 40
RAW = "raw/preflight/java/1/general/coverage/attempt-1/raw/jacoco.xml"
OUTER = f"{MAIN}/Outer.java"
RECENT = f"{MAIN}/Recent.java"


def native(run: str, name: str) -> bytes:
    return (NATIVE / run / name).read_bytes()


def report_of(data: bytes) -> jacoco.JacocoReport:
    return jacoco.parse_report(data)


def class_map_of(report: jacoco.JacocoReport, **changes: Any) -> jacoco.ClassMap:
    values: dict[str, Any] = {
        "roots": SOURCE_ROOTS,
        "known_paths": KNOWN_PATHS,
        "production_paths": PRODUCTION,
    }
    values.update(changes)
    return jacoco.map_classes(report, **values)


def inventory_of(report: jacoco.JacocoReport, class_map: jacoco.ClassMap) -> dict[str, Any]:
    return jacoco.baseline_inventory(
        report,
        class_map,
        roots=SOURCE_ROOTS,
        known_paths=KNOWN_PATHS,
        unit_id="java-general",
        anchor_sha=ANCHOR_SHA,
        tool_version="0.8.15",
        raw_artifact_path=RAW,
    )


def normalize(data: bytes, executed: str, mapping: jacoco.WindowMapping, inventory: Any):
    return jacoco.normalize_run(
        report_of(data),
        jacoco.parse_execinfo(executed),
        mapping,
        inventory,
        roots=SOURCE_ROOTS,
        known_paths=KNOWN_PATHS,
    )


def replaced(data: bytes, before: str, after: str) -> bytes:
    text = data.decode("utf-8")
    assert before in text, before
    return text.replace(before, after, 1).encode("utf-8")


def edited_source_file(data: bytes, name: str, before: str, after: str) -> bytes:
    """Change text inside the <sourcefile> element of one file only."""
    block = re.search(rf'<sourcefile name="{re.escape(name)}">.*?</sourcefile>', data.decode())[0]
    assert before in block, before
    return data.decode().replace(block, block.replace(before, after, 1), 1).encode()


class AdapterTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.baseline = native("baseline", "jacoco.xml")
        self.report = report_of(self.baseline)
        self.class_map = class_map_of(self.report)
        self.inventory = inventory_of(self.report, self.class_map)

    def assert_error(self, code: str, action) -> CoverageError:
        with self.assertRaises(CoverageError) as context:
            action()
        self.assertEqual(context.exception.code, code, context.exception.message)
        return context.exception


class TestReport(AdapterTestCase):
    def test_the_baseline_report_lists_every_compiled_class(self) -> None:
        names = sorted(cls.binary_name for cls in self.report.classes)

        self.assertEqual(len(names), 13)
        self.assertIn("fixture.Outer$1", names)
        self.assertIn("fixture.Multiplier", names)
        self.assertIn("fixture.generated.Stub", names)
        shape = next(source for source in self.report.source_files if source.name == "Shape.java")
        self.assertEqual(shape.lines, ())
        self.assertNotIn("package-info.java", [source.name for source in self.report.source_files])

    def test_a_report_the_adapter_cannot_trust_is_refused(self) -> None:
        doctype = '<!DOCTYPE report PUBLIC "-//JACOCO//DTD Report 1.1//EN" "report.dtd">'
        head = f'<?xml version="1.0" encoding="UTF-8"?>{doctype}'
        for label, data in (
            ("not a JaCoCo report", replaced(self.baseline, "-//JACOCO//DTD Report 1.1//EN", "x")),
            ("broken XML", self.baseline[:-20]),
            ("another root", f'{head}<summary name="x"/>'.encode()),
            ("a group", f'{head}<report name="x"><group name="g"/></report>'.encode()),
            ("an unknown element",
             replaced(self.baseline, '<package name="fixture">', '<package name="fixture"><x/>')),
            ("a class twice",
             replaced(self.baseline, '<class name="fixture/Old" sourcefilename="Old.java">',
                      '<class name="fixture/Old" sourcefilename="Old.java"/>'
                      '<class name="fixture/Old" sourcefilename="Old.java">')),
            ("a class outside its package",
             replaced(self.baseline, '<class name="fixture/Old"', '<class name="other/Old"')),
            ("a negative count",
             replaced(self.baseline, '<line nr="8" mi="0" ci="4"', '<line nr="8" mi="-1" ci="4"')),
            ("a line without number", replaced(self.baseline, '<line nr="8"', "<line")),
            ("an unknown counter",
             replaced(self.baseline, '<counter type="LINE"', '<counter type="LINES"')),
            ("a line twice",
             replaced(self.baseline, '<line nr="9" mi="2" ci="0" mb="0" cb="0"/>',
                      '<line nr="9" mi="2" ci="0" mb="0" cb="0"/>'
                      '<line nr="9" mi="2" ci="0" mb="0" cb="0"/>')),
        ):
            with self.subTest(label):
                self.assert_error("malformed-report", lambda: report_of(data))

    def test_execution_data_lists_the_instrumented_classes(self) -> None:
        probe = jacoco.parse_execinfo(native("probe", "execinfo.txt").decode())
        baseline = jacoco.parse_execinfo(native("baseline", "execinfo.txt").decode())

        self.assertEqual(probe, {"fixture.Recent"})
        self.assertIn("fixture.OldTest", baseline)
        self.assertIn("org.junit.jupiter.api.Assertions", baseline)
        self.assert_error("malformed-report", lambda: jacoco.parse_execinfo("no listing\n"))


class TestClassMap(AdapterTestCase):
    def test_each_class_goes_to_the_file_that_declares_it(self) -> None:
        self.assertEqual(self.class_map.path_by_class["fixture.Multiplier"], f"{MAIN}/Helpers.java")
        self.assertEqual(
            self.class_map.classes_by_path[OUTER],
            ("fixture.Outer", "fixture.Outer$1", "fixture.Outer$Inner"),
        )
        self.assertEqual(
            self.class_map.path_by_class["fixture.generated.Stub"], f"{MAIN}/generated/Stub.java"
        )
        self.assertNotIn(f"{MAIN}/generated/Stub.java", self.class_map.classes_by_path)
        self.assertNotIn(f"{MAIN}/package-info.java", self.class_map.classes_by_path)

    def test_a_class_that_leads_to_no_file_is_refused(self) -> None:
        self.assert_error("untraceable-class", lambda: class_map_of(
            self.report, known_paths=KNOWN_PATHS - {f"{MAIN}/Old.java"}
        ))

    def test_a_class_without_debug_information_is_refused(self) -> None:
        data = replaced(self.baseline, '<class name="fixture/Old" sourcefilename="Old.java">',
                        '<class name="fixture/Old">')

        error = self.assert_error("untraceable-class", lambda: class_map_of(report_of(data)))

        self.assertIn("debug information", error.message)

    def test_a_class_that_leads_to_two_files_is_refused(self) -> None:
        other = "src/extra/java/fixture/Old.java"

        self.assert_error("ambiguous-class", lambda: class_map_of(
            self.report, roots=(*SOURCE_ROOTS, "src/extra/java"), known_paths=KNOWN_PATHS | {other}
        ))


class TestLines(AdapterTestCase):
    def observed(self, data: bytes | None = None) -> dict[str, FileLines]:
        report = self.report if data is None else report_of(data)
        return jacoco.observed_lines(report, roots=SOURCE_ROOTS, known_paths=KNOWN_PATHS)

    def test_a_line_shared_by_nested_classes_counts_once(self) -> None:
        root = ElementTree.fromstring(self.baseline)
        by_class = sum(
            int(counter.get("covered"))
            for cls in root.iter("class") if cls.get("sourcefilename") == "Outer.java"
            for counter in cls.findall("counter") if counter.get("type") == "LINE"
        )

        lines = self.observed()[OUTER]

        # Line 17 holds code of Outer and of Outer$1: adding the class counters counts it twice.
        self.assertEqual(by_class, 11)
        self.assertEqual(len(lines.eligible), 10)
        self.assertEqual(lines.covered, lines.eligible)

    def test_a_partly_covered_line_counts_as_covered(self) -> None:
        lines = self.observed()[f"{MAIN}/Partial.java"]

        self.assertEqual((lines.eligible, lines.covered), ({8}, {8}))
        self.assertEqual((lines.missed_branches, lines.covered_branches), (1, 1))

    def test_a_source_file_listed_twice_is_refused(self) -> None:
        block = re.search(rb'<sourcefile name="Recent.java">.*?</sourcefile>', self.baseline)[0]
        data = self.baseline.replace(block, block + block)

        error = self.assert_error("malformed-report", lambda: self.observed(data))

        self.assertIn("twice", error.message)

    def test_a_line_without_instructions_is_not_executable(self) -> None:
        data = edited_source_file(
            self.baseline, "Recent.java", '<line nr="8" mi="0" ci="4" mb="0" cb="0"/>',
            '<line nr="8" mi="0" ci="4" mb="0" cb="0"/><line nr="9" mi="0" ci="0" mb="0" cb="0"/>',
        )

        self.assertEqual(self.observed(data)[RECENT].eligible, {8})

    def test_counters_that_disagree_with_the_lines_are_refused(self) -> None:
        for label, name, before, after in (
            ("lines", "Recent.java", '<counter type="LINE" missed="0" covered="1"/>',
             '<counter type="LINE" missed="0" covered="2"/>'),
            ("branches", "Partial.java", '<counter type="BRANCH" missed="1" covered="1"/>',
             '<counter type="BRANCH" missed="0" covered="2"/>'),
        ):
            with self.subTest(label):
                data = edited_source_file(self.baseline, name, before, after)
                self.assert_error("inconsistent-counter", lambda: self.observed(data))


class TestInventory(AdapterTestCase):
    def test_every_production_file_is_in_the_inventory(self) -> None:
        files = {file["source_path"]: file for file in self.inventory["files"]}

        check_document(self.inventory, "coverage-inventory", "inventory")
        self.assertEqual(set(files), PRODUCTION)
        self.assertEqual(files[f"{MAIN}/package-info.java"]["eligible_line_numbers"], [])
        self.assertEqual(files[f"{MAIN}/Shape.java"]["eligible_line_numbers"], [])
        self.assertEqual(files[f"{MAIN}/Tiny.java"]["eligible_line_numbers"], [3, 5])
        self.assertEqual(files[f"{MAIN}/Tiny.java"]["covered_line_numbers"], [])
        self.assertEqual(len(files[OUTER]["covered_line_numbers"]), 10)
        self.assertEqual(self.inventory["tool_version"], "0.8.15")

    def test_a_file_with_classes_but_no_lines_element_is_refused(self) -> None:
        old = re.search(rb'<sourcefile name="Old.java">.*?</sourcefile>', self.baseline)[0]
        report = report_of(self.baseline.replace(old, b""))

        self.assert_error("malformed-report", lambda: inventory_of(report, self.class_map))


class TestWindowMapping(AdapterTestCase):
    def test_a_window_maps_to_the_classes_of_its_files(self) -> None:
        mapping = jacoco.map_window(self.class_map, EXPECTED_WINDOWS["6"])

        self.assertEqual(sorted(mapping.entities), sorted(EXPECTED_WINDOWS["6"]))
        self.assertEqual(mapping.filter_text, "".join(f"{name}\n" for name in (
            "fixture.Counter", "fixture.Outer", "fixture.Outer$1", "fixture.Outer$Inner",
            "fixture.Recent", "fixture.Tiny",
        )))

    def test_a_file_without_classes_is_not_applicable(self) -> None:
        mapping = jacoco.map_window(self.class_map, EXPECTED_WINDOWS["full"])

        self.assertEqual(mapping.not_applicable, (f"{MAIN}/package-info.java",))
        self.assertEqual(set(mapping.paths), EXPECTED_WINDOWS["full"])
        self.assertIn(f"{MAIN}/Shape.java", mapping.entities)
        self.assertNotIn("fixture.generated.Stub", mapping.classes)

    def test_the_filter_is_sorted_across_files(self) -> None:
        mapping = jacoco.WindowMapping({"a/A.java": ("z.Z",), "b/B.java": ("b.B",)}, ())

        self.assertEqual(mapping.filter_text, "b.B\nz.Z\n")

    def test_a_class_name_the_agent_would_read_as_a_pattern_is_refused(self) -> None:
        for name in ("fixture.Odd*", "fixture.Odd?", "fixture.Odd:Name", "fixture.Odd Name"):
            with self.subTest(name):
                class_map = jacoco.ClassMap(
                    {name: RECENT}, {RECENT: (name,)}, frozenset({RECENT})
                )
                self.assert_error("unsupported-class-name", lambda: jacoco.map_window(
                    class_map, [RECENT]
                ))

    def test_a_window_the_filter_cannot_reach_is_refused(self) -> None:
        self.assert_error("empty-filter", lambda: jacoco.map_window(
            self.class_map, [f"{MAIN}/package-info.java"]
        ))
        self.assert_error("unmapped-file", lambda: jacoco.map_window(
            self.class_map, [f"{MAIN}/generated/Stub.java"]
        ))

    def test_only_the_materialized_filter_is_accepted(self) -> None:
        mapping = jacoco.map_window(self.class_map, [RECENT, OUTER])
        jacoco.check_filter(mapping.filter_text.encode(), mapping)
        for label, data in (
            ("CRLF", mapping.filter_text.replace("\n", "\r\n").encode()),
            ("a package wildcard", b"fixture.*\n"),
            ("a class of another file", (mapping.filter_text + "fixture.Old\n").encode()),
            ("no final line break", mapping.filter_text.rstrip("\n").encode()),
            ("an agent separator", b"fixture.Outer:fixture.Recent\n"),
        ):
            with self.subTest(label):
                self.assert_error("filter-mismatch", lambda: jacoco.check_filter(data, mapping))


class TestNormalization(AdapterTestCase):
    def test_the_probe_collects_only_the_selected_file(self) -> None:
        mapping = jacoco.map_window(self.class_map, [RECENT])

        results = normalize(
            native("probe", "jacoco.xml"), native("probe", "execinfo.txt").decode(),
            mapping, self.inventory,
        )

        self.assertEqual(results, [FileCoverage(RECENT, "reported", 1, 1, 0, 0)])

    def test_a_filtered_run_counts_each_line_of_nested_classes_once(self) -> None:
        mapping = jacoco.map_window(self.class_map, [OUTER])

        results = normalize(
            native("outer", "jacoco.xml"), native("outer", "execinfo.txt").decode(),
            mapping, self.inventory,
        )

        self.assertEqual(results, [FileCoverage(OUTER, "reported", 10, 10, 0, 0)])

    def test_instrumentation_beyond_the_filter_is_refused(self) -> None:
        mapping = jacoco.map_window(self.class_map, [RECENT])
        executed = native("probe", "execinfo.txt").decode() + (
            "a4d5dfc1b6bf45a4    1 of   2   fixture/Old\n"
        )

        self.assert_error("filter-not-applied", lambda: normalize(
            native("probe", "jacoco.xml"), executed, mapping, self.inventory
        ))

    def test_a_report_beyond_the_filter_is_refused(self) -> None:
        mapping = jacoco.map_window(self.class_map, [RECENT])

        self.assert_error("unexpected-entity", lambda: normalize(
            self.baseline, native("probe", "execinfo.txt").decode(), mapping, self.inventory
        ))

    def test_a_mapping_that_forgets_a_nested_class_is_refused(self) -> None:
        # The file is in the window and its lines match, so only the class check sees it.
        mapping = jacoco.WindowMapping({OUTER: ("fixture.Outer", "fixture.Outer$Inner")}, ())
        executed = "CLASS ID\nfd58418fe09754aa    7 of   7   fixture/Outer\n"

        self.assert_error("unexpected-entity", lambda: normalize(
            native("outer", "jacoco.xml"), executed, mapping, self.inventory
        ))

    def test_a_reported_class_without_its_source_file_element_is_refused(self) -> None:
        mapping = jacoco.map_window(self.class_map, [RECENT])
        probe = native("probe", "jacoco.xml")
        source = re.search(rb'<sourcefile name="Recent.java">.*?</sourcefile>', probe)[0]

        self.assert_error("missing-file", lambda: normalize(
            probe.replace(source, b""), native("probe", "execinfo.txt").decode(),
            mapping, self.inventory,
        ))

    def test_a_class_of_the_filter_missing_from_the_report_is_refused(self) -> None:
        mapping = jacoco.map_window(self.class_map, EXPECTED_WINDOWS["3"])

        self.assert_error("missing-entity", lambda: normalize(
            native("probe", "jacoco.xml"), native("probe", "execinfo.txt").decode(),
            mapping, self.inventory,
        ))

    def test_a_denominator_that_differs_from_the_baseline_is_refused(self) -> None:
        mapping = jacoco.map_window(self.class_map, [RECENT])
        for file in self.inventory["files"]:
            if file["source_path"] == RECENT:
                file["eligible_line_numbers"] = [8, 9]

        self.assert_error("denominator-mismatch", lambda: normalize(
            native("probe", "jacoco.xml"), native("probe", "execinfo.txt").decode(),
            mapping, self.inventory,
        ))


class TestReconcile(unittest.TestCase):
    INVENTORY = {"files": [
        {"source_path": "a.java", "eligible_line_numbers": [1, 2]},
        {"source_path": "b.java", "eligible_line_numbers": []},
    ]}

    def test_an_absent_file_counts_as_zero_only_when_the_tool_omits_it(self) -> None:
        zero = reconcile(["a.java"], self.INVENTORY, {}, omits_unexecuted=True)

        self.assertEqual(zero, [FileCoverage("a.java", "validated-zero", 2, 0)])
        with self.assertRaises(CoverageError) as context:
            reconcile(["a.java"], self.INVENTORY, {}, omits_unexecuted=False)
        self.assertEqual(context.exception.code, "missing-file")

    def test_a_file_without_executable_lines_is_not_applicable(self) -> None:
        for observed in ({}, {"b.java": FileLines(frozenset(), frozenset())}):
            with self.subTest(observed=observed):
                result = reconcile(["b.java"], self.INVENTORY, observed, omits_unexecuted=False)
                self.assertEqual(result[0].report_status, "not-applicable")

    def test_lines_that_do_not_fit_the_inventory_are_refused(self) -> None:
        for label, window, observed, code in (
            ("file outside the window", ["a.java"],
             {"a.java": FileLines(frozenset({1, 2}), frozenset()),
              "c.java": FileLines(frozenset({1}), frozenset())}, "unexpected-entity"),
            ("file outside the inventory", ["c.java"], {}, "missing-inventory"),
            ("covered but not executable", ["a.java"],
             {"a.java": FileLines(frozenset({1, 2}), frozenset({3}))}, "inconsistent-lines"),
        ):
            with self.subTest(label), self.assertRaises(CoverageError) as context:
                reconcile(window, self.INVENTORY, observed, omits_unexecuted=False)
            self.assertEqual(context.exception.code, code)


class TestRows(AdapterTestCase):
    CONTEXT = ConditionContext(
        condition_id="java-general-coverage-jacoco-3m",
        attempt_number=1,
        unit_id="java-general",
        language="java",
        tool="jacoco",
        tool_version="0.8.15",
        anchor_sha=ANCHOR_SHA,
        window="3",
    )

    def test_coverage_rows_follow_the_coverage_results_contract(self) -> None:
        results = [
            FileCoverage(f"{MAIN}/Counter.java", "reported", 4, 3, 4, 1),
            FileCoverage(f"{MAIN}/Old.java", "reported", 1, 1, 0, 0),
            FileCoverage(f"{MAIN}/Recent.java", "not-applicable", 0, 0),
            FileCoverage(f"{MAIN}/Tiny.java", "validated-zero", 2, 0),
        ]

        rows = parse_csv(
            COVERAGE_RESULTS,
            serialize_csv(COVERAGE_RESULTS, coverage_rows(self.CONTEXT, results, RAW)),
            "coverage-results.csv",
        )

        self.assertEqual(rows[0]["line_coverage"], Decimal("0.75"))
        self.assertEqual(rows[0]["branch_coverage"], Decimal("0.25"))
        self.assertEqual(rows[0]["missed_branches"], 3)
        self.assertEqual((rows[1]["eligible_branches"], rows[1]["branch_coverage"]), (0, None))
        self.assertIsNone(rows[2]["line_coverage"])
        self.assertEqual((rows[3]["covered_lines"], rows[3]["missed_lines"]), (0, 2))

    def test_mapping_rows_follow_the_tool_scope_mappings_contract(self) -> None:
        mapping = jacoco.map_window(self.class_map, EXPECTED_WINDOWS["full"])
        context = ConditionContext(**{
            **self.CONTEXT.__dict__,
            "condition_id": "java-general-coverage-jacoco-full",
            "window": "full",
        })

        rows = parse_csv(
            TOOL_SCOPE_MAPPINGS,
            serialize_csv(TOOL_SCOPE_MAPPINGS, jacoco.mapping_rows(context, mapping, "f/full.txt")),
            "tool-scope-mappings.csv",
        )

        self.assertEqual(len(rows), 13)
        not_applicable = [row for row in rows if row["mapping_status"] == "not-applicable"]
        self.assertEqual([row["source_path"] for row in not_applicable],
                         [f"{MAIN}/package-info.java"])


class TestProbeTarget(AdapterTestCase):
    def scopes(self, sizes: dict[str, int]) -> TemporalScopes:
        moment = datetime(2026, 7, 15, tzinfo=timezone.utc)
        evidence = Modification(1, "2" * 40, moment)
        return TemporalScopes(
            unit_id="java-general",
            anchor_sha=ANCHOR_SHA,
            anchor_committer_date=moment,
            cutoffs={},
            windows={"3": {path: ScopeFile(path, evidence, loc) for path, loc in sizes.items()}},
            git_version="fixture",
            first_parent_commits=1,
            root_commit_sha=ANCHOR_SHA,
            provenance_checks=0,
            roots=ROOTS,
            unmatched_excluded_paths=(),
        )

    def test_the_target_is_the_smallest_covered_file_of_three_months(self) -> None:
        sizes = {f"{MAIN}/Counter.java": 13, RECENT: 10, f"{MAIN}/Tiny.java": 7}

        self.assertEqual(jacoco.probe_target(self.scopes(sizes), self.inventory), RECENT)

    def test_equal_sizes_fall_back_to_the_path(self) -> None:
        sizes = {f"{MAIN}/Counter.java": 10, RECENT: 10}

        self.assertEqual(
            jacoco.probe_target(self.scopes(sizes), self.inventory), f"{MAIN}/Counter.java"
        )

    def test_a_window_without_covered_files_has_no_target(self) -> None:
        scopes = self.scopes({f"{MAIN}/Tiny.java": 7})

        self.assert_error("no-probe-target", lambda: jacoco.probe_target(scopes, self.inventory))


class TestSuiteAndVersion(unittest.TestCase):
    def test_the_whole_suite_passed_in_the_baseline(self) -> None:
        summary = jacoco.suite_summary([native("baseline", "TEST-junit-jupiter.xml")])

        self.assertEqual(summary, jacoco.SuiteSummary(tests=7, failures=0, errors=0, skipped=0))
        jacoco.check_suite_passed(summary)

    def test_every_engine_report_is_added(self) -> None:
        other = b'<testsuite name="JUnit Vintage" tests="2" skipped="1" failures="0" errors="1"/>'

        summary = jacoco.suite_summary([native("baseline", "TEST-junit-jupiter.xml"), other])

        self.assertEqual(summary, jacoco.SuiteSummary(tests=9, failures=0, errors=1, skipped=1))
        with self.assertRaises(CoverageError):
            jacoco.suite_summary([b"<testcase/>"])

    def test_a_suite_that_failed_or_ran_nothing_is_refused(self) -> None:
        for summary in (jacoco.SuiteSummary(7, 1, 0, 0), jacoco.SuiteSummary(7, 0, 1, 0),
                        jacoco.SuiteSummary(0, 0, 0, 0)):
            with self.subTest(summary), self.assertRaises(CoverageError) as context:
                jacoco.check_suite_passed(summary)
            self.assertEqual(context.exception.code, "suite-failed")

    def test_the_installed_version_must_be_the_pinned_one(self) -> None:
        jacoco.check_tool_version("0.8.15.202606040825\n", "0.8.15")
        for printed in ("0.8.14.202510111229", "0.8.150", ""):
            with self.subTest(printed), self.assertRaises(CoverageError) as context:
                jacoco.check_tool_version(printed, "0.8.15")
            self.assertEqual(context.exception.code, "unexpected-version")


class TestProfileAndRecipe(unittest.TestCase):
    def test_the_tool_profile_is_valid_and_its_files_exist(self) -> None:
        profile = load_checked_document(JAVA / "jacoco-tool-profile.json", "tool-profile")

        dtd = (JAVA / profile["native_schema_path"]).read_text(encoding="utf-8")
        self.assertIn("-//JACOCO//DTD Report 1.1//EN", dtd)
        for path in profile["evidence_paths"]:
            self.assertTrue((JAVA / path).is_file(), path)
        self.assertNotIn("{filter}", profile["baseline_command"]["argv"])
        for name in ("restricted_probe_command", "run_command"):
            self.assertEqual(profile[name]["argv"][-1], "{filter}")

    def test_every_download_of_the_recipe_is_pinned(self) -> None:
        recipe = (JAVA / "recipe" / "java-coverage.Dockerfile").read_text(encoding="utf-8")
        steps = re.sub(r"\\\n\s*", " ", recipe)

        (base,) = [line for line in steps.splitlines() if line.startswith("FROM ")]
        self.assertRegex(base, r"@sha256:[0-9a-f]{64}$")
        downloads = [line for line in steps.splitlines() if line.startswith("ADD ")]
        self.assertEqual(len(downloads), 3)
        for line in downloads:
            self.assertRegex(line, r"--checksum=sha256:[0-9a-f]{64}\s+https://repo1\.maven\.org/")
        self.assertIn("/0.8.15/", steps)
        self.assertNotIn("\r", (JAVA / "recipe" / "coverage.sh").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
