from __future__ import annotations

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
from test_cosmic_ray import dump_record
from test_cosmic_timeout import write_events
from test_history_scopes import GitFixture
from test_oci_executor import DIGEST, FakeDocker
from test_pit import mutation_xml
from test_python_mapping import python_fixture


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


class RunnerTests(unittest.TestCase):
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
        from test_research_approval import write_approval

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
        from test_research_approval import write_approval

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


@unittest.skipUnless(os.environ.get("MUTATION_RUNNER_EVIDENCE"),
                     "set MUTATION_RUNNER_EVIDENCE for actual fixture development runs")
class NativeRunnerTests(unittest.TestCase):
    def test_native_python_development_cli_five_conditions(self):
        self.prove("python")

    def test_native_maven_development_cli_five_conditions(self):
        self.prove("maven")

    def prove(self, language):
        from mutation_analysis.cosmic_ray import qualify_cosmic_ray
        from mutation_analysis.pit import qualify_pit

        with tempfile.TemporaryDirectory() as temporary:
            if language == "python":
                git, config = python_fixture(Path(temporary))
            else:
                git = GitFixture(Path(temporary))
                fixture = (Path(__file__).parent / "fixtures/java-maven").resolve()
                for path in sorted(fixture.rglob("*")):
                    if path.is_file():
                        git.write(path.relative_to(fixture).as_posix(), path.read_text(encoding="utf-8"))
                git.commit("2024-01-01T00:00:00Z")
                source = "src/main/java/a/Foo.java"
                git.write(source, (git.repository / source).read_text() + "\n")
                sha = git.commit("2026-01-01T00:00:00Z")
                command = ("mvn", "--offline", "-Dmaven.repo.local=/opt/mutation-m2")
                config = ProjectConfig("java-maven-fixture", "java", git.repository, sha, ("src/main/java",), (),
                                       fixture / "Dockerfile", fixture, "65532:65532", (*command, "test"), 180, 300,
                                       "maven", (*command, "test-compile"), ("target/classes",),
                                       (*command, "--settings", "{filter}", "test-compile",
                                        "org.pitest:pitest-maven:1.24.0:mutationCoverage"))
            output = Path(os.environ["MUTATION_RUNNER_EVIDENCE"]) / language
            config_path = output / "fixture-config.json"
            write_json(config_path, {name: value for name, value in normalized_config(config).items()
                                     if value is not None})
            original = {path.relative_to(git.repository).as_posix(): path.read_bytes()
                        for path in git.repository.rglob("*") if path.is_file() and ".git" not in path.parts}
            prepare_baseline(config, output)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["scopes", "--config", str(config_path), "--output", str(output)]), 0)
            (qualify_cosmic_ray if language == "python" else qualify_pit)(config, output)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["run", "--config", str(config_path), "--output", str(output),
                                       "--mode", "development"]), 0)
            project = output / config.project_id
            decision = json.loads((project / "qualification/decision.json").read_text())
            self.assertFalse(decision["profile"]["qualified"])
            from mutation_analysis.qualification import resolve_window
            scopes = json.loads((project / "scopes.json").read_text())
            for window in ("full", "3", "6", "9", "12"):
                canonical = resolve_window(project, scopes, window, "development")
                result = json.loads((project / f"runs/{canonical}/development/rep-1/result.json").read_text())
                self.assertEqual(result["state"], "complete")
                self.assertGreater(result["counts"]["generated"], 0)
                self.assertGreater(result["duration_seconds"], 0)
                self.assertFalse(result["official_comparable"])
            with self.assertRaises(RunBlockedError):
                run_project(config, output, "official")
            self.assertEqual(git.run("status", "--porcelain"), "")
            self.assertEqual(original, {path.relative_to(git.repository).as_posix(): path.read_bytes()
                                       for path in git.repository.rglob("*") if path.is_file() and ".git" not in path.parts})
