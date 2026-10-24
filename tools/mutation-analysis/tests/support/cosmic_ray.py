"""Synthetic constructors only; these fixtures never establish qualification."""

from __future__ import annotations

from mutation_analysis.profiles import load_profile
from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT


SOURCE = "production/selected.py"

def dump_record(job="job-1", *, completed=False):
    return [{"job_id": job, "mutations": [{
        "module_path": SOURCE, "operator_name": load_profile("python").operators[0],
        "operator_args": {}, "occurrence": 0, "start_pos": [7, 11], "end_pos": [7, 12],
        "definition_name": "less",
    }]}, {"worker_outcome": "normal", "test_outcome": "killed", "output": "", "diff": "native diff"}
        if completed else None]
