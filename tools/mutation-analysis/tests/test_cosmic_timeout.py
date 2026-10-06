from __future__ import annotations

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
from test_cosmic_ray import SOURCE, dump_record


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


@unittest.skipUnless(os.environ.get("MUTATION_TIMEOUT_EVIDENCE"),
                     "set MUTATION_TIMEOUT_EVIDENCE for native observer and runner proof")
class NativeTimeoutTests(unittest.TestCase):
    def test_native_timeout_failure_survival_full_suite_and_five_development_conditions(self):
        from mutation_analysis.baseline import prepare_baseline
        from mutation_analysis.config import ProjectConfig
        from mutation_analysis.cosmic_ray import qualify_cosmic_ray
        from mutation_analysis.history_scopes import build_temporal_scopes, scopes_document
        from mutation_analysis.artifacts import write_json_once
        from mutation_analysis.runner import RunBlockedError, run_project
        from test_history_scopes import GitFixture

        with tempfile.TemporaryDirectory() as temporary:
            temporary_root = Path(temporary)
            git = GitFixture(temporary_root)
            git.write("production.py", "def timeout_value():\n    return 1 + 1\n\n"
                      "def failure_value():\n    return 2 + 1\n\n"
                      "def survivor_value():\n    return 3 + 1\n")
            git.write("check.py", "import sys\nimport time\nimport production\n"
                      "if production.timeout_value() != 2:\n    time.sleep(5)\n"
                      "if production.failure_value() != 3:\n    print('timeout', end='')\n    sys.exit(1)\n"
                      "production.survivor_value()\n")
            sha = git.commit("2026-01-01T00:00:00Z")
            context = (Path(__file__).parent / "fixtures/python-project").resolve()
            dockerfile = context / "Dockerfile"
            config = ProjectConfig("python-timeout-fixture", "python", git.repository, sha,
                                   ("production.py",), (), dockerfile, context, "65532:65532",
                                   ("python", "check.py"), 60, 120, mutant_timeout_seconds=1)
            original = {name: (git.repository / name).read_bytes() for name in ("production.py", "check.py")}
            output = Path(os.environ["MUTATION_TIMEOUT_EVIDENCE"])
            prepare_baseline(config, output)
            scopes = build_temporal_scopes(git.repository, sha, config.production_roots, (), "python")
            root = output / config.project_id
            write_json_once(root, "scopes.json", scopes_document(config.project_id, scopes))
            qualify_cosmic_ray(config, output)
            decision = json.loads((root / "qualification/decision.json").read_text())
            self.assertFalse(decision["profile"]["qualified"])
            directory = root / "qualification/native/sessions/session-0001"
            dump = directory / "final-dump/stdout.log"
            jobs = read_cosmic_dump(dump, "production.py", completed=True)
            events = directory / "exec/native/output/raw/test-events.jsonl"
            records = normalize_cosmic(dump, "production.py", project_id=config.project_id, anchor_sha=sha,
                                       window="full", repetition=1, evidence_path="qualification/native/dump",
                                       timeout_evidence=events, timeout_evidence_path="qualification/native/events",
                                       official=True)
            self.assertEqual(summarize_mutants(records)["raw_score"], 0.5)
            self.assertEqual({item["canonical_status"] for item in records}, {"timeout", "killed", "survived"})
            rows = [json.loads(line) for line in events.read_text().splitlines()][1:]
            timed_out = next(event for event in rows if event["timed_out"])
            failed = next(event for event in rows if not event["timed_out"] and event["return_code"] != 0)
            self.assertEqual(jobs[timed_out["job_id"]][1]["output"], "timeout")
            self.assertEqual(jobs[failed["job_id"]][1]["output"], "timeout")
            self.assertEqual(jobs[timed_out["job_id"]][1]["test_outcome"], "killed")
            self.assertEqual(jobs[failed["job_id"]][1]["test_outcome"], "killed")
            run_project(config, output, "development")
            for window in ("full", "3", "6", "9", "12"):
                result = json.loads((root / f"runs/{window}/development/rep-1/result.json").read_text())
                self.assertEqual(result["state"], "complete")
                self.assertEqual(result["counts"]["timeout"], 1)
                self.assertEqual(result["counts"]["killed"], 1)
                self.assertEqual(result["counts"]["survived"], 1)
                self.assertEqual(result["raw_score"], 0.5)
                self.assertIsNone(result["equivalent_mutants"])
                self.assertEqual(result["status_limitations"], [])
                self.assertFalse(result["official_comparable"])
            with self.assertRaisesRegex(RunBlockedError, "research-qualified"):
                run_project(config, output, "official")
            self.assertEqual(git.run("status", "--porcelain"), "")
            self.assertEqual(original, {name: (git.repository / name).read_bytes() for name in original})
