"""Real local LFS clean/smudge proves byte preservation; no remote or project index."""

import hashlib
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from support.paths import REPOSITORY_ROOT


class PackageLfsTests(unittest.TestCase):
    def test_lfs_archives_and_text_bytes_survive_checkout_with_autocrlf(self):
        version = subprocess.run(["git", "lfs", "version"], capture_output=True, check=False)
        if version.returncode:
            self.skipTest("Git LFS is not installed; real LFS clean/smudge proof requires git-lfs")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository = root / "repository"
            repository.mkdir()
            environment = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}

            def git(*arguments):
                return subprocess.run(["git", "-C", str(repository), *arguments], env=environment,
                                      capture_output=True, check=True).stdout

            git("init")
            git("config", "core.autocrlf", "true")
            git("lfs", "install", "--local")
            shutil.copyfile(REPOSITORY_ROOT / ".gitattributes", repository / ".gitattributes")
            package = "data/experiments/mutation/project/batch-1/attempt-1"
            receipt = "data/experiments/mutation-transfers/project/batch-1/attempt-1/s3.json"
            files = {f"{package}/evidence.tar.gz": b"\x1f\x8bsynthetic native bytes\n",
                     f"{package}/reproduction.tar.gz": b"\x1f\x8bsynthetic image bytes\r\n",
                     f"{package}/manifest.json": b'{"manifest": "LF bytes"}\n',
                     f"{package}/README.md": b"Sealed package\n",
                     receipt: b'{"state": "verified"}\n'}
            for name, content in files.items():
                path = repository / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
            git("add", ".")  # Only the isolated fixture index, never the project checkout.
            for name, content in files.items():
                stored = git("show", f":{name}")
                if name.endswith(".tar.gz"):
                    self.assertTrue(stored.startswith(b"version https://git-lfs.github.com/spec/v1\n"))
                    self.assertIn(hashlib.sha256(content).hexdigest().encode(), stored)
                else:
                    self.assertEqual(stored, content)
            checkout = root / "checkout"
            checkout.mkdir()
            git("checkout-index", "--all", f"--prefix={checkout.as_posix()}/")
            for name, content in files.items():
                self.assertEqual((checkout / name).read_bytes(), content)
