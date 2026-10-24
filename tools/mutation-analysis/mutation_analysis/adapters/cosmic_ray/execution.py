"""adapters: cosmic ray: execution."""

from __future__ import annotations

import hashlib
import json
import shlex
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path
from mutation_analysis.evidence.artifacts import write_immutable_bytes, write_json_once
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.adapters.cosmic_ray.timeout_observer import (
    TIMEOUT_CONTRACT,
    observer_digest,
    read_timeout_evidence,
)
from mutation_analysis.history.git import validate_checkout
from mutation_analysis.execution.oci_executor import DockerOciExecutor
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.adapters.cosmic_ray.mapping import (
    PythonSession,
    map_python_sessions,
)
from mutation_analysis.resources import timeout_observer_bytes
from mutation_analysis.adapters.cosmic_ray.audit import (
    audit_cosmic_dumps,
    audit_cosmic_sqlite,
    read_cosmic_dump,
)
from mutation_analysis.adapters.cosmic_ray.configuration import (
    materialize_cosmic_adapter,
    materialize_cosmic_config,
)
from mutation_analysis.adapters.cosmic_ray.models import CosmicRayBlockedError


def execute_cosmic_session(
    config: ProjectConfig, image_digest: str, session: PythonSession, output_dir: Path,
    *, executor: DockerOciExecutor | None = None, enumerate_only: bool = False,
    selected_jobs: tuple[str, ...] | None = None, prepared: bool = False,
) -> dict[str, object]:
    """Run restricted native generation and execution in independent disposable copies."""
    if prepared:
        config_path, adapter, observer = (output_dir / name for name in (
            "config.toml", "adapter.py", "timeout_observer.py",
        ))
    else:
        config_path = materialize_cosmic_config(config, session, output_dir)
        adapter = materialize_cosmic_adapter(output_dir)
        observer = write_immutable_bytes(output_dir, "timeout_observer.py",
                                         timeout_observer_bytes())
    selection = None
    if selected_jobs is not None:
        selection = write_json_once(output_dir, "selection.json", {"job_ids": list(selected_jobs)})
    runner = executor or DockerOciExecutor(user=config.container_user)
    previous = output_dir / "init/native/output/raw/session.sqlite" if prepared else None
    durations = ({stage: json.loads((output_dir / stage / "receipt.json").read_text(encoding="utf-8"))["duration_seconds"]
                  for stage in ("operators", "init", "initial-dump")} if prepared else {})
    audit_duration = 0.0
    for stage, command in (("operators", "operators"), ("init", "init"),
                           ("initial-dump", "dump"), ("exec", "exec"), ("final-dump", "dump")):
        if prepared and stage in {"operators", "init", "initial-dump"}:
            continue
        if enumerate_only and stage == "exec":
            records = read_cosmic_dump(output_dir / "initial-dump/stdout.log", session.source_path, completed=False)
            audit = {"source_path": session.source_path, "session_name": session.session_name,
                     "mutation_count": len(records), "stage_durations_seconds": durations}
            write_json_once(output_dir, "enumeration-audit.json", audit)
            return audit
        inputs = {"config.toml": config_path, "adapter.py": adapter}
        if command == "exec":
            inputs["timeout_observer.py"] = observer
            if selection is not None:
                inputs["selection.json"] = selection
        if command in {"exec", "dump"}:
            if previous is None:
                raise CosmicRayBlockedError("native session is missing before execution or dump")
            inputs["session.sqlite"] = previous
        directory = output_dir / stage
        result = runner.execute(
            image_digest=image_digest, checkout_path=config.repository_path,
            argv=("python", "/input/adapter.py", command), cwd=".", env={},
            timeout=config.mutation_timeout_seconds, input_files=inputs,
            capture_paths=(), output_dir=directory,
        )
        if result.state != "completed" or result.native_exit_code != 0 or result.timed_out:
            raise CosmicRayBlockedError(f"native {stage} failed or incomplete: {result.receipt_path}")
        if result.duration_seconds is None:
            raise CosmicRayBlockedError(f"native {stage} duration missing")
        durations[stage] = result.duration_seconds
        if command == "operators":
            if (directory / "stdout.log").read_text(encoding="utf-8").splitlines() != list(config.profile.operators):
                raise CosmicRayBlockedError("adapted native catalog differs from selected ten IDs")
        else:
            previous = contained_path(directory, "native/output/raw/session.sqlite")
            if not previous.is_file():
                raise CosmicRayBlockedError(f"native {stage} session missing")
        if stage == "initial-dump":
            started = time.perf_counter_ns()
            audit_cosmic_sqlite(previous, directory / "stdout.log", session.source_path, completed=False)
            audit_duration += (time.perf_counter_ns() - started) / 1_000_000_000
        elif stage == "final-dump":
            started = time.perf_counter_ns()
            if selected_jobs is None:
                audit_cosmic_dumps(output_dir / "initial-dump/stdout.log", directory / "stdout.log", session.source_path)
            audit_cosmic_sqlite(previous, directory / "stdout.log", session.source_path,
                                completed=True, allow_pending=selected_jobs is not None)
            audit_duration += (time.perf_counter_ns() - started) / 1_000_000_000
    started = time.perf_counter_ns()
    all_records = read_cosmic_dump(output_dir / "final-dump/stdout.log", session.source_path,
                                  completed=True, allow_pending=selected_jobs is not None)
    records = all_records
    if selected_jobs is not None:
        initial = read_cosmic_dump(output_dir / "initial-dump/stdout.log", session.source_path, completed=False)
        if ({job: item[0] for job, item in initial.items()} != {job: item[0] for job, item in all_records.items()}
                or {job for job, item in all_records.items() if item[1] is not None} != set(selected_jobs)):
            raise CosmicRayBlockedError("qualification sample differs from preserved opportunities or selection")
        records = {job: all_records[job] for job in selected_jobs}
    events_path = "exec/native/output/raw/test-events.jsonl"
    statuses = read_timeout_evidence(
        contained_path(output_dir, events_path), records, session.source_path,
        timeout=config.mutant_timeout_seconds, test_command=shlex.join(config.mutation_argv),
    )
    observations = []
    for operator in config.profile.operators:
        matches = [item for item in records.values() if item[0]["operator_name"] == operator]
        executed = [item for item in matches if item[1]["worker_outcome"] == "normal"
                    and item[1]["test_outcome"] in {"killed", "survived"}]
        observations.append({
            "operator_native": operator, "opportunity_count": len(matches),
            "executed_count": len(executed),
            "sample": None if not executed else {"mutation": executed[0][0], "result": executed[0][1]},
        })
    audit_duration += (time.perf_counter_ns() - started) / 1_000_000_000
    validate_checkout(config.repository_path, config.anchor_sha)
    audit = {
        "state": "complete", "source_path": session.source_path, "session_name": session.session_name,
        "mutation_count": len(records), "operator_observations": observations,
        "duration_seconds": durations["init"] + durations["exec"], "stage_durations_seconds": durations,
        "audit_duration_seconds": audit_duration,
        "adapter_sha256": hashlib.sha256(adapter.read_bytes()).hexdigest(),
        "initial_dump_path": "initial-dump/stdout.log", "final_dump_path": "final-dump/stdout.log",
        "session_path": "final-dump/native/output/raw/session.sqlite",
        "test_events_path": events_path, "timeout_observer_contract": TIMEOUT_CONTRACT,
        "timeout_observer_sha256": observer_digest(),
        "observed_status_counts": {status: list(statuses.values()).count(status)
                                   for status in ("killed", "survived", "timeout")},
    }
    if selected_jobs is not None:
        audit["selected_jobs"] = list(selected_jobs)
        audit["enumerated_mutation_count"] = len(all_records)
    write_json_once(output_dir, "audit.json", audit)
    return audit


def execute_cosmic_sessions(
    config: ProjectConfig, image_digest: str, source_paths: tuple[str, ...],
    eligible_paths: tuple[str, ...], output_dir: Path, *, executor: DockerOciExecutor | None = None,
    enumerate_only: bool = False,
) -> tuple[dict[str, object], ...]:
    """An empty scope does not materialize configuration or call Cosmic Ray."""
    sessions = map_python_sessions(source_paths, eligible_paths)
    def execute(session: PythonSession) -> dict[str, object]:
        return execute_cosmic_session(config, image_digest, session,
                                      output_dir / session.session_name, executor=executor,
                                      **({"enumerate_only": True} if enumerate_only else {}))
    if config.workers == 1:
        return tuple(map(execute, sessions))
    pool = ThreadPoolExecutor(max_workers=config.workers)
    try:
        remaining = iter(enumerate(sessions))
        pending = {}
        for _ in range(min(config.workers, len(sessions))):
            index, session = next(remaining)
            pending[pool.submit(execute, session)] = index
        results = {}
        while pending:
            completed, _ = wait(pending, return_when=FIRST_COMPLETED)
            for future in sorted(completed, key=pending.get):
                results[pending.pop(future)] = future.result()
            for _ in completed:
                next_session = next(remaining, None)
                if next_session is not None:
                    index, session = next_session
                    pending[pool.submit(execute, session)] = index
        return tuple(results[index] for index in range(len(sessions)))
    finally:
        # Running native attempts finish cleanup; a failure cancels work not started yet.
        pool.shutdown(wait=True, cancel_futures=True)
