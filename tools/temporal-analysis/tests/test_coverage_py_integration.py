"""The coverage.py adapter against the real tool: the Python fixture runs in its OCI environment.

The same services of the flow that ran the Java unit run this one, with the only difference the
plan allows: another instance of the adapter contract. Skipped when no container runtime answers
or Git is missing; the image build downloads the pinned wheels once, as the recipe declares.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

TESTS_ROOT = Path(__file__).resolve().parent
PACKAGE_ROOT = TESTS_ROOT.parent
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(TESTS_ROOT))

from flow_fixtures import environment
from git_fixtures import GIT_AVAILABLE, export_tree
from python_fixture import EXPECTED_WINDOWS, MAIN, ROOTS, build_python_fixture
from temporal_analysis import coverage_py_adapter as cov
from temporal_analysis.artifacts import ArtifactsRoot
from temporal_analysis.coverage_results import CoverageUnit, cross_check, derive_from_full
from temporal_analysis.csv_contracts import COVERAGE_RESULTS
from temporal_analysis.csv_documents import serialize_csv
from temporal_analysis.document_rules import load_checked_document
from temporal_analysis.git_history import GitRepository
from temporal_analysis.oci_executor import DockerCli, DockerResult, build_image, is_available
from temporal_analysis.pilot_flow import (
    consolidate_coverage,
    coverage_dataset_rows,
    qualify_coverage,
    run_condition,
)
from temporal_analysis.temporal_scopes import mine_unit

PYTHON = TESTS_ROOT / "fixtures" / "python-coverage"
RECIPE = PYTHON / "recipe"
PROFILE = load_checked_document(PYTHON / "coverage-py-tool-profile.json", "tool-profile")
DOCKER = DockerCli()
RUNTIME_ANSWERS = GIT_AVAILABLE and is_available(DOCKER)
UNIT_ID = "python-general"
MANIFEST_NAME = "manifest.locked.json"
NOW = datetime(2026, 9, 21, 12, 0, tzinfo=timezone.utc)


class CountingDocker:
    """The container runtime, with the containers it was asked to create."""

    def __init__(self, docker: Any) -> None:
        self.docker = docker
        self.created: list[str] = []

    def __call__(self, arguments: list[str], timeout: float | None = None) -> DockerResult:
        if arguments[0] == "create":
            self.created.append(arguments[arguments.index("--name") + 1])
        return self.docker(arguments, timeout)


@unittest.skipUnless(RUNTIME_ANSWERS, "no container runtime answers, or Git is missing")
class TestCoveragePyOnThePythonFixture(unittest.TestCase):
    """Baseline, restricted probe and the five windows of the Python unit, in real containers."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.directory = tempfile.TemporaryDirectory()
        folder = Path(cls.directory.name)
        digest = build_image(
            DOCKER, recipe=RECIPE / "python-coverage.Dockerfile", context=RECIPE,
            tag="tcc-c18-python-coverage:test",
        ).digest
        shas = build_python_fixture(folder / "repo")
        repository = GitRepository(folder / "repo")
        cls.anchor = shas["anchor"]
        scopes = mine_unit(
            repository, unit_id=UNIT_ID, anchor_sha=cls.anchor, language="python", roots=ROOTS
        )
        cls.unit = CoverageUnit(
            unit_id=UNIT_ID,
            language="python",
            anchor_sha=cls.anchor,
            roots=ROOTS,
            known_paths=frozenset(file.path for file in repository.tree_files(cls.anchor)),
            scopes=scopes,
        )
        cls.environment = environment(
            export_tree(folder / "repo", cls.anchor, folder / "tree"), digest,
            environment_id="fixture-python-env",
        )
        cls.root = ArtifactsRoot(folder / "artifacts")
        cls.docker = CountingDocker(DOCKER)
        cls.qualification = qualify_coverage(
            cls.docker, cls.root, unit=cls.unit, environment=cls.environment, adapter=cov.ADAPTER,
            profile=PROFILE, manifest_path=MANIFEST_NAME, now=NOW,
        )
        cls.consolidation = consolidate_coverage(
            cls.root, unit=cls.unit, qualification=cls.qualification, adapter=cov.ADAPTER,
            profile=PROFILE, environment=cls.environment,
        )
        cls.runs = cls.run_conditions(cls.docker)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.directory.cleanup()

    @classmethod
    def run_conditions(cls, docker: Any) -> list[Any]:
        return [
            run_condition(
                docker, cls.root, condition=condition, unit=cls.unit,
                environment=cls.environment, adapter=cov.ADAPTER,
                qualification=cls.qualification,
                mapping=cls.consolidation.mappings[condition["condition_id"]],
                manifest_path=MANIFEST_NAME, now=NOW,
            )
            for condition in cls.consolidation.conditions
        ]

    def results_of(self, window: str) -> tuple[Any, ...]:
        return next(run.results for run in self.runs if run.window == window)

    def raw_of(self, run: Any) -> Path:
        return self.root.file(run.raw_artifact_path).parent

    def test_the_baseline_measured_the_roots_and_not_only_what_the_suite_imports(self) -> None:
        folder = self.root.qualification_attempt(self.unit.qualification_key("coverage"), 1)
        inventory = self.root.read_json(self.qualification.inventory_path, "coverage-inventory")
        files = {file["source_path"]: file for file in inventory["files"]}

        self.assertEqual((folder / "scope.txt").read_bytes(), f"{MAIN}\n".encode())
        self.assertEqual(set(files), EXPECTED_WINDOWS["full"])
        # Never imported by the suite, and still in the inventory with its statements.
        self.assertEqual(files[f"{MAIN}/tiny.py"]["covered_line_numbers"], [])
        self.assertEqual(len(files[f"{MAIN}/tiny.py"]["eligible_line_numbers"]), 2)
        self.assertEqual(files[f"{MAIN}/partial.py"]["excluded_line_numbers"], [10, 11])
        self.assertEqual(files[f"{MAIN}/__init__.py"]["eligible_line_numbers"], [])

    def test_the_probe_restricted_the_collection_to_one_file(self) -> None:
        folder = self.root.qualification_attempt(self.unit.qualification_key("scope-mapping"), 1)
        measured = cov.parse_measured((folder / "raw" / "measured.txt").read_text(encoding="utf-8"))
        log = (folder / "stdout.log").read_text(encoding="utf-8")

        self.assertEqual(self.qualification.probe_target, f"{MAIN}/recent.py")
        self.assertEqual((folder / "filter.txt").read_bytes(), f"{MAIN}/recent.py\n".encode())
        self.assertEqual(measured, {f"{MAIN}/recent.py"})
        self.assertIn(f"--include={MAIN}/recent.py", log)
        self.assertEqual(len(self.qualification.probe_results), 1)

    def test_every_window_ran_the_whole_suite_and_collected_only_its_files(self) -> None:
        self.assertEqual(len(self.docker.created), 7)
        for run in self.runs:
            with self.subTest(run.window):
                raw = self.raw_of(run)
                evidence = cov.read_evidence(raw, PROFILE["run_command"]["expected_artifacts"])
                mapping = self.consolidation.mappings[run.condition_id]

                self.assertEqual(run.attempt.result["result_status"], "completed")
                self.assertEqual(evidence.suite.tests, 7)
                self.assertEqual((evidence.suite.failures, evidence.suite.errors), (0, 0))
                self.assertTrue(evidence.entities <= set(mapping.paths), sorted(evidence.entities))
                self.assertEqual({result.source_path for result in run.results},
                                 EXPECTED_WINDOWS[run.window])

    def test_a_file_the_suite_never_imports_is_absent_and_reconciled_as_zero(self) -> None:
        run = next(run for run in self.runs if run.window == "3")
        results = {result.source_path: result for result in run.results}

        reported = cov.parse_report((self.raw_of(run) / "coverage.json").read_bytes())
        self.assertNotIn(f"{MAIN}/tiny.py", reported.by_path)
        self.assertEqual(results[f"{MAIN}/tiny.py"].report_status, "validated-zero")
        self.assertEqual((results[f"{MAIN}/tiny.py"].eligible_lines,
                          results[f"{MAIN}/tiny.py"].covered_lines), (2, 0))
        self.assertEqual(results[f"{MAIN}/counter.py"].report_status, "reported")

    def test_the_frozen_exclusion_holds_in_a_restricted_run(self) -> None:
        run = next(run for run in self.runs if run.window == "9")
        results = {result.source_path: result for result in run.results}

        reported = cov.parse_report((self.raw_of(run) / "coverage.json").read_bytes())
        partial = reported.by_path[f"{MAIN}/partial.py"]
        self.assertEqual(sorted(partial.excluded), [10, 11])
        self.assertEqual(results[f"{MAIN}/partial.py"].eligible_lines, 4)
        self.assertEqual((results[f"{MAIN}/partial.py"].eligible_branches,
                          results[f"{MAIN}/partial.py"].covered_branches), (2, 1))

    def test_the_result_derived_from_full_equals_every_restricted_run(self) -> None:
        full = self.results_of("full")

        for window in ("3", "6", "9", "12"):
            with self.subTest(window):
                observed = self.results_of(window)
                derived = derive_from_full(full, [item.source_path for item in observed])

                self.assertEqual(cross_check(derived, observed), [])
                self.assertLess(len(derived), len(full))

    def test_the_rows_follow_the_coverage_contract_and_a_resume_runs_nothing(self) -> None:
        rows = coverage_dataset_rows(self.runs)
        serialize_csv(COVERAGE_RESULTS, rows)

        resumed = CountingDocker(DOCKER)
        again = self.run_conditions(resumed)

        self.assertEqual(len(rows), sum(len(EXPECTED_WINDOWS[window])
                                        for window in ("full", "3", "6", "9", "12")))
        self.assertEqual({row["tool"] for row in rows}, {"coverage.py"})
        self.assertEqual(resumed.created, [])
        self.assertEqual([run.attempt.action for run in again], ["reuse-result"] * 5)
        self.assertEqual(coverage_dataset_rows(again), rows)


if __name__ == "__main__":
    unittest.main()
