"""execution: contracts."""

from __future__ import annotations

from mutation_analysis.history.models import WINDOWS
from collections.abc import Mapping
from pathlib import Path
from mutation_analysis.evidence.run_receipts import (
    RunBlockedError,
    read_run_evidence as _read,
)
from mutation_analysis.evidence.paths import contained_path


FLOW_CONTRACT = "mutation-flow-v2"




def scope_groups(scopes: Mapping[str, object]) -> dict[str, str]:
    """Select the first condition for identical production file sets."""
    seen = {}
    groups = {}
    for window in WINDOWS:
        paths = tuple(item["source_path"] for item in scopes["windows"][window]["files"])
        groups[window] = seen.setdefault(paths, window)
    return groups


def resolve_window(root: Path, scopes: dict, window: str, mode: str) -> str:
    """Only explicit, exact, immutable aliases may share a native measurement."""
    canonical = scope_groups(scopes)[window]
    directory = contained_path(root, f"runs/{window}/{mode}")
    if canonical == window:
        if (directory / "reference.json").exists():
            raise RunBlockedError("canonical condition cannot be an alias")
        return window
    expected = {"flow_contract": FLOW_CONTRACT, "window": window, "mode": mode,
                "canonical_window": canonical, "shared_measurement": True,
                "source_paths": [item["source_path"] for item in scopes["windows"][window]["files"]]}
    if ({item.name for item in directory.iterdir()} != {"reference.json"}
            or _read(root, f"runs/{window}/{mode}/reference.json") != expected):
        raise RunBlockedError("scope alias differs from canonical frozen file set")
    return canonical
