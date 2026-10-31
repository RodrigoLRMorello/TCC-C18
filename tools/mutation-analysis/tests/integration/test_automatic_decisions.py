"""Automatic decisions depend on complete evidence, without score thresholds."""
import json
import unittest
from unittest.mock import patch
from support.optimized_flow import SyntheticPitExecutor
from support.pit import mutation_xml
from mutation_analysis.acceptance.candidate import _candidate
from mutation_analysis.acceptance.decisions import _warnings, read_collection
from mutation_analysis.evidence.run_receipts import RunBlockedError
from support.reproducibility import package_fixture

class AutomaticDecisionTests(unittest.TestCase):
    def test_java_and_python_are_accepted_without_a_reviewer(self):
        for language in ("java", "python"):
            with self.subTest(language=language):
                _, _, path, output, config = package_fixture(self, language)
                root = output / config.project_id
                self.assertEqual(_candidate(path, output)["decision"], "accepted")
                for name in ("collection", "acceptance"):
                    data = json.loads((root / f"decisions/{name}.json").read_text())
                    self.assertEqual(data["repetition_count"], 1)
                    self.assertEqual(set(data) & {"responsible", "reviewer"}, set())
                self.assertEqual({p.name for p in (root / "decisions").iterdir()}, {"collection.json", "acceptance.json"})

    def test_changed_screening_is_rejected(self):
        _, _, _, output, config = package_fixture(self)
        config.screening_reference.write_text("changed\n", encoding="utf-8")
        with self.assertRaises(RunBlockedError):
            read_collection(config, output / config.project_id)

    def test_inconclusive_observations_are_warnings(self):
        condition = {"window": "full", "state": "complete", "raw_score": 0,
                     "counts": {"timeout": 2, "error": 1, "uncovered": 3}}
        warnings = _warnings({"conditions": [condition, {**condition, "shared_measurement": True}]})
        self.assertEqual(warnings, [
            {"window": "full", "kind": "timeout", "count": 2},
            {"window": "full", "kind": "error", "count": 1},
            {"window": "full", "kind": "uncovered", "count": 3}])
        condition["raw_score"] = None
        self.assertIn({"window": "full", "kind": "undefined-score"}, _warnings({"conditions": [condition]}))


class MutantOutcomeTests(unittest.TestCase):
    def test_zero_score_and_all_timeouts_are_accepted_with_complete_evidence(self):
        for outcome, expected_score in (("SURVIVED", 0), ("TIMED_OUT", None)):
            class ObservedPit(SyntheticPitExecutor):
                def execute(self, **kwargs):
                    def observed(**values):
                        if values.get("status") == "KILLED":
                            values["status"] = outcome
                        return mutation_xml(**values)
                    with patch("support.optimized_flow.mutation_xml", side_effect=observed):
                        return super().execute(**kwargs)
            with self.subTest(outcome=outcome), patch("support.reproducibility.SyntheticPitExecutor", ObservedPit):
                _, _, _, output, config = package_fixture(self, "java")
                root = output / config.project_id
                summary = json.loads((root / "summary.json").read_text())
                self.assertEqual(summary["acceptance"]["state"], "accepted")
                self.assertEqual(summary["windows"][0]["raw_score"], expected_score)
                if outcome == "TIMED_OUT":
                    accepted = json.loads((root / "decisions/acceptance.json").read_text())
                    self.assertTrue(any(item["kind"] == "timeout" for item in accepted["warnings"]))
