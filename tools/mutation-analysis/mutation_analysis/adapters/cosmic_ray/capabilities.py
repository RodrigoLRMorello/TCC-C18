"""adapters: cosmic ray: capabilities."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.execution.oci_executor import DockerOciExecutor
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.configuration.profiles import load_profile
from mutation_analysis.adapters.cosmic_ray.models import (
    CosmicRayBlockedError,
    _unique_object,
)


# Read the actual installation, including generation and timeout semantics. This
# script does not change the registry, tool sources, candidate files or native DBs.
_CAPABILITY_PROBE = """import importlib
import importlib.metadata
import inspect
import json
from pathlib import Path
import cosmic_ray.commands
import cosmic_ray.plugins
import cosmic_ray.testing

names = cosmic_ray.plugins.operator_names()
module = importlib.import_module(cosmic_ray.commands.init.__module__)
data = {
    "version": importlib.metadata.version("cosmic-ray"),
    "operators": list(names),
    "operator_arguments": {name: [argument.name for argument in
        cosmic_ray.plugins.get_operator(name).arguments()] for name in names},
    "generation_source": inspect.getsource(module),
    "testing_source": inspect.getsource(cosmic_ray.testing),
    "local_distributor_source": inspect.getsource(importlib.import_module("cosmic_ray.distribution.local")),
    "mutating_source": inspect.getsource(importlib.import_module("cosmic_ray.mutating")),
}
Path("/output/raw/capabilities.json").write_text(
    json.dumps(data, indent=2, sort_keys=True) + "\\n", encoding="utf-8")
"""


def probe_cosmic_ray(
    config: ProjectConfig, image_digest: str, output_dir: Path,
    *, executor: DockerOciExecutor | None = None,
) -> dict[str, object]:
    """Preserve native CLI catalog and installed API before any session execution."""
    runner = executor or DockerOciExecutor(user=config.container_user)
    for stage, argv in (
        ("operators", ("cosmic-ray", "operators")),
        ("capabilities", ("python", "-c", _CAPABILITY_PROBE)),
    ):
        result = runner.execute(
            image_digest=image_digest, checkout_path=config.repository_path,
            argv=argv, cwd=".", env={}, timeout=config.mutation_timeout_seconds,
            input_files={}, capture_paths=(), output_dir=output_dir / stage,
        )
        if result.state != "completed" or result.native_exit_code != 0 or result.timed_out:
            raise CosmicRayBlockedError(f"native {stage} probe failed: {result.receipt_path}")
    path = contained_path(output_dir, "capabilities/native/output/raw/capabilities.json")
    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object)
        catalog = (output_dir / "operators/stdout.log").read_text(encoding="utf-8").splitlines()
        if not isinstance(data, dict) or data["operators"] != catalog:
            raise CosmicRayBlockedError("CLI catalog and installed API disagree")
        if data["version"] != config.profile.version:
            raise CosmicRayBlockedError("native Cosmic Ray version differs from selected version")
        if len(catalog) != len(set(catalog)):
            raise CosmicRayBlockedError("native catalog contains duplicate IDs")
        if not set(config.profile.operators) <= set(catalog):
            raise CosmicRayBlockedError("native catalog is missing selected IDs")
        arguments = data["operator_arguments"]
        if not isinstance(arguments, dict) or set(arguments) != set(catalog):
            raise CosmicRayBlockedError("native operator argument evidence is incomplete")
        return data
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise CosmicRayBlockedError(f"native capability evidence: {error}") from error


def require_supported_profile(capabilities: Mapping[str, object]) -> None:
    """The authorized adapter accepts only the fixed, argument-free installed profile."""
    profile = load_profile("python")
    if capabilities.get("version") != profile.version:
        raise CosmicRayBlockedError("native Cosmic Ray version differs from selected version")
    catalog = capabilities.get("operators")
    arguments = capabilities.get("operator_arguments")
    if not isinstance(catalog, list) or len(catalog) != len(set(catalog)) or not (
        set(profile.operators) <= set(catalog)
    ):
        raise CosmicRayBlockedError("native catalog is missing or duplicates selected IDs")
    if not isinstance(arguments, dict) or any(
        arguments.get(operator) != [] for operator in profile.operators
    ):
        raise CosmicRayBlockedError("selected operator requires unapproved external arguments")
