from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

from repository_validation.constants import GITHUB_RE, QUERY


def parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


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

