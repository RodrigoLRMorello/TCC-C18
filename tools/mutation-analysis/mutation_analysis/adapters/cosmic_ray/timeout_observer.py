"""Observe native 8.7.0 subprocess timeouts without replacing test execution."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path


TIMEOUT_CONTRACT = "cosmic-ray-8.7.0-timeout-v1"


class TimeoutEvidenceError(ValueError):
    """Structured timeout evidence is absent or disagrees with native results."""


def observer_digest() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def install_timeout_observer(source_path: str, test_command: str, timeout: int) -> None:
    """Instrument only this local worker process; retain native return values and cleanup."""
    import os
    import subprocess

    import cosmic_ray.mutating
    import cosmic_ray.testing
    from cosmic_ray.distribution.local import LocalDistributor

    if cosmic_ray.mutating.run_tests is not cosmic_ray.testing.run_tests:
        raise TimeoutEvidenceError("native run_tests binding differs from the observed 8.7.0 API")
    native_call = LocalDistributor.__call__
    native_tests = cosmic_ray.testing.run_tests
    native_popen = subprocess.Popen
    active = [None]
    events = Path("/output/raw/test-events.jsonl").open("x", encoding="utf-8")

    def publish(data):
        events.write(json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")
        events.flush()
        os.fsync(events.fileno())

    publish({"contract": TIMEOUT_CONTRACT, "tool_version": "8.7.0",
             "observer_sha256": observer_digest(), "source_path": source_path,
             "test_command": test_command, "timeout_seconds": timeout})

    def observed_tests(command, limit):
        event = active[0]
        if event is None or command != test_command or limit != timeout:
            raise TimeoutEvidenceError("test execution differs from the frozen observer request")
        event["test_calls"] += 1

        def observed_popen(*args, **kwargs):
            process = native_popen(*args, **kwargs)
            event["process_count"] += 1
            communicate = process.communicate

            def observed_communicate(*arguments, **options):
                try:
                    output = communicate(*arguments, **options)
                except subprocess.TimeoutExpired:
                    event["timed_out"] = True
                    raise
                else:
                    event["return_code"] = process.returncode
                    return output

            process.communicate = observed_communicate
            return process

        # Native run_tests still launches, kills and reaps its own process group.
        subprocess.Popen = observed_popen
        try:
            return native_tests(command, limit)
        finally:
            subprocess.Popen = native_popen

    def observed_call(self, pending_work, command, limit, distributor_config, on_task_complete):
        def pending():
            for work in pending_work:
                if active[0] is not None or len(work.mutations) != 1:
                    raise TimeoutEvidenceError("observer requires one sequential mutation per job")
                mutation = work.mutations[0]
                active[0] = {
                    "job_id": work.job_id,
                    "mutation": {
                        "module_path": mutation.module_path.as_posix(),
                        "operator_name": mutation.operator_name, "operator_args": mutation.operator_args,
                        "occurrence": mutation.occurrence, "start_pos": list(mutation.start_pos),
                        "end_pos": list(mutation.end_pos), "definition_name": mutation.definition_name,
                    },
                    "timed_out": False, "return_code": None, "test_calls": 0, "process_count": 0,
                }
                yield work
                if active[0] is not None:
                    raise TimeoutEvidenceError("native job lacks its completion callback")

        def complete(job_id, result):
            event = active[0]
            if event is None or event["job_id"] != job_id:
                raise TimeoutEvidenceError("native completion callback differs from the active job")
            event.update(worker_outcome=result.worker_outcome.value,
                         test_outcome=None if result.test_outcome is None else result.test_outcome.value)
            on_task_complete(job_id, result)
            publish(event)
            active[0] = None

        try:
            return native_call(self, pending(), command, limit, distributor_config, complete)
        finally:
            events.close()

    cosmic_ray.mutating.run_tests = observed_tests
    LocalDistributor.__call__ = observed_call


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    data = {}
    for name, value in pairs:
        if name in data:
            raise TimeoutEvidenceError(f"duplicate timeout JSON field: {name}")
        data[name] = value
    return data


def read_timeout_evidence(
    path: Path, jobs: Mapping[str, tuple[dict[str, object], dict[str, object] | None]],
    source_path: str, *, timeout: int | None = None, test_command: str | None = None,
) -> dict[str, str]:
    """Require exactly one observed process/result per job, including zero-job sessions."""
    try:
        if path.is_symlink() or not path.is_file():
            raise TimeoutEvidenceError("structured timeout evidence is missing; fresh adapter execution is required")
        records = [json.loads(line, object_pairs_hook=_unique_object)
                   for line in path.read_text(encoding="utf-8").splitlines()]
        if not records or not isinstance(records[0], dict):
            raise TimeoutEvidenceError("timeout evidence header is missing")
        header = records[0]
        if (set(header) != {"contract", "tool_version", "observer_sha256", "source_path",
                            "test_command", "timeout_seconds"}
                or header["contract"] != TIMEOUT_CONTRACT or header["tool_version"] != "8.7.0"
                or header["observer_sha256"] != observer_digest() or header["source_path"] != source_path
                or not isinstance(header["test_command"], str) or not header["test_command"]
                or type(header["timeout_seconds"]) is not int or header["timeout_seconds"] <= 0
                or timeout is not None and header["timeout_seconds"] != timeout
                or test_command is not None and header["test_command"] != test_command):
            raise TimeoutEvidenceError("timeout observer contract/configuration differs from the frozen request")
        statuses = {}
        fields = {"job_id", "mutation", "timed_out", "return_code", "test_calls", "process_count",
                  "worker_outcome", "test_outcome"}
        for event in records[1:]:
            if not isinstance(event, dict) or set(event) != fields:
                raise TimeoutEvidenceError("partial timeout event")
            job = event["job_id"]
            if not isinstance(job, str) or job in statuses or job not in jobs:
                raise TimeoutEvidenceError("duplicate or unexpected timeout job")
            mutation, result = jobs[job]
            if (result is None or event["mutation"] != mutation
                    or event["worker_outcome"] != result["worker_outcome"]
                    or event["test_outcome"] != result["test_outcome"]):
                raise TimeoutEvidenceError("timeout event disagrees with native mutation/result")
            if (event["worker_outcome"] != "normal" or event["test_outcome"] not in {"killed", "survived"}
                    or type(event["test_calls"]) is not int or event["test_calls"] != 1
                    or type(event["process_count"]) is not int or event["process_count"] != 1
                    or type(event["timed_out"]) is not bool or type(event["return_code"]) is not int):
                raise TimeoutEvidenceError("native job lacks one verifiable completed test process")
            if event["timed_out"]:
                if event["test_outcome"] != "killed":
                    raise TimeoutEvidenceError("observed timeout disagrees with native killed outcome")
                status = "timeout"
            else:
                status = "survived" if event["return_code"] == 0 else "killed"
                if status != event["test_outcome"]:
                    raise TimeoutEvidenceError("observed exit code disagrees with native test outcome")
            statuses[job] = status
        if set(statuses) != set(jobs):
            raise TimeoutEvidenceError("timeout evidence is incomplete for the native job set")
        return statuses
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise TimeoutEvidenceError(f"timeout evidence: {error}") from error
