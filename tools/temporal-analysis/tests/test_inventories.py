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

from document_cases import assert_invalid_cases, remove_field, set_field
from temporal_analysis.json_documents import load_document

INVENTORIES = TESTS_ROOT / "fixtures" / "inventories"
BLANK_TEXT_RULE = "at least one character other than whitespace"


def fixture(name: str) -> Any:
    return json.loads((INVENTORIES / name).read_text(encoding="utf-8"))


class TestInventoryFixtures(unittest.TestCase):
    def test_fixtures_are_valid(self) -> None:
        for name in (
            "coverage-inventory",
            "test-inventory",
            "entity-inventory",
            "ground-truth",
            "operator-catalog",
            "mutation-opportunities",
        ):
            with self.subTest(name):
                load_document(INVENTORIES / f"{name}.json", name)


class TestCoverageInventory(unittest.TestCase):
    def test_invalid_inventories_report_field_and_reason(self) -> None:
        file = ("files", 0)
        assert_invalid_cases(self, fixture("coverage-inventory.json"), "coverage-inventory", [
            ("mutation tool", set_field(("tool",), "pit"), "$.tool", "is not one of"),
            ("unknown unit", set_field(("unit_id",), "java-core"), "$.unit_id", "is not one of"),
            ("no files", set_field(("files",), []), "$.files", "should be non-empty"),
            ("line 0", set_field((*file, "covered_line_numbers"), [0]),
             "$.files[0].covered_line_numbers[0]", "less than the minimum of 1"),
            ("repeated line", set_field((*file, "eligible_line_numbers"), [3, 3]),
             "$.files[0].eligible_line_numbers", "non-unique elements"),
            ("missing excluded lines", remove_field((*file, "excluded_line_numbers")),
             "$.files[0].excluded_line_numbers", "required field is missing"),
            ("line as text", set_field((*file, "covered_line_numbers"), ["3"]),
             "$.files[0].covered_line_numbers[0]", "is not of type 'integer'"),
        ])


class TestTestInventory(unittest.TestCase):
    def test_invalid_inventories_report_field_and_reason(self) -> None:
        assert_invalid_cases(self, fixture("test-inventory.json"), "test-inventory", [
            ("error outcome", set_field((0, "outcome"), "error"), "$[0].outcome", "is not one of"),
            ("blank test id", set_field((0, "test_id"), " "), "$[0].test_id", BLANK_TEXT_RULE),
            ("no tests", lambda d: d.clear(), "$", "should be non-empty"),
        ])


class TestSflInventories(unittest.TestCase):
    def test_invalid_entity_inventories_report_field_and_reason(self) -> None:
        assert_invalid_cases(self, fixture("entity-inventory.json"), "entity-inventory", [
            ("line 0", set_field((0, "line_number"), 0),
             "$[0].line_number", "less than the minimum"),
            ("absolute path", set_field((0, "source_path"), "/src/Old.java"),
             "$[0].source_path", "must be a relative path"),
            ("no entities", lambda d: d.clear(), "$", "should be non-empty"),
        ])

    def test_invalid_ground_truth_reports_field_and_reason(self) -> None:
        assert_invalid_cases(self, fixture("ground-truth.json"), "ground-truth", [
            ("short buggy SHA", set_field((0, "buggy_sha"), "2222"),
             "$[0].buggy_sha", "must be a full Git object SHA"),
            ("missing patch", remove_field((0, "patch_path")),
             "$[0].patch_path", "required field is missing"),
            ("empty ground truth", lambda d: d.clear(), "$", "should be non-empty"),
        ])


class TestMutationInventories(unittest.TestCase):
    def test_invalid_catalogs_report_field_and_reason(self) -> None:
        assert_invalid_cases(self, fixture("operator-catalog.json"), "operator-catalog", [
            ("coverage tool", set_field(("tool",), "jacoco"), "$.tool", "is not one of"),
            ("not applicable without reason", remove_field(("families", 1, "reason")),
             "$.families[1].reason", "required field is missing"),
            ("applicable with reason", set_field(("families", 0, "reason"), "Fixture: reason."),
             "$.families[0].reason", "only allowed when status is 'not-applicable'"),
            ("family without operators", set_field(("families", 0, "operators"), []),
             "$.families[0].operators", "should be non-empty"),
            ("repeated operator", set_field(("families", 1, "operators"), ["OP", "OP"]),
             "$.families[1].operators", "non-unique elements"),
            ("unknown status", set_field(("families", 0, "status"), "skipped"),
             "$.families[0].status", "is not one of"),
        ])

    def test_invalid_opportunities_report_field_and_reason(self) -> None:
        opportunities = fixture("mutation-opportunities.json")
        assert_invalid_cases(self, opportunities, "mutation-opportunities", [
            ("coverage flag as text", set_field((0, "covered_by_baseline"), "yes"),
             "$[0].covered_by_baseline", "is not of type 'boolean'"),
            ("line 0", set_field((1, "line_number"), 0),
             "$[1].line_number", "less than the minimum"),
            ("missing mutant key", remove_field((0, "native_mutant_key")),
             "$[0].native_mutant_key", "required field is missing"),
            ("blank native operator", set_field((0, "operator_native"), ""),
             "$[0].operator_native", BLANK_TEXT_RULE),
        ])


if __name__ == "__main__":
    unittest.main()
