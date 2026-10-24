"""Docker Linux commands in disposable copies with immutable native receipts."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from mutation_analysis.evidence.artifacts import write_immutable_bytes, write_json_once
from mutation_analysis.history.git import GitRepository as _GitRepository, validate_checkout
from mutation_analysis.evidence.paths import contained_path, is_relative_posix_path


class OciExecutionError(RuntimeError):
    """Isolation or native evidence is unavailable; never imply command success."""


@dataclass(frozen=True)
class NativeExecution:
    image_digest: str | None
    state: str
    native_exit_code: int | None
    timed_out: bool
    duration_seconds: float | None
    receipt_path: Path


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _bytes(value: bytes | str | None) -> bytes:
    return value.encode("utf-8") if isinstance(value, str) else value or b""


def _require_empty_output(output: Path) -> None:
    contained_path(output, "receipt.json")
    if output.exists() and any(output.iterdir()):
        raise OciExecutionError(f"output directory already contains evidence: {output}")


class DockerOciExecutor:
    """Only Docker/Git infrastructure runs on the host; project argv runs in OCI."""

    def __init__(
        self, *, user: str = "65532:65532",
        docker_command: str = "docker",
    ) -> None:
        if not isinstance(user, str) or not re.fullmatch(
            r"[a-zA-Z0-9_.-]+(?::[a-zA-Z0-9_.-]+)?", user,
        ):
            raise OciExecutionError("container_user: expected a Docker user or UID:GID")
        if user.split(":")[0] == "root" or (
            user.split(":")[0].isdigit() and int(user.split(":")[0]) == 0
        ):
            raise OciExecutionError("container_user: root is forbidden")
        self.user = user
        self.docker_command = docker_command

    def _run(
        self, argv: Sequence[str], *, timeout: int = 30,
    ) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            list(argv), shell=False, check=False, capture_output=True, timeout=timeout,
        )

    def build_image(
        self, *, dockerfile: Path, build_context: Path, output_dir: Path,
        timeout: int = 3600,
    ) -> NativeExecution:
        """Preserve iidfile, logs and failures; builds never occur inside execute."""
        _require_empty_output(output_dir)
        if not dockerfile.is_file() or not build_context.is_dir():
            raise OciExecutionError("image build requires an existing Dockerfile and context")
        if type(timeout) is not int or timeout <= 0:
            raise OciExecutionError("build timeout must be a positive integer")
        with tempfile.TemporaryDirectory(prefix="mutation-image-") as temporary:
            iidfile = Path(temporary) / "image-id.txt"
            argv = [self.docker_command, "build", "--iidfile", str(iidfile),
                    "--file", str(dockerfile.resolve()), str(build_context.resolve())]
            started = _utc_now()
            start_ns = time.perf_counter_ns()
            stdout = stderr = b""
            timed_out = False
            exit_code = None
            error = None
            digest = None
            try:
                completed = self._run(argv, timeout=timeout)
                stdout, stderr = completed.stdout, completed.stderr
                exit_code = completed.returncode
                if exit_code == 0:
                    digest = iidfile.read_text(encoding="utf-8").strip()
                    self._validate_digest(digest)
                    self._validate_linux_image(digest)
            except subprocess.TimeoutExpired as cause:
                stdout, stderr = _bytes(cause.stdout), _bytes(cause.stderr)
                timed_out = True
                error = "image build exceeded command timeout"
            except (OSError, OciExecutionError) as cause:
                error = str(cause)
            duration = (time.perf_counter_ns() - start_ns) / 1_000_000_000
            if iidfile.is_file():
                write_immutable_bytes(output_dir, "image-id.txt", iidfile.read_bytes())
            state = "completed" if exit_code == 0 and error is None else "blocked"
            receipt = {
                "kind": "image-build", "state": state, "image_digest": digest,
                "argv": argv, "native_exit_code": exit_code, "timed_out": timed_out,
                "duration_seconds": duration, "started_at_utc": started,
                "completed_at_utc": _utc_now(), "error": error,
                "timeout_seconds": timeout,
                "iidfile_path": "image-id.txt" if iidfile.is_file() else None,
                "stdout_path": "stdout.log", "stderr_path": "stderr.log",
            }
            write_immutable_bytes(output_dir, "stdout.log", stdout)
            write_immutable_bytes(output_dir, "stderr.log", stderr)
            path = write_json_once(output_dir, "receipt.json", receipt)
            return NativeExecution(digest, state, exit_code, timed_out, duration, path)

    @staticmethod
    def _validate_digest(digest: str) -> None:
        if not isinstance(digest, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
            raise OciExecutionError("image_digest: expected a complete sha256 image ID")

    def _validate_linux_image(self, digest: str) -> None:
        result = self._run([self.docker_command, "image", "inspect", digest])
        try:
            image = json.loads(result.stdout)[0]
            if result.returncode or image["Os"] != "linux" or image["Id"] != digest:
                raise OciExecutionError("image must resolve to the fixed Linux image ID")
        except (ValueError, KeyError, IndexError, TypeError) as error:
            raise OciExecutionError("invalid Docker image inspection") from error

    def execute(
        self, *, image_digest: str, checkout_path: Path, argv: Sequence[str],
        cwd: str = ".", env: Mapping[str, str] | None = None, timeout: int,
        input_files: Mapping[str, Path] | None = None,
        capture_paths: Sequence[str] = (), output_dir: Path,
    ) -> NativeExecution:
        """Check Git bytes/modes, run in a copy, preserve output before cleanup."""
        self._validate_digest(image_digest)
        _require_empty_output(output_dir)
        if type(timeout) is not int or timeout <= 0:
            raise OciExecutionError("timeout must be a positive integer")
        if isinstance(argv, (str, bytes)) or not argv or not all(
            isinstance(item, str) and item and "\x00" not in item for item in argv
        ):
            raise OciExecutionError("argv must be a nonempty vector without NUL")
        if not is_relative_posix_path(cwd, allow_root=True):
            raise OciExecutionError("cwd must be a safe path in the checkout")
        if isinstance(capture_paths, (str, bytes)) or not all(
            is_relative_posix_path(path) for path in capture_paths
        ):
            raise OciExecutionError("capture_paths must contain configured relative POSIX paths")
        inputs = dict(input_files or {})
        for name, source in inputs.items():
            if (
                not is_relative_posix_path(name) or not isinstance(source, Path)
                or source.is_symlink() or not source.is_file()
            ):
                raise OciExecutionError(f"input_files: unsafe name or nonregular source: {name}")
        environment = dict(env or {})
        for name, value in environment.items():
            if (
                not isinstance(name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name)
                or not isinstance(value, str)
            ):
                raise OciExecutionError("env must map valid names to strings")
            if "\x00" in value or name in {"TZ", "LANG", "LC_ALL"}:
                raise OciExecutionError("env cannot override UTC or C.UTF-8")
        sha = validate_checkout(checkout_path, _GitRepository(checkout_path).resolve_commit("HEAD"))
        errors: list[str] = []
        command_receipt: dict[str, object] = {}
        verification: dict[str, object] = {}
        captured: list[str] = []
        stdout = stderr = b""
        with tempfile.TemporaryDirectory(prefix="mutation-run-") as temporary:
            root = Path(temporary)
            workspace, output, input_root = root / "repo", root / "output", root / "input"
            try:
                self._validate_linux_image(image_digest)
                self._check_links(checkout_path)
                shutil.copytree(checkout_path, workspace, symlinks=True)
                self._check_links(workspace)
                executable_paths = self._verify_git_bytes(checkout_path, workspace, sha)
                for directory, _, files in os.walk(workspace, followlinks=False):
                    Path(directory).chmod(0o777)
                    for filename in files:
                        source = Path(directory) / filename
                        if not source.is_symlink():
                            source.chmod(source.stat().st_mode | 0o666)
                output.mkdir(mode=0o777)
                output.chmod(0o777)
                (output / "raw").mkdir(mode=0o777)
                (output / "raw").chmod(0o777)
                input_root.mkdir()
                for name, source in inputs.items():
                    destination = contained_path(input_root, name)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, destination)
                    destination.chmod(0o444)
                working_path = workspace if cwd == "." else contained_path(workspace, cwd)
                if not working_path.is_dir():
                    raise OciExecutionError("cwd does not exist in disposable checkout")
                mounts = (workspace, output, input_root)
                # Infrastructure shell only; paths remain argv, never shell interpolation.
                probe = ["/bin/sh", "-c",
                         'test "$(id -u)" -ne 0 || exit 90; '
                         'for path do test -x "$path" || exit 91; done',
                         "verify", *[f"/workspace/repo/{path}" for path in executable_paths]]
                verification, probe_stdout, probe_stderr = self._container(
                    image_digest, mounts, probe, ".", {}, min(timeout, 30),
                )
                write_immutable_bytes(output_dir, "verification/stdout.log", probe_stdout)
                write_immutable_bytes(output_dir, "verification/stderr.log", probe_stderr)
                write_json_once(output_dir, "verification/receipt.json", verification)
                if verification["state"] != "completed":
                    raise OciExecutionError("container verification failed; see verification/receipt.json")
                command_receipt, stdout, stderr = self._container(
                    image_digest, mounts, argv, cwd, environment, timeout,
                )
            except KeyboardInterrupt:
                command_receipt.update(state="blocked", interrupted=True)
                errors.append("execution interrupted")
            except (OSError, ValueError, OciExecutionError, subprocess.TimeoutExpired) as error:
                errors.append(str(error))
            finally:
                try:
                    if output.exists():
                        captured.extend(self._preserve_tree(output, output_dir, "native/output"))
                    for path in sorted(set(capture_paths)):
                        source = contained_path(workspace, path)
                        if source.exists():
                            captured.extend(self._preserve_tree(
                                source, output_dir, f"native/workspace/{path}",
                            ))
                        elif command_receipt.get("state") == "completed":
                            errors.append(f"configured capture path is missing: {path}")
                except (OSError, ValueError, OciExecutionError) as error:
                    errors.append(str(error))
        state = command_receipt.get("state", "blocked") if not errors else "blocked"
        receipt = {
            **command_receipt, "kind": "execution", "state": state,
            "image_digest": image_digest, "anchor_sha": sha, "argv": list(argv),
            "cwd": cwd, "timeout_seconds": timeout, "container_user": self.user,
            "input_files": sorted(inputs), "capture_paths": list(capture_paths),
            "verification_receipt_path": "verification/receipt.json" if verification else None,
            "native_artifact_paths": sorted(set(captured)), "errors": errors,
            "stdout_path": "stdout.log", "stderr_path": "stderr.log",
        }
        write_immutable_bytes(output_dir, "stdout.log", stdout)
        write_immutable_bytes(output_dir, "stderr.log", stderr)
        receipt_path = write_json_once(output_dir, "receipt.json", receipt)
        if command_receipt.get("interrupted") or verification.get("interrupted"):
            raise KeyboardInterrupt
        return NativeExecution(
            image_digest, str(state), command_receipt.get("native_exit_code"),
            bool(command_receipt.get("timed_out", False)),
            command_receipt.get("duration_seconds"), receipt_path,
        )

    def _container(
        self, digest: str, mounts: tuple[Path, Path, Path], argv: Sequence[str],
        cwd: str, env: Mapping[str, str], timeout: int,
    ) -> tuple[dict[str, object], bytes, bytes]:
        name = f"mutation-{uuid.uuid4().hex}"
        create = [self.docker_command, "create", "--name", name, "--network", "none",
                  "--pull", "never", "--user", self.user, "--read-only", "--workdir",
                  "/workspace/repo" + ("" if cwd == "." else f"/{cwd}"),
                  "--tmpfs", "/tmp:rw,exec,mode=1777", "--cap-drop", "ALL",
                  "--security-opt", "no-new-privileges", "--entrypoint", argv[0]]
        for key, value in sorted({"TZ": "UTC", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
                                  **env}.items()):
            create.extend(["--env", f"{key}={value}"])
        for source, destination, readonly in zip(
            mounts, ("/workspace/repo", "/output", "/input"), (False, False, True),
        ):
            if "," in str(source.resolve()):
                raise OciExecutionError("Docker bind paths cannot contain commas")
            create.extend(["--mount", f"type=bind,src={source.resolve()},dst={destination}"
                           + (",readonly" if readonly else "")])
        create.extend([digest, *argv[1:]])
        stdout = stderr = b""
        errors: list[str] = []
        inspection: object = None
        exit_code = None
        timed_out = False
        interrupted = False
        duration = None
        started = _utc_now()
        # Set before create: even an interrupted create may have created the named container.
        try:
            created = self._run(create)
            if created.returncode:
                stderr = created.stderr
                raise OciExecutionError("Docker create failed")
            start_ns = time.perf_counter_ns()
            started = _utc_now()
            try:
                completed = self._run(
                    [self.docker_command, "start", "--attach", name], timeout=timeout,
                )
                stdout, stderr = completed.stdout, completed.stderr
                exit_code = completed.returncode
            except subprocess.TimeoutExpired as error:
                timed_out = True
                stdout, stderr = _bytes(error.stdout), _bytes(error.stderr)
            finally:
                duration = (time.perf_counter_ns() - start_ns) / 1_000_000_000
            if timed_out:
                killed = self._run([self.docker_command, "kill", name])
                if killed.returncode:
                    errors.append("Docker kill failed after timeout")
            inspected = self._run([self.docker_command, "container", "inspect", name])
            if inspected.returncode:
                raise OciExecutionError("Docker inspect failed")
            inspection = json.loads(inspected.stdout)[0]
            if (
                inspection["HostConfig"]["NetworkMode"] != "none"
                or not inspection["HostConfig"]["ReadonlyRootfs"]
                or inspection["Config"]["User"] != self.user
                or inspection["Image"] != digest
                or inspection["State"]["Running"]
                or inspection["State"].get("OOMKilled")
                or inspection["State"].get("Error")
            ):
                raise OciExecutionError(
                    "Docker inspection contradicts isolated completed execution"
                )
            if not timed_out and inspection["State"]["ExitCode"] != exit_code:
                raise OciExecutionError("Docker attach and native exit codes disagree")
        except KeyboardInterrupt:
            interrupted = True
            errors.append("Docker command interrupted")
        except (OSError, ValueError, KeyError, IndexError, TypeError,
                OciExecutionError, subprocess.TimeoutExpired) as error:
            errors.append(str(error))
        finally:
            try:
                removed = self._run([self.docker_command, "container", "rm", "--force", name])
                if removed.returncode:
                    errors.append("Docker container cleanup failed: "
                                  + removed.stderr.decode("utf-8", errors="replace"))
            except (OSError, subprocess.TimeoutExpired) as error:
                errors.append(f"Docker container cleanup failed: {error}")
        return {
            "state": "completed" if exit_code == 0 and not timed_out and not errors else "blocked",
            "container_name": name, "create_argv": create, "container_inspection": inspection,
            "native_exit_code": exit_code, "timed_out": timed_out,
            "interrupted": interrupted,
            "duration_seconds": duration, "started_at_utc": started,
            "completed_at_utc": _utc_now(), "errors": errors,
        }, stdout, stderr

    @staticmethod
    def _check_links(root: Path) -> None:
        for path in root.rglob("*"):
            if path.is_symlink() and not path.resolve().is_relative_to(root.resolve()):
                raise OciExecutionError(f"checkout symlink escapes disposable copy: {path}")
            if getattr(path.lstat(), "st_reparse_tag", 0) == 0xA0000003:
                raise OciExecutionError(f"checkout junction is unsupported: {path}")

    @staticmethod
    def _verify_git_bytes(
        repository_path: Path, workspace: Path, sha: str,
    ) -> tuple[str, ...]:
        repository = _GitRepository(repository_path)
        executable: list[str] = []
        entries = repository.tree_entries(sha)
        contents = repository.blob_bytes([
            entry.object_sha for entry in entries if entry.mode in {"100644", "100755"}
        ])
        for entry in entries:
            if entry.mode == "160000":
                raise OciExecutionError("submodule checkout requires explicit support")
            if entry.mode not in {"100644", "100755"}:
                continue
            path = contained_path(workspace, entry.path)
            if not path.is_file() or path.read_bytes() != contents[entry.object_sha]:
                raise OciExecutionError(f"Git bytes (including LF) were not preserved: {entry.path}")
            if entry.mode == "100755":
                executable.append(entry.path)
                if os.name != "nt" and not path.stat().st_mode & 0o111:
                    raise OciExecutionError(f"Git executable mode was not preserved: {entry.path}")
        return tuple(executable)

    @staticmethod
    def _preserve_tree(source: Path, output: Path, prefix: str) -> list[str]:
        files = [source] if source.is_file() else sorted(source.rglob("*"))
        paths: list[str] = []
        for path in files:
            if path.is_symlink() or getattr(path.lstat(), "st_reparse_tag", 0):
                raise OciExecutionError(f"native evidence cannot be a link: {path}")
            if path.is_file():
                relative = prefix if source.is_file() else (
                    f"{prefix}/{path.relative_to(source).as_posix()}"
                )
                # Overlapping configured capture directories must not overwrite evidence.
                if not contained_path(output, relative).exists():
                    write_immutable_bytes(output, relative, path.read_bytes())
                paths.append(relative)
        return paths
