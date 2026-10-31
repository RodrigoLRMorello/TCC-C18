"""Single-execution reporting and tamper detection on complete fixture evidence."""
import json
import unittest
from mutation_analysis.reporting.conditions import duration_summary
from mutation_analysis.reporting.document import build_report
from mutation_analysis.reporting.models import ReportBlockedError
from support.reproducibility import package_fixture

class ReportTests(unittest.TestCase):
    def test_summary_exposes_the_observed_duration(self):
        _, _, _, output, config = package_fixture(self)
        root = output / config.project_id
        report = build_report(config, output, "official")
        summary = json.loads((root / "summary.json").read_text())
        self.assertEqual(summary["schema_version"], 3)
        self.assertEqual(summary["acceptance"], {"state": "accepted"})
        for compact, condition in zip(summary["windows"], report["conditions"]):
            self.assertEqual(compact["repetition_count"], 1)
            self.assertEqual(compact["duration_seconds"], condition["repetitions"][0]["duration_seconds"])
            self.assertEqual(set(compact), {"window", "state", "canonical_window", "shared_measurement",
                "selected_file_count", "repetition_count", "counts", "raw_score", "duration_seconds", "comparison_with_full"})
        comparison = report["conditions"][1]["comparison"]
        self.assertEqual(comparison["time_basis"], "single execution")
        self.assertEqual(comparison["time_saved_seconds"],
            report["conditions"][0]["timing"]["duration_seconds"] - report["conditions"][1]["timing"]["duration_seconds"])

    def test_duration_is_single_or_unmeasured(self):
        self.assertEqual(duration_summary([9]), {"duration_seconds": 9})
        self.assertEqual(duration_summary([]), {"duration_seconds": None})
        for values in ([1, 2], [True], [-1], [float("nan")], [float("inf")]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                duration_summary(values)

    def test_missing_or_extra_execution_is_rejected(self):
        for extra in (True, False):
            with self.subTest(extra=extra):
                _, _, _, output, config = package_fixture(self)
                directory = output / config.project_id / "runs/full/official"
                if extra:
                    (directory / "rep-2").mkdir()
                else:
                    (directory / "rep-1").rename(directory / "missing")
                with self.assertRaisesRegex(ReportBlockedError, "exactly one"):
                    build_report(config, output, "official")

    def test_changed_result_is_rejected(self):
        for field, value in (("counts", {}), ("duration_seconds", -1), ("official_comparable", False)):
            with self.subTest(field=field):
                _, _, _, output, config = package_fixture(self)
                path = output / config.project_id / "runs/full/official/rep-1/result.json"
                data = json.loads(path.read_text())
                path.write_text(json.dumps({**data, field: value}), encoding="utf-8")
                with self.assertRaises(ReportBlockedError):
                    build_report(config, output, "official")

    def test_changed_scope_alias_is_rejected(self):
        _, _, _, output, config = package_fixture(self)
        root = output / config.project_id
        alias = next(root.glob("runs/*/official/reference.json"))
        data = json.loads(alias.read_text())
        alias.write_text(json.dumps({**data, "canonical_window": "full"}), encoding="utf-8")
        with self.assertRaises(ReportBlockedError):
            build_report(config, output, "official")
