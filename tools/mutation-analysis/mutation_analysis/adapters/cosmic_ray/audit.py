"""adapters: cosmic ray: audit."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from mutation_analysis.configuration.profiles import load_profile
from mutation_analysis.adapters.cosmic_ray.mapping import map_python_sessions
from mutation_analysis.adapters.cosmic_ray.models import (
    CosmicRayBlockedError,
    _unique_object,
)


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
