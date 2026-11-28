"""execution: qualification audit."""

from __future__ import annotations

import json
import shlex
from collections.abc import Mapping, Sequence
from pathlib import Path
from mutation_analysis.evidence.run_receipts import (
    RunBlockedError,
    read_run_evidence as _read,
    require_native_receipt as _receipt,
)
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.adapters.cosmic_ray.audit import (
    audit_cosmic_sqlite,
    read_cosmic_dump,
)
from mutation_analysis.adapters.cosmic_ray.capabilities import require_supported_profile
from mutation_analysis.adapters.cosmic_ray.timeout_observer import (
    TIMEOUT_CONTRACT,
    observer_digest,
    read_timeout_evidence,
)
from mutation_analysis.adapters.pit.mapping import selected_classes
from mutation_analysis.adapters.pit.audit import audit_pit_execution
from mutation_analysis.adapters.pit.parser import parse_pit_xml
from mutation_analysis.adapters.cosmic_ray.mapping import map_python_sessions
from mutation_analysis.execution.contracts import scope_groups
from mutation_analysis.execution.samples import java_next_fallback, java_sample, java_uncovered_operators, python_sample


def audit_technical(
    config: ProjectConfig, root: Path, lock: Mapping[str, object], scopes: Mapping[str, object],
    mapping: Mapping[str, Sequence[str]], decision: Mapping[str, object],
) -> None:
    """Rebuild the sample and audit preserved native evidence before any collection."""
    if decision.get("mutation_argv") != list(config.mutation_argv) or decision.get("workers") != config.workers:
        raise RunBlockedError("technical configuration differs from frozen configuration")
    paths = tuple(item["source_path"] for item in scopes["production_files"])
    checks = decision.get("native_checks")
    if not isinstance(checks, list) or not checks:
        raise RunBlockedError("technical sample has no preserved native execution")
    if config.language == "python":
        native = root / "qualification/native"
        for stage in ("operators", "capabilities"):
            _receipt(config, native, f"{stage}/receipt.json", lock["image_digest"])
        capabilities = _read(native, "capabilities/native/output/raw/capabilities.json")
        require_supported_profile(capabilities)
        if capabilities["operators"] != (native / "operators/stdout.log").read_text(encoding="utf-8").splitlines():
            raise RunBlockedError("native CLI catalog disagrees with capabilities")
        sample = python_sample(config, root, paths)
        if sample != decision.get("sample") or not sample["selected"]:
            raise RunBlockedError("technical selection differs from complete enumeration")
        expected_checks = {}
        for session in map_python_sessions(paths, paths):
            relative = f"qualification/native/sessions/{session.session_name}"
            directory = root / relative
            for stage in ("operators", "init", "initial-dump"):
                _receipt(config, directory, f"{stage}/receipt.json", lock["image_digest"])
            audit_cosmic_sqlite(directory / "initial-dump/native/output/raw/session.sqlite",
                               directory / "initial-dump/stdout.log", session.source_path, completed=False)
            jobs = [entry["job_id"] for entry in sample["selected"] if entry["source_path"] == session.source_path]
            if not jobs:
                continue
            expected_checks[session.source_path] = relative
            for stage in ("exec", "final-dump"):
                _receipt(config, directory, f"{stage}/receipt.json", lock["image_digest"])
            if json.loads((directory / "selection.json").read_text(encoding="utf-8")) != {"job_ids": jobs}:
                raise RunBlockedError("native sample selection changed")
            initial = read_cosmic_dump(directory / "initial-dump/stdout.log", session.source_path, completed=False)
            final = read_cosmic_dump(directory / "final-dump/stdout.log", session.source_path, completed=True, allow_pending=True)
            audit_cosmic_sqlite(directory / "final-dump/native/output/raw/session.sqlite",
                               directory / "final-dump/stdout.log", session.source_path, completed=True, allow_pending=True)
            if ({job: item[0] for job, item in initial.items()} != {job: item[0] for job, item in final.items()}
                    or {job for job, item in final.items() if item[1] is not None} != set(jobs)):
                raise RunBlockedError("technical sample has missing or unexpected results")
            statuses = read_timeout_evidence(directory / "exec/native/output/raw/test-events.jsonl",
                {job: final[job] for job in jobs}, session.source_path, timeout=config.mutant_timeout_seconds,
                test_command=shlex.join(config.mutation_argv))
            if any(status not in {"killed", "survived", "timeout"} for status in statuses.values()):
                raise RunBlockedError("technical sample has an invalid execution")
        if ({check.get("source_path"): check.get("native_evidence_directory") for check in checks} != expected_checks
                or len(checks) != len(expected_checks)
                or decision.get("timeout_observer_contract") != TIMEOUT_CONTRACT
                or decision.get("timeout_observer_sha256") != observer_digest()):
            raise RunBlockedError("technical sample checks or observer contract disagree")
    else:
        build = _receipt(config, root, "qualification/native/build/receipt.json", lock["image_digest"])
        if build.get("argv") != list(config.build_argv):
            raise RunBlockedError("Java compilation differs from the frozen build command")
        enumerated = {}
        groups = scope_groups(scopes)
        fallbacks = decision.get("sample", {}).get("fallbacks", [])
        if not isinstance(fallbacks, list) or any(
            not isinstance(item, dict) or set(item) != {"operator", "source_path"} for item in fallbacks
        ):
            raise RunBlockedError("PIT fallback selection is malformed")
        expected = {(window, "enumeration") for window in set(groups.values())
                    if scopes["windows"][window]["files"]} | {("sample", "mutation")} | {
                        (f"fallback-{index:04d}", "mutation") for index in range(1, len(fallbacks) + 1)}
        if {(check.get("window"), check.get("stage")) for check in checks} != expected or len(checks) != len(expected):
            raise RunBlockedError("PIT technical checks do not cover distinct filters and sample")
        for check in checks:
            window, stage = check["window"], check["stage"]
            if window == "sample":
                selected = tuple(decision["sample"]["source_paths"])
            elif window.startswith("fallback-"):
                selected = (fallbacks[int(window.removeprefix("fallback-")) - 1]["source_path"],)
            else:
                selected = tuple(item["source_path"] for item in scopes["windows"][window]["files"])
            relative = f"qualification/native/{window}/{stage}"
            if check.get("evidence_directory") != relative:
                raise RunBlockedError("PIT technical evidence path changed")
            directory = root / relative
            request = _read(directory, "request.json")
            if (request.get("workers") != config.workers or request.get("full_mutation_matrix") is not False
                    or request.get("dry_run") is not (stage == "enumeration")):
                raise RunBlockedError("PIT technical request differs from frozen execution configuration")
            _receipt(config, directory, "execution/receipt.json", lock["image_digest"])
            records = parse_pit_xml(directory / "execution/native/output/raw/mutations.xml", mapping, selected,
                                    dry_run=stage == "enumeration")
            audit = audit_pit_execution(config, directory, selected_classes(mapping, selected), records,
                                        dry_run=stage == "enumeration")
            if any(check.get(key) != value for key, value in audit.items()):
                raise RunBlockedError("PIT technical check differs from native evidence")
            enumerated[window] = records
        sample = java_sample(enumerated["full"])
        recorded = dict(decision["sample"])
        recorded.pop("fallbacks", None)
        recorded_uncovered = recorded.pop("uncovered_operators", [])
        if sample != recorded:
            raise RunBlockedError("PIT technical selection differs from full enumeration")
        if {record.native_mutant_key for record in enumerated["full"] if record.source_path in sample["source_paths"]} != {
            record.native_mutant_key for record in enumerated["sample"]}:
            raise RunBlockedError("PIT sample changed native mutation identities")
        observed = list(enumerated["sample"])
        attempted = list(sample["source_paths"])
        for index, fallback in enumerate(fallbacks, 1):
            try:
                choice = java_next_fallback(enumerated["full"], observed, attempted)
            except ValueError as error:
                raise RunBlockedError(str(error)) from error
            if choice != (fallback["operator"], fallback["source_path"]):
                raise RunBlockedError("PIT fallback differs from deterministic selection")
            records = enumerated[f"fallback-{index:04d}"]
            expected_keys = {record.native_mutant_key for record in enumerated["full"]
                             if record.source_path == fallback["source_path"]}
            if expected_keys != {record.native_mutant_key for record in records}:
                raise RunBlockedError("PIT fallback changed native mutation identities")
            attempted.append(fallback["source_path"])
            observed.extend(records)
        try:
            if java_next_fallback(enumerated["full"], observed, attempted) is not None:
                raise RunBlockedError("PIT sample lacks an executed available operator")
        except ValueError as error:
            raise RunBlockedError(str(error)) from error
        if recorded_uncovered != java_uncovered_operators(enumerated["full"], observed):
            raise RunBlockedError("PIT uncovered operators differ from native evidence")
        if len({tuple(check["target_tests"]) for check in checks}) != 1:
            raise RunBlockedError("PIT changed available tests during technical validation")
