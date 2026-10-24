"""Compatibility imports; implementation lives in responsibility packages."""

from mutation_analysis.reporting.comparison import (
    _comparison,
)
from mutation_analysis.reporting.conditions import (
    _attempt,
    _condition,
    duration_summary,
)
from mutation_analysis.reporting.models import (
    ReportBlockedError,
)
from mutation_analysis.reporting.reading import (
    _duration,
    _json,
    _object,
    _read,
)
from mutation_analysis.reporting.rendering import (
    _markdown,
)
from mutation_analysis.reporting.report import (
    _document,
    build_report,
    generate_report,
)
from mutation_analysis.reporting.summary import (
    _final_summary,
)
