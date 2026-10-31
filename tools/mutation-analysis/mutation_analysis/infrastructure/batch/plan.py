"""Freeze controller and build inputs without cloning targets on the operator PC."""

from __future__ import annotations

import hashlib
from pathlib import Path
import re
import tempfile

from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.infrastructure.aws_s3 import split_uri
from mutation_analysis.infrastructure.batch.common import BatchError, https_repository
from mutation_analysis.infrastructure.batch.anchors import read_selection
from mutation_analysis.reproducibility.archive import create_archive
from mutation_analysis.reproducibility.manifest import (
    file_digest, identifier, inventory, json_bytes, read_json, tree_sources,
)
from mutation_analysis.resources import PACKAGE_ROOT, checkout_root, controller_digest, controller_files


WORKERS = ("worker-1", "worker-2")
LAUNCH_FIELDS = {"ImageId", "InstanceType", "SubnetId", "SecurityGroupIds", "KeyName",
                 "IamInstanceProfile", "BlockDeviceMappings"}
_SKIP = {"__pycache__", ".pytest_cache", ".venv", "node_modules"}
_SECRETS = {".git", ".aws", ".env", "credentials", "id_rsa", "id_ed25519"}


def load_spec(path: Path, *, require_local_files: bool = True) -> dict[str, object]:
    data = read_json(path)
    required = {"schema_version", "batch_id", "region", "destination", "control_destination", "workers", "tasks"}
    if (set(data) - required - {"minimum_free_gib"} or required - set(data)
            or type(data["schema_version"]) is not int or data["schema_version"] != 1):
        raise BatchError("expected batch schema 1 with region, S3 destinations, two workers and tasks")
    identifier(data["batch_id"])
    if not isinstance(data["region"], str) or not re.fullmatch(r"[a-z]{2}-[a-z]+-\d", data["region"]):
        raise BatchError("invalid AWS region")
    for key in ("destination", "control_destination"):
        split_uri(data[key])
        data[key] = data[key].rstrip("/")
    left, right = data["destination"], data["control_destination"]
    if left == right or left.startswith(right + "/") or right.startswith(left + "/"):
        raise BatchError("package and operational S3 prefixes must be separate")
    if (not isinstance(data["workers"], list) or len(data["workers"]) != 2
            or [worker.get("id") for worker in data["workers"] if isinstance(worker, dict)] != list(WORKERS)):
        raise BatchError("workers must be worker-1 and worker-2, in that order")
    instance_ids = []
    for worker in data["workers"]:
        allowed = {"id", "instance_id", "launch", "ssh_key", "known_hosts"}
        if set(worker) - allowed or "ssh_key" not in worker or ("instance_id" in worker) == ("launch" in worker):
            raise BatchError("each worker needs ssh_key and exactly one instance_id or launch JSON path")
        for key in ("ssh_key", "known_hosts", "launch"):
            if key in worker:
                local = (path.resolve().parent / worker[key]).resolve()
                if require_local_files and not local.is_file():
                    raise BatchError(f"missing worker file: {key}")
                worker[key] = str(local)
        if "instance_id" in worker:
            if not re.fullmatch(r"i-[0-9a-f]{8,17}", worker["instance_id"]):
                raise BatchError("invalid EC2 instance ID")
            instance_ids.append(worker["instance_id"])
    if len(set(instance_ids)) != len(instance_ids):
        raise BatchError("the two workers cannot share an EC2 instance")
    minimum = data.get("minimum_free_gib", 5)
    if type(minimum) is not int or minimum < 1:
        raise BatchError("minimum_free_gib must be a positive integer")
    data["minimum_free_gib"] = minimum
    tasks = data["tasks"]
    if not isinstance(tasks, list) or not tasks:
        raise BatchError("tasks must be a nonempty ordered list")
    projects = set()
    for task in tasks:
        if not isinstance(task, dict) or set(task) != {"project_id", "attempt_id", "config", "repository_url"}:
            raise BatchError("task needs project_id, attempt_id, config and repository_url")
        for key in ("project_id", "attempt_id"):
            identifier(task[key])
        if task["project_id"] in projects:
            raise BatchError("each project appears only once per batch")
        projects.add(task["project_id"])
        https_repository(task["repository_url"])
        task["config"] = str((path.resolve().parent / task["config"]).resolve())
    return data


def _task_sources(task: dict, temporary: Path, selection: dict | None = None) -> tuple[dict, dict[str, Path]]:
    config_path = Path(task["config"])
    config = read_json(config_path)
    if config.get("project_id") != task["project_id"]:
        raise BatchError("task configuration must match project_id")
    if selection is not None:
        config["anchor_sha"] = selection["anchor_sha"]
    anchor = config.get("anchor_sha")
    if (config.get("language") not in {"java", "python"} or not isinstance(anchor, str)
            or not re.fullmatch(r"[0-9a-fA-F]{40}", anchor)):
        raise BatchError("task requires language, full anchor SHA")
    config["anchor_sha"] = anchor.lower()
    context = (config_path.parent / config["build_context"]).resolve()
    dockerfile = (config_path.parent / config["dockerfile"]).resolve()
    if not dockerfile.is_relative_to(context) or not dockerfile.is_file():
        raise BatchError("batch Dockerfile must be inside its build_context")
    prefix = f"tasks/{task['project_id']}"
    sources = {}
    for name, local in tree_sources(context).items():
        parts = Path(name).parts
        if set(parts) & _SKIP:
            continue
        if set(parts) & _SECRETS or any(part.endswith((".pem", ".key")) for part in parts):
            raise BatchError("secret or Git metadata in batch build context")
        sources[f"{prefix}/build-context/{name}"] = local
    reference = (config_path.parent / config["screening_reference"]).resolve()
    if not reference.is_file():
        raise BatchError("missing screening_reference")
    sources[f"{prefix}/inputs/screening.csv"] = reference
    config.update(repository_path="../repository", build_context="../build-context",
                  dockerfile="../build-context/" + dockerfile.relative_to(context).as_posix(),
                  screening_reference="screening.csv")
    generated = temporary / f"{task['project_id']}.json"
    generated.write_bytes(json_bytes(config))
    sources[f"{prefix}/inputs/config.json"] = generated
    resolved = {key: task[key] for key in ("project_id", "attempt_id", "repository_url")}
    resolved.update(anchor_sha=config["anchor_sha"], language=config["language"], config_sha256=file_digest(generated))
    return resolved, sources


def freeze(spec: dict, destination: Path, *, anchors: Path | None = None) -> dict:
    """Build a deterministic input archive; repeat requires byte-identical inputs."""
    destination.mkdir(parents=True, exist_ok=True)
    selection = read_selection(anchors) if anchors is not None else None
    selected = {item["project_id"]: item for item in selection["repositories"]} if selection else {}
    for task in spec["tasks"]:
        if selection is not None and (task["project_id"] not in selected
                or selected[task["project_id"]]["repository_url"] != task["repository_url"]):
            raise BatchError("task must match a repository in the common anchor selection")
    with tempfile.TemporaryDirectory(prefix=".batch-freeze-", dir=destination) as name:
        temporary = Path(name)
        sources = {"controller/mutation_analysis/" + path.relative_to(PACKAGE_ROOT).as_posix(): path
                   for path in controller_files()}
        for path in Path(__file__).parent.glob("*.sh"):
            sources["aws/" + path.name] = path
        if anchors is not None:
            preserved_selection = temporary / "anchor-selection.json"
            preserved_selection.write_bytes(json_bytes(selection))
            sources["anchor-selection.json"] = preserved_selection
        checkout = checkout_root()
        documentation = checkout / "docs/tracks/mutation" if checkout is not None else None
        if documentation is not None:
            for path in documentation.glob("*.md"):
                sources["documentation/" + path.name] = path
        tasks = []
        for index, task in enumerate(spec["tasks"]):
            resolved, task_sources = _task_sources(task, temporary, selected.get(task["project_id"]))
            if selection is not None:
                item = selected[task["project_id"]]
                resolved["anchor_selection"] = {"cutoff_utc": selection["cutoff_utc"],
                    **{key: item[key] for key in ("branch", "observed_head_sha", "anchor_committer_date_utc")}}
            resolved["worker_id"] = WORKERS[index % 2]
            tasks.append(resolved)
            sources.update(task_sources)
        # SSH keys and operator file paths never enter the public plan or archive.
        bindings = []
        for worker in spec["workers"]:
            if "instance_id" in worker:
                binding = {"id": worker["id"], "instance_id": worker["instance_id"]}
            else:
                launch = read_json(Path(worker["launch"]))
                if set(launch) != LAUNCH_FIELDS:
                    raise BatchError("launch JSON must explicitly supply AMI, type, subnet, security groups, key, profile and EBS mappings")
                binding = {"id": worker["id"], "launch": launch}
            bindings.append(binding)
        records = inventory(sources)
        plan = {"schema_version": 1, "batch_id": spec["batch_id"], "region": spec["region"],
                "destination": spec["destination"], "control_destination": spec["control_destination"],
                "minimum_free_gib": spec["minimum_free_gib"], "workers": bindings, "tasks": tasks,
                "controller_sha256": controller_digest(),
                "inputs_sha256": hashlib.sha256(json_bytes(records)).hexdigest()}
        if anchors is not None:
            plan["anchor_selection_sha256"] = file_digest(preserved_selection)
        plan_path = destination / "batch-plan.json"
        content = json_bytes(plan)
        if len(content) > 64 * 1024:
            raise BatchError("batch plan exceeds the 64 KiB operational document limit; split the batch")
        if plan_path.exists():
            if plan_path.read_bytes() != content:
                raise BatchError("batch inputs changed; use a new batch_id")
            descriptor = read_json(destination / "snapshot.json")
            if file_digest(destination / "inputs.tar.gz") != descriptor["sha256"]:
                raise BatchError("frozen input archive changed")
            return plan
        (temporary / "batch-plan.json").write_bytes(content)
        (temporary / "input-inventory.json").write_bytes(json_bytes(records))
        sources.update({"batch-plan.json": temporary / "batch-plan.json",
                        "input-inventory.json": temporary / "input-inventory.json"})
        archive = temporary / "inputs.tar.gz"
        archive_records = create_archive(archive, sources)
        descriptor = {"sha256": file_digest(archive), "size": archive.stat().st_size,
                      "plan_sha256": hashlib.sha256(content).hexdigest()}
        # Archive publication precedes the plan, which marks a complete local snapshot.
        archive.replace(destination / "inputs.tar.gz")
        (destination / "snapshot.json").write_bytes(json_bytes(descriptor))
        (destination / "archive-inventory.json").write_bytes(json_bytes({"records": archive_records}))
        plan_path.write_bytes(content)
        return plan
