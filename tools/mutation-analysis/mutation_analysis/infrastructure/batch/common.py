"""Small operational helpers; never write into running scientific evidence."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import urlsplit

from mutation_analysis.reproducibility.manifest import PackageError, json_bytes


class BatchError(PackageError):
    """Batch operation failed; preserve existing attempts."""


def https_repository(value: object) -> str:
    if not isinstance(value, str):
        raise BatchError("repository_url must be an HTTPS URL")
    parsed = urlsplit(value)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
            or parsed.query or parsed.fragment or not parsed.path.strip("/")
            or any(character.isspace() or ord(character) < 32 for character in value)):
        raise BatchError("repository_url must be HTTPS without credentials, query or fragment")
    return value


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def replace_bytes(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(dir=path.parent, prefix=".batch-")
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def replace_json(path: Path, document: object) -> None:
    replace_bytes(path, json_bytes(document))


@contextmanager
def exclusive_lock(path: Path):
    """OS lock releases on process death; the separate started receipt never does."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as stream:
        if stream.tell() == 0:
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise BatchError("another batch process holds this lock") from error
        try:
            yield
        finally:
            stream.seek(0)
            if os.name == "nt":
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def run(argv: list[str], *, log: Path | None = None, timeout: int = 600) -> bytes:
    """Never echo arbitrary external output, which can contain credentials."""
    try:
        if log is not None:
            log.parent.mkdir(parents=True, exist_ok=True)
            with log.open("ab") as stream:
                result = subprocess.run(argv, stdout=stream, stderr=subprocess.STDOUT,
                                        timeout=timeout, check=False, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
        else:
            result = subprocess.run(argv, capture_output=True, timeout=timeout, check=False,
                                    env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    except (OSError, subprocess.TimeoutExpired) as error:
        raise BatchError(f"{Path(argv[0]).name} unavailable or timed out") from error
    if result.returncode:
        raise BatchError(f"{Path(argv[0]).name} failed (exit {result.returncode}); inspect preserved logs")
    return result.stdout or b""
