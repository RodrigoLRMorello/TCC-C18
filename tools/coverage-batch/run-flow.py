"""Run the coverage flow of one repository through the services of the pilot.

    run-flow.py <slug> [--keep-clone]

Reads profiles/<slug>/config.json, clones the repository (complete, never shallow), mines the five
temporal windows, renders the profile, builds the image (the only step with network), and runs
qualification, consolidation and the five conditions in containers (no network, read-only root).
It never raises for a problem of the repository: the stage and the reason go to summary.json and
the exit code is 0, so a batch can continue. Exit code 2 is reserved for an infrastructure problem
(no disk, no container runtime).

Outputs under ~/Repositories/pilot-repos/batch-work/<slug>/:
    summary.json            machine-readable result of the run (read by save-results.py)
    coverage-results.csv    the rows of the coverage-results contract, one per file and window
    artifacts/              the native artifacts of every attempt
"""
from __future__ import annotations

import csv
import hashlib
import json
import pickle
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ElementTree
from datetime import datetime, timezone
from pathlib import Path

from batch_common import (
    CLONES, TEMPORAL_ANALYSIS, WORK, WORKSPACE, config_path, discover_roots, disk_free_gb, load_config,
    render_profile, save_config, discover_python_roots,
)

sys.path.insert(0, str(TEMPORAL_ANALYSIS))

from temporal_analysis import coverage_py_adapter, jacoco_adapter  # noqa: E402
from temporal_analysis.artifacts import ArtifactsRoot  # noqa: E402
from temporal_analysis.coverage_results import (  # noqa: E402
    CoverageUnit, cross_check, derive_from_full, suite_summary,
)
from temporal_analysis.document_rules import load_checked_document  # noqa: E402
from temporal_analysis.git_history import GitRepository  # noqa: E402
from temporal_analysis.oci_executor import (  # noqa: E402
    DEFAULT_MEMORY_LIMIT, DockerCli, image_digest, is_available, memory_limit,
)
from temporal_analysis.pilot_flow import (  # noqa: E402
    Environment, consolidate_coverage, coverage_dataset_rows, qualify_coverage, run_condition,
)
from temporal_analysis.temporal_scopes import Roots, TemporalScopes, mine_unit  # noqa: E402

ADAPTERS = {"maven": jacoco_adapter, "gradle": jacoco_adapter, "python": coverage_py_adapter}
ORDER = ["full", "12", "9", "6", "3"]
MANIFEST_NAME = "manifest.locked.json"
MIN_FREE_GB = 10
MINING_CACHE = WORKSPACE / "batch-mining"


def log(message: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def mining_key(repository: GitRepository, *, unit_id: str, anchor_sha: str, language: str, roots: Roots) -> str:
    """Everything the five windows depend on: the history up to the anchor (fixed by its SHA), the
    roots, the version of Git and the code of the package that mines."""
    code = hashlib.sha256()
    for path in sorted((TEMPORAL_ANALYSIS / "temporal_analysis").rglob("*.py")):
        code.update(path.relative_to(TEMPORAL_ANALYSIS).as_posix().encode() + b"\0" + path.read_bytes())
    key = {
        "unit_id": unit_id, "anchor": anchor_sha, "language": language,
        "roots": [list(roots.production), list(roots.tests), list(roots.excluded)],
        "git": repository.version(), "code": code.hexdigest(),
    }
    return hashlib.sha256(json.dumps(key, sort_keys=True).encode("utf-8")).hexdigest()


def mine_once(repository: GitRepository, slug: str, **arguments) -> TemporalScopes:
    """mine_unit, kept between the runs of one repository on the same machine. A rerun after an
    adjustment of the environment would mine the same history again (2 h 22 min for spring-boot on
    AWS); the windows are reused only when the key is the same, so the result does not change."""
    key = mining_key(repository, **arguments)
    cache = MINING_CACHE / f"{slug}.pickle"
    try:
        with cache.open("rb") as handle:
            saved = pickle.load(handle)
    except (OSError, pickle.UnpicklingError, EOFError, AttributeError, ImportError):
        saved = None
    if isinstance(saved, dict) and saved.get("key") == key:
        log(f"{slug}: the windows come from the mining of an earlier run (same anchor, roots, Git and code)")
        return saved["scopes"]
    scopes = mine_unit(repository, **arguments)
    MINING_CACHE.mkdir(parents=True, exist_ok=True)
    partial = cache.with_suffix(".partial")
    with partial.open("wb") as handle:
        pickle.dump({"key": key, "scopes": scopes}, handle)
    partial.replace(cache)
    return scopes


def host_description() -> str | None:
    """The machine of the run when it is not the batch machine: aws/setup-host.sh writes host.txt."""
    path = WORKSPACE / "host.txt"
    if not path.exists():
        return None
    fields = dict(line.split(": ", 1) for line in path.read_text(encoding="utf-8").splitlines() if ": " in line)
    vcpus = fields.get("cpu", "?").split(" x ")[0]
    memory = int(fields.get("memory_kb", "0")) / 1024 / 1024
    return (f"{fields.get('instance_type', '?')} on AWS, {fields.get('availability_zone', '?')} "
            f"({vcpus} vCPU, {memory:.0f} GiB)")


def git(*arguments: str, cwd: Path | None = None) -> str:
    return subprocess.run(
        ["git", *arguments], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


def clone(config: dict, target: Path) -> None:
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--quiet", config["url"], str(target)], check=True)
    if git("rev-parse", "--is-shallow-repository", cwd=target) != "false":
        raise RuntimeError("the clone is shallow")


def export_tree(clone_dir: Path, anchor: str, target: Path) -> None:
    """Write the tree of the anchor into target, with every tracked file.

    git archive leaves out the paths marked export-ignore in .gitattributes, which a project uses to
    keep its release archives small: pandas marks its test data that way (*.csv, *.dta, *.html and
    others), and its tests would fail on the missing files. $GIT_DIR/info/attributes takes precedence
    over the attributes of the tree, so it switches export-ignore off for the copy; export-subst
    (the version file of matplotlib and pytest) is applied as before.
    """
    info = clone_dir / ".git" / "info"
    info.mkdir(parents=True, exist_ok=True)
    (info / "attributes").write_text("* -export-ignore\n", encoding="utf-8")
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    archive = subprocess.run(
        ["git", "-C", str(clone_dir), "archive", "--format=tar", anchor],
        check=True, capture_output=True,
    ).stdout
    subprocess.run(["tar", "-x", "-C", str(target)], input=archive, check=True)
    subprocess.run(["chmod", "-R", "a+rX", str(target)], check=True)


def junit_files(folder: Path) -> list[Path]:
    return sorted(path for path in folder.rglob("*.xml") if "junit" in path.parts)


def failing_tests(folder: Path) -> list[dict]:
    """Test cases that failed or errored in the JUnit reports below a folder."""
    found = []
    for path in junit_files(folder):
        try:
            root = ElementTree.parse(path).getroot()
        except ElementTree.ParseError:
            continue
        for case in root.iter("testcase"):
            if case.find("failure") is not None or case.find("error") is not None:
                found.append({"classname": case.get("classname", ""), "name": case.get("name", "")})
    return found


def suite_totals(folder: Path) -> tuple[int, int, int, int] | None:
    reports = [path.read_bytes() for path in junit_files(folder)]
    if not reports:
        return None
    summary = suite_summary(reports)
    return summary.tests, summary.skipped, summary.failures, summary.errors


def window_rows(runs, scopes, results_by_window) -> list[dict]:
    rows = []
    for window in ORDER:
        run = next((item for item in runs if item.window == window), None)
        if run is None:
            continue
        results = run.results
        eligible = sum(item.eligible_lines for item in results)
        covered = sum(item.covered_lines for item in results)
        branches = [item for item in results if item.eligible_branches]
        eligible_branches = sum(item.eligible_branches for item in branches)
        covered_branches = sum(item.covered_branches or 0 for item in branches)
        rows.append({
            "window": window,
            "files": len(results),
            "loc": sum(file.loc for file in scopes.windows[window].values()),
            "eligible_lines": eligible,
            "covered_lines": covered,
            "line_coverage_pct": round(100 * covered / eligible, 4) if eligible else None,
            "eligible_branches": eligible_branches,
            "covered_branches": covered_branches,
            "branch_coverage_pct": (
                round(100 * covered_branches / eligible_branches, 4) if eligible_branches else None
            ),
            "duration_seconds": run.attempt.result.get("execution_duration_seconds"),
            "cross_check": results_by_window.get(window, "n/a"),
            "condition_status": run.attempt.result.get("result_status"),
        })
    return rows


def main(slug: str) -> int:
    started = time.monotonic()
    config = load_config(config_path(slug))
    work = WORK / slug
    summary = {
        "repo_id": config["id"], "slug": slug, "language": config["language"],
        "build_system": config["build"],
        "tool": "coverage.py" if config["build"] == "python" else "jacoco",
        "status": "blocked", "stop_stage": None, "stop_reason": None,
        "started_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        # The memory bound of the containers (TCC_CONTAINER_MEMORY on a larger machine), checked here
        # so that an invalid value stops the run before the clone.
        "container_memory": memory_limit(), "container_memory_default": DEFAULT_MEMORY_LIMIT,
        "host": host_description(),
    }
    stage = "disk"
    try:
        if disk_free_gb() < MIN_FREE_GB:
            log(f"only {disk_free_gb():.1f} GB free")
            return 2
        docker = DockerCli()
        if not is_available(docker):
            log("no container runtime answers")
            return 2
        shutil.rmtree(work / "artifacts", ignore_errors=True)
        work.mkdir(parents=True, exist_ok=True)

        stage = "clone"
        log(f"{slug}: clone")
        clone_dir = CLONES / slug
        clone(config, clone_dir)
        if not config.get("anchor"):
            config["anchor"] = git("rev-parse", "HEAD", cwd=clone_dir)
            save_config(config)
        anchor = config["anchor"]
        summary["anchor_sha"] = anchor
        if config["roots"]["production"] == ["auto"]:
            discover = discover_python_roots if config["build"] == "python" else discover_roots
            production, tests = discover(clone_dir, anchor, config["roots"].get("exclude", []))
            if production:
                config["roots"]["production"], config["roots"]["tests"] = production, tests
                save_config(config)
            log(f"{slug}: {len(production)} production roots and {len(tests)} test roots discovered")

        stage = "mining"
        log(f"{slug}: mining the five windows at {anchor[:10]}")
        repository = GitRepository(clone_dir)
        # The evidence documents require sorted roots; a config written by hand may list them in any order.
        roots = Roots(
            production=tuple(sorted(config["roots"]["production"])),
            tests=tuple(sorted(config["roots"]["tests"])),
            excluded=tuple(sorted(config["roots"]["excluded"])),
        )
        unit_id = f"{config['language']}-general"
        scopes = mine_once(
            repository, slug, unit_id=unit_id, anchor_sha=anchor, language=config["language"], roots=roots
        )
        summary["anchor_date_utc"] = scopes.anchor_committer_date.isoformat()
        summary["first_parent_commits"] = scopes.first_parent_commits
        summary["window_files"] = {w: len(scopes.windows[w]) for w in ORDER}
        unit = CoverageUnit(
            unit_id=unit_id, language=config["language"], anchor_sha=scopes.anchor_sha, roots=roots,
            known_paths=frozenset(file.path for file in repository.tree_files(scopes.anchor_sha)),
            scopes=scopes,
        )

        stage = "build"
        if config.get("custom_profile"):
            profile_dir = (TEMPORAL_ANALYSIS / config["custom_profile"]).resolve()
        else:
            profile_dir = render_profile(config)
        dockerfile = next(profile_dir.glob("*.Dockerfile"), None) or profile_dir / "Dockerfile"
        tag = f"tcc-c18-batch-{slug}:coverage"
        log(f"{slug}: building the image {tag}")
        build = docker(
            ["build", "--provenance=false", "--file", str(dockerfile), "--tag", tag, str(profile_dir)],
            timeout=3600,
        )
        (work / "build.log").write_text(build.stdout + build.stderr, encoding="utf-8")
        if build.exit_code != 0:
            raise RuntimeError("image build failed: " + (build.stderr or build.stdout)[-600:])
        digest = image_digest(docker, tag)
        summary["image_digest"] = digest

        stage = "qualify"
        tree = work / "tree"
        export_tree(clone_dir, anchor, tree)
        environment = Environment(
            environment_id=f"{slug}-env", image_digest=digest, user="1000:1000", network="none",
            locale="C.UTF-8", timezone="UTC", repository=tree,
        )
        profile = load_checked_document(profile_dir / "tool-profile.json", "tool-profile")
        root = ArtifactsRoot(work / "artifacts")
        adapter = ADAPTERS[config["build"]].ADAPTER
        now = datetime.now(timezone.utc)
        log(f"{slug}: qualification (baseline and restricted probe)")
        qualification = qualify_coverage(
            docker, root, unit=unit, environment=environment, adapter=adapter, profile=profile,
            manifest_path=MANIFEST_NAME, now=now,
        )
        baseline_raw = qualification.baseline.folder / "raw"
        totals = suite_totals(baseline_raw)
        if totals:
            summary["tests_total"], summary["tests_skipped"] = totals[0], totals[1]
        summary["probe_target"] = qualification.probe_target

        stage = "consolidate"
        consolidation = consolidate_coverage(
            root, unit=unit, qualification=qualification, adapter=adapter, profile=profile,
            environment=environment,
        )

        stage = "run"
        runs = []
        for condition in consolidation.conditions:
            log(f"{slug}: condition {condition['condition_id']}")
            runs.append(run_condition(
                docker, root, condition=condition, unit=unit, environment=environment,
                adapter=adapter, qualification=qualification,
                mapping=consolidation.mappings[condition["condition_id"]],
                manifest_path=MANIFEST_NAME, now=now,
            ))

        stage = "cross-check"
        full = next(run for run in runs if run.window == "full")
        log(f"{slug}: the full result has {len(full.results)} files")
        checks = {}
        for run in runs:
            if run.window == "full":
                continue
            derived = derive_from_full(full.results, set(scopes.path_sets()[run.window]))
            differences = cross_check(derived, run.results)
            checks[run.window] = "ok" if not differences else "differences: " + "; ".join(differences[:3])
        rows = coverage_dataset_rows(runs)
        with (work / "coverage-results.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        summary["windows"] = window_rows(runs, scopes, checks)
        summary["status"] = "completed" if all(v == "ok" for v in checks.values()) else "failed"
        if summary["status"] == "failed":
            summary["stop_stage"], summary["stop_reason"] = "cross-check", "; ".join(
                f"{w}: {v}" for w, v in checks.items() if v != "ok"
            )
        stage = "done"
    except Exception as error:  # noqa: BLE001 - a repository problem is data, not a crash
        summary["stop_stage"] = stage
        summary["stop_reason"] = f"{type(error).__name__}: {str(error)[:700]}"
        log(f"{slug}: stopped at {stage}: {summary['stop_reason']}")
        folder = work / "artifacts"
        if folder.exists():
            try:
                failed = failing_tests(folder)
                if failed:
                    summary["failing_tests"] = failed
                totals = suite_totals(folder)
                if totals and "tests_total" not in summary:
                    summary["tests_total"], summary["tests_skipped"] = totals[0], totals[1]
            except Exception as problem:  # noqa: BLE001 - the summary must be written whatever the reports say
                summary["stop_reason"] += f" (reports unreadable: {type(problem).__name__})"
    summary["total_seconds"] = round(time.monotonic() - started, 1)
    summary["finished_at_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    (work / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    log(f"{slug}: {summary['status']} in {summary['total_seconds']} s")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
