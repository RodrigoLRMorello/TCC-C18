from __future__ import annotations


import argparse
from pathlib import Path

from repository_validation.paths import DATA_ROOT

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate candidate repositories using metadata from GitHub CLI."
    )
    parser.add_argument(
        "input",
        type=Path,
        help="CSV/TSV file exported from the candidates spreadsheet.",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=DATA_ROOT / "intermediate" / "repository-validation-results.csv",
        help="Output CSV path. Default: data/intermediate/repository-validation-results.csv",
    )
    parser.add_argument(
        "--min-age-years",
        type=float,
        default=None,
        help="Minimum project age in years required to pass validation.",
    )
    parser.add_argument(
        "--max-last-commit-months",
        type=float,
        default=None,
        help="Maximum number of months since the last commit allowed to pass validation.",
    )
    parser.add_argument(
        "--min-stars",
        type=int,
        default=None,
        help="Minimum number of GitHub stars required to pass validation.",
    )
    parser.add_argument(
        "--min-commits",
        type=int,
        default=None,
        help="Minimum number of commits on the default branch required to pass validation.",
    )
    return parser.parse_args()
