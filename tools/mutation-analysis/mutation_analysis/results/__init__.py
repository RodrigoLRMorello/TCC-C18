"""Compatibility imports; implementation lives in responsibility packages."""

from mutation_analysis.results.consensus import (
    conclusive_consensus,
)
from mutation_analysis.results.models import (
    CONSENSUS_POLICY,
    COSMIC_TIMEOUT_LIMITATION,
    INSTABILITY_REASON,
    PIT_STATUSES,
    ResultValidationError,
    STATUSES,
)
from mutation_analysis.results.normalization import (
    _pit_record,
    normalize_cosmic,
    normalize_pit,
)
from mutation_analysis.results.records import (
    _canonical,
    _context,
    ordered_mutants,
    write_mutants,
)
from mutation_analysis.results.statistics import (
    repetitions_stable,
    summarize_mutants,
)
