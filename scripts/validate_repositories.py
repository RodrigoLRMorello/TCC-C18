#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


GITHUB_RE = re.compile(r"^(?P<owner>[^/\s]+)/(?P<repo>[^/\s]+?)(?:\.git)?$")

QUERY = """
query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) {
    nameWithOwner
    url
    createdAt
    stargazerCount
    defaultBranchRef {
      name
      target {
        ... on Commit {
          committedDate
          history {
            totalCount
          }
        }
      }
    }
  }
}
"""


@dataclass(frozen=True)
class Thresholds:
    min_age_years: float | None
    max_last_commit_months: float | None
    min_stars: int | None
    min_commits: int | None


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
        default=Path("repository_validation_results_en.csv"),
        help="Output CSV path. Default: repository_validation_results_en.csv",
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


def parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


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


def parse_github_repo(value: str) -> tuple[str, str]:
    value = value.strip()
    if not value:
        raise ValueError("empty repository URL")

    shorthand = GITHUB_RE.match(value)
    if shorthand:
        return shorthand.group("owner"), shorthand.group("repo")

    if value.startswith("git@github.com:"):
        value = value.removeprefix("git@github.com:")
        match = GITHUB_RE.match(value)
        if match:
            return match.group("owner"), match.group("repo")

    parsed = urlparse(value)
    if parsed.netloc.lower() not in {"github.com", "www.github.com"}:
        raise ValueError("not a github.com URL")

    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) < 2:
        raise ValueError("GitHub URL must include owner and repository name")

    owner = parts[0]
    repo = parts[1].removesuffix(".git")
    return owner, repo


def run_gh_graphql(owner: str, repo: str) -> dict[str, Any]:
    command = [
        "gh",
        "api",
        "graphql",
        "-f",
        f"query={QUERY}",
        "-F",
        f"owner={owner}",
        "-F",
        f"name={repo}",
    ]
    completed = subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if completed.returncode != 0:
        error = completed.stderr.strip() or completed.stdout.strip()
        raise RuntimeError(error)

    payload = json.loads(completed.stdout)
    repository = payload.get("data", {}).get("repository")
    if not repository:
        raise RuntimeError("repository not found or inaccessible")
    return repository


def collect_metadata(owner: str, repo: str) -> dict[str, Any]:
    repository = run_gh_graphql(owner, repo)
    default_branch = repository.get("defaultBranchRef") or {}
    target = default_branch.get("target") or {}

    created_at = parse_datetime(repository.get("createdAt"))
    last_commit_at = parse_datetime(target.get("committedDate"))
    now = datetime.now(timezone.utc)

    age_days = (now - created_at).days if created_at else None
    age_years = round(age_days / 365.25, 2) if age_days is not None else None
    days_since_last_commit = (now - last_commit_at).days if last_commit_at else None
    last_commit_months_ago = (
        round(days_since_last_commit / 30.44, 2) if days_since_last_commit is not None else None
    )
    commit_count = (target.get("history") or {}).get("totalCount")

    return {
        "github_name_with_owner": repository.get("nameWithOwner", f"{owner}/{repo}"),
        "default_branch": default_branch.get("name", ""),
        "created_at": created_at.isoformat() if created_at else "",
        "last_commit_at": last_commit_at.isoformat() if last_commit_at else "",
        "age_years": age_years,
        "last_commit_months_ago": last_commit_months_ago,
        "stars": repository.get("stargazerCount"),
        "commit_count_main": commit_count,
    }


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
        reasons.append(
            f"last commit is older than {thresholds.max_last_commit_months} months"
        )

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
    except Exception as exc:  # noqa: BLE001 - keep processing the remaining repositories.
        row["error"] = str(exc)

    return row


def write_results(path: Path, rows: list[dict[str, Any]]) -> None:
    fieldnames = [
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
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
