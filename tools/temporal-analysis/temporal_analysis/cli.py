"""Command-line interface for the temporal-analysis pilot."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path


PILOT_STAGES = ("preflight", "prepare", "run", "report")


def build_parser() -> argparse.ArgumentParser:
    """Build the documented command-line parser without external dependencies."""
    parser = argparse.ArgumentParser(
        prog="temporal-analysis",
        description="Run stages of the temporal-analysis pilot.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    pilot_parser = commands.add_parser(
        "pilot",
        help="Run a temporal-analysis pilot stage.",
    )
    stages = pilot_parser.add_subparsers(dest="stage", required=True)

    for stage in PILOT_STAGES:
        stage_parser = stages.add_parser(
            stage,
            help=f"Run the pilot {stage} stage.",
        )
        stage_parser.add_argument(
            "--manifest",
            required=True,
            type=Path,
            help="Path to the stage input manifest.",
        )
        stage_parser.add_argument(
            "--artifacts",
            required=True,
            type=Path,
            help="Path to the pilot artifacts root.",
        )
        if stage == "run":
            stage_parser.add_argument(
                "--condition-id",
                help="Retry the documented condition after a technical failure.",
            )

    return parser


def run_unimplemented_stage(stage: str) -> int:
    """Report that a pilot stage has no implementation in this delivery."""
    print(
        f"temporal-analysis pilot {stage} is not implemented yet; "
        "no pilot step was executed.",
        file=sys.stderr,
    )
    return 2


def main(arguments: Sequence[str] | None = None) -> int:
    """Parse CLI arguments and dispatch the currently available pilot stages."""
    parsed_arguments = build_parser().parse_args(arguments)
    if parsed_arguments.stage == "report":
        from temporal_analysis.report import generate_partial_report

        outcome = generate_partial_report(
            parsed_arguments.manifest,
            parsed_arguments.artifacts,
        )
        print(f"Report evidence: {outcome.summary_path}")
        print(
            "Next allowed action is recorded in pilot-summary.md; "
            f"decision={outcome.decision}, reason={outcome.reason_code}."
        )
        return 0 if outcome.decision == "go" else 2
    return run_unimplemented_stage(parsed_arguments.stage)
