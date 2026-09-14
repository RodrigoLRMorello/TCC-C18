from __future__ import annotations

import contextlib
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from temporal_analysis.cli import EXIT_CODE_DESCRIPTIONS, PILOT_COMMANDS, ExitCode, main

# The paths do not exist: parsing must not depend on manifests or artifacts.
PATH_ARGUMENTS = ["--manifest", "missing-manifest.json", "--artifacts", "missing-artifacts"]
CONDITION_ID = "java-general-coverage-jacoco-full"


def run_cli(argv: list[str]) -> tuple[int, str, str]:
    """Run the CLI in-process and return (exit code, stdout, stderr)."""
    stdout = io.StringIO()
    stderr = io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        try:
            code = main(argv)
        except SystemExit as exit_request:
            code = exit_request.code
    return int(code), stdout.getvalue(), stderr.getvalue()


class TestHelp(unittest.TestCase):
    def test_top_level_help_documents_the_exit_codes(self) -> None:
        code, stdout, _ = run_cli(["--help"])

        self.assertEqual(code, ExitCode.SUCCESS)
        for exit_code, description in EXIT_CODE_DESCRIPTIONS.items():
            self.assertIn(f"  {int(exit_code)}  {description}", stdout)

    def test_pilot_exposes_the_four_planned_stages(self) -> None:
        self.assertEqual(
            [command.name for command in PILOT_COMMANDS],
            ["preflight", "prepare", "run", "report"],
        )
        code, _, _ = run_cli(["pilot", "--help"])
        self.assertEqual(code, ExitCode.SUCCESS)

    def test_stage_help_documents_the_required_paths(self) -> None:
        for command in PILOT_COMMANDS:
            with self.subTest(command=command.name):
                code, stdout, _ = run_cli(["pilot", command.name, "--help"])

                self.assertEqual(code, ExitCode.SUCCESS)
                self.assertIn("--manifest PATH", stdout)
                self.assertIn("--artifacts PATH", stdout)
                # "--condition-id ID" is the option itself; the exit-code epilog also
                # mentions "run --condition-id", so a bare substring check is not enough.
                self.assertEqual("--condition-id ID" in stdout, command.name == "run")


class TestArgumentErrors(unittest.TestCase):
    def test_invalid_command_lines_exit_with_code_2(self) -> None:
        invalid_command_lines = {
            "no arguments": [],
            "group without stage": ["pilot"],
            "unknown group": ["experiment"],
            "unknown stage": ["pilot", "execute", *PATH_ARGUMENTS],
            "missing manifest": ["pilot", "preflight", "--artifacts", "missing-artifacts"],
            "missing artifacts": ["pilot", "prepare", "--manifest", "missing-manifest.json"],
            "unknown option": ["pilot", "report", *PATH_ARGUMENTS, "--verbose"],
            "condition id outside run": [
                "pilot", "report", *PATH_ARGUMENTS, "--condition-id", CONDITION_ID,
            ],
        }
        for label, argv in invalid_command_lines.items():
            with self.subTest(label):
                code, stdout, stderr = run_cli(argv)

                self.assertEqual(code, ExitCode.INVALID_INPUT_OR_TERMINAL_FAILURE)
                self.assertEqual(stdout, "")
                self.assertIn("usage:", stderr)


class TestUnimplementedStages(unittest.TestCase):
    def test_stages_report_that_they_are_not_implemented_without_success(self) -> None:
        for command in PILOT_COMMANDS:
            with self.subTest(command=command.name):
                code, stdout, stderr = run_cli(["pilot", command.name, *PATH_ARGUMENTS])

                self.assertNotEqual(code, ExitCode.SUCCESS)
                self.assertEqual(code, ExitCode.INVALID_INPUT_OR_TERMINAL_FAILURE)
                self.assertEqual(stdout, "")
                self.assertIn("not implemented", stderr)
                self.assertIn(command.planned_task, stderr)

    def test_run_accepts_a_condition_id(self) -> None:
        code, _, stderr = run_cli(["pilot", "run", *PATH_ARGUMENTS, "--condition-id", CONDITION_ID])

        self.assertEqual(code, ExitCode.INVALID_INPUT_OR_TERMINAL_FAILURE)
        self.assertNotIn("usage:", stderr)
        self.assertIn("not implemented", stderr)


class TestExitCodes(unittest.TestCase):
    def test_exit_codes_match_the_implementation_plan(self) -> None:
        self.assertEqual(
            {code.name: int(code) for code in ExitCode},
            {
                "SUCCESS": 0,
                "INVALID_INPUT_OR_TERMINAL_FAILURE": 2,
                "HUMAN_DECISION_PENDING": 3,
                "RETRYABLE_TECHNICAL_FAILURE": 4,
            },
        )


if __name__ == "__main__":
    unittest.main()
