"""Compatibility imports; implementation lives in responsibility packages."""

from mutation_analysis.execution.conditions import execute_condition as _execute_condition
from mutation_analysis.execution.prerequisites import (
    _run_prerequisites,
    require_run_prerequisites,
)
from mutation_analysis.history.models import WINDOWS
from mutation_analysis.execution.runner import run_project

from mutation_analysis.evidence.run_receipts import (
    RunBlockedError,
    native_duration as _duration,
    read_run_evidence as _read,
    require_native_receipt as _receipt,
)
