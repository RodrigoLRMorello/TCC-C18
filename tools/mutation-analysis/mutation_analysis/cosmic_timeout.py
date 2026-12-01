"""Compatibility imports for existing consumers."""

from mutation_analysis.adapters.cosmic_ray.timeout_observer import (
    TIMEOUT_CONTRACT,
    TimeoutEvidenceError,
    observer_digest,
    install_timeout_observer,
    _unique_object,
    read_timeout_evidence,
)
