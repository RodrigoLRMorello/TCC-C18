"""adapters: pit: models."""

from __future__ import annotations

import json
from dataclasses import dataclass


class PitBlockedError(ValueError):
    """Native evidence or a pending methodological decision prevents PIT progress."""


_NATIVE_OPERATORS = {
    "org.pitest.mutationtest.engine.gregor.mutators.ConditionalsBoundaryMutator": "CONDITIONALS_BOUNDARY",
    "org.pitest.mutationtest.engine.gregor.mutators.NegateConditionalsMutator": "NEGATE_CONDITIONALS",
    "org.pitest.mutationtest.engine.gregor.mutators.MathMutator": "MATH",
}


_STATUSES = frozenset({
    "KILLED", "SURVIVED", "NO_COVERAGE", "TIMED_OUT", "NON_VIABLE", "MEMORY_ERROR",
    "RUN_ERROR", "STARTED", "NOT_STARTED",
})


@dataclass(frozen=True)
class PitMutation:
    source_path: str
    binary_class_name: str
    mutated_method: str
    method_description: str
    line_number: int
    operator_native: str
    indexes: tuple[int, ...]
    blocks: tuple[int, ...]
    native_status: str
    number_of_tests_run: int
    description: str

    @property
    def native_mutant_key(self) -> str:
        """Retain bytecode location; descriptions and status do not define identity."""
        return json.dumps([
            self.binary_class_name, self.mutated_method, self.method_description,
            self.operator_native, list(self.indexes), list(self.blocks),
        ], ensure_ascii=False, separators=(",", ":"))
