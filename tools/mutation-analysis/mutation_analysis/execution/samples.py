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
