"""reporting: report."""

from __future__ import annotations

import re
from pathlib import Path
from mutation_analysis.evidence.artifacts import write_report_projection
from mutation_analysis.execution.baseline import normalized_config
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.acceptance.approval import read_research_approval
from mutation_analysis.results.models import CONSENSUS_POLICY
from mutation_analysis.history.models import WINDOWS
from mutation_analysis.execution.contracts import FLOW_CONTRACT
from mutation_analysis.reporting.comparison import _comparison
from mutation_analysis.reporting.conditions import _condition
from mutation_analysis.reporting.models import ReportBlockedError
from mutation_analysis.reporting.reading import _read
from mutation_analysis.reporting.rendering import _markdown
from mutation_analysis.reporting.summary import _final_summary


def build_report(config: ProjectConfig, output: Path, mode: str) -> dict[str, object]:
    """Read frozen artifacts only; unavailable comparisons never become absence."""
    try:
        return _document(config, output, mode)
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as error:
        raise ReportBlockedError(f"report evidence blocked: {error}") from error


def _document(config: ProjectConfig, output: Path, mode: str) -> dict[str, object]:
    if mode not in {"development", "official"}:
        raise ReportBlockedError("unknown report mode")
    root = contained_path(output, config.project_id)
    lock = _read(root, "project.lock.json")
    expected_profile = {"tool": config.profile.tool, "version": config.profile.version,
                        "operators": list(config.profile.operators), "qualified": False}
    if (lock.get("state") != "baseline-completed" or lock.get("anchor_sha") != config.anchor_sha
            or lock.get("config") != normalized_config(config) or lock.get("profile") != expected_profile
            or lock.get("baseline_argv") != list(config.baseline_argv)
            or not isinstance(lock.get("image_digest"), str)
            or not re.fullmatch(r"sha256:[0-9a-f]{64}", lock["image_digest"])):
        raise ReportBlockedError("project lock differs from supplied config/profile or completed baseline")
    scopes = _read(root, "scopes.json")
    if scopes.get("project_id") != config.project_id or scopes.get("anchor_sha") != config.anchor_sha:
        raise ReportBlockedError("scopes differ from project/anchor")
    decision_path = root / "qualification/decision.json"
    contract = _read(root, "qualification/decision.json").get("flow_contract") if decision_path.is_file() else None
    if contract not in {None, FLOW_CONTRACT}:
        raise ReportBlockedError("unknown qualification flow contract")
    if contract == FLOW_CONTRACT:
        lock = {**lock, "flow_contract": FLOW_CONTRACT}
        if mode == "official":
            read_research_approval(config, root, lock)
    attempts = [_condition(config, root, lock, mode, window) for window in WINDOWS]
    for window, (condition, _) in zip(WINDOWS, attempts):
        paths = [item["source_path"] for item in scopes["windows"][window]["files"]]
        if condition["repetitions"][0]["source_paths"] != paths:
            raise ReportBlockedError(f"condition selection differs from frozen scopes: {window}")
    for condition, records in attempts[1:]:
        condition["comparison"] = _comparison(attempts[0][0], condition, attempts[0][1], records)
    return {
        "project_id": config.project_id, "anchor_sha": config.anchor_sha,
        "language": config.language, "tool": config.profile.tool, "tool_version": config.profile.version,
        "mode": mode, "label": "não oficial" if mode == "development" else "official",
        "equivalent_mutants": None, "source_paths": ["project.lock.json", "scopes.json"],
        "comparison_rule": "Complete conditions use structural identity; unavailable conditions are non-mappable.",
        "conditions": [item[0] for item in attempts],
        **({"acceptance_policy": CONSENSUS_POLICY} if mode == "official" else {}),
        **({"flow_contract": FLOW_CONTRACT, "duration_basis": "condition wall elapsed",
            "independent_conditions": sorted({item[0]["canonical_window"] for item in attempts}),
            "acceptance": "requires separate native corpus audit"}
           if lock.get("flow_contract") == FLOW_CONTRACT else {}),
    }


def generate_report(config: ProjectConfig, output: Path, mode: str) -> Path:
    """Publish replaceable JSON/Markdown after all requested-mode validation succeeds."""
    document = build_report(config, output, mode)
    markdown = _markdown(document)
    root = contained_path(output, config.project_id)
    path = write_report_projection(root, "report.json", document)
    write_report_projection(root, "report.md", markdown)
    if mode == "official":
        write_report_projection(root, "summary.json", _final_summary(config, document))
    return path
