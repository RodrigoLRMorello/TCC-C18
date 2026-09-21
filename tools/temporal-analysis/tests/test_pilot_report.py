"""Tests of the offline diagnostic: the report runs at any stage and never invents evidence."""

from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

TESTS_ROOT = Path(__file__).resolve().parent
PACKAGE_ROOT = TESTS_ROOT.parent
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(TESTS_ROOT))

from temporal_analysis import pilot_report
from temporal_analysis.artifacts import ArtifactsRoot
from temporal_analysis.csv_contracts import (
    CONTRACTS,
    COVERAGE_RESULTS,
    PILOT_RUNS,
    TEMPORAL_SCOPES,
    TOOL_SCOPE_MAPPINGS,
    VALIDATION_RESULTS,
)
from temporal_analysis.csv_documents import parse_csv, serialize_csv
from temporal_analysis.pilot_report import Rule, diagnose, validation_rows
from temporal_analysis.pilot_summary import summary_markdown, write_report

MANIFESTS = TESTS_ROOT / "fixtures" / "manifests"
EXAMPLES = PACKAGE_ROOT / "examples"
NOW = datetime(2026, 9, 21, 12, 0, tzinfo=timezone.utc)
WINDOW_FILES = {
    "full": ("A", "B", "C", "D", "E"),
    "12": ("A", "B", "C", "D"),
    "9": ("A", "B", "C"),
    "6": ("A", "B"),
    "3": ("A",),
}
CUTOFFS = {
    "3": datetime(2026, 6, 30, tzinfo=timezone.utc),
    "6": datetime(2026, 3, 31, tzinfo=timezone.utc),
    "9": datetime(2025, 12, 31, tzinfo=timezone.utc),
    "12": datetime(2025, 9, 30, tzinfo=timezone.utc),
}
STARTED = datetime(2026, 9, 20, 10, 0, tzinfo=timezone.utc)
FINISHED = datetime(2026, 9, 20, 10, 5, tzinfo=timezone.utc)


def manifest_of(name: str) -> dict[str, Any]:
    return json.loads((MANIFESTS / name).read_text(encoding="utf-8"))


def source_path(unit_id: str, name: str) -> str:
    folder = "src/main/java/fixture" if unit_id.startswith("java") else "fixture"
    suffix = "java" if unit_id.startswith("java") else "py"
    return f"{folder}/{name}.{suffix}"


def scope_rows(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    """Five nested windows per unit, with the third month as a proper subset of full."""
    rows = []
    for unit in manifest["units"]:
        for window, names in WINDOW_FILES.items():
            for name in names:
                rows.append({
                    "unit_id": unit["unit_id"],
                    "window": window,
                    "source_path": source_path(unit["unit_id"], name),
                    "anchor_sha": unit["anchor_sha"],
                    "cutoff_utc": CUTOFFS.get(window),
                    "evidence_commit_sha": unit["anchor_sha"],
                    "evidence_committer_date_utc": STARTED,
                    "evidence_first_parent_distance": 0,
                    "source_loc": 10,
                })
    return rows


def mapping_rows(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for condition in manifest["conditions"]:
        for name in WINDOW_FILES[condition["window"]]:
            rows.append({
                "condition_id": condition["condition_id"],
                "unit_id": condition["unit_id"],
                "language": condition["language"],
                "track": condition["track"],
                "tool": condition["tool"],
                "tool_version": condition["tool_version"],
                "window": condition["window"],
                "source_path": source_path(condition["unit_id"], name),
                "track_scope_status": "applicable",
                "native_entity_type": "class",
                "native_entity": f"fixture.{name}",
                "mapping_relationship": "direct",
                "mapping_status": "mapped",
                "mapping_reason": None,
                "provenance": None,
                "filter_config_path": condition["filter_config_path"],
            })
    return rows


def run_row(condition: dict[str, Any], **changes: Any) -> dict[str, Any]:
    row = {
        "condition_id": condition["condition_id"],
        "unit_id": condition["unit_id"],
        "language": condition["language"],
        "track": condition["track"],
        "tool": condition["tool"],
        "tool_version": condition["tool_version"],
        "window": condition["window"],
        "attempt_number": 1,
        "result_status": "completed",
        "retry_reason": None,
        "started_at_utc": STARTED,
        "completed_at_utc": FINISHED,
        "execution_duration_seconds": Decimal("300"),
        "native_exit_code": 0,
        "result_path": (
            f"conditions/{condition['condition_id']}/attempts/attempt-1/result.json"
        ),
    }
    row.update(changes)
    return row


class ReportTestCase(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.root = ArtifactsRoot(self.folder / "artifacts")
        self.root.path.mkdir(parents=True)

    def touch(self, relative: str, content: str = "fixture\n") -> Path:
        path = self.root.file(relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def write_manifest(self, name: str, document: Any) -> dict[str, Any]:
        self.touch(name, json.dumps(document, indent=2) + "\n")
        return document

    def locked_root(self, **changes: Any) -> dict[str, Any]:
        """A locked manifest whose every reference exists in the root."""
        manifest = manifest_of("manifest-locked.json")
        manifest.update(changes)
        self.write_manifest("manifest.locked.json", manifest)
        self.materialize(manifest)
        return manifest

    def materialize(self, manifest: dict[str, Any]) -> None:
        """Create every path the manifest references, so that the references are valid."""
        contracts = {contract.file_name: contract for contract in CONTRACTS}
        for path in sorted(set(pilot_report._paths_of(manifest))):
            if self.root.file(path).exists():
                continue
            # A referenced dataset, such as the qualification one, must still be a valid dataset.
            if path in contracts:
                self.root.write_dataset(contracts[path], [])
            else:
                self.touch(path)

    def complete_root(self) -> dict[str, Any]:
        """Everything a finished run would leave behind: scopes, mappings and results."""
        manifest = self.locked_root()
        self.root.write_dataset(TEMPORAL_SCOPES, scope_rows(manifest))
        self.root.write_dataset(TOOL_SCOPE_MAPPINGS, mapping_rows(manifest))
        rows = [run_row(condition) for condition in manifest["conditions"]]
        self.root.write_dataset(PILOT_RUNS, rows)
        for row in rows:
            self.touch(row["result_path"], "{}\n")
        return manifest

    def diagnose(self) -> Any:
        return diagnose(self.root, checked_at=NOW)

    def rule_of(self, diagnostic: Any, name: str, **fields: Any) -> Rule:
        found = [
            rule for rule in diagnostic.rules
            if rule.rule == name and all(getattr(rule, key) == value
                                         for key, value in fields.items())
        ]
        self.assertEqual(len(found), 1, f"{name} {fields}: {found}")
        return found[0]

    def assert_rows_are_valid(self, diagnostic: Any) -> list[dict[str, Any]]:
        text = serialize_csv(VALIDATION_RESULTS, validation_rows(diagnostic))
        return parse_csv(VALIDATION_RESULTS, text, "validation-results.csv")


class TestStages(ReportTestCase):
    def test_a_root_without_a_manifest_is_no_go(self) -> None:
        diagnostic = self.diagnose()

        self.assertIsNone(diagnostic.stage)
        self.assertEqual((diagnostic.decision, diagnostic.reason), ("no-go", "manifest-missing"))
        self.assertEqual(self.rule_of(diagnostic, "manifest-schema").status, "blocked")
        self.assertEqual(len(diagnostic.tracks), 6)
        self.assertEqual({track.status for track in diagnostic.tracks}, {"blocked"})
        self.assert_rows_are_valid(diagnostic)

    def test_a_manifest_that_does_not_follow_its_schema_is_reported(self) -> None:
        manifest = manifest_of("manifest-locked.json")
        del manifest["conditions"][0]["command"]
        self.write_manifest("manifest.locked.json", manifest)

        diagnostic = self.diagnose()

        rule = self.rule_of(diagnostic, "manifest-schema")
        self.assertEqual((rule.status, diagnostic.stage), ("invalid", "locked"))
        self.assertEqual((rule.observed_value, rule.expected_value), ("invalid", "valid"))
        self.assertIn("command", rule.message)
        self.assertEqual(diagnostic.decision, "no-go")
        self.assertEqual(diagnostic.conditions, ())
        self.assert_rows_are_valid(diagnostic)

    def test_only_the_preliminary_manifest_still_shows_the_six_combinations(self) -> None:
        shutil.copyfile(EXAMPLES / "pilot-input.json", self.root.file("manifest.input.json"))
        preliminary = json.loads(self.root.file("manifest.input.json").read_text(encoding="utf-8"))
        for profile in preliminary["project_profiles"]:
            self.touch(profile)

        diagnostic = self.diagnose()

        self.assertEqual(diagnostic.stage, "preliminary")
        self.assertEqual(len(diagnostic.tracks), 6)
        self.assertEqual({track.unit_id for track in diagnostic.tracks}, {None})
        self.assertEqual(self.rule_of(diagnostic, "manifest-schema").status, "valid")
        summary = summary_markdown(diagnostic)
        self.assertIn("não foram materializadas", summary)
        self.assertIn("`preflight`", summary)

    def test_an_interrupted_qualification_reports_its_stage(self) -> None:
        manifest = manifest_of("manifest-qualified.json")
        self.write_manifest("manifest.qualified.json", manifest)
        self.materialize(manifest)

        diagnostic = self.diagnose()

        self.assertEqual(diagnostic.stage, "qualified")
        self.assertEqual(diagnostic.conditions, ())
        self.assertEqual({track.unit_id for track in diagnostic.tracks},
                         {unit["unit_id"] for unit in manifest["units"]})
        self.assertIn("`prepare`", summary_markdown(diagnostic))

    def test_the_locked_manifest_lists_the_thirty_conditions_as_not_executed(self) -> None:
        self.locked_root()

        diagnostic = self.diagnose()

        self.assertEqual(len(diagnostic.conditions), 30)
        self.assertEqual({state.status for state in diagnostic.conditions}, {"blocked"})
        self.assertEqual({state.reason for state in diagnostic.conditions}, {"not-executed"})
        self.assertEqual({track.status for track in diagnostic.tracks}, {"blocked"})
        self.assertEqual(self.rule_of(diagnostic, "artifact-reference").status, "valid")
        self.assertEqual(diagnostic.decision, "no-go")

    def test_a_missing_reference_is_reported(self) -> None:
        manifest = self.locked_root()
        self.root.file(manifest["conditions"][0]["filter_config_path"]).unlink()

        rule = self.rule_of(self.diagnose(), "artifact-reference")

        self.assertEqual(rule.status, "invalid")
        self.assertIn("filters/", rule.message)


class TestConditions(ReportTestCase):
    def test_an_empty_dataset_is_not_a_zero_result(self) -> None:
        self.locked_root()
        self.root.write_dataset(PILOT_RUNS, [])

        diagnostic = self.diagnose()

        self.assertEqual(self.rule_of(diagnostic, "dataset-schema", artifact="pilot-runs.csv")
                         .status, "valid")
        self.assertEqual({state.reason for state in diagnostic.conditions}, {"not-executed"})
        self.assertIn("N/A", summary_markdown(diagnostic))

    def test_a_completed_run_makes_its_condition_valid(self) -> None:
        manifest = self.locked_root()
        condition = manifest["conditions"][0]
        row = run_row(condition)
        self.root.write_dataset(PILOT_RUNS, [row])
        self.touch(row["result_path"], "{}\n")

        diagnostic = self.diagnose()

        state = diagnostic.conditions[0]
        self.assertEqual((state.condition_id, state.status), (condition["condition_id"], "valid"))
        self.assertEqual(state.attempt_number, 1)
        self.assertEqual(
            self.rule_of(diagnostic, "condition-completeness",
                         condition_id=condition["condition_id"]).status,
            "valid",
        )
        track = next(t for t in diagnostic.tracks if (t.language, t.track) == ("java", "coverage"))
        self.assertEqual((track.status, track.valid_conditions), ("blocked", 1))

    def test_an_invalid_result_invalidates_the_condition_and_its_track(self) -> None:
        manifest = self.locked_root()
        condition = manifest["conditions"][0]
        row = run_row(condition, result_status="invalid")
        self.root.write_dataset(PILOT_RUNS, [row])
        self.touch(row["result_path"], "{}\n")

        diagnostic = self.diagnose()

        self.assertEqual(diagnostic.conditions[0].status, "invalid")
        track = next(t for t in diagnostic.tracks if (t.language, t.track) == ("java", "coverage"))
        self.assertEqual(track.status, "invalid")
        self.assertEqual(diagnostic.reason, "condition-completeness-invalid")

    def test_a_second_attempt_that_completed_is_the_official_one(self) -> None:
        manifest = self.locked_root()
        condition = manifest["conditions"][0]
        first = run_row(condition, result_status="failed-technical", native_exit_code=137)
        second = run_row(condition, attempt_number=2, retry_reason="technical failure")
        second["result_path"] = second["result_path"].replace("attempt-1", "attempt-2")
        self.root.write_dataset(PILOT_RUNS, [first, second])
        for row in (first, second):
            self.touch(row["result_path"], "{}\n")

        state = self.diagnose().conditions[0]

        self.assertEqual((state.status, state.attempt_number), ("valid", 2))

    def test_the_last_attempt_is_the_one_reported_when_none_completed(self) -> None:
        manifest = self.locked_root()
        condition = manifest["conditions"][0]
        first = run_row(condition, result_status="failed-technical", native_exit_code=137)
        second = run_row(condition, attempt_number=2, result_status="failed-tool",
                         retry_reason="technical failure", native_exit_code=1)
        second["result_path"] = second["result_path"].replace("attempt-1", "attempt-2")
        self.root.write_dataset(PILOT_RUNS, [first, second])
        for row in (first, second):
            self.touch(row["result_path"], "{}\n")

        state = self.diagnose().conditions[0]

        self.assertEqual((state.status, state.attempt_number, state.reason),
                         ("invalid", 2, "failed-tool"))

    def test_an_exit_code_outside_the_condition_is_invalid(self) -> None:
        manifest = self.locked_root()
        condition = manifest["conditions"][0]
        row = run_row(condition, native_exit_code=3)
        self.root.write_dataset(PILOT_RUNS, [row])
        self.touch(row["result_path"], "{}\n")

        rule = self.rule_of(self.diagnose(), "native-outcome",
                            condition_id=condition["condition_id"])

        self.assertEqual((rule.status, rule.observed_value, rule.expected_value),
                         ("invalid", "3", "0"))


    def test_a_mapping_that_leaves_the_window_is_invalid(self) -> None:
        manifest = self.complete_root()
        condition = manifest["conditions"][0]
        rows = mapping_rows(manifest)
        outside = dict(rows[0])
        outside["source_path"] = source_path(condition["unit_id"], "Z")
        self.root.write_dataset(TOOL_SCOPE_MAPPINGS, [*rows, outside])

        rule = self.rule_of(self.diagnose(), "mapping-completeness",
                            condition_id=condition["condition_id"])

        self.assertEqual(rule.status, "invalid")
        self.assertIn("Z", rule.message)

    def test_a_file_of_the_window_without_a_mapping_is_invalid(self) -> None:
        manifest = self.complete_root()
        condition = manifest["conditions"][0]
        left = source_path(condition["unit_id"], "A")
        rows = [
            row for row in mapping_rows(manifest)
            if not (row["condition_id"] == condition["condition_id"]
                    and row["source_path"] == left)
        ]
        self.root.write_dataset(TOOL_SCOPE_MAPPINGS, rows)

        rule = self.rule_of(self.diagnose(), "mapping-completeness",
                            condition_id=condition["condition_id"])

        self.assertEqual(rule.status, "invalid")
        self.assertIn(left, rule.message)

    def test_a_condition_that_was_never_mapped_is_blocked(self) -> None:
        manifest = self.complete_root()
        condition = manifest["conditions"][0]
        rows = [row for row in mapping_rows(manifest)
                if row["condition_id"] != condition["condition_id"]]
        self.root.write_dataset(TOOL_SCOPE_MAPPINGS, rows)

        diagnostic = self.diagnose()

        for name in ("mapping-completeness", "filter-use"):
            rule = self.rule_of(diagnostic, name, condition_id=condition["condition_id"])
            self.assertEqual((rule.status, rule.message), ("blocked", "the condition has no "
                                                           "mapping row"), name)

    def test_a_mapping_that_points_to_another_filter_is_invalid(self) -> None:
        manifest = self.complete_root()
        condition = manifest["conditions"][0]
        rows = mapping_rows(manifest)
        for row in rows:
            if row["condition_id"] == condition["condition_id"]:
                row["filter_config_path"] = "filters/another.txt"
        self.root.write_dataset(TOOL_SCOPE_MAPPINGS, rows)

        rule = self.rule_of(self.diagnose(), "filter-use",
                            condition_id=condition["condition_id"])

        self.assertEqual(rule.status, "invalid")
        self.assertEqual(rule.expected_value, condition["filter_config_path"])


class TestDatasets(ReportTestCase):
    def test_a_dataset_that_cannot_be_read_blocks_its_key_rule(self) -> None:
        self.locked_root()
        self.touch("pilot-runs.csv", "wrong,header\n")

        diagnostic = self.diagnose()

        self.assertEqual(
            self.rule_of(diagnostic, "dataset-schema", artifact="pilot-runs.csv").status, "invalid"
        )
        self.assertEqual(
            self.rule_of(diagnostic, "dataset-key", artifact="pilot-runs.csv").status, "blocked"
        )

    def test_the_windows_of_each_unit_are_checked(self) -> None:
        manifest = self.locked_root()
        self.root.write_dataset(TEMPORAL_SCOPES, scope_rows(manifest))

        diagnostic = self.diagnose()

        for rule in ("scope-nesting", "scope-distinct"):
            self.assertEqual(self.rule_of(diagnostic, rule).status, "valid", rule)

    def test_windows_that_break_the_rules_are_reported(self) -> None:
        manifest = self.locked_root()
        rows = scope_rows(manifest)
        outside = dict(rows[0])
        outside.update({
            "window": "3",
            "cutoff_utc": CUTOFFS["3"],
            "source_path": source_path("java-general", "Z"),
        })
        self.root.write_dataset(TEMPORAL_SCOPES, [*rows, outside])

        diagnostic = self.diagnose()

        nesting = self.rule_of(diagnostic, "scope-nesting")
        self.assertEqual(nesting.status, "invalid")
        self.assertIn("java-general", nesting.message)

    def test_windows_equal_to_full_have_no_difference(self) -> None:
        manifest = self.locked_root()
        rows = [row for row in scope_rows(manifest) if row["source_path"].endswith("A.java")
                or not row["unit_id"].startswith("java-general")]
        self.root.write_dataset(TEMPORAL_SCOPES, rows)

        distinct = self.rule_of(self.diagnose(), "scope-distinct")

        self.assertEqual(distinct.status, "invalid")
        self.assertIn("java-general", distinct.message)

    def test_the_cross_checks_stay_blocked_without_their_inputs(self) -> None:
        self.locked_root()

        diagnostic = self.diagnose()

        for rule in ("cross-check-coverage", "cross-check-mutation", "cross-check-sfl"):
            found = self.rule_of(diagnostic, rule)
            self.assertEqual(found.status, "blocked", rule)
            self.assertIn("pair", found.message)

    def test_coverage_percentages_are_recomputed(self) -> None:
        manifest = self.locked_root()
        condition = manifest["conditions"][0]
        row = {
            "condition_id": condition["condition_id"],
            "attempt_number": 1,
            "unit_id": condition["unit_id"],
            "language": condition["language"],
            "tool": condition["tool"],
            "tool_version": condition["tool_version"],
            "anchor_sha": manifest["units"][0]["anchor_sha"],
            "window": condition["window"],
            "source_path": source_path(condition["unit_id"], "A"),
            "report_status": "reported",
            "eligible_lines": 4,
            "covered_lines": 3,
            "missed_lines": 1,
            "line_coverage": Decimal("0.75"),
            "eligible_branches": None,
            "covered_branches": None,
            "missed_branches": None,
            "branch_coverage": None,
            "validation_status": "valid",
            "raw_artifact_path": "conditions/x/attempts/attempt-1/raw/report.xml",
        }
        self.root.write_dataset(COVERAGE_RESULTS, [row])
        self.assertEqual(self.rule_of(self.diagnose(), "coverage-counts").status, "valid")

        self.root.write_dataset(COVERAGE_RESULTS, [{**row, "line_coverage": Decimal("0.5")}])
        rule = self.rule_of(self.diagnose(), "coverage-counts")

        self.assertEqual(rule.status, "invalid")
        self.assertIn(condition["condition_id"], rule.message)

    def test_the_summary_adds_the_coverage_of_each_window(self) -> None:
        manifest = self.complete_root()
        condition = manifest["conditions"][0]
        rows = [
            {
                "condition_id": condition["condition_id"], "attempt_number": 1,
                "unit_id": condition["unit_id"], "language": condition["language"],
                "tool": condition["tool"], "tool_version": condition["tool_version"],
                "anchor_sha": manifest["units"][0]["anchor_sha"], "window": condition["window"],
                "source_path": source_path(condition["unit_id"], name),
                "report_status": "reported", "eligible_lines": 4, "covered_lines": 3,
                "missed_lines": 1, "line_coverage": Decimal("0.75"), "eligible_branches": None,
                "covered_branches": None, "missed_branches": None, "branch_coverage": None,
                "validation_status": "valid",
                "raw_artifact_path": "conditions/x/attempts/attempt-1/raw/report.xml",
            }
            for name in ("A", "B")
        ]
        # A row that failed its validation never reaches the aggregates.
        discarded = {**rows[0], "source_path": source_path(condition["unit_id"], "C"),
                     "validation_status": "invalid"}
        self.root.write_dataset(COVERAGE_RESULTS, [*rows, discarded])

        summary = summary_markdown(self.diagnose())

        self.assertIn("| `java-general` | full | 2 | 8 | 6 | 0.75 |", summary)


class TestDecision(ReportTestCase):
    def test_the_decision_needs_technical_readiness_and_a_person(self) -> None:
        valid = [Rule("manifest-schema", "manifest", "m", "valid", "ok")]
        blocked = [*valid, Rule("condition-completeness", "condition", "c", "blocked", "no run")]

        self.assertEqual(pilot_report.decide("locked", True, True, valid)[0], "go")
        self.assertEqual(
            pilot_report.decide("locked", True, False, valid)[1], "human-confirmation-pending"
        )
        self.assertEqual(
            pilot_report.decide("locked", False, True, blocked)[1],
            "condition-completeness-blocked",
        )
        self.assertEqual(
            pilot_report.decide(None, True, True, valid), ("no-go", "manifest-missing")
        )

    def test_the_human_confirmation_is_read_from_the_decisions_record(self) -> None:
        self.locked_root()
        request = "decision-requests/pilot-go.json"
        cases = {
            "absent": (None, "blocked", "absent"),
            "approved": ("approve", "valid", "approve"),
            "rejected": ("reject", "invalid", "reject"),
        }
        for label, (decision, status, observed) in cases.items():
            with self.subTest(label):
                if decision is not None:
                    self.root.file("decisions.json").write_text(json.dumps([{
                        "decision_id": "pilot-go-2026-09-21",
                        "decision": decision,
                        "approved_by": "Fixture",
                        "decided_at_utc": "2026-09-21T12:00:00Z",
                        "request_path": request,
                    }], indent=2) + "\n", encoding="utf-8")
                diagnostic = self.diagnose()
                rule = self.rule_of(diagnostic, "human-confirmation")
                self.assertEqual((rule.status, rule.observed_value), (status, observed))
                self.assertEqual(diagnostic.human_confirmation, decision == "approve")

    def test_a_complete_run_leaves_only_the_rules_of_the_pending_tracks(self) -> None:
        self.complete_root()

        diagnostic = self.diagnose()

        self.assertEqual({state.status for state in diagnostic.conditions}, {"valid"})
        self.assertEqual({track.status for track in diagnostic.tracks}, {"validated"})
        blocked = {rule.rule for rule in diagnostic.rules if rule.status == "blocked"}
        self.assertEqual(blocked, {
            "coverage-counts", "mutation-identity", "mutation-status", "sfl-tests",
            "sfl-ground-truth", "sfl-counts", "cross-check-coverage", "cross-check-mutation",
            "cross-check-sfl", "dataset-schema", "dataset-key", "technical-readiness",
            "human-confirmation", "main-study-readiness",
        })
        self.assertEqual(
            [rule.status for rule in diagnostic.rules if rule.status == "invalid"], []
        )
        self.assertFalse(diagnostic.technical_readiness)
        self.assertEqual(diagnostic.decision, "no-go")


class TestOutput(ReportTestCase):
    def test_the_report_writes_both_projections_and_every_link_exists(self) -> None:
        self.complete_root()
        diagnostic = self.diagnose()

        written = write_report(self.root, diagnostic)
        again = write_report(self.root, diagnostic)

        self.assertEqual([path.name for path in written],
                         ["validation-results.csv", "pilot-summary.md"])
        self.assertEqual(written, again)
        self.root.read_dataset(VALIDATION_RESULTS)
        summary = self.root.file("pilot-summary.md").read_text(encoding="utf-8")
        titles = re.findall(r"^## (\d)\. (.+)$", summary, re.MULTILINE)
        self.assertEqual([number for number, _ in titles], list("123456"))
        links = re.findall(r"\]\(([^)]+)\)", summary)
        self.assertTrue(links)
        for link in links:
            self.assertTrue(self.root.file(link).exists(), link)

    def test_the_summary_says_what_is_allowed_next(self) -> None:
        self.complete_root()
        summary = summary_markdown(self.diagnose())

        self.assertIn("| Decisão | `no-go` |", summary)
        self.assertIn("| java | cobertura |", summary)
        self.assertIn("regras válidas", summary)

    def test_the_summary_lists_every_rule_that_did_not_pass(self) -> None:
        self.complete_root()
        diagnostic = self.diagnose()

        summary = summary_markdown(diagnostic)

        broken = [rule for rule in diagnostic.rules if rule.status != "valid"]
        self.assertNotIn("Nenhuma regra", summary)
        for rule in broken:
            self.assertIn(f"| `{rule.rule}` |", summary)
        self.assertIn("`cross-check-sfl`", summary)

    def test_the_report_needs_no_tool_no_network_and_no_container(self) -> None:
        for name in ("pilot_report.py", "pilot_summary.py"):
            source = (PACKAGE_ROOT / "temporal_analysis" / name).read_text(encoding="utf-8")
            for forbidden in ("subprocess", "socket", "urllib", "oci_executor", "git_history"):
                self.assertNotIn(forbidden, source, f"{name}: {forbidden}")


if __name__ == "__main__":
    unittest.main()
