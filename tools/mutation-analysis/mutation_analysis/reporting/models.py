"""reporting: models."""

from __future__ import annotations


class ReportBlockedError(ValueError):
    """Preserved results cannot support the requested report."""
