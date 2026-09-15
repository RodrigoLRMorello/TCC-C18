from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

TESTS_ROOT = Path(__file__).resolve().parent
PACKAGE_ROOT = TESTS_ROOT.parent
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(TESTS_ROOT))

from document_cases import InvalidCase, assert_invalid_cases, remove_field, set_field
from manifest_fixtures import MANIFESTS, locked_manifest, qualified_manifest
from temporal_analysis.json_documents import load_document

RELATIVE_PATH_RULE = "must be a relative path"
SHA_RULE = "must be a full Git object SHA"
TIMESTAMP_RULE = "must be a UTC timestamp"
BENCHMARK_ONLY_RULE = "only allowed for a benchmark-defect unit"
GENERAL_ONLY_RULE = "only allowed for a general unit"

# Positions in the fixtures, in the order of Section 2.1 of the plan.
JAVA_GENERAL, JAVA_BENCHMARK = 0, 1
JAVA_COVERAGE_FULL, JAVA_MUTATION_FULL = 0, 5


class TestManifestFixtures(unittest.TestCase):
    def test_fixture_files_are_valid(self) -> None:
        qualified = load_document(MANIFESTS / "manifest-qualified.json", "manifest-qualified")
        locked = load_document(MANIFESTS / "manifest-locked.json", "manifest-locked")

        self.assertEqual(len(qualified["units"]), 4)
        self.assertEqual(len(locked["conditions"]), 30)

    def test_fixture_files_match_their_builders(self) -> None:
        for name, build in (
            ("manifest-qualified.json", qualified_manifest),
            ("manifest-locked.json", locked_manifest),
        ):
            with self.subTest(name):
                document = json.loads((MANIFESTS / name).read_text(encoding="utf-8"))

                self.assertEqual(document, build(), "run tests/manifest_fixtures.py to rewrite")

    def test_fixtures_are_identified_as_fictitious(self) -> None:
        manifest = locked_manifest()

        urls = [unit["repository_url"] for unit in manifest["units"]]
        versions = [tool["tool_version"] for tool in manifest["tool_profiles"]]
        self.assertTrue(all(url.startswith("https://example.invalid/") for url in urls))
        self.assertTrue(all(version.endswith("-fixture") for version in versions))


class TestQualifiedManifest(unittest.TestCase):
    def assert_invalid(self, cases: list[InvalidCase]) -> None:
        assert_invalid_cases(self, qualified_manifest(), "manifest-qualified", cases)

    def test_invalid_roots_report_field_and_reason(self) -> None:
        self.assert_invalid([
            ("unknown root field", set_field(("notes",), "draft"), "$.notes", "unknown field"),
            ("other stage", set_field(("stage",), "locked"), "$.stage", "'qualified' was expected"),
            ("missing input path", remove_field(("input_path",)),
             "$.input_path", "required field is missing"),
            ("absolute qualification path", set_field(("qualification_path",), "/q.csv"),
             "$.qualification_path", RELATIVE_PATH_RULE),
            ("three units", lambda d: d["units"].pop(), "$.units", "is too short"),
            ("no environments", set_field(("environments",), []),
             "$.environments", "should be non-empty"),
            ("tool profile with latest", set_field(("tool_profiles", 0, "tool_version"), "latest"),
             "$.tool_profiles[0].tool_version", "must be an exact version"),
        ])

    def test_invalid_environments_report_field_and_reason(self) -> None:
        self.assert_invalid([
            ("environment without digest", remove_field(("environments", 0, "image_digest")),
             "$.environments[0].image_digest", "required field is missing"),
            ("image tag instead of digest",
             set_field(("environments", 0, "image_digest"), "fixture:latest"),
             "$.environments[0].image_digest", "must be an immutable OCI digest"),
            ("network enabled", set_field(("environments", 1, "network"), "bridge"),
             "$.environments[1].network", "'none' was expected"),
        ])

    def test_invalid_units_report_field_and_reason(self) -> None:
        unit = ("units", JAVA_GENERAL)
        benchmark_unit = ("units", JAVA_BENCHMARK)
        self.assert_invalid([
            ("short anchor SHA", set_field((*unit, "anchor_sha"), "abc123"),
             "$.units[0].anchor_sha", SHA_RULE),
            ("uppercase anchor SHA", set_field((*unit, "anchor_sha"), "A" * 40),
             "$.units[0].anchor_sha", SHA_RULE),
            ("date without Z",
             set_field((*unit, "anchor_committer_date_utc"), "2026-01-31T12:00:00"),
             "$.units[0].anchor_committer_date_utc", TIMESTAMP_RULE),
            ("date with offset",
             set_field((*unit, "anchor_committer_date_utc"), "2026-01-31T12:00:00-03:00"),
             "$.units[0].anchor_committer_date_utc", TIMESTAMP_RULE),
            ("month 13", set_field((*unit, "anchor_committer_date_utc"), "2026-13-01T12:00:00Z"),
             "$.units[0].anchor_committer_date_utc", TIMESTAMP_RULE),
            ("unknown unit id", set_field((*unit, "unit_id"), "java-core"),
             "$.units[0].unit_id", "is not one of"),
            ("unknown role", set_field((*unit, "role"), "benchmark"),
             "$.units[0].role", "is not one of"),
            ("bug id in a general unit", set_field((*unit, "bug_id"), "1"),
             "$.units[0].bug_id", BENCHMARK_ONLY_RULE),
            ("benchmark unit without fixed SHA", remove_field((*benchmark_unit, "fixed_sha")),
             "$.units[1].fixed_sha", "required field is missing"),
            ("benchmark unit without provenance",
             remove_field((*benchmark_unit, "checkout_provenance_path")),
             "$.units[1].checkout_provenance_path", "required field is missing"),
        ])

    def test_invalid_prepared_units_report_field_and_reason(self) -> None:
        general = ("prepared_units", JAVA_GENERAL)
        benchmark = ("prepared_units", JAVA_BENCHMARK)
        self.assert_invalid([
            ("general without mutation target", remove_field((*general, "mutation_target_paths")),
             "$.prepared_units[0].mutation_target_paths", "required field is missing"),
            ("target with a single file",
             set_field((*general, "mutation_target_paths"), ["src/main/java/fixture/Old.java"]),
             "$.prepared_units[0].mutation_target_paths", "is too short"),
            ("general with entity inventory",
             set_field((*general, "entity_inventory_path"), "inventories/entities.json"),
             "$.prepared_units[0].entity_inventory_path", BENCHMARK_ONLY_RULE),
            ("benchmark with coverage inventory",
             set_field((*benchmark, "coverage_inventory_path"), "inventories/coverage.json"),
             "$.prepared_units[1].coverage_inventory_path", GENERAL_ONLY_RULE),
            ("benchmark without ground truth", remove_field((*benchmark, "ground_truth_path")),
             "$.prepared_units[1].ground_truth_path", "required field is missing"),
        ])


class TestLockedManifest(unittest.TestCase):
    def assert_invalid(self, cases: list[InvalidCase]) -> None:
        assert_invalid_cases(self, locked_manifest(), "manifest-locked", cases)

    def test_invalid_roots_report_field_and_reason(self) -> None:
        self.assert_invalid([
            ("qualified stage", set_field(("stage",), "qualified"),
             "$.stage", "'locked' was expected"),
            ("csv contract version 1", set_field(("csv_contract_version",), 1),
             "$.csv_contract_version", "2 was expected"),
            ("missing artifact layout", remove_field(("artifact_layout",)),
             "$.artifact_layout", "required field is missing"),
            ("other artifact layout", set_field(("artifact_layout",), "per-condition-roots"),
             "$.artifact_layout", "'single-artifacts-root' was expected"),
            ("29 conditions", lambda d: d["conditions"].pop(), "$.conditions", "is too short"),
            ("qualified fields keep their rules", set_field(("units", 0, "unit_id"), "java-core"),
             "$.units[0].unit_id", "is not one of"),
        ])

    def test_invalid_conditions_report_field_and_reason(self) -> None:
        coverage = ("conditions", JAVA_COVERAGE_FULL)
        mutation = ("conditions", JAVA_MUTATION_FULL)
        self.assert_invalid([
            ("window without m",
             set_field((*coverage, "condition_id"), "java-general-coverage-jacoco-3"),
             "$.conditions[0].condition_id", "must be <language>-<role>-<track>-<tool>-<window>"),
            ("tool with a dot in the id",
             set_field((*coverage, "condition_id"), "python-general-coverage-coverage.py-full"),
             "$.conditions[0].condition_id", "must be <language>-<role>-<track>-<tool>-<window>"),
            ("window as a number", set_field((*coverage, "window"), 3),
             "$.conditions[0].window", "is not one of"),
            ("coverage without inventory", remove_field((*coverage, "inventory_path")),
             "$.conditions[0].inventory_path", "required field is missing"),
            ("mutation with inventory",
             set_field((*mutation, "inventory_path"), "inventories/x.json"),
             "$.conditions[5].inventory_path", "not allowed when track is 'mutation'"),
            ("missing command", remove_field((*coverage, "command")),
             "$.conditions[0].command", "required field is missing"),
            ("command with unknown token", set_field((*coverage, "command", "argv", 1), "{bug_id}"),
             "$.conditions[0].command.argv[1]", "only '{...}' tokens are"),
        ])


if __name__ == "__main__":
    unittest.main()
