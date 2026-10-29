"""acceptance: candidate."""

from __future__ import annotations

from mutation_analysis.reporting.document import build_report
from pathlib import Path
from mutation_analysis.configuration.config import (
    ConfigValidationError,
    ProjectConfig,
    load_config,
)
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.acceptance.approval import read_research_approval
from mutation_analysis.acceptance.decisions import (
    ACCEPTANCE_PATH, COLLECTION_PATH, automatic, publish_acceptance, read_acceptance, read_collection,
)
from mutation_analysis.history.models import WINDOWS
from mutation_analysis.execution.prerequisites import require_run_prerequisites
from mutation_analysis.execution.contracts import (
    FLOW_CONTRACT,
    resolve_window,
    scope_groups,
)
from mutation_analysis.resources import checkout_root
from mutation_analysis.acceptance.conditions import audit_condition


_SCREENING_FILES = (
    "data/input/candidate-repositories.csv",
    "data/input/candidate-repositories-with-benchmarks.csv",
    "data/intermediate/repository-validation-results.csv",
    "data/processed/repository-test-validation-results.csv",
)


_SCREENING_BLOCKER = (
    "Individual screening linkage requires screening_reference and responsible research_approval. "
    "General screening references never establish acceptance."
)


def audit_candidate(config: ProjectConfig, output: Path) -> dict[str, object]:
    """Read canonical M06/M08/M10/M12 evidence without granting qualification."""
    result = {"native_checks_complete": False, "development_complete": False,
              "profile_qualified": False, "reasons": [], "development_paths": []}
    if not automatic(config) and (config.screening_reference is None or config.research_approval is None):
        result["reasons"].append("Research profile is not qualified; native checks and fixtures do not qualify it.")
    try:
        lock, scopes, mapping = require_run_prerequisites(config, output, "development")
        result["native_checks_complete"] = True
        if lock.get("flow_contract") == FLOW_CONTRACT:
            root = contained_path(output, config.project_id)
            # Technical evidence was just audited; only the collection authorization remains.
            authorization = (read_collection(config, root) if automatic(config)
                             else read_research_approval(config, root, lock))
            authorization_key = "collection_decision" if automatic(config) else "research_approval"
            lock = {**lock, authorization_key: authorization}
            result.update(collection_ready=True, collection_complete=False,
                          collection_started=any(root.glob("runs/*/official")),
                          flow_contract=FLOW_CONTRACT, **{authorization_key: authorization})
            if not result["collection_started"]:
                return result
            groups = scope_groups(scopes)
            for window in WINDOWS:
                resolve_window(root, scopes, window, "official")
            evidence = []
            for window in dict.fromkeys(groups.values()):
                count = 3 if scopes["windows"][window]["files"] else 1
                for repetition in range(1, count + 1):
                    evidence.extend(audit_condition(config, output, lock, scopes, mapping,
                        mode="official", repetition=repetition, windows=(window,)))
            report = build_report(config, output, "official")
            result.update(collection_complete=True, profile_qualified=True, official_paths=evidence,
                          acceptance_policy=report.get("acceptance_policy"))
            return result
        result["development_paths"] = list(audit_condition(config, output, lock, scopes, mapping))
        result["development_complete"] = True
        if config.screening_reference is not None and config.research_approval is not None:
            approval = read_research_approval(config, contained_path(output, config.project_id), lock)
            result["research_approval"] = approval
            result["profile_qualified"] = True
    except (ValueError, OSError, KeyError, TypeError, StopIteration) as error:
        # One candidate's unavailable evidence must not hide the remaining supplied candidates.
        result["reasons"].append(f"Candidate evidence blocked: {error}")
    return result


def finalize_candidate(config: ProjectConfig, output: Path,
                       report: dict[str, object] | None) -> dict[str, object]:
    """One final native audit, with no human approval or score threshold."""
    audit = audit_candidate(config, output)
    reasons = list(audit["reasons"])
    if report is None:
        reasons.append("official report could not be validated")
    if not audit.get("collection_complete") and not reasons:
        reasons.append("official collection is not complete")
    return publish_acceptance(config, contained_path(output, config.project_id), report, reasons)


def _candidate(path: Path, output: Path) -> dict[str, object]:
    candidate = {"config_path": str(path), "project_id": None, "language": None,
                 "decision": "blocked", "reasons": [], "evidence_paths": []}
    if path.is_file():
        candidate["evidence_paths"].append(str(path))
    try:
        config = load_config(path)
    except (ConfigValidationError, ValueError, OSError) as error:
        candidate["reasons"].append(str(error))
        return candidate
    candidate.update({
        "project_id": config.project_id, "language": config.language,
        "anchor_sha": config.anchor_sha, "repository_path": str(config.repository_path),
        "build": {"system": config.build_system, "argv": list(config.build_argv or ()),
                  "dockerfile": str(config.dockerfile), "build_context": str(config.build_context)},
        "original_suite": {"argv": list(config.baseline_argv),
                           "contract": "Complete original suite supplied by responsible operator."},
        "production_roots": list(config.production_roots), "excluded_paths": list(config.excluded_paths),
        "screening": {"individual_link": None, "state": "blocked", "references": []},
    })
    if automatic(config):
        candidate["decision_policy"] = config.decision_policy
    # General references are context only. Never match a candidate by an inferred name/URL.
    repository_root = checkout_root()
    for relative in _SCREENING_FILES:
        if repository_root is None:
            break
        reference = contained_path(repository_root, relative)
        if reference.is_file():
            candidate["screening"]["references"].append(str(reference))
    audit = audit_candidate(config, output)
    candidate["qualification"] = audit
    candidate["history"] = {"complete_first_parent": True if audit["native_checks_complete"] else None,
                            "evidence_path": None}
    candidate["reasons"] = list(audit["reasons"])
    if not automatic(config) and (config.screening_reference is None or config.research_approval is None):
        candidate["reasons"].insert(0, _SCREENING_BLOCKER)
    optimized = audit.get("flow_contract") == FLOW_CONTRACT
    if audit["profile_qualified"] and (audit["development_complete"] or audit.get("collection_complete")):
        candidate["decision"] = "accepted"
        if automatic(config):
            try:
                report = build_report(config, output, "official")
                candidate["acceptance"] = read_acceptance(config, contained_path(output, config.project_id), report)
            except (ValueError, OSError) as error:
                candidate["decision"] = "blocked"
                candidate["reasons"].append(str(error))
    elif optimized and audit.get("collection_ready") and not audit.get("collection_started"):
        candidate["decision"] = "ready-for-collection"
    if candidate["decision"] in {"accepted", "ready-for-collection"}:
        candidate["screening"] = {
            "individual_link": str(config.screening_reference), "state": "linked",
            "record": audit["collection_decision" if automatic(config) else "research_approval"]["screening_record"],
            "references": candidate["screening"]["references"],
        }
    for reference in (config.screening_reference, config.research_approval):
        if reference is not None and reference.is_file():
            candidate["evidence_paths"].append(str(reference))
    try:
        root = contained_path(output, config.project_id)
        for relative in (
            "project.lock.json", "scopes.json", "image-build/receipt.json",
            "baseline/receipt.json", "baseline/verification/receipt.json",
            "qualification/profile.json", "qualification/decision.json",
            COLLECTION_PATH, ACCEPTANCE_PATH,
            *audit["development_paths"],
            *audit.get("official_paths", []),
        ):
            reference = contained_path(root, relative)
            if reference.is_file():
                candidate["evidence_paths"].append(str(reference))
                if relative == "scopes.json":
                    candidate["history"]["evidence_path"] = str(reference)
        for relative in ("qualification/native", "runs"):
            reference = contained_path(root, relative)
            if reference.is_dir():
                candidate["evidence_paths"].append(str(reference))
    except ValueError as error:
        candidate["reasons"].append(str(error))
    return candidate
