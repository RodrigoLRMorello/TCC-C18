"""The first complete flow of the pilot over the Java fixture, with the real JaCoCo (task T09).

Qualification, consolidation, execution, normalization and report run through the services the
commands use, against real containers: one baseline, one restricted probe and the five windows.
The fixture is local and never enters a candidate queue, and nothing here declares the pilot
validated: the summary it produces is partial and its decision is `no-go`.

Skipped when no container runtime answers or Git is missing.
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

import flow_fixtures
from flow_fixtures import PROFILE, RECIPE, UNIT_ID, environment
from git_fixtures import GIT_AVAILABLE, export_tree
from java_fixture import EXPECTED_WINDOWS, MAIN, ROOTS, build_java_fixture
from temporal_analysis.artifacts import ArtifactsRoot
from temporal_analysis.coverage_results import CoverageUnit, cross_check, derive_from_full
from temporal_analysis.csv_contracts import (
    COVERAGE_RESULTS,
    PILOT_RUNS,
    TEMPORAL_SCOPES,
    TOOL_SCOPE_MAPPINGS,
    VALIDATION_RESULTS,
)
from temporal_analysis.git_history import GitRepository
from temporal_analysis.jacoco_adapter import ADAPTER
from temporal_analysis.oci_executor import DockerCli, DockerResult, build_image, is_available
from temporal_analysis.pilot_flow import (
    consolidate_coverage,
    coverage_dataset_rows,
    qualify_coverage,
    run_unit_coverage,
)
from temporal_analysis.pilot_report import diagnose
from temporal_analysis.pilot_summary import write_report
from temporal_analysis.temporal_scopes import mine_unit, scope_rows

DOCKER = DockerCli()
RUNTIME_ANSWERS = GIT_AVAILABLE and is_available(DOCKER)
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
class TestFirstCompleteFlow(unittest.TestCase):
    """One unit, five windows, seven containers, and a partial report that stays `no-go`."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.directory = tempfile.TemporaryDirectory()
        folder = Path(cls.directory.name)
        digest = build_image(
            DOCKER, recipe=RECIPE / "java-coverage.Dockerfile", context=RECIPE,
            tag="tcc-c18-java-coverage:test",
        ).digest
        shas = build_java_fixture(folder / "repo")
        repository = GitRepository(folder / "repo")
        anchor = shas["anchor"]
        scopes = mine_unit(
            repository, unit_id=UNIT_ID, anchor_sha=anchor, language="java", roots=ROOTS
        )
        cls.unit = CoverageUnit(
            unit_id=UNIT_ID,
            language="java",
            anchor_sha=anchor,
            roots=ROOTS,
            known_paths=frozenset(file.path for file in repository.tree_files(anchor)),
            scopes=scopes,
        )
        cls.environment = environment(export_tree(folder / "repo", anchor, folder / "tree"), digest)
        cls.root = ArtifactsRoot(folder / "artifacts")
        cls.docker = CountingDocker(DOCKER)
        cls.qualification = qualify_coverage(
            cls.docker, cls.root, unit=cls.unit, environment=cls.environment, adapter=ADAPTER,
            profile=PROFILE, manifest_path=MANIFEST_NAME, now=NOW,
        )
        cls.consolidation = consolidate_coverage(
            cls.root, unit=cls.unit, qualification=cls.qualification, adapter=ADAPTER,
            profile=PROFILE, environment=cls.environment,
        )
        flow_fixtures.copy_inputs(cls.root)
        cls.manifest = flow_fixtures.locked_manifest(
            cls.root, unit=cls.unit, environment=cls.environment,
            qualification=cls.qualification, consolidation=cls.consolidation,
        )
        flow_fixtures.materialize(cls.root, cls.manifest)
        cls.runs = cls.run_conditions(cls.docker)
        cls.rebuild_datasets()
        cls.diagnostic = diagnose(cls.root, checked_at=NOW)
        cls.projections = write_report(cls.root, cls.diagnostic)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.directory.cleanup()

    @classmethod
    def run_conditions(cls, docker: Any) -> list[Any]:
        return run_unit_coverage(
            docker, cls.root, manifest=cls.manifest, manifest_path=MANIFEST_NAME, unit=cls.unit,
            environment=cls.environment, adapter=ADAPTER, qualification=cls.qualification,
            consolidation=cls.consolidation, now=NOW,
        )

    @classmethod
    def rebuild_datasets(cls) -> None:
        cls.root.write_dataset(TEMPORAL_SCOPES, scope_rows(cls.unit.scopes))
        cls.root.write_dataset(TOOL_SCOPE_MAPPINGS, list(cls.consolidation.rows))
        cls.root.write_dataset(COVERAGE_RESULTS, coverage_dataset_rows(cls.runs))
        cls.root.rebuild_runs_dataset(cls.manifest)

    def results_of(self, window: str) -> tuple[Any, ...]:
        return next(run.results for run in self.runs if run.window == window)

    def test_the_qualification_proved_the_tool_before_any_condition(self) -> None:
        inventory = self.root.read_json(
            self.qualification.inventory_path, "coverage-inventory"
        )

        self.assertEqual(self.qualification.probe_target, f"{MAIN}/Recent.java")
        self.assertEqual(self.qualification.baseline.result["result_status"], "completed")
        self.assertEqual(self.qualification.probe.result["result_status"], "completed")
        self.assertEqual(inventory["anchor_sha"], self.unit.anchor_sha)
        self.assertEqual({file["source_path"] for file in inventory["files"]},
                         EXPECTED_WINDOWS["full"])
        self.assertTrue(all(self.root.file(path).is_file()
                            for path in self.qualification.evidence_paths))

    def test_five_filters_hold_the_classes_of_their_window(self) -> None:
        conditions = {item["window"]: item for item in self.consolidation.conditions}

        classes = {}
        for window, condition in conditions.items():
            text = self.root.file(condition["filter_config_path"]).read_text(encoding="utf-8")
            classes[window] = set(text.split())
            files = {row["source_path"] for row in self.consolidation.rows
                     if row["condition_id"] == condition["condition_id"]}
            self.assertEqual(files, EXPECTED_WINDOWS[window], window)
        self.assertEqual(len(classes), 5)
        for smaller, larger in (("3", "6"), ("6", "9"), ("9", "12"), ("12", "full")):
            self.assertLess(classes[smaller], classes[larger], f"{smaller} in {larger}")

    def test_five_real_executions_left_traceable_records(self) -> None:
        rows = {row["condition_id"]: row for row in self.root.read_dataset(PILOT_RUNS)}

        self.assertEqual(len(self.docker.created), 7)
        self.assertEqual(len(rows), 5)
        for run in self.runs:
            with self.subTest(run.window):
                row = rows[run.condition_id]
                result = self.root.read_json(
                    f"conditions/{run.condition_id}/attempts/attempt-1/result.json", "result"
                )
                self.assertEqual((row["result_status"], row["native_exit_code"]), ("completed", 0))
                self.assertGreater(row["execution_duration_seconds"], 0)
                self.assertTrue(self.root.file(row["result_path"]).is_file())
                self.assertIn(run.raw_artifact_path, result["raw_artifact_paths"])
                self.assertTrue(self.root.file(run.raw_artifact_path).is_file())

    def test_each_run_collected_only_the_classes_of_its_filter(self) -> None:
        for run in self.runs:
            with self.subTest(run.window):
                raw = self.root.file(run.raw_artifact_path).parent
                executed = ADAPTER.read_evidence(
                    raw, PROFILE["run_command"]["expected_artifacts"]
                ).entities
                mapping = self.consolidation.mappings[run.condition_id]
                self.assertTrue(executed <= set(mapping.classes), sorted(executed))
                self.assertEqual({result.source_path for result in run.results},
                                 EXPECTED_WINDOWS[run.window])

    def test_the_result_derived_from_full_equals_every_restricted_run(self) -> None:
        full = self.results_of("full")

        for window in ("3", "6", "9", "12"):
            with self.subTest(window):
                observed = self.results_of(window)
                derived = derive_from_full(full, [item.source_path for item in observed])

                self.assertEqual(cross_check(derived, observed), [])
                self.assertLess(len(derived), len(full))

    def test_the_partial_summary_shows_the_coverage_and_stays_no_go(self) -> None:
        tracks = {(track.language, track.track): track for track in self.diagnostic.tracks}
        others = {key: track.status for key, track in tracks.items() if key != ("java", "coverage")}

        self.assertEqual(self.diagnostic.decision, "no-go")
        self.assertEqual(tracks[("java", "coverage")].status, "validated")
        self.assertEqual(others, dict.fromkeys(others, "blocked"))
        self.assertEqual(len([state for state in self.diagnostic.conditions
                              if state.reason == "not-executed"]), 25)
        self.assertNotIn("invalid", {rule.status for rule in self.diagnostic.rules})
        self.assertEqual([path.name for path in self.projections],
                         ["validation-results.csv", "pilot-summary.md"])
        text = self.root.file("pilot-summary.md").read_text(encoding="utf-8")
        self.assertIn("`no-go`", text)
        self.assertIn("java-general-coverage-jacoco-full", text)
        self.assertEqual(len(self.root.read_dataset(VALIDATION_RESULTS)),
                         len(self.diagnostic.rules))

    def test_a_resumed_flow_does_not_call_jacoco_again(self) -> None:
        sealed = {
            path: path.read_bytes()
            for path in sorted(self.root.path.rglob("result.json"))
        }
        resumed = CountingDocker(DOCKER)

        runs = self.run_conditions(resumed)

        self.assertEqual(resumed.created, [])
        self.assertEqual([run.attempt.action for run in runs], ["reuse-result"] * 5)
        self.assertEqual([run.rows for run in runs], [run.rows for run in self.runs])
        self.assertEqual({path: path.read_bytes() for path in sealed}, sealed)
        self.rebuild_datasets()
        self.assertEqual(
            len(self.root.read_dataset(COVERAGE_RESULTS)), len(coverage_dataset_rows(self.runs))
        )


if __name__ == "__main__":
    unittest.main()
