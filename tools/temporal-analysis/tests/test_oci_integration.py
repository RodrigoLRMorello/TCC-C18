"""Integration tests of the executor against a real container runtime.

They are skipped when no runtime answers, so the suite still runs on a machine without Docker.
Every container here has no network, so nothing these tests do reaches outside the machine.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Sequence

TESTS_ROOT = Path(__file__).resolve().parent
PACKAGE_ROOT = TESTS_ROOT.parent
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(TESTS_ROOT))

from temporal_analysis.artifacts import ArtifactsRoot
from temporal_analysis.oci_executor import (
    DockerCli,
    ExecutionOutcome,
    ExecutionRequest,
    ImageBuild,
    build_image,
    container_is_active,
    execute,
    image_digest,
    is_available,
    preserve_execution,
)

FIXTURES = TESTS_ROOT / "fixtures" / "oci"
RECIPE = FIXTURES / "fixture.Dockerfile"
IMAGE_TAG = "tcc-c18-fixture:test"
REBUILD_TAG = "tcc-c18-fixture:rebuilt"
CONDITION = "java-general-coverage-jacoco-full"
ENVIRONMENT = {"user": "1000:1000", "network": "none", "locale": "C.UTF-8", "timezone": "UTC"}
DOCKER = DockerCli()
RUNTIME_ANSWERS = is_available(DOCKER)
_IMAGE: ImageBuild | None = None


def fixture_image() -> ImageBuild:
    """The image of the tests, built once for the whole file."""
    global _IMAGE
    if _IMAGE is None:
        _IMAGE = build_image(DOCKER, recipe=RECIPE, context=FIXTURES, tag=IMAGE_TAG)
    return _IMAGE


def layers_of(reference: str) -> str:
    """The file system of an image, which does not depend on when it was built."""
    return DOCKER(["image", "inspect", "--format", "{{.RootFS.Layers}}", reference]).stdout.strip()


@unittest.skipUnless(RUNTIME_ANSWERS, "no container runtime answers on this machine")
class IntegrationTestCase(unittest.TestCase):
    """One image built for the whole file; one disposable repository and folder per test."""

    digest: str

    @classmethod
    def setUpClass(cls) -> None:
        cls.digest = fixture_image().digest

    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.repository = self.folder / "repo"
        self.repository.mkdir()
        (self.repository / "file.txt").write_text("fixture\n", encoding="utf-8")

    def run_tool(
        self, argv: Sequence[str], *, timeout: int = 120, **changes: Any
    ) -> ExecutionOutcome:
        name = f"tcc-c18-test-{self.id().rsplit('.', 1)[-1].replace('_', '-')}"
        self.addCleanup(DOCKER, ["rm", "--force", name])
        values: dict[str, Any] = {
            "container_name": name,
            "image_digest": self.digest,
            "command": {
                "argv": list(argv),
                "cwd": "repo-root",
                "env": {"FIXTURE_MODE": "test"},
                "timeout_seconds": timeout,
                "expected_exit_codes": [0],
                "expected_artifacts": [],
            },
            "environment": ENVIRONMENT,
            "repository": self.repository,
            "output_folder": self.folder / "raw",
        }
        values.update(changes)
        self.request = ExecutionRequest(**values)
        return execute(DOCKER, self.request)


class TestTheImage(IntegrationTestCase):
    def test_the_recipe_becomes_an_image_identified_by_its_digest(self) -> None:
        self.assertRegex(self.digest, r"^sha256:[0-9a-f]{64}$")

    def test_the_tag_and_the_digest_name_the_same_image(self) -> None:
        self.assertEqual(image_digest(DOCKER, IMAGE_TAG), self.digest)

    def test_an_execution_pinned_to_a_digest_survives_a_rebuild(self) -> None:
        # Building the recipe again gives another identity, because the runtime writes the record
        # of the build into the configuration it hashes. The pilot therefore pins the digest that
        # qualification produced: a rebuilt tag can no longer change the environment of an attempt.
        rebuilt = build_image(DOCKER, recipe=RECIPE, context=FIXTURES, tag=REBUILD_TAG)
        self.addCleanup(DOCKER, ["image", "rm", "--force", REBUILD_TAG])

        outcome = self.run_tool(["id", "-u"])

        self.assertEqual(layers_of(rebuilt.digest), layers_of(self.digest))
        self.assertEqual(outcome.stdout.strip(), "1000")


class TestTheIsolation(IntegrationTestCase):
    def test_the_process_runs_as_a_user_without_privileges(self) -> None:
        outcome = self.run_tool(["id", "-u"])

        self.assertEqual(outcome.stdout.strip(), "1000")
        self.assertEqual(outcome.native_exit_code, 0)

    def test_the_file_system_of_the_image_is_read_only(self) -> None:
        outcome = self.run_tool(["touch", "/forbidden"])

        self.assertNotEqual(outcome.native_exit_code, 0)
        self.assertIn("Read-only file system", outcome.stderr)

    def test_only_the_temporary_folder_is_writable_outside_the_mounts(self) -> None:
        outcome = self.run_tool(["sh", "-c", "echo scratch > /tmp/file && cat /tmp/file"])

        self.assertEqual(outcome.native_exit_code, 0)
        self.assertEqual(outcome.stdout.strip(), "scratch")

    def test_the_container_sees_no_network_interface(self) -> None:
        outcome = self.run_tool(["ls", "/sys/class/net"])

        self.assertEqual(outcome.stdout.split(), ["lo"])

    def test_an_attempt_to_leave_the_machine_fails(self) -> None:
        outcome = self.run_tool(["wget", "-T", "2", "-O", "/dev/null", "http://1.1.1.1/"])

        self.assertNotEqual(outcome.native_exit_code, 0)
        self.assertIn("Network is unreachable", outcome.stderr)

    def test_the_declared_environment_reaches_the_process(self) -> None:
        outcome = self.run_tool(["env"])
        variables = dict(line.split("=", 1) for line in outcome.stdout.splitlines() if "=" in line)

        self.assertEqual(variables["TZ"], "UTC")
        self.assertEqual(variables["LANG"], "C.UTF-8")
        self.assertEqual(variables["LC_ALL"], "C.UTF-8")
        self.assertEqual(variables["FIXTURE_MODE"], "test")

    def test_the_repository_of_the_host_is_never_touched(self) -> None:
        outcome = self.run_tool(["cp", "file.txt", "copy-made-inside.txt"])

        self.assertEqual(outcome.native_exit_code, 0)
        self.assertEqual([path.name for path in self.repository.iterdir()], ["file.txt"])

    def test_the_filter_is_readable_and_cannot_be_changed(self) -> None:
        filter_file = self.folder / "filter.txt"
        filter_file.write_text("tests/only\n", encoding="utf-8")

        read = self.run_tool(["cat", "/workspace/filter"], filter_file=filter_file)
        written = self.run_tool(["cp", "file.txt", "/workspace/filter"], filter_file=filter_file)

        self.assertEqual(read.stdout, "tests/only\n")
        self.assertNotEqual(written.native_exit_code, 0)
        self.assertEqual(filter_file.read_text(encoding="utf-8"), "tests/only\n")


class TestTheEvidence(IntegrationTestCase):
    def test_a_tool_that_works_leaves_its_artifacts_and_a_valid_receipt(self) -> None:
        root = ArtifactsRoot(self.folder / "artifacts")
        attempt = root.condition_attempt(CONDITION, 1)
        outcome = self.run_tool(
            ["cp", "file.txt", "/workspace/output/report.txt"], output_folder=attempt / "raw"
        )

        receipt = preserve_execution(root, attempt, outcome)

        self.assertEqual([path.name for path in outcome.output_files], ["report.txt"])
        self.assertEqual(receipt["native_exit_code"], 0)
        self.assertEqual(
            receipt["output_paths"],
            [f"conditions/{CONDITION}/attempts/attempt-1/raw/report.txt"],
        )
        root.read_json(root.relative(attempt / "native-exit.json"), "native-exit")

    def test_the_instants_of_the_receipt_come_from_the_runtime(self) -> None:
        outcome = self.run_tool(["true"])

        self.assertRegex(outcome.started_at_utc, r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z$")
        self.assertLessEqual(outcome.started_at_utc, outcome.completed_at_utc)

    def test_a_failing_tool_keeps_its_exit_code_and_its_message(self) -> None:
        outcome = self.run_tool(["ls", "/does-not-exist"])

        self.assertEqual(outcome.native_exit_code, 1)
        self.assertIn("/does-not-exist", outcome.stderr)
        self.assertFalse(outcome.timed_out)

    def test_a_run_longer_than_the_budget_is_killed(self) -> None:
        outcome = self.run_tool(["sleep", "60"], timeout=2)

        self.assertTrue(outcome.timed_out)
        self.assertEqual(outcome.native_exit_code, 137)
        self.assertTrue(outcome.has_receipt)

    def test_no_container_of_an_attempt_survives_the_execution(self) -> None:
        self.run_tool(["sleep", "60"], timeout=2)

        self.assertFalse(container_is_active(DOCKER, self.request.container_name))
        listed = DOCKER(["ps", "--all", "--format", "{{.Names}}"]).stdout
        self.assertNotIn(self.request.container_name, listed.split())


if __name__ == "__main__":
    unittest.main()
