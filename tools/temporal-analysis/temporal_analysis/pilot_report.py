"""Offline diagnostic of the pilot (plan, Section 8; proposal, Section 7).

The report runs at any stage, even with nothing but the preliminary manifest, and never runs a
tool, reaches the network or needs the images. What it cannot check stays `blocked` with a
reason, and anything short of complete evidence plus a human confirmation is `no-go`.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any

from temporal_analysis.artifacts import RESULT_RECORD, ArtifactsRoot
from temporal_analysis.csv_contracts import CONTRACTS
from temporal_analysis.csv_documents import divide, read_csv
from temporal_analysis.document_rules import LANGUAGE_TRACKS, TRACKS_BY_ROLE, WINDOWS
from temporal_analysis.json_documents import InvalidDocumentError
from temporal_analysis.temporal_scopes import scope_problems

SUMMARY_FILE = "pilot-summary.md"
# Plan, Section 4.1: the manifest of each stage, from the most advanced to the least.
STAGES = (
    ("locked", "manifest.locked.json", "manifest-locked"),
    ("qualified", "manifest.qualified.json", "manifest-qualified"),
    ("preliminary", "manifest.input.json", "manifest-preliminary"),
)
HUMAN_RECORD = "decisions.json"
GO_DECISION_KIND = "pilot-go"
# Plan, Section 7.9: the minimum catalogue of rules, in the order the report writes them.
DATASET_RULES = ("dataset-schema", "dataset-key")
SCOPE_RULES = ("scope-nesting", "scope-distinct")
CONDITION_RULES = ("condition-completeness", "native-outcome", "mapping-completeness", "filter-use")
# Rules whose evidence comes from a track dataset; the tracks tasks fill them in.
TRACK_DATASET_RULES = {
    "coverage-results.csv": ("coverage-counts",),
    "mutation-results.csv": ("mutation-identity", "mutation-status"),
    "sfl-results.csv": ("sfl-tests", "sfl-ground-truth", "sfl-counts"),
}
CROSS_CHECKS = {
    "coverage-results.csv": "cross-check-coverage",
    "mutation-results.csv": "cross-check-mutation",
    "sfl-results.csv": "cross-check-sfl",
}
NOT_PRODUCED = "the dataset has not been produced yet"
NOT_EXECUTED = "not-executed"


@dataclass(frozen=True)
class Rule:
    """One row of validation-results, before it becomes a dict."""

    rule: str
    scope: str
    artifact: str
    status: str
    message: str
    observed_value: str | None = None
    expected_value: str | None = None
    condition_id: str | None = None
    attempt_number: int | None = None
    unit_id: str | None = None
    language: str | None = None
    track: str | None = None
    window: str | None = None
    evidence_path: str | None = None


@dataclass(frozen=True)
class ConditionState:
    """What the root preserved about one condition of the locked manifest."""

    condition_id: str
    unit_id: str
    language: str
    track: str
    tool: str
    window: str
    status: str
    reason: str
    attempt_number: int | None = None
    result_status: str | None = None
    duration_seconds: Decimal | None = None
    evidence_path: str | None = None


@dataclass(frozen=True)
class TrackState:
    """One of the six mandatory combinations of language and track."""

    language: str
    track: str
    status: str
    reason: str
    unit_id: str | None = None
    tool: str | None = None
    valid_conditions: int = 0


@dataclass(frozen=True)
class Diagnostic:
    """Everything the report knows, ready to become rows and a summary."""

    stage: str | None
    checked_at: datetime
    rules: tuple[Rule, ...]
    conditions: tuple[ConditionState, ...]
    tracks: tuple[TrackState, ...]
    technical_readiness: bool
    human_confirmation: bool
    decision: str
    reason: str
    manifest_name: str | None = None
    datasets: Mapping[str, Sequence[Mapping[str, Any]] | None] = field(default_factory=dict)


def diagnose(root: ArtifactsRoot, *, checked_at: datetime) -> Diagnostic:
    """Read whatever the root preserved and decide conservatively."""
    rules: list[Rule] = []
    stage, manifest_name, manifest = _read_manifest(root, rules)
    _check_references(root, manifest, manifest_name, rules)
    datasets = _read_datasets(root, rules)
    _check_scopes(datasets, rules)
    conditions = _read_conditions(root, manifest, datasets, rules)
    _check_track_rules(datasets, rules)
    tracks = _read_tracks(manifest, conditions, rules)
    technical = _technical_readiness(rules, conditions, tracks)
    confirmed = _human_confirmation(root, rules, technical)
    decision, reason = decide(stage, technical, confirmed, rules)
    # A pilot that only lacks evidence is blocked; invalid is for evidence that failed a rule.
    broken = any(rule.status == "invalid" for rule in rules)
    status = "valid" if decision == "go" else "invalid" if broken else "blocked"
    rules.append(
        Rule(
            "main-study-readiness", "pilot", SUMMARY_FILE, status,
            f"the main study is {decision}: {reason}",
            observed_value=decision, expected_value="go",
        )
    )
    return Diagnostic(
        stage=stage,
        checked_at=checked_at,
        rules=tuple(rules),
        conditions=tuple(conditions),
        tracks=tuple(tracks),
        technical_readiness=technical,
        human_confirmation=confirmed,
        decision=decision,
        reason=reason,
        manifest_name=manifest_name,
        datasets=datasets,
    )


def validation_rows(diagnostic: Diagnostic) -> list[dict[str, Any]]:
    """Rows of the validation-results contract (plan, Section 7.9)."""
    return [
        {
            "validation_scope": rule.scope,
            "condition_id": rule.condition_id,
            "attempt_number": rule.attempt_number,
            "unit_id": rule.unit_id,
            "language": rule.language,
            "track": rule.track,
            "window": rule.window,
            "artifact": rule.artifact,
            "rule": rule.rule,
            "observed_value": rule.observed_value,
            "expected_value": rule.expected_value,
            "status": rule.status,
            "message": rule.message,
            "evidence_path": rule.evidence_path,
            "checked_at_utc": diagnostic.checked_at,
        }
        for rule in diagnostic.rules
    ]


def _read_manifest(
    root: ArtifactsRoot, rules: list[Rule]
) -> tuple[str | None, str | None, Mapping[str, Any] | None]:
    """The most advanced manifest the root holds, validated (plan, Section 8, step 1)."""
    for stage, name, schema in STAGES:
        if not root.file(name).is_file():
            continue
        try:
            manifest = root.read_json(name, schema)
        except InvalidDocumentError as error:
            problems = "; ".join(f"{problem.field}: {problem.reason}" for problem in error.problems)
            rules.append(Rule(
                "manifest-schema", "manifest", name, "invalid",
                f"the {stage} manifest is not valid: {problems[:300]}",
                observed_value="invalid", expected_value="valid", evidence_path=name,
            ))
            return stage, name, None
        rules.append(Rule(
            "manifest-schema", "manifest", name, "valid",
            f"the {stage} manifest follows its schema and rules",
            observed_value="valid", expected_value="valid", evidence_path=name,
        ))
        return stage, name, manifest
    rules.append(Rule(
        "manifest-schema", "manifest", STAGES[-1][1], "blocked",
        "the root has no manifest of any stage",
        observed_value="absent", expected_value="valid",
    ))
    return None, None, None


def _check_references(
    root: ArtifactsRoot,
    manifest: Mapping[str, Any] | None,
    manifest_name: str | None,
    rules: list[Rule],
) -> None:
    """Every path the manifest names must exist in the root (plan, Section 8, step 1)."""
    if manifest is None:
        rules.append(Rule(
            "artifact-reference", "manifest", manifest_name or STAGES[-1][1], "blocked",
            "there is no valid manifest whose references could be followed",
        ))
        return
    referenced = sorted(_paths_of(manifest))
    missing = [path for path in referenced if not root.file(path).exists()]
    status = "valid" if not missing else "invalid"
    message = (
        f"{len(referenced)} referenced paths exist"
        if not missing
        else f"{len(missing)} referenced paths are missing: {missing[:3]}"
    )
    rules.append(Rule(
        "artifact-reference", "manifest", manifest_name or "", status, message,
        observed_value=str(len(referenced) - len(missing)), expected_value=str(len(referenced)),
        evidence_path=manifest_name,
    ))


def _read_datasets(
    root: ArtifactsRoot, rules: list[Rule]
) -> dict[str, list[Mapping[str, Any]] | None]:
    """Read the eight datasets that exist and validate each against its contract."""
    datasets: dict[str, list[Mapping[str, Any]] | None] = {}
    for contract in CONTRACTS:
        name = contract.file_name
        if not root.file(name).is_file():
            datasets[name] = None
            for rule in DATASET_RULES:
                rules.append(Rule(rule, "dataset", name, "blocked", NOT_PRODUCED))
            continue
        try:
            rows = read_csv(root.file(name), contract)
        except InvalidDocumentError as error:
            datasets[name] = None
            key_problems = [p for p in error.problems if "repeats the key" in p.reason]
            for rule in DATASET_RULES:
                broken = key_problems if rule == "dataset-key" else error.problems
                if not broken:
                    # The rows the reader could not parse were never compared with each other.
                    rules.append(Rule(
                        rule, "dataset", name, "blocked",
                        f"{name} could not be read, so this rule was not applied",
                        evidence_path=name,
                    ))
                    continue
                detail = "; ".join(f"{p.field}: {p.reason}" for p in broken)
                rules.append(Rule(
                    rule, "dataset", name, "invalid", f"{name} is not valid: {detail[:300]}",
                    observed_value="invalid", expected_value="valid", evidence_path=name,
                ))
            continue
        datasets[name] = rows
        for rule in DATASET_RULES:
            rules.append(Rule(
                rule, "dataset", name, "valid",
                f"{name} follows the contract with {len(rows)} rows",
                observed_value=str(len(rows)), evidence_path=name,
            ))
    return datasets


def _check_scopes(
    datasets: Mapping[str, Sequence[Mapping[str, Any]] | None], rules: list[Rule]
) -> None:
    """Nesting and differentiation of the five windows (proposal, Section 4.2)."""
    name = "temporal-scopes.csv"
    rows = datasets.get(name)
    if rows is None:
        for rule in SCOPE_RULES:
            rules.append(Rule(rule, "dataset", name, "blocked", NOT_PRODUCED))
        return
    by_unit: dict[str, dict[str, set[str]]] = {}
    for row in rows:
        windows = by_unit.setdefault(row["unit_id"], {window: set() for window in WINDOWS})
        windows[row["window"]].add(row["source_path"])
    if not by_unit:
        for rule in SCOPE_RULES:
            rules.append(Rule(rule, "dataset", name, "blocked", "the dataset has no unit"))
        return
    problems: dict[str, list[str]] = {"scope-nesting": [], "scope-distinct": []}
    for unit_id, windows in sorted(by_unit.items()):
        for problem in scope_problems(windows):
            distinct = problem.code == "no-restricted-difference"
            rule = "scope-distinct" if distinct else "scope-nesting"
            problems[rule].append(f"{unit_id}: {problem.message}")
    for rule, found in problems.items():
        status = "valid" if not found else "invalid"
        message = f"{len(by_unit)} units follow the rule" if not found else "; ".join(found)[:300]
        rules.append(Rule(
            rule, "dataset", name, status, message,
            observed_value=str(len(found)), expected_value="0", evidence_path=name,
        ))


def _read_conditions(
    root: ArtifactsRoot,
    manifest: Mapping[str, Any] | None,
    datasets: Mapping[str, Sequence[Mapping[str, Any]] | None],
    rules: list[Rule],
) -> list[ConditionState]:
    """The 30 conditions of the locked manifest and the evidence each one has."""
    if manifest is None or "conditions" not in manifest:
        for rule in CONDITION_RULES:
            rules.append(Rule(
                rule, "dataset", "pilot-runs.csv", "blocked",
                "the conditions are not materialized: there is no locked manifest",
            ))
        return []
    runs = {
        (row["condition_id"], row["attempt_number"]): row
        for row in datasets.get("pilot-runs.csv") or []
    }
    mappings = datasets.get("tool-scope-mappings.csv")
    states = []
    for condition in manifest["conditions"]:
        state = _condition_state(root, condition, runs)
        states.append(state)
        rules.append(_completeness_rule(state))
        rules.append(_native_outcome_rule(condition, state, runs))
        rules += _mapping_rules(condition, state, mappings, datasets)
    return states


def _condition_state(
    root: ArtifactsRoot, condition: Mapping[str, Any], runs: Mapping[tuple[str, int], Any]
) -> ConditionState:
    condition_id = condition["condition_id"]
    unit_id, track = condition["unit_id"], condition["track"]
    attempts = sorted(
        (number for (name, number) in runs if name == condition_id), reverse=True
    )
    common = {
        "condition_id": condition_id,
        "unit_id": unit_id,
        "language": condition["language"],
        "track": track,
        "tool": condition["tool"],
        "window": condition["window"],
    }
    for attempt in attempts:
        row = runs[(condition_id, attempt)]
        if row["result_status"] == "completed":
            return ConditionState(
                **common, status="valid", reason="completed", attempt_number=attempt,
                result_status="completed", duration_seconds=row["execution_duration_seconds"],
                evidence_path=row["result_path"],
            )
    if attempts:
        row = runs[(condition_id, attempts[0])]
        return ConditionState(
            **common, status="invalid", reason=row["result_status"], attempt_number=attempts[0],
            result_status=row["result_status"], duration_seconds=row["execution_duration_seconds"],
            evidence_path=row["result_path"],
        )
    folder = root.condition_attempt(condition_id, 1)
    preserved = folder / RESULT_RECORD
    return ConditionState(
        **common, status="blocked", reason=NOT_EXECUTED,
        evidence_path=root.relative(preserved) if preserved.is_file() else None,
    )


def _completeness_rule(state: ConditionState) -> Rule:
    message = {
        "valid": "a completed result is preserved",
        "invalid": f"the last attempt ended as {state.result_status}",
        "blocked": "the condition has no run",
    }[state.status]
    return Rule(
        "condition-completeness", "condition", "pilot-runs.csv", state.status, message,
        observed_value=state.result_status or "absent", expected_value="completed",
        condition_id=state.condition_id, attempt_number=state.attempt_number,
        unit_id=state.unit_id, language=state.language, track=state.track, window=state.window,
        evidence_path=state.evidence_path,
    )


def _native_outcome_rule(
    condition: Mapping[str, Any], state: ConditionState, runs: Mapping[tuple[str, int], Any]
) -> Rule:
    """The preserved exit code must be one the condition declared (plan, Section 4.2.2)."""
    common = {
        "condition_id": state.condition_id, "attempt_number": state.attempt_number,
        "unit_id": state.unit_id, "language": state.language, "track": state.track,
        "window": state.window, "evidence_path": state.evidence_path,
    }
    if state.attempt_number is None:
        return Rule(
            "native-outcome", "condition", "pilot-runs.csv", "blocked",
            "there is no native result to read", **common,
        )
    expected = condition["command"]["expected_exit_codes"]
    observed = runs[(state.condition_id, state.attempt_number)]["native_exit_code"]
    valid = observed in expected
    return Rule(
        "native-outcome", "condition", "pilot-runs.csv", "valid" if valid else "invalid",
        f"the native process ended with {observed}"
        + ("" if valid else f", outside the expected {expected}"),
        observed_value=str(observed), expected_value=",".join(str(code) for code in expected),
        **common,
    )


def _mapping_rules(
    condition: Mapping[str, Any],
    state: ConditionState,
    mappings: Sequence[Mapping[str, Any]] | None,
    datasets: Mapping[str, Sequence[Mapping[str, Any]] | None],
) -> list[Rule]:
    """Every file of the window is mapped, and the condition uses the registered filter."""
    common = {
        "condition_id": state.condition_id, "unit_id": state.unit_id, "language": state.language,
        "track": state.track, "window": state.window,
    }
    if mappings is None:
        return [
            Rule(rule, "condition", "tool-scope-mappings.csv", "blocked", NOT_PRODUCED, **common)
            for rule in ("mapping-completeness", "filter-use")
        ]
    rows = [row for row in mappings if row["condition_id"] == state.condition_id]
    scopes = datasets.get("temporal-scopes.csv")
    window_files = {
        row["source_path"] for row in scopes or []
        if row["unit_id"] == state.unit_id and row["window"] == state.window
    }
    mapped = {row["source_path"] for row in rows}
    missing = sorted(window_files - mapped)
    extra = sorted(mapped - window_files) if scopes is not None else []
    if scopes is None:
        completeness = Rule(
            "mapping-completeness", "condition", "tool-scope-mappings.csv", "blocked",
            "the scopes of the window are not available", **common,
        )
    elif not rows:
        # A track that has not been mapped yet is a missing input, not a contradiction: absent
        # is not zero, so the rule waits for the mapping of that condition.
        completeness = Rule(
            "mapping-completeness", "condition", "tool-scope-mappings.csv", "blocked",
            "the condition has no mapping row", **common,
        )
    else:
        valid = not missing and not extra
        completeness = Rule(
            "mapping-completeness", "condition", "tool-scope-mappings.csv",
            "valid" if valid else "invalid",
            f"{len(mapped)} files of the window are mapped" if valid
            else f"missing {missing[:3]}, outside the window {extra[:3]}",
            observed_value=str(len(mapped)), expected_value=str(len(window_files)), **common,
        )
    declared = condition.get("filter_config_path")
    used = {row["filter_config_path"] for row in rows if row["filter_config_path"] is not None}
    if not rows:
        filter_use = Rule(
            "filter-use", "condition", "tool-scope-mappings.csv", "blocked",
            "the condition has no mapping row", **common,
        )
    else:
        valid = used <= {declared}
        filter_use = Rule(
            "filter-use", "condition", "tool-scope-mappings.csv",
            "valid" if valid else "invalid",
            "the mapping uses the filter registered in the condition" if valid
            else f"the mapping points to {sorted(used)}",
            observed_value=", ".join(sorted(used)) or None, expected_value=declared,
            evidence_path=declared, **common,
        )
    return [completeness, filter_use]


def _check_track_rules(
    datasets: Mapping[str, Sequence[Mapping[str, Any]] | None], rules: list[Rule]
) -> None:
    """Rules that read a track dataset; the cross-checks need a (full, window) pair."""
    for name, names in TRACK_DATASET_RULES.items():
        rows = datasets.get(name)
        for rule in names:
            if rows is None:
                rules.append(Rule(rule, "dataset", name, "blocked", NOT_PRODUCED))
            elif rule == "coverage-counts":
                rules.append(_coverage_counts_rule(name, rows))
            else:
                rules.append(Rule(
                    rule, "dataset", name, "blocked",
                    "the rule is applied by the task of its track",
                ))
    for name, rule in CROSS_CHECKS.items():
        rows = datasets.get(name)
        windows = {row["window"] for row in rows or []}
        if rows is None or "full" not in windows or not windows - {"full"}:
            rules.append(Rule(
                rule, "dataset", name, "blocked",
                "no pair of a full result and a restricted result is available",
            ))
        else:
            rules.append(Rule(
                rule, "dataset", name, "blocked",
                "the cross-check is applied by the task of the final report",
            ))


def _coverage_counts_rule(name: str, rows: Sequence[Mapping[str, Any]]) -> Rule:
    """Recompute the percentages from the counters (plan, Section 8, step 3)."""
    wrong = []
    for row in rows:
        eligible, covered = row["eligible_lines"], row["covered_lines"]
        expected = None if eligible == 0 else divide(covered, eligible)
        if row["line_coverage"] != expected:
            wrong.append(f"{row['condition_id']} {row['source_path']}")
    status = "valid" if not wrong else "invalid"
    message = (
        f"{len(rows)} rows recompute to their percentage"
        if not wrong
        else f"{len(wrong)} rows disagree with their counters: {wrong[:3]}"
    )
    return Rule(
        "coverage-counts", "dataset", name, status, message,
        observed_value=str(len(wrong)), expected_value="0", evidence_path=name,
    )


def _read_tracks(
    manifest: Mapping[str, Any] | None,
    conditions: Sequence[ConditionState],
    rules: list[Rule],
) -> list[TrackState]:
    """The six mandatory combinations, which appear even without a selected unit."""
    tracks = []
    for language, track in LANGUAGE_TRACKS:
        of_track = [
            state for state in conditions
            if state.language == language and state.track == track
        ]
        unit_id = of_track[0].unit_id if of_track else _unit_of(manifest, language, track)
        tool = of_track[0].tool if of_track else None
        valid = sum(1 for state in of_track if state.status == "valid")
        if not of_track:
            status, reason = "blocked", NOT_EXECUTED
        elif any(state.status == "invalid" for state in of_track):
            status, reason = "invalid", "a condition of the track is invalid"
        elif valid == len(WINDOWS):
            status, reason = "validated", "the five windows are valid"
        else:
            status, reason = "blocked", NOT_EXECUTED
        tracks.append(TrackState(language, track, status, reason, unit_id, tool, valid))
        rules.append(Rule(
            "track-status", "track", SUMMARY_FILE, "valid" if status == "validated" else status,
            f"{language} {track}: {reason}",
            observed_value=status, expected_value="validated",
            unit_id=unit_id, language=language, track=track,
        ))
    return tracks


def _unit_of(manifest: Mapping[str, Any] | None, language: str, track: str) -> str | None:
    if manifest is None:
        return None
    for unit in manifest.get("units", []):
        if unit["language"] == language and track in TRACKS_BY_ROLE[unit["role"]]:
            return unit["unit_id"]
    return None


def _technical_readiness(
    rules: list[Rule], conditions: Sequence[ConditionState], tracks: Sequence[TrackState]
) -> bool:
    """Every rule passed: each condition and each track already has a rule of its own."""
    broken = [rule for rule in rules if rule.status in ("invalid", "blocked")]
    ready = not broken
    expected = len(WINDOWS) * len(LANGUAGE_TRACKS)
    message = (
        "every rule, condition and track is valid"
        if ready
        else f"{len(broken)} rules are not valid and "
        f"{sum(1 for s in conditions if s.status == 'valid')} of {expected} conditions are valid"
    )
    rules.append(Rule(
        "technical-readiness", "pilot", SUMMARY_FILE, "valid" if ready else "blocked", message,
        observed_value=str(ready).lower(), expected_value="true",
    ))
    return ready


def _human_confirmation(root: ArtifactsRoot, rules: list[Rule], technical: bool) -> bool:
    """The go decision of Section 4.2.3, which a command never writes by itself."""
    decisions = []
    if root.file(HUMAN_RECORD).is_file():
        try:
            decisions = root.read_json(HUMAN_RECORD, "decisions")
        except InvalidDocumentError as error:
            rules.append(Rule(
                "human-confirmation", "pilot", HUMAN_RECORD, "invalid",
                f"the decisions record is not valid: {error.problems[0].reason}"[:300],
                observed_value="invalid", expected_value="approve", evidence_path=HUMAN_RECORD,
            ))
            return False
    approvals = [
        decision for decision in decisions if decision["decision_id"].startswith(GO_DECISION_KIND)
    ]
    approved = [decision for decision in approvals if decision["decision"] == "approve"]
    if approved:
        status, message, observed = "valid", "a person approved the go decision", "approve"
    elif approvals:
        status, message, observed = "invalid", "the go decision was rejected", "reject"
    else:
        status = "blocked"
        message = "no human confirmation is recorded"
        observed = "absent"
    rules.append(Rule(
        "human-confirmation", "pilot", HUMAN_RECORD, status, message,
        observed_value=observed, expected_value="approve",
        evidence_path=HUMAN_RECORD if decisions else None,
    ))
    return bool(approved)


def decide(
    stage: str | None, technical: bool, confirmed: bool, rules: Sequence[Rule]
) -> tuple[str, str]:
    """The decision is `go` only with technical readiness and a human confirmation."""
    if stage is None:
        return "no-go", "manifest-missing"
    if not technical:
        first = next(
            (rule for rule in rules if rule.status == "invalid"),
            next((rule for rule in rules if rule.status == "blocked"), None),
        )
        return "no-go", f"{first.rule}-{first.status}" if first else "technical-readiness-blocked"
    if not confirmed:
        rejected = any(
            rule.rule == "human-confirmation" and rule.status == "invalid" for rule in rules
        )
        return "no-go", "human-confirmation-rejected" if rejected else "human-confirmation-pending"
    return "go", "every rule, condition and track is valid and a person confirmed"


def _paths_of(value: Any, key: str = "") -> Iterable[str]:
    """Every artifact path a manifest names, by the convention of its field names."""
    if isinstance(value, str):
        if key.endswith(("_path", "_paths")) or key == "project_profiles":
            yield value
    elif isinstance(value, Mapping):
        for name, item in value.items():
            yield from _paths_of(item, name)
    elif isinstance(value, Sequence):
        for item in value:
            yield from _paths_of(item, key)
