"""execution: samples."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.adapters.cosmic_ray.audit import read_cosmic_dump
from mutation_analysis.adapters.pit.models import PitMutation
from mutation_analysis.configuration.profiles import load_profile
from mutation_analysis.adapters.cosmic_ray.mapping import map_python_sessions


def python_sample(config: ProjectConfig, root: Path, paths: tuple[str, ...]) -> dict[str, object]:
    """Select one structural opportunity per available operator, independent of UUIDs."""
    opportunities = {operator: [] for operator in config.profile.operators}
    counts = {}
    for session in map_python_sessions(paths, paths):
        directory = root / f"qualification/native/sessions/{session.session_name}"
        jobs = read_cosmic_dump(directory / "initial-dump/stdout.log", session.source_path, completed=False)
        counts[session.source_path] = len(jobs)
        for job, (mutation, _) in jobs.items():
            opportunities[mutation["operator_name"]].append({
                "source_path": session.source_path, "session_name": session.session_name,
                "job_id": job, "mutation": mutation,
            })
    selected = []
    for operator, entries in opportunities.items():
        entries.sort(key=lambda entry: (entry["source_path"], json.dumps(entry["mutation"], sort_keys=True)))
        if entries:
            selected.append(entries[0])
    return {"strategy": "first-structural-opportunity-per-available-operator",
            "enumerated_counts": counts, "opportunity_counts": {key: len(value) for key, value in opportunities.items()},
            "selected": selected, "absent_operators": [key for key, value in opportunities.items() if not value]}


def java_sample(records: Sequence[PitMutation]) -> dict[str, object]:
    """PIT filters classes: select source files covering all available operators."""
    native_operators = load_profile("java").native_operators
    selected = {}
    for record in records:
        selected.setdefault(record.operator_native, record.source_path)
    return {"strategy": "first-source-per-available-operator",
            "source_paths": sorted(set(selected.values())), "operator_sources": selected,
            "opportunity_counts": {operator: sum(item.operator_native == operator for item in records)
                                   for operator in sorted(native_operators)},
            "absent_operators": sorted(set(native_operators) - selected.keys())}


def java_next_fallback(
    enumerated: Sequence[PitMutation], observed: Sequence[PitMutation], attempted: Sequence[str],
) -> tuple[str, str] | None:
    """Choose a deterministic untried source for the first unexecuted available operator."""
    operators = sorted({record.operator_native for record in enumerated})
    executed = {record.operator_native for record in observed
                if record.number_of_tests_run > 0 and record.native_status in {"KILLED", "SURVIVED", "TIMED_OUT"}}
    for operator in operators:
        if operator in executed:
            continue
        counts: dict[str, int] = {}
        for record in enumerated:
            if record.operator_native == operator and record.source_path not in attempted:
                counts[record.source_path] = counts.get(record.source_path, 0) + 1
        if not counts:
            if operator in java_uncovered_operators(enumerated, observed):
                continue
            raise ValueError(f"technical sample has an unexecuted operator: {operator}")
        source = min(counts, key=lambda path: (-counts[path], path))
        return operator, source
    return None


def java_uncovered_operators(
    enumerated: Sequence[PitMutation], observed: Sequence[PitMutation],
) -> list[str]:
    """Identify operators whose every enumerated mutant was observed without coverage."""
    uncovered = []
    for operator in sorted({record.operator_native for record in enumerated}):
        expected = {record.native_mutant_key for record in enumerated if record.operator_native == operator}
        actual = [record for record in observed if record.operator_native == operator]
        if (len(actual) == len(expected)
                and {record.native_mutant_key for record in actual} == expected
                and all(record.native_status == "NO_COVERAGE" and record.number_of_tests_run == 0
                        for record in actual)):
            uncovered.append(operator)
    return uncovered
