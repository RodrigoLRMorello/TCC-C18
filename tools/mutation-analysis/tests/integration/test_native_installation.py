"""Install and exercise the package in Linux without a checkout or network."""

from __future__ import annotations

import os
import shutil
import subprocess
import unittest
from pathlib import Path

from mutation_analysis.cosmic_timeout import observer_digest
from support.paths import COMPONENT


@unittest.skipUnless(os.environ.get("MUTATION_NATIVE_PACKAGE_EVIDENCE"),
                     "set MUTATION_NATIVE_PACKAGE_EVIDENCE for offline Linux installation proof")
class NativeInstallationTests(unittest.TestCase):
    def test_offline_linux_install_imports_resources_and_entry_points(self):
        output = Path(os.environ["MUTATION_NATIVE_PACKAGE_EVIDENCE"])
        output.mkdir(parents=True, exist_ok=False)
        context = output / "context"
        context.mkdir()
        shutil.copy2(COMPONENT / "pyproject.toml", context / "pyproject.toml")
        shutil.copytree(COMPONENT / "mutation_analysis", context / "mutation_analysis",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        image = os.environ["MUTATION_TEST_BASE_IMAGE"]
        (context / "Dockerfile").write_text(
            f"FROM {image}\nUSER root\nCOPY . /source\n"
            "RUN python -m venv --system-site-packages /installed && "
            "/installed/bin/python -I -m pip install --no-index --no-build-isolation --no-deps /source\n"
            "WORKDIR /outside\n", encoding="utf-8", newline="\n")

        def execute(argv, label, timeout=180):
            completed = subprocess.run(argv, capture_output=True, timeout=timeout)
            (output / f"{label}.stdout.log").write_bytes(completed.stdout)
            (output / f"{label}.stderr.log").write_bytes(completed.stderr)
            self.assertEqual(completed.returncode, 0, completed.stderr.decode(errors="replace"))

        image_file = output / "image-id"
        execute(["docker", "build", "--network", "none", "--pull=false", "--iidfile", str(image_file),
                 str(context)], "build")
        installed_image = image_file.read_text().strip()
        smoke = f"""
import hashlib, importlib, pkgutil, subprocess
import mutation_analysis
from mutation_analysis.resources import checkout_root, timeout_observer_bytes
from mutation_analysis.profiles import load_profile
assert 'site-packages' in mutation_analysis.__file__, mutation_analysis.__file__
assert checkout_root() is None
assert load_profile('java').version == '1.24.0'
assert load_profile('python').version == '8.7.0'
assert len(load_profile('java').operators) == 11
assert len(load_profile('python').operators) == 20
assert len(load_profile('java').native_operators) == 11
assert 'core/NumberReplacer' not in load_profile('python').operators
assert 'INLINE_CONSTS' not in load_profile('java').operators
assert load_profile('python').families['core/ReplaceTrueWithFalse'] == ('constants',)
assert hashlib.sha256(timeout_observer_bytes()).hexdigest() == {observer_digest()!r}
modules = list(pkgutil.walk_packages(mutation_analysis.__path__, 'mutation_analysis.'))
for module in modules:
    importlib.import_module(module.name)
for argv, marker in [(['/installed/bin/mutation-analysis', '--help'], 'corpus'),
                     (['/installed/bin/python', '-I', '-m', 'mutation_analysis', '--help'], 'validate'),
                     (['/installed/bin/python', '-I', '-m', 'mutation_analysis.aws_vm', '--help'], 'prepare')]:
    result = subprocess.run(argv, check=True, capture_output=True, text=True, timeout=30)
    assert marker in result.stdout
print('Linux installation: all imports, resources and entry points passed', len(modules))
"""
        execute(["docker", "run", "--rm", "--network", "none", "--entrypoint", "/installed/bin/python",
                 installed_image, "-I", "-c", smoke], "smoke")
