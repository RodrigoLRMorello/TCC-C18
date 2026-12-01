"""adapters: cosmic ray: models."""

from __future__ import annotations


class CosmicRayBlockedError(ValueError):
    """Native evidence contradicts the selected Cosmic Ray contract."""


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    data = {}
    for name, value in pairs:
        if name in data:
            raise CosmicRayBlockedError(f"duplicate native JSON field: {name}")
        data[name] = value
    return data
