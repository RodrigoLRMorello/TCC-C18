"""Command-line interface of the temporal-analysis pilot."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path


class ExitCode(IntEnum):
    """Process exit codes defined in Section 3 of the implementation plan."""

    SUCCESS = 0
    INVALID_INPUT_OR_TERMINAL_FAILURE = 2
    HUMAN_DECISION_PENDING = 3
    RETRYABLE_TECHNICAL_FAILURE = 4


EXIT_CODE_DESCRIPTIONS = {
    ExitCode.SUCCESS: "success (for report, only a go decision)",
    ExitCode.INVALID_INPUT_OR_TERMINAL_FAILURE: "invalid input or terminal failure",
    ExitCode.HUMAN_DECISION_PENDING: "human decision pending",
    ExitCode.RETRYABLE_TECHNICAL_FAILURE:
        "first technical failure; retry with 'run --condition-id'",
}


@dataclass(frozen=True)
class PilotCommand:
    """A pilot stage exposed as a subcommand of 'temporal-analysis pilot'."""

    name: str
    summary: str
    manifest_help: str
    planned_task: str


# One record per pilot stage. The parser, the help text, and the "not implemented"
# message all read from these records, so a stage is changed in a single place.
PILOT_COMMANDS = (
    PilotCommand(
        name="preflight",
        summary="qualify candidates, tools, and environments",
        manifest_help="preliminary manifest (JSON) that lists the project profiles",
        planned_task="T21",
    ),
    PilotCommand(
        name="prepare",
        summary="consolidate the qualified evidence and lock the 30 conditions",
        manifest_help="qualified manifest (manifest.qualified.json) written by preflight",
        planned_task="T22",
    ),
    PilotCommand(
        name="run",
        summary="execute the pending conditions sequentially",
        manifest_help="locked manifest (manifest.locked.json) written by prepare",
        planned_task="T23",
    ),
    PilotCommand(
        name="report",
        summary="validate the available evidence and decide go or no-go",
        manifest_help="preliminary, qualified, or locked manifest",
        planned_task="T08 and T24",
    ),
)


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser without touching files, Docker, or the network."""
    epilog = _exit_codes_epilog()
    parser = argparse.ArgumentParser(
        prog="temporal-analysis",
        description="Temporal-analysis pilot: preflight -> prepare -> run -> report.",
        epilog=epilog,
        # Keeps the exit-code list of the epilog on separate lines.
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    groups = parser.add_subparsers(dest="group", metavar="GROUP", required=True)
    pilot = groups.add_parser(
        "pilot",
        help="run one stage of the temporal-analysis pilot",
        description="Run one stage of the temporal-analysis pilot.",
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    stages = pilot.add_subparsers(dest="command", metavar="COMMAND", required=True)
    for command in PILOT_COMMANDS:
        stage = stages.add_parser(
            command.name,
            help=command.summary,
            description=f"{command.summary.capitalize()}.",
            epilog=epilog,
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )
        stage.add_argument(
            "--manifest",
            type=Path,
            required=True,
            metavar="PATH",
            help=command.manifest_help,
        )
        stage.add_argument(
            "--artifacts",
            type=Path,
            required=True,
            metavar="PATH",
            help="root directory of the pilot artifacts",
        )
        if command.name == "run":
            stage.add_argument(
                "--condition-id",
                metavar="ID",
                help="repeat only this condition after a first technical failure (exit code 4)",
            )
        # Tells main() which stage was chosen without comparing strings.
        stage.set_defaults(pilot_command=command)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Parse the command line and return the process exit code.

    Invalid command lines make argparse exit with code 2 before this function returns.
    """
    arguments = build_parser().parse_args(argv)
    command: PilotCommand = arguments.pilot_command
    # No stage is implemented yet (task T01). Code 2 is the only exit code in the plan
    # that means neither success, a pending human decision, nor an allowed retry.
    print(
        f"temporal-analysis: 'pilot {command.name}' is not implemented yet "
        f"(planned in task {command.planned_task}).",
        file=sys.stderr,
    )
    return ExitCode.INVALID_INPUT_OR_TERMINAL_FAILURE


def _exit_codes_epilog() -> str:
    lines = ["exit codes:"]
    lines.extend(
        f"  {int(code)}  {description}" for code, description in EXIT_CODE_DESCRIPTIONS.items()
    )
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
