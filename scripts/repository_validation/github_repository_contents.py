from __future__ import annotations

import base64
import json
import subprocess
from typing import Any
from urllib.parse import quote
from urllib.request import Request, urlopen


def run_gh_api(arguments: list[str]) -> dict[str, Any]:
    command = ["gh", "api", *arguments]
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
    return json.loads(completed.stdout)


def get_default_branch(owner: str, repo: str) -> str:
    payload = run_gh_api([f"repos/{owner}/{repo}"])
    default_branch = payload.get("default_branch")
    if not default_branch:
        raise RuntimeError("default branch not found")
    return str(default_branch)


def list_repository_tree(owner: str, repo: str, ref: str) -> list[dict[str, Any]]:
    encoded_ref = quote(ref, safe="")
    payload = run_gh_api([f"repos/{owner}/{repo}/git/trees/{encoded_ref}?recursive=1"])
    tree = payload.get("tree")
    if not isinstance(tree, list):
        raise RuntimeError("repository tree not found")
    return [entry for entry in tree if isinstance(entry, dict)]


def get_file_content(owner: str, repo: str, path: str, ref: str) -> str:
    encoded_path = quote(path, safe="/")
    payload = run_gh_api(
        [
            "--method",
            "GET",
            f"repos/{owner}/{repo}/contents/{encoded_path}",
            "-f",
            f"ref={ref}",
        ]
    )
    encoded_content = payload.get("content")
    if not encoded_content:
        raise RuntimeError(f"file content not available for {path}")
    encoding = payload.get("encoding")
    if encoding != "base64":
        raise RuntimeError(f"unsupported encoding for {path}: {encoding}")

    content = base64.b64decode(encoded_content).decode("utf-8", errors="replace")
    return content


def get_blob_content(owner: str, repo: str, sha: str) -> str:
    payload = run_gh_api([f"repos/{owner}/{repo}/git/blobs/{sha}"])
    encoded_content = payload.get("content")
    if not encoded_content:
        raise RuntimeError(f"blob content not available for {sha}")
    encoding = payload.get("encoding")
    if encoding != "base64":
        raise RuntimeError(f"unsupported encoding for blob {sha}: {encoding}")

    return base64.b64decode(encoded_content).decode("utf-8", errors="replace")


def get_raw_file_content(owner: str, repo: str, path: str, ref: str) -> str:
    encoded_ref = quote(ref, safe="")
    encoded_path = quote(path, safe="/")
    url = f"https://raw.githubusercontent.com/{owner}/{repo}/{encoded_ref}/{encoded_path}"
    request = Request(url, headers={"User-Agent": "TCC-C18-repository-test-validation"})
    with urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8", errors="replace")
