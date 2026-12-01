from __future__ import annotations

from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT

from support.cosmic_timeout import write_events

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

from mutation_analysis.cosmic_ray import read_cosmic_dump
from mutation_analysis.cosmic_timeout import (
    TIMEOUT_CONTRACT, TimeoutEvidenceError, observer_digest, read_timeout_evidence,
)
from mutation_analysis.results import normalize_cosmic, summarize_mutants
from support.cosmic_ray import SOURCE, dump_record




class TimeoutEvidenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.path = self.root / "test-events.jsonl"
        self.pair = dump_record(completed=True)
        self.events = write_events(self.path, [self.pair])
        self.jobs = {self.pair[0]["job_id"]: (self.pair[0]["mutations"][0], self.pair[1])}

    def save(self, events):
        self.path.write_text("".join(json.dumps(event) + "\n" for event in events), encoding="utf-8")

    def test_timeout_and_failure_identical_native_output_have_distinct_canonical_statuses(self):
        self.pair[1]["output"] = "timeout"
        self.assertEqual(read_timeout_evidence(self.path, self.jobs, SOURCE), {"job-1": "killed"})
        self.events[1].update(timed_out=True, return_code=-9)
        self.save(self.events)
        self.assertEqual(read_timeout_evidence(self.path, self.jobs, SOURCE), {"job-1": "timeout"})

    def test_missing_duplicate_extra_partial_changed_job_and_unknown_contract_block(self):
        changed = copy.deepcopy(self.events)
        changed[1]["mutation"]["occurrence"] = 1
        for events in ([], self.events[:1], [*self.events, self.events[1]],
                       [self.events[0], {}], changed,
                       [{**self.events[0], "contract": "unknown"}, self.events[1]],
                       [{**self.events[0], "observer_sha256": "0" * 64}, self.events[1]],
                       [self.events[0], {**self.events[1], "job_id": "other"}]):
            self.save(events)
            with self.subTest(events=events), self.assertRaises(TimeoutEvidenceError):
                read_timeout_evidence(self.path, self.jobs, SOURCE)
        self.path.unlink()
        with self.assertRaises(TimeoutEvidenceError):
            read_timeout_evidence(self.path, self.jobs, SOURCE)

    def test_types_exit_codes_native_pairs_and_process_counts_must_agree(self):
        for field, value in (("timed_out", "false"), ("test_calls", 0), ("test_calls", True),
                             ("process_count", 2), ("return_code", None), ("return_code", 0),
                             ("worker_outcome", "exception"), ("test_outcome", "survived")):
            events = copy.deepcopy(self.events)
            events[1][field] = value
            self.save(events)
            with self.subTest(field=field, value=value), self.assertRaises(TimeoutEvidenceError):
                read_timeout_evidence(self.path, self.jobs, SOURCE)

    def test_frozen_command_timeout_source_and_truncated_json_are_checked(self):
        with self.assertRaises(TimeoutEvidenceError):
            read_timeout_evidence(self.path, self.jobs, SOURCE, timeout=11)
        with self.assertRaises(TimeoutEvidenceError):
            read_timeout_evidence(self.path, self.jobs, SOURCE, test_command="python other.py")
        with self.assertRaises(TimeoutEvidenceError):
            read_timeout_evidence(self.path, self.jobs, "other.py")
        for content in ('{"contract":', self.path.read_text().replace('"timed_out": false',
                                                                     '"timed_out": false, "timed_out": true')):
            self.path.write_text(content, encoding="utf-8")
            with self.assertRaises(TimeoutEvidenceError):
                read_timeout_evidence(self.path, self.jobs, SOURCE)

    def test_zero_jobs_still_require_a_valid_header(self):
        write_events(self.path, [])
        self.assertEqual(read_timeout_evidence(self.path, {}, SOURCE), {})
