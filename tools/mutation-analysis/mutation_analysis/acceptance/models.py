"""acceptance: models."""

from __future__ import annotations


class CorpusBlockedError(ValueError):
    """A candidate list or the evidence required for corpus acceptance is missing."""
