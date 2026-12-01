"""One writer per worker; mutable heartbeat never enters a sealed package."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import shutil
import threading

from mutation_analysis.infrastructure.aws_s3 import AwsS3
from mutation_analysis.infrastructure.batch.common import BatchError, replace_bytes, replace_json, utc_now
from mutation_analysis.reproducibility.manifest import PackageError, json_bytes, read_json


def control_uri(plan: dict, worker_id: str | None = None) -> str:
    base = f"{plan['control_destination']}/{plan['batch_id']}"
    return base if worker_id is None else f"{base}/workers/{worker_id}"


def publish_once(client: AwsS3, uri: str, document: dict) -> None:
    content = json_bytes(document)
    if len(content) > 64 * 1024:
        raise BatchError("operational record exceeds 64 KiB; use smaller batches")
    client.publish_receipt(content, uri)
    if client.read_small(uri) != content:
        raise BatchError("immutable batch record conflicts with its existing identity")


def remote_json(client: AwsS3, uri: str) -> dict | None:
    if not client.exists(uri):
        return None
    try:
        document = json.loads(client.read_small(uri))
    except (ValueError, UnicodeError) as error:
        raise BatchError("invalid operational JSON in S3") from error
    if not isinstance(document, dict):
        raise BatchError("expected operational JSON object")
    return document


class Progress:
    def __init__(self, plan: dict, worker_id: str, directory: Path, client: AwsS3):
        self.directory = directory
        self.client = client
        self.uri = control_uri(plan, worker_id)
        self.state = {"schema_version": 1, "batch_id": plan["batch_id"], "worker_id": worker_id,
                      "state": "running", "stage": "inputs", "started_at_utc": utc_now(),
                      "current_task": None, "results": [], "launcher_status": None}
        self.log: Path | None = None
        self.launcher: Path | None = None
        self.lock = threading.Lock()
        self.wakeup = threading.Event()
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._loop, name="batch-heartbeat", daemon=True)

    def update(self, *, log: Path | None = None, launcher: Path | None = None, **values) -> None:
        with self.lock:
            self.state.update(values)
            self.log, self.launcher = log, launcher
        self.wakeup.set()

    def publish(self) -> None:
        with self.lock:
            state = deepcopy(self.state)
            log, launcher = self.log, self.launcher
        state.update(updated_at_utc=utc_now(), disk_free_bytes=shutil.disk_usage(self.directory).free)
        if launcher is not None and (launcher / "status.json").is_file():
            try:
                stage = read_json(launcher / "status.json")
                state["launcher_status"] = {key: stage.get(key) for key in ("phase", "stage", "state")}
                if log is None and isinstance(stage.get("stage"), str):
                    log = launcher / f"{stage['stage']}.log"
            except (OSError, PackageError):
                state["launcher_status"] = None
        content = json_bytes(state)
        if len(content) > 64 * 1024:
            raise BatchError("worker projection exceeds 64 KiB")
        replace_bytes(self.directory / "status.json", content)
        tail = b""
        if log is not None and log.is_file():
            with log.open("rb") as stream:
                stream.seek(max(0, log.stat().st_size - 64 * 1024))
                tail = stream.read(64 * 1024)
        replace_bytes(self.directory / "log-tail.txt", tail)
        self.client.upload(self.directory / "log-tail.txt", self.uri + "/log-tail.txt")
        self.client.upload(self.directory / "status.json", self.uri + "/status.json")

    def best_effort_publish(self) -> None:
        try:
            self.publish()
        except (OSError, PackageError) as error:
            replace_json(self.directory / "progress-error.json", {"error": str(error), "at_utc": utc_now()})

    def _loop(self) -> None:
        while not self.stop.is_set():
            self.wakeup.clear()
            self.best_effort_publish()
            self.wakeup.wait(60)

    def close(self) -> None:
        self.stop.set()
        self.wakeup.set()
        self.thread.join()
        self.best_effort_publish()
