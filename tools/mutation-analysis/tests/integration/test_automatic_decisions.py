"""Fixed automatic decisions on synthetic Java/Python evidence, without a person."""

import json
import unittest
from dataclasses import replace
from unittest.mock import patch

from mutation_analysis.acceptance.candidate import _candidate
from mutation_analysis.acceptance.corpus import corpus_document
from mutation_analysis.acceptance.decisions import read_collection
from mutation_analysis.acceptance.policy import POLICY_ID
from mutation_analysis.configuration.config import load_config
from mutation_analysis.evidence.run_receipts import RunBlockedError
from mutation_analysis.reporting.report import generate_report
from mutation_analysis.reporting.models import ReportBlockedError
from mutation_analysis.reproducibility.archive import verify_package
from mutation_analysis.reproducibility.catalog import import_package
from mutation_analysis.reproducibility.package import create_package
from mutation_analysis.reproducibility.restore import restore_package
from support.reproducibility import ImageTransport, package_fixture
from support.optimized_flow import SyntheticPitExecutor
from support.pit import mutation_xml


class DivergingPitExecutor(SyntheticPitExecutor):
    """Use real audit paths with recoverable, conflicting and inconclusive observations."""

    def execute(self, **kwargs):
        repetition = next((int(part[4:]) for part in kwargs["output_dir"].parts
                           if part.startswith("rep-")), None)
        if repetition is None:
            return super().execute(**kwargs)
        observations = (
            ("TIMED_OUT", "SURVIVED", "MEMORY_ERROR"),
            ("KILLED", "SURVIVED", "TIMED_OUT"),
            ("TIMED_OUT", "MEMORY_ERROR", "TIMED_OUT"),
        )

        def observed_mutation(**arguments):
            arguments["status"] = observations[arguments["index"]][repetition - 1]
            return mutation_xml(**arguments)

        with patch("support.optimized_flow.mutation_xml", side_effect=observed_mutation):
            return super().execute(**kwargs)


class AutomaticDecisionTests(unittest.TestCase):
    def test_java_and_python_complete_without_responsible_approval(self):
        for language in ("java", "python"):
            with self.subTest(language=language):
                parent, workspace, config_path, output, config = package_fixture(
                    self, language, automatic_decisions=True)
                root = output / config.project_id
                self.assertIsNone(config.research_approval)
                collection = read_collection(config, root)
                self.assertEqual(collection["decision"], "ready-for-collection")
                accepted = json.loads((root / "decisions/acceptance.json").read_text())
                self.assertEqual(accepted["decision"], "accepted")
                self.assertEqual(accepted["policy"], POLICY_ID)
                for path in (root / "decisions").glob("*.json"):
                    self.assertNotIn('"responsible"', path.read_text())
                summary = json.loads((root / "summary.json").read_text())
                self.assertEqual(summary["acceptance"]["state"], "accepted")
                candidate = _candidate(config_path, output)
                self.assertEqual(candidate["decision"], "accepted")
                corpus = corpus_document(config_path, [candidate])
                self.assertTrue(corpus["official_batch_ready"])
                self.assertFalse(corpus["language_coverage_complete"])
                before = (root / "decisions/acceptance.json").read_bytes()
                generate_report(config, output, "official")
                self.assertEqual((root / "decisions/acceptance.json").read_bytes(), before)

    def test_automatic_package_import_and_restore_preserve_decisions(self):
        parent, workspace, config_path, output, config = package_fixture(self, automatic_decisions=True)
        transport = ImageTransport()
        with patch("mutation_analysis.reproducibility.package.run_command", side_effect=transport.run), \
             patch("mutation_analysis.reproducibility.restore.run_command", side_effect=transport.run):
            package = create_package(config_path, output, workspace, parent / "package",
                                     batch_id="automatic-fixtures", attempt_id="attempt-1")
            self.assertEqual(verify_package(package)["schema_version"], 2)
            self.assertEqual(json.loads((package / "decision.json").read_text())["scientific_acceptance"], "accepted")
            imported = import_package(package, parent / "catalog")
            self.assertEqual(verify_package(imported)["decision_policy"], POLICY_ID)
            workspace.rename(parent / "original")
            receipt = restore_package(package, workspace)
        self.assertEqual(json.loads(receipt.read_text())["scientific_acceptance"], "accepted")
        self.assertEqual(json.loads((output / config.project_id / "summary.json").read_text())["acceptance"]["state"], "accepted")

    def test_changed_screening_and_frozen_configuration_are_blocked(self):
        _, _, config_path, output, config = package_fixture(self, automatic_decisions=True)
        root = output / config.project_id
        with self.assertRaises(RunBlockedError):
            read_collection(replace(config, workers=config.workers + 1), root)
        config.screening_reference.write_text("different-screening-record\n", encoding="utf-8")
        with self.assertRaises(RunBlockedError):
            read_collection(config, root)
        self.assertEqual(_candidate(config_path, output)["decision"], "blocked")

    def test_unknown_policy_and_manual_approval_combination_are_rejected(self):
        _, _, config_path, _, config = package_fixture(self, complete=False, automatic_decisions=True)
        document = json.loads(config_path.read_text())
        for change in ({"decision_policy": "unknown-policy"}, {"research_approval": str(config_path)},
                       {"screening_record": "first\nsecond"}):
            with self.subTest(change=change):
                config_path.write_text(json.dumps({**document, **change}), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_config(config_path)

    def test_zero_score_conflicts_and_timeouts_are_accepted_with_warnings(self):
        with patch("support.reproducibility.SyntheticPitExecutor", DivergingPitExecutor):
            _, _, _, output, config = package_fixture(self, "java", automatic_decisions=True)
        root = output / config.project_id
        accepted = json.loads((root / "decisions/acceptance.json").read_text())
        self.assertEqual(accepted["decision"], "accepted")
        self.assertEqual({item["kind"] for item in accepted["warnings"]},
                         {"recovered_count", "conflicting_count", "inconclusive_count"})
        summary = json.loads((root / "summary.json").read_text())
        self.assertEqual(summary["windows"][0]["raw_score"], 0)
        self.assertFalse(summary["windows"][0]["stable"])

    def test_incomplete_evidence_preserves_a_blocked_decision_without_official_summary(self):
        _, _, _, output, config = package_fixture(self, complete=False, automatic_decisions=True)
        with self.assertRaises(ReportBlockedError):
            generate_report(config, output, "official")
        root = output / config.project_id
        accepted = json.loads((root / "decisions/acceptance.json").read_text())
        self.assertEqual(accepted["decision"], "blocked")
        self.assertTrue(accepted["reasons"])
        self.assertFalse((root / "summary.json").exists())
