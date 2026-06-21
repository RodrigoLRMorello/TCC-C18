from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from repository_validation.paths import DASHBOARD_ROOT, DATA_ROOT

DEFAULT_CANDIDATES = DATA_ROOT / "input" / "candidate-repositories.csv"
DEFAULT_METADATA = DATA_ROOT / "intermediate" / "repository-validation-results.csv"
DEFAULT_TESTS = DATA_ROOT / "processed" / "repository-test-validation-results.csv"
DEFAULT_OUTPUT = DASHBOARD_ROOT / "data" / "dashboard-data.js"

FIELDS = (
    "name",
    "url",
    "language",
    "source",
    "github_name_with_owner",
    "default_branch",
    "created_at",
    "last_commit_at",
    "age_years",
    "last_commit_months_ago",
    "stars",
    "commit_count_main",
    "validation_reasons",
    "error",
    "test_framework_detected",
    "test_case_count",
    "test_files_count",
    "test_validation_reasons",
    "tests_approved",
    "test_collection_error",
)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        sample = stream.read(4096)
        stream.seek(0)
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        return list(csv.DictReader(stream, dialect=dialect))


def compact(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    return [
        {field: row.get(field, "") for field in FIELDS if field in row}
        for row in rows
    ]


def update_dashboard_snapshot(
    *,
    candidates_path: Path = DEFAULT_CANDIDATES,
    metadata_path: Path = DEFAULT_METADATA,
    tests_path: Path = DEFAULT_TESTS,
    output_path: Path = DEFAULT_OUTPUT,
) -> None:
    payload = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "candidates": compact(read_csv(candidates_path)),
        "metadata": compact(read_csv(metadata_path)),
        "tests": compact(read_csv(tests_path)),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, ensure_ascii=True, separators=(",", ":"))
    temporary_path = output_path.with_suffix(f"{output_path.suffix}.tmp")
    temporary_path.write_text(
        f"window.DASHBOARD_SNAPSHOT = {serialized};\n", encoding="utf-8"
    )
    temporary_path.replace(output_path)
