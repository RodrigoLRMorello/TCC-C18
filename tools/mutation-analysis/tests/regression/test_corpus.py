"""Corpus decisions use completed evidence and individual screening."""
import json
import tempfile
import unittest
from pathlib import Path
from mutation_analysis.corpus import CorpusBlockedError, load_project_list, corpus_document, consolidate_corpus
from mutation_analysis.acceptance.candidate import _candidate
from support.reproducibility import package_fixture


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

    def test_language_coverage_is_reported_separately_from_readiness(self):
        candidates = [{"config_path": "python.json", "project_id": "python-candidate",
                       "language": "python", "decision": "accepted", "reasons": []}]
        document = corpus_document(self.path, candidates)
        self.assertTrue(document["official_batch_ready"])
        self.assertFalse(document["language_coverage_complete"])
        self.assertEqual(document["languages"]["python"]["state"], "ready")
        self.assertEqual(document["languages"]["java"]["state"], "blocked")
        candidates.append({"config_path": "java.json", "project_id": "java-candidate",
                           "language": "java", "decision": "accepted", "reasons": []})
        self.assertTrue(corpus_document(self.path, candidates)["official_batch_ready"])

class CorpusTests(unittest.TestCase):
    def test_current_collection_is_accepted_and_tampering_is_blocked(self):
        _, _, config_path, output, config = package_fixture(self)
        self.assertEqual(_candidate(config_path, output)["decision"], "accepted")
        path = output / config.project_id / "runs/full/official/rep-1/mutants.jsonl"
        path.write_text("", encoding="utf-8")
        self.assertEqual(_candidate(config_path, output)["decision"], "blocked")

    def test_prepared_project_is_ready_without_claiming_collection(self):
        _, _, config_path, output, config = package_fixture(self, collect=False)
        from mutation_analysis.execution.prerequisites import require_run_prerequisites
        require_run_prerequisites(config, output, "official")
        candidate = _candidate(config_path, output)
        self.assertEqual(candidate["decision"], "ready-for-collection")
        self.assertFalse(candidate["qualification"]["collection_complete"])
