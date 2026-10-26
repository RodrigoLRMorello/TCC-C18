"""Measure the production lines of the approved repositories and write the batch order.

    measure-order.py

Reads the approved repositories of data/processed/repository-test-validation-results.csv, takes a
shallow clone (depth 1) of each one only to count the lines of production code at the tip of the
default branch, deletes the clone, and writes data/results/coverage/coverage-batch-order.csv with
the queue: smallest first, alternating Java and Python (the language with the smaller first
repository starts); when one language runs out the other continues.

Production code is counted with a simple rule, only to order the queue (the real roots of each
repository are chosen later, from its layout):
  Java    .java files under a src/main/java folder; if there is none, every .java file whose path
          has no test folder
  Python  .py files outside test, docs, examples, benchmark and tooling folders
"""
from __future__ import annotations

import csv
import shutil
import subprocess
import sys
from pathlib import Path

from batch_common import CLONES, DATA, REPO_ROOT

SOURCE = REPO_ROOT / "data" / "processed" / "repository-test-validation-results.csv"
SCRATCH = CLONES / "_measure"
SKIP_DIRS = {
    "test", "tests", "testing", "testdata", "doc", "docs", "example", "examples", "benchmark",
    "benchmarks", "script", "scripts", "tools", "tool", "build", "dist", "venv", ".github", "demo",
    "demos", "samples", "sample", "vendor", "third_party", "node_modules", "integration-tests",
}
SKIP_FILES = ("conftest.py", "setup.py", "noxfile.py", "tox.py")


def count_lines(path: Path) -> int:
    with path.open("rb") as handle:
        return sum(1 for _ in handle)


def is_python_production(relative: Path) -> bool:
    parts = [part.lower() for part in relative.parts]
    name = parts[-1]
    if any(part in SKIP_DIRS for part in parts[:-1]):
        return False
    if name in SKIP_FILES or name.startswith("test_") or name.endswith(("_test.py", "_tests.py")):
        return False
    return True


def production_lines(root: Path, language: str) -> int:
    files = [
        path for path in root.rglob("*.*")
        if ".git" not in path.relative_to(root).parts and path.is_file()
    ]
    if language == "Java":
        java = [path for path in files if path.suffix == ".java"]
        main = [path for path in java if "src/main/java" in path.relative_to(root).as_posix()]
        if not main:
            main = [
                path for path in java
                if not any("test" in part.lower() for part in path.relative_to(root).parts)
            ]
        return sum(count_lines(path) for path in main)
    return sum(
        count_lines(path) for path in files
        if path.suffix == ".py" and is_python_production(path.relative_to(root))
    )


def measure(row: dict[str, str]) -> int:
    slug = row["github_name_with_owner"].split("/")[-1].lower()
    target = SCRATCH / slug
    shutil.rmtree(target, ignore_errors=True)
    try:
        subprocess.run(
            ["git", "clone", "--depth", "1", "--quiet", f"https://github.com/{row['github_name_with_owner']}.git", str(target)],
            check=True, capture_output=True,
        )
        return production_lines(target, row["language"])
    finally:
        shutil.rmtree(target, ignore_errors=True)


def interleave(java: list[dict], python: list[dict]) -> list[dict]:
    first, second = (java, python) if java[0]["production_loc"] <= python[0]["production_loc"] else (python, java)
    queue = []
    for index in range(max(len(first), len(second))):
        for group in (first, second):
            if index < len(group):
                queue.append(group[index])
    return queue


def main() -> int:
    with SOURCE.open(encoding="utf-8") as handle:
        rows = [row for row in csv.DictReader(handle, delimiter=";") if row["tests_approved"] == "approved"]
    SCRATCH.mkdir(parents=True, exist_ok=True)
    measured = []
    for number, row in enumerate(rows, 1):
        repo_id = row["github_name_with_owner"]
        try:
            lines, error = measure(row), ""
        except Exception as problem:  # noqa: BLE001
            lines, error = 0, f"{type(problem).__name__}: {problem}"[:200]
        print(f"[{number}/{len(rows)}] {repo_id:<45} {lines:>9} lines {error}", flush=True)
        measured.append({
            "repo_id": repo_id,
            "slug": repo_id.split("/")[-1].lower(),
            "language": row["language"].lower(),
            "source": row["source"],
            "production_loc": lines,
            "test_case_count_screening": row["test_case_count"],
            "measure_error": error,
        })
    java = sorted((r for r in measured if r["language"] == "java"), key=lambda r: r["production_loc"])
    python = sorted((r for r in measured if r["language"] == "python"), key=lambda r: r["production_loc"])
    queue = interleave(java, python)
    DATA.mkdir(parents=True, exist_ok=True)
    columns = ["position", "repo_id", "slug", "language", "source", "production_loc",
               "test_case_count_screening", "measure_error"]
    with (DATA / "coverage-batch-order.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for position, item in enumerate(queue, 1):
            writer.writerow({"position": position, **item})
    shutil.rmtree(SCRATCH, ignore_errors=True)
    print(f"written {len(queue)} rows to {DATA / 'coverage-batch-order.csv'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
