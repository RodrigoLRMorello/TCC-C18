from __future__ import annotations

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree

from mutation_analysis.artifacts import ImmutableArtifactError
from mutation_analysis.cosmic_ray import CosmicRayBlockedError
from mutation_analysis.pit import PitBlockedError
from mutation_analysis.results import (
    COSMIC_TIMEOUT_LIMITATION, PIT_STATUSES, ResultValidationError, normalize_cosmic,
    conclusive_consensus, normalize_pit, ordered_mutants, repetitions_stable, summarize_mutants, write_mutants,
)
from test_cosmic_ray import SOURCE, dump_record
from test_cosmic_timeout import write_events
from test_pit import MAPPING, mutation_xml


SHA = "a" * 40


def context(window="full", repetition=1):
    return dict(project_id="fixture", anchor_sha=SHA, window=window, repetition=repetition,
                evidence_path="native/output.xml")


class ResultsTests(unittest.TestCase):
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

    def test_pit_identity_is_equal_across_windows_repetitions_and_statuses(self):
        full = self.pit(mutation_xml())[0]
        window = self.pit(mutation_xml(status="SURVIVED"), window="3", repetition=3)[0]
        self.assertEqual(full["native_mutant_key"], window["native_mutant_key"])
        self.assertNotEqual(full["native_status"], window["native_status"])
        self.assertEqual(json.loads(full["native_mutant_key"]), [
            "src/a/Foo.java", "a.Foo", "value", "(I)I", 3, full["operator_native"], [1], [0],
        ])

    def test_cosmic_identity_ignores_job_ids_and_retains_structure_arguments_and_pair(self):
        first = dump_record("one", completed=True)
        second = dump_record("two", completed=True)
        second[1]["test_outcome"] = "survived"
        full = self.cosmic(first)[0]
        window = self.cosmic(second, window="12", repetition=2)[0]
        self.assertEqual(full["native_mutant_key"], window["native_mutant_key"])
        self.assertEqual(json.loads(full["native_mutant_key"]), [
            SOURCE, full["operator_native"], 0, [7, 11], [7, 12], {},
        ])
        self.assertEqual(full["native_job_id"], "one")
        self.assertEqual(full["native_status"], {"worker_outcome": "normal", "test_outcome": "killed"})
        self.assertEqual(full["timeout_evidence_path"], "native/test-events.jsonl")
        self.assertNotIn("status_limitation", full)

    def test_pit_explicit_statuses_and_no_coverage_denominator(self):
        records = self.pit(*(mutation_xml(index=index, status=status)
                             for index, status in enumerate(PIT_STATUSES)))
        summary = summarize_mutants(records)
        self.assertEqual(summary["counts"], dict(
            generated=7, killed=1, survived=1, uncovered=1, timeout=1, invalid=1, error=2, excluded=0,
        ))
        self.assertEqual(summary["raw_score"], 1 / 3)
        self.assertIsNone(summary["equivalent_mutants"])
        self.assertNotIn("adjusted_score", summary)

    def test_zero_denominator_and_incomplete_unstable_empty_have_no_score(self):
        for records in ((), self.pit(mutation_xml(status="TIMED_OUT"))):
            summary = summarize_mutants(records)
            self.assertIsNone(summary["raw_score"])
            self.assertIsNone(summary["equivalent_mutants"])
        for state in ("empty-scope", "incomplete", "unstable", "blocked"):
            self.assertIsNone(summarize_mutants(self.pit(mutation_xml()), state=state)["raw_score"])

    def test_duplicates_partial_and_unknown_native_records_fail_closed(self):
        for items in ((mutation_xml(), mutation_xml()), (mutation_xml(status="UNKNOWN"),)):
            with self.assertRaises(PitBlockedError):
                self.pit(*items)
        partial = mutation_xml()
        partial.remove(partial.find("methodDescription"))
        with self.assertRaises(PitBlockedError):
            self.pit(partial)
        first, second = dump_record("one", completed=True), dump_record("two", completed=True)
        with self.assertRaises(CosmicRayBlockedError):
            self.cosmic(first, second)
        for item in (dump_record(), [{}, None]):
            with self.assertRaises(CosmicRayBlockedError):
                self.cosmic(item)
        for worker, outcome in (("normal", "incompetent"), ("exception", "killed"),
                                ("no-test", None), ("skipped", None), ("abnormal", None)):
            item = dump_record(completed=True)
            item[1].update(worker_outcome=worker, test_outcome=outcome)
            with self.subTest(worker=worker, outcome=outcome), self.assertRaises(ResultValidationError):
                self.cosmic(item)
        unknown = dump_record(completed=True)
        unknown[1]["test_outcome"] = "unknown"
        with self.assertRaises(CosmicRayBlockedError):
            self.cosmic(unknown)

    def test_timeout_text_does_not_override_structured_evidence_and_legacy_records_block(self):
        for output in ("timeout", "", "assertion failed", None):
            item = dump_record(completed=True)
            item[1]["output"] = output
            self.assertEqual(self.cosmic(item)[0]["canonical_status"], "killed")
            with self.assertRaisesRegex(ResultValidationError, "Structured timeout evidence is required"):
                normalize_cosmic(self.dump(item), SOURCE, **context(), official=True)
            write_events(self.root / "events", [item])
            observed = normalize_cosmic(self.dump(item), SOURCE, **context(), official=True,
                                        timeout_evidence=self.root / "events", timeout_evidence_path="native/events")
            self.assertEqual(observed[0]["canonical_status"], "killed")

    def test_jsonl_sorted_and_immutable_with_cross_session_collision_rejected(self):
        records = self.pit(mutation_xml(index=2), mutation_xml(index=1))
        path = write_mutants(self.root, tuple(reversed(records)))
        self.assertEqual(tuple(json.loads(line) for line in path.read_text().splitlines()), records)
        content = path.read_bytes()
        with self.assertRaises(ImmutableArtifactError):
            write_mutants(self.root, records)
        self.assertEqual(content, path.read_bytes())
        with self.assertRaises(ResultValidationError):
            ordered_mutants([records[0], records[0]])
        with self.assertRaises(ResultValidationError):
            ordered_mutants([{}])

    def test_stability_compares_identities_and_both_statuses(self):
        first = self.pit(mutation_xml())
        same = self.pit(mutation_xml(), window="3", repetition=2)
        self.assertTrue(repetitions_stable([first, same, first]))
        missing = ()
        changed = self.pit(mutation_xml(status="SURVIVED"))
        native_change = copy.deepcopy(first)
        native_change[0]["native_status"] = "TIMED_OUT"
        for different in (missing, changed, native_change):
            self.assertFalse(repetitions_stable([first, different, first]))
        with self.assertRaises(ResultValidationError):
            repetitions_stable([first])

    def test_consensus_recovers_conclusive_status_and_preserves_support(self):
        for status in ("KILLED", "SURVIVED"):
            with self.subTest(status=status):
                runs = [self.pit(mutation_xml(status=s), repetition=r)
                        for r, s in enumerate(("TIMED_OUT", status, "MEMORY_ERROR"), 1)]
                original = copy.deepcopy(runs)
                records, policy = conclusive_consensus(runs)
                self.assertEqual(runs, original)
                self.assertEqual(records[0]["native_status"], status)
                self.assertEqual(policy["recovered_count"], 1)
                self.assertEqual(policy["mutants"][0]["support_count"], 1)
                self.assertEqual(len(policy["mutants"][0]["observations"]), 3)

    def test_consensus_separates_conflicts_and_inconclusive_without_score(self):
        for statuses, classification in [(("KILLED", "SURVIVED", "TIMED_OUT"), "conflicting"),
                                         (("TIMED_OUT", "MEMORY_ERROR", "TIMED_OUT"), "inconclusive")]:
            runs = [self.pit(mutation_xml(status=s), repetition=r)
                    for r, s in enumerate(statuses, 1)]
            records, policy = conclusive_consensus(runs)
            self.assertEqual(policy["mutants"][0]["classification"], classification)
            self.assertEqual(policy[classification + "_count"], 1)
            self.assertIsNone(summarize_mutants(records)["raw_score"])

    def test_consensus_refuses_missing_identity_or_nonindependent_context(self):
        runs = [self.pit(mutation_xml(), repetition=r) for r in (1, 2, 3)]
        records, policy = conclusive_consensus(runs)
        self.assertEqual(policy["mutants"][0]["support_count"], 3)
        self.assertEqual(summarize_mutants(records)["raw_score"], 1)
        for invalid in ([runs[0], runs[1], ()], [runs[0]] * 3, runs[:2]):
            with self.assertRaises(ResultValidationError):
                conclusive_consensus(invalid)


@unittest.skipUnless(os.environ.get("MUTATION_RESULTS_EVIDENCE"),
                     "set MUTATION_RESULTS_EVIDENCE for preserved native XML/dump and OCI timeout proof")
class NativeResultsTests(unittest.TestCase):
    def test_preserved_native_pit_and_cosmic_structural_identity(self):
        acceptance = Path(__file__).resolve().parents[1] / ".venv/acceptance"
        for system in ("maven", "gradle"):
            root = acceptance / f"m08-completion/proof-2/{system}/java-{system}-fixture"
            mapping = json.loads((root / "qualification/native/java-mapping.json").read_text())["source_classes"]
            full_path = root / "qualification/native/full/mutation/execution/native/output/raw/mutations.xml"
            short_path = root / "qualification/native/3/mutation/execution/native/output/raw/mutations.xml"
            full = normalize_pit(full_path, mapping, tuple(mapping), **context())
            short = normalize_pit(short_path, mapping, ("src/main/java/a/Foo.java",), **context("3", 2))
            self.assertEqual(len(full), 24)
            self.assertEqual(len(short), 22)
            self.assertLess({item["native_mutant_key"] for item in short},
                            {item["native_mutant_key"] for item in full})
        root = acceptance / "m09-m10/proof-2/python-fixture/qualification/native"
        for relative in ("sessions/session-0001", "restricted/session-0001"):
            with self.assertRaisesRegex(ResultValidationError, "Structured timeout evidence is required"):
                normalize_cosmic(root / relative / "final-dump/stdout.log", SOURCE, **context())
        evidence = Path(os.environ["MUTATION_RESULTS_EVIDENCE"])
        write_mutants(evidence / "preserved-native/pit", normalize_pit(full_path, mapping, tuple(mapping), **context()))

    def test_real_cosmic_timeout_and_test_stdout_are_indistinguishable(self):
        from mutation_analysis.oci_executor import DockerOciExecutor
        from test_python_mapping import python_fixture

        acceptance = Path(__file__).resolve().parents[1] / ".venv/acceptance"
        lock = json.loads((acceptance / "m09-m10/proof-2/python-fixture/project.lock.json").read_text())
        script = '''import json
import shlex
from cosmic_ray.testing import run_tests
results = []
for source, timeout in [("import time; time.sleep(3)", 0.05),
                        ("import sys; print('timeout', end=''); sys.exit(1)", 10)]:
    outcome, output = run_tests(shlex.join(["python", "-c", source]), timeout)
    results.append({"outcome": outcome.name, "output": output})
print(json.dumps(results))
assert results == [{"outcome": "KILLED", "output": "timeout"}] * 2
'''
        with tempfile.TemporaryDirectory() as temporary:
            git, config = python_fixture(Path(temporary))
            before = git.run("status", "--porcelain")
            output = Path(os.environ["MUTATION_RESULTS_EVIDENCE"]) / "timeout-collision"
            result = DockerOciExecutor(user=config.container_user).execute(
                image_digest=lock["image_digest"], checkout_path=config.repository_path,
                argv=("python", "-c", script), cwd=".", env={}, timeout=30,
                input_files={}, capture_paths=(), output_dir=output,
            )
            self.assertEqual(result.state, "completed")
            self.assertEqual(result.native_exit_code, 0)
            self.assertEqual(json.loads((output / "stdout.log").read_text()),
                             [{"outcome": "KILLED", "output": "timeout"}] * 2)
            self.assertEqual(before, git.run("status", "--porcelain"))
            self.assertIn("Structured timeout", COSMIC_TIMEOUT_LIMITATION)
