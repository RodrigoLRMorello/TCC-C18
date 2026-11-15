"""Execution of one command in an OCI container, with its receipt (plan, Sections 4.4 and 5)."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from temporal_analysis.artifacts import ArtifactsRoot
from temporal_analysis.csv_documents import format_timestamp

# Paths of the three inputs inside the container; Section 4.2.2 allows only these tokens.
REPOSITORY_PATH = "/workspace/repo"
OUTPUT_PATH = "/workspace/output"
FILTER_PATH = "/workspace/filter"
# Section 5: the only writable place outside the mounts, in memory and bounded.
TEMPORARY_MOUNT = "/tmp:rw,nosuid,size=1g"
# The memory of a container, with no swap beyond it. A suite that needs more is killed inside its
# own container (exit code 137) and the attempt fails, instead of exhausting the host: without a
# bound, the kernel picks its victims among the desktop processes, which have the higher OOM scores,
# and leaves the suite running. A suite that fits measures the same with or without the bound.
# The default fits the 7.6 GB machine of the batch; a machine with more memory raises the bound with
# TCC_CONTAINER_MEMORY (a docker size, such as 12g), read when each attempt starts.
DEFAULT_MEMORY_LIMIT = "5g"
MEMORY_VARIABLE = "TCC_CONTAINER_MEMORY"
MEMORY_SIZE = re.compile(r"[1-9][0-9]*[kmg]")
# No core files. Some suites crash a child process on purpose (pytest tests its fault handler), and
# the core pattern of the host hands every dump to the host's collector, outside the container, where
# the dumps pile up on the disk of the machine. A crash is still a crash: only the file is not written.
CORE_LIMIT = "core=0"
STDOUT_LOG = "stdout.log"
STDERR_LOG = "stderr.log"
RECEIPT_RECORD = "native-exit.json"
# Docker writes this instant when the container never started or never finished.
NEVER = "0001-01-01"
DOCKER_TIMESTAMP = re.compile(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(\.\d+)?Z")
STATE_FORMAT = "{{.State.StartedAt}}|{{.State.FinishedAt}}|{{.State.ExitCode}}"
KILL_TIMEOUT_SECONDS = 60


@dataclass(frozen=True)
class DockerResult:
    """What a docker command answered."""

    exit_code: int
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False


Docker = Callable[..., DockerResult]


class DockerError(Exception):
    """Raised when a docker command fails."""


class DockerCli:
    """The real docker command line; the tests substitute it."""

    def __init__(self, executable: str = "docker") -> None:
        self.executable = executable

    def __call__(self, arguments: Sequence[str], timeout: float | None = None) -> DockerResult:
        try:
            finished = subprocess.run(
                [self.executable, *arguments],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as expired:
            return DockerResult(
                exit_code=-1,
                stdout=_text(expired.stdout),
                stderr=_text(expired.stderr),
                timed_out=True,
            )
        except OSError as error:
            # A machine without a container runtime answers like a failed command, not a crash.
            return DockerResult(exit_code=-1, stderr=str(error))
        return DockerResult(finished.returncode, finished.stdout, finished.stderr)


@dataclass(frozen=True)
class ImageBuild:
    """A recipe built into an image, identified by the digest of its content."""

    digest: str
    tag: str
    log: str


@dataclass(frozen=True)
class ExecutionRequest:
    """Everything the executor needs for one attempt."""

    container_name: str
    image_digest: str
    command: Mapping[str, Any]
    environment: Mapping[str, Any]
    repository: Path
    output_folder: Path
    filter_file: Path | None = None


@dataclass(frozen=True)
class ExecutionOutcome:
    """What the native process left behind."""

    effective_command: Mapping[str, Any]
    started_at_utc: str | None
    completed_at_utc: str | None
    native_exit_code: int | None
    stdout: str
    stderr: str
    timed_out: bool
    output_files: tuple[Path, ...]

    @property
    def has_receipt(self) -> bool:
        """A receipt exists only when the native process started and ended."""
        return None not in (self.started_at_utc, self.completed_at_utc, self.native_exit_code)


def is_available(docker: Docker) -> bool:
    """True when a container runtime answers."""
    return docker(["version", "--format", "{{.Server.Version}}"], timeout=60).exit_code == 0


def build_image(
    docker: Docker, *, recipe: Path, context: Path, tag: str, timeout: float = 1800
) -> ImageBuild:
    """Build the recipe of an environment and read the digest of the built image."""
    arguments = ["build", "--file", str(recipe), "--tag", tag, str(context)]
    result = docker(arguments, timeout=timeout)
    if result.exit_code != 0:
        raise DockerError(f"the image {tag!r} could not be built: {result.stderr.strip()}")
    return ImageBuild(digest=image_digest(docker, tag), tag=tag, log=result.stdout + result.stderr)


def image_digest(docker: Docker, reference: str) -> str:
    """Digest of the image content, the identifier every execution uses."""
    result = docker(["image", "inspect", "--format", "{{.Id}}", reference])
    digest = result.stdout.strip()
    if result.exit_code != 0 or not digest.startswith("sha256:"):
        raise DockerError(f"the image {reference!r} has no digest: {result.stderr.strip()}")
    return digest


def memory_limit() -> str:
    """The memory bound of a container: TCC_CONTAINER_MEMORY when it is set, the default otherwise."""
    value = os.environ.get(MEMORY_VARIABLE, "").strip().lower()
    if not value:
        return DEFAULT_MEMORY_LIMIT
    if MEMORY_SIZE.fullmatch(value) is None:
        raise DockerError(f"{MEMORY_VARIABLE} must be a docker size such as 12g, not {value!r}")
    return value


def container_is_active(docker: Docker, name: str) -> bool:
    """True while the container of an attempt is still running (plan, Section 4.4)."""
    result = docker(["inspect", "--format", "{{.State.Running}}", name])
    return result.exit_code == 0 and result.stdout.strip() == "true"


def execute(docker: Docker, request: ExecutionRequest) -> ExecutionOutcome:
    """Run the command of an attempt in an isolated container and collect its evidence."""
    argv = [_replace_tokens(argument) for argument in request.command["argv"]]
    memory = memory_limit()
    request.output_folder.mkdir(parents=True, exist_ok=True)
    started = completed = None
    exit_code = None
    logs = DockerResult(exit_code=0)
    timed_out = False
    with tempfile.TemporaryDirectory(prefix="temporal-analysis-") as workspace:
        # Section 5: the repository is a disposable copy, thrown away with this folder.
        repository = Path(workspace) / "repo"
        shutil.copytree(request.repository, repository)
        creation = docker(_create_arguments(request, repository, argv, memory))
        if creation.exit_code != 0:
            raise DockerError(f"the container could not be created: {creation.stderr.strip()}")
        try:
            start = docker(["start", request.container_name])
            if start.exit_code == 0:
                waited = docker(
                    ["wait", request.container_name], timeout=request.command["timeout_seconds"]
                )
                timed_out = waited.timed_out
                if timed_out:
                    docker(["kill", request.container_name])
                    docker(["wait", request.container_name], timeout=KILL_TIMEOUT_SECONDS)
                started, completed, exit_code = _container_state(docker, request.container_name)
                logs = docker(["logs", request.container_name])
        finally:
            docker(["rm", "--force", request.container_name])
    outputs = tuple(sorted(item for item in request.output_folder.rglob("*") if item.is_file()))
    return ExecutionOutcome(
        effective_command={**request.command, "argv": argv},
        started_at_utc=started,
        completed_at_utc=completed,
        native_exit_code=exit_code,
        stdout=logs.stdout,
        stderr=logs.stderr,
        timed_out=timed_out,
        output_files=outputs,
    )


def preserve_execution(
    root: ArtifactsRoot, folder: Path, outcome: ExecutionOutcome
) -> dict[str, Any] | None:
    """Preserve the logs and, when the native process ran, the receipt of the attempt."""
    root.write_text(root.relative(folder / STDOUT_LOG), outcome.stdout)
    root.write_text(root.relative(folder / STDERR_LOG), outcome.stderr)
    if not outcome.has_receipt:
        return None
    receipt = {
        "command": dict(outcome.effective_command),
        "started_at_utc": outcome.started_at_utc,
        "completed_at_utc": outcome.completed_at_utc,
        "native_exit_code": outcome.native_exit_code,
        "output_paths": [root.relative(path) for path in outcome.output_files],
    }
    root.write_json(root.relative(folder / RECEIPT_RECORD), receipt, "native-exit")
    return receipt


def _create_arguments(
    request: ExecutionRequest, repository: Path, argv: Sequence[str], memory: str
) -> list[str]:
    """The isolation required by Section 5, written as arguments of docker create."""
    environment, command = request.environment, request.command
    cwd = command["cwd"]
    workdir = REPOSITORY_PATH if cwd == "repo-root" else f"{REPOSITORY_PATH}/{cwd}"
    arguments = [
        "create",
        "--name", request.container_name,
        "--user", environment["user"],
        "--network", environment["network"],
        "--read-only",
        # Without this, the kernel lets an unprivileged user bind the privileged ports, which the
        # container inherits as 0. The suite of tornado checks that such a bind fails for a user
        # without privileges, so the isolation must hold the same boundary as the host.
        "--sysctl", "net.ipv4.ip_unprivileged_port_start=1024",
        # A read-only root leaves a test suite with nowhere to write a temporary file, and the
        # bind mounts cannot replace it: an unlinked temporary file, which is what the standard
        # libraries create, fails on them. This private in-memory folder is discarded with the
        # container, is shared with nothing and is bounded, so it changes no result.
        "--tmpfs", TEMPORARY_MOUNT,
        "--memory", memory,
        "--memory-swap", memory,
        "--ulimit", CORE_LIMIT,
        "--workdir", workdir,
        "--env", f"TZ={environment['timezone']}",
        "--env", f"LANG={environment['locale']}",
        "--env", f"LC_ALL={environment['locale']}",
    ]
    for name, value in sorted(command["env"].items()):
        arguments += ["--env", f"{name}={value}"]
    arguments += ["--mount", _mount(repository, REPOSITORY_PATH)]
    arguments += ["--mount", _mount(request.output_folder, OUTPUT_PATH)]
    if request.filter_file is not None:
        arguments += ["--mount", _mount(request.filter_file, FILTER_PATH, read_only=True)]
    return [*arguments, request.image_digest, *argv]


def _mount(source: Path, target: str, read_only: bool = False) -> str:
    mount = f"type=bind,source={source.resolve().as_posix()},target={target}"
    return f"{mount},readonly" if read_only else mount


def _replace_tokens(argument: str) -> str:
    tokens = (("{repo}", REPOSITORY_PATH), ("{output}", OUTPUT_PATH), ("{filter}", FILTER_PATH))
    for token, path in tokens:
        argument = argument.replace(token, path)
    return argument


def _container_state(docker: Docker, name: str) -> tuple[str | None, str | None, int | None]:
    result = docker(["inspect", "--format", STATE_FORMAT, name])
    if result.exit_code != 0:
        return None, None, None
    parts = result.stdout.strip().split("|")
    if len(parts) != 3:
        return None, None, None
    started, completed, exit_code = parts
    return _timestamp(started), _timestamp(completed), _exit_code(exit_code)


def _timestamp(text: str) -> str | None:
    """Canonical timestamp of a docker instant, whose fraction has nanoseconds."""
    text = text.strip()
    match = DOCKER_TIMESTAMP.fullmatch(text)
    if match is None or text.startswith(NEVER):
        return None
    seconds, fraction = match.groups()
    microseconds = int((fraction or ".0")[1:7].ljust(6, "0"))
    moment = datetime.strptime(seconds, "%Y-%m-%dT%H:%M:%S")
    return format_timestamp(moment.replace(tzinfo=timezone.utc, microsecond=microseconds))


def _exit_code(text: str) -> int | None:
    text = text.strip()
    return int(text) if text.lstrip("-").isdigit() else None


def _text(value: Any) -> str:
    if value is None:
        return ""
    return value.decode("utf-8", errors="replace") if isinstance(value, bytes) else str(value)
