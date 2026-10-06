"""Synthetic approval contracts in temporary directories, never qualification."""

from __future__ import annotations

import copy
import hashlib
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from mutation_analysis.baseline import normalized_config
from mutation_analysis.research_approval import ResearchApprovalError, read_research_approval
from test_runner import DIGEST, python_fixture, write_json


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


class ResearchApprovalTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        _, config = python_fixture(self.root)
        self.config = replace(config, screening_reference=self.root / "screening.csv",
                              research_approval=self.root / "approval.json")
        self.config.screening_reference.write_text("header\nsynthetic individual row\n", encoding="utf-8")
        self.lock = {"image_digest": DIGEST, "config": normalized_config(self.config)}
        write_json(self.root / "qualification/decision.json", {"state": "complete", "synthetic": True})
        self.approval = write_approval(self.config, self.root, self.lock)

    def test_valid_explicit_approval_is_read_without_changing_any_evidence(self):
        before = {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()}
        self.assertEqual(read_research_approval(self.config, self.root, self.lock), self.approval)
        self.assertEqual(before, {path: path.read_bytes() for path in before})

    def test_missing_references_files_and_approval_never_become_qualification(self):
        for field in ("screening_reference", "research_approval"):
            with self.subTest(field=field), self.assertRaises(ResearchApprovalError):
                read_research_approval(replace(self.config, **{field: None}), self.root, self.lock)
        self.config.research_approval.unlink()
        with self.assertRaises(ResearchApprovalError):
            read_research_approval(self.config, self.root, self.lock)

    def test_every_frozen_binding_and_schema_field_is_checked(self):
        changes = {
            "schema_version": True, "evidence_kind": "fixture", "project_id": "other",
            "anchor_sha": "b" * 40, "image_digest": "sha256:" + "b" * 64,
            "config": {**self.approval["config"], "mutation_timeout_seconds": 1},
            "profile": {**self.approval["profile"], "operators": []},
            "baseline_argv": ["reduced-tests"], "production_roots": ["convenient.py"],
            "excluded_paths": ["src"], "screening_reference": "different.csv",
            "screening_sha256": "0" * 64, "native_decision_sha256": "0" * 64,
            "decision": "rejected", "responsible": "", "decided_at": "2026-10-03",
            "screening_record": "not an existing row",
        }
        for field, value in changes.items():
            write_json(self.config.research_approval, {**self.approval, field: value})
            with self.subTest(field=field), self.assertRaises(ResearchApprovalError):
                read_research_approval(self.config, self.root, self.lock)

    def test_changed_screening_or_native_decision_invalidates_approval(self):
        for path in (self.config.screening_reference, self.root / "qualification/decision.json"):
            original = path.read_bytes()
            path.write_bytes(original + b"\n")
            with self.subTest(path=path), self.assertRaisesRegex(ResearchApprovalError, "sha256"):
                read_research_approval(self.config, self.root, self.lock)
            path.write_bytes(original)

    def test_unknown_missing_duplicate_or_malformed_fields_fail(self):
        missing = copy.deepcopy(self.approval)
        del missing["responsible"]
        for data in (missing, {**self.approval, "extra": True}, []):
            write_json(self.config.research_approval, data)
            with self.subTest(data=data), self.assertRaises(ResearchApprovalError):
                read_research_approval(self.config, self.root, self.lock)
        for text in ('{', '{"decision":"approved","decision":"approved"}'):
            self.config.research_approval.write_text(text, encoding="utf-8")
            with self.assertRaises(ResearchApprovalError):
                read_research_approval(self.config, self.root, self.lock)

    def test_duplicate_screening_record_is_not_an_individual_link(self):
        self.config.screening_reference.write_text("synthetic individual row\n" * 2, encoding="utf-8")
        write_approval(self.config, self.root, self.lock)
        with self.assertRaisesRegex(ResearchApprovalError, "exactly one"):
            read_research_approval(self.config, self.root, self.lock)


if __name__ == "__main__":
    unittest.main()
