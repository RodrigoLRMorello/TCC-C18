from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

TESTS_ROOT = Path(__file__).resolve().parent
PACKAGE_ROOT = TESTS_ROOT.parent
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(TESTS_ROOT))

from manifest_fixtures import locked_manifest
from temporal_analysis.artifacts import ArtifactRuleError, ArtifactsRoot
from temporal_analysis.attempt_recovery import build_result
from temporal_analysis.csv_contracts import PILOT_RUNS
from temporal_analysis.csv_documents import serialize_csv
from temporal_analysis.json_documents import InvalidDocumentError

RECORDS = TESTS_ROOT / "fixtures" / "records"
CONDITION = "java-general-coverage-jacoco-full"


def record(name: str) -> dict[str, Any]:
    return json.loads((RECORDS / name).read_text(encoding="utf-8"))


class Probe:
    """Substitute for the container check of the executor, which only exists in T05."""

    def __init__(self, active: bool = False) -> None:
        self.active = active
        self.names: list[str] = []

    def __call__(self, name: str) -> bool:
        self.names.append(name)
        return self.active


class ArtifactsTestCase(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = ArtifactsRoot(Path(directory.name))

    def write_attempt(self, condition_id: str = CONDITION, attempt_number: int = 1) -> Path:
        attempt = dict(
            record("attempt-condition.json"),
            condition_id=condition_id,
            attempt_number=attempt_number,
            container_name=f"fixture-{condition_id}-attempt-{attempt_number}",
        )
        folder = self.root.condition_attempt(condition_id, attempt_number)
        self.root.write_json(self.root.relative(folder / "attempt.json"), attempt, "attempt")
        return folder

    def write_receipt_and_output(self, folder: Path) -> dict[str, Any]:
        receipt = record("native-exit.json")
        self.root.write_bytes(self.root.relative(folder / "raw" / "fixture-report.xml"), b"<f/>\n")
        self.write_receipt(folder, receipt)
        return receipt

    def write_receipt(self, folder: Path, receipt: dict[str, Any]) -> None:
        relative = self.root.relative(folder / "native-exit.json")
        self.root.write_json(relative, receipt, "native-exit")

    def completed_result(self, folder: Path, **changes: Any) -> dict[str, Any]:
        attempt = self.root.read_json(self.root.relative(folder / "attempt.json"), "attempt")
        result = build_result(
            attempt,
            result_status="completed",
            message="Fixture: the report was normalized.",
            receipt=record("native-exit.json"),
            raw_artifact_paths=[self.root.relative(folder / "raw" / "fixture-report.xml")],
        )
        result.update(changes)
        return result


class TestLayout(ArtifactsTestCase):
    def test_the_folders_follow_section_4_of_the_plan(self) -> None:
        key = record("attempt-qualification.json")["qualification_key"]

        condition = self.root.condition_attempt(CONDITION, 2)
        qualification = self.root.qualification_attempt(key, 1)

        self.assertEqual(
            self.root.relative(condition), f"conditions/{CONDITION}/attempts/attempt-2"
        )
        self.assertEqual(
            self.root.relative(qualification), "raw/preflight/java/1/general/coverage/attempt-1"
        )


class TestWriting(ArtifactsTestCase):
    def test_a_file_is_written_atomically_without_leftovers(self) -> None:
        path = self.root.write_text("raw/preflight/notes.txt", "fixture\n")

        self.assertEqual(path.read_bytes(), b"fixture\n")
        self.assertEqual([item.name for item in path.parent.iterdir()], ["notes.txt"])

    def test_a_preserved_source_is_never_overwritten(self) -> None:
        self.root.write_text("raw/preflight/notes.txt", "fixture\n")

        self.root.write_text("raw/preflight/notes.txt", "fixture\n")
        with self.assertRaises(ArtifactRuleError):
            self.root.write_text("raw/preflight/notes.txt", "other\n")

        self.assertEqual(self.root.file("raw/preflight/notes.txt").read_text(), "fixture\n")

    def test_projections_are_replaced_and_the_human_record_is_refused(self) -> None:
        self.root.write_text("pilot-summary.md", "# Fixture\n")
        self.root.write_text("pilot-summary.md", "# Fixture 2\n")

        with self.assertRaises(ArtifactRuleError):
            self.root.write_text("decisions.json", "[]\n")

        self.assertEqual(self.root.file("pilot-summary.md").read_text(), "# Fixture 2\n")
        self.assertFalse(self.root.file("decisions.json").exists())

    def test_a_failed_rename_keeps_the_previous_file(self) -> None:
        self.root.write_text("pilot-summary.md", "# Fixture\n")

        with mock.patch("os.replace", side_effect=OSError("fixture")):
            with self.assertRaises(OSError):
                self.root.write_text("pilot-summary.md", "# Broken\n")

        self.assertEqual(self.root.file("pilot-summary.md").read_text(), "# Fixture\n")
        self.assertEqual([item.name for item in self.root.path.iterdir()], ["pilot-summary.md"])

    def test_documents_are_validated_before_being_preserved(self) -> None:
        broken = dict(record("attempt-condition.json"), attempt_number=3)

        with self.assertRaises(InvalidDocumentError):
            self.root.write_json("conditions/x/attempt.json", broken, "attempt")

        self.assertFalse(self.root.file("conditions/x/attempt.json").exists())

    def test_a_native_artifact_is_copied_byte_for_byte(self) -> None:
        with tempfile.TemporaryDirectory() as outside:
            origin = Path(outside) / "report.bin"
            origin.write_bytes(b"\x00\xff\r\nfixture")

            path = self.root.copy_into(origin, "conditions/x/attempts/attempt-1/raw/report.bin")

        self.assertEqual(path.read_bytes(), b"\x00\xff\r\nfixture")


class TestAttemptEvidence(ArtifactsTestCase):
    def test_an_empty_folder_has_no_attempt_record(self) -> None:
        folder = self.root.condition_attempt(CONDITION, 1)
        probe = Probe()

        evidence = self.root.attempt_evidence(folder, probe)

        self.assertFalse(evidence.has_attempt_record)
        self.assertEqual(evidence.attempt_number, 1)
        self.assertEqual(probe.names, [])

    def test_the_container_is_asked_about_only_without_a_result(self) -> None:
        folder = self.write_attempt()
        probe = Probe()

        self.root.attempt_evidence(folder, probe)
        self.root.seal_result(folder, self.completed_result(folder))
        self.root.attempt_evidence(folder, probe)

        self.assertEqual(probe.names, [f"fixture-{CONDITION}-attempt-1"])

    def test_missing_outputs_are_listed(self) -> None:
        folder = self.write_attempt()
        self.write_receipt(folder, record("native-exit.json"))

        evidence = self.root.attempt_evidence(folder, Probe())

        self.assertEqual(evidence.missing_outputs, ("fixture-report.xml",))

    def test_unreadable_records_are_reported(self) -> None:
        folder = self.write_attempt()
        self.root.write_bytes(self.root.relative(folder / "result.json"), b"{\n")
        other = self.write_attempt(attempt_number=2)
        self.root.write_bytes(self.root.relative(other / "native-exit.json"), b"{\n")

        with_result = self.root.attempt_evidence(folder, Probe())
        with_receipt = self.root.attempt_evidence(other, Probe())

        self.assertTrue(with_result.result_is_unreadable)
        self.assertTrue(with_receipt.receipt_is_unreadable)


class TestRecoveryOnDisk(ArtifactsTestCase):
    def test_each_situation_gives_one_action_and_never_runs_the_tool(self) -> None:
        fresh = self.root.condition_attempt(CONDITION, 1)
        started = self.write_attempt("java-general-mutation-pit-full")
        with_receipt = self.write_attempt("java-general-mutation-pit-3m")
        self.write_receipt_and_output(with_receipt)
        finished = self.write_attempt("java-general-coverage-jacoco-3m")
        self.write_receipt_and_output(finished)
        self.root.seal_result(finished, self.completed_result(finished))

        plans = {
            "start": self.root.plan_recovery(fresh, Probe()),
            "seal-failed-technical": self.root.plan_recovery(started, Probe()),
            "wait-for-container": self.root.plan_recovery(started, Probe(active=True)),
            "normalize-outputs": self.root.plan_recovery(with_receipt, Probe()),
            "reuse-result": self.root.plan_recovery(finished, Probe()),
        }

        self.assertEqual({action: plan.action for action, plan in plans.items()},
                         {action: action for action in plans})
        resumed = [plan for action, plan in plans.items() if action != "start"]
        self.assertEqual([plan.may_run_tool for plan in resumed], [False] * 4)


class TestSealing(ArtifactsTestCase):
    def test_a_result_is_written_once_for_its_own_attempt(self) -> None:
        folder = self.write_attempt()
        result = self.completed_result(folder)

        self.root.seal_result(folder, result)
        self.root.seal_result(folder, result)
        with self.assertRaises(ArtifactRuleError):
            self.root.seal_result(folder, dict(result, message="Fixture: another message."))

        preserved = self.root.read_json(self.root.relative(folder / "result.json"), "result")
        self.assertEqual(preserved["message"], "Fixture: the report was normalized.")

    def test_a_result_of_another_attempt_is_refused(self) -> None:
        folder = self.write_attempt()
        other = self.write_attempt("java-general-mutation-pit-full")
        result = self.completed_result(other)

        with self.assertRaises(ArtifactRuleError):
            self.root.seal_result(folder, result)
        with self.assertRaises(ArtifactRuleError):
            self.root.seal_result(folder, dict(result, condition_id=CONDITION, attempt_number=2))


class TestProjections(ArtifactsTestCase):
    def test_the_runs_dataset_is_rebuilt_from_preserved_results(self) -> None:
        manifest = locked_manifest()
        condition = manifest["conditions"][0]["condition_id"]
        first = self.write_attempt(condition, 1)
        attempt = self.root.read_json(self.root.relative(first / "attempt.json"), "attempt")
        self.root.seal_result(first, build_result(
            attempt,
            result_status="failed-technical",
            reason_code="container-not-started",
            message="Fixture: the container ended before the command.",
        ))
        second = self.write_attempt(condition, 2)
        self.write_receipt_and_output(second)
        self.root.seal_result(second, self.completed_result(
            second, retry_reason="Fixture: the runtime restarted."
        ))

        rows = self.root.rebuild_runs_dataset(manifest)
        text = self.root.file("pilot-runs.csv").read_text(encoding="utf-8")
        self.root.rebuild_runs_dataset(manifest)

        self.assertEqual([row["attempt_number"] for row in rows], [1, 2])
        self.assertEqual([row["result_status"] for row in rows], ["failed-technical", "completed"])
        self.assertEqual(text, serialize_csv(PILOT_RUNS, rows))
        self.assertEqual(self.root.file("pilot-runs.csv").read_text(encoding="utf-8"), text)
        plans = [self.root.plan_recovery(folder, Probe()) for folder in (first, second)]
        self.assertEqual([plan.action for plan in plans], ["reuse-result"] * 2)

    def test_a_result_in_the_wrong_folder_is_refused(self) -> None:
        manifest = locked_manifest()
        condition = manifest["conditions"][0]["condition_id"]
        folder = self.write_attempt(condition, 1)
        foreign = self.write_attempt("java-general-mutation-pit-full", 1)
        result = self.completed_result(foreign)
        self.root.write_json(self.root.relative(folder / "result.json"), result, "result")

        with self.assertRaises(ArtifactRuleError):
            self.root.rebuild_runs_dataset(manifest)


if __name__ == "__main__":
    unittest.main()
