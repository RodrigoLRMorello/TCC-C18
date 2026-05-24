from __future__ import annotations

from typing import Any

from repository_validation.models import Thresholds


def validate_candidate_and_metadata(
    candidate: dict[str, str], metadata: dict[str, Any], thresholds: Thresholds
) -> tuple[str, str]:
    reasons: list[str] = []
    language = candidate.get("language", "").strip().lower()
    source = candidate.get("source", "").strip().lower()

    if language not in {"python", "java"}:
        reasons.append("language is not python/java")

    if source not in {"github", "defects4j", "bugsinpy"}:
        reasons.append("source is not github/defects4j/bugsInPy")

    if thresholds.min_age_years is not None and (
        metadata["age_years"] is None or metadata["age_years"] < thresholds.min_age_years
    ):
        reasons.append(f"repository age is below {thresholds.min_age_years} years")

    if thresholds.max_last_commit_months is not None and (
        metadata["last_commit_months_ago"] is None
        or metadata["last_commit_months_ago"] > thresholds.max_last_commit_months
    ):
        reasons.append(f"last commit is older than {thresholds.max_last_commit_months} months")

    if thresholds.min_stars is not None and (
        metadata["stars"] is None or metadata["stars"] < thresholds.min_stars
    ):
        reasons.append(f"repository has fewer than {thresholds.min_stars} stars")

    if thresholds.min_commits is not None and (
        metadata["commit_count_main"] is None
        or metadata["commit_count_main"] < thresholds.min_commits
    ):
        reasons.append(
            f"repository has fewer than {thresholds.min_commits} commits on the default branch"
        )

    if reasons:
        return "rejected", "; ".join(reasons)
    return "approved", ""

