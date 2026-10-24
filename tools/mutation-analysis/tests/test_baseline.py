from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from mutation_analysis.baseline import BaselineBlockedError, prepare_baseline, require_baseline
from mutation_analysis.cli import main
from mutation_analysis.config import load_config
from mutation_analysis.oci_executor import DockerOciExecutor
from test_history_scopes import GitFixture
from test_oci_executor import DIGEST, FakeDocker


class BaselineTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.git = GitFixture(self.root)
        self.git.write("source.py", "value = 1\n")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        self.dockerfile = self.root / "Dockerfile"
        self.dockerfile.write_text("FROM scratch\n", encoding="utf-8")
        self.data = {
            "project_id": "fixture", "language": "python",
            "repository_path": str(self.git.repository), "anchor_sha": sha,
            "production_roots": ["."], "excluded_paths": [],
            "dockerfile": str(self.dockerfile), "build_context": str(self.root),
            "container_user": "65532:65532", "baseline_argv": ["python", "-m", "unittest"],
            "baseline_timeout_seconds": 30, "mutation_timeout_seconds": 60,
            "mutant_timeout_seconds": 10,
        }
        self.config_path = self.root / "project.json"
        self.config = self.load()
        self.output = self.root / "evidence"

    def load(self):
        self.config_path.write_text(json.dumps(self.data), encoding="utf-8")
        return load_config(self.config_path)

    def prepare(self, outcome="success"):
        executor = DockerOciExecutor()
        fake = FakeDocker(outcome)
        with patch.object(executor, "_run", side_effect=fake.run):
            path = prepare_baseline(self.config, self.output, executor=executor)
        return path, fake

    def test_frozen_lock_matches_image_sha_entire_argv_profile_and_limits(self) -> None:
        path, fake = self.prepare()
        lock = require_baseline(self.config, self.output)
        self.assertEqual(lock["image_digest"], DIGEST)
        self.assertEqual(lock["anchor_sha"], self.config.anchor_sha)
        self.assertEqual(lock["baseline_argv"], ["python", "-m", "unittest"])
        self.assertFalse(lock["profile"]["qualified"])
        self.assertEqual(lock["config"]["baseline_timeout_seconds"], 30)
        self.assertEqual(lock["config"]["mutation_timeout_seconds"], 60)
        receipt = json.loads((path.parent / "baseline/receipt.json").read_text(encoding="utf-8"))
        self.assertEqual(receipt["image_digest"], lock["image_digest"])
        self.assertEqual(receipt["anchor_sha"], lock["anchor_sha"])
        self.assertEqual(receipt["argv"], lock["baseline_argv"])
        self.assertEqual(sum(call[1] == "build" for call in fake.calls), 1)
        self.assertEqual(self.git.run("status", "--porcelain"), "")
        previous = path.read_bytes()
        with self.assertRaisesRegex(BaselineBlockedError, "already exists"):
            self.prepare()
        self.assertEqual(path.read_bytes(), previous)

    def test_nonzero_timeout_and_build_failures_block_qualify_and_run(self) -> None:
        for outcome in ("nonzero", "timeout", "build-failed", "build-timeout"):
            with self.subTest(outcome=outcome):
                self.output = self.root / outcome
                with self.assertRaises(BaselineBlockedError):
                    self.prepare(outcome)
                lock = json.loads((self.output / "fixture/project.lock.json").read_text(encoding="utf-8"))
                self.assertEqual(lock["state"], "blocked")
                self.assertFalse(lock["profile"]["qualified"])
                with self.assertRaises(BaselineBlockedError):
                    require_baseline(self.config, self.output)
                for command in ("qualify", "run"):
                    argv = [command, "--config", str(self.config_path), "--output", str(self.output)]
                    if command == "run":
                        argv += ["--mode", "development"]
                    stderr = io.StringIO()
                    with redirect_stderr(stderr):
                        self.assertEqual(main(argv), 1)
                    self.assertIn("baseline prerequisite", stderr.getvalue())
                self.assertEqual(self.git.run("status", "--porcelain"), "")

    def test_missing_or_partial_native_evidence_never_passes_the_gate(self) -> None:
        with self.assertRaises(BaselineBlockedError):
            require_baseline(self.config, self.output)

        path, _ = self.prepare()
        receipt_path = path.parent / "baseline/receipt.json"
        original = receipt_path.read_bytes()
        for field in ("container_inspection", "argv", "anchor_sha", "image_digest"):
            data = json.loads(original)
            del data[field]
            receipt_path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(BaselineBlockedError):
                require_baseline(self.config, self.output)
        receipt_path.write_bytes(original)
        self.data["baseline_argv"] = ["different", "suite"]
        changed = self.load()
        with self.assertRaises(BaselineBlockedError):
            require_baseline(changed, self.output)
        (path.parent / "baseline/stdout.log").unlink()
        with self.assertRaises(BaselineBlockedError):
            require_baseline(self.config, self.output)


    def test_partial_evidence_blocks_before_lock_is_completed(self) -> None:
        executor = DockerOciExecutor()
        execute = executor.execute

        def incomplete(**kwargs):
            result = execute(**kwargs)
            (kwargs["output_dir"] / "stdout.log").unlink()
            return result

        with patch.object(executor, "_run", side_effect=FakeDocker().run), \
                patch.object(executor, "execute", side_effect=incomplete):
            with self.assertRaisesRegex(BaselineBlockedError, "logs are missing"):
                prepare_baseline(self.config, self.output, executor=executor)
        lock = json.loads((self.output / "fixture/project.lock.json").read_text(encoding="utf-8"))
        self.assertEqual(lock["state"], "blocked")

    def test_dirty_checkout_blocks_before_build(self) -> None:
        self.git.write("untracked", "data\n")
        with patch("mutation_analysis.execution.baseline.DockerOciExecutor") as executor:
            with self.assertRaises(BaselineBlockedError):
                prepare_baseline(self.config, self.output)
            executor.assert_not_called()
        lock = json.loads((self.output / "fixture/project.lock.json").read_text(encoding="utf-8"))
        self.assertEqual(lock["state"], "blocked")

    def test_java_commands_and_profiles_are_not_inferred_or_reduced(self) -> None:
        del self.data["mutant_timeout_seconds"]
        self.data.update(
            language="java", build_system="maven", build_argv=["mvn", "--offline", "test-compile"],
            class_output_paths=["target/classes"],
            pit_argv=["mvn", "--settings", "{filter}", "mutationCoverage"],
            baseline_argv=["mvn", "--offline", "test"],
        )
        self.config = self.load()
        self.prepare()
        lock = require_baseline(self.config, self.output)
        self.assertEqual(lock["profile"]["operators"], ["CONDITIONALS_BOUNDARY", "NEGATE_CONDITIONALS", "MATH"])
        self.assertEqual(lock["baseline_argv"], ["mvn", "--offline", "test"])

    def test_cli_baseline_uses_executor_and_reports_selected_not_qualified(self) -> None:
        executor = DockerOciExecutor()
        with patch.object(executor, "_run", side_effect=FakeDocker().run), \
                patch("mutation_analysis.execution.baseline.DockerOciExecutor", return_value=executor):
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                self.assertEqual(main(["baseline", "--config", str(self.config_path),
                                       "--output", str(self.output)]), 0)
        self.assertIn("not qualified", stdout.getvalue())


@unittest.skipUnless(os.environ.get("MUTATION_TEST_BASE_IMAGE"),
                     "OCI baseline proof not executed: set MUTATION_TEST_BASE_IMAGE to a cached image")
class RealBaselineTests(unittest.TestCase):
    def test_real_image_build_and_full_fixture_suite_success_failure_timeout(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            evidence = Path(os.environ.get("MUTATION_TEST_EVIDENCE", str(root / "proof"))) / "baseline"
            fixture = GitFixture(root)
            fixture.write("source.py", "value = 1\n")
            fixture.write("test_suite.py", "import unittest\nfrom source import value\n"
                          "class Suite(unittest.TestCase):\n"
                          "    def test_value(self):\n        self.assertEqual(value, 1)\n"
                          "    def test_arithmetic(self):\n        self.assertEqual(value + 1, 2)\n")
            sha = fixture.commit("2026-01-01T00:00:00Z")
            context = root / "context"
            context.mkdir()
            dockerfile = context / "Dockerfile"
            dockerfile.write_text(f"FROM {os.environ['MUTATION_TEST_BASE_IMAGE']}\n",
                                 encoding="utf-8", newline="\n")
            config_path = root / "project.json"
            base = {
                "project_id": "python-fixture", "language": "python",
                "repository_path": str(fixture.repository), "anchor_sha": sha,
                "production_roots": ["."], "excluded_paths": ["test_suite.py"],
                "dockerfile": str(dockerfile), "build_context": str(context),
                "container_user": "65532:65532", "baseline_argv": ["python", "-m", "unittest", "discover", "-v"],
                "baseline_timeout_seconds": 30, "mutation_timeout_seconds": 60,
                "mutant_timeout_seconds": 10,
            }
            for condition in ("success", "failure", "timeout"):
                data = dict(base)
                if condition == "failure":
                    fixture.write("test_suite.py", "import unittest\n"
                                  "class Suite(unittest.TestCase):\n"
                                  "    def test_failure(self):\n        self.fail('native suite failure')\n")
                    data["anchor_sha"] = fixture.commit("2026-01-02T00:00:00Z")
                elif condition == "timeout":
                    fixture.write("test_suite.py", "import unittest, time\n"
                                  "class Suite(unittest.TestCase):\n"
                                  "    def test_slow(self):\n        time.sleep(20)\n")
                    data["anchor_sha"] = fixture.commit("2026-01-03T00:00:00Z")
                    data["baseline_timeout_seconds"] = 2
                config_path.write_text(json.dumps(data), encoding="utf-8")
                config = load_config(config_path)
                output = evidence / condition
                before = {p.relative_to(fixture.repository).as_posix(): p.read_bytes()
                          for p in fixture.repository.glob("*.py")}
                if condition == "success":
                    prepare_baseline(config, output)
                    lock = require_baseline(config, output)
                    self.assertFalse(lock["profile"]["qualified"])
                    self.assertIn("Ran 2 tests", (output / "python-fixture/baseline/stderr.log").read_text(encoding="utf-8"))
                else:
                    with self.assertRaises(BaselineBlockedError):
                        prepare_baseline(config, output)
                    with self.assertRaises(BaselineBlockedError):
                        require_baseline(config, output)
                    receipt = json.loads((output / "python-fixture/baseline/receipt.json").read_text(encoding="utf-8"))
                    self.assertEqual(receipt["timed_out"], condition == "timeout")
                after = {p.relative_to(fixture.repository).as_posix(): p.read_bytes()
                         for p in fixture.repository.glob("*.py")}
                self.assertEqual(before, after)
                self.assertEqual(fixture.run("status", "--porcelain"), "")


if __name__ == "__main__":
    unittest.main()
