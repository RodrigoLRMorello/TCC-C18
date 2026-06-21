from __future__ import annotations

import sys
from typing import Any

from repository_validation.test_validation_cli import parse_args
from repository_validation.dashboard_data import update_dashboard_snapshot
from repository_validation.test_validation_csv_files import (
    read_validation_results,
    write_test_validation_results,
)
from repository_validation.test_validation_models import TEST_VALIDATION_FIELDNAMES
from repository_validation.test_validation_models import TestValidationThresholds
from repository_validation.test_validation_rows import build_test_validation_row


def validate_batch_arguments(batch_size: int | None, batch_number: int) -> None:
    if batch_size is not None and batch_size <= 0:
        raise ValueError("--batch-size must be greater than zero")
    if batch_number <= 0:
        raise ValueError("--batch-number must be greater than zero")


def is_row_in_batch(index: int, batch_size: int | None, batch_number: int) -> bool:
    if batch_size is None:
        return True
    start_index = ((batch_number - 1) * batch_size) + 1
    end_index = start_index + batch_size - 1
    return start_index <= index <= end_index


def build_existing_result_cache(output_path: Any, enabled: bool) -> dict[int, dict[str, str]]:
    if not enabled or not output_path.exists():
        return {}
    try:
        _, existing_rows = read_validation_results(output_path)
    except Exception:
        return {}

    cache: dict[int, dict[str, str]] = {}
    for index, row in enumerate(existing_rows, start=1):
        if not any(field in row for field in TEST_VALIDATION_FIELDNAMES):
            continue
        cache[index] = {field: row.get(field, "") for field in TEST_VALIDATION_FIELDNAMES}
    return cache


def build_resume_cache(output_path: Any, enabled: bool) -> dict[int, dict[str, str]]:
    cache: dict[int, dict[str, str]] = {}
    for key, cached_fields in build_existing_result_cache(output_path, enabled).items():
        if not is_reusable_result(cached_fields):
            continue
        cache[key] = cached_fields
    return cache


def is_reusable_result(cached_fields: dict[str, str]) -> bool:
    if cached_fields.get("test_collection_error", ""):
        return False
    if cached_fields.get("tests_approved", "") not in {"approved", "rejected"}:
        return False
    return all(field in cached_fields for field in TEST_VALIDATION_FIELDNAMES)

def main() -> int:
    args = parse_args()
    try:
        validate_batch_arguments(args.batch_size, args.batch_number)
    except ValueError as exc:
        print(f"Invalid arguments: {exc}", file=sys.stderr)
        return 1

    thresholds = TestValidationThresholds(min_test_cases=args.min_test_cases)

    try:
        fieldnames, rows = read_validation_results(args.input)
    except Exception as exc:  # noqa: BLE001
        print(f"Error reading input: {exc}", file=sys.stderr)
        return 1

    preserve_existing_rows = args.batch_size is not None or not args.no_resume
    existing_result_cache = build_existing_result_cache(args.output, preserve_existing_rows)
    resume_cache = (
        {}
        if args.no_resume
        else {
            key: cached_fields
            for key, cached_fields in existing_result_cache.items()
            if is_reusable_result(cached_fields)
        }
    )
    enriched_rows = []
    for index, row in enumerate(rows, start=1):
        if not is_row_in_batch(index, args.batch_size, args.batch_number):
            enriched_row = dict(row)
            enriched_row.update(existing_result_cache.get(index, {}))
            enriched_rows.append(enriched_row)
            continue

        cached_fields = resume_cache.get(index)
        if cached_fields:
            print(f"[{index}/{len(rows)}] Reusing tests for {row.get('url', '')}")
            enriched_row = dict(row)
            enriched_row.update(cached_fields)
            enriched_rows.append(enriched_row)
            continue

        print(f"[{index}/{len(rows)}] Inspecting tests for {row.get('url', '')}")
        enriched_row = build_test_validation_row(row, thresholds)
        enriched_rows.append(enriched_row)
        if not enriched_row.get("test_collection_error", ""):
            resume_cache[index] = {
                field: enriched_row.get(field, "") for field in TEST_VALIDATION_FIELDNAMES
            }

    write_test_validation_results(args.output, fieldnames, enriched_rows)
    print(f"Results saved to: {args.output}")
    try:
        update_dashboard_snapshot(
            metadata_path=args.input,
            tests_path=args.output,
        )
        print("Dashboard snapshot updated.")
    except Exception as exc:  # noqa: BLE001
        print(f"Warning: dashboard snapshot was not updated: {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
