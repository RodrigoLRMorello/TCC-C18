"""Semantic rules of the pilot documents: the checks JSON Schema cannot express."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from temporal_analysis.json_documents import (
    ROOT_FIELD,
    DocumentProblem,
    InvalidDocumentError,
    load_document,
    validate_document,
)

# Proposal, Section 3.2: fixed positions of the six project profiles.
PROFILE_QUEUE = (
    ("java", "Csv"),
    ("java", "Jsoup"),
    ("java", "Codec"),
    ("python", "tornado"),
    ("python", "luigi"),
    ("python", "scrapy"),
)
# Plan, Sections 6.2 to 6.4 and 7.4: language and track of each tool.
TOOL_LANGUAGE_AND_TRACK = {
    "jacoco": ("java", "coverage"),
    "coverage.py": ("python", "coverage"),
    "pit": ("java", "mutation"),
    "mutpy": ("python", "mutation"),
    "cosmic-ray": ("python", "mutation"),
    "mutmut": ("python", "mutation"),
    "jaguar": ("java", "sfl"),
    "charmfl": ("python", "sfl"),
}
# Proposal, Section 3.4: order in which the Python mutation tools are tried.
PYTHON_MUTATION_CHAIN = ("mutpy", "cosmic-ray", "mutmut")
BENCHMARK_BY_LANGUAGE = {"java": "defects4j", "python": "bugsinpy"}
# Proposal, Section 4.3: coverage and SFL filter instrumentation or collection.
FILTER_STAGES_BY_TRACK = {
    "coverage": ("instrumentation", "collection"),
    "mutation": ("mutation-generation",),
    "sfl": ("instrumentation", "collection"),
}
# Plan, Section 2.1: order of units, tracks and windows of the conditions.
UNIT_IDS = ("java-general", "java-benchmark-defect", "python-general", "python-benchmark-defect")
TRACKS_BY_ROLE = {"general": ("coverage", "mutation"), "benchmark-defect": ("sfl",)}
WINDOWS = ("full", "3", "6", "9", "12")
LANGUAGE_TRACKS = tuple(
    (language, track)
    for language in ("java", "python")
    for track in ("coverage", "mutation", "sfl")
)
PLACEHOLDER = re.compile(
    r"(?<![A-Za-z0-9])(?:TODO|TBD|FIXME|CHANGEME|PLACEHOLDER)(?![A-Za-z0-9])|\$\{"
)
TIMESTAMP_FORMATS = ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S.%fZ")
CONFIGURATION_SCHEMAS = frozenset(
    {
        "manifest-preliminary",
        "project-profile",
        "tool-profile",
        "manifest-qualified",
        "manifest-locked",
        "decision-request",
    }
)

Rule = Callable[[Any], list[DocumentProblem]]


def condition_id_for(unit_id: str, track: str, tool: str, window: str) -> str:
    """Readable condition id of Section 2.1: dots of the tool become hyphens, windows end in m."""
    window_label = window if window == "full" else f"{window}m"
    return "-".join([unit_id, track, tool.replace(".", "-"), window_label])


def check_document(document: Any, schema_name: str, source: str) -> None:
    """Validate the structure of a document and then its semantic rules."""
    validate_document(document, schema_name, source)
    _raise_if_any(source, semantic_problems(document, schema_name))


def load_checked_document(path: Path, schema_name: str) -> Any:
    """Read a JSON file and validate its structure and semantic rules."""
    document = load_document(path, schema_name)
    _raise_if_any(str(path), semantic_problems(document, schema_name))
    return document


def semantic_problems(document: Any, schema_name: str) -> list[DocumentProblem]:
    """Semantic problems of a structurally valid document."""
    problems = _timestamp_problems(document)
    if schema_name in CONFIGURATION_SCHEMAS:
        problems += _placeholder_problems(document)
    rule = SINGLE_DOCUMENT_RULES.get(schema_name)
    if rule is not None:
        problems += rule(document)
    return problems


def load_preliminary_with_profiles(path: Path) -> tuple[Any, list[Any]]:
    """Read the preliminary manifest and its six profiles, which must stay inside its folder."""
    manifest = load_checked_document(path, "manifest-preliminary")
    folder = path.parent.resolve()
    profiles = []
    for index, relative in enumerate(manifest["project_profiles"]):
        profile_path = (folder / relative).resolve()
        if not profile_path.is_relative_to(folder):
            problem = DocumentProblem(
                f"$.project_profiles[{index}]", "resolves outside the folder of the manifest"
            )
            raise InvalidDocumentError(str(path), [problem])
        profiles.append(load_checked_document(profile_path, "project-profile"))
    check_preliminary_profiles(profiles, str(path))
    return manifest, profiles


def check_preliminary_profiles(profiles: Sequence[Any], source: str) -> None:
    """The six profiles must follow the fixed positions of the candidate queues."""
    problems = []
    for index, (profile, expected) in enumerate(zip(profiles, PROFILE_QUEUE)):
        found = (profile["language"], profile["repository_family_id"])
        if found != expected:
            problems.append(
                DocumentProblem(
                    f"$.project_profiles[{index}]",
                    f"position {index + 1} must be the {expected[0]} family {expected[1]!r}, "
                    f"found the {found[0]} family {found[1]!r}",
                )
            )
    _raise_if_any(source, problems)


def check_locked_preserves_qualified(qualified: Any, locked: Any, source: str) -> None:
    """The locked manifest keeps every qualified field; only stage changes."""
    problems = [
        DocumentProblem(f"{ROOT_FIELD}.{name}", "differs from the qualified manifest")
        for name, value in qualified.items()
        if name != "stage" and locked.get(name) != value
    ]
    _raise_if_any(source, problems)


def check_opportunities_against_catalog(opportunities: Any, catalog: Any, source: str) -> None:
    """Every opportunity uses a family and an operator declared in the catalog."""
    operators_by_family = {
        family["native_name"]: family["operators"] for family in catalog["families"]
    }
    problems = []
    for index, opportunity in enumerate(opportunities):
        family = opportunity["operator_family"]
        if family not in operators_by_family:
            field = f"$[{index}].operator_family"
            problems.append(DocumentProblem(field, "is not a catalog family"))
        elif opportunity["operator_native"] not in operators_by_family[family]:
            field = f"$[{index}].operator_native"
            reason = f"is not an operator of the family {family!r}"
            problems.append(DocumentProblem(field, reason))
    _raise_if_any(source, problems)


def check_decision_matches_request(
    decision: Any, request: Any, request_path: str, source: str
) -> None:
    """A decision applies only to the exact request it answers."""
    problems = []
    if decision["decision_id"] != request["decision_id"]:
        problems.append(DocumentProblem("$.decision_id", "does not match the request"))
    if decision["request_path"] != request_path:
        problems.append(DocumentProblem("$.request_path", "does not point to the request"))
    _raise_if_any(source, problems)


def _project_profile_problems(profile: Any) -> list[DocumentProblem]:
    language = profile["language"]
    problems = _benchmark_problems(profile["benchmark"], language, "$.benchmark")
    for name in ("production_roots", "test_roots", "excluded_paths"):
        problems += _order_problems(profile[name], f"$.{name}")
    problems += _tools_problems(profile["tools"], "$.tools", language)
    problems += _composition_problems(profile["tools"], language)
    return problems


def _tool_profile_problems(tool: Any) -> list[DocumentProblem]:
    return _tools_problems([tool], ROOT_FIELD, None, single=True)


def _qualified_problems(manifest: Any) -> list[DocumentProblem]:
    environment_ids = [environment["environment_id"] for environment in manifest["environments"]]
    problems = _duplicate_problems(environment_ids, "$.environments", "environment_id")
    problems += _set_of_units_problems([unit["unit_id"] for unit in manifest["units"]], "$.units")
    problems += _set_of_units_problems(
        [prepared["unit_id"] for prepared in manifest["prepared_units"]], "$.prepared_units"
    )
    general_by_language = {
        unit["language"]: unit for unit in manifest["units"] if unit["role"] == "general"
    }
    for index, unit in enumerate(manifest["units"]):
        field = f"$.units[{index}]"
        language, role = unit["unit_id"].split("-", 1)
        if unit["language"] != language:
            problems.append(DocumentProblem(f"{field}.language", "does not match unit_id"))
        if unit["role"] != role:
            problems.append(DocumentProblem(f"{field}.role", "does not match unit_id"))
        if unit["environment_id"] not in environment_ids:
            reason = "references no environment of the manifest"
            problems.append(DocumentProblem(f"{field}.environment_id", reason))
        for name in ("production_roots", "test_roots", "excluded_paths"):
            problems += _order_problems(unit[name], f"{field}.{name}")
        general = general_by_language.get(unit["language"])
        if role == "benchmark-defect":
            benchmark_field = f"{field}.benchmark"
            problems += _benchmark_problems(unit["benchmark"], unit["language"], benchmark_field)
            if general is not None and unit["repository_url"] != general["repository_url"]:
                reason = "must be the repository of the general unit"
                problems.append(DocumentProblem(f"{field}.repository_url", reason))
    for index, prepared in enumerate(manifest["prepared_units"]):
        if "mutation_target_paths" in prepared:
            field = f"$.prepared_units[{index}].mutation_target_paths"
            problems += _order_problems(prepared["mutation_target_paths"], field)
    problems += _tools_problems(manifest["tool_profiles"], "$.tool_profiles", None)
    found = Counter(TOOL_LANGUAGE_AND_TRACK[tool["tool"]] for tool in manifest["tool_profiles"])
    for language, track in LANGUAGE_TRACKS:
        if found[(language, track)] != 1:
            problems.append(
                DocumentProblem(
                    "$.tool_profiles", f"must have exactly one {language} tool for track {track!r}"
                )
            )
    return problems


def _locked_problems(manifest: Any) -> list[DocumentProblem]:
    problems = _qualified_problems(manifest)
    conditions = manifest["conditions"]
    expected = [
        (unit_id, track, window)
        for unit_id in UNIT_IDS
        for track in TRACKS_BY_ROLE[unit_id.split("-", 1)[1]]
        for window in WINDOWS
    ]
    found = [(item["unit_id"], item["track"], item["window"]) for item in conditions]
    for index, (expected_item, found_item) in enumerate(zip(expected, found)):
        if expected_item != found_item:
            problems.append(
                DocumentProblem(
                    "$.conditions",
                    f"must follow the order of Section 2.1: position {index} should be "
                    f"{expected_item}, found {found_item}",
                )
            )
            break
    problems += _duplicate_problems(
        [item["condition_id"] for item in conditions], "$.conditions", "condition_id"
    )
    keys = [
        f"{item['unit_id']}/{item['track']}/{item['tool']}/{item['tool_version']}/{item['window']}"
        for item in conditions
    ]
    problems += _duplicate_problems(keys, "$.conditions", "unit/track/tool/version/window")
    units = {unit["unit_id"]: unit for unit in manifest["units"]}
    prepared_units = {prepared["unit_id"]: prepared for prepared in manifest["prepared_units"]}
    tools = {tool["tool_profile_id"]: tool for tool in manifest["tool_profiles"]}
    for index, condition in enumerate(conditions):
        problems += _condition_problems(
            condition,
            f"$.conditions[{index}]",
            units[condition["unit_id"]],
            prepared_units.get(condition["unit_id"]),
            tools.get(condition["tool_profile_id"]),
        )
    return problems


def _condition_problems(
    condition: Any, field: str, unit: Any, prepared: Any, tool: Any
) -> list[DocumentProblem]:
    problems = []
    for name in ("language", "role", "environment_id"):
        if condition[name] != unit[name]:
            problems.append(DocumentProblem(f"{field}.{name}", "does not match the unit"))
    if condition["track"] not in TRACKS_BY_ROLE[condition["role"]]:
        problems.append(DocumentProblem(f"{field}.track", "is not a track of the unit role"))
    if tool is None:
        reason = "references no tool profile of the manifest"
        problems.append(DocumentProblem(f"{field}.tool_profile_id", reason))
    else:
        for name in ("tool", "tool_version", "track"):
            if condition[name] != tool[name]:
                reason = "does not match the tool profile"
                problems.append(DocumentProblem(f"{field}.{name}", reason))
        if TOOL_LANGUAGE_AND_TRACK[condition["tool"]][0] != condition["language"]:
            reason = "is not a tool of the condition language"
            problems.append(DocumentProblem(f"{field}.tool", reason))
    expected_id = condition_id_for(
        condition["unit_id"], condition["track"], condition["tool"], condition["window"]
    )
    if condition["condition_id"] != expected_id:
        problems.append(DocumentProblem(f"{field}.condition_id", f"must be {expected_id!r}"))
    if prepared is not None:
        if condition["mapping_path"] != prepared["mapping_path"]:
            reason = "must be the mapping of the prepared unit"
            problems.append(DocumentProblem(f"{field}.mapping_path", reason))
        inventory_name = {"coverage": "coverage_inventory_path", "sfl": "entity_inventory_path"}
        expected_inventory = prepared.get(inventory_name.get(condition["track"], ""))
        if "inventory_path" in condition and condition["inventory_path"] != expected_inventory:
            reason = "must be the inventory of the prepared unit"
            problems.append(DocumentProblem(f"{field}.inventory_path", reason))
    return problems


def _tools_problems(
    tools: Sequence[Any], field: str, language: str | None, single: bool = False
) -> list[DocumentProblem]:
    ids = [tool["tool_profile_id"] for tool in tools]
    problems = [] if single else _duplicate_problems(ids, field, "tool_profile_id")
    for index, tool in enumerate(tools):
        item = field if single else f"{field}[{index}]"
        name = tool["tool"]
        tool_language, tool_track = TOOL_LANGUAGE_AND_TRACK[name]
        if tool["track"] != tool_track:
            reason = f"{name!r} belongs to track {tool_track!r}"
            problems.append(DocumentProblem(f"{item}.track", reason))
        if language is not None and tool_language != language:
            reason = f"{name!r} is not a {language} tool"
            problems.append(DocumentProblem(f"{item}.tool", reason))
        stage = tool["filter_contract"]["application_stage"]
        if stage not in FILTER_STAGES_BY_TRACK[tool["track"]]:
            problems.append(
                DocumentProblem(
                    f"{item}.filter_contract.application_stage",
                    f"is not a filter stage of track {tool['track']!r}",
                )
            )
        problems += _order_problems(tool["evidence_paths"], f"{item}.evidence_paths")
    return problems


def _composition_problems(tools: Sequence[Any], language: str) -> list[DocumentProblem]:
    by_track: dict[str, list[str]] = {"coverage": [], "mutation": [], "sfl": []}
    for tool in tools:
        by_track[tool["track"]].append(tool["tool"])
    problems = []
    for track in ("coverage", "sfl"):
        if len(by_track[track]) != 1:
            reason = f"must have exactly one tool for track {track!r}"
            problems.append(DocumentProblem("$.tools", reason))
    mutation = tuple(by_track["mutation"])
    if language == "java" and len(mutation) != 1:
        reason = "must have exactly one tool for track 'mutation'"
        problems.append(DocumentProblem("$.tools", reason))
    chain_prefix = PYTHON_MUTATION_CHAIN[: len(mutation)]
    if language == "python" and (not mutation or mutation != chain_prefix):
        reason = "Python mutation tools must follow the order mutpy, cosmic-ray, mutmut"
        problems.append(DocumentProblem("$.tools", reason))
    return problems


def _coverage_inventory_problems(inventory: Any) -> list[DocumentProblem]:
    paths = [file["source_path"] for file in inventory["files"]]
    problems = _order_problems(paths, "$.files")
    problems += _duplicate_problems(paths, "$.files", "source_path")
    for index, file in enumerate(inventory["files"]):
        field = f"$.files[{index}]"
        for name in ("eligible_line_numbers", "covered_line_numbers", "excluded_line_numbers"):
            problems += _order_problems(file[name], f"{field}.{name}")
        outside = sorted(set(file["covered_line_numbers"]) - set(file["eligible_line_numbers"]))
        if outside:
            reason = f"lines {outside} are not eligible"
            problems.append(DocumentProblem(f"{field}.covered_line_numbers", reason))
    return problems


def _test_inventory_problems(tests: Any) -> list[DocumentProblem]:
    return _duplicate_problems([test["test_id"] for test in tests], ROOT_FIELD, "test_id")


def _entity_inventory_problems(entities: Any) -> list[DocumentProblem]:
    keys = [(entity["source_path"], entity["line_number"]) for entity in entities]
    return _order_problems(keys, ROOT_FIELD) + _duplicate_problems(keys, ROOT_FIELD, "entity")


def _ground_truth_problems(rows: Any) -> list[DocumentProblem]:
    keys = [(row["source_path"], row["line_number"]) for row in rows]
    problems = _duplicate_problems(keys, ROOT_FIELD, "line")
    if len({(row["buggy_sha"], row["fixed_sha"]) for row in rows}) > 1:
        problems.append(DocumentProblem(ROOT_FIELD, "every line must come from the same defect"))
    return problems


def _catalog_problems(catalog: Any) -> list[DocumentProblem]:
    names = [family["native_name"] for family in catalog["families"]]
    return _duplicate_problems(names, "$.families", "native_name")


def _opportunities_problems(opportunities: Any) -> list[DocumentProblem]:
    identities = [
        (
            item["source_path"],
            item["line_number"],
            item["operator_native"],
            item["native_mutant_key"],
        )
        for item in opportunities
    ]
    return _duplicate_problems(identities, ROOT_FIELD, "mutant identity")


def _execution_problems(record: Any) -> list[DocumentProblem]:
    problems = []
    started = _parse_timestamp(record["started_at_utc"] or "")
    completed = _parse_timestamp(record["completed_at_utc"] or "")
    if started is not None and completed is not None and completed < started:
        reason = "must not be earlier than started_at_utc"
        problems.append(DocumentProblem("$.completed_at_utc", reason))
    for name in ("raw_artifact_paths", "output_paths"):
        if name in record:
            problems += _order_problems(record[name], f"$.{name}")
    return problems


def _decision_request_problems(request: Any) -> list[DocumentProblem]:
    return _order_problems(request["evidence_paths"], "$.evidence_paths")


def _decisions_problems(decisions: Any) -> list[DocumentProblem]:
    ids = [decision["decision_id"] for decision in decisions]
    return _duplicate_problems(ids, ROOT_FIELD, "decision_id")


def _history_evidence_problems(evidence: Any) -> list[DocumentProblem]:
    problems = []
    for name in ("production_roots", "test_roots", "excluded_paths", "unmatched_excluded_paths"):
        problems += _order_problems(evidence[name], f"$.{name}")
    unknown = sorted(set(evidence["unmatched_excluded_paths"]) - set(evidence["excluded_paths"]))
    if unknown:
        reason = f"{unknown} are not excluded paths"
        problems.append(DocumentProblem("$.unmatched_excluded_paths", reason))
    if evidence["anchor_sha"] not in evidence["git_command"]:
        problems.append(DocumentProblem("$.git_command", "must name the anchor commit"))
    windows = evidence["windows"]
    # Proposal, Section 4.2: 3 ⊆ 6 ⊆ 9 ⊆ 12 ⊆ full, so no size shrinks along this chain.
    chain = [1, 2, 3, 4, 0]
    for smaller, larger in zip(chain, chain[1:]):
        for name in ("files", "loc"):
            if windows[smaller][name] > windows[larger][name]:
                reason = f"must not exceed the {name} of the window {windows[larger]['window']}"
                problems.append(DocumentProblem(f"$.windows[{smaller}].{name}", reason))
    later = _parse_timestamp(evidence["anchor_committer_date_utc"])
    for index in chain[:-1]:
        cutoff = _parse_timestamp(windows[index]["cutoff_utc"])
        if cutoff is not None and later is not None and cutoff >= later:
            reason = "must be earlier than the anchor and than the cutoff of the shorter window"
            problems.append(DocumentProblem(f"$.windows[{index}].cutoff_utc", reason))
        later = cutoff
    return problems


SINGLE_DOCUMENT_RULES: dict[str, Rule] = {
    "project-profile": _project_profile_problems,
    "tool-profile": _tool_profile_problems,
    "manifest-qualified": _qualified_problems,
    "manifest-locked": _locked_problems,
    "coverage-inventory": _coverage_inventory_problems,
    "test-inventory": _test_inventory_problems,
    "entity-inventory": _entity_inventory_problems,
    "ground-truth": _ground_truth_problems,
    "operator-catalog": _catalog_problems,
    "mutation-opportunities": _opportunities_problems,
    "native-exit": _execution_problems,
    "result": _execution_problems,
    "decision-request": _decision_request_problems,
    "decisions": _decisions_problems,
    "history-evidence": _history_evidence_problems,
}


def _benchmark_problems(benchmark: str, language: str, field: str) -> list[DocumentProblem]:
    expected = BENCHMARK_BY_LANGUAGE[language]
    if benchmark != expected:
        return [DocumentProblem(field, f"a {language} family uses {expected!r}")]
    return []


def _set_of_units_problems(unit_ids: list[str], field: str) -> list[DocumentProblem]:
    missing = [unit_id for unit_id in UNIT_IDS if unit_id not in unit_ids]
    problems = _duplicate_problems(unit_ids, field, "unit_id")
    if missing:
        problems.append(DocumentProblem(field, f"units {missing} are missing"))
    return problems


def _order_problems(values: Sequence[Any], field: str) -> list[DocumentProblem]:
    if list(values) != sorted(values):
        return [DocumentProblem(field, "must be in ascending order")]
    return []


def _duplicate_problems(values: Iterable[Any], field: str, name: str) -> list[DocumentProblem]:
    counts = Counter(values)
    return [
        DocumentProblem(field, f"{name} {value!r} appears more than once")
        for value in sorted(value for value, count in counts.items() if count > 1)
    ]


def _placeholder_problems(document: Any) -> list[DocumentProblem]:
    return [
        DocumentProblem(field, f"{value!r} contains an unresolved placeholder")
        for field, value in _strings(document, ROOT_FIELD)
        if PLACEHOLDER.search(value)
    ]


def _timestamp_problems(document: Any) -> list[DocumentProblem]:
    return [
        DocumentProblem(field, f"{value!r} is not a valid date and time")
        for field, value in _strings(document, ROOT_FIELD)
        if field.endswith("_utc") and _parse_timestamp(value) is None
    ]


def _parse_timestamp(value: str) -> datetime | None:
    for timestamp_format in TIMESTAMP_FORMATS:
        try:
            return datetime.strptime(value, timestamp_format)
        except ValueError:
            continue
    return None


def _strings(value: Any, field: str) -> Iterator[tuple[str, str]]:
    if isinstance(value, str):
        yield field, value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from _strings(item, f"{field}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _strings(item, f"{field}[{index}]")


def _raise_if_any(source: str, problems: list[DocumentProblem]) -> None:
    if problems:
        raise InvalidDocumentError(source, problems)
