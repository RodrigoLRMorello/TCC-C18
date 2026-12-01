"""AWS CLI boundary: bounded processes and streaming object reads, without an SDK."""

from __future__ import annotations

import hashlib
import io
import os
import re
import subprocess
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO
from urllib.parse import urlsplit

from mutation_analysis.evidence.paths import is_relative_posix_path
from mutation_analysis.reproducibility.manifest import PackageError


TIMEOUT_SECONDS = 3600
SMALL_OBJECT_LIMIT = 64 * 1024


class S3Error(PackageError):
    """Transport failed; no scientific decision is changed."""


def split_uri(uri: str) -> tuple[str, str]:
    """Accept plain bucket/key URIs, never URLs containing credentials or options."""
    try:
        parsed = urlsplit(uri)
    except ValueError as error:
        raise S3Error("invalid S3 URI") from error
    key = parsed.path.removeprefix("/").removesuffix("/")
    if (parsed.scheme != "s3" or not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", parsed.netloc)
            or parsed.query or parsed.fragment or "?" in uri or "#" in uri
            or any(character.isspace() or ord(character) < 32 for character in uri)
            or (key and (not is_relative_posix_path(key) or "//" in key))):
        raise S3Error("expected s3://bucket/optional-prefix without credentials, query or unsafe path")
    return parsed.netloc, key


def _error_code(stderr: bytes) -> str:
    match = re.search(rb"An error occurred \(([A-Za-z0-9]+)\)", stderr)
    return match.group(1).decode("ascii") if match else "UnknownError"


@dataclass(frozen=True)
class AwsS3:
    profile: str | None = None
    region: str | None = None
    timeout_seconds: int | None = None

    def _command(self, arguments: list[str]) -> list[str]:
        command = ["aws", "--no-cli-pager", "--no-cli-auto-prompt",
                   "--cli-connect-timeout", "30", "--cli-read-timeout", "60"]
        for option, value in (("--profile", self.profile), ("--region", self.region)):
            if value is not None:
                command.extend((option, value))
        return command + arguments

    def _environment(self) -> dict[str, str]:
        return {**os.environ, "AWS_RETRY_MODE": "standard", "AWS_MAX_ATTEMPTS": "3",
                "AWS_PAGER": "", "AWS_CLI_AUTO_PROMPT": "off"}

    def _run(self, arguments: list[str], *, allowed: tuple[str, ...] = ()) -> str | None:
        try:
            result = subprocess.run(self._command(arguments), stdout=subprocess.DEVNULL,
                                    stderr=subprocess.PIPE, env=self._environment(),
                                    timeout=self.timeout_seconds or TIMEOUT_SECONDS, check=False)
        except FileNotFoundError as error:
            raise S3Error("AWS CLI v2 is required; executable aws was not found") from error
        except subprocess.TimeoutExpired as error:
            raise S3Error("AWS CLI operation timed out; preserved local files can be retried") from error
        if result.returncode:
            code = _error_code(result.stderr)
            if code in allowed:
                return code
            # Do not echo arbitrary CLI output: it may contain credential diagnostics.
            raise S3Error(f"AWS CLI failed: {code} (exit {result.returncode}); check profile, region and permissions")
        return None

    def exists(self, uri: str) -> bool:
        bucket, key = split_uri(uri)
        code = self._run(["s3api", "head-object", "--bucket", bucket, "--key", key],
                         allowed=("404", "NoSuchKey", "NotFound"))
        return code is None

    def upload(self, path: Path, uri: str) -> None:
        split_uri(uri)
        self._run(["s3", "cp", str(path.absolute()), uri, "--only-show-errors", "--no-progress",
                   "--sse", "AES256", "--storage-class", "STANDARD"])

    def publish_receipt(self, content: bytes, uri: str) -> None:
        bucket, key = split_uri(uri)
        with tempfile.TemporaryDirectory(prefix="mutation-s3-receipt-") as temporary:
            path = Path(temporary) / "transfer.json"
            path.write_bytes(content)
            self._run(["s3api", "put-object", "--bucket", bucket, "--key", key,
                       "--body", str(path), "--if-none-match", "*",
                       "--server-side-encryption", "AES256", "--content-type", "application/json"],
                      allowed=("PreconditionFailed", "412"))
        # The caller reads and compares the winning receipt, including a concurrent writer's.

    def _stream(self, uri: str, output: BinaryIO | None = None,
                *, limit: int | None = None) -> tuple[str, int]:
        split_uri(uri)
        digest, size = hashlib.sha256(), 0
        timed_out = threading.Event()
        with tempfile.TemporaryFile() as errors:
            try:
                process = subprocess.Popen(self._command(["s3", "cp", uri, "-", "--only-show-errors",
                                                          "--no-progress"]), stdout=subprocess.PIPE,
                                           stderr=errors, env=self._environment())
            except FileNotFoundError as error:
                raise S3Error("AWS CLI v2 is required; executable aws was not found") from error

            def stop() -> None:
                timed_out.set()
                process.kill()

            timer = threading.Timer(self.timeout_seconds or TIMEOUT_SECONDS, stop)
            timer.daemon = True
            timer.start()
            try:
                with process.stdout:
                    while block := process.stdout.read(1024 * 1024):
                        size += len(block)
                        if limit is not None and size > limit:
                            raise S3Error("S3 object exceeds its declared size or small-document limit")
                        digest.update(block)
                        if output is not None:
                            output.write(block)
                process.wait()
                if timed_out.is_set():
                    raise S3Error("AWS CLI download timed out; no transfer confirmation was issued")
                if process.returncode:
                    errors.seek(0)
                    raise S3Error(f"AWS CLI download failed: {_error_code(errors.read())} (exit {process.returncode})")
            finally:
                timer.cancel()
                timer.join()
                if process.poll() is None:
                    process.kill()
                process.wait()
        return digest.hexdigest(), size

    def digest(self, uri: str, size: int) -> tuple[str, int]:
        return self._stream(uri, limit=size)

    def read_small(self, uri: str) -> bytes:
        output = io.BytesIO()
        self._stream(uri, output, limit=SMALL_OBJECT_LIMIT)
        return output.getvalue()

    def download(self, uri: str, destination: Path, size: int) -> tuple[str, int]:
        with destination.open("xb") as output:
            return self._stream(uri, output, limit=size)
