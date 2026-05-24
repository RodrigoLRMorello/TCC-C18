from __future__ import annotations

from typing import Any

from repository_validation.github_client import collect_metadata, parse_github_repo
from repository_validation.models import Thresholds
from repository_validation.validation import validate_candidate_and_metadata


def build_output_row(candidate: dict[str, str], thresholds: Thresholds) -> dict[str, Any]:
    row: dict[str, Any] = {
        "name": candidate.get("name", ""),
        "url": candidate.get("url", ""),
        "language": candidate.get("language", ""),
        "source": candidate.get("source", ""),
        "github_name_with_owner": "",
        "default_branch": "",
        "created_at": "",
        "last_commit_at": "",
        "age_years": "",
        "last_commit_months_ago": "",
        "stars": "",
        "commit_count_main": "",
        "validation_reasons": "",
        "error": "",
    }

    try:
        owner, repo = parse_github_repo(candidate.get("url", ""))
        metadata = collect_metadata(owner, repo)
        status, reasons = validate_candidate_and_metadata(candidate, metadata, thresholds)
        row.update(metadata)
        if status != "approved":
            row["validation_reasons"] = reasons
    except Exception as exc:  # noqa: BLE001 - keep processing remaining repositories.
        row["error"] = str(exc)

    return row
