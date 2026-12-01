"""Compatibility imports; implementation lives in responsibility packages."""

from mutation_analysis.execution.contracts import (
    FLOW_CONTRACT,
    resolve_window,
    scope_groups,
)
from mutation_analysis.history.models import WINDOWS
from mutation_analysis.execution.qualification import (
    _decision,
    qualify_java,
    qualify_python,
)
from mutation_analysis.execution.qualification_audit import (
    audit_technical,
)
from mutation_analysis.execution.samples import (
    java_sample,
    python_sample,
)
