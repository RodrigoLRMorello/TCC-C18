from __future__ import annotations

from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT

from support.oci_executor import DIGEST, FakeDocker

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mutation_analysis.oci_executor import DockerOciExecutor, OciExecutionError
from support.history_scopes import GitFixture






class OciExecutorTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.git = GitFixture(self.root)
        self.git.write("source.py", "value = 1\n")
        self.sha = self.git.commit("2026-01-01T00:00:00Z")
        self.output = self.root / "evidence"
        self.executor = DockerOciExecutor()

    def execute(self, fake: FakeDocker, **kwargs):
        with patch.object(self.executor, "_run", side_effect=fake.run):
            return self.executor.execute(
                image_digest=DIGEST, checkout_path=self.git.repository,
                argv=["python", "test.py"], timeout=5,
                output_dir=self.output, **kwargs,
            )

    def test_copy_input_capture_isolation_and_native_receipt(self) -> None:
        input_file = self.root / "filter"
        input_file.write_bytes(b"filter bytes\n")
        fake = FakeDocker()
        result = self.execute(fake, input_files={"filter": input_file}, capture_paths=("classes",))
        self.assertEqual(result.state, "completed")
        self.assertEqual((self.git.repository / "source.py").read_bytes(), b"value = 1\n")
        self.assertEqual(self.git.run("status", "--porcelain"), "")
        receipt = json.loads(result.receipt_path.read_text(encoding="utf-8"))
        self.assertNotIn("container_sysctls", receipt)
        self.assertEqual(receipt["anchor_sha"], self.sha)
        self.assertEqual(receipt["image_digest"], DIGEST)
        self.assertEqual(receipt["argv"], ["python", "test.py"])
        self.assertGreaterEqual(result.duration_seconds, 0)
        self.assertEqual((self.output / "stdout.log").read_bytes(), b"suite stdout\n")
        self.assertEqual((self.output / "native/workspace/classes/Example.class").read_bytes(), b"class bytes")
        self.assertFalse((self.output / "native/workspace/unconfigured").exists())
        self.assertFalse(fake.containers)
        create = receipt["create_argv"]
        self.assertNotIn("--sysctl", create)
        for value in ("none", "--read-only", "TZ=UTC", "LANG=C.UTF-8", "LC_ALL=C.UTF-8"):
            self.assertIn(value, create)
        self.assertTrue(any("dst=/input,readonly" in item for item in create))

    def test_timeout_and_nonzero_keep_distinct_receipts_logs_and_cleanup(self) -> None:
        for outcome in ("timeout", "nonzero", "inspect-failed", "create-failed"):
            with self.subTest(outcome=outcome):
                self.output = self.root / outcome
                fake = FakeDocker(outcome)
                result = self.execute(fake)
                self.assertEqual(result.state, "blocked")
                self.assertFalse(fake.containers)
                self.assertEqual(result.timed_out, outcome == "timeout")
                if outcome == "nonzero":
                    self.assertEqual(result.native_exit_code, 7)
                if outcome == "timeout":
                    self.assertIsNone(result.native_exit_code)
                    self.assertEqual((self.output / "stdout.log").read_bytes(), b"partial stdout\n")
                    self.assertTrue((self.output / "native/output/raw/result.txt").is_file())
                self.assertEqual(self.git.run("status", "--porcelain"), "")

    def test_image_build_success_failure_and_timeout_preserve_iid_and_logs(self) -> None:
        dockerfile = self.root / "Dockerfile"
        dockerfile.write_text("FROM scratch\n", encoding="utf-8")
        for outcome in ("success", "build-failed", "build-timeout"):
            fake = FakeDocker(outcome)
            output = self.root / outcome
            with patch.object(self.executor, "_run", side_effect=fake.run):
                result = self.executor.build_image(
                    dockerfile=dockerfile, build_context=self.root, output_dir=output, timeout=5,
                )
            self.assertEqual(result.state, "completed" if outcome == "success" else "blocked")
            self.assertEqual(result.timed_out, outcome == "build-timeout")
            self.assertTrue((output / "stdout.log").is_file())
            if outcome == "success":
                self.assertEqual((output / "image-id.txt").read_text(encoding="utf-8"), DIGEST)

    def test_invalid_inputs_fail_before_docker(self) -> None:
        with self.assertRaises(TypeError):
            DockerOciExecutor(sysctls={})
        for user in ("root", "0", "00:1000", "root:1000", "user,unsafe", None):
            with self.assertRaises(OciExecutionError):
                DockerOciExecutor(user=user)
        invalid = (
            {"image_digest": "tag:latest"}, {"argv": "python test.py"},
            {"cwd": "../outside"}, {"capture_paths": ("../outside",)},
            {"env": {"TZ": "other"}}, {"timeout": True},
            {"input_files": {"../filter": self.git.repository / "source.py"}},
            {"env": {None: "value"}}, {"image_digest": None},
            {"input_files": {"filter": "not-a-path"}},
        )
        for values in invalid:
            with self.subTest(values=values), patch.object(self.executor, "_run") as run:
                with self.assertRaises(OciExecutionError):
                    self.executor.execute(**{
                        "image_digest": DIGEST, "checkout_path": self.git.repository,
                        "argv": ["python"], "timeout": 5, "output_dir": self.output, **values,
                    })
                run.assert_not_called()

    def test_crlf_conversion_blocks_before_project_execution(self) -> None:
        self.git.run("config", "core.autocrlf", "true")
        (self.git.repository / "source.py").unlink()
        self.git.run("checkout", "--", "source.py")
        self.assertIn(b"\r\n", (self.git.repository / "source.py").read_bytes())
        self.assertEqual(self.git.run("status", "--porcelain"), "")
        fake = FakeDocker()
        result = self.execute(fake)
        self.assertEqual(result.state, "blocked")
        self.assertFalse(any(call[1] == "start" for call in fake.calls))
        self.assertIn("LF", result.receipt_path.read_text(encoding="utf-8"))

    def test_symlink_escape_is_rejected_without_reading_target(self) -> None:
        target = self.root / "outside"
        target.write_text("outside", encoding="utf-8")
        leaf = self.git.repository / "source.py"
        original = Path.is_symlink
        original_resolve = Path.resolve

        def resolve(path, *args, **kwargs):
            return target if path == leaf else original_resolve(path, *args, **kwargs)

        with patch.object(Path, "is_symlink", lambda path: path == leaf or original(path)), \
                patch.object(Path, "resolve", resolve):
            with self.assertRaisesRegex(OciExecutionError, "escapes"):
                self.executor._check_links(self.git.repository)

    def test_all_host_subprocesses_use_argv_and_shell_false(self) -> None:
        with patch("mutation_analysis.execution.oci_executor.subprocess.run") as run:
            self.executor._run(["docker", "info"])
        self.assertEqual(run.call_args.args[0], ["docker", "info"])
        self.assertFalse(run.call_args.kwargs["shell"])




if __name__ == "__main__":
    unittest.main()
