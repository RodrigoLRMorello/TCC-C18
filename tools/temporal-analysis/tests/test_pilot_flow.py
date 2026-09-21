"""Tests of the flow services against a simulated container, without Docker and without Git.

The simulator answers like the container of the Java fixture: every run is derived from the
baseline report that fixture preserved, keeping only the classes of the filter it was given.
That proves the wiring of the services, their records and their recovery; the pinned tool
itself is proved by the integration test that runs the real containers.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
import xml.etree.ElementTree as ElementTree
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

TESTS_ROOT = Path(__file__).resolve().parent
PACKAGE_ROOT = TESTS_ROOT.parent
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(TESTS_ROOT))

import flow_fixtures
from flow_fixtures import JAVA, PROFILE, UNIT_ID, environment, java_unit
from java_fixture import MAIN
from temporal_analysis.artifacts import ArtifactsRoot
from temporal_analysis.coverage_results import (
    CoverageError,
    FileCoverage,
    cross_check,
    derive_from_full,
)
from temporal_analysis.csv_contracts import COVERAGE_RESULTS, TEMPORAL_SCOPES, TOOL_SCOPE_MAPPINGS
from temporal_analysis.jacoco_adapter import ADAPTER
from temporal_analysis.oci_executor import FILTER_PATH, OUTPUT_PATH, DockerResult
from temporal_analysis.pilot_flow import (
    FlowError,
    check_probe,
    consolidate_coverage,
    coverage_dataset_rows,
    qualify_coverage,
    run_unit_coverage,
)
from temporal_analysis.pilot_report import diagnose
from temporal_analysis.pilot_summary import write_report
from temporal_analysis.temporal_scopes import scope_rows

DIGEST = "sha256:" + "a" * 64
ANCHOR_SHA = "b" * 40
MANIFEST_NAME = "manifest.locked.json"
NOW = datetime(2026, 9, 21, 12, 0, tzinfo=timezone.utc)
STATE = "2026-09-21T11:00:00.000000000Z|2026-09-21T11:00:12.500000000Z|{}"
PROLOG = (
    b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    b'<!DOCTYPE report PUBLIC "-//JACOCO//DTD Report 1.1//EN" "report.dtd">'
)
BASELINE = (JAVA / "native" / "baseline" / "jacoco.xml").read_bytes()
SUITE = (JAVA / "native" / "baseline" / "TEST-junit-jupiter.xml").read_bytes()
FAILED_SUITE = b'<testsuite name="JUnit Jupiter" tests="7" skipped="0" failures="1" errors="0"/>'


def restricted(classes: frozenset[str] | None) -> tuple[bytes, list[str]]:
    """The baseline report with only the classes of the filter, as the agent would collect it."""
    report = ElementTree.fromstring(BASELINE)
    executed = []
    for package in report.findall("package"):
        names = []
        for element in list(package.findall("class")):
            name = element.get("name", "").replace("/", ".")
            if classes is not None and name not in classes:
                package.remove(element)
                continue
            names.append(element.get("sourcefilename"))
            if _covered(element):
                executed.append(name)
        for element in list(package.findall("sourcefile")):
            if element.get("name") not in names:
                package.remove(element)
    return PROLOG + ElementTree.tostring(report), sorted(executed)


def execinfo(names: list[str]) -> str:
    """A listing of `jacococli execinfo`: one row per class with execution data."""
    rows = [
        f"{index:016x}    1 of   6   {name.replace('.', '/')}"
        for index, name in enumerate(names, 1)
    ]
    header = ["[INFO] Loading exec file /workspace/output/jacoco.exec.",
              "CLASS ID         HITS/PROBES   CLASS NAME"]
    return "\n".join(header + rows) + "\n"


def _covered(element: ElementTree.Element) -> bool:
    return any(
        counter.get("type") == "LINE" and counter.get("covered", "0") != "0"
        for counter in element.findall("counter")
    )


def _mount(arguments: list[str], target: str) -> str | None:
    mount = next((item for item in arguments if item.startswith("type=bind") and target in item),
                 None)
    return None if mount is None else mount.split("source=", 1)[1].split(",", 1)[0]


class SimulatedDocker:
    """A container runtime that produces the artifacts of the fixture, restricted by the filter."""

    def __init__(self, *, exit_code: int = 0, suite: bytes = SUITE,
                 artifacts: tuple[str, ...] | None = None, running: bool = False) -> None:
        self.calls: list[list[str]] = []
        self.filters: list[frozenset[str] | None] = []
        self.exit_code = exit_code
        self.suite = suite
        self.artifacts = artifacts
        self.running = running
        self.pending: tuple[Path, frozenset[str] | None] | None = None

    def __call__(self, arguments: list[str], timeout: float | None = None) -> DockerResult:
        self.calls.append(list(arguments))
        if arguments[0] == "create":
            source = _mount(arguments, FILTER_PATH)
            classes = None if source is None else frozenset(
                Path(source).read_text(encoding="utf-8").split()
            )
            self.filters.append(classes)
            self.pending = (Path(_mount(arguments, OUTPUT_PATH) or ""), classes)
        elif arguments[0] == "start" and self.pending is not None:
            self.write(*self.pending)
        elif arguments[0] == "inspect" and "{{.State.Running}}" in arguments:
            return DockerResult(0, "true" if self.running else "false")
        elif arguments[0] == "inspect":
            return DockerResult(0, STATE.format(self.exit_code))
        elif arguments[0] == "logs":
            classes = (self.pending or (None, None))[1]
            return DockerResult(0, f"includes={':'.join(sorted(classes or []))}\n", "")
        return DockerResult(0)

    def write(self, output: Path, classes: frozenset[str] | None) -> None:
        report, executed = restricted(classes)
        contents = {
            "jacoco.xml": report,
            "execinfo.txt": execinfo(executed).encode("utf-8"),
            "jacoco.exec": b"fixture\n",
            "junit/TEST-junit-jupiter.xml": self.suite,
        }
        names = self.artifacts if self.artifacts is not None else tuple(contents)
        for name in names:
            path = output / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(contents[name])

    def created(self) -> list[str]:
        return [call[call.index("--name") + 1] for call in self.calls if call[0] == "create"]


class FlowTestCase(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.root = ArtifactsRoot(self.folder / "artifacts")
        self.root.path.mkdir(parents=True)
        tree = self.folder / "tree"
        (tree / MAIN).mkdir(parents=True)
        (tree / MAIN / "Recent.java").write_text("fixture\n", encoding="utf-8")
        self.unit = java_unit(ANCHOR_SHA)
        self.environment = environment(tree, DIGEST)

    def qualify(self, docker: SimulatedDocker) -> Any:
        return qualify_coverage(
            docker, self.root, unit=self.unit, environment=self.environment, adapter=ADAPTER,
            profile=PROFILE, manifest_path=MANIFEST_NAME, now=NOW,
        )

    def consolidate(self, qualification: Any) -> Any:
        return consolidate_coverage(
            self.root, unit=self.unit, qualification=qualification, adapter=ADAPTER,
            profile=PROFILE, environment=self.environment,
        )

    def prepared(self, docker: SimulatedDocker | None = None) -> tuple[Any, Any, Any]:
        """Qualify, consolidate and lock the manifest, so that conditions can run."""
        docker = docker or SimulatedDocker()
        qualification = self.qualify(docker)
        consolidation = self.consolidate(qualification)
        flow_fixtures.copy_inputs(self.root)
        manifest = flow_fixtures.locked_manifest(
            self.root, unit=self.unit, environment=self.environment,
            qualification=qualification, consolidation=consolidation,
        )
        flow_fixtures.materialize(self.root, manifest)
        return qualification, consolidation, manifest

    def run_conditions(self, docker: SimulatedDocker, prepared: tuple[Any, Any, Any]) -> list[Any]:
        qualification, consolidation, manifest = prepared
        return run_unit_coverage(
            docker, self.root, manifest=manifest, manifest_path=MANIFEST_NAME, unit=self.unit,
            environment=self.environment, adapter=ADAPTER, qualification=qualification,
            consolidation=consolidation, now=NOW,
        )

    def attempt_of(self, condition_id: str, number: int = 1) -> Path:
        return self.root.condition_attempt(condition_id, number)

    def read(self, path: Path, schema: str) -> Any:
        return self.root.read_json(self.root.relative(path), schema)


class TestQualification(FlowTestCase):
    def test_the_baseline_records_its_attempt_and_preserves_the_inventory(self) -> None:
        docker = SimulatedDocker()

        qualification = self.qualify(docker)

        folder = self.root.qualification_attempt(self.unit.qualification_key("coverage"), 1)
        attempt = self.read(folder / "attempt.json", "attempt")
        result = self.read(folder / "result.json", "result")
        self.assertEqual(attempt["qualification_key"]["stage"], "coverage")
        self.assertIsNone(attempt["filter_config_path"])
        self.assertEqual(attempt["image_digest"], DIGEST)
        self.assertEqual(attempt["container_name"], "tcc-c18-java-1-general-coverage-attempt-1")
        self.assertEqual(result["result_status"], "completed")
        self.assertEqual(result["execution_duration_seconds"], 12.5)
        self.assertEqual(qualification.inventory_path, f"inventories/{UNIT_ID}/coverage.json")
        inventory = self.read(self.root.file(qualification.inventory_path), "coverage-inventory")
        self.assertEqual(inventory["anchor_sha"], ANCHOR_SHA)
        self.assertEqual(len(inventory["files"]), 10)

    def test_the_probe_restricts_the_run_to_the_smallest_covered_file(self) -> None:
        docker = SimulatedDocker()

        qualification = self.qualify(docker)

        folder = self.root.qualification_attempt(self.unit.qualification_key("scope-mapping"), 1)
        attempt = self.read(folder / "attempt.json", "attempt")
        self.assertEqual(qualification.probe_target, f"{MAIN}/Recent.java")
        self.assertEqual(attempt["filter_config_path"], self.root.relative(folder / "filter.txt"))
        self.assertEqual((folder / "filter.txt").read_bytes(), b"fixture.Recent\n")
        self.assertEqual(docker.filters, [None, frozenset({"fixture.Recent"})])
        self.assertEqual(
            qualification.probe_results,
            (FileCoverage(f"{MAIN}/Recent.java", "reported", 1, 1, 0, 0),),
        )
        self.assertIn(qualification.inventory_path, qualification.evidence_paths)

    def test_a_probe_that_disagrees_with_the_baseline_stops_the_flow(self) -> None:
        inventory = {"files": [{"source_path": "a.java", "eligible_line_numbers": [1, 2],
                                "covered_line_numbers": [1]}]}

        check_probe("a.java", [FileCoverage("a.java", "reported", 2, 1)], inventory)
        for measured in (FileCoverage("a.java", "reported", 2, 0),
                         FileCoverage("a.java", "reported", 1, 1),
                         FileCoverage("b.java", "reported", 2, 1)):
            with self.subTest(measured), self.assertRaises(FlowError):
                check_probe("a.java", [measured], inventory)

    def test_a_suite_that_fails_is_a_tool_failure_and_stops_the_flow(self) -> None:
        docker = SimulatedDocker(suite=FAILED_SUITE)

        with self.assertRaises(FlowError):
            self.qualify(docker)

        folder = self.root.qualification_attempt(self.unit.qualification_key("coverage"), 1)
        result = self.read(folder / "result.json", "result")
        self.assertEqual(result["result_status"], "failed-tool")
        self.assertEqual(result["reason_code"], "suite-failed")
        self.assertEqual(len(docker.created()), 1)

    def test_an_unexpected_exit_code_is_a_tool_failure(self) -> None:
        docker = SimulatedDocker(exit_code=2)

        with self.assertRaises(FlowError):
            self.qualify(docker)

        folder = self.root.qualification_attempt(self.unit.qualification_key("coverage"), 1)
        result = self.read(folder / "result.json", "result")
        self.assertEqual((result["result_status"], result["native_exit_code"]), ("failed-tool", 2))
        self.assertEqual(result["reason_code"], "unexpected-exit-code")

    def test_a_missing_declared_output_invalidates_the_attempt(self) -> None:
        docker = SimulatedDocker(artifacts=("jacoco.xml", "jacoco.exec"))

        with self.assertRaises(FlowError):
            self.qualify(docker)

        folder = self.root.qualification_attempt(self.unit.qualification_key("coverage"), 1)
        result = self.read(folder / "result.json", "result")
        self.assertEqual((result["result_status"], result["reason_code"]),
                         ("invalid", "missing-output"))
        self.assertIn("execinfo.txt", result["message"])


class TestConsolidation(FlowTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.qualification = self.qualify(SimulatedDocker())
        self.consolidation = self.consolidate(self.qualification)

    def test_the_five_filters_are_materialized_and_nested(self) -> None:
        filters = {
            window: self.root.file(f"filters/java-general-coverage-jacoco-{_suffix(window)}.txt")
            for window in ("full", "12", "9", "6", "3")
        }
        classes = {window: set(path.read_text(encoding="utf-8").split())
                   for window, path in filters.items()}

        for smaller, larger in (("3", "6"), ("6", "9"), ("9", "12"), ("12", "full")):
            self.assertLess(classes[smaller], classes[larger], f"{smaller} in {larger}")
        self.assertEqual(classes["3"], {"fixture.Counter", "fixture.Recent", "fixture.Tiny"})
        self.assertIn("fixture.Outer$1", classes["full"])
        self.assertTrue(all(path.read_bytes().endswith(b"\n") for path in filters.values()))

    def test_the_conditions_point_at_the_preserved_evidence(self) -> None:
        conditions = {item["window"]: item for item in self.consolidation.conditions}

        self.assertEqual(len(conditions), 5)
        for window, condition in conditions.items():
            with self.subTest(window):
                self.assertEqual(condition["tool_version"], PROFILE["tool_version"])
                self.assertEqual(condition["command"], PROFILE["run_command"])
                self.assertEqual(condition["inventory_path"], self.qualification.inventory_path)
                for name in ("mapping_path", "filter_config_path", "inventory_path"):
                    self.assertTrue(self.root.file(condition[name]).is_file(), name)
        self.assertEqual(conditions["3"]["condition_id"], "java-general-coverage-jacoco-3m")
        self.assertEqual(conditions["full"]["condition_id"], "java-general-coverage-jacoco-full")

    def test_the_unit_keeps_its_scopes_and_its_mapping_as_evidence(self) -> None:
        prepared = self.consolidation.prepared_unit

        scopes = self.root.file(prepared["scopes_path"]).read_text(encoding="utf-8")
        mapping = self.root.file(prepared["mapping_path"]).read_text(encoding="utf-8")
        self.assertEqual(scopes.splitlines()[0], ",".join(TEMPORAL_SCOPES.header))
        self.assertEqual(mapping.splitlines()[0], ",".join(TOOL_SCOPE_MAPPINGS.header))
        self.assertEqual(len(mapping.splitlines()) - 1, len(self.consolidation.rows))
        self.assertEqual(
            len(scopes.splitlines()) - 1, len(scope_rows(self.unit.scopes))
        )
        self.assertTrue(self.root.file(prepared["evidence_path"]).is_file())

    def test_a_repeated_consolidation_writes_the_same_bytes(self) -> None:
        before = {path: path.read_bytes() for path in sorted(self.root.path.rglob("*"))
                  if path.is_file()}

        again = self.consolidate(self.qualification)

        after = {path: path.read_bytes() for path in sorted(self.root.path.rglob("*"))
                 if path.is_file()}
        self.assertEqual(before, after)
        self.assertEqual(again.conditions, self.consolidation.conditions)


class TestConditions(FlowTestCase):
    def test_every_window_runs_once_and_seals_its_result(self) -> None:
        docker = SimulatedDocker()
        prepared = self.prepared(docker)

        runs = self.run_conditions(docker, prepared)

        self.assertEqual([run.window for run in runs], ["full", "3", "6", "9", "12"])
        self.assertTrue(all(run.ran_tool for run in runs))
        for run in runs:
            with self.subTest(run.window):
                result = self.read(self.attempt_of(run.condition_id) / "result.json", "result")
                self.assertEqual(result["result_status"], "completed")
                self.assertIn(run.raw_artifact_path, result["raw_artifact_paths"])
                self.assertEqual({row["raw_artifact_path"] for row in run.rows},
                                 {run.raw_artifact_path})
        self.assertEqual(len(docker.created()), 7)

    def test_a_resumed_flow_reuses_the_results_without_a_container(self) -> None:
        docker = SimulatedDocker()
        prepared = self.prepared(docker)
        first = self.run_conditions(docker, prepared)
        sealed = {run.condition_id: (self.attempt_of(run.condition_id) / "result.json")
                  .read_bytes() for run in first}

        resumed = SimulatedDocker()
        again = self.run_conditions(resumed, prepared)

        self.assertEqual(resumed.created(), [])
        self.assertEqual([run.attempt.action for run in again], ["reuse-result"] * 5)
        self.assertFalse(any(run.ran_tool for run in again))
        self.assertEqual([run.rows for run in again], [run.rows for run in first])
        for run in again:
            path = self.attempt_of(run.condition_id) / "result.json"
            self.assertEqual(path.read_bytes(), sealed[run.condition_id])

    def test_an_interrupted_attempt_is_normalized_from_its_preserved_outputs(self) -> None:
        docker = SimulatedDocker()
        prepared = self.prepared(docker)
        runs = self.run_conditions(docker, prepared)
        folder = self.attempt_of(runs[0].condition_id)
        (folder / "result.json").unlink()

        resumed = SimulatedDocker()
        again = self.run_conditions(resumed, prepared)

        self.assertEqual(resumed.created(), [])
        self.assertEqual(again[0].attempt.action, "normalize-outputs")
        self.assertEqual(again[0].results, runs[0].results)
        self.assertEqual(self.read(folder / "result.json", "result")["result_status"], "completed")

    def test_an_attempt_without_a_receipt_is_sealed_as_a_technical_failure(self) -> None:
        docker = SimulatedDocker()
        prepared = self.prepared(docker)
        runs = self.run_conditions(docker, prepared)
        folder = self.attempt_of(runs[0].condition_id)
        (folder / "result.json").unlink()
        (folder / "native-exit.json").unlink()

        again = self.run_conditions(SimulatedDocker(), prepared)

        result = self.read(folder / "result.json", "result")
        self.assertEqual(again[0].attempt.action, "seal-failed-technical")
        self.assertEqual((result["result_status"], result["reason_code"]),
                         ("failed-technical", "no-receipt"))
        self.assertIsNone(result["native_exit_code"])
        self.assertEqual(again[0].rows, ())

    def test_an_attempt_whose_container_still_runs_stops_the_flow(self) -> None:
        docker = SimulatedDocker()
        prepared = self.prepared(docker)
        runs = self.run_conditions(docker, prepared)
        folder = self.attempt_of(runs[0].condition_id)
        (folder / "result.json").unlink()
        (folder / "native-exit.json").unlink()

        active = SimulatedDocker(running=True)
        with self.assertRaises(FlowError) as context:
            self.run_conditions(active, prepared)

        self.assertIn("still running", str(context.exception))
        self.assertEqual(active.created(), [])
        self.assertFalse((folder / "result.json").exists())

    def test_a_filter_changed_after_the_manifest_invalidates_the_condition(self) -> None:
        docker = SimulatedDocker()
        prepared = self.prepared(docker)
        condition = next(item for item in prepared[1].conditions if item["window"] == "3")
        self.root.file(condition["filter_config_path"]).write_text(
            "fixture.Recent\n", encoding="utf-8"
        )

        runs = self.run_conditions(docker, prepared)

        result = self.read(self.attempt_of(condition["condition_id"]) / "result.json", "result")
        self.assertEqual((result["result_status"], result["reason_code"]),
                         ("invalid", "filter-mismatch"))
        self.assertEqual(next(run.rows for run in runs if run.window == "3"), ())

    def test_a_condition_whose_suite_fails_is_a_tool_failure(self) -> None:
        prepared = self.prepared(SimulatedDocker())

        runs = self.run_conditions(SimulatedDocker(suite=FAILED_SUITE), prepared)

        for run in runs:
            with self.subTest(run.window):
                result = self.read(self.attempt_of(run.condition_id) / "result.json", "result")
                self.assertEqual((result["result_status"], result["reason_code"]),
                                 ("failed-tool", "suite-failed"))
        self.assertEqual(coverage_dataset_rows(runs), [])

    def test_a_run_that_leaves_the_filter_invalidates_the_condition(self) -> None:
        docker = SimulatedDocker()
        prepared = self.prepared(docker)
        wider = SimulatedDocker()
        wider.write = lambda output, classes: SimulatedDocker.write(wider, output, None)

        runs = self.run_conditions(wider, prepared)

        restricted_run = next(run for run in runs if run.window == "3")
        result = self.read(self.attempt_of(restricted_run.condition_id) / "result.json", "result")
        self.assertEqual(result["result_status"], "invalid")
        self.assertEqual(result["reason_code"], "filter-not-applied")
        self.assertEqual(restricted_run.rows, ())


class TestCrossCheck(FlowTestCase):
    def test_the_view_derived_from_full_equals_every_restricted_run(self) -> None:
        docker = SimulatedDocker()
        prepared = self.prepared(docker)

        runs = {run.window: run for run in self.run_conditions(docker, prepared)}

        full = runs["full"].results
        for window in ("3", "6", "9", "12"):
            with self.subTest(window):
                paths = [result.source_path for result in runs[window].results]
                derived = derive_from_full(full, paths)
                self.assertEqual(cross_check(derived, runs[window].results), [])
                self.assertLess(len(derived), len(full))

    def test_a_difference_in_any_counter_is_reported(self) -> None:
        derived = [FileCoverage("a.java", "reported", 10, 5, 4, 2)]
        changed = [FileCoverage("a.java", "reported", 10, 6, 4, 2)]

        differences = cross_check(derived, changed)

        self.assertEqual(len(differences), 3, differences)
        self.assertIn("covered_lines is 6", differences[0])
        self.assertIn("missed_lines", differences[1])
        self.assertIn("line_coverage", differences[2])

    def test_a_file_of_one_side_only_is_reported_and_the_status_is_not_compared(self) -> None:
        derived = [FileCoverage("a.java", "validated-zero", 10, 0),
                   FileCoverage("b.java", "reported", 1, 1)]
        observed = [FileCoverage("a.java", "reported", 10, 0)]

        self.assertEqual(cross_check(derived, observed), ["b.java is only in the derived view"])
        self.assertEqual(cross_check(observed, derived), ["b.java is only in the restricted run"])

    def test_a_window_the_full_result_does_not_cover_cannot_be_derived(self) -> None:
        full = [FileCoverage("a.java", "reported", 10, 5)]

        with self.assertRaises(CoverageError) as context:
            derive_from_full(full, ["a.java", "b.java"])

        self.assertEqual(context.exception.code, "missing-file")


class TestPartialReport(FlowTestCase):
    def test_the_summary_shows_the_coverage_available_and_stays_no_go(self) -> None:
        docker = SimulatedDocker()
        prepared = self.prepared(docker)
        manifest = prepared[2]

        runs = self.run_conditions(docker, prepared)
        self.root.write_dataset(TEMPORAL_SCOPES, scope_rows(self.unit.scopes))
        self.root.write_dataset(TOOL_SCOPE_MAPPINGS, list(prepared[1].rows))
        self.root.write_dataset(COVERAGE_RESULTS, coverage_dataset_rows(runs))
        self.root.rebuild_runs_dataset(manifest)
        diagnostic = diagnose(self.root, checked_at=NOW)
        write_report(self.root, diagnostic)

        summary = self.root.file("pilot-summary.md").read_text(encoding="utf-8")
        coverage = self.root.read_dataset(COVERAGE_RESULTS)
        tracks = {(track.language, track.track): track for track in diagnostic.tracks}
        others = {key: track.status for key, track in tracks.items() if key != ("java", "coverage")}
        executed = [state for state in diagnostic.conditions if state.status == "valid"]
        self.assertEqual(diagnostic.decision, "no-go")
        self.assertEqual(len(diagnostic.conditions), 30)
        self.assertEqual([state.condition_id for state in executed],
                         [run.condition_id for run in runs])
        self.assertEqual(len([state for state in diagnostic.conditions
                              if state.reason == "not-executed"]), 25)
        self.assertEqual(tracks[("java", "coverage")].valid_conditions, 5)
        self.assertEqual(tracks[("java", "coverage")].status, "validated")
        self.assertEqual(others, dict.fromkeys(others, "blocked"))
        self.assertNotIn("invalid", {rule.status for rule in diagnostic.rules})
        self.assertEqual(len(coverage), sum(len(run.results) for run in runs))
        self.assertEqual(len(coverage), 28)
        self.assertIn("| `java-general` | full | 10 | 24 | 19 |", summary)
        self.assertIn("| `java-general` | 3 | 3 | 7 | 5 |", summary)
        self.assertIn("java-general-coverage-jacoco-3m", summary)
        self.assertIn("`no-go`", summary)


def _suffix(window: str) -> str:
    return window if window == "full" else f"{window}m"


if __name__ == "__main__":
    unittest.main()
