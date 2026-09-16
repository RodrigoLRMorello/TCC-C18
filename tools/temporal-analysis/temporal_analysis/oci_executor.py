"""Docker-backed OCI execution with immutable pilot evidence."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import TypeAlias

from temporal_analysis.artifacts import ArtifactStore
from temporal_analysis.path_validation import is_relative_posix_path


JsonDocument: TypeAlias = Mapping[str, object]
_IMAGE_DIGEST_PATTERN = re.compile(r"^sha256:[0-9a-f]{64}$")
_CONTAINER_REPOSITORY = "/workspace/repo"
_CONTAINER_OUTPUT = "/output/raw"
_CONTAINER_FILTER = "/input/filter"
_SUPPORTED_SYSCTLS = {"net.ipv4.ip_unprivileged_port_start": "1024"}


class OciExecutionError(RuntimeError):
    """Raised when Docker cannot provide the isolation required by the pilot."""


@dataclass(frozen=True)
class OciEnvironment:
    """Resolved, immutable Docker settings for one pilot environment."""

    image_digest: str
    user: str
    locale: str
    timezone: str
    network: str
    sysctls: tuple[tuple[str, str], ...] = ()

    def validate(self) -> None:
        """Reject a runtime configuration that diverges from the pilot contract."""
        if not _IMAGE_DIGEST_PATTERN.fullmatch(self.image_digest):
            raise OciExecutionError("image_digest must be a sha256 Docker image ID")
        if not self.user:
            raise OciExecutionError("Docker execution requires an unprivileged user")
        if self.user in {"root", "0", "0:0"}:
            raise OciExecutionError("Docker execution cannot use a privileged user")
        if self.locale != "C.UTF-8":
            raise OciExecutionError("Docker execution requires locale C.UTF-8")
        if self.timezone != "UTC":
            raise OciExecutionError("Docker execution requires timezone UTC")
        if self.network != "none":
            raise OciExecutionError("Docker execution requires network none")
        if tuple(sorted(set(self.sysctls))) != self.sysctls:
            raise OciExecutionError("Docker sysctls must be unique and ordered")
        for name, value in self.sysctls:
            if _SUPPORTED_SYSCTLS.get(name) != value:
                raise OciExecutionError(f"unsupported Docker sysctl: {name}={value}")


@dataclass(frozen=True)
class ImageBuild:
    """The addressable result and raw command evidence of one Docker build."""

    image_digest: str
    started_at_utc: str
    completed_at_utc: str
    argv: tuple[str, ...]
    stdout: bytes
    stderr: bytes


@dataclass(frozen=True)
class NativeExecution:
    """Native process outcome recorded before normalization begins."""

    attempt_path: str
    image_digest: str
    started_at_utc: str
    completed_at_utc: str
    execution_duration_seconds: float
    native_exit_code: int | None
    timed_out: bool
    raw_artifact_paths: tuple[str, ...]
    container_inspection: Mapping[str, object]


class DockerOciExecutor:
    """Build and run Linux OCI images through the Docker CLI without a shell."""

    def __init__(self, docker_command: str = "docker") -> None:
        self.docker_command = docker_command

    def build_image(
        self,
        *,
        recipe_path: Path,
        build_context: Path,
        image_tag: str,
    ) -> ImageBuild:
        """Build one tagged image and return the immutable image ID reported by Docker."""
        if not recipe_path.is_file():
            raise OciExecutionError(f"Docker recipe is not a file: {recipe_path}")
        if not build_context.is_dir():
            raise OciExecutionError(f"Docker build context is not a directory: {build_context}")
        if not image_tag or image_tag.startswith("-"):
            raise OciExecutionError("Docker image tag must be a non-option string")

        with tempfile.TemporaryDirectory(prefix="temporal-analysis-image-") as temporary:
            image_id_path = Path(temporary) / "image-id.txt"
            argv = (
                self.docker_command,
                "build",
                "--iidfile",
                str(image_id_path),
                "--file",
                str(recipe_path),
                "--tag",
                image_tag,
                str(build_context),
            )
            started = datetime.now(timezone.utc)
            completed = self._run(argv)
            finished = datetime.now(timezone.utc)
            if completed.returncode != 0:
                raise OciExecutionError(
                    "Docker image build failed: " + _decode_output(completed.stderr)
                )
            if not image_id_path.is_file():
                raise OciExecutionError("Docker build did not write an image ID")
            image_digest = image_id_path.read_text(encoding="utf-8").strip()

        if not _IMAGE_DIGEST_PATTERN.fullmatch(image_digest):
            raise OciExecutionError(
                f"Docker build returned a non-digest image ID: {image_digest!r}"
            )
        return ImageBuild(
            image_digest=image_digest,
            started_at_utc=_timestamp(started),
            completed_at_utc=_timestamp(finished),
            argv=argv,
            stdout=_output_bytes(completed.stdout),
            stderr=_output_bytes(completed.stderr),
        )

    def preserve_image_build(
        self,
        artifacts: ArtifactStore,
        receipt_path: str,
        build: ImageBuild,
    ) -> Path:
        """Preserve a build receipt and its logs as immutable preflight evidence."""
        receipt_parent = PurePosixPath(receipt_path).parent
        if str(receipt_parent) == ".":
            stdout_path = "image-build.stdout.log"
            stderr_path = "image-build.stderr.log"
        else:
            stdout_path = f"{receipt_parent.as_posix()}/image-build.stdout.log"
            stderr_path = f"{receipt_parent.as_posix()}/image-build.stderr.log"

        artifacts.write_immutable_bytes(stdout_path, build.stdout)
        artifacts.write_immutable_bytes(stderr_path, build.stderr)
        receipt = {
            "runtime": "docker",
            "image_digest": build.image_digest,
            "started_at_utc": build.started_at_utc,
            "completed_at_utc": build.completed_at_utc,
            "argv": list(build.argv),
            "stdout_path": stdout_path,
            "stderr_path": stderr_path,
        }
        content = (json.dumps(receipt, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode(
            "utf-8"
        )
        return artifacts.write_immutable_bytes(receipt_path, content)

    def execute(
        self,
        *,
        artifacts: ArtifactStore,
        attempt_path: str,
        checkout_path: Path,
        environment: OciEnvironment,
    ) -> NativeExecution:
        """Execute one recorded command in an isolated disposable checkout."""
        environment.validate()
        attempt = artifacts.read_attempt(attempt_path)
        if attempt["image_digest"] != environment.image_digest:
            raise OciExecutionError("attempt image_digest does not match its environment")
        if not checkout_path.is_dir():
            raise OciExecutionError(f"checkout is not a directory: {checkout_path}")

        command = _command_from_attempt(attempt)
        filter_path = artifacts.path(_string_field(attempt, "filter_config_path"))
        if filter_path.is_symlink() or not filter_path.is_file():
            raise OciExecutionError("recorded filter configuration is not a regular file")

        container_name = _string_field(attempt, "container_name")
        timeout_seconds = _positive_int(command, "timeout_seconds")
        output_paths = _string_list(command, "expected_artifacts")
        _validate_output_paths(output_paths)
        resolved_argv = _resolve_command_argv(_string_list(command, "argv"))
        working_directory = _container_working_directory(_string_field(command, "cwd"))

        if artifacts.path(f"{attempt_path}/native-exit.json").exists():
            raise OciExecutionError("attempt already has a native exit receipt")
        if artifacts.path(f"{attempt_path}/result.json").exists():
            raise OciExecutionError("attempt already has a sealed result")

        with tempfile.TemporaryDirectory(prefix="temporal-analysis-run-") as temporary:
            temporary_root = Path(temporary)
            workspace_path = temporary_root / "workspace"
            output_root = temporary_root / "output"
            output_raw_path = output_root / "raw"
            shutil.copytree(checkout_path, workspace_path, symlinks=True)
            _make_workspace_writable(workspace_path)
            output_raw_path.mkdir(parents=True)
            _make_directory_writable(output_root)

            create_argv = self._create_argv(
                container_name=container_name,
                workspace_path=workspace_path,
                output_root=output_root,
                filter_path=filter_path,
                environment=environment,
                working_directory=working_directory,
                command_argv=resolved_argv,
                command_environment=_string_mapping(command, "env"),
            )
            container_created = False
            inspection: Mapping[str, object] = {}
            completed_process: subprocess.CompletedProcess[str] | None = None
            timeout_error: subprocess.TimeoutExpired | None = None
            started: datetime | None = None
            finished: datetime | None = None
            try:
                created = self._run(create_argv)
                if created.returncode != 0:
                    raise OciExecutionError(
                        "Docker container creation failed: " + _decode_output(created.stderr)
                    )
                container_created = True
                started = datetime.now(timezone.utc)
                try:
                    completed_process = self._run(
                        (self.docker_command, "start", "--attach", container_name),
                        timeout=timeout_seconds,
                    )
                except subprocess.TimeoutExpired as error:
                    timeout_error = error
                finally:
                    finished = datetime.now(timezone.utc)

                inspection = self._inspect_container(container_name)
            finally:
                if container_created:
                    self._remove_container(container_name)

            assert started is not None
            assert finished is not None
            stdout, stderr = _execution_logs(completed_process, timeout_error)
            artifacts.write_immutable_bytes(f"{attempt_path}/stdout.log", stdout)
            artifacts.write_immutable_bytes(f"{attempt_path}/stderr.log", stderr)
            raw_paths = _preserve_output_files(artifacts, attempt_path, output_root)
            duration = (finished - started).total_seconds()

        if timeout_error is not None:
            _seal_timeout_result(
                artifacts,
                attempt_path,
                attempt,
                started_at_utc=_timestamp(started),
                completed_at_utc=_timestamp(finished),
                duration=duration,
                raw_artifact_paths=raw_paths,
            )
            return NativeExecution(
                attempt_path=attempt_path,
                image_digest=environment.image_digest,
                started_at_utc=_timestamp(started),
                completed_at_utc=_timestamp(finished),
                execution_duration_seconds=duration,
                native_exit_code=None,
                timed_out=True,
                raw_artifact_paths=raw_paths,
                container_inspection=inspection,
            )

        assert completed_process is not None
        receipt = {
            "command": command,
            "started_at_utc": _timestamp(started),
            "completed_at_utc": _timestamp(finished),
            "native_exit_code": completed_process.returncode,
            "raw_artifact_paths": list(raw_paths),
        }
        artifacts.write_native_exit(attempt_path, receipt)
        return NativeExecution(
            attempt_path=attempt_path,
            image_digest=environment.image_digest,
            started_at_utc=_timestamp(started),
            completed_at_utc=_timestamp(finished),
            execution_duration_seconds=duration,
            native_exit_code=completed_process.returncode,
            timed_out=False,
            raw_artifact_paths=raw_paths,
            container_inspection=inspection,
        )

    def _create_argv(
        self,
        *,
        container_name: str,
        workspace_path: Path,
        output_root: Path,
        filter_path: Path,
        environment: OciEnvironment,
        working_directory: str,
        command_argv: Sequence[str],
        command_environment: Mapping[str, str],
    ) -> tuple[str, ...]:
        mounts = (
            _mount(workspace_path, _CONTAINER_REPOSITORY, writable=True),
            _mount(output_root, "/output", writable=True),
            _mount(filter_path, _CONTAINER_FILTER, writable=False),
        )
        argv: list[str] = [
            self.docker_command,
            "create",
            "--name",
            container_name,
            "--network",
            "none",
            "--user",
            environment.user,
            "--read-only",
            "--workdir",
            working_directory,
            "--env",
            "TZ=UTC",
            "--env",
            "LANG=C.UTF-8",
            "--env",
            "LC_ALL=C.UTF-8",
        ]
        for name, value in environment.sysctls:
            argv.extend(("--sysctl", f"{name}={value}"))
        for name in sorted(command_environment):
            argv.extend(("--env", f"{name}={command_environment[name]}"))
        for mount in mounts:
            argv.extend(("--mount", mount))
        argv.append(environment.image_digest)
        argv.extend(command_argv)
        return tuple(argv)

    def _inspect_container(self, container_name: str) -> Mapping[str, object]:
        completed = self._run((self.docker_command, "container", "inspect", container_name))
        if completed.returncode != 0:
            raise OciExecutionError(
                "Docker could not inspect the completed container: "
                + _decode_output(completed.stderr)
            )
        try:
            document = json.loads(completed.stdout)
        except json.JSONDecodeError as error:
            raise OciExecutionError("Docker returned invalid container inspection JSON") from error
        if not isinstance(document, list) or len(document) != 1 or not isinstance(document[0], dict):
            raise OciExecutionError("Docker returned an unexpected container inspection")
        return document[0]

    def _remove_container(self, container_name: str) -> None:
        completed = self._run((self.docker_command, "container", "rm", "--force", container_name))
        if completed.returncode != 0:
            raise OciExecutionError(
                "Docker could not remove the execution container: "
                + _decode_output(completed.stderr)
            )

    @staticmethod
    def _run(
        argv: Sequence[str],
        *,
        timeout: int | None = None,
    ) -> subprocess.CompletedProcess[str]:
        try:
            return subprocess.run(
                argv,
                check=False,
                shell=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
        except FileNotFoundError as error:
            raise OciExecutionError("Docker CLI is not available on the host") from error


def _command_from_attempt(attempt: JsonDocument) -> Mapping[str, object]:
    command = attempt["command"]
    if not isinstance(command, Mapping):
        raise OciExecutionError("attempt command is not an object")
    return command


def _string_field(document: Mapping[str, object], field: str) -> str:
    value = document[field]
    if not isinstance(value, str):
        raise OciExecutionError(f"{field} must be a string")
    return value


def _positive_int(document: Mapping[str, object], field: str) -> int:
    value = document[field]
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise OciExecutionError(f"{field} must be a positive integer")
    return value


def _string_list(document: Mapping[str, object], field: str) -> list[str]:
    value = document[field]
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise OciExecutionError(f"{field} must be an array of strings")
    return value


def _string_mapping(document: Mapping[str, object], field: str) -> Mapping[str, str]:
    value = document[field]
    if not isinstance(value, Mapping) or not all(
        isinstance(key, str) and isinstance(item, str) for key, item in value.items()
    ):
        raise OciExecutionError(f"{field} must be an object mapping strings to strings")
    return value


def _resolve_command_argv(argv: Sequence[str]) -> tuple[str, ...]:
    substitutions = {
        "{repo}": _CONTAINER_REPOSITORY,
        "{output}": _CONTAINER_OUTPUT,
        "{filter}": _CONTAINER_FILTER,
    }
    return tuple(substitutions.get(item, item) for item in argv)


def _container_working_directory(cwd: str) -> str:
    if cwd == "repo-root":
        return _CONTAINER_REPOSITORY
    if not is_relative_posix_path(cwd):
        raise OciExecutionError("command cwd must be repo-root or a safe repository path")
    return f"{_CONTAINER_REPOSITORY}/{cwd}"


def _validate_output_paths(paths: Sequence[str]) -> None:
    for path in paths:
        if not is_relative_posix_path(path):
            raise OciExecutionError(f"expected artifact path is unsafe: {path!r}")


def _mount(source: Path, destination: str, *, writable: bool) -> str:
    source_text = str(source.resolve())
    if "," in source_text:
        raise OciExecutionError("Docker bind-mount paths cannot contain commas")
    readonly = "false" if writable else "true"
    return f"type=bind,src={source_text},dst={destination},readonly={readonly}"


def _make_workspace_writable(workspace_path: Path) -> None:
    for directory, _, files in os.walk(workspace_path, followlinks=False):
        directory_path = Path(directory)
        if not directory_path.is_symlink():
            _make_directory_writable(directory_path)
        for filename in files:
            file_path = directory_path / filename
            if not file_path.is_symlink():
                file_path.chmod(file_path.stat().st_mode | 0o222)


def _make_directory_writable(path: Path) -> None:
    path.chmod(path.stat().st_mode | 0o222)


def _execution_logs(
    completed: subprocess.CompletedProcess[str] | None,
    timeout_error: subprocess.TimeoutExpired | None,
) -> tuple[bytes, bytes]:
    if timeout_error is not None:
        return _output_bytes(timeout_error.stdout), _output_bytes(timeout_error.stderr)
    assert completed is not None
    return _output_bytes(completed.stdout), _output_bytes(completed.stderr)


def _preserve_output_files(
    artifacts: ArtifactStore,
    attempt_path: str,
    output_root: Path,
) -> tuple[str, ...]:
    files: list[tuple[str, Path]] = []
    for source in sorted(output_root.rglob("*")):
        if source.is_symlink():
            raise OciExecutionError(f"native output cannot be a symbolic link: {source}")
        if source.is_file():
            relative = source.relative_to(output_root).as_posix()
            files.append((relative, source))
    for relative, source in files:
        artifacts.write_immutable_file(f"{attempt_path}/{relative}", source)
    return tuple(relative for relative, _ in files)


def _seal_timeout_result(
    artifacts: ArtifactStore,
    attempt_path: str,
    attempt: JsonDocument,
    *,
    started_at_utc: str,
    completed_at_utc: str,
    duration: float,
    raw_artifact_paths: Sequence[str],
) -> None:
    result: dict[str, object] = {
        "attempt_number": attempt["attempt_number"],
        "result_status": "failed-technical",
        "reason_code": "command-timeout",
        "message": "The native command exceeded its recorded timeout.",
        "started_at_utc": started_at_utc,
        "completed_at_utc": completed_at_utc,
        "execution_duration_seconds": duration,
        "native_exit_code": None,
        "raw_artifact_paths": list(raw_artifact_paths),
        "retry_reason": "command-timeout" if attempt["attempt_number"] == 2 else None,
    }
    if "condition_id" in attempt:
        result["condition_id"] = attempt["condition_id"]
    else:
        result["qualification_key"] = attempt["qualification_key"]
    artifacts.write_result(attempt_path, result)


def _timestamp(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds").replace(
        "+00:00", "Z"
    )


def _output_bytes(value: object) -> bytes:
    if value is None:
        return b""
    if isinstance(value, bytes):
        return value
    if isinstance(value, str):
        return value.encode("utf-8", errors="replace")
    raise OciExecutionError("Docker returned an unsupported output value")


def _decode_output(value: object) -> str:
    return _output_bytes(value).decode("utf-8", errors="replace").strip()
