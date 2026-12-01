from __future__ import annotations

from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT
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
from support.history_scopes import GitFixture
from support.oci_executor import DIGEST, FakeDocker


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
