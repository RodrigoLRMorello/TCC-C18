from __future__ import annotations

from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT
from support.cosmic_ray import SOURCE, dump_record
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
from mutation_analysis.cosmic_ray import CosmicRayBlockedError, audit_cosmic_dumps, audit_cosmic_sqlite, execute_cosmic_session, execute_cosmic_sessions, materialize_cosmic_adapter, materialize_cosmic_config, qualify_cosmic_ray, read_cosmic_dump, require_supported_profile
from mutation_analysis.oci_executor import DockerOciExecutor, NativeExecution
from mutation_analysis.profiles import load_profile
from mutation_analysis.python_mapping import PythonSession
from support.oci_executor import DIGEST, FakeDocker
from support.python_mapping import python_fixture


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
