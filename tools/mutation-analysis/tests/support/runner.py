"""Synthetic constructors only; these fixtures never establish qualification."""

from __future__ import annotations

import copy
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree
from mutation_analysis.baseline import normalized_config, prepare_baseline
from mutation_analysis.cosmic_timeout import TIMEOUT_CONTRACT, observer_digest
from mutation_analysis.history_scopes import build_temporal_scopes, scopes_document
from mutation_analysis.oci_executor import DockerOciExecutor, NativeExecution
from support.cosmic_ray import dump_record
from support.cosmic_timeout import write_events
from support.oci_executor import DIGEST, FakeDocker
from support.pit import mutation_xml
from support.python_mapping import python_fixture
from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")

def write_session(directory, source):
    """Small synthetic SQLite/dump boundary fixture, never native qualification."""
    item = dump_record(completed=True)
    item[0]["mutations"][0]["module_path"] = source
    dump = directory / "final-dump/stdout.log"
    dump.parent.mkdir(parents=True, exist_ok=True)
    dump.write_text(json.dumps(item) + "\n", encoding="utf-8")
    write_events(directory / "exec/native/output/raw/test-events.jsonl", [item], source=source)
    initial = copy.deepcopy(item)
    initial[1] = None
    initial_path = directory / "initial-dump/stdout.log"
    initial_path.parent.mkdir(parents=True, exist_ok=True)
    initial_path.write_text(json.dumps(initial) + "\n", encoding="utf-8")
    database_path = directory / "final-dump/native/output/raw/session.sqlite"
    database_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(database_path)) as database:
        database.executescript("""
            CREATE TABLE work_items(job_id TEXT);
            CREATE TABLE mutation_specs(job_id TEXT, module_path TEXT, operator_name TEXT,
                operator_args TEXT, occurrence INTEGER, start_pos_row INTEGER, start_pos_col INTEGER,
                end_pos_row INTEGER, end_pos_col INTEGER, definition_name TEXT);
            CREATE TABLE work_results(job_id TEXT, worker_outcome TEXT, test_outcome TEXT, output TEXT, diff TEXT);
        """)
        database.execute("INSERT INTO work_items VALUES ('job-1')")
        mutation = item[0]["mutations"][0]
        database.execute("INSERT INTO mutation_specs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (
            "job-1", source, mutation["operator_name"], "{}", 0, 7, 11, 7, 12, "less",
        ))
        database.execute("INSERT INTO work_results VALUES (?, ?, ?, ?, ?)",
                         ("job-1", "NORMAL", "KILLED", "", "native diff"))
        database.commit()
    return {"state": "complete", "source_path": source, "session_name": directory.name,
            "session_path": "final-dump/native/output/raw/session.sqlite",
            "final_dump_path": "final-dump/stdout.log", "duration_seconds": 5.0,
            "stage_durations_seconds": {"operators": 7.0, "init": 2.0, "exec": 3.0,
                                       "initial-dump": 11.0, "final-dump": 13.0},
            "audit_duration_seconds": 17.0,
            "test_events_path": "exec/native/output/raw/test-events.jsonl",
            "timeout_observer_contract": TIMEOUT_CONTRACT, "timeout_observer_sha256": observer_digest()}

class FixturePitExecutor:
    """Model the Docker boundary and XML/options evidence; no native tools run."""
    def __init__(self, config, *, failure=None, unstable=None):
        self.config, self.failure, self.unstable = config, failure, unstable
        self.calls = []

    def execute(self, **kwargs):
        self.calls.append(kwargs)
        output = kwargs["output_dir"]
        if "/runs/" in output.as_posix():
            assert (output.parents[2] / "input.json").is_file()
            assert not (output.parents[2] / "result.json").exists()
        relative = output.as_posix()
        request = json.loads((output.parent / "request.json").read_text())
        classes = request["target_classes"]
        state, code, timed_out = "completed", 0, False
        if self.failure:
            state, code, timed_out = self.failure
        report = ElementTree.Element("mutations", partial="false")
        for index, name in enumerate(classes):
            if self.unstable == "missing" and "rep-2/" in relative and index == 0:
                continue
            status = "SURVIVED" if self.unstable == "status" and "rep-2/" in relative else "KILLED"
            report.append(mutation_xml(name=name, index=index, status=status))
        xml = output / "native/output/raw/mutations.xml"
        xml.parent.mkdir(parents=True, exist_ok=True)
        xml.write_bytes(ElementTree.tostring(report))
        receipt = {"state": state, "native_exit_code": code, "timed_out": timed_out, "errors": [],
                   "anchor_sha": self.config.anchor_sha, "image_digest": kwargs["image_digest"],
                   "argv": list(kwargs["argv"]), "duration_seconds": 19.0}
        write_json(output / "receipt.json", receipt)
        (output / "stdout.log").write_text(
            f"--- pitest:1.24.0:mutationCoverage\n>> Generated {len(report)} mutations Killed 1 (100%)\n",
            encoding="utf-8",
        )
        options = (
            f"Running report with ReportOptions[mode=NORMAL, targetClasses=[{', '.join(classes)}], "
            "excludedMethods=[], excludedClasses=[], excludedTestClasses=[], "
            "reportDir='/output/raw', classPathElements=[/cache/pitest-1.24.0.jar], "
            "mutators=[CONDITIONALS_BOUNDARY, NEGATE_CONDITIONALS, MATH], numberOfThreads=1, "
            "timeoutFactor=1.25, timeoutConstant=4000, targetTests=[^tests.*$], "
            "fullMutationMatrix=false, skipFailingTests=false, outputs=[XML], excludedGroups=[], includedGroups=[], "
            "shouldCreateTimestampedReports=false, excludedRunners=[], includedTestMethods=[]]"
        )
        (output / "stderr.log").write_text(options, encoding="utf-8")
        return NativeExecution(DIGEST, state, code, timed_out, 19.0, output / "receipt.json")

class RunnerFixture(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.git, self.config = python_fixture(self.root)
        self.output = self.root / "output"
        self.project = self.output / self.config.project_id
        self.scopes = scopes_document(self.config.project_id, build_temporal_scopes(
            self.config.repository_path, self.config.anchor_sha, self.config.production_roots, (), "python",
        ))
        self.profile = {"tool": self.config.profile.tool, "version": self.config.profile.version,
                        "operators": list(self.config.profile.operators), "qualified": False}
        self.lock = {"image_digest": DIGEST, "anchor_sha": self.config.anchor_sha,
                     "config": normalized_config(self.config), "profile": self.profile,
                     "baseline_argv": list(self.config.baseline_argv)}
    def qualification(self):
        executor = DockerOciExecutor()
        with patch.object(executor, "_run", side_effect=FakeDocker().run):
            prepare_baseline(self.config, self.output, executor=executor)
        write_json(self.project / "scopes.json", self.scopes)
        write_json(self.project / "qualification/profile.json", self.profile)
        checks = []
        for index, item in enumerate(self.scopes["production_files"], 1):
            relative = f"qualification/native/sessions/session-{index:04d}"
            directory = self.project / relative
            check = write_session(directory, item["source_path"])
            for stage in ("operators", "init", "initial-dump", "exec", "final-dump"):
                write_json(directory / stage / "receipt.json", {
                    "state": "completed", "native_exit_code": 0, "timed_out": False, "errors": [],
                    "anchor_sha": self.config.anchor_sha, "image_digest": DIGEST, "duration_seconds": 1.0,
                })
            checks.append({**check, "native_evidence_directory": relative})
        decision = {"state": "complete", "reason": None, "anchor_sha": self.config.anchor_sha,
                    "image_digest": DIGEST, "tool_version": "8.7.0", "profile": self.profile,
                    "native_checks": checks, "timeout_observer_contract": TIMEOUT_CONTRACT,
                    "timeout_observer_sha256": observer_digest()}
        write_json(self.project / "qualification/decision.json", decision)
        return decision
    def java(self):
        config = replace(self.config, language="java", build_system="maven", build_argv=("mvn", "test-compile"),
                         class_output_paths=("target/classes",), pit_argv=("mvn", "--settings", "{filter}", "mutationCoverage"),
                         mutant_timeout_seconds=None)
        mapping = {"src/a/Foo.java": ("a.Foo", "a.Foo$Inner"), "src/b/Foo.java": ("b.Foo",)}
        scopes = copy.deepcopy(self.scopes)
        scopes["production_files"] = [{"source_path": source} for source in mapping]
        for window in scopes["windows"]:
            scopes["windows"][window]["files"] = [{"source_path": source}
                                                   for source in (tuple(mapping) if window == "full" else tuple(mapping)[:1])]
        profile = {"tool": config.profile.tool, "version": config.profile.version,
                   "operators": list(config.profile.operators), "qualified": False}
        lock = {**self.lock, "config": normalized_config(config), "profile": profile}
        write_json(self.project / "qualification/decision.json", {
            "native_checks": [{"window": "full", "stage": "mutation", "target_tests": ["^tests.*$"]}],
        })
        return config, lock, scopes, mapping
    def results(self, mode):
        return [json.loads(path.read_text()) for path in sorted(self.project.glob(f"runs/*/{mode}/rep-*/result.json"))]
