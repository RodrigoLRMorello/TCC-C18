"""Compatibility imports for existing consumers."""

from mutation_analysis.execution.models import OciExecutionError, NativeExecution
from mutation_analysis.execution.oci_executor import (
    _utc_now,
    _bytes,
    _require_empty_output,
    DockerOciExecutor,
)
