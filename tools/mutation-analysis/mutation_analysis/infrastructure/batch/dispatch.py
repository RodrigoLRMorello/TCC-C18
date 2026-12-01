"""Dispatch both fixed queues concurrently and reconcile duplicate starts."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import shlex
import time
import uuid

from mutation_analysis.infrastructure.aws_s3 import AwsS3
from mutation_analysis.infrastructure.batch.common import BatchError, exclusive_lock, replace_json, utc_now
from mutation_analysis.infrastructure.batch.ec2 import Ec2, Remote, host_keys
from mutation_analysis.infrastructure.batch.plan import freeze
from mutation_analysis.infrastructure.batch.progress import control_uri, publish_once, remote_json
from mutation_analysis.reproducibility.manifest import read_json


def dispatch_worker(spec: dict, plan: dict, worker: dict, directory: Path, profile: str | None) -> dict:
    client = AwsS3(profile=profile, region=plan["region"], timeout_seconds=20)
    base = control_uri(plan, worker["id"])
    result = remote_json(client, base + "/result.json")
    status = remote_json(client, base + "/status.json")
    if result is not None or status is not None:
        existing = result if result is not None else status
        if existing.get("batch_id") != plan["batch_id"] or existing.get("worker_id") != worker["id"]:
            raise BatchError("existing worker record has a conflicting identity; inspect before dispatch")
        return {"worker_id": worker["id"], "state": "already-dispatched", "status": existing}
    binding = remote_json(client, base + "/binding.json")
    ec2 = Ec2(profile, plan["region"])
    instance = ec2.instance(worker, plan, binding)
    binding = {"batch_id": plan["batch_id"], "worker_id": worker["id"], "instance_id": instance["InstanceId"]}
    publish_once(client, base + "/binding.json", binding)
    hosts = host_keys(ec2, instance, directory, worker.get("known_hosts"))
    remote = Remote(worker, instance, hosts)
    root = f"/home/ubuntu/tcc-batches/{plan['batch_id']}"
    log = directory / f"{worker['id']}-dispatch.log"
    remote.shell(f"mkdir -p {shlex.quote(root)}", log)
    incoming = root + "/incoming-" + uuid.uuid4().hex + ".tar.gz"
    remote.copy(directory / "inputs.tar.gz", incoming, log)
    digest = read_json(directory / "snapshot.json")["sha256"]
    install = f"""set -eu
cd {shlex.quote(root)}
exec 9>dispatch.lock
flock -n 9
printf '%s  %s\\n' {shlex.quote(digest)} {shlex.quote(incoming)} | sha256sum --check --status
if test ! -d snapshot; then
  mkdir snapshot
  tar --no-same-owner -xpzf {shlex.quote(incoming)} -C snapshot
fi
rm -f {shlex.quote(incoming)}
bash snapshot/aws/bootstrap-batch.sh
"""
    remote.shell(install, log)
    # Reconnect after group installation so Docker is available without root.
    script = f"""set -eu
cd {shlex.quote(root)}
exec 9>/home/ubuntu/tcc-batches/host-dispatch.lock
flock -n 9
if tmux has-session -t tcc-mutation 2>/dev/null; then exit 0; fi
if test -f /opt/tcc-batches/{plan['batch_id']}/{worker['id']}/started.json; then exit 0; fi
docker info >/dev/null
tmux new-session -d -s tcc-mutation 'env -u AWS_PROFILE -u AWS_ACCESS_KEY_ID -u AWS_SECRET_ACCESS_KEY -u AWS_SESSION_TOKEN AWS_CONFIG_FILE=/dev/null AWS_SHARED_CREDENTIALS_FILE=/dev/null PYTHONDONTWRITEBYTECODE=1 PYTHONPATH={root}/snapshot/controller python3 -B -m mutation_analysis.infrastructure.batch.cli worker --snapshot {root}/snapshot --worker {worker['id']} >{root}/{worker['id']}.log 2>&1'
"""
    remote.shell(script, log)
    for _ in range(36):
        status = remote_json(client, base + "/status.json") or remote_json(client, base + "/result.json")
        if status is not None:
            if status.get("batch_id") != plan["batch_id"] or status.get("worker_id") != worker["id"]:
                raise BatchError("worker acknowledgement has a conflicting identity")
            if status.get("instance_id", instance["InstanceId"]) != instance["InstanceId"]:
                raise BatchError("worker acknowledgement belongs to a different instance")
            return {"worker_id": worker["id"], "instance_id": instance["InstanceId"], "state": "acknowledged"}
        time.sleep(5)
    raise BatchError("no worker heartbeat after dispatch; inspect SSH logs, never blindly restart the task")


def start(spec: dict, directory: Path, profile: str | None = None, *, anchors: Path | None = None) -> dict:
    directory.mkdir(parents=True, exist_ok=True)
    with exclusive_lock(directory / "dispatch.lock"):
        plan = freeze(spec, directory, anchors=anchors)
        client = AwsS3(profile=profile, region=plan["region"], timeout_seconds=20)
        publish_once(client, control_uri(plan) + "/batch-plan.json", plan)
        receipt = {"batch_id": plan["batch_id"], "started_at_utc": utc_now(), "workers": []}
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = {pool.submit(dispatch_worker, spec, plan, worker, directory, profile): worker for worker in spec["workers"]}
            for future in as_completed(futures):
                worker = futures[future]
                try:
                    result = future.result()
                except (OSError, ValueError, RuntimeError, KeyError) as error:
                    result = {"worker_id": worker["id"], "state": "dispatch-failed", "error": str(error)}
                receipt["workers"].append(result)
                receipt["workers"].sort(key=lambda item: item["worker_id"])
                replace_json(directory / "dispatch.json", receipt)
        return receipt
