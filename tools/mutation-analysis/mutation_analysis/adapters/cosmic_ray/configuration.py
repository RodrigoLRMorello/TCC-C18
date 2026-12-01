"""adapters: cosmic ray: configuration."""

from __future__ import annotations

import json
import shlex
from pathlib import Path
from mutation_analysis.evidence.artifacts import write_immutable_bytes
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.configuration.profiles import load_profile
from mutation_analysis.adapters.cosmic_ray.mapping import (
    PythonSession,
    map_python_sessions,
)
from mutation_analysis.adapters.cosmic_ray.models import CosmicRayBlockedError


def materialize_cosmic_config(
    config: ProjectConfig, session: PythonSession, output_dir: Path,
) -> Path:
    """Serialize the authorized pre-init adapter contract and the complete test command."""
    if config.language != "python":
        raise CosmicRayBlockedError("Cosmic Ray requires a Python configuration")
    map_python_sessions((session.source_path,), (session.source_path,))
    if type(config.mutant_timeout_seconds) is not int or config.mutant_timeout_seconds <= 0:
        raise CosmicRayBlockedError("mutant_timeout_seconds must be a positive integer")
    if not config.baseline_argv or not all(
        isinstance(argument, str) and argument and "\x00" not in argument
        for argument in config.baseline_argv
    ):
        raise CosmicRayBlockedError("baseline_argv must be a nonempty argument vector")
    # JSON basic strings are also TOML basic strings for these validated inputs.
    def quote(value: str) -> str:
        return json.dumps(value, ensure_ascii=False)

    lines = [
        "[cosmic-ray]", f"module-path = {quote(session.source_path)}",
        f"timeout = {config.mutant_timeout_seconds}",
        f"test-command = {quote(shlex.join(config.mutation_argv))}", "",
        "[cosmic-ray.distributor]", 'name = "local"', "",
        "[cosmic-ray.operators]",
        "# Argument-free operators cannot have native parameterization entries in 8.7.0.",
        "", "[mutation-analysis]",
        "selected-operators = [",
        *(f"  {quote(operator)}," for operator in config.profile.operators),
        "]",
    ]
    return write_immutable_bytes(output_dir, "config.toml", ("\n".join(lines) + "\n").encode("utf-8"))


def materialize_cosmic_adapter(output_dir: Path) -> Path:
    """Restrict native discovery before init; retain native operator implementations."""
    profile = load_profile("python")
    script = """import importlib.metadata
import shutil
import sys
import tomllib
from pathlib import Path
import cosmic_ray.cli
import cosmic_ray.plugins

SELECTED = SELECTED_IDS
if importlib.metadata.version("cosmic-ray") != "8.7.0":
    raise SystemExit("Cosmic Ray version differs from frozen profile")
config = tomllib.loads(Path("/input/config.toml").read_text(encoding="utf-8"))
if config["mutation-analysis"]["selected-operators"] != SELECTED:
    raise SystemExit("Adapter profile differs from frozen profile")
if config["cosmic-ray"].get("operators") != {}:
    raise SystemExit("Argument-free operators must not have parameterizations")
operators = {}
for name in SELECTED:
    operator = cosmic_ray.plugins.get_operator(name)
    if operator.arguments():
        raise SystemExit("Selected operator requires unapproved arguments: " + name)
    operators[name.split("/", 1)[1]] = operator
# Change only this process's provider registry, before invoking native commands.
cosmic_ray.plugins.OPERATOR_PROVIDERS = {"core": operators}
if list(cosmic_ray.plugins.operator_names()) != SELECTED:
    raise SystemExit("Native adapted catalog differs from selected profile")
stage = sys.argv[1]
session = Path("/output/raw/session.sqlite")
if stage in {"exec", "dump"}:
    if session.exists():
        raise SystemExit("Refusing to overwrite a session")
    shutil.copyfile("/input/session.sqlite", session)
if stage == "init":
    if session.exists():
        raise SystemExit("Refusing to reinitialize an existing session")
    argv = ["init", "/input/config.toml", str(session)]
elif stage == "exec":
    from timeout_observer import install_timeout_observer
    install_timeout_observer(config["cosmic-ray"]["module-path"],
                             config["cosmic-ray"]["test-command"], config["cosmic-ray"]["timeout"])
    selection = Path("/input/selection.json")
    if selection.exists():
        import json
        from cosmic_ray.distribution.local import LocalDistributor
        selected = set(json.loads(selection.read_text(encoding="utf-8"))["job_ids"])
        observed_call = LocalDistributor.__call__
        def selected_call(self, pending_work, *args, **kwargs):
            return observed_call(self, (work for work in pending_work if work.job_id in selected), *args, **kwargs)
        LocalDistributor.__call__ = selected_call
    argv = ["exec", "/input/config.toml", str(session)]
elif stage == "dump":
    argv = ["dump", str(session)]
elif stage == "operators":
    argv = ["operators"]
else:
    raise SystemExit("Unknown adapter stage")
raise SystemExit(cosmic_ray.cli.main(argv))
"""
    script = script.replace("SELECTED_IDS", repr(list(profile.operators)))
    return write_immutable_bytes(output_dir, "adapter.py", script.encode("utf-8"))
