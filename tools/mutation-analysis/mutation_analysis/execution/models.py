"""execution: models."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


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
