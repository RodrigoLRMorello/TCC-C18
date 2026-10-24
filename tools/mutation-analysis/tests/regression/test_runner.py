from __future__ import annotations

from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT

from support.runner import write_json, write_session, FixturePitExecutor, RunnerFixture

import copy
import io
import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing, redirect_stderr, redirect_stdout
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

from mutation_analysis.baseline import normalized_config, prepare_baseline
from mutation_analysis.cli import main
from mutation_analysis.config import ProjectConfig
from mutation_analysis.cosmic_timeout import TIMEOUT_CONTRACT, observer_digest
from mutation_analysis.history_scopes import build_temporal_scopes, scopes_document
from mutation_analysis.oci_executor import DockerOciExecutor, NativeExecution
from mutation_analysis.runner import RunBlockedError, require_run_prerequisites, run_project
from support.cosmic_ray import dump_record
from support.cosmic_timeout import write_events
from support.history_scopes import GitFixture
from support.oci_executor import DIGEST, FakeDocker
from support.pit import mutation_xml
from support.python_mapping import python_fixture








class RunnerTests(RunnerFixture):




    def test_prerequisites_allow_development_but_never_qualify_fixture_or_official_python(self):
        self.qualification()
        lock, scopes, mapping = require_run_prerequisites(self.config, self.output, "development")
        self.assertFalse(lock["profile"]["qualified"])
        self.assertEqual(scopes, self.scopes)
        self.assertEqual(mapping, {})
        with self.assertRaisesRegex(RunBlockedError, "research-qualified"):
            require_run_prerequisites(self.config, self.output, "official")
        self.assertFalse((self.project / "runs").exists())

    def test_changed_scope_sha_image_version_profile_or_native_evidence_blocks_before_process(self):
        decision = self.qualification()
        malformed = copy.deepcopy(decision)
        del malformed["native_checks"][0]["session_path"]
        write_json(self.project / "qualification/decision.json", malformed)
        with self.assertRaisesRegex(RunBlockedError, "partial or malformed"):
            require_run_prerequisites(self.config, self.output, "development")

        for field, value in (("state", "blocked"), ("anchor_sha", "b" * 40),
                             ("image_digest", "sha256:" + "b" * 64), ("tool_version", "8.8.0"),
                             ("native_checks", []), ("profile", {**self.profile, "operators": []})):
            write_json(self.project / "qualification/decision.json", {**decision, field: value})
            with self.subTest(field=field), self.assertRaises(RunBlockedError):
                require_run_prerequisites(self.config, self.output, "development")
        write_json(self.project / "qualification/decision.json", decision)
        changed = copy.deepcopy(self.scopes)
        changed["windows"]["3"]["files"] = []
        write_json(self.project / "scopes.json", changed)
        with self.assertRaisesRegex(RunBlockedError, "canonical Git history"):
            require_run_prerequisites(self.config, self.output, "development")
        write_json(self.project / "scopes.json", self.scopes)
        receipt = self.project / decision["native_checks"][0]["native_evidence_directory"] / "exec/receipt.json"
        data = json.loads(receipt.read_text())
        write_json(receipt, {**data, "timed_out": True})
        with self.assertRaisesRegex(RunBlockedError, "receipt"):
            require_run_prerequisites(self.config, self.output, "development")

    def test_qualified_flag_without_responsible_approval_never_opens_official_gate(self):
        decision = self.qualification()
        # Synthetic gate input in a temporary directory, never research qualification.
        decision["profile"] = {**self.profile, "qualified": True}
        write_json(self.project / "qualification/profile.json", decision["profile"])
        write_json(self.project / "qualification/decision.json", decision)
        with self.assertRaisesRegex(RunBlockedError, "responsible approval"):
            require_run_prerequisites(self.config, self.output, "official")
        self.assertFalse((self.project / "runs").exists())

    def test_responsible_approval_is_separate_and_cannot_bypass_native_audit(self):
        from support.research_approval import write_approval

        self.config = replace(self.config, screening_reference=self.root / "screening.csv",
                              research_approval=self.root / "approval.json")
        self.config.screening_reference.write_text("synthetic individual row\n", encoding="utf-8")
        self.lock["config"] = normalized_config(self.config)
        self.qualification()
        with self.assertRaisesRegex(RunBlockedError, "approval"):
            require_run_prerequisites(self.config, self.output, "official")
        approval = write_approval(self.config, self.project, self.lock)
        before = {path: path.read_bytes() for path in self.project.rglob("*") if path.is_file()}
        effective, _, _ = require_run_prerequisites(self.config, self.output, "official")
        self.assertTrue(effective["profile"]["qualified"])
        self.assertEqual(effective["research_approval"], approval)
        self.assertEqual(before, {path: path.read_bytes() for path in before})
        self.assertFalse(json.loads((self.project / "qualification/profile.json").read_text())["qualified"])
        decision = json.loads((self.project / "qualification/decision.json").read_text())
        check = decision["native_checks"][0]
        (self.project / check["native_evidence_directory"] / check["test_events_path"]).unlink()
        with self.assertRaisesRegex(RunBlockedError, "structured timeout evidence is missing"):
            require_run_prerequisites(self.config, self.output, "official")
        self.assertFalse((self.project / "runs").exists())

    def test_official_inputs_preserve_explicit_synthetic_approval_without_editing_native_decision(self):
        from support.research_approval import write_approval

        self.config = replace(self.config, screening_reference=self.root / "screening.csv",
                              research_approval=self.root / "approval.json")
        self.config.screening_reference.write_text("synthetic individual row\n", encoding="utf-8")
        self.lock["config"] = normalized_config(self.config)
        self.qualification()
        approval = write_approval(self.config, self.project, self.lock)
        before = {path: path.read_bytes() for path in self.project.rglob("*") if path.is_file()}

        def execute(config, digest, paths, eligible, directory, **kwargs):
            return tuple(write_session(directory / f"session-{index:04d}", source)
                         for index, source in enumerate(sorted(paths), 1))

        with patch("mutation_analysis.execution.conditions.execute_cosmic_sessions", side_effect=execute):
            run_project(self.config, self.output, "official")
        inputs = list(self.project.glob("runs/*/official/rep-*/input.json"))
        self.assertEqual(len(inputs), 15)
        self.assertTrue(all(json.loads(path.read_text())["research_approval"] == approval for path in inputs))
        self.assertEqual(before, {path: path.read_bytes() for path in before})

    def test_python_five_conditions_order_only_files_change_and_duration_is_init_plus_exec(self):
        self.qualification()
        seen = []

        def execute(config, digest, paths, eligible, directory, **kwargs):
            seen.append((config, digest, paths, eligible, directory))
            input_path = directory.parent.parent / "input.json"
            self.assertTrue(input_path.is_file())
            return tuple(write_session(directory / f"session-{index:04d}", path)
                         for index, path in enumerate(sorted(paths), 1))

        with patch("mutation_analysis.execution.conditions.execute_cosmic_sessions", side_effect=execute):
            run_project(self.config, self.output, "development")
        self.assertEqual([item[4].parents[2].parent.name for item in seen], ["full", "3", "6", "9", "12"])
        self.assertTrue(all(item[0] == self.config and item[1] == DIGEST for item in seen))
        self.assertEqual(seen[0][2], ("production/selected.py", "production/support.py"))
        self.assertTrue(all(item[2] == ("production/selected.py",) for item in seen[1:]))
        results = self.results("development")
        self.assertEqual(len(results), 5)
        for result in results:
            self.assertEqual(result["state"], "complete")
            self.assertEqual(result["duration_seconds"], 10.0 if result["window"] == "full" else 5.0)
            self.assertFalse(result["official_comparable"])
            self.assertEqual(result["status_limitations"], [])
        first = (self.project / "runs/full/development/rep-1/input.json").read_bytes()
        with self.assertRaisesRegex(RunBlockedError, "already exists"):
            run_project(self.config, self.output, "development")
        self.assertEqual(first, (self.project / "runs/full/development/rep-1/input.json").read_bytes())

    def test_official_three_independent_directories_and_exact_pit_filters(self):
        config, lock, scopes, mapping = self.java()
        executor = FixturePitExecutor(config)
        with patch("mutation_analysis.execution.runner.require_run_prerequisites", return_value=(lock, scopes, mapping)):
            run_project(config, self.output, "official", executor=executor)
        self.assertEqual(len(executor.calls), 15)
        self.assertEqual(len({call["output_dir"] for call in executor.calls}), 15)
        self.assertEqual([call["output_dir"].parents[4].name for call in executor.calls],
                         [window for window in ("full", "3", "6", "9", "12") for _ in range(3)])
        filters = []
        for call in executor.calls:
            self.assertEqual(call["image_digest"], DIGEST)
            self.assertEqual(call["checkout_path"], config.repository_path)
            self.assertEqual(call["argv"], ("mvn", "--settings", "/input/filter", "mutationCoverage"))
            self.assertEqual(call["timeout"], config.mutation_timeout_seconds)
            tree = ElementTree.parse(call["input_files"]["filter"])
            properties = {item.tag: item.text for item in tree.findall("./profiles/profile/properties/*")}
            filters.append(properties.pop("targetClasses"))
            properties.pop("pitest.targetClasses")
            self.assertEqual(properties, {item.tag: item.text for item in ElementTree.parse(
                executor.calls[0]["input_files"]["filter"]
            ).findall("./profiles/profile/properties/*") if item.tag not in {"targetClasses", "pitest.targetClasses"}})
        self.assertEqual(filters[:3], ["a.Foo,a.Foo$Inner,b.Foo"] * 3)
        self.assertEqual(filters[3:], ["a.Foo,a.Foo$Inner"] * 12)
        self.assertTrue(all(result["official_comparable"] for result in self.results("official")))
        self.assertTrue(all(result["duration_seconds"] == 19.0 for result in self.results("official")))

    def test_empty_scope_has_one_marker_no_native_process_or_fictitious_time(self):
        config, lock, scopes, mapping = self.java()
        for window in ("3", "6", "9", "12"):
            scopes["windows"][window]["files"] = []
        executor = FixturePitExecutor(config)
        with patch("mutation_analysis.execution.runner.require_run_prerequisites", return_value=(lock, scopes, mapping)):
            run_project(config, self.output, "official", executor=executor)
        self.assertEqual(len(executor.calls), 3)
        self.assertEqual(len(self.results("official")), 7)
        for result in self.results("official"):
            if result["window"] != "full":
                self.assertEqual(result["state"], "empty-scope")
                self.assertIsNone(result["raw_score"])
                self.assertIsNone(result["duration_seconds"])
                self.assertIsNone(result["native_evidence_directory"])
                self.assertFalse(result["official_comparable"])

    def test_command_timeout_nonzero_and_interruption_preserve_evidence_and_refuse_resume(self):
        config, lock, scopes, mapping = self.java()
        for index, failure in enumerate((("timeout", None, True), ("blocked", 7, False), "interrupt")):
            output = self.root / f"failure-{index}"
            project = output / config.project_id
            write_json(project / "qualification/decision.json", {
                "native_checks": [{"window": "full", "stage": "mutation", "target_tests": ["^tests.*$"]}],
            })
            executor = FixturePitExecutor(config, failure=None if failure == "interrupt" else failure)
            original = executor.execute

            def interrupt(**kwargs):
                original(**kwargs)
                raise KeyboardInterrupt

            if failure == "interrupt":
                executor.execute = interrupt
            with patch("mutation_analysis.execution.runner.require_run_prerequisites", return_value=(lock, scopes, mapping)):
                with self.assertRaises(RunBlockedError):
                    run_project(config, output, "development", executor=executor)
                directory = project / "runs/full/development/rep-1"
                result = json.loads((directory / "result.json").read_text())
                self.assertEqual(result["state"], "incomplete")
                self.assertIsNone(result["counts"])
                self.assertIsNone(result["raw_score"])
                self.assertIsNone(result["duration_seconds"])
                self.assertTrue((directory / "native/pit/execution/receipt.json").is_file())
                self.assertTrue((directory / "native/pit/execution/stdout.log").is_file())
                before = (directory / "input.json").read_bytes()
                with self.assertRaisesRegex(RunBlockedError, "cannot be resumed"):
                    run_project(config, output, "development", executor=executor)
                self.assertEqual(before, (directory / "input.json").read_bytes())

    def test_missing_identity_or_changed_status_marks_all_three_unstable_without_score(self):
        config, lock, scopes, mapping = self.java()
        for difference in ("missing", "status"):
            output = self.root / difference
            project = output / config.project_id
            write_json(project / "qualification/decision.json", {
                "native_checks": [{"window": "full", "stage": "mutation", "target_tests": ["^tests.*$"]}],
            })
            executor = FixturePitExecutor(config, unstable=difference)
            with patch("mutation_analysis.execution.runner.require_run_prerequisites", return_value=(lock, scopes, mapping)):
                if difference == "missing":
                    with self.assertRaisesRegex(RunBlockedError, "non-comparable"):
                        run_project(config, output, "official", executor=executor)
                else:
                    run_project(config, output, "official", executor=executor)
            for path in project.glob("runs/*/official/rep-*/result.json"):
                result = json.loads(path.read_text())
                self.assertEqual(result["state"], "unstable")
                self.assertFalse(result["official_comparable"])
                self.assertIsNone(result["raw_score"])

    def test_cli_official_failure_is_nonzero_and_starts_no_execution(self):
        self.qualification()
        config_path = self.root / "config.json"
        write_json(config_path, {name: value for name, value in normalized_config(self.config).items()
                                 if value is not None})
        with redirect_stderr(io.StringIO()) as stderr:
            status = main(["run", "--config", str(config_path), "--output", str(self.output), "--mode", "official"])
        self.assertEqual(status, 1)
        self.assertIn("research-qualified", stderr.getvalue())
        self.assertFalse((self.project / "runs").exists())

    def test_real_executor_boundary_publishes_interrupted_receipt_and_cleans_copy(self):
        fake = FakeDocker()
        executor = DockerOciExecutor()
        output = self.root / "interrupted-executor"

        def interrupt(argv, **kwargs):
            result = fake.run(argv, **kwargs)
            if argv[1] == "start":
                container = fake.containers[argv[-1]]
                create = container["argv"]
                if create[create.index("--entrypoint") + 1] != "/bin/sh":
                    raise KeyboardInterrupt
            return result

        with patch.object(executor, "_run", side_effect=interrupt), self.assertRaises(KeyboardInterrupt):
            executor.execute(image_digest=DIGEST, checkout_path=self.config.repository_path,
                             argv=("python", "test.py"), timeout=30, input_files={},
                             capture_paths=(), output_dir=output)
        receipt = json.loads((output / "receipt.json").read_text())
        self.assertEqual(receipt["state"], "blocked")
        self.assertTrue(receipt["interrupted"])
        self.assertFalse(receipt["timed_out"])
        self.assertTrue((output / "stdout.log").is_file())
        self.assertTrue((output / "native/output/raw/result.txt").is_file())
        self.assertEqual(fake.containers, {})
        self.assertEqual(self.git.run("status", "--porcelain"), "")
