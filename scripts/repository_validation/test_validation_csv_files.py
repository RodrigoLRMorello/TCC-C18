from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from repository_validation.candidate_csv_files import normalize_column_name
from repository_validation.test_validation_models import TEST_VALIDATION_FIELDNAMES


def read_validation_results(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        sample = csv_file.read(4096)
        csv_file.seek(0)
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        reader = csv.DictReader(csv_file, dialect=dialect)
        if not reader.fieldnames:
            raise ValueError("Input file has no header row.")

        normalized_fieldnames = [normalize_column_name(name) for name in reader.fieldnames]
        required = {"url", "language", "default_branch"}
        missing = sorted(required.difference(normalized_fieldnames))
        if missing:
            raise ValueError(f"Missing required column(s): {', '.join(missing)}")

        rows: list[dict[str, str]] = []
        for row in reader:
            rows.append({key: (value or "").strip() for key, value in row.items() if key is not None})

        return list(reader.fieldnames), rows


def write_test_validation_results(
    path: Path, original_fieldnames: list[str], rows: list[dict[str, Any]]
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = list(original_fieldnames)
    for extra_field in TEST_VALIDATION_FIELDNAMES:
        if extra_field not in fieldnames:
            fieldnames.append(extra_field)

    with path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(
            csv_file,
            fieldnames=fieldnames,
            delimiter=";",
            quoting=csv.QUOTE_ALL,
        )
        writer.writeheader()
        writer.writerows(rows)
