"""Compatibility qualification entry points with language validation."""

from __future__ import annotations

from pathlib import Path
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.execution.oci_executor import DockerOciExecutor
from mutation_analysis.adapters.pit.models import PitBlockedError
from mutation_analysis.adapters.cosmic_ray.models import CosmicRayBlockedError
from mutation_analysis.execution.qualification import qualify_java, qualify_python
from mutation_analysis.execution.prerequisites import require_run_prerequisites
from mutation_analysis.acceptance.decisions import publish_collection_failure
from mutation_analysis.evidence.paths import contained_path


def qualify_pit(
    config: ProjectConfig, output: Path, *, executor: DockerOciExecutor | None = None,
) -> Path:
    """Validate distinct native filters and a representative technical sample."""
    if config.language != "java":
        raise PitBlockedError("PIT requires a Java configuration")
    try:
        decision = qualify_java(config, output, executor=executor)
        if config.screening_reference is not None and config.screening_record:
            require_run_prerequisites(config, output, "official")
        return decision
    except (ValueError, OSError) as error:
        publish_collection_failure(config, contained_path(output, config.project_id), str(error))
        raise


def qualify_cosmic_ray(
    config: ProjectConfig, output: Path, *, executor: DockerOciExecutor | None = None,
) -> Path:
    """Preserve project-native adapter checks, keeping research qualification separate."""
    if config.language != "python":
        raise CosmicRayBlockedError("Cosmic Ray requires a Python configuration")
    try:
        decision = qualify_python(config, output, executor=executor)
        if config.screening_reference is not None and config.screening_record:
            require_run_prerequisites(config, output, "official")
        return decision
    except (ValueError, OSError) as error:
        publish_collection_failure(config, contained_path(output, config.project_id), str(error))
        raise
