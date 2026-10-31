"""results: models."""

from __future__ import annotations



class ResultValidationError(ValueError):
    """A mutation cannot be normalized without losing or inventing evidence."""


COSMIC_TIMEOUT_LIMITATION = (
    "Cosmic Ray 8.7.0 records mutant timeout as normal/killed with output 'timeout'; "
    "test stdout can have the same value. Structured timeout evidence is required."
)


STATUSES = ("killed", "survived", "uncovered", "timeout", "invalid", "error")


PIT_STATUSES = {
    "KILLED": "killed", "SURVIVED": "survived", "NO_COVERAGE": "uncovered",
    "TIMED_OUT": "timeout", "NON_VIABLE": "invalid",
    "MEMORY_ERROR": "error", "RUN_ERROR": "error",
}
