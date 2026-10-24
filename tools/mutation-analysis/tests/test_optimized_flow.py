"""Optimization invariants at synthetic OCI boundaries; no candidate is qualified."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import shlex
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

from mutation_analysis.baseline import normalized_config, prepare_baseline
from mutation_analysis.config import ProjectConfig
from mutation_analysis.corpus import audit_candidate
from mutation_analysis.cosmic_ray import (
    CosmicRayBlockedError, audit_cosmic_sqlite, execute_cosmic_sessions, qualify_cosmic_ray, read_cosmic_dump,
)
from mutation_analysis.history_scopes import _GitRepository, build_temporal_scopes, scopes_document
from mutation_analysis.oci_executor import DockerOciExecutor, NativeExecution
from mutation_analysis.qualification import FLOW_CONTRACT
from mutation_analysis.pit import qualify_pit
from mutation_analysis.report import ReportBlockedError, build_report, generate_report
from mutation_analysis.runner import RunBlockedError, require_run_prerequisites, run_project
from test_cosmic_ray import dump_record
from test_cosmic_timeout import write_events
from test_oci_executor import DIGEST, FakeDocker
from test_python_mapping import python_fixture
from test_runner import write_json
from test_java_mapping import BuildMappingTests, class_bytes
from test_pit import MATH, NEGATE, BOUNDARY, mutation_xml


def write_database(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as database:
        database.executescript("""
            CREATE TABLE work_items(job_id TEXT);
            CREATE TABLE mutation_specs(job_id TEXT, module_path TEXT, operator_name TEXT,
                operator_args TEXT, occurrence INTEGER, start_pos_row INTEGER, start_pos_col INTEGER,
                end_pos_row INTEGER, end_pos_col INTEGER, definition_name TEXT);
            CREATE TABLE work_results(job_id TEXT, worker_outcome TEXT, test_outcome TEXT, output TEXT, diff TEXT);
        """)
        for work, result in records:
            job, mutation = work["job_id"], work["mutations"][0]
            database.execute("INSERT INTO work_items VALUES (?)", (job,))
            database.execute("INSERT INTO mutation_specs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (
                job, mutation["module_path"], mutation["operator_name"], "{}", mutation["occurrence"],
                *mutation["start_pos"], *mutation["end_pos"], mutation["definition_name"],
            ))
            if result is not None:
                database.execute("INSERT INTO work_results VALUES (?, ?, ?, ?, ?)", (
                    job, result["worker_outcome"].upper(), result["test_outcome"].upper(), result["output"], result["diff"],
                ))
        database.commit()


def database_records(path):
    records = []
    with closing(sqlite3.connect(path)) as database:
        for row in database.execute("SELECT * FROM mutation_specs ORDER BY job_id"):
            job, source, operator, _, occurrence, start_row, start_col, end_row, end_col, definition = row
            pair = dump_record(completed=False)
            pair[0]["job_id"] = job
            pair[0]["mutations"][0].update(module_path=source, operator_name=operator, occurrence=occurrence,
                start_pos=[start_row, start_col], end_pos=[end_row, end_col], definition_name=definition)
            result = database.execute("SELECT worker_outcome,test_outcome,output,diff FROM work_results WHERE job_id=?", (job,)).fetchone()
            if result:
                pair[1] = dict(zip(("worker_outcome", "test_outcome", "output", "diff"), result))
                pair[1]["worker_outcome"] = pair[1]["worker_outcome"].lower()
                pair[1]["test_outcome"] = pair[1]["test_outcome"].lower()
            records.append(pair)
    return records


class SyntheticCosmicExecutor:
    def __init__(self, config):
        self.config, self.calls, self.tested = config, [], []

    def execute(self, **kwargs):
        import tomllib
        directory = kwargs["output_dir"]
        stage = directory.name
        self.calls.append((stage, directory))
        directory.mkdir(parents=True, exist_ok=True)
        stdout = ""
        if stage == "capabilities":
            write_json(directory / "native/output/raw/capabilities.json", {
                "version": self.config.profile.version, "operators": list(self.config.profile.operators),
                "operator_arguments": {operator: [] for operator in self.config.profile.operators},
            })
        elif stage == "operators":
            stdout = "\n".join(self.config.profile.operators) + "\n"
        else:
            settings = tomllib.loads(kwargs["input_files"]["config.toml"].read_text(encoding="utf-8"))["cosmic-ray"]
            records = []
            if stage == "init":
                for occurrence in range(3):
                    for index, operator in enumerate(self.config.profile.operators):
                        pair = dump_record(completed=False)
                        pair[0]["job_id"] = f"job-{occurrence}-{index}"
                        pair[0]["mutations"][0].update(module_path=settings["module-path"],
                                                     operator_name=operator, occurrence=occurrence)
                        records.append(pair)
            else:
                records = database_records(kwargs["input_files"]["session.sqlite"])
            if stage == "exec":
                selection = kwargs["input_files"].get("selection.json")
                selected = set(json.loads(selection.read_text())["job_ids"]) if selection else {pair[0]["job_id"] for pair in records}
                for pair in records:
                    if pair[0]["job_id"] in selected:
                        pair[1] = dump_record(completed=True)[1]
                completed = [pair for pair in records if pair[1] is not None]
                self.tested.extend((settings["module-path"], pair[0]["job_id"]) for pair in completed)
                write_events(directory / "native/output/raw/test-events.jsonl", completed,
                    source=settings["module-path"], timeout=self.config.mutant_timeout_seconds,
                    command=settings["test-command"])
            write_database(directory / "native/output/raw/session.sqlite", records)
            if stage.endswith("dump"):
                stdout = "".join(json.dumps(pair) + "\n" for pair in records)
        (directory / "stdout.log").write_text(stdout, encoding="utf-8")
        (directory / "stderr.log").write_text("", encoding="utf-8")
        write_json(directory / "receipt.json", {
            "state": "completed", "native_exit_code": 0, "timed_out": False, "errors": [],
            "anchor_sha": self.config.anchor_sha, "image_digest": kwargs["image_digest"],
            "argv": list(kwargs["argv"]), "duration_seconds": 0.02,
        })
        return NativeExecution(kwargs["image_digest"], "completed", 0, False, 0.02, directory / "receipt.json")


class SyntheticPitExecutor:
    def __init__(self, config):
        self.config, self.calls = config, []

    def execute(self, **kwargs):
        directory = kwargs["output_dir"]
        self.calls.append(directory)
        directory.mkdir(parents=True, exist_ok=True)
        if kwargs["argv"] == self.config.build_argv:
            for name in ("a/Foo", "a/Foo$Inner", "a/Foobar", "b/Foo"):
                path = directory / f"native/workspace/target/classes/{name}.class"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(class_bytes(name, name.split("/")[-1].split("$")[0] + ".java"))
        else:
            request = json.loads((directory.parent / "request.json").read_text())
            root = ElementTree.Element("mutations", partial="false")
            for name in request["target_classes"]:
                for index, operator in enumerate((MATH, NEGATE, BOUNDARY)):
                    record = mutation_xml(name=name, operator=operator, index=index,
                                          status="NOT_STARTED" if request["dry_run"] else "KILLED")
                    record.find("sourceFile").text = name.split(".")[-1].split("$")[0] + ".java"
                    if request["dry_run"]:
                        record.set("numberOfTestsRun", "0")
                    root.append(record)
            xml = directory / "native/output/raw/mutations.xml"
            xml.parent.mkdir(parents=True, exist_ok=True)
            xml.write_bytes(ElementTree.tostring(root))
            (directory / "stdout.log").write_text(f"--- pitest:1.24.0:mutationCoverage\n"
                f">> Generated {len(root)} mutations Killed 1\n", encoding="utf-8")
            mode = "DRY_RUN" if request["dry_run"] else "NORMAL"
            (directory / "stderr.log").write_text(
                f"Running report with ReportOptions[mode={mode}, targetClasses=[{', '.join(request['target_classes'])}], "
                "excludedMethods=[], excludedClasses=[], excludedTestClasses=[], reportDir='/output/raw', "
                "classPathElements=[/cache/pitest-1.24.0.jar], mutators=[CONDITIONALS_BOUNDARY, NEGATE_CONDITIONALS, MATH], "
                f"numberOfThreads={self.config.workers}, timeoutFactor=1.25, timeoutConstant=4000, "
                "targetTests=[^tests.*$], fullMutationMatrix=false, skipFailingTests=false, outputs=[XML], "
                "excludedGroups=[], includedGroups=[], shouldCreateTimestampedReports=false, "
                "excludedRunners=[], includedTestMethods=[]]", encoding="utf-8")
        write_json(directory / "receipt.json", {
            "state": "completed", "native_exit_code": 0, "timed_out": False, "errors": [],
            "anchor_sha": self.config.anchor_sha, "image_digest": kwargs["image_digest"],
            "argv": list(kwargs["argv"]), "duration_seconds": 0.02,
        })
        return NativeExecution(kwargs["image_digest"], "completed", 0, False, 0.02, directory / "receipt.json")


class OptimizedJavaTests(unittest.TestCase):
    def test_java_dry_run_covers_distinct_filters_and_sample_keeps_suite_and_threads(self):
        BuildMappingTests.setUp(self)
        config = replace(self.config, workers=2)
        config.dockerfile.write_text("FROM scratch\n", encoding="utf-8")
        executor = DockerOciExecutor()
        with patch.object(executor, "_run", side_effect=FakeDocker().run):
            prepare_baseline(config, self.output, executor=executor)
        root = self.output / config.project_id
        write_json(root / "scopes.json", scopes_document(config.project_id, build_temporal_scopes(
            config.repository_path, config.anchor_sha, config.production_roots, (), "java")))
        native = SyntheticPitExecutor(config)
        decision = json.loads(qualify_pit(config, self.output, executor=native).read_text())
        self.assertEqual(len(decision["native_checks"]), 2)
        self.assertEqual(decision["sample"]["source_paths"], ["src/main/java/a/Foo.java"])
        self.assertEqual(decision["sample"]["absent_operators"], [])
        self.assertFalse(decision["profile"]["qualified"])
        self.assertFalse(any("full/mutation" in path.as_posix() for path in native.calls))
        require_run_prerequisites(config, self.output, "development")
        run_project(config, self.output, "development", executor=native)
        report = build_report(config, self.output, "development")
        self.assertEqual(report["independent_conditions"], ["full"])
        self.assertEqual(report["conditions"][1]["canonical_window"], "full")
        request = json.loads((root / "runs/full/development/rep-1/native/pit/request.json").read_text())
        self.assertEqual(request["workers"], 2)
        self.assertFalse(request["full_mutation_matrix"])
        self.assertEqual(self.git.run("status", "--porcelain"), "")


class OptimizedFlowTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.git, self.config = python_fixture(self.root)
        self.output = self.root / "output"
        self.project = self.output / self.config.project_id

    def technical(self):
        executor = DockerOciExecutor()
        with patch.object(executor, "_run", side_effect=FakeDocker().run):
            prepare_baseline(self.config, self.output, executor=executor)
        write_json(self.project / "scopes.json", scopes_document(self.config.project_id, build_temporal_scopes(
            self.config.repository_path, self.config.anchor_sha, self.config.production_roots, (), "python")))
        native = SyntheticCosmicExecutor(self.config)
        decision = qualify_cosmic_ray(self.config, self.output, executor=native)
        return native, json.loads(decision.read_text(encoding="utf-8"))

    def approval(self):
        # Synthetic gate only, in a temporary directory. Never supplied to a real corpus.
        reference, approval_path = self.root / "screening.csv", self.root / "approval.json"
        reference.write_text("fixture-record\n", encoding="utf-8")
        self.config = replace(self.config, screening_reference=reference, research_approval=approval_path)
        native, decision = self.technical()
        lock = json.loads((self.project / "project.lock.json").read_text())
        approval = {
            "schema_version": 2, "purpose": "collection", "evidence_kind": "real-project",
            "project_id": self.config.project_id, "anchor_sha": self.config.anchor_sha,
            "config": lock["config"], "image_digest": DIGEST,
            "profile": {key: value for key, value in lock["profile"].items() if key != "qualified"},
            "baseline_argv": list(self.config.baseline_argv), "mutation_argv": list(self.config.mutation_argv),
            "workers": self.config.workers, "production_roots": list(self.config.production_roots),
            "excluded_paths": [], "screening_reference": str(reference),
            "screening_sha256": hashlib.sha256(reference.read_bytes()).hexdigest(),
            "native_decision_sha256": hashlib.sha256((self.project / "qualification/decision.json").read_bytes()).hexdigest(),
            "decision": "approved", "responsible": "Synthetic gate fixture", "decided_at": "2026-10-06T10:00:00Z",
            "screening_record": "fixture-record",
        }
        write_json(approval_path, approval)
        return native, decision

    def test_short_validation_enumerates_all_but_tests_one_per_available_operator(self):
        native, decision = self.technical()
        self.assertEqual(sum(decision["sample"]["enumerated_counts"].values()), 60)
        self.assertEqual(len(native.tested), 10)
        self.assertEqual(len(decision["native_checks"]), 1)
        directory = self.project / decision["native_checks"][0]["native_evidence_directory"]
        with self.assertRaises(CosmicRayBlockedError):
            read_cosmic_dump(directory / "final-dump/stdout.log", "production/selected.py", completed=True)
        require_run_prerequisites(self.config, self.output, "development")
        with self.assertRaises(RunBlockedError):
            require_run_prerequisites(self.config, self.output, "official")
        self.assertFalse(decision["profile"]["qualified"])
        self.assertEqual(self.git.run("status", "--porcelain"), "")

    def test_final_summary_counts_shared_measurements_only_once(self):
        native, _ = self.approval()
        run_project(self.config, self.output, "official", executor=native)
        generate_report(self.config, self.output, "official")
        summary_path = self.project / "summary.json"
        summary = json.loads(summary_path.read_text())
        self.assertEqual(summary["execution"]["independent_condition_count"], 2)
        self.assertEqual(summary["execution"]["completed_repetition_count"], 6)
        alias = summary["windows"][2]
        self.assertTrue(alias["shared_measurement"])
        self.assertEqual(alias["canonical_window"], "3")
        self.assertEqual(alias["timing_seconds"], summary["windows"][1]["timing_seconds"])
        report = build_report(self.config, self.output, "official")
        independent = [item for item in report["conditions"] if item["independent_condition"]]
        self.assertEqual(summary["execution"]["conditions_duration_seconds"],
                         sum(duration for item in independent for duration in item["timing"]["raw_seconds"]))
        original = summary_path.read_bytes()
        reference = self.project / "runs/6/official/reference.json"
        data = json.loads(reference.read_text())
        write_json(reference, {**data, "canonical_window": "full"})
        with self.assertRaises(ReportBlockedError):
            generate_report(self.config, self.output, "official")
        self.assertEqual(summary_path.read_bytes(), original)

    def test_sample_tamper_and_stale_workers_block_before_collection(self):
        _, decision = self.technical()
        changed = copy.deepcopy(decision)
        changed["sample"]["selected"].pop()
        write_json(self.project / "qualification/decision.json", changed)
        with self.assertRaises(RunBlockedError):
            require_run_prerequisites(self.config, self.output, "development")
        write_json(self.project / "qualification/decision.json", decision)
        with self.assertRaises(ValueError):
            require_run_prerequisites(replace(self.config, workers=2), self.output, "development")

    def test_collection_acceptance_needs_complete_native_runs_and_shared_aliases_are_explicit(self):
        native, _ = self.approval()
        audit = audit_candidate(self.config, self.output)
        self.assertTrue(audit["collection_ready"])
        self.assertFalse(audit["profile_qualified"])
        self.assertFalse(audit["development_complete"])
        native.tested.clear()
        run_project(self.config, self.output, "official", executor=native)
        self.assertEqual(len(native.tested), 270)  # 3 * (full 60 + distinct recent 30)
        self.assertEqual(len(list(self.project.glob("runs/*/official/rep-*"))), 6)
        report = build_report(self.config, self.output, "official")
        self.assertEqual(report["independent_conditions"], ["3", "full"])
        alias = report["conditions"][2]
        self.assertTrue(alias["shared_measurement"])
        self.assertEqual(alias["canonical_window"], "3")
        self.assertEqual(alias["timing"], report["conditions"][1]["timing"])
        audit = audit_candidate(self.config, self.output)
        self.assertEqual(audit["reasons"], [])
        self.assertTrue(audit["collection_complete"])
        self.assertTrue(audit["profile_qualified"])
        self.assertFalse(audit["development_complete"])
        # Historical runs retain their raw unstable state while a derived
        # consensus is accepted only after replay against native evidence.
        from mutation_analysis.results import INSTABILITY_REASON, summarize_mutants
        for result_path in self.project.glob("runs/*/official/rep-*/result.json"):
            result = json.loads(result_path.read_text())
            records = [json.loads(line) for line in result_path.with_name("mutants.jsonl").read_text().splitlines()]
            write_json(result_path, {**result, "state": "unstable", "reason": INSTABILITY_REASON,
                                    "official_comparable": False,
                                    **summarize_mutants(records, state="unstable")})
        self.assertTrue(audit_candidate(self.config, self.output)["collection_complete"])
        reference = self.project / "runs/6/official/reference.json"
        data = json.loads(reference.read_text())
        write_json(reference, {**data, "canonical_window": "full"})
        with self.assertRaises(ReportBlockedError):
            build_report(self.config, self.output, "official")
        write_json(reference, data)
        database = self.project / "runs/full/official/rep-1/native/cosmic/session-0001/final-dump/native/output/raw/session.sqlite"
        with closing(sqlite3.connect(database)) as connection:
            connection.execute("DELETE FROM work_results WHERE job_id='job-0-0'")
            connection.commit()
        self.assertFalse(audit_candidate(self.config, self.output)["profile_qualified"])

    def test_native_timing_roundoff_is_accepted_but_larger_or_invalid_differences_block(self):
        native, _ = self.approval()
        run_project(self.config, self.output, "official", executor=native)
        prefix = self.project / "runs/full/official/rep-1"
        for filename, field in (("timing.json", "native_sum_seconds"),
                                ("result.json", "native_sum")):
            path = prefix / filename
            original = json.loads(path.read_text())
            target = original if filename == "timing.json" else original["auxiliary_durations_seconds"]
            expected = target[field]
            for value, accepted in ((expected + 4.547473508864641e-13, True),
                                    (expected + 5e-7, True),
                                    (expected + 2e-6, False), (None, False),
                                    (True, False), (float("nan"), False), (-1, False)):
                with self.subTest(filename=filename, value=value):
                    changed = copy.deepcopy(original)
                    destination = changed if filename == "timing.json" else changed["auxiliary_durations_seconds"]
                    destination[field] = value
                    write_json(path, changed)
                    audit = audit_candidate(self.config, self.output)
                    self.assertEqual(audit["collection_complete"], accepted)
                    self.assertEqual(audit["profile_qualified"], accepted)
                    write_json(path, original)

    def test_parallel_sessions_overlap_and_use_disjoint_native_directories(self):
        self.config = replace(self.config, workers=2)
        barrier = threading.Barrier(2)
        calls = []
        def execute(config, digest, session, directory, **kwargs):
            calls.append(directory)
            barrier.wait(timeout=5)
            return {"source_path": session.source_path}
        with patch("mutation_analysis.adapters.cosmic_ray.execution.execute_cosmic_session", side_effect=execute):
            result = execute_cosmic_sessions(self.config, DIGEST,
                ("production/selected.py", "production/support.py"),
                ("production/selected.py", "production/support.py"), self.root / "native")
        self.assertEqual(len(set(calls)), 2)
        self.assertEqual([item["source_path"] for item in result], ["production/selected.py", "production/support.py"])

    def test_parallel_failure_stops_scheduling_remaining_files(self):
        config = replace(self.config, workers=2)
        paths = tuple(f"production/file-{index}.py" for index in range(10))
        barrier = threading.Barrier(2)
        calls = []
        def execute(config, digest, session, directory, **kwargs):
            calls.append(session.source_path)
            barrier.wait(timeout=5)
            raise CosmicRayBlockedError("native execution failed")
        with patch("mutation_analysis.adapters.cosmic_ray.execution.execute_cosmic_session", side_effect=execute), \
                self.assertRaises(CosmicRayBlockedError):
            execute_cosmic_sessions(config, DIGEST, paths, paths, self.root / "native")
        self.assertEqual(len(calls), 2)

    def test_unittest_failfast_stops_after_first_failure_but_baseline_runs_later_tests(self):
        script = self.root / "test_failure.py"
        script.write_text("import unittest\nclass Tests(unittest.TestCase):\n"
                          " def test_a_failure(self): self.fail('expected')\n"
                          " def test_b_later(self): print('LATER_TEST_EXECUTED')\n", encoding="utf-8")
        argv = (sys.executable, "-m", "unittest", "test_failure", "-v")
        config = replace(self.config, baseline_argv=argv)
        baseline = subprocess.run(config.baseline_argv, cwd=self.root, capture_output=True, text=True, timeout=10)
        mutant = subprocess.run(config.mutation_argv, cwd=self.root, capture_output=True, text=True, timeout=10)
        self.assertEqual(baseline.returncode, 1)
        self.assertEqual(mutant.returncode, 1)
        self.assertIn("LATER_TEST_EXECUTED", baseline.stdout)
        self.assertNotIn("LATER_TEST_EXECUTED", mutant.stdout)
        self.assertIn("Ran 1 test", mutant.stderr)
        pytest = replace(config, baseline_argv=("python", "-m", "pytest", "-q", "--", "tests"))
        self.assertEqual(pytest.mutation_argv, ("python", "-m", "pytest", "-q", "-x", "--", "tests"))

    def test_git_batch_keeps_binary_blob_boundaries_and_deduplicates_objects(self):
        git = _GitRepository(self.git.repository)
        entries = git.tree_entries(self.config.anchor_sha)
        identities = [entry.object_sha for entry in entries]
        with patch.object(git, "_run", wraps=git._run) as run:
            blobs = git.blob_bytes(identities + identities)
        self.assertEqual(run.call_count, 1)
        for entry in entries:
            self.assertEqual(blobs[entry.object_sha], git.file_bytes(self.config.anchor_sha, entry.path))


@unittest.skipUnless(os.environ.get("MUTATION_OPTIMIZED_NATIVE_EVIDENCE"), "native optimization evidence not requested")
class NativeOptimizedPythonTests(unittest.TestCase):
    def test_parallel_qualification_and_full_development_preserve_native_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            git, config = python_fixture(Path(temporary))
            config = replace(config, workers=2)
            output = Path(os.environ["MUTATION_OPTIMIZED_NATIVE_EVIDENCE"])
            prepare_baseline(config, output)
            write_json(output / config.project_id / "scopes.json", scopes_document(config.project_id, build_temporal_scopes(
                config.repository_path, config.anchor_sha, config.production_roots, (), "python")))
            qualify_cosmic_ray(config, output)
            lock, _, _ = require_run_prerequisites(config, output, "development")
            self.assertEqual(lock["flow_contract"], FLOW_CONTRACT)
            run_project(config, output, "development")
            report = build_report(config, output, "development")
            self.assertEqual(report["independent_conditions"], ["3", "full"])
            self.assertEqual(git.run("status", "--porcelain"), "")
