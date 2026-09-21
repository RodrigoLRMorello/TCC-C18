"""The JaCoCo adapter against the real tools: the Java fixture runs in its OCI environment.

Skipped when no container runtime answers or Git is missing. The containers have no network;
the image build downloads the pinned jars once, as the recipe declares.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

TESTS_ROOT = Path(__file__).resolve().parent
PACKAGE_ROOT = TESTS_ROOT.parent
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(TESTS_ROOT))

from git_fixtures import GIT_AVAILABLE, export_tree
from java_fixture import EXPECTED_WINDOWS, MAIN, ROOTS, build_java_fixture
from temporal_analysis import jacoco_adapter as jacoco
from temporal_analysis.artifacts import ArtifactsRoot
from temporal_analysis.coverage_results import (
    ConditionContext,
    FileCoverage,
    check_suite_passed,
    coverage_rows,
    suite_summary,
)
from temporal_analysis.csv_contracts import COVERAGE_RESULTS
from temporal_analysis.csv_documents import serialize_csv
from temporal_analysis.document_rules import load_checked_document
from temporal_analysis.git_history import GitRepository
from temporal_analysis.oci_executor import (
    DockerCli,
    ExecutionOutcome,
    ExecutionRequest,
    build_image,
    execute,
    is_available,
    preserve_execution,
)
from temporal_analysis.temporal_scopes import mine_unit

JAVA = TESTS_ROOT / "fixtures" / "java-coverage"
RECIPE = JAVA / "recipe"
PROFILE = load_checked_document(JAVA / "jacoco-tool-profile.json", "tool-profile")
ENVIRONMENT = {"user": "1000:1000", "network": "none", "locale": "C.UTF-8", "timezone": "UTC"}
DOCKER = DockerCli()
RUNTIME_ANSWERS = GIT_AVAILABLE and is_available(DOCKER)
NATIVE_BASELINE = JAVA / "native" / "baseline" / "jacoco.xml"


@unittest.skipUnless(RUNTIME_ANSWERS, "no container runtime answers, or Git is missing")
class TestJacocoOnTheJavaFixture(unittest.TestCase):
    """Baseline, restricted probe and one window run of the fixture, each in its own container."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.directory = tempfile.TemporaryDirectory()
        folder = Path(cls.directory.name)
        cls.digest = build_image(
            DOCKER, recipe=RECIPE / "java-coverage.Dockerfile", context=RECIPE,
            tag="tcc-c18-java-coverage:test",
        ).digest
        shas = build_java_fixture(folder / "repo")
        repository = GitRepository(folder / "repo")
        cls.anchor = shas["anchor"]
        cls.scopes = mine_unit(
            repository, unit_id="java-general", anchor_sha=cls.anchor, language="java", roots=ROOTS
        )
        cls.known = frozenset(file.path for file in repository.tree_files(cls.anchor))
        cls.tree = export_tree(folder / "repo", cls.anchor, folder / "tree")
        cls.root = ArtifactsRoot(folder / "artifacts")
        cls.version = cls.run_command("version", PROFILE["install_command"], folder / "version")
        cls.run_baseline()
        cls.run_probe()
        cls.run_window("9")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.directory.cleanup()

    @classmethod
    def run_command(
        cls, name: str, command: Any, output: Path, filter_file: Path | None = None
    ) -> ExecutionOutcome:
        return execute(DOCKER, ExecutionRequest(
            container_name=f"tcc-c18-t07-{name}",
            image_digest=cls.digest,
            command=command,
            environment=ENVIRONMENT,
            repository=cls.tree,
            output_folder=output,
            filter_file=filter_file,
        ))

    @classmethod
    def attempt(cls, subject: str, stage: str) -> Path:
        key = {"language": "java", "candidate_rank": 1, "qualification_subject": subject,
               "stage": stage}
        return cls.root.qualification_attempt(key, 1)

    @classmethod
    def run_baseline(cls) -> None:
        attempt = cls.attempt("general", "coverage")
        cls.baseline = cls.run_command("baseline", PROFILE["baseline_command"], attempt / "raw")
        cls.baseline_receipt = preserve_execution(cls.root, attempt, cls.baseline)
        report = jacoco.parse_report((attempt / "raw" / "jacoco.xml").read_bytes())
        cls.class_map = jacoco.map_classes(
            report, roots=ROOTS.production, known_paths=cls.known,
            production_paths=cls.scopes.windows["full"],
        )
        cls.inventory = jacoco.baseline_inventory(
            report, cls.class_map, roots=ROOTS.production, known_paths=cls.known,
            unit_id="java-general", anchor_sha=cls.anchor, tool_version=PROFILE["tool_version"],
            raw_artifact_path=cls.root.relative(attempt / "raw" / "jacoco.xml"),
        )
        cls.root.write_json(
            cls.root.relative(attempt / "coverage-inventory.json"), cls.inventory,
            "coverage-inventory",
        )

    @classmethod
    def run_probe(cls) -> None:
        cls.target = jacoco.probe_target(cls.scopes, cls.inventory)
        attempt = cls.attempt("general", "scope-mapping")
        cls.probe_mapping = jacoco.map_window(cls.class_map, [cls.target])
        filter_path = cls.root.write_text(
            cls.root.relative(attempt / "filter.txt"), cls.probe_mapping.filter_text
        )
        cls.probe = cls.run_command(
            "probe", PROFILE["restricted_probe_command"], attempt / "raw", filter_path
        )
        preserve_execution(cls.root, attempt, cls.probe)
        cls.probe_results = cls.normalize(attempt / "raw", cls.probe_mapping, filter_path)

    @classmethod
    def run_window(cls, window: str) -> None:
        condition = f"java-general-coverage-jacoco-{window}m"
        attempt = cls.root.condition_attempt(condition, 1)
        cls.window_mapping = jacoco.map_window(cls.class_map, cls.scopes.windows[window])
        filter_path = cls.root.write_text(
            f"filters/{condition}.txt", cls.window_mapping.filter_text
        )
        cls.window_run = cls.run_command(
            "window", PROFILE["run_command"], attempt / "raw", filter_path
        )
        preserve_execution(cls.root, attempt, cls.window_run)
        cls.window_results = cls.normalize(attempt / "raw", cls.window_mapping, filter_path)
        cls.window_context = ConditionContext(
            condition, 1, "java-general", "java", "jacoco", PROFILE["tool_version"], cls.anchor,
            window,
        )
        cls.window_raw = cls.root.relative(attempt / "raw" / "jacoco.xml")

    @classmethod
    def normalize(
        cls, raw: Path, mapping: jacoco.WindowMapping, filter_path: Path
    ) -> list[FileCoverage]:
        jacoco.check_filter(filter_path.read_bytes(), mapping)
        return jacoco.normalize_run(
            jacoco.parse_report((raw / "jacoco.xml").read_bytes()),
            jacoco.parse_execinfo((raw / "execinfo.txt").read_text(encoding="utf-8")),
            mapping,
            cls.inventory,
            roots=ROOTS.production,
            known_paths=cls.known,
        )

    def test_the_installed_jacoco_is_the_pinned_version(self) -> None:
        self.assertEqual(self.version.native_exit_code, 0)
        jacoco.check_tool_version(self.version.stdout, PROFILE["tool_version"])

    def test_the_baseline_runs_the_whole_suite_and_passes(self) -> None:
        raw = self.attempt("general", "coverage") / "raw"

        summary = suite_summary(path.read_bytes() for path in raw.glob("junit/*.xml"))

        expected = PROFILE["baseline_command"]["expected_exit_codes"]
        self.assertIn(self.baseline.native_exit_code, expected)
        for artifact in PROFILE["baseline_command"]["expected_artifacts"]:
            self.assertTrue((raw / artifact).is_file(), artifact)
        self.assertEqual(summary.tests, 7)
        check_suite_passed(summary)

    def test_the_baseline_reproduces_the_offline_example(self) -> None:
        example = jacoco.parse_report(NATIVE_BASELINE.read_bytes())
        example_map = jacoco.map_classes(
            example, roots=ROOTS.production, known_paths=self.known,
            production_paths=self.scopes.windows["full"],
        )
        example_inventory = jacoco.baseline_inventory(
            example, example_map, roots=ROOTS.production, known_paths=self.known,
            unit_id="java-general", anchor_sha=self.anchor, tool_version="0.8.15",
            raw_artifact_path=self.inventory["raw_artifact_path"],
        )

        self.assertEqual(example_map, self.class_map)
        self.assertEqual(example_inventory, self.inventory)

    def test_the_probe_collects_only_the_smallest_covered_file_of_three_months(self) -> None:
        raw = self.attempt("general", "scope-mapping") / "raw"
        executed = jacoco.parse_execinfo((raw / "execinfo.txt").read_text(encoding="utf-8"))

        self.assertEqual(self.target, f"{MAIN}/Recent.java")
        self.assertEqual(executed, {"fixture.Recent"})
        self.assertEqual(self.probe_results, [FileCoverage(self.target, "reported", 1, 1, 0, 0)])
        self.assertIn("includes=fixture.Recent", self.probe.stdout)

    def test_a_window_run_counts_nested_classes_once_and_partial_lines_as_covered(self) -> None:
        results = {result.source_path: result for result in self.window_results}

        self.assertEqual(set(results), EXPECTED_WINDOWS["9"])
        self.assertEqual((results[f"{MAIN}/Outer.java"].eligible_lines,
                          results[f"{MAIN}/Outer.java"].covered_lines), (10, 10))
        partial = results[f"{MAIN}/Partial.java"]
        self.assertEqual((partial.covered_lines, partial.eligible_branches,
                          partial.covered_branches), (1, 2, 1))
        self.assertEqual(results[f"{MAIN}/Tiny.java"].covered_lines, 0)
        rows = coverage_rows(self.window_context, self.window_results, self.window_raw)
        serialize_csv(COVERAGE_RESULTS, rows)

    def test_the_native_artifacts_and_receipts_are_preserved(self) -> None:
        for attempt in (self.attempt("general", "coverage"),
                        self.attempt("general", "scope-mapping"),
                        self.root.condition_attempt("java-general-coverage-jacoco-9m", 1)):
            with self.subTest(attempt.name):
                receipt = self.root.read_json(
                    self.root.relative(attempt / "native-exit.json"), "native-exit"
                )
                self.assertIn(
                    self.root.relative(attempt / "raw" / "jacoco.exec"), receipt["output_paths"]
                )
                self.assertTrue((attempt / "stdout.log").is_file())


if __name__ == "__main__":
    unittest.main()
