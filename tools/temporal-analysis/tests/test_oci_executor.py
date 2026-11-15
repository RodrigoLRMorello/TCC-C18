from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

TESTS_ROOT = Path(__file__).resolve().parent
PACKAGE_ROOT = TESTS_ROOT.parent
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(TESTS_ROOT))

from temporal_analysis.artifacts import ArtifactsRoot
from temporal_analysis.json_documents import InvalidDocumentError
from temporal_analysis.oci_executor import (
    MEMORY_VARIABLE,
    DockerCli,
    DockerError,
    DockerResult,
    ExecutionRequest,
    build_image,
    container_is_active,
    execute,
    image_digest,
    is_available,
    preserve_execution,
)

DIGEST = "sha256:" + "1" * 64
STATE = "2026-09-16T00:18:24.925339123Z|2026-09-16T00:18:37.500000000Z|0"
ENVIRONMENT = {"user": "1000:1000", "network": "none", "locale": "C.UTF-8", "timezone": "UTC"}


def command(**changes: Any) -> dict[str, Any]:
    value = {
        "argv": [
            "fixture-command", "--repo", "{repo}", "--output", "{output}", "--filter", "{filter}"
        ],
        "cwd": "repo-root",
        "env": {"FIXTURE_MODE": "run"},
        "timeout_seconds": 1800,
        "expected_exit_codes": [0],
        "expected_artifacts": ["report.xml"],
    }
    value.update(changes)
    return value


class FakeDocker:
    """Substitute for the docker command line: records the calls and answers canned results."""

    def __init__(self, **answers: DockerResult) -> None:
        self.calls: list[list[str]] = []
        self.seen_repository: list[bool] = []
        self.seen_output: list[bool] = []
        self.answers = {"inspect": DockerResult(0, STATE), "logs": DockerResult(0, "out", "err")}
        self.answers.update(answers)

    def __call__(self, arguments: list[str], timeout: float | None = None) -> DockerResult:
        self.calls.append(list(arguments))
        if arguments[0] == "create":
            repository = Path(self.mount_source(arguments, "/workspace/repo"))
            self.seen_repository.append((repository / "file.txt").exists())
            output = Path(self.mount_source(arguments, "/workspace/output"))
            self.seen_output.append(output.is_dir())
        return self.answers.get(arguments[0], DockerResult(0))

    def call(self, subcommand: str) -> list[str]:
        return next(call for call in self.calls if call[0] == subcommand)

    def subcommands(self) -> list[str]:
        return [call[0] for call in self.calls]

    @staticmethod
    def mount_source(arguments: list[str], target: str) -> str:
        mount = next(item for item in arguments if item.startswith("type=bind") and target in item)
        return mount.split("source=", 1)[1].split(",", 1)[0]


class ExecutorTestCase(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.repository = self.folder / "repo"
        self.repository.mkdir()
        (self.repository / "file.txt").write_text("fixture\n", encoding="utf-8")
        self.filter_file = self.folder / "filter.txt"
        self.filter_file.write_text("fixture\n", encoding="utf-8")

    def request(self, **changes: Any) -> ExecutionRequest:
        values: dict[str, Any] = {
            "container_name": "fixture-attempt-1",
            "image_digest": DIGEST,
            "command": command(),
            "environment": ENVIRONMENT,
            "repository": self.repository,
            "output_folder": self.folder / "raw",
            "filter_file": self.filter_file,
        }
        values.update(changes)
        return ExecutionRequest(**values)


class TestIsolation(ExecutorTestCase):
    def test_the_container_follows_section_5_of_the_plan(self) -> None:
        docker = FakeDocker()

        with mock.patch.dict(os.environ, clear=False):
            os.environ.pop(MEMORY_VARIABLE, None)
            execute(docker, self.request())
        create = docker.call("create")

        self.assertEqual(create[create.index("--user") + 1], "1000:1000")
        self.assertEqual(create[create.index("--network") + 1], "none")
        self.assertIn("--read-only", create)
        self.assertEqual(
            create[create.index("--sysctl") + 1], "net.ipv4.ip_unprivileged_port_start=1024"
        )
        self.assertEqual(create[create.index("--tmpfs") + 1], "/tmp:rw,nosuid,size=1g")
        # The memory is bounded and the container gets no swap beyond the bound.
        self.assertEqual(create[create.index("--memory") + 1], "5g")
        self.assertEqual(create[create.index("--memory-swap") + 1], "5g")
        # A crashing process writes no core file on the host.
        self.assertEqual(create[create.index("--ulimit") + 1], "core=0")
        self.assertEqual(create[create.index("--workdir") + 1], "/workspace/repo")
        environment = [create[index + 1] for index, item in enumerate(create) if item == "--env"]
        self.assertEqual(
            environment, ["TZ=UTC", "LANG=C.UTF-8", "LC_ALL=C.UTF-8", "FIXTURE_MODE=run"]
        )

    def test_a_machine_with_more_memory_raises_the_bound(self) -> None:
        docker = FakeDocker()

        with mock.patch.dict(os.environ, {MEMORY_VARIABLE: "12G"}):
            execute(docker, self.request())
        create = docker.call("create")

        self.assertEqual(create[create.index("--memory") + 1], "12g")
        self.assertEqual(create[create.index("--memory-swap") + 1], "12g")

    def test_an_invalid_memory_bound_stops_before_any_container(self) -> None:
        docker = FakeDocker()

        with mock.patch.dict(os.environ, {MEMORY_VARIABLE: "a lot"}):
            with self.assertRaises(DockerError):
                execute(docker, self.request())

        self.assertEqual(docker.calls, [])

    def test_only_the_workspace_the_output_and_the_filter_are_mounted(self) -> None:
        docker = FakeDocker()

        execute(docker, self.request())
        mounts = [item for item in docker.call("create") if item.startswith("type=bind")]

        self.assertEqual(len(mounts), 3)
        self.assertTrue(mounts[0].endswith("target=/workspace/repo"))
        self.assertTrue(mounts[1].endswith("target=/workspace/output"))
        self.assertTrue(mounts[2].endswith("target=/workspace/filter,readonly"))
        self.assertEqual([item for item in mounts if "docker.sock" in item or ".ssh" in item], [])

    def test_the_command_is_an_argument_vector_with_the_tokens_replaced(self) -> None:
        docker = FakeDocker()

        outcome = execute(docker, self.request())
        create = docker.call("create")

        self.assertEqual(create[create.index(DIGEST) + 1:], [
            "fixture-command",
            "--repo", "/workspace/repo",
            "--output", "/workspace/output",
            "--filter", "/workspace/filter",
        ])
        self.assertEqual(outcome.effective_command["argv"][2], "/workspace/repo")
        self.assertEqual([item for item in create if item in ("sh", "bash", "-c")], [])

    def test_the_working_directory_may_be_a_folder_of_the_repository(self) -> None:
        docker = FakeDocker()

        execute(docker, self.request(command=command(cwd="module/core")))
        create = docker.call("create")

        self.assertEqual(create[create.index("--workdir") + 1], "/workspace/repo/module/core")


class TestExecution(ExecutorTestCase):
    def test_the_repository_copy_exists_during_the_run_and_is_thrown_away(self) -> None:
        docker = FakeDocker()

        execute(docker, self.request())
        source = FakeDocker.mount_source(docker.call("create"), "/workspace/repo")

        self.assertEqual(docker.seen_repository, [True])
        self.assertFalse(Path(source).exists())

    def test_the_output_folder_exists_before_the_container_is_created(self) -> None:
        # A folder created by the runtime belongs to root, and the tool has no privileges.
        docker = FakeDocker()

        execute(docker, self.request())

        self.assertEqual(docker.seen_output, [True])

    def test_the_state_of_the_container_becomes_canonical_evidence(self) -> None:
        docker = FakeDocker()

        outcome = execute(docker, self.request())

        self.assertEqual(outcome.started_at_utc, "2026-09-16T00:18:24.925339Z")
        self.assertEqual(outcome.completed_at_utc, "2026-09-16T00:18:37.500000Z")
        self.assertEqual(outcome.native_exit_code, 0)
        self.assertEqual((outcome.stdout, outcome.stderr), ("out", "err"))
        self.assertTrue(outcome.has_receipt)

    def test_a_container_that_never_started_leaves_no_receipt(self) -> None:
        never = "0001-01-01T00:00:00Z|0001-01-01T00:00:00Z|0"
        docker = FakeDocker(inspect=DockerResult(0, never))

        outcome = execute(docker, self.request())

        self.assertIsNone(outcome.started_at_utc)
        self.assertFalse(outcome.has_receipt)

    def test_a_timeout_kills_the_container(self) -> None:
        state = "2026-09-16T00:18:24.000000000Z|2026-09-16T00:18:25.000000000Z|137"
        docker = FakeDocker(wait=DockerResult(-1, timed_out=True), inspect=DockerResult(0, state))

        outcome = execute(docker, self.request())

        self.assertTrue(outcome.timed_out)
        self.assertEqual(outcome.native_exit_code, 137)
        self.assertIn("kill", docker.subcommands())

    def test_the_container_is_removed_even_when_it_fails_to_start(self) -> None:
        docker = FakeDocker(start=DockerResult(1, stderr="fixture"))

        outcome = execute(docker, self.request())

        self.assertEqual(docker.subcommands(), ["create", "start", "rm"])
        self.assertFalse(outcome.has_receipt)

    def test_a_container_that_cannot_be_created_stops_the_attempt(self) -> None:
        docker = FakeDocker(create=DockerResult(1, stderr="fixture: no such image"))

        with self.assertRaises(DockerError):
            execute(docker, self.request())

    def test_the_produced_files_are_collected(self) -> None:
        docker = FakeDocker()
        output = self.folder / "raw"
        output.mkdir()
        (output / "report.xml").write_text("<f/>\n", encoding="utf-8")

        outcome = execute(docker, self.request())

        self.assertEqual([path.name for path in outcome.output_files], ["report.xml"])


class TestImagesAndContainers(ExecutorTestCase):
    def test_building_an_image_reads_its_digest(self) -> None:
        docker = FakeDocker(image=DockerResult(0, DIGEST), build=DockerResult(0, "step 1\n"))

        build = build_image(
            docker,
            recipe=self.folder / "fixture.Dockerfile",
            context=self.folder,
            tag="fixture:test",
        )

        self.assertEqual(build.digest, DIGEST)
        self.assertIn("step 1", build.log)

    def test_a_failed_build_is_reported_even_when_an_old_image_still_answers(self) -> None:
        failed = FakeDocker(build=DockerResult(1, stderr="fixture"), image=DockerResult(0, DIGEST))

        with self.assertRaises(DockerError) as error:
            build_image(failed, recipe=self.folder / "f", context=self.folder, tag="fixture:test")

        self.assertIn("could not be built", str(error.exception))

    def test_an_image_without_a_digest_is_reported(self) -> None:
        without_digest = FakeDocker(image=DockerResult(0, "fixture:test"))

        with self.assertRaises(DockerError):
            image_digest(without_digest, "fixture:test")

    def test_a_machine_without_a_container_runtime_is_only_unavailable(self) -> None:
        absent = DockerCli(executable="docker-that-does-not-exist")

        self.assertFalse(is_available(absent))
        self.assertEqual(absent(["version"]).exit_code, -1)

    def test_an_attempt_container_is_active_only_while_it_runs(self) -> None:
        running = FakeDocker(inspect=DockerResult(0, "true"))
        stopped = FakeDocker(inspect=DockerResult(0, "false"))
        absent = FakeDocker(inspect=DockerResult(1, stderr="No such object"))

        self.assertTrue(container_is_active(running, "fixture-attempt-1"))
        self.assertFalse(container_is_active(stopped, "fixture-attempt-1"))
        self.assertFalse(container_is_active(absent, "fixture-attempt-1"))


class TestPreservation(ExecutorTestCase):
    def test_the_logs_and_the_receipt_are_preserved(self) -> None:
        root = ArtifactsRoot(self.folder / "artifacts")
        attempt = root.condition_attempt("java-general-coverage-jacoco-full", 1)
        output = attempt / "raw"
        output.mkdir(parents=True)
        (output / "report.xml").write_text("<f/>\n", encoding="utf-8")
        outcome = execute(FakeDocker(), self.request(output_folder=output))

        receipt = preserve_execution(root, attempt, outcome)

        self.assertEqual((attempt / "stdout.log").read_text(encoding="utf-8"), "out")
        self.assertEqual((attempt / "stderr.log").read_text(encoding="utf-8"), "err")
        self.assertEqual(receipt["native_exit_code"], 0)
        self.assertEqual(
            receipt["output_paths"],
            ["conditions/java-general-coverage-jacoco-full/attempts/attempt-1/raw/report.xml"],
        )
        root.read_json(root.relative(attempt / "native-exit.json"), "native-exit")

    def test_without_a_native_process_only_the_logs_are_preserved(self) -> None:
        root = ArtifactsRoot(self.folder / "artifacts")
        attempt = root.condition_attempt("java-general-coverage-jacoco-full", 1)
        docker = FakeDocker(start=DockerResult(1, stderr="fixture"))
        outcome = execute(docker, self.request(output_folder=attempt / "raw"))

        receipt = preserve_execution(root, attempt, outcome)

        self.assertIsNone(receipt)
        self.assertTrue((attempt / "stderr.log").exists())
        self.assertFalse((attempt / "native-exit.json").exists())

    def test_an_invalid_receipt_never_reaches_the_disk(self) -> None:
        root = ArtifactsRoot(self.folder / "artifacts")
        attempt = root.condition_attempt("java-general-coverage-jacoco-full", 1)
        broken = command(timeout_seconds=0)
        outcome = execute(FakeDocker(), self.request(command=broken, output_folder=attempt / "raw"))

        with self.assertRaises(InvalidDocumentError):
            preserve_execution(root, attempt, outcome)

        self.assertFalse((attempt / "native-exit.json").exists())


if __name__ == "__main__":
    unittest.main()
