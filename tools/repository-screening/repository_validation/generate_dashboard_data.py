#!/usr/bin/env python3
"""Generate the compact fallback dataset used by the project dashboard."""

from __future__ import annotations

import argparse
from pathlib import Path

from repository_validation.dashboard_data import (
    DEFAULT_CANDIDATES,
    DEFAULT_METADATA,
    DEFAULT_OUTPUT,
    DEFAULT_TESTS,
    update_dashboard_snapshot,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=Path, default=DEFAULT_CANDIDATES)
    parser.add_argument("--metadata", type=Path, default=DEFAULT_METADATA)
    parser.add_argument("--tests", type=Path, default=DEFAULT_TESTS)
    parser.add_argument("-o", "--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    update_dashboard_snapshot(
        candidates_path=args.candidates,
        metadata_path=args.metadata,
        tests_path=args.tests,
        output_path=args.output,
    )
    print(f"Dashboard snapshot written to {args.output}")


if __name__ == "__main__":
    main()
