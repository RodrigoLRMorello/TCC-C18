"""Thin command boundary for batch dispatch, observation and worker execution."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import time

from mutation_analysis.infrastructure.batch.common import BatchError
from mutation_analysis.infrastructure.batch.dispatch import start
from mutation_analysis.infrastructure.batch.monitor import fetch, logs, status
from mutation_analysis.infrastructure.batch.plan import WORKERS, load_spec
from mutation_analysis.infrastructure.batch.worker import run_worker
from mutation_analysis.infrastructure.batch.anchors import select_anchors


def add_parser(subparsers) -> None:
    parser = subparsers.add_parser("batch", help="Run two independent EC2 mutation queues")
    actions = parser.add_subparsers(dest="batch_command", required=True)
    select = actions.add_parser("select-anchors", help="Freeze default-branch commits at one common cutoff")
    select.add_argument("--spec", type=Path, required=True)
    select.add_argument("--destination", type=Path, required=True)
    select.add_argument("--cutoff", help="ISO datetime with timezone; defaults to this selection's start time")
    for command in ("start", "status", "logs", "fetch"):
        action = actions.add_parser(command)
        action.add_argument("--spec", type=Path, required=True)
        action.add_argument("--profile")
        if command == "start":
            action.add_argument("--control", type=Path)
            action.add_argument("--anchors", type=Path, required=True, help="Preserved common-cutoff selection JSON")
        elif command == "status":
            action.add_argument("--watch", action="store_true")
            action.add_argument("--json", action="store_true")
        elif command == "logs":
            action.add_argument("--worker", choices=WORKERS, required=True)
        else:
            action.add_argument("--destination", type=Path, required=True)


def render(document: dict) -> str:
    lines = [f"Batch: {document['batch_id']}"]
    for worker in document["workers"]:
        task = worker.get("current_task") or {}
        launcher = worker.get("launcher_status") or {}
        stage = launcher.get("stage") or worker.get("stage", "-")
        timing = ""
        if worker.get("started_at_utc"):
            start_time = datetime.fromisoformat(worker["started_at_utc"])
            end_time = datetime.fromisoformat(worker["completed_at_utc"]) if worker.get("completed_at_utc") else datetime.now(timezone.utc)
            timing = f" | elapsed {int((end_time - start_time).total_seconds())}s"
        if "disk_free_bytes" in worker:
            timing += f" | free {worker['disk_free_bytes'] / 1024 ** 3:.1f} GiB"
        updated = worker.get("updated_at_utc") or worker.get("completed_at_utc", "-")
        lines.append(f"{worker['worker_id']}: {worker['state']} | {worker.get('instance_id', '-')}"
                     f" | {task.get('project_id', '-')} | {stage}{timing} | updated {updated}"
                     + (" | STALE SIGNAL" if worker.get("stale") else "")
                     + (f" | {worker['error']}" if worker.get("error") else ""))
    counts = document["counts"]
    lines.append(f"Finished: {counts['finished']}/{counts['total']} | accepted: {counts['accepted']}"
                 f" | archived: {counts['archived']} | archive pending: {counts['archive_pending']}")
    return "\n".join(lines)


def _execute(args: argparse.Namespace) -> int:
    spec = load_spec(args.spec, require_local_files=args.batch_command == "start")
    if args.batch_command == "select-anchors":
        print(json.dumps(select_anchors(spec, args.destination, args.cutoff), indent=2))
        return 0
    if args.batch_command == "start":
        directory = args.control or Path("qualification-artifacts/mutation-batches") / spec["batch_id"]
        result = start(spec, directory, args.profile, anchors=args.anchors)
        print(json.dumps(result, indent=2))
        return int(any(worker["state"] == "dispatch-failed" for worker in result["workers"]))
    if args.batch_command == "logs":
        print(logs(spec, args.worker, args.profile))
        return 0
    if args.batch_command == "fetch":
        print(json.dumps(fetch(spec, args.destination, args.profile), indent=2))
        return 0
    try:
        while True:
            document = status(spec, args.profile)
            print(json.dumps(document, indent=2) if args.json else render(document), flush=True)
            if not args.watch or all(worker["state"] in {"finished", "paused"} for worker in document["workers"]):
                return 0
            time.sleep(60)
    except KeyboardInterrupt:
        return 0  # Observation only: stopping watch never signals the workers.


def execute(args: argparse.Namespace) -> int:
    try:
        return _execute(args)
    except (KeyError, TypeError, AttributeError) as error:
        raise BatchError("malformed batch input or operational record; inspect the batch specification") from error


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("worker",))
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--worker", choices=WORKERS, required=True)
    args = parser.parse_args()
    try:
        return run_worker(args.snapshot.resolve(), args.worker)
    except (OSError, ValueError, RuntimeError) as error:
        print(f"Batch worker blocked: {error}", flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
