"""Consolidate responsible-supplied candidates without selecting repositories."""

from __future__ import annotations

import json
import math
import shlex
from pathlib import Path
from typing import Mapping, Sequence

from mutation_analysis.evidence.artifacts import write_json_once
from mutation_analysis.configuration.config import (
    ConfigValidationError,
    ProjectConfig,
    load_config,
)
from mutation_analysis.adapters.cosmic_ray.audit import (
    audit_cosmic_dumps,
    audit_cosmic_sqlite,
    read_cosmic_dump,
)
from mutation_analysis.adapters.cosmic_ray.timeout_observer import read_timeout_evidence
from mutation_analysis.adapters.pit.mapping import selected_classes
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.adapters.pit.audit import audit_pit_execution
from mutation_analysis.adapters.pit.parser import parse_pit_xml
from mutation_analysis.adapters.cosmic_ray.mapping import map_python_sessions
from mutation_analysis.research_approval import read_research_approval
from mutation_analysis.results import (
    INSTABILITY_REASON,
    normalize_cosmic,
    normalize_pit,
    ordered_mutants,
    summarize_mutants,
)
from mutation_analysis.history.models import WINDOWS
from mutation_analysis.execution.prerequisites import require_run_prerequisites
from mutation_analysis.evidence.run_receipts import (
    native_duration as _duration,
    read_run_evidence as _read,
    require_native_receipt as _receipt,
)
from mutation_analysis.execution.contracts import (
    FLOW_CONTRACT,
    resolve_window,
    scope_groups,
)
from mutation_analysis.resources import checkout_root


class CorpusBlockedError(ValueError):
    """A candidate list or the evidence required for corpus acceptance is missing."""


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
# Native receipt sums may differ by floating-point grouping; never scale the tolerance.
_TIMING_ABSOLUTE_TOLERANCE_SECONDS = 1e-6


def load_project_list(path: Path) -> tuple[Path, ...]:
    """Read only a JSON list of paths; resolve relative entries beside the list."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise CorpusBlockedError(f"configs: cannot read UTF-8 project list: {error}") from error
    if not isinstance(data, list) or not data:
        raise CorpusBlockedError("configs: responsible-supplied project paths are required")
    result = []
    for index, value in enumerate(data):
        if not isinstance(value, str) or not value.strip() or any(ord(char) < 32 for char in value):
            raise CorpusBlockedError(f"configs[{index}]: expected a nonempty local config path")
        candidate = (path.resolve().parent / value).resolve()
        if candidate in result:
            raise CorpusBlockedError(f"configs[{index}]: duplicate config path: {candidate}")
        result.append(candidate)
    return tuple(result)


def corpus_document(
    configs_path: Path, candidates: Sequence[Mapping[str, object]], *,
    list_blocker: str | None = None,
) -> dict[str, object]:
    """Keep input order and report the Java/Python prerequisites independently."""
    languages = {}
    for language in ("java", "python"):
        matching = [item for item in candidates if item.get("language") == language]
        accepted = [item["project_id"] for item in matching if item.get("decision") == "accepted"]
        collectable = [item["project_id"] for item in matching
                       if item.get("decision") in {"accepted", "ready-for-collection"}]
        languages[language] = {
            "state": "ready" if collectable else "blocked",
            "accepted_project_ids": accepted,
            "collection_ready_project_ids": collectable,
            "blockers": [] if collectable else ([list_blocker] if list_blocker else [
                {"config_path": item["config_path"], "reasons": item["reasons"]}
                for item in matching
            ] or [f"No responsible-supplied {language} candidate."]),
        }
    ready = all(item["state"] == "ready" for item in languages.values())
    return {
        "configs_path": str(configs_path.resolve()),
        "state": "ready" if ready else "blocked",
        "official_batch_ready": ready,
        "list_blocker": list_blocker,
        "candidates": [dict(item) for item in candidates],
        "languages": languages,
        "limitations": [
            "Screening counts do not prove a clean original suite.",
            _SCREENING_BLOCKER,
            "Native fixtures and local tests do not qualify research profiles or candidates.",
            "Corpus consolidation does not execute tools or authorize official collection.",
        ],
    }


def audit_development(
    config: ProjectConfig, output: Path, lock: Mapping[str, object],
    scopes: Mapping[str, object], mapping: Mapping[str, Sequence[str]],
    *, mode: str = "development", repetition: int = 1, windows: Sequence[str] = WINDOWS,
) -> tuple[str, ...]:
    """Reconcile preserved attempts with native evidence; never launch a project."""
    root = contained_path(output, config.project_id)
    evidence = []
    eligible = tuple(item["source_path"] for item in scopes["production_files"])
    optimized = lock.get("flow_contract") == FLOW_CONTRACT
    for window in windows:
        prefix = f"runs/{window}/{mode}/rep-{repetition}"
        paths = tuple(item["source_path"] for item in scopes["windows"][window]["files"])
        expected_input = {
            "project_id": config.project_id, "anchor_sha": config.anchor_sha,
            "window": window, "mode": mode, "repetition": repetition,
            "source_paths": list(paths), "config": lock["config"],
            "image_digest": lock["image_digest"], "profile": lock["profile"],
            "baseline_argv": lock["baseline_argv"],
            "qualification_decision_path": "qualification/decision.json",
            **({"flow_contract": FLOW_CONTRACT, "mutation_argv": list(config.mutation_argv)} if optimized else {}),
            **({"research_approval": lock["research_approval"]} if "research_approval" in lock else {}),
        }
        if _read(root, f"{prefix}/input.json") != expected_input:
            raise CorpusBlockedError(f"development input differs from frozen condition: {window}")
        result = _read(root, f"{prefix}/result.json")
        expected_result = {
            "project_id": config.project_id, "anchor_sha": config.anchor_sha,
            "window": window, "mode": mode, "repetition": repetition,
            "state": "complete" if paths else "empty-scope", "reason": None,
            "tool_version": config.profile.version, "status_limitations": [],
            "official_comparable": bool(mode == "official" and paths), "input_path": f"{prefix}/input.json",
            "mutants_path": f"{prefix}/mutants.jsonl",
            "native_evidence_directory": f"{prefix}/native" if paths else None,
        }
        if (mode == "official" and result.get("state") == "unstable"
                and result.get("reason") == INSTABILITY_REASON):
            expected_result.update(state="unstable", reason=INSTABILITY_REASON,
                                   official_comparable=False)
        if any(result.get(key) != value for key, value in expected_result.items()):
            raise CorpusBlockedError(f"development result is incomplete or inconsistent: {window}")
        if type(result.get("repetition")) is not int:
            raise CorpusBlockedError(f"invalid development repetition: {window}")
        if paths:
            _duration(result.get("duration_seconds"))
        mutants_path = contained_path(root, f"{prefix}/mutants.jsonl")
        try:
            records = ordered_mutants([
                json.loads(line) for line in mutants_path.read_text(encoding="utf-8").splitlines()
            ])
        except (ValueError, TypeError, AttributeError) as error:
            raise CorpusBlockedError(f"invalid normalized development mutants: {window}: {error}") from error
        native_records = []
        duration = None if not paths else 0.0
        context = dict(project_id=config.project_id, anchor_sha=config.anchor_sha,
                       window=window, repetition=repetition)
        if paths and config.language == "java":
            native = contained_path(root, f"{prefix}/native/pit")
            relative = f"{prefix}/native/pit/execution/native/output/raw/mutations.xml"
            xml = contained_path(root, relative)
            parsed = parse_pit_xml(xml, mapping, paths)
            if optimized:
                request = _read(native, "request.json")
                if (request.get("workers") != config.workers or request.get("full_mutation_matrix") is not False
                        or request.get("dry_run") is not False):
                    raise CorpusBlockedError("PIT request differs from frozen collection policy")
            audit = audit_pit_execution(config, native, selected_classes(mapping, paths), parsed, dry_run=False)
            decision = _read(root, "qualification/decision.json")
            full = next(check for check in decision["native_checks"]
                        if check["stage"] == "mutation")
            if audit["target_tests"] != full["target_tests"]:
                raise CorpusBlockedError("development PIT suite differs from qualification")
            duration = _duration(_receipt(config, native, "execution/receipt.json",
                                          lock["image_digest"])["duration_seconds"])
            native_records.extend(normalize_pit(xml, mapping, paths, **context, evidence_path=relative))
        elif paths:
            for session in map_python_sessions(paths, eligible):
                relative = f"{prefix}/native/cosmic/{session.session_name}"
                native = contained_path(root, relative)
                dump = contained_path(native, "final-dump/stdout.log")
                events_relative = "exec/native/output/raw/test-events.jsonl"
                events = contained_path(native, events_relative)
                for stage in ("operators", "init", "initial-dump", "exec", "final-dump"):
                    receipt = _receipt(config, native, f"{stage}/receipt.json", lock["image_digest"])
                    if stage in {"init", "exec"}:
                        duration += _duration(receipt["duration_seconds"])
                audit_cosmic_dumps(contained_path(native, "initial-dump/stdout.log"), dump, session.source_path)
                audit_cosmic_sqlite(contained_path(native, "final-dump/native/output/raw/session.sqlite"),
                                    dump, session.source_path, completed=True)
                read_timeout_evidence(events, read_cosmic_dump(dump, session.source_path, completed=True),
                                      session.source_path, timeout=config.mutant_timeout_seconds,
                                      test_command=shlex.join(config.mutation_argv if optimized else config.baseline_argv))
                native_records.extend(normalize_cosmic(
                    dump, session.source_path, **context, evidence_path=f"{relative}/final-dump/stdout.log",
                    timeout_evidence=events, timeout_evidence_path=f"{relative}/{events_relative}",
                ))
        if records != ordered_mutants(native_records):
            raise CorpusBlockedError(f"development mutants differ from native evidence: {window}")
        if optimized and paths:
            timing = _read(root, f"{prefix}/timing.json")
            elapsed = _duration(timing.get("wall_seconds"))
            if (timing.get("contract") != "condition-wall-v1" or timing.get("workers") != config.workers
                    or not math.isclose(_duration(timing.get("native_sum_seconds")), duration,
                                        rel_tol=0.0, abs_tol=_TIMING_ABSOLUTE_TOLERANCE_SECONDS)
                    or not math.isclose(_duration(result.get("auxiliary_durations_seconds", {}).get("native_sum")),
                                        duration, rel_tol=0.0, abs_tol=_TIMING_ABSOLUTE_TOLERANCE_SECONDS)
                    or result.get("auxiliary_durations_seconds", {}).get("wall") != elapsed):
                raise CorpusBlockedError("wall timing differs from preserved native effort")
            duration = elapsed
        if result.get("duration_seconds") != duration:
            raise CorpusBlockedError(f"development duration differs from native receipts: {window}")
        summary = summarize_mutants(records, state=expected_result["state"])
        counts = result.get("counts")
        if (not isinstance(counts, dict) or any(type(count) is not int for count in counts.values())
                or type(result.get("raw_score")) is bool
                or any(result.get(key) != value for key, value in summary.items())):
            raise CorpusBlockedError(f"development counts/score differ from native evidence: {window}")
        evidence.extend((f"{prefix}/input.json", f"{prefix}/result.json", f"{prefix}/mutants.jsonl"))
    return tuple(evidence)


def audit_candidate(config: ProjectConfig, output: Path) -> dict[str, object]:
    """Read canonical M06/M08/M10/M12 evidence without granting qualification."""
    result = {"native_checks_complete": False, "development_complete": False,
              "profile_qualified": False, "reasons": [], "development_paths": []}
    if config.screening_reference is None or config.research_approval is None:
        result["reasons"].append("Research profile is not qualified; native checks and fixtures do not qualify it.")
    try:
        lock, scopes, mapping = require_run_prerequisites(config, output, "development")
        result["native_checks_complete"] = True
        if lock.get("flow_contract") == FLOW_CONTRACT:
            root = contained_path(output, config.project_id)
            # Technical evidence was just audited; only the collection authorization remains.
            lock = {**lock, "research_approval": read_research_approval(config, root, lock)}
            result.update(collection_ready=True, collection_complete=False,
                          collection_started=any(root.glob("runs/*/official")),
                          research_approval=lock["research_approval"], flow_contract=FLOW_CONTRACT)
            if not result["collection_started"]:
                return result
            groups = scope_groups(scopes)
            for window in WINDOWS:
                resolve_window(root, scopes, window, "official")
            evidence = []
            for window in dict.fromkeys(groups.values()):
                count = 3 if scopes["windows"][window]["files"] else 1
                for repetition in range(1, count + 1):
                    evidence.extend(audit_development(config, output, lock, scopes, mapping,
                        mode="official", repetition=repetition, windows=(window,)))
            from mutation_analysis.report import build_report
            report = build_report(config, output, "official")
            result.update(collection_complete=True, profile_qualified=True, official_paths=evidence,
                          acceptance_policy=report.get("acceptance_policy"))
            return result
        result["development_paths"] = list(audit_development(config, output, lock, scopes, mapping))
        result["development_complete"] = True
        if config.screening_reference is not None and config.research_approval is not None:
            approval = read_research_approval(config, contained_path(output, config.project_id), lock)
            result["research_approval"] = approval
            result["profile_qualified"] = True
    except (ValueError, OSError, KeyError, TypeError, StopIteration) as error:
        # One candidate's unavailable evidence must not hide the remaining supplied candidates.
        result["reasons"].append(f"Candidate evidence blocked: {error}")
    return result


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
    if config.screening_reference is None or config.research_approval is None:
        candidate["reasons"].insert(0, _SCREENING_BLOCKER)
    optimized = audit.get("flow_contract") == FLOW_CONTRACT
    if audit["profile_qualified"] and (audit["development_complete"] or audit.get("collection_complete")):
        candidate["decision"] = "accepted"
    elif optimized and audit.get("collection_ready") and not audit.get("collection_started"):
        candidate["decision"] = "ready-for-collection"
    if candidate["decision"] in {"accepted", "ready-for-collection"}:
        candidate["screening"] = {
            "individual_link": str(config.screening_reference), "state": "linked",
            "record": audit["research_approval"]["screening_record"],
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


def consolidate_corpus(configs_path: Path, output: Path) -> Path:
    """Publish one immutable decision, including missing-list and language blockers."""
    destination = contained_path(output, "corpus/mutation-corpus.json")
    if destination.exists():
        raise CorpusBlockedError(f"corpus evidence already exists; use a fresh output: {destination}")
    candidates = []
    list_blocker = None
    try:
        paths = load_project_list(configs_path)
    except CorpusBlockedError as error:
        paths, list_blocker = (), str(error)
    identifiers = {}
    for path in paths:
        candidate = _candidate(path, output)
        identifier = candidate["project_id"]
        if identifier is not None:
            if identifier in identifiers:
                reason = f"Duplicate project_id shares one evidence directory: {identifier}"
                candidate["reasons"].append(reason)
                identifiers[identifier]["reasons"].append(reason)
                candidate["decision"] = "blocked"
                identifiers[identifier]["decision"] = "blocked"
            else:
                identifiers[identifier] = candidate
        candidates.append(candidate)
    document = corpus_document(configs_path, candidates, list_blocker=list_blocker)
    readiness = any(item.get("qualification", {}).get("flow_contract") == FLOW_CONTRACT
                    and not item["qualification"].get("collection_started") for item in candidates)
    relative = "corpus/collection-readiness.json" if readiness else "corpus/mutation-corpus.json"
    path = write_json_once(output, relative, {**document, "phase": "collection-readiness" if readiness else "acceptance"})
    if not document["official_batch_ready"]:
        raise CorpusBlockedError(f"corpus blocked; Java/Python prerequisites and decisions preserved: {path}")
    return path
