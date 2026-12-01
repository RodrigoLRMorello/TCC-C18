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


@unittest.skipUnless(os.environ.get("MUTATION_TEST_IMAGE"),
                     "OCI proof not executed: set MUTATION_TEST_IMAGE to a local Linux image ID")
class RealDockerTests(unittest.TestCase):
    def test_linux_success_nonzero_timeout_and_executable_copy(self) -> None:
        digest = os.environ["MUTATION_TEST_IMAGE"]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            git = GitFixture(root)
            git.write("source.py", "value = 1\n")
            git.write("script.sh", "#!/bin/sh\nprintf 'executable-ok\\n'\n")
            (git.repository / "script.sh").chmod(0o755)
            git.run("add", "--all")
            git.run("update-index", "--chmod=+x", "script.sh")
            git.commit("2026-01-01T00:00:00Z", stage=False)
            original = (git.repository / "source.py").read_bytes()
            evidence = Path(os.environ.get("MUTATION_TEST_EVIDENCE", str(root / "proof")))
            input_file = root / "filter"
            input_file.write_bytes(b"filter evidence\n")
            commands = {
                "success": ["python", "-c",
                            "import os,pathlib; print('uid',os.getuid(),flush=True); "
                            "assert os.getuid()!=0; "
                            "assert pathlib.Path('/input/filter').read_bytes()==b'filter evidence\\n'; "
                            "pathlib.Path('source.py').write_text('modified copy'); "
                            "pathlib.Path('classes').mkdir(); "
                            "pathlib.Path('classes/proof.txt').write_text('capture'); "
                            "pathlib.Path('/output/raw/native.txt').write_text('native'); "
                            "import subprocess; subprocess.run(['./script.sh'],check=True); "
                            "print('suite-ok',flush=True)"],
                "nonzero": ["python", "-c", "import sys; print('failure evidence',flush=True); sys.exit(7)"],
                "timeout": ["python", "-c", "import time; print('timeout evidence',flush=True); time.sleep(20)"],
            }
            executor = DockerOciExecutor()
            for condition, argv in commands.items():
                result = executor.execute(
                    image_digest=digest, checkout_path=git.repository, argv=argv,
                    timeout=2 if condition == "timeout" else 30,
                    input_files={"filter": input_file},
                    capture_paths=("classes",) if condition == "success" else (),
                    output_dir=evidence / condition,
                )
                self.assertEqual(result.state, "completed" if condition == "success" else "blocked",
                                 result.receipt_path.read_text(encoding="utf-8"))
                self.assertEqual(result.timed_out, condition == "timeout")
                self.assertEqual((git.repository / "source.py").read_bytes(), original)
                self.assertEqual(git.run("status", "--porcelain"), "")
                receipt = json.loads(result.receipt_path.read_text(encoding="utf-8"))
                self.assertEqual(receipt["container_inspection"]["HostConfig"]["NetworkMode"], "none")
                removed = subprocess.run(
                    ["docker", "container", "inspect", receipt["container_name"]],
                    shell=False, capture_output=True, timeout=30,
                )
                self.assertNotEqual(removed.returncode, 0)
                if condition == "success":
                    self.assertIn("executable-ok", (evidence / condition / "stdout.log").read_text(encoding="utf-8"))
                    self.assertEqual((evidence / condition / "native/workspace/classes/proof.txt").read_text(encoding="utf-8"), "capture")
                if condition == "nonzero":
                    self.assertEqual(result.native_exit_code, 7)
                if condition == "timeout":
                    self.assertIn("timeout evidence", (evidence / condition / "stdout.log").read_text(encoding="utf-8"))
