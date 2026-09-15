from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

TESTS_ROOT = Path(__file__).resolve().parent
PACKAGE_ROOT = TESTS_ROOT.parent
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(TESTS_ROOT))

from document_cases import InvalidCase, assert_invalid_cases, set_field
from manifest_fixtures import locked_manifest, qualified_manifest
from temporal_analysis.document_rules import (
    PROFILE_QUEUE,
    check_decision_matches_request,
    check_document,
    check_locked_preserves_qualified,
    check_opportunities_against_catalog,
    check_preliminary_profiles,
    load_preliminary_with_profiles,
)
from temporal_analysis.json_documents import InvalidDocumentError

FIXTURES = TESTS_ROOT / "fixtures"
ORDER_RULE = "must be in ascending order"
PLACEHOLDER_RULE = "unresolved placeholder"


def fixture(relative: str) -> Any:
    return json.loads((FIXTURES / relative).read_text(encoding="utf-8"))


def profile_for(language: str, family: str) -> dict[str, Any]:
    """A fixture profile of any family of the queue, derived from the Java fixture."""
    profile = fixture("profiles/java-project-profile.json")
    profile.update(repository_family_id=family, profile_id=f"fixture-{family.lower()}")
    if language == "python":
        profile.update(language="python", benchmark="bugsinpy")
        for tool, name in zip(profile["tools"], ("coverage.py", "mutpy", "charmfl")):
            tool.update(tool=name, tool_profile_id="fixture-" + name.replace(".", "-"))
    return profile


def link_folder(link: Path, target: Path) -> bool:
    """Create a folder link: a symbolic link, or a junction on Windows without that privilege."""
    try:
        os.symlink(target, link, target_is_directory=True)
        return True
    except OSError:
        pass
    try:
        import _winapi

        _winapi.CreateJunction(str(target), str(link))
        return True
    except (ImportError, OSError):
        return False


def assert_rule_cases(
    test: unittest.TestCase, base: Any, schema: str, cases: list[InvalidCase]
) -> None:
    assert_invalid_cases(test, base, schema, cases, validate=check_document)


def raises_problem(test: unittest.TestCase, call: Any, field: str, reason: str) -> None:
    with test.assertRaises(InvalidDocumentError) as context:
        call()
    reasons = [problem.reason for problem in context.exception.problems if problem.field == field]
    test.assertTrue(any(reason in text for text in reasons), context.exception.problems)


class TestFixturesFollowTheRules(unittest.TestCase):
    def test_every_fixture_is_semantically_valid(self) -> None:
        documents = {
            "profiles/java-project-profile.json": "project-profile",
            "records/attempt-condition.json": "attempt",
            "records/native-exit.json": "native-exit",
            "records/result-completed.json": "result",
            "records/decision-request-pilot-go.json": "decision-request",
            "records/decisions.json": "decisions",
            "inventories/coverage-inventory.json": "coverage-inventory",
            "inventories/test-inventory.json": "test-inventory",
            "inventories/entity-inventory.json": "entity-inventory",
            "inventories/ground-truth.json": "ground-truth",
            "inventories/operator-catalog.json": "operator-catalog",
            "inventories/mutation-opportunities.json": "mutation-opportunities",
        }
        for relative, schema in documents.items():
            with self.subTest(relative):
                check_document(fixture(relative), schema, relative)
        check_document(qualified_manifest(), "manifest-qualified", "qualified")
        check_document(locked_manifest(), "manifest-locked", "locked")


class TestProjectProfileRules(unittest.TestCase):
    def test_python_mutation_chain_may_stop_early(self) -> None:
        profile = profile_for("python", "tornado")
        cosmic_ray = copy.deepcopy(profile["tools"][1])
        cosmic_ray.update(tool="cosmic-ray", tool_profile_id="fixture-cosmic-ray")
        profile["tools"].append(cosmic_ray)

        check_document(profile, "project-profile", "python profile")

    def test_violations_report_field_and_reason(self) -> None:
        def add_second_coverage_tool(document: Any) -> None:
            extra = copy.deepcopy(document["tools"][0])
            extra["tool_profile_id"] = "fixture-jacoco-extra"
            document["tools"].append(extra)

        assert_rule_cases(self, fixture("profiles/java-project-profile.json"), "project-profile", [
            ("java family with bugsinpy", set_field(("benchmark",), "bugsinpy"),
             "$.benchmark", "a java family uses 'defects4j'"),
            ("python tool in a java profile", set_field(("tools", 0, "tool"), "coverage.py"),
             "$.tools[0].tool", "'coverage.py' is not a java tool"),
            ("tool in another track", set_field(("tools", 0, "track"), "sfl"),
             "$.tools[0].track", "'jacoco' belongs to track 'coverage'"),
            ("mutation stage in coverage",
             set_field(("tools", 0, "filter_contract", "application_stage"), "mutation-generation"),
             "$.tools[0].filter_contract.application_stage", "is not a filter stage of track"),
            ("repeated tool profile id",
             set_field(("tools", 2, "tool_profile_id"), "fixture-jacoco"),
             "$.tools", "tool_profile_id 'fixture-jacoco' appears more than once"),
            ("two coverage tools", add_second_coverage_tool,
             "$.tools", "must have exactly one tool for track 'coverage'"),
            ("roots out of order", set_field(("production_roots",), ["src/z", "src/a"]),
             "$.production_roots", ORDER_RULE),
            ("evidence out of order", set_field(("tools", 0, "evidence_paths"), ["b.xml", "a.xml"]),
             "$.tools[0].evidence_paths", ORDER_RULE),
            ("TODO in a text field",
             set_field(("tools", 0, "filter_contract", "serialization"), "TODO: describe"),
             "$.tools[0].filter_contract.serialization", PLACEHOLDER_RULE),
            ("shell variable in an environment value",
             set_field(("tools", 0, "run_command", "env", "FIXTURE_MODE"), "${MODE}"),
             "$.tools[0].run_command.env.FIXTURE_MODE", PLACEHOLDER_RULE),
        ])

    def test_python_mutation_chain_cannot_skip_a_tool(self) -> None:
        profile = profile_for("python", "tornado")
        mutmut = copy.deepcopy(profile["tools"][1])
        mutmut.update(tool="mutmut", tool_profile_id="fixture-mutmut")
        profile["tools"].append(mutmut)

        raises_problem(
            self,
            lambda: check_document(profile, "project-profile", "python profile"),
            "$.tools",
            "must follow the order mutpy, cosmic-ray, mutmut",
        )


class TestPreliminaryProfiles(unittest.TestCase):
    def write_pilot_input(self, folder: Path, families: list[tuple[str, str]]) -> Path:
        (folder / "profiles").mkdir()
        paths = []
        for language, family in families:
            relative = f"profiles/{language}-{family.lower()}.json"
            text = json.dumps(profile_for(language, family), indent=2)
            (folder / relative).write_text(text, encoding="utf-8")
            paths.append(relative)
        manifest = fixture("../../examples/pilot-input.json")
        manifest["project_profiles"] = paths
        manifest_path = folder / "pilot-input.json"
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return manifest_path

    def test_profiles_in_the_queue_order_are_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_pilot_input(Path(directory), list(PROFILE_QUEUE))

            _, profiles = load_preliminary_with_profiles(path)

        self.assertEqual([profile["repository_family_id"] for profile in profiles][:3],
                         ["Csv", "Jsoup", "Codec"])

    def test_swapped_profiles_report_their_position(self) -> None:
        families = list(PROFILE_QUEUE)
        families[1], families[2] = families[2], families[1]
        profiles = [profile_for(language, family) for language, family in families]

        raises_problem(
            self,
            lambda: check_preliminary_profiles(profiles, "inline"),
            "$.project_profiles[1]",
            "position 2 must be the java family 'Jsoup', found the java family 'Codec'",
        )

    def test_a_profile_link_cannot_leave_the_manifest_folder(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            outside = Path(directory) / "outside"
            outside.mkdir()
            source = self.write_pilot_input(outside, list(PROFILE_QUEUE))
            pilot = Path(directory) / "pilot"
            pilot.mkdir()
            manifest_path = pilot / "pilot-input.json"
            manifest_path.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
            if not link_folder(pilot / "profiles", outside / "profiles"):
                self.skipTest("this machine cannot create a folder link")

            raises_problem(
                self,
                lambda: load_preliminary_with_profiles(manifest_path),
                "$.project_profiles[0]",
                "resolves outside the folder of the manifest",
            )


class TestManifestRules(unittest.TestCase):
    def test_qualified_violations_report_field_and_reason(self) -> None:
        def duplicate_prepared_unit(document: Any) -> None:
            document["prepared_units"][3] = copy.deepcopy(document["prepared_units"][1])

        def add_second_python_mutation_tool(document: Any) -> None:
            extra = copy.deepcopy(document["tool_profiles"][4])
            extra.update(tool="mutmut", tool_profile_id="fixture-mutmut")
            document["tool_profiles"].append(extra)

        target = ["src/main/java/fixture/Recent.java", "src/main/java/fixture/Old.java"]
        assert_rule_cases(self, qualified_manifest(), "manifest-qualified", [
            ("unknown environment", set_field(("units", 0, "environment_id"), "fixture-other-env"),
             "$.units[0].environment_id", "references no environment of the manifest"),
            ("repeated environment",
             set_field(("environments", 1, "environment_id"), "fixture-java-env"),
             "$.environments", "environment_id 'fixture-java-env' appears more than once"),
            ("language against unit id", set_field(("units", 0, "language"), "python"),
             "$.units[0].language", "does not match unit_id"),
            ("repeated prepared unit", duplicate_prepared_unit,
             "$.prepared_units", "units ['python-benchmark-defect'] are missing"),
            ("defect from another repository",
             set_field(("units", 1, "repository_url"), "https://example.invalid/other.git"),
             "$.units[1].repository_url", "must be the repository of the general unit"),
            ("python defect in defects4j", set_field(("units", 3, "benchmark"), "defects4j"),
             "$.units[3].benchmark", "a python family uses 'bugsinpy'"),
            ("two python mutation tools", add_second_python_mutation_tool,
             "$.tool_profiles", "must have exactly one python tool for track 'mutation'"),
            ("target out of order",
             set_field(("prepared_units", 0, "mutation_target_paths"), target),
             "$.prepared_units[0].mutation_target_paths", ORDER_RULE),
            ("impossible date",
             set_field(("units", 0, "anchor_committer_date_utc"), "2026-02-30T12:00:00Z"),
             "$.units[0].anchor_committer_date_utc", "is not a valid date and time"),
            ("placeholder revision", set_field(("units", 1, "benchmark_revision"), "TBD"),
             "$.units[1].benchmark_revision", PLACEHOLDER_RULE),
        ])

    def test_locked_violations_report_field_and_reason(self) -> None:
        def swap_windows(document: Any) -> None:
            conditions = document["conditions"]
            conditions[1], conditions[2] = conditions[2], conditions[1]

        assert_rule_cases(self, locked_manifest(), "manifest-locked", [
            ("windows out of order", swap_windows,
             "$.conditions", "must follow the order of Section 2.1"),
            ("unknown tool profile",
             set_field(("conditions", 0, "tool_profile_id"), "fixture-unknown"),
             "$.conditions[0].tool_profile_id", "references no tool profile of the manifest"),
            ("other tool version", set_field(("conditions", 0, "tool_version"), "0.0.1-fixture"),
             "$.conditions[0].tool_version", "does not match the tool profile"),
            ("id of another window",
             set_field(("conditions", 0, "condition_id"), "java-general-coverage-jacoco-3m"),
             "$.conditions[0].condition_id", "must be 'java-general-coverage-jacoco-full'"),
            ("environment of another unit",
             set_field(("conditions", 0, "environment_id"), "fixture-python-env"),
             "$.conditions[0].environment_id", "does not match the unit"),
            ("SFL in a general unit", set_field(("conditions", 0, "track"), "sfl"),
             "$.conditions[0].track", "is not a track of the unit role"),
            ("python tool in a java condition", set_field(("conditions", 0, "tool"), "coverage.py"),
             "$.conditions[0].tool", "is not a tool of the condition language"),
            ("unknown inventory",
             set_field(("conditions", 0, "inventory_path"), "inventories/x.json"),
             "$.conditions[0].inventory_path", "must be the inventory of the prepared unit"),
            ("unknown mapping", set_field(("conditions", 0, "mapping_path"), "raw/other.csv"),
             "$.conditions[0].mapping_path", "must be the mapping of the prepared unit"),
        ])

    def test_locked_manifest_preserves_the_qualified_fields(self) -> None:
        qualified = qualified_manifest()
        check_locked_preserves_qualified(qualified, locked_manifest(), "locked")

        locked = locked_manifest()
        locked["units"][0]["anchor_sha"] = "9" * 40
        raises_problem(
            self,
            lambda: check_locked_preserves_qualified(qualified, locked, "locked"),
            "$.units",
            "differs from the qualified manifest",
        )


class TestInventoryRules(unittest.TestCase):
    def test_violations_report_field_and_reason(self) -> None:
        def swap(first: int, second: int, key: str | None = None) -> Any:
            def change(document: Any) -> None:
                items = document[key] if key else document
                items[first], items[second] = items[second], items[first]
            return change

        def repeat_first(document: Any) -> None:
            document.append(copy.deepcopy(document[0]))

        cases = {
            "coverage-inventory": [
                ("files out of order", swap(0, 1, "files"), "$.files", ORDER_RULE),
                ("covered line not eligible",
                 set_field(("files", 0, "covered_line_numbers"), [3, 8]),
                 "$.files[0].covered_line_numbers", "lines [8] are not eligible"),
                ("lines out of order", set_field(("files", 0, "eligible_line_numbers"), [7, 3, 4]),
                 "$.files[0].eligible_line_numbers", ORDER_RULE),
            ],
            "test-inventory": [
                ("repeated test", repeat_first, "$", "appears more than once"),
            ],
            "entity-inventory": [
                ("entities out of order", swap(0, 2), "$", ORDER_RULE),
                ("repeated entity", repeat_first, "$", "appears more than once"),
            ],
            "ground-truth": [
                ("repeated line", repeat_first, "$", "appears more than once"),
                ("line of another defect",
                 lambda d: d.append(dict(d[0], line_number=6, fixed_sha="e" * 40)),
                 "$", "every line must come from the same defect"),
            ],
            "operator-catalog": [
                ("repeated family", set_field(("families", 1, "native_name"), "FIXTURE_FAMILY_A"),
                 "$.families", "native_name 'FIXTURE_FAMILY_A' appears more than once"),
            ],
            "mutation-opportunities": [
                ("repeated mutant", repeat_first, "$", "mutant identity"),
            ],
        }
        for schema, schema_cases in cases.items():
            assert_rule_cases(self, fixture(f"inventories/{schema}.json"), schema, schema_cases)

    def test_opportunities_use_the_catalog(self) -> None:
        catalog = fixture("inventories/operator-catalog.json")
        opportunities = fixture("inventories/mutation-opportunities.json")
        opportunities[0]["operator_family"] = "FIXTURE_FAMILY_Z"
        opportunities[1]["operator_native"] = "FIXTURE_OPERATOR_B1"

        with self.assertRaises(InvalidDocumentError) as context:
            check_opportunities_against_catalog(opportunities, catalog, "inline")

        self.assertEqual(
            [(problem.field, problem.reason) for problem in context.exception.problems],
            [
                ("$[0].operator_family", "is not a catalog family"),
                ("$[1].operator_native", "is not an operator of the family 'FIXTURE_FAMILY_A'"),
            ],
        )


class TestRecordRules(unittest.TestCase):
    def test_violations_report_field_and_reason(self) -> None:
        assert_rule_cases(self, fixture("records/result-completed.json"), "result", [
            ("end before start", set_field(("completed_at_utc",), "2026-02-01T10:00:00.000000Z"),
             "$.completed_at_utc", "must not be earlier than started_at_utc"),
        ])
        assert_rule_cases(self, fixture("records/native-exit.json"), "native-exit", [
            ("outputs out of order", set_field(("output_paths",), ["b.xml", "a.xml"]),
             "$.output_paths", ORDER_RULE),
        ])
        go_request = fixture("records/decision-request-pilot-go.json")
        assert_rule_cases(self, go_request, "decision-request", [
            ("evidence out of order", set_field(("evidence_paths",), ["z.csv", "a.md"]),
             "$.evidence_paths", ORDER_RULE),
            ("placeholder reason", set_field(("reason",), "FIXME"), "$.reason", PLACEHOLDER_RULE),
        ])
        assert_rule_cases(self, fixture("records/decisions.json"), "decisions", [
            ("repeated decision", lambda d: d.append(copy.deepcopy(d[0])),
             "$", "decision_id 'fixture-pilot-go' appears more than once"),
        ])

    def test_a_decision_answers_only_its_request(self) -> None:
        request = fixture("records/decision-request-pilot-go.json")
        decision = fixture("records/decisions.json")[0]
        request_path = "raw/report/decision-requests/fixture-pilot-go.json"
        check_decision_matches_request(decision, request, request_path, "decisions")

        other = dict(decision, decision_id="fixture-other", request_path="raw/other.json")
        with self.assertRaises(InvalidDocumentError) as context:
            check_decision_matches_request(other, request, request_path, "decisions")

        self.assertEqual(
            [problem.field for problem in context.exception.problems],
            ["$.decision_id", "$.request_path"],
        )


if __name__ == "__main__":
    unittest.main()
