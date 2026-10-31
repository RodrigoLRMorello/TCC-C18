"""Sequential per-VM runner; reuse native gates and never resume an official run."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import platform
import re
import shutil
import time

from mutation_analysis.configuration.config import load_config
from mutation_analysis.evidence.artifacts import write_json_once
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.infrastructure.aws_s3 import AwsS3
from mutation_analysis.infrastructure.batch.common import BatchError, exclusive_lock, run, utc_now
from mutation_analysis.infrastructure.batch.plan import WORKERS
from mutation_analysis.infrastructure.batch.progress import Progress, control_uri, publish_once, remote_json
from mutation_analysis.infrastructure.environment import read_environment
from mutation_analysis.infrastructure.launcher import execute_phase
from mutation_analysis.infrastructure.package_transport import upload_package
from mutation_analysis.reproducibility.archive import verify_package
from mutation_analysis.reproducibility.manifest import (
    PackageError, file_digest, inventory, json_bytes, read_json,
)
from mutation_analysis.reproducibility.package import create_package
from mutation_analysis.resources import controller_digest


WORK_ROOT = Path("/opt/tcc-mutation")
PACKAGE_ROOT = Path("/opt/tcc-packages")
STATE_ROOT = Path("/opt/tcc-batches")


def verify_snapshot(snapshot: Path, plan: dict) -> None:
    records = json.loads((snapshot / "input-inventory.json").read_bytes())
    if hashlib.sha256(json_bytes(records)).hexdigest() != plan["inputs_sha256"]:
        raise BatchError("input inventory differs from frozen plan")
    sources = {record["path"]: contained_path(snapshot, record["path"]) for record in records}
    if inventory(sources) != records or controller_digest() != plan["controller_sha256"]:
        raise BatchError("snapshot/controller differs from frozen inputs")


def _result(task: dict) -> dict:
    return {key: task[key] for key in ("project_id", "attempt_id")} | {
        "execution_state": "running", "scientific_acceptance": "not-evaluated",
        "archive_state": "pending", "transfer_uri": None, "error": None,
    }


def cleanup_attempt(workspace: Path, package: Path, work_root: Path, package_root: Path) -> None:
    """Only exact canonical task directories; never shared Docker data or S3."""
    for target, root in ((workspace, work_root), (package, package_root)):
        if target.is_symlink() or target.resolve() != target.absolute() or not target.is_relative_to(root.resolve()):
            raise BatchError("cleanup target is not an owned canonical attempt directory")
        if len(target.relative_to(root).parts) != 3:
            raise BatchError("cleanup requires exactly batch/project/attempt below its root")
    shutil.rmtree(workspace)
    shutil.rmtree(package)


def remove_owned_image(image: str, previous_images: set[str]) -> str:
    """Only remove a new untagged tool image, without force or global pruning."""
    if image in previous_images:
        return "retained-preexisting"
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
        raise BatchError("invalid owned image ID")
    inspection = json.loads(run(["docker", "image", "inspect", image]))[0]
    if inspection.get("RepoTags"):
        return "retained-tagged"
    run(["docker", "image", "rm", image])
    return "removed"


def execute_task(plan: dict, task: dict, snapshot: Path, state: Path, progress: Progress,
                 *, work_root: Path = WORK_ROOT, package_root: Path = PACKAGE_ROOT) -> dict:
    identity = f"{plan['batch_id']}/{task['project_id']}/{task['attempt_id']}"
    workspace = contained_path(work_root, identity)
    package = contained_path(package_root, identity)
    attempt_state = contained_path(state, f"attempts/{task['project_id']}/{task['attempt_id']}")
    attempt_state.mkdir(parents=True, exist_ok=False)
    outcome = _result(task)
    log = attempt_state / "inputs.log"
    controls = []
    interrupted = False
    previous_images = set()
    created_workspace = False
    progress.update(current_task={key: task[key] for key in ("project_id", "attempt_id")}, stage="inputs", log=log)
    try:
        workspace.mkdir(parents=True, exist_ok=False)
        created_workspace = True
        previous_images = set(run(["docker", "image", "ls", "--quiet", "--no-trunc"]).decode().split())
        source = snapshot / "tasks" / task["project_id"]
        shutil.copytree(source / "inputs", workspace / "inputs")
        shutil.copytree(source / "build-context", workspace / "build-context")
        config_path = workspace / "inputs/config.json"
        if file_digest(config_path) != task["config_sha256"]:
            raise BatchError("task configuration differs from frozen snapshot")
        dispatch = workspace / "dispatch-control"
        dispatch.mkdir()
        write_json_once(dispatch, "status.json", {"state": "completed", "stage": "dispatch"})
        write_json_once(dispatch, "batch-plan.json", plan)
        write_json_once(dispatch, "task.json", task)
        if (snapshot / "anchor-selection.json").is_file():
            shutil.copyfile(snapshot / "anchor-selection.json", dispatch / "anchor-selection.json")
        if (snapshot / "documentation").is_dir():
            shutil.copytree(snapshot / "documentation", dispatch / "documentation")
        if (snapshot / "aws").is_dir():
            shutil.copytree(snapshot / "aws", dispatch / "aws")
        controls.append(dispatch)
        run(["git", "-c", "core.autocrlf=false", "clone", "--", task["repository_url"],
             str(workspace / "repository")], log=log, timeout=3600)
        run(["git", "-C", str(workspace / "repository"), "checkout", "--detach", task["anchor_sha"]], log=log)
        load_config(config_path)
        for phase in ("prepare", "collect"):
            control = workspace / f"{phase}-control"
            progress.update(stage=phase, launcher=control)
            code = execute_phase(phase, config_path, workspace / "output", control)
            controls.append(control)
            if code:
                interrupted = code == 130
                raise BatchError(f"{phase} failed (exit {code}); native controls preserved")
        outcome["execution_state"] = "completed"
    except (OSError, ValueError, RuntimeError) as error:
        # The task boundary preserves failure evidence; it never authorizes a retry.
        outcome.update(execution_state="failed", error=str(error))
    if interrupted or not created_workspace:
        outcome["archive_state"] = "failed"
        return outcome  # do not capture potentially active descendants after interruption
    progress.update(stage="package", log=log)
    config_path = workspace / "inputs/config.json"
    try:
        kind = "official" if outcome["execution_state"] == "completed" else "diagnostic"
        try:
            create_package(config_path, workspace / "output", workspace, package,
                           batch_id=plan["batch_id"], attempt_id=task["attempt_id"], kind=kind,
                           controls=tuple(controls))
        except PackageError as error:
            if kind != "official" or package.exists():
                raise
            kind = "diagnostic"
            outcome["error"] = f"official packaging blocked: {error}"
            create_package(config_path, workspace / "output", workspace, package,
                           batch_id=plan["batch_id"], attempt_id=task["attempt_id"], kind=kind,
                           controls=tuple(controls))
        verify_package(package)
        outcome["scientific_acceptance"] = read_json(package / "decision.json")["scientific_acceptance"]
        progress.update(stage="upload", log=log)
        for attempt in range(4):
            try:
                uri = upload_package(package, plan["destination"], attempt_state / "s3.json", region=plan["region"])
                break
            except (OSError, PackageError):
                if attempt == 3:
                    raise
                time.sleep((5, 15, 45)[attempt])
        receipt = read_json(attempt_state / "s3.json")
        if receipt["manifest_sha256"] != file_digest(package / "manifest.json") or receipt["state"] != "verified":
            raise BatchError("transport confirmation differs from sealed package")
        outcome.update(archive_state="verified", transfer_uri=uri, manifest_sha256=receipt["manifest_sha256"],
                       package_kind=kind, cleanup_state="pending")
        # Durable local and remote outcome precedes deletion of the only local workspace.
        write_json_once(attempt_state, "result.json", outcome)
        publish_once(progress.client, progress.uri + f"/attempts/{task['project_id']}/{task['attempt_id']}/result.json", outcome)
        # A diagnostic without an image may be valid transport but incomplete reproduction.
        complete_capture = read_json(package / "manifest.json")["environment"]["image"] is not None
        if complete_capture:
            image = read_json(package / "manifest.json")["environment"]["image"]["id"]
            outcome["image_cleanup"] = remove_owned_image(image, previous_images)
            cleanup_attempt(workspace, package, work_root, package_root)
            outcome["cleanup_state"] = "completed"
        else:
            outcome["cleanup_state"] = "retained-incomplete-capture"
        write_json_once(attempt_state, "cleanup.json", {"state": outcome["cleanup_state"]})
    except (OSError, ValueError, RuntimeError) as error:
        outcome.update(error=str(error))
        if outcome["archive_state"] != "verified":
            outcome["archive_state"] = "failed"
        else:
            outcome["cleanup_state"] = "failed"
    return outcome


def run_worker(snapshot: Path, worker_id: str) -> int:
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise BatchError("batch worker requires Linux x86-64")
    if worker_id not in WORKERS:
        raise BatchError("unknown worker")
    plan = read_json(snapshot / "batch-plan.json")
    verify_snapshot(snapshot, plan)
    state = contained_path(STATE_ROOT, f"{plan['batch_id']}/{worker_id}")
    state.mkdir(parents=True, exist_ok=True)
    client = AwsS3(region=plan["region"], timeout_seconds=20)
    with exclusive_lock(STATE_ROOT / "host.lock"), exclusive_lock(state / "worker.lock"):
        if (state / "started.json").exists():
            raise BatchError("worker already started; preserve it and use a new batch for unstarted tasks")
        environment = read_environment()
        instance_id = environment["aws"]["instanceId"]
        if remote_json(client, control_uri(plan) + "/batch-plan.json") != plan:
            raise BatchError("local batch plan differs from the confirmed remote snapshot")
        binding = remote_json(client, control_uri(plan, worker_id) + "/binding.json")
        if binding is None or binding.get("instance_id") != instance_id:
            raise BatchError("worker does not match its frozen EC2 binding")
        # Verify data-prefix access before spending time on mutation. Progress failure
        # during an active measurement remains best effort and never cancels it.
        probe = f"{plan['destination']}/{plan['batch_id']}/worker-probes/{worker_id}.json"
        client.exists(probe)
        publish_once(client, probe, {"kind": "worker-access-check", "batch_id": plan["batch_id"],
                                   "worker_id": worker_id, "instance_id": instance_id,
                                   "controller_sha256": plan["controller_sha256"]})
        write_json_once(state, "started.json", {"at_utc": utc_now(), "instance_id": instance_id})
        progress = Progress(plan, worker_id, state, client)
        progress.update(instance_id=instance_id, total_tasks=sum(
            task["worker_id"] == worker_id for task in plan["tasks"]))
        progress.thread.start()
        results, reason = [], None
        try:
            for task in plan["tasks"]:
                if task["worker_id"] != worker_id:
                    continue
                if shutil.disk_usage(WORK_ROOT).free < plan["minimum_free_gib"] * 1024 ** 3:
                    raise BatchError("insufficient free disk space before next task; queue paused")
                result = execute_task(plan, task, snapshot, state, progress)
                results.append(result)
                progress.update(results=list(results), current_task=None, stage="inputs")
                if result["archive_state"] != "verified" or result.get("cleanup_state") == "failed":
                    raise BatchError("attempt requires archive/cleanup recovery; queue paused")
        except (Exception, KeyboardInterrupt) as error:
            # Final process boundary: unexpected defects must pause, never report success.
            reason = str(error) or "worker interrupted; do not resume official evidence"
        finally:
            terminal = {"schema_version": 1, "batch_id": plan["batch_id"], "worker_id": worker_id,
                        "state": "paused" if reason else "finished", "results": results,
                        "error": reason, "completed_at_utc": utc_now(), "instance_id": instance_id,
                        "started_at_utc": progress.state["started_at_utc"],
                        "disk_free_bytes": shutil.disk_usage(state).free}
            write_json_once(state, "result.json", terminal)
            progress.update(**terminal, current_task=None, stage="finished")
            progress.close()
            try:
                publish_once(client, control_uri(plan, worker_id) + "/result.json", terminal)
            except (OSError, PackageError) as error:
                write_json_once(state, "final-upload-error.json", {"error": str(error)})
            # Host behavior is verified as stop by the dispatcher before work starts.
            run(["sudo", "-n", "/usr/sbin/shutdown", "-h", "now"], timeout=30)
        return 1 if reason else 0
