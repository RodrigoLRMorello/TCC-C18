from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Thresholds:
    min_age_years: float | None
    max_last_commit_months: float | None
    min_stars: int | None
    min_commits: int | None

