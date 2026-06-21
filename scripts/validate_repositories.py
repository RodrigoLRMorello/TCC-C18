from __future__ import annotations

import sys
from repository_validation.candidate_csv_files import read_candidates, write_results
from repository_validation.command_line_arguments import parse_args
from repository_validation.dashboard_data import update_dashboard_snapshot
from repository_validation.models import Thresholds
from repository_validation.validation_result_rows import build_output_row


def main() -> int:
    args = parse_args()
    thresholds = Thresholds(
        min_age_years=args.min_age_years,
        max_last_commit_months=args.max_last_commit_months,
        min_stars=args.min_stars,
        min_commits=args.min_commits,
    )

    try:
        candidates = read_candidates(args.input)
    except Exception as exc:  # noqa: BLE001
        print(f"Error reading input: {exc}", file=sys.stderr)
        return 1

    rows = []
    for index, candidate in enumerate(candidates, start=1):
        print(f"[{index}/{len(candidates)}] Validating {candidate.get('url', '')}")
        rows.append(build_output_row(candidate, thresholds))

    write_results(args.output, rows)
    print(f"Results saved to: {args.output}")
    try:
        update_dashboard_snapshot(
            candidates_path=args.input,
            metadata_path=args.output,
        )
        print("Dashboard snapshot updated.")
    except Exception as exc:  # noqa: BLE001
        print(f"Warning: dashboard snapshot was not updated: {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
