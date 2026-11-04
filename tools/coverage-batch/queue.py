"""Run the batch queue in order, one repository at a time, with the automatic rules of the plan.

    queue.py

For each repository of data/results/coverage/coverage-batch-order.csv that has no row in
coverage-batch-repositories.csv yet: create its default configuration if missing, run the flow, and
when the baseline fails on tests that fail in the isolated environment, deselect them and run again
(at most two deselect rounds). Then save the result, update the document and commit. Stops only when
the disk is low. Anything else (build, mining, cross-check) is recorded as it is.
"""
from __future__ import annotations

import csv
import json
import shutil
import subprocess
import sys
from datetime import datetime

from batch_common import DATA, PROFILES, WORK, disk_free_gb

GRADLE = {"spring-projects/spring-security", "spring-projects/spring-boot", "spring-projects/spring-framework",
          "spring-projects/spring-session", "mockito/mockito", "junit-team/junit-framework"}
OTHER = {"google/closure-compiler"}
JAVA_EXCLUDES = ["integration", "samples", "sample", "example", "benchmark", "jmh", "docs", "buildSrc",
                 "android", "graalvm"]
MAX_DESELECT_ROUNDS = 2
MIN_FREE_GB = 10


def log(message: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def done_repositories() -> set[str]:
    path = DATA / "coverage-batch-repositories.csv"
    if not path.exists():
        return set()
    with path.open(newline="", encoding="utf-8") as handle:
        return {row["repo_id"] for row in csv.DictReader(handle)}


def ensure_config(repo_id: str, language: str) -> str:
    slug = repo_id.split("/")[-1].lower()
    if language == "python":
        build = "python"
    elif repo_id in GRADLE:
        build = "gradle"
    else:
        build = "maven"
    path = PROFILES / slug / "config.json"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        exclude = JAVA_EXCLUDES if build != "python" else ["benchmark"]
        config = {
            "id": repo_id, "build": build,
            "roots": {"production": ["auto"], "tests": ["auto"], "exclude": exclude, "excluded": []},
            "params": {}, "notes": "Default configuration of the queue: discovered roots, default exclusions.",
        }
        if repo_id in OTHER:
            config["notes"] += " Build system not identified by the listing; treated as Maven and may block."
        path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    return slug


def remove_stale_containers() -> None:
    """Containers of earlier interrupted runs keep the names the next run needs; remove them."""
    listing = subprocess.run(["sg", "docker", "-c", "docker ps -a --format '{{.Names}}'"],
                             capture_output=True, text=True).stdout.split()
    for name in listing:
        if name.startswith("tcc-c18-"):
            subprocess.run(["sg", "docker", "-c", f"docker rm -f {name}"], capture_output=True)


def run_flow(slug: str) -> None:
    remove_stale_containers()
    subprocess.run(["sg", "docker", "-c", f"../../../temporal-analysis-venv/bin/python run-flow.py {slug}"],
                   check=False)


def summary(slug: str) -> dict | None:
    path = WORK / slug / "summary.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def main() -> int:
    with (DATA / "coverage-batch-order.csv").open(newline="", encoding="utf-8") as handle:
        order = list(csv.DictReader(handle))
    # "queue.py repo1 repo2 ..." reruns exactly those repositories, in the order given, even if saved.
    only = sys.argv[1:]
    if only:
        by_id = {item["repo_id"]: item for item in order}
        order = [by_id[repo] for repo in only]
    finished = set() if only else done_repositories()
    for item in order:
        repo_id = item["repo_id"]
        if repo_id in finished:
            continue
        if disk_free_gb() < MIN_FREE_GB:
            log(f"only {disk_free_gb():.1f} GB free: stopping the queue")
            return 2
        slug = ensure_config(repo_id, item["language"])
        log(f"{item['position']}. {repo_id}")
        shutil.rmtree(WORK / slug, ignore_errors=True)
        run_flow(slug)
        rounds = 0
        while True:
            data = summary(slug)
            if data is None:
                log(f"{slug}: no summary written (infrastructure problem): stopping the queue")
                return 2
            failing = data.get("failing_tests", [])
            if (data.get("stop_stage") != "qualify" or not failing or rounds >= MAX_DESELECT_ROUNDS
                    or "failed-tool" not in (data.get("stop_reason") or "")):
                break
            rounds += 1
            log(f"{slug}: deselecting {len(failing)} failing tests (round {rounds})")
            # deselect.py refuses entries it cannot map to a test (for example a module that failed
            # to collect, with no test id): such a repository is recorded as blocked, not retried.
            if subprocess.run(["python3", "deselect.py", slug]).returncode != 0:
                log(f"{slug}: failing entries cannot be deselected: recorded as blocked")
                break
            shutil.rmtree(WORK / slug, ignore_errors=True)
            run_flow(slug)
        data = summary(slug)
        if data is None:
            log(f"{slug}: no summary written (infrastructure problem): stopping the queue")
            return 2
        log(f"{slug}: {data['status']} at {data.get('stop_stage') or 'end'}")
        subprocess.run(["./finish-repo.sh", slug], check=True)
    log("QUEUE DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
