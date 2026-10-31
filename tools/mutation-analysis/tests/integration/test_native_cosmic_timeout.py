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
from mutation_analysis.cosmic_timeout import TIMEOUT_CONTRACT, TimeoutEvidenceError, observer_digest, read_timeout_evidence
from mutation_analysis.results import normalize_cosmic, summarize_mutants
from support.cosmic_ray import SOURCE, dump_record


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
        from support.history_scopes import GitFixture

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
            context = (FIXTURES / "python-project").resolve()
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
            # Qualification tests a representative sample; development completes every job.
            run_project(config, output, "development")
            prefix = "runs/full/development/rep-1/native/cosmic/session-0001"
            directory = root / prefix
            dump = directory / "final-dump/stdout.log"
            jobs = read_cosmic_dump(dump, "production.py", completed=True)
            events = directory / "exec/native/output/raw/test-events.jsonl"
            records = normalize_cosmic(dump, "production.py", project_id=config.project_id, anchor_sha=sha,
                                       window="full", repetition=1, evidence_path=f"{prefix}/final-dump/stdout.log",
                                       timeout_evidence=events,
                                       timeout_evidence_path=f"{prefix}/exec/native/output/raw/test-events.jsonl",
                                       official=True)
            self.assertEqual(len(records), 3)  # One addition mutation per function.
            self.assertEqual(summarize_mutants(records)["raw_score"], 0.5)
            self.assertEqual({item["canonical_status"] for item in records}, {"timeout", "killed", "survived"})
            rows = [json.loads(line) for line in events.read_text().splitlines()][1:]
            self.assertEqual(len(rows), 3)
            timed_out = next(event for event in rows if event["timed_out"])
            failed = next(event for event in rows if not event["timed_out"] and event["return_code"] != 0)
            self.assertEqual(jobs[timed_out["job_id"]][1]["output"], "timeout")
            self.assertEqual(jobs[failed["job_id"]][1]["output"], "timeout")
            self.assertEqual(jobs[timed_out["job_id"]][1]["test_outcome"], "killed")
            self.assertEqual(jobs[failed["job_id"]][1]["test_outcome"], "killed")
            from mutation_analysis.qualification import resolve_window
            document = scopes_document(config.project_id, scopes)
            for window in ("full", "3", "6", "9", "12"):
                canonical = resolve_window(root, document, window, "development")
                result = json.loads((root / f"runs/{canonical}/development/rep-1/result.json").read_text())
                self.assertEqual(result["state"], "complete")
                self.assertEqual(result["counts"]["timeout"], 1)
                self.assertEqual(result["counts"]["killed"], 1)
                self.assertEqual(result["counts"]["survived"], 1)
                self.assertEqual(result["raw_score"], 0.5)
                self.assertIsNone(result["equivalent_mutants"])
                self.assertEqual(result["status_limitations"], [])
                self.assertFalse(result["official_comparable"])
            with self.assertRaises(RunBlockedError):
                run_project(config, output, "official")
            self.assertFalse(list(root.glob("runs/*/official")))
            self.assertEqual(git.run("status", "--porcelain"), "")
            self.assertEqual(original, {name: (git.repository / name).read_bytes() for name in original})
