from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mutation_analysis.baseline import prepare_baseline
from mutation_analysis.config import ProjectConfig
from mutation_analysis.oci_executor import DockerOciExecutor
from mutation_analysis.python_mapping import PythonMappingError, build_python_mapping, map_python_sessions
from test_history_scopes import GitFixture
from test_oci_executor import FakeDocker


def python_fixture(root: Path) -> tuple[GitFixture, ProjectConfig]:
    git = GitFixture(root)
    fixture = (Path(__file__).parent / "fixtures/python-project").resolve()
    for path in sorted(fixture.rglob("*")):
        if path.is_file():
            git.write(path.relative_to(fixture).as_posix(), path.read_text(encoding="utf-8"))
    git.commit("2024-01-01T00:00:00Z")
    source = "production/selected.py"
    git.write(source, (git.repository / source).read_text(encoding="utf-8") + "\n")
    sha = git.commit("2026-01-01T00:00:00Z")
    config = ProjectConfig(
        "python-fixture", "python", git.repository, sha, ("production",), (),
        fixture / "Dockerfile", fixture, "65532:65532",
        ("python", "-m", "unittest", "discover", "-s", "tests", "-v"), 120, 120,
        mutant_timeout_seconds=10,
    )
    return git, config


class PythonMappingTests(unittest.TestCase):
    def test_exact_sorted_sessions_and_determinism(self):
        eligible = ("production/support.py", "production/selected.py")
        sessions = map_python_sessions(eligible, eligible)
        self.assertEqual([item.source_path for item in sessions], sorted(eligible))
        self.assertEqual([item.session_name for item in sessions], ["session-0001", "session-0002"])
        self.assertEqual(sessions, map_python_sessions(tuple(reversed(eligible)), eligible))
        self.assertEqual(len(map_python_sessions((eligible[1],), eligible)), 1)

    def test_invalid_duplicate_nonpython_and_outside_inventory_block(self):
        for paths in (("../source.py",), ("/source.py",), ("source.java",),
                      ("source.py", "source.py"), ("absent.py",), "source.py"):
            with self.subTest(paths=paths), self.assertRaises(PythonMappingError):
                map_python_sessions(paths, ("source.py",))
        with self.assertRaises(PythonMappingError):
            map_python_sessions((), ("source.py", "source.py"))

    def test_empty_scope_returns_no_session(self):
        self.assertEqual(map_python_sessions((), ("source.py",)), ())

    def test_git_mapping_records_each_scope_without_removing_imports_or_tests(self):
        with tempfile.TemporaryDirectory() as temporary:
            git, config = python_fixture(Path(temporary))
            output = Path(temporary) / "output"
            executor = DockerOciExecutor()
            with patch.object(executor, "_run", side_effect=FakeDocker().run):
                prepare_baseline(config, output, executor=executor)
            sessions = build_python_mapping(config, output)
            data = json.loads((output / config.project_id / "qualification/native/python-mapping.json").read_text())
            self.assertEqual(len(sessions), 2)
            self.assertEqual(data["windows"]["3"], [{
                "source_path": "production/selected.py", "session_name": "session-0001",
            }])
            self.assertEqual(data["baseline_argv"], list(config.baseline_argv))
            self.assertTrue((git.repository / "production/support.py").is_file())
            self.assertTrue((git.repository / "tests/test_production.py").is_file())
            self.assertEqual(git.run("status", "--porcelain"), "")
