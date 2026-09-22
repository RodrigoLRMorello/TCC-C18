"""Fixtures of the flow: the units of the two fixture repositories and a locked manifest.

A unit can be built without Git, from the windows the fixture history is known to produce, which
keeps the offline tests independent of a Git installation. The locked manifest is the Java one:
it makes the five coverage conditions of the Java unit real — the ones the flow executes — and
leaves the other 25 as the placeholders of the manifest fixture, which is exactly what makes the
summary partial and the decision `no-go`. Neither fixture is registered in a real queue.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

TESTS_ROOT = Path(__file__).resolve().parent
PACKAGE_ROOT = TESTS_ROOT.parent
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(TESTS_ROOT))

import java_fixture
import python_fixture
from temporal_analysis import pilot_report
from temporal_analysis.artifacts import ArtifactsRoot
from temporal_analysis.coverage_results import CoverageUnit
from temporal_analysis.csv_contracts import CONTRACTS, WINDOWS
from temporal_analysis.csv_documents import format_timestamp, parse_timestamp
from temporal_analysis.document_rules import load_checked_document
from temporal_analysis.pilot_flow import Consolidation, Environment, Qualification
from temporal_analysis.temporal_scopes import (
    Modification,
    ScopeFile,
    TemporalScopes,
    calendar_cutoff,
)

MANIFESTS = TESTS_ROOT / "fixtures" / "manifests"
JAVA = TESTS_ROOT / "fixtures" / "java-coverage"
RECIPE = JAVA / "recipe"
PROFILE = load_checked_document(JAVA / "jacoco-tool-profile.json", "tool-profile")
UNIT_ID = "java-general"
ENVIRONMENT_ID = "fixture-java-env"
RECIPE_PATH = "raw/preflight/input/recipes/java-coverage.Dockerfile"
DEPENDENCIES_PATH = "raw/preflight/input/dependencies/java-coverage.txt"
SCHEMA_PATH = "raw/preflight/input/schemas/jacoco-report-1.1.dtd"
# The recipe pins the base image by digest; these are the versions it installs.
RUNTIME_VERSIONS = {"jacoco": "0.8.15", "java": "21", "junit": "6.1.3"}


def java_unit(anchor_sha: str, windows: dict[str, set[str]] | None = None) -> CoverageUnit:
    """The Java unit with the five windows the fixture history produces."""
    return unit_of(java_fixture, UNIT_ID, "java", anchor_sha, windows)


def python_unit(anchor_sha: str, windows: dict[str, set[str]] | None = None) -> CoverageUnit:
    """The Python unit; its history has the dates of the Java one, so the windows match."""
    return unit_of(python_fixture, "python-general", "python", anchor_sha, windows)


def unit_of(
    fixture: Any,
    unit_id: str,
    language: str,
    anchor_sha: str,
    windows: dict[str, set[str]] | None = None,
) -> CoverageUnit:
    """A unit built from what the fixture history is known to produce, without reading Git."""
    anchor_date = parse_timestamp(fixture.ANCHOR_DATE)
    selected = windows or fixture.EXPECTED_WINDOWS
    roots = fixture.ROOTS
    loc = {path: max(1, len(text.splitlines())) for path, text in fixture.ANCHOR.items()}
    cutoffs = {window: calendar_cutoff(anchor_date, int(window))
               for window in WINDOWS if window != "full"}
    scopes = TemporalScopes(
        unit_id=unit_id,
        anchor_sha=anchor_sha,
        anchor_committer_date=anchor_date,
        cutoffs=cutoffs,
        windows={window: {path: _scope_file(path, selected, cutoffs, anchor_date, loc)
                          for path in sorted(selected[window])}
                 for window in WINDOWS},
        git_version="git version 2.51.0.windows.1",
        first_parent_commits=len(selected),
        root_commit_sha=anchor_sha,
        provenance_checks=0,
        roots=roots,
        unmatched_excluded_paths=(),
    )
    return CoverageUnit(
        unit_id=unit_id,
        language=language,
        anchor_sha=anchor_sha,
        roots=roots,
        known_paths=frozenset(fixture.ANCHOR),
        scopes=scopes,
    )


def environment(
    repository: Path, image_digest: str, environment_id: str = ENVIRONMENT_ID
) -> Environment:
    """The frozen environment of a fixture, with the digest of the image that was built."""
    return Environment(
        environment_id=environment_id,
        image_digest=image_digest,
        user="1000:1000",
        network="none",
        locale="C.UTF-8",
        timezone="UTC",
        repository=repository,
    )


def copy_inputs(root: ArtifactsRoot) -> None:
    """Preserve the inputs the manifest references: recipe, dependencies and native schema."""
    root.copy_into(RECIPE / "java-coverage.Dockerfile", RECIPE_PATH)
    root.copy_into(JAVA / "jacoco-report-1.1.dtd", SCHEMA_PATH)
    root.write_text(DEPENDENCIES_PATH, (RECIPE / "coverage.sh").read_text(encoding="utf-8"))


def locked_manifest(
    root: ArtifactsRoot,
    *,
    unit: CoverageUnit,
    environment: Environment,
    qualification: Qualification,
    consolidation: Consolidation,
) -> dict[str, Any]:
    """The manifest fixture with the real coverage conditions of the Java unit."""
    manifest = json.loads((MANIFESTS / "manifest-locked.json").read_text(encoding="utf-8"))
    manifest["units"] = [
        _unit_entry(entry, unit) if entry["unit_id"] == unit.unit_id else entry
        for entry in manifest["units"]
    ]
    manifest["environments"] = [
        _environment_entry(environment) if entry["environment_id"] == environment.environment_id
        else entry
        for entry in manifest["environments"]
    ]
    manifest["tool_profiles"] = [
        _profile_entry(qualification) if entry["track"] == "coverage"
        and entry["tool"] == "jacoco" else entry
        for entry in manifest["tool_profiles"]
    ]
    manifest["prepared_units"] = [
        {**entry, **consolidation.prepared_unit} if entry["unit_id"] == unit.unit_id else entry
        for entry in manifest["prepared_units"]
    ]
    real = {condition["condition_id"]: condition for condition in consolidation.conditions}
    manifest["conditions"] = [
        real.get(condition["condition_id"], _placeholder(condition, unit, consolidation))
        for condition in manifest["conditions"]
    ]
    root.write_json("manifest.locked.json", manifest, "manifest-locked")
    return manifest


def materialize(root: ArtifactsRoot, manifest: dict[str, Any]) -> None:
    """Create the paths of the placeholder conditions, which no execution produces."""
    contracts = {contract.file_name: contract for contract in CONTRACTS}
    for path in sorted(set(pilot_report._paths_of(manifest))):
        if root.file(path).exists():
            continue
        if path in contracts:
            root.write_dataset(contracts[path], [])
        else:
            root.file(path).parent.mkdir(parents=True, exist_ok=True)
            root.write_text(path, "fixture\n")


def _placeholder(
    condition: dict[str, Any], unit: CoverageUnit, consolidation: Consolidation
) -> dict[str, Any]:
    """The mutation conditions of the same unit share its mapping, which the flow rewrote."""
    if condition["unit_id"] != unit.unit_id:
        return condition
    return {**condition, "mapping_path": consolidation.prepared_unit["mapping_path"]}


def _unit_entry(entry: dict[str, Any], unit: CoverageUnit) -> dict[str, Any]:
    return {
        **entry,
        "anchor_sha": unit.anchor_sha,
        "anchor_committer_date_utc": format_timestamp(unit.scopes.anchor_committer_date),
        "production_roots": list(unit.roots.production),
        "test_roots": list(unit.roots.tests),
        "excluded_paths": list(unit.roots.excluded),
    }


def _environment_entry(environment: Environment) -> dict[str, Any]:
    return {
        "environment_id": environment.environment_id,
        "runtime": "docker",
        "image_recipe_path": RECIPE_PATH,
        "runtime_versions": dict(RUNTIME_VERSIONS),
        "dependencies_path": DEPENDENCIES_PATH,
        "user": environment.user,
        "locale": environment.locale,
        "timezone": environment.timezone,
        "network": environment.network,
        "image_digest": environment.image_digest,
    }


def _profile_entry(qualification: Qualification) -> dict[str, Any]:
    return {
        **PROFILE,
        "native_schema_path": SCHEMA_PATH,
        "evidence_paths": list(qualification.evidence_paths),
    }


def _scope_file(
    path: str,
    windows: dict[str, set[str]],
    cutoffs: dict[str, datetime],
    anchor_date: datetime,
    loc: dict[str, int],
) -> ScopeFile:
    """The evidence of a file: one day inside the smallest window that holds it."""
    smallest = next((window for window in ("3", "6", "9", "12") if path in windows[window]), None)
    if smallest is None:
        moment = cutoffs["12"] - timedelta(days=1)
    else:
        moment = min(cutoffs[smallest] + timedelta(days=1), anchor_date)
    return ScopeFile(path, Modification(1, _commit_of(path), moment), loc[path])


def _commit_of(path: str) -> str:
    """A stable commit sha for the evidence of a file, derived from its name."""
    digits = "".join(f"{ord(character):02x}" for character in Path(path).name)
    return (digits * 4)[:40]
