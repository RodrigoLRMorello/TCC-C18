"""Synthetic constructors only; these fixtures never establish qualification."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from mutation_analysis.baseline import normalized_config
from mutation_analysis.results import summarize_mutants, write_mutants
from support.oci_executor import DIGEST
from support.python_mapping import python_fixture
from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT


def write_json(path: Path, data: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")

class ReportFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.checkout = tempfile.TemporaryDirectory()
        cls.git, cls.config = python_fixture(Path(cls.checkout.name))
    @classmethod
    def tearDownClass(cls):
        cls.checkout.cleanup()
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.output = Path(temporary.name) / "output"
        self.root = self.output / self.config.project_id
        self.sources = ["production/selected.py", "production/support.py"]
        self.profile = {"tool": self.config.profile.tool, "version": self.config.profile.version,
                        "operators": list(self.config.profile.operators), "qualified": False}
        self.lock = {"config": normalized_config(self.config), "anchor_sha": self.config.anchor_sha,
                     "image_digest": DIGEST, "profile": self.profile, "state": "baseline-completed",
                     "baseline_argv": list(self.config.baseline_argv)}
        write_json(self.root / "project.lock.json", self.lock)
        self.scopes = {"project_id": self.config.project_id, "anchor_sha": self.config.anchor_sha,
                       "windows": {window: {"files": [{"source_path": source} for source in
                                                        (self.sources if window == "full" else self.sources[:1])]}
                                   for window in ("full", "3", "6", "9", "12")}}
        write_json(self.root / "scopes.json", self.scopes)
    def attempt(self, window="full", mode="development", repetition=1, duration=10.0,
                state="complete", mutations=None):
        prefix = f"runs/{window}/{mode}/rep-{repetition}"
        paths = self.sources if window == "full" else self.sources[:1]
        if state == "empty-scope":
            paths, mutations, duration = [], [], None
            self.scopes["windows"][window]["files"] = []
            write_json(self.root / "scopes.json", self.scopes)
        if mutations is None:
            mutations = [("one", "killed", paths[0]), ("two", "survived", paths[0]),
                         ("three", "killed", paths[-1]), ("four", "timeout", paths[0])]
        evidence = f"{prefix}/native/synthetic-dump.log"
        native = self.root / evidence
        native.parent.mkdir(parents=True, exist_ok=True)
        native.write_text("Synthetic boundary fixture, not native evidence.\n", encoding="utf-8")
        events = f"{prefix}/native/synthetic-events.jsonl"
        (self.root / events).write_text("Synthetic observer placeholder.\n", encoding="utf-8")
        records = [{"project_id": self.config.project_id, "anchor_sha": self.config.anchor_sha,
                    "window": window, "repetition": repetition, "source_path": source,
                    "line_number": 1, "operator_native": self.config.profile.operators[0],
                    "native_mutant_key": key, "canonical_status": status,
                    "native_status": {"worker_outcome": "normal", "test_outcome": "survived" if status == "survived" else "killed"},
                    "native_evidence_path": evidence, "timeout_evidence_path": events}
                   for key, status, source in mutations]
        condition_input = {"project_id": self.config.project_id, "anchor_sha": self.config.anchor_sha,
                           "mode": mode, "window": window, "repetition": repetition,
                           "source_paths": paths, "config": self.lock["config"], "image_digest": DIGEST,
                           "profile": {**self.profile, "qualified": mode == "official"},
                           "baseline_argv": list(self.config.baseline_argv),
                           "qualification_decision_path": "qualification/decision.json"}
        result = {"project_id": self.config.project_id, "anchor_sha": self.config.anchor_sha,
                  "mode": mode, "window": window, "repetition": repetition, "state": state,
                  "reason": None if state in {"complete", "empty-scope"} else "synthetic failure",
                  "duration_seconds": duration, "tool_version": self.config.profile.version,
                  "status_limitations": [], "official_comparable": mode == "official" and state == "complete",
                  "input_path": f"{prefix}/input.json", "mutants_path": f"{prefix}/mutants.jsonl",
                  **summarize_mutants(records, state=state)}
        if state == "incomplete":
            result["counts"] = None
        directory = self.root / prefix
        write_json(directory / "input.json", condition_input)
        write_json(directory / "result.json", result)
        write_mutants(directory, records)
        return directory
    def edit(self, directory, filename, **changes):
        path = directory / filename
        data = json.loads(path.read_text(encoding="utf-8"))
        write_json(path, {**data, **changes})
    def five_conditions(self, mode="development", *, empty=None):
        for window in ("full", "3", "6", "9", "12"):
            repetitions = (1, 2, 3) if mode == "official" and window != empty else (1,)
            for repetition in repetitions:
                mutations = None if window == "full" else [
                    ("one", "survived", self.sources[0]), ("two", "survived", self.sources[0]),
                    ("four", "timeout", self.sources[0]), ("new", "killed", self.sources[0]),
                ]
                durations = (30, 10, 20) if window == "full" else (5, 8, 9)
                self.attempt(window, mode, repetition, durations[repetition - 1],
                             "empty-scope" if window == empty else "complete", mutations)
