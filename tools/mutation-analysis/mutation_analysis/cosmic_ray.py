"""Cosmic Ray contract checks and native evidence; unsupported profiles fail closed."""

from __future__ import annotations

import hashlib
import json
import shlex
import sqlite3
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from collections.abc import Mapping
from contextlib import closing
from pathlib import Path

from mutation_analysis.evidence.artifacts import write_immutable_bytes, write_json_once
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.cosmic_timeout import (
    TIMEOUT_CONTRACT,
    observer_digest,
    read_timeout_evidence,
)
from mutation_analysis.history.git import validate_checkout
from mutation_analysis.oci_executor import DockerOciExecutor
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.configuration.profiles import load_profile
from mutation_analysis.python_mapping import PythonSession, map_python_sessions
from mutation_analysis.resources import timeout_observer_bytes


class CosmicRayBlockedError(ValueError):
    """Native evidence contradicts the selected Cosmic Ray contract."""


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    data = {}
    for name, value in pairs:
        if name in data:
            raise CosmicRayBlockedError(f"duplicate native JSON field: {name}")
        data[name] = value
    return data


def materialize_cosmic_config(
    config: ProjectConfig, session: PythonSession, output_dir: Path,
) -> Path:
    """Serialize the authorized pre-init adapter contract and the complete test command."""
    if config.language != "python":
        raise CosmicRayBlockedError("Cosmic Ray requires a Python configuration")
    map_python_sessions((session.source_path,), (session.source_path,))
    if type(config.mutant_timeout_seconds) is not int or config.mutant_timeout_seconds <= 0:
        raise CosmicRayBlockedError("mutant_timeout_seconds must be a positive integer")
    if not config.baseline_argv or not all(
        isinstance(argument, str) and argument and "\x00" not in argument
        for argument in config.baseline_argv
    ):
        raise CosmicRayBlockedError("baseline_argv must be a nonempty argument vector")
    # JSON basic strings are also TOML basic strings for these validated inputs.
    def quote(value: str) -> str:
        return json.dumps(value, ensure_ascii=False)

    lines = [
        "[cosmic-ray]", f"module-path = {quote(session.source_path)}",
        f"timeout = {config.mutant_timeout_seconds}",
        f"test-command = {quote(shlex.join(config.mutation_argv))}", "",
        "[cosmic-ray.distributor]", 'name = "local"', "",
        "[cosmic-ray.operators]",
        "# Argument-free operators cannot have native parameterization entries in 8.7.0.",
        "", "[mutation-analysis]",
        "selected-operators = [",
        *(f"  {quote(operator)}," for operator in config.profile.operators),
        "]",
    ]
    return write_immutable_bytes(output_dir, "config.toml", ("\n".join(lines) + "\n").encode("utf-8"))


# Read the actual installation, including generation and timeout semantics. This
# script does not change the registry, tool sources, candidate files or native DBs.
_CAPABILITY_PROBE = """import importlib
import importlib.metadata
import inspect
import json
from pathlib import Path
import cosmic_ray.commands
import cosmic_ray.plugins
import cosmic_ray.testing

names = cosmic_ray.plugins.operator_names()
module = importlib.import_module(cosmic_ray.commands.init.__module__)
data = {
    "version": importlib.metadata.version("cosmic-ray"),
    "operators": list(names),
    "operator_arguments": {name: [argument.name for argument in
        cosmic_ray.plugins.get_operator(name).arguments()] for name in names},
    "generation_source": inspect.getsource(module),
    "testing_source": inspect.getsource(cosmic_ray.testing),
    "local_distributor_source": inspect.getsource(importlib.import_module("cosmic_ray.distribution.local")),
    "mutating_source": inspect.getsource(importlib.import_module("cosmic_ray.mutating")),
}
Path("/output/raw/capabilities.json").write_text(
    json.dumps(data, indent=2, sort_keys=True) + "\\n", encoding="utf-8")
"""


def probe_cosmic_ray(
    config: ProjectConfig, image_digest: str, output_dir: Path,
    *, executor: DockerOciExecutor | None = None,
) -> dict[str, object]:
    """Preserve native CLI catalog and installed API before any session execution."""
    runner = executor or DockerOciExecutor(user=config.container_user)
    for stage, argv in (
        ("operators", ("cosmic-ray", "operators")),
        ("capabilities", ("python", "-c", _CAPABILITY_PROBE)),
    ):
        result = runner.execute(
            image_digest=image_digest, checkout_path=config.repository_path,
            argv=argv, cwd=".", env={}, timeout=config.mutation_timeout_seconds,
            input_files={}, capture_paths=(), output_dir=output_dir / stage,
        )
        if result.state != "completed" or result.native_exit_code != 0 or result.timed_out:
            raise CosmicRayBlockedError(f"native {stage} probe failed: {result.receipt_path}")
    path = contained_path(output_dir, "capabilities/native/output/raw/capabilities.json")
    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object)
        catalog = (output_dir / "operators/stdout.log").read_text(encoding="utf-8").splitlines()
        if not isinstance(data, dict) or data["operators"] != catalog:
            raise CosmicRayBlockedError("CLI catalog and installed API disagree")
        if data["version"] != config.profile.version:
            raise CosmicRayBlockedError("native Cosmic Ray version differs from selected version")
        if len(catalog) != len(set(catalog)):
            raise CosmicRayBlockedError("native catalog contains duplicate IDs")
        if not set(config.profile.operators) <= set(catalog):
            raise CosmicRayBlockedError("native catalog is missing selected IDs")
        arguments = data["operator_arguments"]
        if not isinstance(arguments, dict) or set(arguments) != set(catalog):
            raise CosmicRayBlockedError("native operator argument evidence is incomplete")
        return data
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise CosmicRayBlockedError(f"native capability evidence: {error}") from error


def require_supported_profile(capabilities: Mapping[str, object]) -> None:
    """The authorized adapter accepts only the fixed, argument-free installed profile."""
    profile = load_profile("python")
    if capabilities.get("version") != profile.version:
        raise CosmicRayBlockedError("native Cosmic Ray version differs from selected version")
    catalog = capabilities.get("operators")
    arguments = capabilities.get("operator_arguments")
    if not isinstance(catalog, list) or len(catalog) != len(set(catalog)) or not (
        set(profile.operators) <= set(catalog)
    ):
        raise CosmicRayBlockedError("native catalog is missing or duplicates selected IDs")
    if not isinstance(arguments, dict) or any(
        arguments.get(operator) != [] for operator in profile.operators
    ):
        raise CosmicRayBlockedError("selected operator requires unapproved external arguments")


def materialize_cosmic_adapter(output_dir: Path) -> Path:
    """Restrict native discovery before init; retain native operator implementations."""
    profile = load_profile("python")
    script = """import importlib.metadata
import shutil
import sys
import tomllib
from pathlib import Path
import cosmic_ray.cli
import cosmic_ray.plugins

SELECTED = SELECTED_IDS
if importlib.metadata.version("cosmic-ray") != "8.7.0":
    raise SystemExit("Cosmic Ray version differs from frozen profile")
config = tomllib.loads(Path("/input/config.toml").read_text(encoding="utf-8"))
if config["mutation-analysis"]["selected-operators"] != SELECTED:
    raise SystemExit("Adapter profile differs from frozen profile")
if config["cosmic-ray"].get("operators") != {}:
    raise SystemExit("Argument-free operators must not have parameterizations")
operators = {}
for name in SELECTED:
    operator = cosmic_ray.plugins.get_operator(name)
    if operator.arguments():
        raise SystemExit("Selected operator requires unapproved arguments: " + name)
    operators[name.split("/", 1)[1]] = operator
# Change only this process's provider registry, before invoking native commands.
cosmic_ray.plugins.OPERATOR_PROVIDERS = {"core": operators}
if list(cosmic_ray.plugins.operator_names()) != SELECTED:
    raise SystemExit("Native adapted catalog differs from selected profile")
stage = sys.argv[1]
session = Path("/output/raw/session.sqlite")
if stage in {"exec", "dump"}:
    if session.exists():
        raise SystemExit("Refusing to overwrite a session")
    shutil.copyfile("/input/session.sqlite", session)
if stage == "init":
    if session.exists():
        raise SystemExit("Refusing to reinitialize an existing session")
    argv = ["init", "/input/config.toml", str(session)]
elif stage == "exec":
    from timeout_observer import install_timeout_observer
    install_timeout_observer(config["cosmic-ray"]["module-path"],
                             config["cosmic-ray"]["test-command"], config["cosmic-ray"]["timeout"])
    selection = Path("/input/selection.json")
    if selection.exists():
        import json
        from cosmic_ray.distribution.local import LocalDistributor
        selected = set(json.loads(selection.read_text(encoding="utf-8"))["job_ids"])
        observed_call = LocalDistributor.__call__
        def selected_call(self, pending_work, *args, **kwargs):
            return observed_call(self, (work for work in pending_work if work.job_id in selected), *args, **kwargs)
        LocalDistributor.__call__ = selected_call
    argv = ["exec", "/input/config.toml", str(session)]
elif stage == "dump":
    argv = ["dump", str(session)]
elif stage == "operators":
    argv = ["operators"]
else:
    raise SystemExit("Unknown adapter stage")
raise SystemExit(cosmic_ray.cli.main(argv))
"""
    script = script.replace("SELECTED_IDS", repr(list(profile.operators)))
    return write_immutable_bytes(output_dir, "adapter.py", script.encode("utf-8"))


def read_cosmic_dump(
    path: Path, source_path: str, *, completed: bool, allow_pending: bool = False,
) -> dict[str, tuple[dict[str, object], dict[str, object] | None]]:
    """Audit exact scope/profile and complete results without normalizing statuses."""
    map_python_sessions((source_path,), (source_path,))

    def read() -> dict[str, tuple[dict[str, object], dict[str, object] | None]]:
        if path.is_symlink() or not path.is_file():
            raise CosmicRayBlockedError("dump must be a preserved regular file")
        jobs = {}
        identities = set()
        try:
            for line in path.read_text(encoding="utf-8").splitlines():
                pair = json.loads(line, object_pairs_hook=_unique_object)
                if not isinstance(pair, list) or len(pair) != 2:
                    raise CosmicRayBlockedError("partial native dump record")
                work, result = pair
                if not isinstance(work, dict):
                    raise CosmicRayBlockedError("partial native work item")
                if set(work) != {"job_id", "mutations"}:
                    raise CosmicRayBlockedError("unexpected native work item fields")
                job = work["job_id"]
                if not isinstance(job, str) or not job or job in jobs:
                    raise CosmicRayBlockedError("duplicate or invalid native job_id")
                mutations = work["mutations"]
                if not isinstance(mutations, list) or len(mutations) != 1:
                    raise CosmicRayBlockedError("expected one mutation per native work item")
                mutation = mutations[0]
                if not isinstance(mutation, dict):
                    raise CosmicRayBlockedError("partial native mutation")
                if set(mutation) != {
                    "module_path", "operator_name", "operator_args", "occurrence",
                    "start_pos", "end_pos", "definition_name",
                } or (mutation["definition_name"] is not None and not isinstance(mutation["definition_name"], str)):
                    raise CosmicRayBlockedError("partial or unexpected native mutation fields")
                if mutation["module_path"] != source_path:
                    raise CosmicRayBlockedError("native dump contains an out-of-scope file")
                if mutation["operator_name"] not in load_profile("python").operators:
                    raise CosmicRayBlockedError("native dump contains an out-of-profile operator")
                if mutation["operator_args"] != {}:
                    raise CosmicRayBlockedError("native dump requires external operator arguments")
                occurrence = mutation["occurrence"]
                start, end = mutation["start_pos"], mutation["end_pos"]
                if type(occurrence) is not int or occurrence < 0 or not all(
                    isinstance(position, list) and len(position) == 2
                    and all(type(value) is int for value in position)
                    and position[0] > 0 and position[1] >= 0 for position in (start, end)
                ) or tuple(start) >= tuple(end):
                    raise CosmicRayBlockedError("native mutation has an invalid structural location")
                identity = json.dumps([
                    mutation[field] for field in ("module_path", "operator_name", "operator_args",
                                                 "occurrence", "start_pos", "end_pos")
                ], sort_keys=True, separators=(",", ":"))
                if identity in identities:
                    raise CosmicRayBlockedError("duplicate native mutation")
                identities.add(identity)
                if completed and result is None and allow_pending:
                    jobs[job] = (mutation, None)
                    continue
                if completed:
                    if not isinstance(result, dict):
                        raise CosmicRayBlockedError("native mutation result is pending")
                    if set(result) != {"worker_outcome", "test_outcome", "output", "diff"}:
                        raise CosmicRayBlockedError("partial or unexpected native result fields")
                    if result.get("worker_outcome") not in {
                        "normal", "exception", "abnormal", "no-test", "skipped",
                    } or result.get("test_outcome") not in {None, "killed", "survived", "incompetent"}:
                        raise CosmicRayBlockedError("unknown native result status")
                    if result["worker_outcome"] == "normal" and result.get("test_outcome") is None:
                        raise CosmicRayBlockedError("normal worker lacks a native test result")
                    for field in ("output", "diff"):
                        if field not in result or (result[field] is not None and not isinstance(result[field], str)):
                            raise CosmicRayBlockedError(f"partial native result: {field}")
                elif result is not None:
                    raise CosmicRayBlockedError("initial dump already contains results")
                jobs[job] = (mutation, result)
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise CosmicRayBlockedError(f"native dump evidence: {error}") from error
        return dict(sorted(jobs.items(), key=lambda item: json.dumps(item[1][0], sort_keys=True)))

    return read()


def audit_cosmic_dumps(initial_path: Path, final_path: Path, source_path: str) -> int:
    initial = read_cosmic_dump(initial_path, source_path, completed=False)
    final = read_cosmic_dump(final_path, source_path, completed=True)
    if {job: item[0] for job, item in initial.items()} != {
        job: item[0] for job, item in final.items()
    }:
        raise CosmicRayBlockedError("native initial/final jobs or mutations disagree")
    return len(final)


def audit_cosmic_sqlite(
    session_path: Path, dump_path: Path, source_path: str, *, completed: bool,
    allow_pending: bool = False,
) -> None:
    """Cross-check every preserved native job, mutation and result against SQLite."""
    dumped = read_cosmic_dump(dump_path, source_path, completed=completed, allow_pending=allow_pending)
    if session_path.is_symlink() or not session_path.is_file():
        raise CosmicRayBlockedError("session SQLite must be a preserved regular file")
    try:
        with closing(sqlite3.connect(session_path.resolve().as_uri() + "?mode=ro", uri=True)) as database:
            if database.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise CosmicRayBlockedError("native SQLite integrity check failed")
            jobs = {row[0] for row in database.execute("SELECT job_id FROM work_items")}
            if jobs != set(dumped):
                raise CosmicRayBlockedError("native SQLite and dump job sets disagree")
            mutations = {}
            for row in database.execute(
                "SELECT job_id, module_path, operator_name, operator_args, occurrence, "
                "start_pos_row, start_pos_col, end_pos_row, end_pos_col, definition_name FROM mutation_specs"
            ):
                job, source, operator, args, occurrence, start_row, start_col, end_row, end_col, definition = row
                arguments = json.loads(args)
                # 8.7.0 stores json.dumps(dict) inside a SQLAlchemy JSON column.
                if isinstance(arguments, str):
                    arguments = json.loads(arguments)
                if job in mutations:
                    raise CosmicRayBlockedError("duplicate SQLite mutation job")
                mutations[job] = {
                    "module_path": source, "operator_name": operator, "operator_args": arguments,
                    "occurrence": occurrence, "start_pos": [start_row, start_col],
                    "end_pos": [end_row, end_col], "definition_name": definition,
                }
            if mutations != {job: item[0] for job, item in dumped.items()}:
                raise CosmicRayBlockedError("native SQLite and dump mutations disagree")
            results = {}
            for job, worker, test, output, diff in database.execute(
                "SELECT job_id, worker_outcome, test_outcome, output, diff FROM work_results"
            ):
                if job in results:
                    raise CosmicRayBlockedError("duplicate SQLite result job")
                results[job] = {
                    "worker_outcome": worker.lower().replace("_", "-"),
                    "test_outcome": None if test is None else test.lower(),
                    "output": output, "diff": diff,
                }
            expected = {job: item[1] for job, item in dumped.items() if item[1] is not None}
            if results != expected:
                raise CosmicRayBlockedError("native SQLite and dump results disagree")
    except (sqlite3.Error, OSError, ValueError, TypeError, AttributeError) as error:
        raise CosmicRayBlockedError(f"native SQLite evidence: {error}") from error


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


def qualify_cosmic_ray(
    config: ProjectConfig, output: Path, *, executor: DockerOciExecutor | None = None,
) -> Path:
    """Preserve project-native adapter checks, keeping research qualification separate."""
    if config.language != "python":
        raise CosmicRayBlockedError("Cosmic Ray requires a Python configuration")
    from mutation_analysis.qualification import qualify_python
    return qualify_python(config, output, executor=executor)
