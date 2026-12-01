"""Compatibility imports; implementation lives in responsibility packages."""

from mutation_analysis.infrastructure.environment import (
    IMDS_URL,
    NoMetadataRedirect,
    read_environment,
)
from mutation_analysis.infrastructure.launcher import (
    execute_phase,
    main,
    utc_now,
)

from mutation_analysis.resources import COMPONENT_ROOT as COMPONENT, controller_digest

if __name__ == "__main__":
    raise SystemExit(main())
