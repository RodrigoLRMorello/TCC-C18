from __future__ import annotations


import csv
from pathlib import Path
from typing import Any

from repository_validation.constants import RESULT_FIELDNAMES


def normalize_column_name(name: str) -> str:
    return name.strip().lower()


def read_candidates(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        sample = csv_file.read(4096)
        csv_file.seek(0)
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        reader = csv.DictReader(csv_file, dialect=dialect)
        if not reader.fieldnames:
            raise ValueError("Input file has no header row.")

        normalized_fieldnames = [normalize_column_name(name) for name in reader.fieldnames]
        required = {"name", "url", "language", "source"}
        missing = sorted(required.difference(normalized_fieldnames))
        if missing:
            raise ValueError(f"Missing required column(s): {', '.join(missing)}")

        candidates: list[dict[str, str]] = []
        for row in reader:
            normalized_row = {
                normalize_column_name(key): (value or "").strip()
                for key, value in row.items()
                if key is not None
            }
            candidates.append(normalized_row)
        return candidates


def write_results(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(
            csv_file,
            fieldnames=RESULT_FIELDNAMES,
            delimiter=";",
            quoting=csv.QUOTE_ALL,
        )
        writer.writeheader()
        writer.writerows(rows)
