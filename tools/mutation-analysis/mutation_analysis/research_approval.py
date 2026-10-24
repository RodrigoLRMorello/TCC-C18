"""Read responsible research approval without granting it from native checks."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Mapping

from mutation_analysis.configuration.config import (
    ProjectConfig,
    unique_config_object as _unique_object,
)
from mutation_analysis.evidence.paths import contained_path


class ResearchApprovalError(ValueError):
    """Responsible approval is absent, stale or inconsistent with its evidence."""


def read_research_approval(
    config: ProjectConfig, root: Path, lock: Mapping[str, object],
) -> dict[str, object]:
    """Require explicit approval bound to individually linked and native evidence.

    Callers must additionally audit native prerequisites. A digest binds the
    responsible decision to exact bytes; it does not establish research validity.
    """
    if config.screening_reference is None or config.research_approval is None:
        raise ResearchApprovalError("screening_reference and research_approval are required for research acceptance")
    try:
        data = json.loads(config.research_approval.read_text(encoding="utf-8"),
                          object_pairs_hook=_unique_object)
        screening = config.screening_reference.read_bytes()
        native = contained_path(root, "qualification/decision.json").read_bytes()
        native_decision = json.loads(native, object_pairs_hook=_unique_object)
        if not isinstance(native_decision, dict):
            raise ValueError("native decision must be a JSON object")
    except (OSError, UnicodeError, ValueError) as error:
        raise ResearchApprovalError(f"cannot read research approval/evidence: {error}") from error
    profile = {"tool": config.profile.tool, "version": config.profile.version,
               "operators": list(config.profile.operators)}
    optimized = native_decision.get("flow_contract") == "mutation-flow-v2"
    expected = {
        "schema_version": 2 if optimized else 1, "evidence_kind": "real-project",
        "project_id": config.project_id, "anchor_sha": config.anchor_sha,
        "config": lock["config"],
        "image_digest": lock["image_digest"], "profile": profile,
        "baseline_argv": list(config.baseline_argv),
        "production_roots": list(config.production_roots),
        "excluded_paths": list(config.excluded_paths),
        "screening_reference": str(config.screening_reference),
        "screening_sha256": hashlib.sha256(screening).hexdigest(),
        "native_decision_sha256": hashlib.sha256(native).hexdigest(),
    }
    if optimized:
        expected.update(purpose="collection", mutation_argv=list(config.mutation_argv), workers=config.workers)
    fields = set(expected) | {"decision", "responsible", "decided_at", "screening_record"}
    if not isinstance(data, dict) or set(data) != fields:
        raise ResearchApprovalError("research approval: missing or unknown fields")
    if type(data["schema_version"]) is not int:
        raise ResearchApprovalError("research approval: schema_version must be an integer")
    for key, value in expected.items():
        if data[key] != value:
            raise ResearchApprovalError(f"research approval: {key} differs from frozen evidence")
    if data["decision"] != "approved":
        raise ResearchApprovalError("research approval: responsible decision is not approved")
    for field in ("responsible", "decided_at", "screening_record"):
        value = data[field]
        if (not isinstance(value, str) or not value.strip()
                or any(ord(char) < 32 for char in value)):
            raise ResearchApprovalError(f"research approval: {field} must be nonempty text")
    try:
        decided_at = datetime.fromisoformat(data["decided_at"].replace("Z", "+00:00"))
        if decided_at.utcoffset() is None:
            raise ValueError("timezone required")
        records = screening.decode("utf-8-sig").splitlines()
    except (ValueError, UnicodeError) as error:
        raise ResearchApprovalError(f"research approval: invalid date or screening text: {error}") from error
    if records.count(data["screening_record"]) != 1:
        raise ResearchApprovalError("research approval: screening_record must identify exactly one existing line")
    return data
