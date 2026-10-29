"""results: models."""

from __future__ import annotations

from mutation_analysis.acceptance.policy import CONSENSUS_POLICY


class ResultValidationError(ValueError):
    """A mutation cannot be normalized without losing or inventing evidence."""


COSMIC_TIMEOUT_LIMITATION = (
    "Cosmic Ray 8.7.0 records mutant timeout as normal/killed with output 'timeout'; "
    "test stdout can have the same value. Structured timeout evidence is required; "
    "historical sessions without that evidence remain blocked."
)


STATUSES = ("killed", "survived", "uncovered", "timeout", "invalid", "error", "excluded")


INSTABILITY_REASON = "identity set or native/canonical status differs between repetitions"


PIT_STATUSES = {
    "KILLED": "killed", "SURVIVED": "survived", "NO_COVERAGE": "uncovered",
    "TIMED_OUT": "timeout", "NON_VIABLE": "invalid",
    "MEMORY_ERROR": "error", "RUN_ERROR": "error",
}
