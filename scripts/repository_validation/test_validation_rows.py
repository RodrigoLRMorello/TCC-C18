from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any

from repository_validation.github_client import parse_github_repo
from repository_validation.github_repository_contents import (
    get_blob_content,
    get_default_branch,
    get_file_content,
    get_raw_file_content,
    list_repository_tree,
)
from repository_validation.test_suite_analysis import (
    analyze_repository_tests,
    candidate_files_for_language,
)
from repository_validation.test_validation_models import (
    TEST_VALIDATION_FIELDNAMES,
    TestValidationThresholds,
)

MAX_FILE_DOWNLOAD_WORKERS = 8
MAX_CANDIDATE_FILE_SIZE_BYTES = 1_000_000
EMPTY_BLOB_SHA = "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"


def build_test_validation_row(
    input_row: dict[str, str], thresholds: TestValidationThresholds
) -> dict[str, Any]:
    row: dict[str, Any] = dict(input_row)
    for fieldname in TEST_VALIDATION_FIELDNAMES:
        row.setdefault(fieldname, "")

    try:
        owner, repo = parse_github_repo(row.get("url", ""))
        default_branch = row.get("default_branch", "").strip() or get_default_branch(owner, repo)
        row["default_branch"] = default_branch

        tree_entries = list_repository_tree(owner, repo, default_branch)
        candidate_files = candidate_files_for_language(row.get("language", ""), tree_entries)
        file_contents = _download_candidate_file_contents(
            owner, repo, default_branch, tree_entries, candidate_files
        )

        inspection = analyze_repository_tests(
            row.get("language", ""),
            tree_entries,
            file_contents,
            thresholds,
        )
        row.update(
            {
                "test_framework_detected": inspection.framework_detected,
                "test_framework_evidence": inspection.framework_evidence,
                "test_case_count": inspection.test_case_count,
                "test_files_count": inspection.test_files_count,
                "test_validation_reasons": inspection.validation_reasons,
                "tests_approved": inspection.tests_approved,
                "test_collection_error": "",
            }
        )
    except Exception as exc:  # noqa: BLE001 - keep processing remaining repositories.
        row["tests_approved"] = "rejected"
        row["test_validation_reasons"] = "test metadata collection failed"
        row["test_collection_error"] = str(exc)

    return row


def _download_candidate_file_contents(
    owner: str,
    repo: str,
    ref: str,
    tree_entries: list[dict[str, Any]],
    candidate_files: list[str],
) -> dict[str, str]:
    blobs_by_path = {
        entry.get("path"): entry
        for entry in tree_entries
        if entry.get("type") == "blob" and isinstance(entry.get("path"), str)
    }
    downloadable_files = [
        path
        for path in candidate_files
        if _is_downloadable_blob(blobs_by_path.get(path))
    ]

    with ThreadPoolExecutor(max_workers=MAX_FILE_DOWNLOAD_WORKERS) as executor:
        contents = executor.map(
            lambda path: _download_blob_for_path(owner, repo, ref, blobs_by_path, path),
            downloadable_files,
        )
    return dict(contents)


def _download_blob_for_path(
    owner: str,
    repo: str,
    ref: str,
    blobs_by_path: dict[object, dict[str, Any]],
    path: str,
) -> tuple[str, str]:
    blob = blobs_by_path[path]
    sha = blob.get("sha")
    if not isinstance(sha, str):
        raise RuntimeError(f"blob SHA not available for {path}")
    if sha == EMPTY_BLOB_SHA:
        return path, ""
    try:
        return path, get_raw_file_content(owner, repo, path, ref)
    except Exception:
        pass
    try:
        return path, get_blob_content(owner, repo, sha)
    except RuntimeError as exc:
        if "Bad credentials" not in str(exc):
            raise
        return path, get_file_content(owner, repo, path, ref)


def _is_downloadable_blob(blob: dict[str, Any] | None) -> bool:
    if not blob:
        return False
    size = blob.get("size")
    return not isinstance(size, int) or size <= MAX_CANDIDATE_FILE_SIZE_BYTES
