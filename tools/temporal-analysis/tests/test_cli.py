from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


PACKAGE_ROOT = Path(__file__).resolve().parents[1]


class TemporalAnalysisCliTests(unittest.TestCase):
    def run_cli(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "temporal_analysis", *arguments],
            cwd=PACKAGE_ROOT,
            capture_output=True,
            check=False,
            text=True,
        )

    def test_pilot_help_lists_all_stages(self) -> None:
        result = self.run_cli("pilot", "--help")

        self.assertEqual(result.returncode, 0)
        for stage in ("preflight", "prepare", "run", "report"):
            self.assertIn(stage, result.stdout)

    def test_stage_help_lists_documented_arguments(self) -> None:
        for stage in ("preflight", "prepare", "run", "report"):
            with self.subTest(stage=stage):
                result = self.run_cli("pilot", stage, "--help")

                self.assertEqual(result.returncode, 0)
                self.assertIn("--manifest", result.stdout)
                self.assertIn("--artifacts", result.stdout)

                if stage == "run":
                    self.assertIn("--condition-id", result.stdout)
                else:
                    self.assertNotIn("--condition-id", result.stdout)

    def test_invalid_arguments_return_two(self) -> None:
        result = self.run_cli("pilot", "run", "--manifest", "input.json")

        self.assertEqual(result.returncode, 2)
        self.assertIn("--artifacts", result.stderr)

    def test_unimplemented_stages_fail_without_reporting_success(self) -> None:
        for stage in ("preflight", "prepare", "run"):
            with self.subTest(stage=stage):
                result = self.run_cli(
                    "pilot",
                    stage,
                    "--manifest",
                    "input.json",
                    "--artifacts",
                    "artifacts/pilot",
                )

                self.assertEqual(result.returncode, 2)
                self.assertIn("not implemented", result.stderr)
                self.assertNotIn("success", result.stdout.lower())

    def test_report_writes_a_no_go_diagnostic_for_an_unavailable_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            artifacts = root / "artifacts"
            result = self.run_cli(
                "pilot",
                "report",
                "--manifest",
                str(root / "missing.json"),
                "--artifacts",
                str(artifacts),
            )

            self.assertEqual(result.returncode, 2)
            self.assertIn("Report evidence:", result.stdout)
            self.assertIn("manifest-unavailable", result.stdout)
            self.assertTrue((artifacts / "validation-results.csv").is_file())
            self.assertTrue((artifacts / "pilot-summary.md").is_file())


if __name__ == "__main__":
    unittest.main()
