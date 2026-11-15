"""Save the result of one repository into the batch data files.

    save-results.py <slug> [--cleanup]

Reads batch-work/<slug>/summary.json and coverage-results.csv and writes the rows of the repository
into data/results/coverage/. Saving the same repository again replaces its rows, so the files can
be regenerated safely. A repository that stopped (blocked or failed) also gets its row in
coverage-batch-repositories.csv, with the stage and the reason.

With --cleanup it then archives the native artifacts to batch-raw/<slug>.tar.gz and deletes the
clone, the work folder and the image, to keep the disk free.
"""
from __future__ import annotations

import csv
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

from batch_common import CLONES, DATA, PROFILES, RAW, WORK

TOOL_VERSIONS = {"jacoco": "0.8.15", "coverage.py": "7.16.1"}
REPOSITORY_COLUMNS = [
    "position", "repo_id", "slug", "language", "build_system", "tool", "tool_version", "status",
    "review", "stop_stage", "stop_reason", "anchor_sha", "anchor_date_utc", "first_parent_commits",
    "production_loc_order", "image_digest", "tests_total", "tests_skipped", "tests_deselected",
    "deselect_rounds", "adjust_rounds", "files_full", "total_seconds", "finished_at_utc", "notes",
]
WINDOW_COLUMNS = [
    "repo_id", "language", "window", "files", "loc", "eligible_lines", "covered_lines",
    "line_coverage_pct", "eligible_branches", "covered_branches", "branch_coverage_pct",
    "duration_seconds", "cross_check", "condition_status",
]
FILE_COLUMNS = [
    "repo_id", "window", "source_path", "report_status", "eligible_lines", "covered_lines",
    "missed_lines", "line_coverage", "eligible_branches", "covered_branches", "missed_branches",
    "branch_coverage", "validation_status", "attempt_number", "anchor_sha",
]
DESELECTED_COLUMNS = ["repo_id", "test_id", "reason"]
DESELECT_REASON = "failed in the isolated baseline run (no network, read-only root)"


def read_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_rows(path: Path, columns: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def notes(config: dict, summary: dict) -> str:
    """The notes of the profile, plus the machine and the memory bound of the containers when they are
    not those of the batch machine."""
    text = config.get("notes", "")
    host = summary.get("host")
    if host:
        text = f"{text} Machine: {host}; its times are not comparable with those of the batch machine.".strip()
    memory = summary.get("container_memory")
    if memory and memory != summary.get("container_memory_default"):
        text = f"{text} Container memory bound: {memory} (TCC_CONTAINER_MEMORY).".strip()
    return text


def replace_repository(name: str, columns: list[str], repo_id: str, new_rows: list[dict]) -> None:
    path = DATA / name
    kept = [row for row in read_rows(path) if row["repo_id"] != repo_id]
    write_rows(path, columns, kept + new_rows)


def blank(value):
    return "" if value is None else value


def save(slug: str) -> dict:
    work = WORK / slug
    summary = json.loads((work / "summary.json").read_text(encoding="utf-8"))
    repo_id = summary["repo_id"]
    config_file = PROFILES / slug / "config.json"
    config = json.loads(config_file.read_text(encoding="utf-8")) if config_file.exists() else {}
    deselected_file = PROFILES / slug / "deselected-tests.txt"
    deselected = (
        [line for line in deselected_file.read_text(encoding="utf-8").splitlines() if line.strip()]
        if deselected_file.exists() else []
    )
    order = next((r for r in read_rows(DATA / "coverage-batch-order.csv") if r["repo_id"] == repo_id), {})
    windows = summary.get("windows", [])
    full = next((w for w in windows if w["window"] == "full"), {})
    DATA.mkdir(parents=True, exist_ok=True)

    repository_row = {
        **summary,
        "position": order.get("position", ""),
        "tool_version": TOOL_VERSIONS[summary["tool"]],
        "production_loc_order": order.get("production_loc", ""),
        "tests_deselected": len(deselected),
        "deselect_rounds": config.get("deselect_rounds", 0),
        "adjust_rounds": config.get("adjust_rounds", 0),
        "files_full": full.get("files", ""),
        # A decision taken after the run (for example, a failed cross-check accepted as valid); the
        # status keeps the outcome of the run itself.
        "review": config.get("review", ""),
        "notes": notes(config, summary),
    }
    repository_row = {key: blank(repository_row.get(key)) for key in REPOSITORY_COLUMNS}
    replace_repository("coverage-batch-repositories.csv", REPOSITORY_COLUMNS, repo_id, [repository_row])

    window_rows = [
        {"repo_id": repo_id, "language": summary["language"], **{k: blank(v) for k, v in w.items()}}
        for w in windows
    ]
    replace_repository("coverage-batch-windows.csv", WINDOW_COLUMNS, repo_id, window_rows)

    file_rows = [
        {"repo_id": repo_id, **row} for row in read_rows(work / "coverage-results.csv")
    ] if summary.get("windows") else []
    replace_repository("coverage-batch-files.csv", FILE_COLUMNS, repo_id, file_rows)

    deselected_rows = [
        {"repo_id": repo_id, "test_id": test_id, "reason": DESELECT_REASON} for test_id in deselected
    ]
    replace_repository("coverage-batch-deselected-tests.csv", DESELECTED_COLUMNS, repo_id, deselected_rows)
    check(summary, window_rows, file_rows)
    return summary


def check(summary: dict, window_rows: list[dict], file_rows: list[dict]) -> None:
    """The sum of the files of a window must be the total of that window."""
    for window in window_rows:
        files = [row for row in file_rows if row["window"] == window["window"]]
        eligible = sum(int(row["eligible_lines"]) for row in files)
        covered = sum(int(row["covered_lines"]) for row in files)
        assert len(files) == int(window["files"]), (summary["slug"], window["window"], "files")
        assert eligible == int(window["eligible_lines"]), (summary["slug"], window["window"], "eligible")
        assert covered == int(window["covered_lines"]), (summary["slug"], window["window"], "covered")


def cleanup(slug: str) -> None:
    work = WORK / slug
    RAW.mkdir(parents=True, exist_ok=True)
    archive = RAW / f"{slug}.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        for name in ("summary.json", "coverage-results.csv", "build.log", "artifacts"):
            if (work / name).exists():
                tar.add(work / name, arcname=f"{slug}/{name}")
    shutil.rmtree(work, ignore_errors=True)
    shutil.rmtree(CLONES / slug, ignore_errors=True)
    subprocess.run(["docker", "rmi", "-f", f"tcc-c18-batch-{slug}:coverage"], capture_output=True)
    subprocess.run(["docker", "builder", "prune", "-af"], capture_output=True)
    print(f"archived to {archive} ({archive.stat().st_size / 1e6:.1f} MB) and cleaned up")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    result = save(sys.argv[1])
    print(f"saved {result['repo_id']}: {result['status']}")
    if "--cleanup" in sys.argv:
        cleanup(sys.argv[1])
