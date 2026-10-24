from __future__ import annotations

import ast
import copy
import io
import json
import os
import shlex
import sqlite3
import tempfile
import tomllib
import unittest
from contextlib import closing, redirect_stderr
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from mutation_analysis.artifacts import ImmutableArtifactError
from mutation_analysis.baseline import normalized_config, prepare_baseline
from mutation_analysis.cli import main
from mutation_analysis.cosmic_ray import (
    CosmicRayBlockedError, audit_cosmic_dumps, audit_cosmic_sqlite,
    execute_cosmic_session, execute_cosmic_sessions, materialize_cosmic_adapter,
    materialize_cosmic_config, qualify_cosmic_ray, read_cosmic_dump, require_supported_profile,
)
from mutation_analysis.oci_executor import DockerOciExecutor, NativeExecution
from mutation_analysis.profiles import load_profile
from mutation_analysis.python_mapping import PythonSession
from test_oci_executor import DIGEST, FakeDocker
from test_python_mapping import python_fixture


SOURCE = "production/selected.py"


def dump_record(job="job-1", *, completed=False):
    return [{"job_id": job, "mutations": [{
        "module_path": SOURCE, "operator_name": load_profile("python").operators[0],
        "operator_args": {}, "occurrence": 0, "start_pos": [7, 11], "end_pos": [7, 12],
        "definition_name": "less",
    }]}, {"worker_outcome": "normal", "test_outcome": "killed", "output": "", "diff": "native diff"}
        if completed else None]


class CosmicRayTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.git, self.config = python_fixture(self.root)

    def write_dump(self, name, records):
        path = self.root / name
        path.write_text("".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")
        return path

    def test_toml_exact_ten_ids_full_suite_shlex_timeout_and_local_distributor(self):
        config = replace(self.config, baseline_argv=("python", "test script.py", "--name", "a'b"))
        path = materialize_cosmic_config(config, PythonSession(SOURCE, "session-0001"), self.root)
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["mutation-analysis"]["selected-operators"], list(config.profile.operators))
        self.assertEqual(data["cosmic-ray"]["operators"], {})
        self.assertEqual(data["cosmic-ray"]["module-path"], SOURCE)
        self.assertEqual(data["cosmic-ray"]["timeout"], 10)
        self.assertEqual(data["cosmic-ray"]["distributor"], {"name": "local"})
        self.assertEqual(shlex.split(data["cosmic-ray"]["test-command"]), list(config.baseline_argv))
        original = path.read_bytes()
        with self.assertRaises(ImmutableArtifactError):
            materialize_cosmic_config(config, PythonSession(SOURCE, "session-0001"), self.root)
        self.assertEqual(path.read_bytes(), original)

    def test_catalog_accepts_extra_installed_ids_but_missing_version_or_arguments_block(self):
        capabilities = {"version": "8.7.0", "operators": [*self.config.profile.operators, "core/AddNot"],
                        "operator_arguments": {name: [] for name in self.config.profile.operators}}
        require_supported_profile(capabilities)
        for field, value in (("version", "8.6.0"), ("operators", []),
                             ("operator_arguments", {self.config.profile.operators[0]: ["cause_variable"]})):
            with self.subTest(field=field), self.assertRaises(CosmicRayBlockedError):
                require_supported_profile({**capabilities, field: value})

    def test_adapter_is_preserved_and_uses_native_registry_before_init_without_force(self):
        path = materialize_cosmic_adapter(self.root)
        source = path.read_text(encoding="utf-8")
        compile(source, str(path), "exec")
        self.assertIn("OPERATOR_PROVIDERS", source)
        self.assertNotIn("--force", source)
        self.assertNotIn("cr-filter", source)
        with self.assertRaises(ImmutableArtifactError):
            materialize_cosmic_adapter(self.root)

    def test_sample_distributor_forwards_native_callback_and_filters_only_selected_jobs(self):
        path = materialize_cosmic_adapter(self.root)
        tree = ast.parse(path.read_text(encoding="utf-8"))
        wrapper = next(node for node in ast.walk(tree)
                       if isinstance(node, ast.FunctionDef) and node.name == "selected_call")
        distributor = object()
        options = {"native-option": "unchanged"}
        pending = [SimpleNamespace(job_id=f"job-{index}") for index in range(4)]
        callback = Mock()
        result = object()

        def observed_call(instance, pending_work, command, limit, distributor_config, on_task_complete):
            self.assertIs(instance, distributor)
            self.assertEqual(command, "python -m pytest -x")
            self.assertEqual(limit, 600)
            self.assertIs(distributor_config, options)
            self.assertIs(on_task_complete, callback)
            for work in pending_work:
                on_task_complete(work.job_id, work)
            return result

        native_arguments = ("python -m pytest -x", 600, options)
        calls = (
            ("positional", (*native_arguments, callback), {}),
            ("keyword-callback", native_arguments, {"on_task_complete": callback}),
            ("all-keywords", (), {"command": native_arguments[0], "limit": 600,
                                  "distributor_config": options, "on_task_complete": callback}),
        )
        for selected in ({"job-1", "job-3"}, set()):
            namespace = {"selected": selected, "observed_call": observed_call}
            exec(compile(ast.Module(body=[wrapper], type_ignores=[]), str(path), "exec"), namespace)
            for style, args, kwargs in calls:
                with self.subTest(style=style, selected=selected):
                    callback.reset_mock()
                    returned = namespace["selected_call"](distributor, iter(pending), *args, **kwargs)
                    self.assertIs(returned, result)
                    self.assertEqual(callback.call_args_list,
                                     [((work.job_id, work), {}) for work in pending if work.job_id in selected])

    def test_empty_scope_does_not_materialize_or_execute(self):
        executor = Mock()
        output = self.root / "empty"
        self.assertEqual(execute_cosmic_sessions(self.config, DIGEST, (), (SOURCE,), output, executor=executor), ())
        executor.execute.assert_not_called()
        self.assertFalse(output.exists())

    def test_initial_final_job_set_is_equal_and_native_order_is_irrelevant(self):
        initial = [dump_record("job-1"), dump_record("job-2")]
        initial[1][0]["mutations"][0]["occurrence"] = 1
        final = copy.deepcopy(initial)
        for record in final:
            record[1] = dump_record(completed=True)[1]
        self.assertEqual(audit_cosmic_dumps(self.write_dump("initial", initial),
                                          self.write_dump("final", list(reversed(final))), SOURCE), 2)

    def test_pending_duplicate_missing_changed_and_extra_final_records_block(self):
        initial = self.write_dump("initial", [dump_record()])
        duplicate = [dump_record(completed=True), dump_record("job-2", completed=True)]
        changed = dump_record(completed=True)
        changed[0]["mutations"][0]["occurrence"] = 2
        extra = copy.deepcopy(duplicate)
        extra[1][0]["mutations"][0]["occurrence"] = 1
        for records in ([dump_record()], [dump_record(completed=True)] * 2, [], [changed], duplicate, extra):
            with self.subTest(records=records), self.assertRaises(CosmicRayBlockedError):
                audit_cosmic_dumps(initial, self.write_dump("final", records), SOURCE)

    def test_external_source_operator_arguments_positions_partial_and_unknown_status_block(self):
        for field, value in (("module_path", "production/support.py"), ("operator_name", "core/AddNot"),
                             ("operator_args", {"cause_variable": "x"}), ("occurrence", -1),
                             ("start_pos", [1, -1]), ("end_pos", [1, 0])):
            record = dump_record(completed=True)
            record[0]["mutations"][0][field] = value
            with self.subTest(field=field), self.assertRaises(CosmicRayBlockedError):
                read_cosmic_dump(self.write_dump("dump", [record]), SOURCE, completed=True)
        for result in ({}, {"worker_outcome": "unknown", "test_outcome": "killed"},
                       {"worker_outcome": "normal", "test_outcome": None},
                       {"worker_outcome": "normal", "test_outcome": "timeout"}):
            record = dump_record(completed=True)
            record[1] = result
            with self.subTest(result=result), self.assertRaises(CosmicRayBlockedError):
                read_cosmic_dump(self.write_dump("dump", [record]), SOURCE, completed=True)
        duplicate_fields = json.dumps(dump_record(completed=True)).replace('"job_id": "job-1"',
                                                                         '"job_id": "job-1", "job_id": "job-2"')
        for data in ('[{}', '[{}, null]', '{}', duplicate_fields):
            path = self.root / "dump"
            path.write_text(data, encoding="utf-8")
            with self.assertRaises(CosmicRayBlockedError):
                read_cosmic_dump(path, SOURCE, completed=True)

    def test_sqlite_corruption_and_missing_database_block(self):
        dump = self.write_dump("dump", [dump_record()])
        path = self.root / "session.sqlite"
        with self.assertRaises(CosmicRayBlockedError):
            audit_cosmic_sqlite(path, dump, SOURCE, completed=False)
        path.write_bytes(b"truncated SQLite")
        with self.assertRaises(CosmicRayBlockedError):
            audit_cosmic_sqlite(path, dump, SOURCE, completed=False)

    def test_timeout_nonzero_and_missing_sessions_preserve_receipts_and_stop(self):
        for state, exit_code, timeout in (("blocked", 1, False), ("blocked", None, True),
                                          ("completed", 0, False)):
            executor = Mock()

            def execute(**kwargs):
                directory = kwargs["output_dir"]
                directory.mkdir(parents=True)
                (directory / "receipt.json").write_text(json.dumps({"state": state, "timed_out": timeout}))
                (directory / "stdout.log").write_text("\n".join(self.config.profile.operators) + "\n")
                return NativeExecution(DIGEST, state, exit_code, timeout, 0.1, directory / "receipt.json")

            executor.execute.side_effect = execute
            output = self.root / f"failure-{state}-{timeout}"
            with self.subTest(state=state, timeout=timeout), self.assertRaises(CosmicRayBlockedError):
                execute_cosmic_session(self.config, DIGEST, PythonSession(SOURCE, "session-0001"),
                                       output, executor=executor)
            self.assertTrue((output / "operators/receipt.json").is_file())
            self.assertLessEqual(executor.execute.call_count, 2)

    def test_qualification_failure_records_blocked_decision_and_cli_returns_nonzero(self):
        output = self.root / "output"
        executor = DockerOciExecutor()
        with patch.object(executor, "_run", side_effect=FakeDocker().run):
            prepare_baseline(self.config, output, executor=executor)
        with patch("mutation_analysis.execution.qualification.probe_cosmic_ray", side_effect=CosmicRayBlockedError("native failure")):
            with self.assertRaises(CosmicRayBlockedError):
                qualify_cosmic_ray(self.config, output)
        decision = json.loads((output / self.config.project_id / "qualification/decision.json").read_text())
        self.assertEqual(decision["state"], "blocked")
        self.assertFalse(decision["profile"]["qualified"])
        config_path = self.root / "config.json"
        values = {key: value for key, value in normalized_config(self.config).items() if value is not None}
        config_path.write_text(json.dumps(values))
        with redirect_stderr(io.StringIO()), patch("mutation_analysis.cli.qualify_cosmic_ray",
                                                 side_effect=CosmicRayBlockedError("native failure")):
            self.assertEqual(main(["qualify", "--config", str(config_path), "--output", str(output)]), 1)


@unittest.skipUnless(os.environ.get("MUTATION_COSMIC_NATIVE_EVIDENCE"),
                     "native Cosmic Ray proof not executed: set MUTATION_COSMIC_NATIVE_EVIDENCE")
class RealCosmicRayTests(unittest.TestCase):
    def test_native_exact_file_all_ten_full_suite_sqlite_dumps_and_cli(self):
        with tempfile.TemporaryDirectory() as temporary:
            git, config = python_fixture(Path(temporary))
            output = Path(os.environ["MUTATION_COSMIC_NATIVE_EVIDENCE"]).resolve()
            prepare_baseline(config, output)
            config_path = Path(temporary) / "config.json"
            values = {key: value for key, value in normalized_config(config).items() if value is not None}
            config_path.write_text(json.dumps(values), encoding="utf-8")
            self.assertEqual(main(["qualify", "--config", str(config_path), "--output", str(output)]), 0)
            root = output / config.project_id
            decision = json.loads((root / "qualification/decision.json").read_text(encoding="utf-8"))
            self.assertEqual(decision["state"], "complete")
            self.assertFalse(decision["profile"]["qualified"])
            self.assertEqual(decision["tool_version"], "8.7.0")
            self.assertEqual(decision["native_catalog_count"], 213)
            checks = decision["native_checks"]
            self.assertEqual([item["source_path"] for item in checks], [SOURCE])
            self.assertEqual(checks[0]["mutation_count"], 10)
            self.assertTrue(all(check["audit_duration_seconds"] >= 0 for check in checks))
            self.assertTrue(all(item["opportunity_count"] == 1 and item["executed_count"] == 1
                                for item in checks[0]["operator_observations"]))
            self.assertEqual(decision["sample"]["enumerated_counts"]["production/support.py"], 1)
            self.assertEqual(len(decision["sample"]["selected"]), 10)
            restricted = execute_cosmic_sessions(
                config, decision["image_digest"], (SOURCE,), (SOURCE, "production/support.py"),
                root / "qualification/native/restricted",
            )
            self.assertEqual(len(restricted), 1)
            self.assertEqual(restricted[0]["mutation_count"], 10)
            self.assertEqual(restricted[0]["adapter_sha256"], decision["adapter_sha256"])
            for check in (*checks, *restricted):
                self.assertEqual(check["duration_seconds"], check["stage_durations_seconds"]["init"]
                                 + check["stage_durations_seconds"]["exec"])
            full_dir = root / "qualification/native/sessions/session-0001"
            selected_dir = root / "qualification/native/restricted/session-0001"
            initial = read_cosmic_dump(selected_dir / "initial-dump/stdout.log", SOURCE, completed=False)
            self.assertEqual({mutation["module_path"] for mutation, _ in initial.values()}, {SOURCE})
            self.assertEqual({mutation["operator_name"] for mutation, _ in initial.values()}, set(config.profile.operators))
            full = read_cosmic_dump(full_dir / "final-dump/stdout.log", SOURCE, completed=True, allow_pending=True)
            selected = read_cosmic_dump(selected_dir / "final-dump/stdout.log", SOURCE, completed=True)
            self.assertEqual(sorted(json.dumps(item[0], sort_keys=True) for item in full.values()),
                             sorted(json.dumps(item[0], sort_keys=True) for item in selected.values()))
            self.assertTrue(all(result["test_outcome"] == "killed" and result["diff"] for _, result in selected.values()))
            baseline = (root / "baseline/stderr.log").read_text(encoding="utf-8")
            self.assertIn("Ran 4 tests", baseline)
            self.assertIn("test_imported_unselected_production", baseline)
            self.assertIn("OK", baseline)
            empty_dir = root / "qualification/native/empty"
            self.assertEqual(execute_cosmic_sessions(config, decision["image_digest"], (), (SOURCE,), empty_dir), ())
            self.assertFalse(empty_dir.exists())
            self.assertEqual(git.run("status", "--porcelain"), "")
            # Preserve the literal original-plan failure without changing the successful adapter sessions.
            original = selected_dir / "original-plan"
            original.mkdir()
            toml = '[cosmic-ray]\nmodule-path = "production/selected.py"\n' + '[cosmic-ray.operators]\n'
            toml += "".join(json.dumps(name) + " = [{}]\n" for name in config.profile.operators)
            config_file = original / "config.toml"
            config_file.write_text(toml, encoding="utf-8")
            failed = DockerOciExecutor().execute(
                image_digest=decision["image_digest"], checkout_path=git.repository,
                argv=("cosmic-ray", "init", "/input/config.toml", "/output/raw/session.sqlite"),
                cwd=".", env={}, timeout=60, input_files={"config.toml": config_file},
                capture_paths=(), output_dir=original / "execution",
            )
            self.assertEqual(failed.state, "blocked")
            self.assertNotEqual(failed.native_exit_code, 0)
            self.assertIn("accepts no arguments", (original / "execution/stderr.log").read_text(encoding="utf-8"))
            # A native DB result tamper must be detected against the preserved dump.
            native_db = selected_dir / "final-dump/native/output/raw/session.sqlite"
            copied = Path(temporary) / "changed.sqlite"
            copied.write_bytes(native_db.read_bytes())
            with closing(sqlite3.connect(copied)) as database:
                database.execute("DELETE FROM work_results WHERE job_id = (SELECT job_id FROM work_results LIMIT 1)")
                database.commit()
            with self.assertRaises(CosmicRayBlockedError):
                audit_cosmic_sqlite(copied, selected_dir / "final-dump/stdout.log", SOURCE, completed=True)
