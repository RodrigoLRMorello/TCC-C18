"""Synthetic constructors only; these fixtures never establish qualification."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree
from mutation_analysis.results import normalize_cosmic, normalize_pit
from support.cosmic_ray import SOURCE
from support.cosmic_timeout import write_events
from support.pit import MAPPING
from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT


SHA = "a" * 40

def context(window="full", repetition=1):
    return dict(project_id="fixture", anchor_sha=SHA, window=window, repetition=repetition,
                evidence_path="native/output.xml")

class ResultsFixture(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
    def xml(self, *items):
        root = ElementTree.Element("mutations", partial="false")
        root.extend(items)
        path = self.root / "mutations.xml"
        path.write_bytes(ElementTree.tostring(root))
        return path
    def dump(self, *items):
        path = self.root / "dump.jsonl"
        path.write_text("".join(json.dumps(item) + "\n" for item in items), encoding="utf-8")
        return path
    def pit(self, *items, **kwargs):
        return normalize_pit(self.xml(*items), MAPPING, tuple(MAPPING), **context(**kwargs))
    def cosmic(self, *items, **kwargs):
        path = self.dump(*items)
        events = self.root / "test-events.jsonl"
        if all(isinstance(item[0], dict) and "mutations" in item[0] and isinstance(item[1], dict) for item in items):
            write_events(events, items)
        return normalize_cosmic(path, SOURCE, **context(**kwargs), timeout_evidence=events,
                                timeout_evidence_path="native/test-events.jsonl")
