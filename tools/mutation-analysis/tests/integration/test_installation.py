"""Offline normal installation and controller resource contracts."""

from __future__ import annotations

from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import venv
from pathlib import Path

from mutation_analysis.resources import checkout_root, controller_digest, timeout_observer_bytes
from mutation_analysis.cosmic_timeout import observer_digest





class ControllerResourceTests(unittest.TestCase):
    def test_source_checkout_exposes_the_current_protocol(self):
        self.assertEqual(checkout_root(), REPOSITORY_ROOT)

    def test_nested_code_and_resources_change_digest_but_caches_do_not(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "nested").mkdir()
            module = root / "nested/module.py"
            module.write_bytes(b"value = 1\n")
            first = controller_digest(root)
            module.write_bytes(b"value = 2\n")
            self.assertNotEqual(controller_digest(root), first)
            second = controller_digest(root)
            cache = root / "nested/__pycache__"
            cache.mkdir()
            (cache / "module.pyc").write_bytes(b"cache")
            (cache / "generated.py").write_bytes(b"cache source")
            self.assertEqual(controller_digest(root), second)
            resource = root / "nested/profile.json"
            resource.write_bytes(b"{}\n")
            self.assertNotEqual(controller_digest(root), second)
            third = controller_digest(root)
            module.rename(root / "nested/renamed.py")
            self.assertNotEqual(controller_digest(root), third)

    def test_packaged_observer_keeps_executed_bytes(self):
        expected = "9684cfa16e6fb20e466d45f2fac866d256d4b7e54b0256360f8e32a4718a98d9"
        self.assertEqual(hashlib.sha256(timeout_observer_bytes()).hexdigest(), expected)
        self.assertEqual(observer_digest(), expected)


class InstalledPackageTests(unittest.TestCase):
    def test_normal_offline_install_outside_checkout_includes_nested_packages_and_resources(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source"
            source.mkdir()
            shutil.copy2(COMPONENT / "pyproject.toml", source / "pyproject.toml")
            shutil.copytree(COMPONENT / "mutation_analysis", source / "mutation_analysis",
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            # This build-only package proves recursive discovery before later migrations.
            nested = source / "mutation_analysis/installation_probe"
            nested.mkdir()
            (nested / "__init__.py").write_text("VALUE = 17\n", encoding="utf-8")
            environment_root = root / "environment"
            venv.EnvBuilder(with_pip=True, system_site_packages=True).create(environment_root)
            binary = environment_root / ("Scripts" if os.name == "nt" else "bin")
            python = binary / ("python.exe" if os.name == "nt" else "python")
            environment = os.environ.copy()
            environment.pop("PYTHONPATH", None)
            environment["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"

            def execute(argv):
                completed = subprocess.run(argv, cwd=root, env=environment, capture_output=True,
                                           text=True, timeout=180)
                self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
                return completed.stdout

            execute([str(python), "-I", "-m", "pip", "install", "--no-index",
                     "--no-build-isolation", "--no-deps", str(source)])
            expected = observer_digest()
            execute([str(python), "-I", "-c", f"""
import importlib, pkgutil
import mutation_analysis
from mutation_analysis.profiles import load_profile
from mutation_analysis.resources import checkout_root, timeout_observer_bytes
from mutation_analysis.cosmic_timeout import observer_digest
from mutation_analysis.installation_probe import VALUE
assert VALUE == 17
assert 'site-packages' in mutation_analysis.__file__
assert checkout_root() is None
assert load_profile('java').version == '1.24.0'
assert load_profile('python').version == '8.7.0'
assert len(load_profile('java').operators) == 11
assert len(load_profile('python').operators) == 20
assert len(load_profile('java').native_operators) == 11
assert 'core/NumberReplacer' not in load_profile('python').operators
assert 'INLINE_CONSTS' not in load_profile('java').operators
assert load_profile('python').families['core/ReplaceTrueWithFalse'] == ('constants',)
assert observer_digest() == {expected!r}
for module in pkgutil.walk_packages(mutation_analysis.__path__, mutation_analysis.__name__ + '.'):
    importlib.import_module(module.name)
"""])
            self.assertIn("validate", execute([str(python), "-I", "-m", "mutation_analysis", "--help"]))
            self.assertIn("prepare", execute([str(python), "-I", "-m", "mutation_analysis.aws_vm", "--help"]))
            entrypoint = binary / ("mutation-analysis.exe" if os.name == "nt" else "mutation-analysis")
            self.assertIn("corpus", execute([str(entrypoint), "--help"]))
