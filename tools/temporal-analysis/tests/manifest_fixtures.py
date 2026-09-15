"""Builders of the fictitious qualified and locked manifests used by the tests.

After changing a builder, rewrite the example files from the repository root with:
    python tools/temporal-analysis/tests/manifest_fixtures.py
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

FIXTURES = Path(__file__).resolve().parent / "fixtures"
JAVA_PROFILE = FIXTURES / "profiles" / "java-project-profile.json"
MANIFESTS = FIXTURES / "manifests"

# Order of Section 2.1 of the implementation plan: language, then role.
UNIT_IDS = ("java-general", "java-benchmark-defect", "python-general", "python-benchmark-defect")
WINDOWS = ("full", "3", "6", "9", "12")
# The Python tools of the fixture mirror the Java ones, track by track.
PYTHON_TOOL_BY_JAVA_TOOL = {"jacoco": "coverage.py", "pit": "mutpy", "jaguar": "charmfl"}


def qualified_manifest() -> dict[str, Any]:
    java_profile = json.loads(JAVA_PROFILE.read_text(encoding="utf-8"))
    java_tools = java_profile["tools"]
    return {
        "manifest_schema_version": 1,
        "stage": "qualified",
        "queue_version": 1,
        "screening": {
            "minimum_age_months": 24,
            "maximum_inactivity_months": 6,
            "minimum_collected_tests": 100,
        },
        "input_path": "manifest.input.json",
        "units": [_unit(unit_id) for unit_id in UNIT_IDS],
        "environments": [
            _environment(java_profile["environment"], "java", "1"),
            _environment(java_profile["environment"], "python", "2"),
        ],
        "tool_profiles": java_tools + [_python_tool(tool) for tool in java_tools],
        "qualification_path": "repository-qualification.csv",
        "prepared_units": [_prepared_unit(unit_id) for unit_id in UNIT_IDS],
    }


def locked_manifest() -> dict[str, Any]:
    manifest = qualified_manifest()
    manifest["stage"] = "locked"
    manifest["csv_contract_version"] = 2
    manifest["artifact_layout"] = "single-artifacts-root"
    tools = manifest["tool_profiles"]
    tools_by_language = {"java": tools[:3], "python": tools[3:]}
    prepared_by_unit = {prepared["unit_id"]: prepared for prepared in manifest["prepared_units"]}
    conditions = []
    for unit in manifest["units"]:
        prepared = prepared_by_unit[unit["unit_id"]]
        tracks = ("coverage", "mutation") if unit["role"] == "general" else ("sfl",)
        for track in tracks:
            language_tools = tools_by_language[unit["language"]]
            profile = next(item for item in language_tools if item["track"] == track)
            for window in WINDOWS:
                conditions.append(_condition(unit, prepared, profile, window))
    manifest["conditions"] = conditions
    return manifest


def write_fixture_files() -> None:
    MANIFESTS.mkdir(exist_ok=True)
    for name, document in (
        ("manifest-qualified.json", qualified_manifest()),
        ("manifest-locked.json", locked_manifest()),
    ):
        text = json.dumps(document, indent=2, ensure_ascii=False) + "\n"
        (MANIFESTS / name).write_text(text, encoding="utf-8", newline="\n")


def _unit(unit_id: str) -> dict[str, Any]:
    language, role = unit_id.split("-", 1)
    java = language == "java"
    position = str(UNIT_IDS.index(unit_id) + 1)
    unit: dict[str, Any] = {
        "unit_id": unit_id,
        "language": language,
        "role": role,
        "repository_family_id": "FixtureJava" if java else "FixturePython",
        "repository_url": f"https://example.invalid/fixture-{language}.git",
        "anchor_sha": position * 40,
        "anchor_committer_date_utc": "2026-01-31T12:00:00Z",
        "production_roots": ["src/main/java"] if java else ["fixture"],
        "test_roots": ["src/test/java"] if java else ["tests"],
        "excluded_paths": [],
        "test_inventory_path": f"inventories/{unit_id}/tests.json",
        "environment_id": f"fixture-{language}-env",
    }
    if role == "benchmark-defect":
        unit.update(
            benchmark="defects4j" if java else "bugsinpy",
            benchmark_revision="fixture-revision",
            bug_id="1",
            fixed_sha="f" * 40,
            checkout_provenance_path=f"raw/preflight/fixture/{unit_id}/checkout-provenance.json",
            ground_truth_path=f"inventories/{unit_id}/ground-truth.json",
        )
    return unit


def _environment(profile_environment: dict[str, Any], language: str, digit: str) -> dict[str, Any]:
    environment = copy.deepcopy(profile_environment)
    environment.update(
        environment_id=f"fixture-{language}-env",
        image_recipe_path=f"raw/preflight/input/recipes/fixture-{language}.Dockerfile",
        runtime_versions={language: "0.0.0-fixture"},
        dependencies_path=f"raw/preflight/input/dependencies/fixture-{language}.txt",
        image_digest="sha256:" + digit * 64,
    )
    return environment


def _python_tool(java_tool: dict[str, Any]) -> dict[str, Any]:
    tool = copy.deepcopy(java_tool)
    tool["tool"] = PYTHON_TOOL_BY_JAVA_TOOL[java_tool["tool"]]
    tool["tool_profile_id"] = "fixture-" + tool["tool"].replace(".", "-")
    return tool


def _prepared_unit(unit_id: str) -> dict[str, Any]:
    folder = f"raw/preflight/fixture/{unit_id}"
    prepared: dict[str, Any] = {
        "unit_id": unit_id,
        "scopes_path": f"{folder}/temporal-scopes.csv",
        "mapping_path": f"{folder}/tool-scope-mappings.csv",
        "evidence_path": f"{folder}/evidence.json",
    }
    if unit_id.endswith("-general"):
        extension = "java" if unit_id.startswith("java") else "py"
        root = "src/main/java/fixture" if extension == "java" else "fixture"
        prepared.update(
            coverage_inventory_path=f"inventories/{unit_id}/coverage.json",
            operator_catalog_path=f"inventories/{unit_id}/operator-catalog.json",
            mutation_opportunities_path=f"inventories/{unit_id}/mutation-opportunities.json",
            mutation_target_paths=[f"{root}/Old.{extension}", f"{root}/Recent.{extension}"],
        )
    else:
        prepared.update(
            entity_inventory_path=f"inventories/{unit_id}/entities.json",
            ground_truth_path=f"inventories/{unit_id}/ground-truth.json",
        )
    return prepared


def _condition(
    unit: dict[str, Any], prepared: dict[str, Any], profile: dict[str, Any], window: str
) -> dict[str, Any]:
    window_label = "full" if window == "full" else f"{window}m"
    condition_id = "-".join(
        [unit["unit_id"], profile["track"], profile["tool"].replace(".", "-"), window_label]
    )
    condition: dict[str, Any] = {
        "condition_id": condition_id,
        "unit_id": unit["unit_id"],
        "language": unit["language"],
        "role": unit["role"],
        "track": profile["track"],
        "tool": profile["tool"],
        "tool_version": profile["tool_version"],
        "window": window,
        "environment_id": unit["environment_id"],
        "tool_profile_id": profile["tool_profile_id"],
        "mapping_path": prepared["mapping_path"],
        "filter_config_path": f"filters/{condition_id}.txt",
        "command": copy.deepcopy(profile["run_command"]),
    }
    if profile["track"] == "coverage":
        condition["inventory_path"] = prepared["coverage_inventory_path"]
    elif profile["track"] == "sfl":
        condition["inventory_path"] = prepared["entity_inventory_path"]
    return condition


if __name__ == "__main__":
    write_fixture_files()
