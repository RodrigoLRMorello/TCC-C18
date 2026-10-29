"""Read two compact worker records and import confirmed attempts serially."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from mutation_analysis.infrastructure.aws_s3 import AwsS3
from mutation_analysis.infrastructure.batch.common import BatchError, exclusive_lock
from mutation_analysis.infrastructure.batch.plan import WORKERS
from mutation_analysis.infrastructure.batch.progress import control_uri, remote_json
from mutation_analysis.infrastructure.package_transport import import_s3_package


def remote_plan(spec: dict, client: AwsS3) -> dict:
    plan = remote_json(client, control_uri(spec) + "/batch-plan.json")
    if plan is None:
        raise BatchError("batch has not been published")
    for field in ("schema_version", "batch_id", "region", "destination", "control_destination"):
        if plan.get(field) != spec[field]:
            raise BatchError("remote batch plan differs from requested identity/location")
    expected = [(task["project_id"], task["attempt_id"], task["repository_url"], WORKERS[index % 2])
                for index, task in enumerate(spec["tasks"])]
    observed = [(task.get("project_id"), task.get("attempt_id"), task.get("repository_url"), task.get("worker_id"))
                for task in plan.get("tasks", [])]
    if observed != expected:
        raise BatchError("remote task assignment differs from requested batch")
    return plan


def status(spec: dict, profile: str | None = None) -> dict:
    client = AwsS3(profile=profile, region=spec["region"], timeout_seconds=20)
    plan = remote_plan(spec, client)
    workers = []
    counts = {"total": len(plan["tasks"]), "finished": 0, "accepted": 0, "archived": 0,
              "archive_pending": 0}
    for worker_id in WORKERS:
        uri = control_uri(plan, worker_id)
        document = remote_json(client, uri + "/result.json") or remote_json(client, uri + "/status.json")
        if document is None:
            workers.append({"worker_id": worker_id, "state": "no-signal"})
            continue
        if document.get("batch_id") != plan["batch_id"] or document.get("worker_id") != worker_id:
            raise BatchError("worker status identity mismatch")
        results = document.get("results", [])
        expected = {(task["project_id"], task["attempt_id"]) for task in plan["tasks"] if task["worker_id"] == worker_id}
        seen = set()
        for result in results:
            identity = (result.get("project_id"), result.get("attempt_id"))
            if identity not in expected or identity in seen:
                raise BatchError("duplicate or unassigned task in worker status")
            seen.add(identity)
            counts["finished"] += result.get("execution_state") in {"completed", "failed"}
            counts["accepted"] += result.get("scientific_acceptance") == "accepted"
            counts["archived"] += result.get("archive_state") == "verified"
            counts["archive_pending"] += result.get("archive_state") != "verified"
        document["stale"] = False
        if document.get("state") == "running":
            try:
                updated = datetime.fromisoformat(document["updated_at_utc"])
                document["stale"] = (datetime.now(timezone.utc) - updated).total_seconds() > 180
            except (KeyError, TypeError, ValueError) as error:
                raise BatchError("running worker has invalid heartbeat time") from error
        workers.append(document)
    return {"batch_id": plan["batch_id"], "workers": workers, "counts": counts}


def logs(spec: dict, worker_id: str, profile: str | None = None) -> str:
    client = AwsS3(profile=profile, region=spec["region"], timeout_seconds=20)
    plan = remote_plan(spec, client)
    uri = control_uri(plan, worker_id) + "/log-tail.txt"
    return client.read_small(uri).decode("utf-8", errors="replace") if client.exists(uri) else "No log tail published."


def fetch(spec: dict, destination: Path, profile: str | None = None) -> dict:
    client = AwsS3(profile=profile, region=spec["region"], timeout_seconds=20)
    plan = remote_plan(spec, client)
    imported, pending = [], []
    with exclusive_lock(destination.absolute().parent / f".{destination.name}-batch-import.lock"):
        for task in plan["tasks"]:
            uri = f"{plan['destination']}/{plan['batch_id']}/{task['project_id']}/{task['attempt_id']}/transfer.json"
            if client.exists(uri):
                path = import_s3_package(uri, destination, profile=profile, region=plan["region"])
                imported.append(str(path))
            else:
                pending.append({key: task[key] for key in ("project_id", "attempt_id")})
    return {"batch_id": plan["batch_id"], "imported": imported, "pending": pending}
