"""Compatibility imports; implementation lives in responsibility packages."""

from mutation_analysis.adapters.cosmic_ray.audit import (
    audit_cosmic_dumps,
    audit_cosmic_sqlite,
    read_cosmic_dump,
)
from mutation_analysis.adapters.cosmic_ray.capabilities import (
    _CAPABILITY_PROBE,
    probe_cosmic_ray,
    require_supported_profile,
)
from mutation_analysis.adapters.cosmic_ray.configuration import (
    materialize_cosmic_adapter,
    materialize_cosmic_config,
)
from mutation_analysis.adapters.cosmic_ray.execution import (
    execute_cosmic_session,
    execute_cosmic_sessions,
)
from mutation_analysis.adapters.cosmic_ray.models import (
    CosmicRayBlockedError,
    _unique_object,
)
from mutation_analysis.execution.qualification_entrypoints import (
    qualify_cosmic_ray,
)
