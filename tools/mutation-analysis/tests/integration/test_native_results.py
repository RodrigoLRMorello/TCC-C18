from __future__ import annotations

from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT
from support.results import SHA, context, ResultsFixture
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
from mutation_analysis.results import COSMIC_TIMEOUT_LIMITATION, PIT_STATUSES, ResultValidationError, normalize_cosmic, conclusive_consensus, normalize_pit, ordered_mutants, repetitions_stable, summarize_mutants, write_mutants
from support.cosmic_ray import SOURCE, dump_record
from support.cosmic_timeout import write_events
from support.pit import MAPPING, mutation_xml
from support.native_results import NativeResultsReference, prepare_results_reference


@unittest.skipUnless(os.environ.get("MUTATION_RESULTS_EVIDENCE"),
                     "set MUTATION_RESULTS_EVIDENCE for preserved native XML/dump and OCI timeout proof")
class NativeResultsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        historical = os.environ.get("MUTATION_HISTORICAL_EVIDENCE")
        if historical:
            acceptance = Path(historical)
            cosmic = acceptance / "m09-m10/proof-2/python-fixture"
            lock = json.loads((cosmic / "project.lock.json").read_text())
            cls.reference = NativeResultsReference(
                {system: acceptance / f"m08-completion/proof-2/{system}/java-{system}-fixture"
                 for system in ("maven", "gradle")},
                cosmic / "qualification/native", lock["image_digest"],
            )
        else:
            cls.reference = prepare_results_reference(
                Path(os.environ["MUTATION_RESULTS_EVIDENCE"]) / "reference")

    def test_preserved_native_pit_and_cosmic_structural_identity(self):
        for system in ("maven", "gradle"):
            root = self.reference.pit[system]
            mapping = json.loads((root / "qualification/native/java-mapping.json").read_text())["source_classes"]
            full_path = root / "qualification/native/full/mutation/execution/native/output/raw/mutations.xml"
            short_path = root / "qualification/native/3/mutation/execution/native/output/raw/mutations.xml"
            full = normalize_pit(full_path, mapping, tuple(mapping), **context())
            short = normalize_pit(short_path, mapping, ("src/main/java/a/Foo.java",), **context("3", 2))
            self.assertEqual(len(full), 24)
            self.assertEqual(len(short), 22)
            self.assertLess({item["native_mutant_key"] for item in short},
                            {item["native_mutant_key"] for item in full})
        root = self.reference.cosmic
        for relative in ("sessions/session-0001", "restricted/session-0001"):
            with self.assertRaisesRegex(ResultValidationError, "Structured timeout evidence is required"):
                normalize_cosmic(root / relative / "final-dump/stdout.log", SOURCE, **context())
        evidence = Path(os.environ["MUTATION_RESULTS_EVIDENCE"])
        write_mutants(evidence / "preserved-native/pit", normalize_pit(full_path, mapping, tuple(mapping), **context()))

    def test_real_cosmic_timeout_and_test_stdout_are_indistinguishable(self):
        from mutation_analysis.oci_executor import DockerOciExecutor
        from support.python_mapping import python_fixture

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
                image_digest=self.reference.image_digest, checkout_path=config.repository_path,
                argv=("python", "-c", script), cwd=".", env={}, timeout=30,
                input_files={}, capture_paths=(), output_dir=output,
            )
            self.assertEqual(result.state, "completed")
            self.assertEqual(result.native_exit_code, 0)
            self.assertEqual(json.loads((output / "stdout.log").read_text()),
                             [{"outcome": "KILLED", "output": "timeout"}] * 2)
            self.assertEqual(before, git.run("status", "--porcelain"))
            self.assertIn("Structured timeout", COSMIC_TIMEOUT_LIMITATION)
