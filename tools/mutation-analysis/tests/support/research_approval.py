"""Synthetic constructors only; these fixtures never establish qualification."""

from __future__ import annotations

import hashlib
from support.runner import write_json
from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT


def write_approval(config, root, lock):
    """Create explicit synthetic approval only for isolated contract tests."""
    data = {
        "schema_version": 1, "evidence_kind": "real-project", "decision": "approved",
        "responsible": "Synthetic test reviewer", "decided_at": "2026-10-03T12:00:00-03:00",
        "project_id": config.project_id, "anchor_sha": config.anchor_sha,
        "config": lock["config"],
        "image_digest": lock["image_digest"],
        "profile": {"tool": config.profile.tool, "version": config.profile.version,
                    "operators": list(config.profile.operators)},
        "baseline_argv": list(config.baseline_argv), "production_roots": list(config.production_roots),
        "excluded_paths": list(config.excluded_paths),
        "screening_reference": str(config.screening_reference), "screening_record": "synthetic individual row",
        "screening_sha256": hashlib.sha256(config.screening_reference.read_bytes()).hexdigest(),
        "native_decision_sha256": hashlib.sha256((root / "qualification/decision.json").read_bytes()).hexdigest(),
    }
    write_json(config.research_approval, data)
    return data
