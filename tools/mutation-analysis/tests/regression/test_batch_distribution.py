"""An installed controller must carry its host recipes outside the checkout."""

import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from mutation_analysis.resources import COMPONENT_ROOT, PACKAGE_ROOT, controller_digest
from support.batch import batch_spec


@unittest.skipUnless(importlib.util.find_spec("setuptools") and importlib.util.find_spec("wheel"),
                     "offline wheel verification requires existing setuptools and wheel")
class BatchDistributionTests(unittest.TestCase):
    def test_wheel_retains_host_recipes_hash_and_snapshot_without_checkout(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name).resolve()
            source = root / "source"
            source.mkdir()
            shutil.copyfile(COMPONENT_ROOT / "pyproject.toml", source / "pyproject.toml")
            shutil.copytree(PACKAGE_ROOT, source / "mutation_analysis", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            wheels, installed = root / "wheels", root / "installed"
            environment = {**os.environ, "PIP_DISABLE_PIP_VERSION_CHECK": "1", "PIP_NO_INDEX": "1"}
            for arguments in (["wheel", "--no-build-isolation", "--no-deps", "--no-index", "--wheel-dir", str(wheels), str(source)],
                              ["install", "--no-deps", "--no-index", "--target", str(installed)]):
                if arguments[0] == "install":
                    arguments.append(str(next(wheels.glob("*.whl"))))
                result = subprocess.run([sys.executable, "-B", "-m", "pip", *arguments],
                                        env=environment, capture_output=True, timeout=120, check=False)
                self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
            operator = root / "operator"
            operator.mkdir()
            batch_spec(operator, count=1)
            elsewhere = root / "elsewhere"
            elsewhere.mkdir()
            script = """import json
from pathlib import Path
from mutation_analysis.infrastructure.batch.plan import freeze, load_spec
from mutation_analysis.resources import PACKAGE_ROOT, checkout_root, controller_digest
assert checkout_root() is None
assert (PACKAGE_ROOT / 'infrastructure/batch/bootstrap-vm.sh').is_file()
assert (PACKAGE_ROOT / 'infrastructure/batch/bootstrap-batch.sh').is_file()
plan = freeze(load_spec(Path(SPEC)), Path(DESTINATION))
print(json.dumps({'controller_sha256': controller_digest(), 'package_root': str(PACKAGE_ROOT)}))
""".replace("SPEC", repr(str(operator / "batch.json"))).replace("DESTINATION", repr(str(root / "frozen")))
            result = subprocess.run([sys.executable, "-B", "-c", script], cwd=elsewhere,
                                    env={**environment, "PYTHONPATH": str(installed)},
                                    capture_output=True, timeout=120, check=False)
            self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
            document = json.loads(result.stdout)
            self.assertEqual(document["controller_sha256"], controller_digest())
            self.assertTrue(Path(document["package_root"]).is_relative_to(installed))


if __name__ == "__main__":
    unittest.main()
