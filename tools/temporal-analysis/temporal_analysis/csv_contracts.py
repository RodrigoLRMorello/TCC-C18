"""The eight CSV contracts of the pilot (plan, Sections 7.2 to 7.9), with their row rules."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from temporal_analysis.csv_documents import Column, CsvContract, Row, divide, format_decimal
from temporal_analysis.document_rules import (
    BENCHMARK_BY_LANGUAGE,
    TOOL_LANGUAGE_AND_TRACK,
    TRACKS_BY_ROLE,
    condition_id_for,
)
from temporal_analysis.json_documents import schema_contents

Problems = list[tuple[str, str]]

_COMMON = schema_contents("common")["$defs"]
LANGUAGES = tuple(_COMMON["language"]["enum"])
TRACKS = tuple(_COMMON["track"]["enum"])
TOOLS = tuple(_COMMON["tool"]["enum"])
BENCHMARKS = tuple(_COMMON["benchmark"]["enum"])
WINDOWS = tuple(_COMMON["window"]["enum"])
UNIT_IDS = tuple(_COMMON["unit-id"]["enum"])
CANONICAL_STATUSES = tuple(_COMMON["canonical-mutation-status"]["enum"])
QUALIFICATION_STAGES = tuple(_COMMON["qualification-key"]["properties"]["stage"]["enum"])
TOP_N = (5, 10, 20, 30)


def _text(name: str, required: bool = True) -> Column:
    return Column(name, "string", required)


def _enum(name: str, values: tuple[str, ...], required: bool = True) -> Column:
    return Column(name, "enum", required, values)


def _integer(
    name: str, minimum: int | None = None, maximum: int | None = None, required: bool = True
) -> Column:
    return Column(name, "int", required, minimum=minimum, maximum=maximum)


def _decimal(name: str, maximum: Decimal | None = None, required: bool = True) -> Column:
    return Column(name, "decimal", required, minimum=Decimal(0), maximum=maximum)


def _kind(name: str, kind: str, required: bool = True) -> Column:
    return Column(name, kind, required)


def _filled_exactly_when(
    row: Row, name: str, condition: bool, when_filled: str, when_empty: str
) -> Problems:
    if condition and row[name] is None:
        return [(name, when_filled)]
    if not condition and row[name] is not None:
        return [(name, when_empty)]
    return []


def _condition_rule(track: str | None, tool_column: str) -> Any:
    """Consistency of condition_id with unit, language, track, tool and window (Section 2.1)."""

    def rule(row: Row) -> Problems:
        row_track = track or row["track"]
        unit_id, language, tool = row["unit_id"], row["language"], row[tool_column]
        problems = []
        if not unit_id.startswith(f"{language}-"):
            problems.append(("unit_id", f"is not a unit of language {language!r}"))
        role = unit_id.split("-", 1)[1]
        if row_track not in TRACKS_BY_ROLE[role]:
            problems.append(("unit_id", f"a {role} unit has no track {row_track!r}"))
        tool_language, tool_track = TOOL_LANGUAGE_AND_TRACK[tool]
        if (tool_language, tool_track) != (language, row_track):
            reason = f"{tool!r} is a {tool_language} tool of track {tool_track!r}"
            problems.append((tool_column, reason))
        expected = condition_id_for(unit_id, row_track, tool, row["window"])
        if row["condition_id"] != expected:
            problems.append(("condition_id", f"must be {expected!r}"))
        return problems

    return rule


def _qualification_rule(row: Row) -> Problems:
    problems = []
    disposition = row["stage"] == "queue-disposition"
    if disposition and row["attempt_number"] != 0:
        problems.append(("attempt_number", "must be 0 for queue-disposition"))
    if not disposition and row["attempt_number"] not in (1, 2):
        problems.append(("attempt_number", "must be 1 or 2 for an executed stage"))
    failing = row["status"] in ("failed", "blocked", "pending-decision")
    problems += _filled_exactly_when(
        row,
        "failure_code",
        failing,
        "must be filled when status is failed, blocked or pending-decision",
        "must be empty unless status is failed, blocked or pending-decision",
    )
    if row["attempt_number"] >= 1 and row["evidence_path"] is None:
        problems.append(("evidence_path", "must be filled when a stage was executed"))
    bug_id, subject = row["benchmark_bug_id"], row["qualification_subject"]
    if bug_id is not None and (subject == "general" or bug_id != subject):
        reason = "must be empty for the general subject and equal qualification_subject otherwise"
        problems.append(("benchmark_bug_id", reason))
    expected_benchmark = BENCHMARK_BY_LANGUAGE[row["language"]]
    if row["benchmark"] != expected_benchmark:
        problems.append(("benchmark", f"a {row['language']} family uses {expected_benchmark!r}"))
    return problems


def _scope_rule(row: Row) -> Problems:
    return _filled_exactly_when(
        row,
        "cutoff_utc",
        row["window"] != "full",
        "must be filled for a restricted window",
        "must be empty for the full window",
    )


def _mapping_rule(row: Row) -> Problems:
    status = row["mapping_status"]
    mapped = status == "mapped"
    problems = []
    if (row["native_entity_type"] is None) != (row["native_entity"] is None):
        problems.append(("native_entity", "must be filled exactly when native_entity_type is"))
    expected_scope = "not-applicable" if status == "not-applicable" else "applicable"
    if row["track_scope_status"] != expected_scope:
        reason = f"must be {expected_scope!r} when mapping_status is {status!r}"
        problems.append(("track_scope_status", reason))
    if mapped and row["native_entity_type"] is None:
        problems.append(("native_entity_type", "must be filled when mapping_status is 'mapped'"))
    if status == "not-applicable" and row["native_entity_type"] is not None:
        reason = "must be empty when mapping_status is 'not-applicable'"
        problems.append(("native_entity_type", reason))
    problems += _filled_exactly_when(
        row,
        "mapping_relationship",
        mapped,
        "must be filled when mapping_status is 'mapped'",
        "must be empty unless mapping_status is 'mapped'",
    )
    problems += _filled_exactly_when(
        row,
        "mapping_reason",
        not mapped,
        "must be filled unless mapping_status is 'mapped'",
        "must be empty when mapping_status is 'mapped'",
    )
    problems += _filled_exactly_when(
        row,
        "filter_config_path",
        mapped,
        "must be filled when mapping_status is 'mapped'",
        "must be empty unless mapping_status is 'mapped'",
    )
    problems += _filled_exactly_when(
        row,
        "provenance",
        mapped and row["mapping_relationship"] == "derived",
        "must be filled for a derived mapping",
        "must be empty unless the mapping is derived",
    )
    return problems


def _run_rule(row: Row) -> Problems:
    problems = _filled_exactly_when(
        row,
        "retry_reason",
        row["attempt_number"] == 2,
        "must be filled in attempt 2",
        "must be empty in attempt 1",
    )
    started, completed = row["started_at_utc"], row["completed_at_utc"]
    known = started is not None and completed is not None
    problems += _filled_exactly_when(
        row,
        "execution_duration_seconds",
        known,
        "must be filled when the native start and end are known",
        "must be empty when the native start or end is unknown",
    )
    if row["result_status"] == "completed":
        for name in ("started_at_utc", "completed_at_utc", "native_exit_code"):
            if row[name] is None:
                problems.append((name, "must be filled when result_status is 'completed'"))
    if known and completed < started:
        problems.append(("completed_at_utc", "must not be earlier than started_at_utc"))
    if row["result_path"].rsplit("/", 1)[-1] != "result.json":
        problems.append(("result_path", "must point to a result.json file"))
    return problems


def _coverage_rule(row: Row) -> Problems:
    problems = []
    if row["covered_lines"] + row["missed_lines"] != row["eligible_lines"]:
        problems.append(("missed_lines", "covered_lines + missed_lines must equal eligible_lines"))
    has_lines = row["eligible_lines"] > 0
    problems += _filled_exactly_when(
        row,
        "line_coverage",
        has_lines,
        "must be filled when eligible_lines is positive",
        "must be empty when eligible_lines is 0",
    )
    if (row["report_status"] == "not-applicable") == has_lines:
        reason = "must be 'not-applicable' exactly when eligible_lines is 0"
        problems.append(("report_status", reason))
    if row["report_status"] == "validated-zero" and row["covered_lines"] != 0:
        problems.append(("covered_lines", "must be 0 when report_status is 'validated-zero'"))
    names = ("eligible_branches", "covered_branches", "missed_branches")
    filled = [row[name] is not None for name in names]
    if any(filled) and not all(filled):
        reason = "branch counts must be all filled or all empty"
        problems += [(name, reason) for name, present in zip(names, filled) if not present]
    has_branches = all(filled)
    if has_branches:
        branches = row["covered_branches"] + row["missed_branches"]
        if branches != row["eligible_branches"]:
            reason = "covered_branches + missed_branches must equal eligible_branches"
            problems.append(("missed_branches", reason))
    problems += _filled_exactly_when(
        row,
        "branch_coverage",
        has_branches and row["eligible_branches"] > 0,
        "must be filled when there are eligible branches",
        "must be empty without branches or with eligible_branches 0",
    )
    return problems


def _mutation_rule(row: Row) -> Problems:
    problems = _filled_exactly_when(
        row,
        "native_status",
        row["status_source"] != "adapter",
        "must be filled unless status_source is 'adapter'",
        "must be empty when status_source is 'adapter'",
    )
    if row["status_source"] == "coverage-derived" and row["canonical_status"] != "uncovered":
        reason = "must be 'uncovered' when status_source is 'coverage-derived'"
        problems.append(("canonical_status", reason))
    return problems


def _sfl_rule(row: Row) -> Problems:
    in_scope, ranked = row["in_scope"], row["ranked"]
    problems = []
    if not in_scope and row["instrumented"]:
        problems.append(("instrumented", "must be false outside the scope"))
    if ranked != in_scope:
        problems.append(("ranked", "must be true exactly in the scope"))
    for name in ("ef", "ep", "nf", "np", "suspiciousness"):
        problems += _filled_exactly_when(
            row, name, in_scope, "must be filled in the scope", "must be empty outside the scope"
        )
    for name in ("window_rank", "tie_size"):
        problems += _filled_exactly_when(
            row,
            name,
            ranked,
            "must be filled when ranked is true",
            "must be empty when ranked is false",
        )
    rank = row["window_rank"]
    for n in TOP_N:
        expected = ranked and rank is not None and rank <= n
        if row[f"is_in_top_{n}"] != expected:
            reason = f"must be {str(expected).lower()} when window_rank is {rank}"
            problems.append((f"is_in_top_{n}", reason))
    problems += _filled_exactly_when(
        row,
        "exam_numerator",
        row["is_ground_truth"] and in_scope,
        "must be filled for a ground-truth line in the scope",
        "must be empty unless the line is ground truth in the scope",
    )
    numerator, denominator = row["exam_numerator"], row["exam_denominator"]
    for name in ("exam_denominator", "exam"):
        problems += _filled_exactly_when(
            row,
            name,
            numerator is not None,
            "must be filled when exam_numerator is filled",
            "must be empty when exam_numerator is empty",
        )
    if numerator is not None and rank is not None and numerator != rank:
        problems.append(("exam_numerator", "must equal window_rank"))
    if numerator is not None and denominator is not None:
        if numerator > denominator:
            problems.append(("exam_numerator", "must not exceed exam_denominator"))
        elif row["exam"] is not None and row["exam"] != divide(numerator, denominator):
            expected_exam = format_decimal(divide(numerator, denominator))
            reason = f"must be exam_numerator / exam_denominator = {expected_exam}"
            problems.append(("exam", reason))
    return problems


def _validation_rule(row: Row) -> Problems:
    scope = row["validation_scope"]
    condition = scope == "condition"
    problems = []
    for name in ("condition_id", "window"):
        problems += _filled_exactly_when(
            row,
            name,
            condition,
            "must be filled in the condition scope",
            "must be empty outside the condition scope",
        )
    required = {"condition": ("unit_id", "language", "track"), "track": ("language", "track")}
    for name in required.get(scope, ()):
        if row[name] is None:
            problems.append((name, f"must be filled in the {scope} scope"))
    unit_id, language = row["unit_id"], row["language"]
    if unit_id is not None and language is not None and not unit_id.startswith(f"{language}-"):
        problems.append(("unit_id", f"is not a unit of language {language!r}"))
    fields = (row["condition_id"], unit_id, row["track"], row["window"])
    if condition and all(value is not None for value in fields):
        window = row["window"] if row["window"] == "full" else f"{row['window']}m"
        condition_id = row["condition_id"]
        prefix, suffix = f"{unit_id}-{row['track']}-", f"-{window}"
        if not (condition_id.startswith(prefix) and condition_id.endswith(suffix)):
            problems.append(("condition_id", "does not match unit_id, track and window"))
    expected_values = {
        "track-status": ("track", ("validated", "blocked", "invalid")),
        "main-study-readiness": ("pilot", ("go", "no-go")),
    }
    if row["rule"] in expected_values:
        expected_scope, values = expected_values[row["rule"]]
        if scope != expected_scope:
            reason = f"must be {expected_scope!r} for the rule {row['rule']!r}"
            problems.append(("validation_scope", reason))
        if row["observed_value"] not in values:
            reason = f"must be one of {list(values)} for the rule {row['rule']!r}"
            problems.append(("observed_value", reason))
    return problems


REPOSITORY_QUALIFICATION = CsvContract(
    name="repository-qualification",
    columns=(
        _enum("language", LANGUAGES),
        _integer("candidate_rank", minimum=1),
        _text("repository_family_id"),
        _kind("repository_url", "url"),
        _enum("benchmark", BENCHMARKS),
        _kind("qualification_subject", "slug"),
        _kind("benchmark_bug_id", "slug", required=False),
        _enum("stage", QUALIFICATION_STAGES),
        _integer("attempt_number", minimum=0, maximum=2),
        _enum(
            "status",
            ("passed", "failed", "selected", "not-reached", "blocked", "pending-decision"),
        ),
        _kind("failure_code", "slug", required=False),
        _text("message"),
        _kind("evidence_path", "artifact-path", required=False),
        _kind("image_digest", "image-digest", required=False),
        _kind("checked_at_utc", "timestamp"),
    ),
    key=("language", "candidate_rank", "qualification_subject", "stage", "attempt_number"),
    order=("language", "candidate_rank", "qualification_subject", "stage", "attempt_number"),
    rules=(_qualification_rule,),
)

TEMPORAL_SCOPES = CsvContract(
    name="temporal-scopes",
    columns=(
        _enum("unit_id", UNIT_IDS),
        _enum("window", WINDOWS),
        _kind("source_path", "repo-path"),
        _kind("anchor_sha", "git-sha"),
        _kind("cutoff_utc", "timestamp", required=False),
        _kind("evidence_commit_sha", "git-sha"),
        _kind("evidence_committer_date_utc", "timestamp"),
        _integer("evidence_first_parent_distance", minimum=0),
        _integer("source_loc", minimum=0),
    ),
    key=("unit_id", "window", "source_path"),
    order=("unit_id", "window", "source_path"),
    rules=(_scope_rule,),
)

TOOL_SCOPE_MAPPINGS = CsvContract(
    name="tool-scope-mappings",
    columns=(
        _kind("condition_id", "condition-id"),
        _enum("unit_id", UNIT_IDS),
        _enum("language", LANGUAGES),
        _enum("track", TRACKS),
        _enum("tool", TOOLS),
        _text("tool_version"),
        _enum("window", WINDOWS),
        _kind("source_path", "repo-path"),
        _enum("track_scope_status", ("applicable", "not-applicable")),
        _text("native_entity_type", required=False),
        _text("native_entity", required=False),
        _enum("mapping_relationship", ("direct", "derived"), required=False),
        _enum("mapping_status", ("mapped", "not-applicable", "failed")),
        _text("mapping_reason", required=False),
        _text("provenance", required=False),
        _kind("filter_config_path", "artifact-path", required=False),
    ),
    key=("condition_id", "source_path", "native_entity_type", "native_entity"),
    order=("condition_id", "source_path", "native_entity_type", "native_entity"),
    rules=(_mapping_rule, _condition_rule(None, "tool")),
)

PILOT_RUNS = CsvContract(
    name="pilot-runs",
    columns=(
        _kind("condition_id", "condition-id"),
        _enum("unit_id", UNIT_IDS),
        _enum("language", LANGUAGES),
        _enum("track", TRACKS),
        _enum("tool", TOOLS),
        _text("tool_version"),
        _enum("window", WINDOWS),
        _integer("attempt_number", minimum=1, maximum=2),
        _enum("result_status", ("completed", "failed-technical", "failed-tool", "invalid")),
        _text("retry_reason", required=False),
        _kind("started_at_utc", "timestamp", required=False),
        _kind("completed_at_utc", "timestamp", required=False),
        _decimal("execution_duration_seconds", required=False),
        _integer("native_exit_code", minimum=0, maximum=255, required=False),
        _kind("result_path", "artifact-path"),
    ),
    key=("condition_id", "attempt_number"),
    order=("condition_id", "attempt_number"),
    rules=(_run_rule, _condition_rule(None, "tool")),
)

COVERAGE_RESULTS = CsvContract(
    name="coverage-results",
    columns=(
        _kind("condition_id", "condition-id"),
        _integer("attempt_number", minimum=1, maximum=2),
        _enum("unit_id", UNIT_IDS),
        _enum("language", LANGUAGES),
        _enum("tool", ("jacoco", "coverage.py")),
        _text("tool_version"),
        _kind("anchor_sha", "git-sha"),
        _enum("window", WINDOWS),
        _kind("source_path", "repo-path"),
        _enum("report_status", ("reported", "validated-zero", "not-applicable")),
        _integer("eligible_lines", minimum=0),
        _integer("covered_lines", minimum=0),
        _integer("missed_lines", minimum=0),
        _decimal("line_coverage", maximum=Decimal(1), required=False),
        _integer("eligible_branches", minimum=0, required=False),
        _integer("covered_branches", minimum=0, required=False),
        _integer("missed_branches", minimum=0, required=False),
        _decimal("branch_coverage", maximum=Decimal(1), required=False),
        _enum("validation_status", ("valid", "invalid")),
        _kind("raw_artifact_path", "artifact-path"),
    ),
    key=("condition_id", "source_path"),
    order=("condition_id", "source_path"),
    rules=(_coverage_rule, _condition_rule("coverage", "tool")),
)

MUTATION_RESULTS = CsvContract(
    name="mutation-results",
    columns=(
        _kind("condition_id", "condition-id"),
        _integer("attempt_number", minimum=1, maximum=2),
        _enum("unit_id", UNIT_IDS),
        _enum("language", LANGUAGES),
        _enum("tool", ("pit", "mutpy", "cosmic-ray", "mutmut")),
        _text("tool_version"),
        _kind("anchor_sha", "git-sha"),
        _enum("window", WINDOWS),
        _text("native_mutant_key"),
        _kind("source_path", "repo-path"),
        _integer("line_number", minimum=1),
        _text("operator_family"),
        _text("operator_native"),
        _text("native_status", required=False),
        _enum("canonical_status", CANONICAL_STATUSES),
        _enum("status_source", ("native", "coverage-derived", "adapter")),
        _text("status_detail"),
        _kind("raw_artifact_path", "artifact-path"),
    ),
    key=("condition_id", "source_path", "line_number", "operator_native", "native_mutant_key"),
    order=("condition_id", "source_path", "line_number", "operator_native", "native_mutant_key"),
    rules=(_mutation_rule, _condition_rule("mutation", "tool")),
)

SFL_RESULTS = CsvContract(
    name="sfl-results",
    columns=(
        _kind("condition_id", "condition-id"),
        _integer("attempt_number", minimum=1, maximum=2),
        _enum("unit_id", UNIT_IDS),
        _kind("bug_id", "slug"),
        _enum("language", LANGUAGES),
        _enum("collector_tool", ("jaguar", "charmfl")),
        _text("collector_tool_version"),
        _enum("formula", ("ochiai", "tarantula", "jaccard")),
        _enum("window", WINDOWS),
        _kind("source_path", "repo-path"),
        _integer("line_number", minimum=1),
        _kind("in_scope", "bool"),
        _kind("instrumented", "bool"),
        _kind("ranked", "bool"),
        _integer("ef", minimum=0, required=False),
        _integer("ep", minimum=0, required=False),
        _integer("nf", minimum=0, required=False),
        _integer("np", minimum=0, required=False),
        _decimal("suspiciousness", maximum=Decimal(1), required=False),
        _integer("window_rank", minimum=1, required=False),
        _integer("tie_size", minimum=1, required=False),
        _kind("is_ground_truth", "bool"),
        _kind("is_in_top_5", "bool"),
        _kind("is_in_top_10", "bool"),
        _kind("is_in_top_20", "bool"),
        _kind("is_in_top_30", "bool"),
        _integer("exam_numerator", minimum=1, required=False),
        _integer("exam_denominator", minimum=1, required=False),
        _decimal("exam", maximum=Decimal(1), required=False),
        _kind("raw_artifact_path", "artifact-path"),
    ),
    key=("condition_id", "formula", "source_path", "line_number"),
    order=("condition_id", "formula", "source_path", "line_number"),
    rules=(_sfl_rule, _condition_rule("sfl", "collector_tool")),
)

VALIDATION_RESULTS = CsvContract(
    name="validation-results",
    columns=(
        _enum("validation_scope", ("manifest", "dataset", "condition", "track", "pilot")),
        _kind("condition_id", "condition-id", required=False),
        _integer("attempt_number", minimum=1, maximum=2, required=False),
        _enum("unit_id", UNIT_IDS, required=False),
        _enum("language", LANGUAGES, required=False),
        _enum("track", TRACKS, required=False),
        _enum("window", WINDOWS, required=False),
        _text("artifact"),
        _kind("rule", "slug"),
        _text("observed_value", required=False),
        _text("expected_value", required=False),
        _enum("status", ("valid", "invalid", "blocked", "not-applicable")),
        _text("message"),
        _kind("evidence_path", "artifact-path", required=False),
        _kind("checked_at_utc", "timestamp"),
    ),
    key=(
        "validation_scope",
        "language",
        "track",
        "unit_id",
        "condition_id",
        "attempt_number",
        "artifact",
        "rule",
    ),
    order=(
        "validation_scope",
        "language",
        "track",
        "unit_id",
        "condition_id",
        "attempt_number",
        "artifact",
        "rule",
    ),
    rules=(_validation_rule,),
)

CONTRACTS = (
    REPOSITORY_QUALIFICATION,
    TEMPORAL_SCOPES,
    TOOL_SCOPE_MAPPINGS,
    PILOT_RUNS,
    COVERAGE_RESULTS,
    MUTATION_RESULTS,
    SFL_RESULTS,
    VALIDATION_RESULTS,
)
CONTRACTS_BY_NAME = {contract.name: contract for contract in CONTRACTS}
