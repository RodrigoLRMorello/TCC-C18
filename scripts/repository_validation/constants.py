from __future__ import annotations

import re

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

RESULT_FIELDNAMES = [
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

