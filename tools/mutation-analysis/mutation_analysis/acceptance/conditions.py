"""acceptance: conditions."""

from __future__ import annotations

import json
import math
import shlex
from pathlib import Path
from typing import Mapping, Sequence
from mutation_analysis.configuration.config import ProjectConfig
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
from mutation_analysis.results.models import INSTABILITY_REASON
from mutation_analysis.results.normalization import normalize_cosmic, normalize_pit
from mutation_analysis.results.records import ordered_mutants
from mutation_analysis.results.statistics import summarize_mutants
from mutation_analysis.history.models import WINDOWS
from mutation_analysis.evidence.run_receipts import (
    native_duration as _duration,
    read_run_evidence as _read,
    require_native_receipt as _receipt,
)
from mutation_analysis.execution.contracts import FLOW_CONTRACT
from mutation_analysis.acceptance.models import CorpusBlockedError


# Native receipt sums may differ by floating-point grouping; never scale the tolerance.
_TIMING_ABSOLUTE_TOLERANCE_SECONDS = 1e-6


def audit_condition(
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
            **({"collection_decision": lock["collection_decision"]} if "collection_decision" in lock else {}),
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
