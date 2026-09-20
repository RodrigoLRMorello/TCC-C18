from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from temporal_analysis.artifacts import ArtifactStore
from temporal_analysis.oci_executor import (
    DockerOciExecutor,
    OciEnvironment,
    OciExecutionError,
)


CONDITION_ID = "java-general-coverage-oci-full"
TIMESTAMP = "2026-09-12T12:00:00Z"
USER = "65532:65532"


def docker_is_available() -> bool:
    try:
        completed = subprocess.run(
            ["docker", "version", "--format", "{{.Server.Os}}"],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False
    return completed.returncode == 0 and completed.stdout.strip() == "linux"


def command(script: str, timeout_seconds: int = 10) -> dict[str, object]:
    return {
        "argv": [f"/usr/local/bin/{script}", "{repo}", "{output}", "{filter}"],
        "cwd": "repo-root",
        "env": {},
        "timeout_seconds": timeout_seconds,
        "expected_exit_codes": [0],
        "expected_artifacts": ["raw/report.txt"],
    }


def attempt(image_digest: str, container_name: str, command_value: dict[str, object]) -> dict[str, object]:
    return {
        "condition_id": CONDITION_ID,
        "attempt_number": 1,
        "manifest_path": "manifest.locked.json",
        "mapping_path": "filters/java-mapping.json",
        "filter_config_path": "filters/java-filter.txt",
        "tool_profile_id": "jacoco-oci-fixture",
        "command": command_value,
        "image_digest": image_digest,
        "container_name": container_name,
        "recorded_at_utc": TIMESTAMP,
    }


@unittest.skipUnless(docker_is_available(), "Docker Linux containers are unavailable")
class DockerOciExecutorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.fixture_directory = tempfile.TemporaryDirectory()
        fixture = Path(cls.fixture_directory.name)
        (fixture / "success").write_text(
            "#!/bin/sh\n"
            "test -f \"$3\"\n"
            "id -u > \"$2/uid.txt\"\n"
            "env > \"$2/environment.txt\"\n"
            "printf native > \"$2/report.txt\"\n"
            "printf disposable > \"$1/disposable.txt\"\n",
            encoding="utf-8",
        )
        (fixture / "failure").write_text("#!/bin/sh\nexit 7\n", encoding="utf-8")
        (fixture / "timeout").write_text("#!/bin/sh\nsleep 5\n", encoding="utf-8")
        (fixture / "Dockerfile").write_text(
            "FROM busybox:1.36.1\n"
            "COPY success failure timeout /usr/local/bin/\n"
            "RUN chmod 0555 /usr/local/bin/success /usr/local/bin/failure /usr/local/bin/timeout\n",
            encoding="utf-8",
        )
        cls.executor = DockerOciExecutor()
        cls.image = cls.executor.build_image(
            recipe_path=fixture / "Dockerfile",
            build_context=fixture,
            image_tag="temporal-analysis-oci-test:local",
        )

    @classmethod
    def tearDownClass(cls) -> None:
        if hasattr(cls, "image"):
            subprocess.run(
                ["docker", "image", "rm", "--force", cls.image.image_digest],
                check=False,
                capture_output=True,
                text=True,
            )
        cls.fixture_directory.cleanup()

    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        root = Path(self.temporary_directory.name)
        self.artifacts = ArtifactStore(root / "artifacts")
        self.checkout = root / "checkout"
        self.checkout.mkdir()
        (self.checkout / "source.txt").write_text("original", encoding="utf-8")
        self.artifacts.write_immutable_bytes("filters/java-filter.txt", b"Target\n")
        self.environment = OciEnvironment(
            image_digest=self.image.image_digest,
            user=USER,
            locale="C.UTF-8",
            timezone="UTC",
            network="none",
            sysctls=(("net.ipv4.ip_unprivileged_port_start", "1024"),),
        )

    def test_build_receipt_and_successful_isolated_execution(self) -> None:
        receipt_path = self.executor.preserve_image_build(
            self.artifacts,
            "raw/preflight/oci/image-build.json",
            self.image,
        )
        build_receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        self.assertEqual(build_receipt["image_digest"], self.image.image_digest)
        self.assertTrue(self.artifacts.path("raw/preflight/oci/image-build.stdout.log").is_file())

        attempt_path = f"conditions/{CONDITION_ID}/attempts/attempt-1"
        container_name = "temporal-analysis-oci-success"
        self.artifacts.write_attempt(
            attempt_path,
            attempt(self.image.image_digest, container_name, command("success")),
        )

        execution = self.executor.execute(
            artifacts=self.artifacts,
            attempt_path=attempt_path,
            checkout_path=self.checkout,
            environment=self.environment,
        )

        self.assertEqual(execution.native_exit_code, 0)
        self.assertFalse(execution.timed_out)
        self.assertGreaterEqual(execution.execution_duration_seconds, 0)
        self.assertIn("raw/report.txt", execution.raw_artifact_paths)
        self.assertEqual(
            self.artifacts.path(f"{attempt_path}/raw/report.txt").read_text(encoding="utf-8"),
            "native",
        )
        self.assertEqual(
            self.artifacts.path(f"{attempt_path}/raw/uid.txt").read_text(encoding="utf-8").strip(),
            "65532",
        )
        environment_text = self.artifacts.path(f"{attempt_path}/raw/environment.txt").read_text(
            encoding="utf-8"
        )
        self.assertIn("TZ=UTC", environment_text)
        self.assertIn("LANG=C.UTF-8", environment_text)
        self.assertIn("LC_ALL=C.UTF-8", environment_text)
        self.assertFalse((self.checkout / "disposable.txt").exists())
        self.assertTrue(self.artifacts.path(f"{attempt_path}/stdout.log").is_file())
        self.assertTrue(self.artifacts.path(f"{attempt_path}/stderr.log").is_file())
        self.assertEqual(
            self.artifacts.read_native_exit(attempt_path)["native_exit_code"],
            0,
        )
        self._assert_isolation(execution.container_inspection)
        self._assert_removed(container_name)

    def test_nonzero_exit_is_recorded_and_container_is_removed(self) -> None:
        attempt_path = f"conditions/{CONDITION_ID}/attempts/attempt-1"
        container_name = "temporal-analysis-oci-failure"
        self.artifacts.write_attempt(
            attempt_path,
            attempt(self.image.image_digest, container_name, command("failure")),
        )

        execution = self.executor.execute(
            artifacts=self.artifacts,
            attempt_path=attempt_path,
            checkout_path=self.checkout,
            environment=self.environment,
        )

        self.assertEqual(execution.native_exit_code, 7)
        self.assertFalse(execution.timed_out)
        self.assertEqual(
            self.artifacts.read_native_exit(attempt_path)["native_exit_code"],
            7,
        )
        self._assert_removed(container_name)

    def test_timeout_seals_a_technical_failure_and_removes_container(self) -> None:
        attempt_path = f"conditions/{CONDITION_ID}/attempts/attempt-1"
        container_name = "temporal-analysis-oci-timeout"
        self.artifacts.write_attempt(
            attempt_path,
            attempt(self.image.image_digest, container_name, command("timeout", 1)),
        )

        execution = self.executor.execute(
            artifacts=self.artifacts,
            attempt_path=attempt_path,
            checkout_path=self.checkout,
            environment=self.environment,
        )

        self.assertTrue(execution.timed_out)
        self.assertIsNone(execution.native_exit_code)
        self.assertFalse(self.artifacts.path(f"{attempt_path}/native-exit.json").exists())
        result = self.artifacts.read_result(attempt_path)
        self.assertEqual(result["result_status"], "failed-technical")
        self.assertEqual(result["reason_code"], "command-timeout")
        self._assert_removed(container_name)

    def _assert_isolation(self, inspection: object) -> None:
        self.assertIsInstance(inspection, dict)
        inspection = inspection
        self.assertEqual(inspection["Config"]["User"], USER)
        self.assertEqual(inspection["HostConfig"]["NetworkMode"], "none")
        self.assertTrue(inspection["HostConfig"]["ReadonlyRootfs"])
        self.assertEqual(
            inspection["HostConfig"]["Sysctls"],
            {"net.ipv4.ip_unprivileged_port_start": "1024"},
        )
        mounts = {mount["Destination"]: mount["RW"] for mount in inspection["Mounts"]}
        self.assertEqual(mounts["/workspace/repo"], True)
        self.assertEqual(mounts["/output"], True)
        self.assertEqual(mounts["/input/filter"], False)
        self.assertEqual(set(mounts), {"/workspace/repo", "/output", "/input/filter"})

    def _assert_removed(self, container_name: str) -> None:
        completed = subprocess.run(
            ["docker", "container", "inspect", container_name],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertNotEqual(completed.returncode, 0)


class OciEnvironmentValidationTests(unittest.TestCase):
    def test_rejects_unapproved_or_unsorted_sysctls(self) -> None:
        base = {
            "image_digest": "sha256:" + "a" * 64,
            "user": USER,
            "locale": "C.UTF-8",
            "timezone": "UTC",
            "network": "none",
        }
        with self.assertRaisesRegex(OciExecutionError, "unsupported Docker sysctl"):
            OciEnvironment(
                **base,
                sysctls=(("net.ipv4.ip_unprivileged_port_start", "0"),),
            ).validate()
        with self.assertRaisesRegex(OciExecutionError, "unique and ordered"):
            OciEnvironment(
                **base,
                sysctls=(
                    ("net.ipv4.ip_unprivileged_port_start", "1024"),
                    ("net.ipv4.ip_unprivileged_port_start", "1024"),
                ),
            ).validate()


if __name__ == "__main__":
    unittest.main()
