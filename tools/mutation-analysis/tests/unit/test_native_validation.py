"""The native gate must reject missing cases, skips and broken fixture setup."""

from __future__ import annotations

import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from support.paths import COMPONENT

spec = importlib.util.spec_from_file_location("native_validation_gate", COMPONENT / "validate-native.py")
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


class NativeValidationTests(unittest.TestCase):
    def test_noexec_workspace_blocks_before_native_execution(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with patch.object(gate.os, "name", "posix"), patch.object(gate.os, "access", return_value=False):
                with self.assertRaises(ValueError):
                    gate.require_executable_workspace(root)

    def test_image_id_is_rejected_before_dockerfile_from_can_pull_it_as_a_name(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "invalid-image"
            completed = subprocess.run(
                [sys.executable, str(COMPONENT / "validate-native.py"), "--output", str(output),
                 "--python-image", "sha256:" + "0" * 64, "--java-image", "unused-java-image"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
            result = json.loads((output / "validation.json").read_text())
            self.assertFalse(result["native_validated"])
            self.assertIn("usable in Dockerfile FROM", result["error"])
            self.assertFalse((output / "tests.log").exists())

    def test_skipped_native_case_blocks_the_gate(self):
        class Skipped(unittest.TestCase):
            @unittest.skip("missing native input")
            def runTest(self):
                pass
        result = gate.execute_suite(unittest.TestSuite([Skipped()]), io.StringIO(), 1)
        self.assertEqual(result["state"], "blocked")
        self.assertEqual(len(result["skipped"]), 1)

    def test_missing_native_cases_block_before_execution(self):
        with self.assertRaises(ValueError):
            gate.execute_suite(unittest.TestSuite(), io.StringIO(), 1)

    def test_failed_preparation_blocks_without_running_native_body(self):
        class Broken(unittest.TestCase):
            def setUp(self):
                raise NameError("obsolete fixture constructor")

            def runTest(self):
                raise AssertionError("native body must not run")
        result = gate.prepare_fixtures(unittest.TestSuite([Broken()]))
        self.assertEqual(result["state"], "preparation-failed")
        self.assertIn("obsolete fixture constructor", result["errors"][0][1])
        self.assertFalse(result["native_validated"])

    def test_all_native_fixture_setups_work_without_docker(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "preparation"
            completed = subprocess.run(
                [sys.executable, str(COMPONENT / "validate-native.py"), "--prepare-only", "--output", str(output)],
                capture_output=True, text=True, timeout=120,
            )
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            result = json.loads((output / "validation.json").read_text())
            self.assertEqual(result["state"], "prepared-only")
            self.assertEqual(result["prepared"], gate.EXPECTED_CASES)
            self.assertFalse(result["native_validated"])
