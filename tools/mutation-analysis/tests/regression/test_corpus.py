from __future__ import annotations

from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT

import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import support.runner as runner_fixture
from support.research_approval import write_approval

from mutation_analysis.baseline import normalized_config
from mutation_analysis.cli import main
from mutation_analysis.corpus import (
    CorpusBlockedError, audit_candidate, consolidate_corpus, corpus_document, load_project_list,
)
from mutation_analysis.runner import run_project


class ProjectListTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.path = self.root / "PROJECT-LIST.json"

    def test_list_preserves_supplied_order_and_resolves_beside_list(self):
        paths = ["second/PROJECT.json", "first/PROJECT.json"]
        self.path.write_text(json.dumps(paths), encoding="utf-8")
        self.assertEqual(load_project_list(self.path), tuple(self.root / path for path in paths))

    def test_missing_empty_malformed_and_metadata_list_block(self):
        with self.assertRaises(CorpusBlockedError):
            load_project_list(self.path)
        for value in ([], {}, {"projects": ["PROJECT.json"]}, [1], [""], ["a\x00b"],
                      [{"config": "PROJECT.json"}], ["PROJECT.json", "./PROJECT.json"]):
            with self.subTest(value=value):
                self.path.write_text(json.dumps(value), encoding="utf-8")
                with self.assertRaises(CorpusBlockedError):
                    load_project_list(self.path)
        self.path.write_text("[", encoding="utf-8")
        with self.assertRaises(CorpusBlockedError):
            load_project_list(self.path)

    def test_absence_reports_both_languages_without_inventing_candidates(self):
        document = corpus_document(self.path, [], list_blocker="No supplied list.")
        self.assertFalse(document["official_batch_ready"])
        self.assertEqual(document["candidates"], [])
        for language in ("java", "python"):
            self.assertEqual(document["languages"][language]["state"], "blocked")
            self.assertEqual(document["languages"][language]["blockers"], ["No supplied list."])

    def test_language_summary_requires_accepted_candidates_in_both_languages(self):
        candidates = [{"config_path": "python.json", "project_id": "python-candidate",
                       "language": "python", "decision": "accepted", "reasons": []}]
        document = corpus_document(self.path, candidates)
        self.assertFalse(document["official_batch_ready"])
        self.assertEqual(document["languages"]["python"]["state"], "ready")
        self.assertEqual(document["languages"]["java"]["state"], "blocked")
        candidates.append({"config_path": "java.json", "project_id": "java-candidate",
                           "language": "java", "decision": "accepted", "reasons": []})
        self.assertTrue(corpus_document(self.path, candidates)["official_batch_ready"])


class CorpusTests(unittest.TestCase):
    """All projects and native boundaries here are synthetic; none are qualified."""

    def setUp(self):
        helper = runner_fixture.RunnerFixture(methodName="runTest")
        helper.setUp()
        self.addCleanup(helper.doCleanups)
        self.helper = helper
        self.root, self.config, self.output = helper.root, helper.config, helper.output
        self.config_path = self.root / "PROJECT.json"
        self.list_path = self.root / "PROJECT-LIST.json"
        self.save_config(self.config_path, self.config)
        runner_fixture.write_json(self.list_path, ["PROJECT.json"])

    def save_config(self, path, config):
        data = {key: value for key, value in normalized_config(config).items() if value is not None}
        runner_fixture.write_json(path, data)

    def consolidate(self):
        with self.assertRaises(CorpusBlockedError):
            consolidate_corpus(self.list_path, self.output)
        return json.loads((self.output / "corpus/mutation-corpus.json").read_text(encoding="utf-8"))

    def development(self):
        self.helper.qualification()

        def execute(config, digest, paths, eligible, directory, **kwargs):
            result = []
            for index, source in enumerate(sorted(paths), 1):
                native = directory / f"session-{index:04d}"
                session = runner_fixture.write_session(native, source)
                for stage, duration in session["stage_durations_seconds"].items():
                    runner_fixture.write_json(native / stage / "receipt.json", {
                        "state": "completed", "native_exit_code": 0, "timed_out": False,
                        "errors": [], "anchor_sha": config.anchor_sha,
                        "image_digest": digest, "duration_seconds": duration,
                    })
                result.append(session)
            return tuple(result)

        with patch("mutation_analysis.execution.conditions.execute_cosmic_sessions", side_effect=execute):
            run_project(self.config, self.output, "development")

    def test_no_supplied_list_publishes_explicit_language_blockers_and_cli_exit_one(self):
        self.list_path.unlink()
        error = io.StringIO()
        with redirect_stderr(error), redirect_stdout(io.StringIO()):
            code = main(["corpus", "--configs", str(self.list_path), "--output", str(self.output)])
        self.assertEqual(code, 1)
        self.assertIn("mutation-corpus.json", error.getvalue())
        document = json.loads((self.output / "corpus/mutation-corpus.json").read_text())
        self.assertEqual(document["candidates"], [])
        self.assertIn("cannot read", document["list_blocker"])
        self.assertTrue(all(item["state"] == "blocked" for item in document["languages"].values()))

    def test_screening_never_accepts_candidate_without_native_evidence(self):
        with patch("subprocess.Popen", wraps=subprocess.Popen) as process:
            document = self.consolidate()
        # Git validation is read-only; no Docker or candidate command is executed.
        for call in process.call_args_list:
            self.assertEqual(call.args[0][0], "git")
        candidate = document["candidates"][0]
        self.assertEqual(candidate["decision"], "blocked")
        self.assertEqual(candidate["anchor_sha"], self.config.anchor_sha)
        self.assertEqual(candidate["original_suite"]["argv"], list(self.config.baseline_argv))
        self.assertEqual(candidate["production_roots"], ["production"])
        self.assertIsNone(candidate["screening"]["individual_link"])
        self.assertTrue(candidate["screening"]["references"])
        self.assertTrue(all(Path(path).is_file() for path in candidate["screening"]["references"]))
        self.assertFalse(candidate["qualification"]["native_checks_complete"])
        self.assertTrue(all(Path(path).exists() for path in candidate["evidence_paths"]))

    def test_native_checks_without_development_or_research_qualification_stay_blocked(self):
        self.helper.qualification()
        candidate = self.consolidate()["candidates"][0]
        self.assertTrue(candidate["qualification"]["native_checks_complete"])
        self.assertFalse(candidate["qualification"]["development_complete"])
        self.assertFalse(candidate["qualification"]["profile_qualified"])
        self.assertTrue(candidate["history"]["complete_first_parent"])
        self.assertEqual(candidate["decision"], "blocked")
        self.assertTrue(any("not qualified" in reason for reason in candidate["reasons"]))

    def test_complete_fixture_development_is_audited_without_qualifying_anything(self):
        self.development()
        before = {path: path.read_bytes() for path in self.helper.project.rglob("*") if path.is_file()}
        candidate = self.consolidate()["candidates"][0]
        self.assertTrue(candidate["qualification"]["development_complete"])
        self.assertEqual(len(candidate["qualification"]["development_paths"]), 15)
        self.assertFalse(candidate["qualification"]["profile_qualified"])
        self.assertEqual(candidate["decision"], "blocked")
        self.assertEqual(before, {path: path.read_bytes() for path in before})
        self.assertTrue(all(Path(path).exists() for path in candidate["evidence_paths"]))

    def research_inputs(self):
        self.config = replace(self.config, screening_reference=self.root / "screening.csv",
                              research_approval=self.root / "approval.json")
        self.config.screening_reference.write_text("synthetic individual row\n", encoding="utf-8")
        self.helper.config = self.config
        self.helper.lock["config"] = normalized_config(self.config)
        self.save_config(self.config_path, self.config)

    def test_explicit_synthetic_approval_and_complete_development_enable_acceptance_only_in_test(self):
        self.research_inputs()
        self.development()
        approval = write_approval(self.config, self.helper.project, self.helper.lock)
        before = {path: path.read_bytes() for path in self.helper.project.rglob("*") if path.is_file()}
        document = self.consolidate()
        candidate = document["candidates"][0]
        self.assertEqual(candidate["decision"], "accepted")
        self.assertTrue(candidate["qualification"]["profile_qualified"])
        self.assertEqual(candidate["qualification"]["research_approval"], approval)
        self.assertEqual(candidate["screening"]["individual_link"], str(self.config.screening_reference))
        self.assertEqual(candidate["screening"]["record"], "synthetic individual row")
        self.assertEqual(document["languages"]["java"]["state"], "blocked")
        self.assertFalse(document["official_batch_ready"])
        self.assertEqual(before, {path: path.read_bytes() for path in before})
        self.assertFalse(json.loads((self.helper.project / "qualification/profile.json").read_text())["qualified"])

    def test_approval_alone_never_bypasses_missing_or_corrupted_native_evidence(self):
        self.research_inputs()
        self.helper.qualification()
        write_approval(self.config, self.helper.project, self.helper.lock)
        self.assertFalse(audit_candidate(self.config, self.output)["profile_qualified"])
        events = self.helper.project / "qualification/native/sessions/session-0001/exec/native/output/raw/test-events.jsonl"
        events.unlink()
        audit = audit_candidate(self.config, self.output)
        self.assertFalse(audit["native_checks_complete"])
        self.assertFalse(audit["profile_qualified"])

    def test_duplicate_approved_project_ids_are_blocked_in_both_entries(self):
        self.research_inputs()
        self.development()
        write_approval(self.config, self.helper.project, self.helper.lock)
        second = self.root / "second-project.json"
        self.save_config(second, self.config)
        runner_fixture.write_json(self.list_path, [str(self.config_path), str(second)])
        document = self.consolidate()
        self.assertEqual([item["decision"] for item in document["candidates"]], ["blocked", "blocked"])
        self.assertEqual(document["languages"]["python"]["accepted_project_ids"], [])

    def test_corrupt_inputs_results_status_counts_score_and_time_block(self):
        self.development()
        prefix = self.helper.project / "runs/full/development/rep-1"
        for filename, field, value in (
            ("input.json", "source_paths", ["production/selected.py"]),
            ("input.json", "anchor_sha", "a" * 40),
            ("result.json", "state", "incomplete"),
            ("result.json", "raw_score", 0.25),
            ("result.json", "duration_seconds", 999),
            ("result.json", "equivalent_mutants", 0),
            ("result.json", "counts", {"generated": 0}),
        ):
            path = prefix / filename
            original = path.read_bytes()
            changed = json.loads(original)
            changed[field] = value
            runner_fixture.write_json(path, changed)
            with self.subTest(filename=filename, field=field):
                audit = audit_candidate(self.config, self.output)
                self.assertFalse(audit["development_complete"])
                self.assertGreater(len(audit["reasons"]), 1)
            path.write_bytes(original)

    def test_missing_receipts_sqlite_events_and_mutants_block(self):
        self.development()
        prefix = self.helper.project / "runs/full/development/rep-1"
        native = prefix / "native/cosmic/session-0001"
        paths = [prefix / "mutants.jsonl", native / "exec/receipt.json",
                 native / "final-dump/native/output/raw/session.sqlite",
                 native / "exec/native/output/raw/test-events.jsonl"]
        for path in paths:
            original = path.read_bytes()
            path.unlink()
            with self.subTest(path=path):
                audit = audit_candidate(self.config, self.output)
                self.assertFalse(audit["development_complete"])
            path.write_bytes(original)

    def test_mutant_status_tampering_disagrees_with_native_evidence(self):
        self.development()
        path = self.helper.project / "runs/full/development/rep-1/mutants.jsonl"
        records = [json.loads(line) for line in path.read_text().splitlines()]
        records[0]["canonical_status"] = "survived"
        path.write_text("".join(json.dumps(item) + "\n" for item in records), encoding="utf-8")
        audit = audit_candidate(self.config, self.output)
        self.assertFalse(audit["development_complete"])
        self.assertTrue(any("differ from native" in reason for reason in audit["reasons"]))

    def test_bad_config_does_not_hide_remaining_candidates_or_reorder_list(self):
        second = replace(self.config, project_id="second-python")
        self.save_config(self.root / "second.json", second)
        (self.root / "bad.json").write_text("{}", encoding="utf-8")
        runner_fixture.write_json(self.list_path, ["bad.json", "second.json", "PROJECT.json"])
        candidates = self.consolidate()["candidates"]
        self.assertEqual([item["project_id"] for item in candidates], [None, "second-python", "python-fixture"])
        self.assertTrue(all(item["decision"] == "blocked" for item in candidates))

    def test_duplicate_project_ids_block_shared_evidence(self):
        self.save_config(self.root / "other.json", self.config)
        runner_fixture.write_json(self.list_path, ["PROJECT.json", "other.json"])
        candidates = self.consolidate()["candidates"]
        self.assertTrue(all(any("Duplicate project_id" in reason for reason in item["reasons"])
                            for item in candidates))

    def test_second_consolidation_cannot_overwrite_first_bytes(self):
        self.consolidate()
        path = self.output / "corpus/mutation-corpus.json"
        original = path.read_bytes()
        with self.assertRaisesRegex(CorpusBlockedError, "already exists"):
            consolidate_corpus(self.list_path, self.output)
        self.assertEqual(path.read_bytes(), original)

    def test_java_maven_and_gradle_metadata_and_language_blockers(self):
        paths = []
        for build_system in ("maven", "gradle"):
            flag = "--settings" if build_system == "maven" else "--init-script"
            config = replace(self.config, project_id=f"java-{build_system}", language="java",
                             mutant_timeout_seconds=None, build_system=build_system,
                             build_argv=("build-tool", "test-compile"), class_output_paths=("target/classes",),
                             pit_argv=("build-tool", flag, "{filter}", "mutation"))
            path = self.root / f"{build_system}.json"
            self.save_config(path, config)
            paths.append(path.name)
        runner_fixture.write_json(self.list_path, paths)
        document = self.consolidate()
        self.assertEqual([item["build"]["system"] for item in document["candidates"]], ["maven", "gradle"])
        self.assertEqual(len(document["languages"]["java"]["blockers"]), 2)
        self.assertEqual(document["languages"]["python"]["blockers"], ["No responsible-supplied python candidate."])

    def test_java_native_results_and_empty_windows_are_audited_without_research_acceptance(self):
        config, lock, scopes, mapping = self.helper.java()
        for window in ("3", "6", "9", "12"):
            scopes["windows"][window]["files"] = []
        with patch("mutation_analysis.execution.runner.require_run_prerequisites", return_value=(lock, scopes, mapping)):
            run_project(config, self.output, "development", executor=runner_fixture.FixturePitExecutor(config))
        with patch("mutation_analysis.acceptance.candidate.require_run_prerequisites", return_value=(lock, scopes, mapping)):
            audit = audit_candidate(config, self.output)
        self.assertTrue(audit["development_complete"])
        self.assertFalse(audit["profile_qualified"])
        self.assertEqual(len(audit["development_paths"]), 15)
        path = self.helper.project / "runs/3/development/rep-1/result.json"
        result = json.loads(path.read_text())
        result["duration_seconds"] = 0
        runner_fixture.write_json(path, result)
        with patch("mutation_analysis.acceptance.candidate.require_run_prerequisites", return_value=(lock, scopes, mapping)):
            self.assertFalse(audit_candidate(config, self.output)["development_complete"])

    def test_java_complete_development_requires_separate_bound_responsible_approval(self):
        config, lock, scopes, mapping = self.helper.java()
        config = replace(config, screening_reference=self.root / "screening.csv",
                         research_approval=self.root / "approval.json")
        config.screening_reference.write_text("synthetic individual row\n", encoding="utf-8")
        lock["config"] = normalized_config(config)
        for window in ("3", "6", "9", "12"):
            scopes["windows"][window]["files"] = []
        with patch("mutation_analysis.execution.runner.require_run_prerequisites", return_value=(lock, scopes, mapping)):
            run_project(config, self.output, "development", executor=runner_fixture.FixturePitExecutor(config))
        write_approval(config, self.helper.project, lock)
        with patch("mutation_analysis.acceptance.candidate.require_run_prerequisites", return_value=(lock, scopes, mapping)):
            audit = audit_candidate(config, self.output)
        self.assertTrue(audit["development_complete"])
        self.assertTrue(audit["profile_qualified"])
        self.assertEqual(audit["reasons"], [])

    def test_output_symlink_and_unsafe_native_evidence_block(self):
        with patch.object(Path, "is_symlink", return_value=True):
            with self.assertRaises(ValueError):
                consolidate_corpus(self.list_path, self.output)
        self.development()
        path = self.helper.project / "runs/full/development/rep-1/mutants.jsonl"
        records = [json.loads(line) for line in path.read_text().splitlines()]
        records[0]["native_evidence_path"] = "../outside.xml"
        path.write_text("".join(json.dumps(item) + "\n" for item in records), encoding="utf-8")
        self.assertFalse(audit_candidate(self.config, self.output)["development_complete"])


if __name__ == "__main__":
    unittest.main()
