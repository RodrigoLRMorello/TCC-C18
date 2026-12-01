"""One official execution per distinct scope, with complete native evidence."""
import json
import unittest
from unittest.mock import patch
from mutation_analysis.execution.runner import run_project
from mutation_analysis.evidence.run_receipts import RunBlockedError
from support.optimized_flow import SyntheticCosmicExecutor
from support.reproducibility import package_fixture

class RunnerTests(unittest.TestCase):
    def test_java_and_python_execute_once_per_distinct_scope(self):
        for language in ("java", "python"):
            with self.subTest(language=language):
                _, _, _, output, config = package_fixture(self, language)
                root = output / config.project_id
                report = json.loads((root / "report.json").read_text())
                independent = [c for c in report["conditions"] if not c["shared_measurement"]]
                self.assertEqual(len(independent), 1 if language == "java" else 2)
                for condition in independent:
                    directory = root / "runs" / condition["window"] / "official"
                    self.assertEqual({p.name for p in directory.iterdir()}, {"rep-1"})
                    self.assertEqual(len(condition["repetitions"]), 1)
                    self.assertTrue(condition["repetitions"][0]["official_comparable"])
                self.assertEqual(len(report["conditions"]), 5)

    def test_attempt_cannot_be_restarted_or_overwritten(self):
        _, _, _, output, config = package_fixture(self)
        with self.assertRaisesRegex(RunBlockedError, "already exists"):
            run_project(config, output, "official")

    def test_native_failure_stays_incomplete_and_has_no_summary(self):
        _, _, _, output, config = package_fixture(self, collect=False)
        with patch("mutation_analysis.execution.runner._execute_condition", side_effect=ValueError("native failure")):
            with self.assertRaises(RunBlockedError):
                run_project(config, output, "official", executor=SyntheticCosmicExecutor(config))
        root = output / config.project_id
        result = json.loads((root / "runs/full/official/rep-1/result.json").read_text())
        self.assertEqual(result["state"], "incomplete")
        self.assertIsNone(result["counts"])
        self.assertFalse((root / "summary.json").exists())
