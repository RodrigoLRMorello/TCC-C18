"""Load the fixed operator selection; native execution establishes support."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from importlib.resources import files
from types import MappingProxyType
from typing import Mapping


class ProfileValidationError(ValueError):
    """An operator definition is malformed or incompatible with the fixed tool."""


@dataclass(frozen=True)
class OperatorDefinition:
    id: str
    families: tuple[str, ...]
    native_ids: tuple[str, ...]


@dataclass(frozen=True)
class MutationProfile:
    tool: str
    version: str
    definitions: tuple[OperatorDefinition, ...]

    @property
    def operators(self) -> tuple[str, ...]:
        return tuple(item.id for item in self.definitions)

    @property
    def native_operators(self) -> Mapping[str, str]:
        return MappingProxyType({native: item.id for item in self.definitions for native in item.native_ids})

    @property
    def families(self) -> Mapping[str, tuple[str, ...]]:
        return MappingProxyType({item.id: item.families for item in self.definitions})


# Only tool/version/resource routing lives in code. Selection and native IDs live
# exclusively in the packaged JSON, whose bytes enter controller_digest().
_TOOLS = {"java": ("pit", "1.24.0"), "python": ("cosmic-ray", "8.7.0")}


def _unique_object(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ProfileValidationError(f"profile: duplicate JSON key {key!r}")
        data[key] = value
    return data


def validate_profile(language: str, data: Mapping[str, object]) -> MutationProfile:
    """Validate definitions without duplicating the selected list in Python."""
    if language not in _TOOLS:
        raise ProfileValidationError(f"language: unknown profile {language!r}")
    tool, version = _TOOLS[language]
    if not isinstance(data, Mapping) or set(data) != {"tool", "version", "operators"}:
        raise ProfileValidationError("profile: expected tool, version and operators")
    if data["tool"] != tool or data["version"] != version:
        raise ProfileValidationError("profile: differs from fixed tool/version")
    records = data["operators"]
    if not isinstance(records, list) or not records:
        raise ProfileValidationError("profile.operators: expected nonempty operator definitions")
    definitions = []
    ids, natives = set(), set()
    fields = {"id", "families", "native_ids"} if language == "java" else {"id", "families"}
    for item in records:
        if not isinstance(item, dict) or set(item) != fields:
            raise ProfileValidationError("profile.operators: missing or unknown metadata")
        name = item["id"]
        pattern = r"[A-Z][A-Z0-9_]*" if language == "java" else r"core/[A-Za-z][A-Za-z0-9_]*"
        if not isinstance(name, str) or not re.fullmatch(pattern, name) or name in ids:
            raise ProfileValidationError("profile.operators: invalid or duplicate ID")
        ids.add(name)
        families = item["families"]
        if not isinstance(families, list) or not families or any(
            not isinstance(value, str) or not re.fullmatch(r"[a-z][a-z-]*", value) for value in families
        ) or len(families) != len(set(families)):
            raise ProfileValidationError("profile.operators: invalid or duplicate families")
        native_ids = item.get("native_ids", [name])
        if language == "java" and (not isinstance(native_ids, list) or not native_ids or any(
            not isinstance(value, str) or not re.fullmatch(
                r"org\.pitest\.mutationtest\.engine\.gregor\.mutators\.[A-Za-z][A-Za-z0-9_.]*", value
            ) for value in native_ids
        )):
            raise ProfileValidationError("profile.operators: invalid native IDs")
        if len(native_ids) != len(set(native_ids)) or natives.intersection(native_ids):
            raise ProfileValidationError("profile.operators: duplicate native ID")
        natives.update(native_ids)
        definitions.append(OperatorDefinition(name, tuple(families), tuple(native_ids)))
    return MutationProfile(tool, version, tuple(definitions))


def load_profile(language: str) -> MutationProfile:
    """Read the active resource independently of the working directory."""
    if language not in _TOOLS:
        raise ProfileValidationError(f"language: unknown profile {language!r}")
    tool, version = _TOOLS[language]
    resource = files("mutation_analysis").joinpath(
        "profiles", f"{tool}.json",
    )
    try:
        data = json.loads(resource.read_text(encoding="utf-8"), object_pairs_hook=_unique_object)
    except (OSError, UnicodeError, ValueError) as error:
        raise ProfileValidationError(
            f"profile: cannot read definitions: {error}"
        ) from error
    return validate_profile(language, data)
