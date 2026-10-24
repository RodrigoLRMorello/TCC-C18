"""Compatibility imports; implementation lives in responsibility packages."""

from mutation_analysis.acceptance.candidate import (
    _SCREENING_BLOCKER,
    _SCREENING_FILES,
    _candidate,
    audit_candidate,
)
from mutation_analysis.acceptance.conditions import (
    _TIMING_ABSOLUTE_TOLERANCE_SECONDS,
    audit_condition as audit_development,
)
from mutation_analysis.acceptance.corpus import (
    consolidate_corpus,
    corpus_document,
    load_project_list,
)
from mutation_analysis.acceptance.models import (
    CorpusBlockedError,
)
