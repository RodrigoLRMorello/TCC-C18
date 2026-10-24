"""Synthetic constructors only; these fixtures never establish qualification."""

from __future__ import annotations

import json
from mutation_analysis.cosmic_timeout import TIMEOUT_CONTRACT, observer_digest
from support.cosmic_ray import SOURCE
from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT


def write_events(path, records, *, source=SOURCE, timeout=10, command="python -m unittest discover -s tests -v"):
    path.parent.mkdir(parents=True, exist_ok=True)
    header = {"contract": TIMEOUT_CONTRACT, "tool_version": "8.7.0", "observer_sha256": observer_digest(),
              "source_path": source, "test_command": command, "timeout_seconds": timeout}
    events = [header]
    for pair in records:
        work, result = pair
        events.append({"job_id": work["job_id"], "mutation": work["mutations"][0],
                       "worker_outcome": result["worker_outcome"], "test_outcome": result["test_outcome"],
                       "timed_out": False, "return_code": 0 if result["test_outcome"] == "survived" else 1,
                       "test_calls": 1, "process_count": 1})
    path.write_text("".join(json.dumps(event) + "\n" for event in events), encoding="utf-8")
    return events
