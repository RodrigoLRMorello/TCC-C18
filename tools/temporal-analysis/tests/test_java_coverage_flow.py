from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from temporal_analysis.artifacts import ArtifactStore
from temporal_analysis.csv_contracts import read_csv_records
from temporal_analysis.jacoco import JACOCO_VERSION, jacoco_maven_command, read_jacoco_filter
from temporal_analysis.java_coverage_flow import (
    JavaCoverageCondition,
    JavaCoverageFlow,
    OciExecutor,
    derive_jacoco_coverage_from_full,
    qualify_java_coverage,
)
from temporal_analysis.oci_executor import DockerOciExecutor, NativeExecution, OciEnvironment
from temporal_analysis.report import TRACK_COMBINATIONS


FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "jacoco-java"
FULL_REPORT = FIXTURE_ROOT / "native-jacoco-0.8.16-full.xml"
RESTRICTED_REPORT = FIXTURE_ROOT / "native-jacoco-0.8.16-restricted.xml"
SOURCE_ROOTS = ("src/main/java",)
SOURCE_PATHS = (
    "src/main/java/example/Selected.java",
    "src/main/java/example/Unselected.java",
)
ANCHOR_SHA = "a" * 40
CHECKED_AT = datetime(2026, 9, 13, 12, 0, tzinfo=timezone.utc)
WINDOWS = ("full", "3", "6", "9", "12")


def docker_is_available() -> bool:
    try:
        completed = subprocess.run(
            ["docker", "version", "--format", "{{.Server.Os}}"],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False
    return completed.returncode == 0 and completed.stdout.strip() == "linux"


class FixtureOciExecutor:
    """Test-only executor that preserves the versioned native XML fixtures."""

    def __init__(self) -> None:
        self.calls = 0

    def execute(
        self,
        *,
        artifacts: ArtifactStore,
        attempt_path: str,
        checkout_path: Path,
        environment: OciEnvironment,
    ) -> NativeExecution:
        del checkout_path, environment
        self.calls += 1
        report = FULL_REPORT if "-full/" in attempt_path else RESTRICTED_REPORT
        artifacts.write_immutable_file(f"{attempt_path}/raw/jacoco.xml", report)
        attempt = artifacts.read_attempt(attempt_path)
        receipt = {
            "command": attempt["command"],
            "started_at_utc": "2026-09-13T12:00:00Z",
            "completed_at_utc": "2026-09-13T12:00:01Z",
            "native_exit_code": 0,
            "raw_artifact_paths": ["raw/jacoco.xml"],
        }
        artifacts.write_native_exit(attempt_path, receipt)
        return NativeExecution(
            attempt_path=attempt_path,
            image_digest="sha256:" + "d" * 64,
            started_at_utc="2026-09-13T12:00:00Z",
            completed_at_utc="2026-09-13T12:00:01Z",
            execution_duration_seconds=1.0,
            native_exit_code=0,
            timed_out=False,
            raw_artifact_paths=("raw/jacoco.xml",),
            container_inspection={},
        )


class CountingOciExecutor:
    """Count real OCI invocations without changing the executor contract."""

    def __init__(self, delegate: DockerOciExecutor) -> None:
        self.delegate = delegate
        self.calls = 0

    def execute(
        self,
        *,
        artifacts: ArtifactStore,
        attempt_path: str,
        checkout_path: Path,
        environment: OciEnvironment,
    ) -> NativeExecution:
        self.calls += 1
        return self.delegate.execute(
            artifacts=artifacts,
            attempt_path=attempt_path,
            checkout_path=checkout_path,
            environment=environment,
        )


def condition_ids() -> dict[str, str]:
    return {window: f"java-general-coverage-jacoco-{window}" for window in WINDOWS}


def scoped_source_paths() -> dict[str, tuple[str, ...]]:
    return {
        "full": SOURCE_PATHS,
        "3": (SOURCE_PATHS[0],),
        "6": (SOURCE_PATHS[0],),
        "9": (SOURCE_PATHS[0],),
        "12": (SOURCE_PATHS[0],),
    }


def test_command(tool: str) -> dict[str, object]:
    if tool == "jacoco":
        return jacoco_maven_command()
    return {
        "argv": [tool, "{filter}"],
        "cwd": "repo-root",
        "env": {},
        "timeout_seconds": 60,
        "expected_exit_codes": [0],
        "expected_artifacts": ["raw/output.xml"],
    }


def tool_profile(tool: str, track: str) -> dict[str, object]:
    profile: dict[str, object] = {
        "tool_profile_id": "jacoco-0-8-16-fixture" if tool == "jacoco" else f"{tool.replace('.', '-')}-fixture",
        "tool": tool,
        "tool_version": JACOCO_VERSION if tool == "jacoco" else "1.0.0",
        "track": track,
        "install_command": test_command(tool),
        "baseline_command": test_command(tool),
        "restricted_probe_command": test_command(tool),
        "run_command": test_command(tool),
        "native_format": "test fixture",
        "native_schema_path": "fixtures/native-output.txt",
        "filter_contract": {
            "native_entity_type": "class",
            "application_stage": "instrumentation",
            "serialization": "fixture",
            "argument_binding": "fixture",
            "observability_check": "fixture",
        },
        "status_mapping": {},
        "evidence_paths": [],
    }
    if track == "mutation":
        profile.update(
            {
                "enumerate_command": test_command(tool),
                "operator_catalog_path": "inventories/operators.json",
                "mutant_timeout_seconds": 60,
            }
        )
    return profile


def unit(language: str, role: str) -> dict[str, object]:
    value: dict[str, object] = {
        "unit_id": f"{language}-{role}",
        "language": language,
        "role": role,
        "repository_family_id": f"{language}-fixture",
        "repository_url": f"https://fixtures.invalid/{language}",
        "anchor_sha": ANCHOR_SHA,
        "anchor_committer_date_utc": "2026-09-13T00:00:00Z",
        "production_roots": ["src/main"],
        "test_roots": ["src/test"],
        "excluded_paths": [],
        "test_inventory_path": f"inventories/{language}-{role}-tests.json",
        "environment_id": "fixture-environment",
    }
    if role == "benchmark-defect":
        value.update(
            {
                "benchmark": "fixture-benchmark",
                "benchmark_revision": "fixture-1",
                "bug_id": "1",
                "fixed_sha": "b" * 40,
                "checkout_provenance_path": f"raw/{language}-checkout.json",
                "ground_truth_path": f"inventories/{language}-ground-truth.json",
            }
        )
    return value


def prepared_unit(language: str, role: str) -> dict[str, object]:
    value: dict[str, object] = {
        "unit_id": f"{language}-{role}",
        "scopes_path": f"inventories/{language}-{role}-scopes.json",
        "mapping_path": f"filters/{language}-{role}-mapping.json",
        "evidence_path": f"raw/{language}-{role}-evidence.json",
    }
    if role == "general":
        value.update(
            {
                "coverage_inventory_path": f"inventories/{language}-coverage.json",
                "operator_catalog_path": f"inventories/{language}-operators.json",
                "mutation_opportunities_path": f"inventories/{language}-opportunities.json",
                "mutation_target_paths": ["src/main/Target.java"],
            }
        )
    else:
        value.update(
            {
                "entity_inventory_path": f"inventories/{language}-entities.json",
                "ground_truth_path": f"inventories/{language}-ground-truth.json",
            }
        )
    return value


def locked_manifest(java_condition_ids: dict[str, str]) -> dict[str, object]:
    combinations = (
        ("java", "coverage", "jacoco", "general"),
        ("java", "mutation", "pit", "general"),
        ("java", "sfl", "jaguar", "benchmark-defect"),
        ("python", "coverage", "coverage.py", "general"),
        ("python", "mutation", "mutpy", "general"),
        ("python", "sfl", "charmfl", "benchmark-defect"),
    )
    condition_windows = {"full": "full", "3": "3m", "6": "6m", "9": "9m", "12": "12m"}
    conditions: list[dict[str, object]] = []
    for language, track, tool, role in combinations:
        for window in WINDOWS:
            condition_id = (
                java_condition_ids[window]
                if (language, track) == ("java", "coverage")
                else f"{language}-{role}-{track}-{tool.replace('.', '-')}-{window}"
            )
            condition: dict[str, object] = {
                "condition_id": condition_id,
                "unit_id": f"{language}-{role}",
                "language": language,
                "role": role,
                "track": track,
                "tool": tool,
                "tool_version": JACOCO_VERSION if tool == "jacoco" else "1.0.0",
                "window": condition_windows[window],
                "environment_id": "fixture-environment",
                "tool_profile_id": "jacoco-0-8-16-fixture" if tool == "jacoco" else f"{tool.replace('.', '-')}-fixture",
                "mapping_path": f"filters/{condition_id}-mapping.json",
                "filter_config_path": f"filters/{condition_id}.xml",
                "command": test_command(tool),
            }
            if track != "mutation":
                condition["inventory_path"] = f"inventories/{condition_id}.json"
            conditions.append(condition)
    return {
        "manifest_schema_version": 1,
        "stage": "locked",
        "queue_version": 1,
        "screening": {
            "minimum_age_months": 24,
            "maximum_inactivity_months": 6,
            "minimum_collected_tests": 100,
        },
        "input_path": "manifest.input.json",
        "units": [
            unit("java", "general"),
            unit("java", "benchmark-defect"),
            unit("python", "general"),
            unit("python", "benchmark-defect"),
        ],
        "environments": [
            {
                "environment_id": "fixture-environment",
                "runtime": "docker",
                "image_recipe_path": "Dockerfile",
                "runtime_versions": {"java": "21"},
                "dependencies_path": "pom.xml",
                "user": "65532:65532",
                "locale": "C.UTF-8",
                "timezone": "UTC",
                "network": "none",
                "image_digest": "sha256:" + "d" * 64,
            }
        ],
        "tool_profiles": [
            tool_profile("jacoco", "coverage"),
            tool_profile("pit", "mutation"),
            tool_profile("jaguar", "sfl"),
            tool_profile("coverage.py", "coverage"),
            tool_profile("mutpy", "mutation"),
            tool_profile("charmfl", "sfl"),
        ],
        "qualification_path": "raw/preflight/qualification.json",
        "prepared_units": [
            prepared_unit("java", "general"),
            prepared_unit("java", "benchmark-defect"),
            prepared_unit("python", "general"),
            prepared_unit("python", "benchmark-defect"),
        ],
        "csv_contract_version": 2,
        "artifact_layout": "single-artifacts-root",
        "conditions": conditions,
    }


class JavaCoverageFlowFixture:
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.root = Path(self.temporary_directory.name)
        self.artifacts = ArtifactStore(self.root / "artifacts")
        self.manifest_path = self.artifacts.write_immutable_json(
            "manifest.locked.json",
            locked_manifest(condition_ids()),
            "manifest-locked",
        )

    def run_flow(
        self,
        executor: OciExecutor,
        checkout_path: Path,
    ) -> tuple[JavaCoverageFlow, tuple[JavaCoverageCondition, ...]]:
        full_attempt_path = f"conditions/{condition_ids()['full']}/attempts/attempt-1/raw/jacoco.xml"
        qualification = qualify_java_coverage(
            FULL_REPORT,
            source_paths=SOURCE_PATHS,
            source_roots=SOURCE_ROOTS,
            unit_id="java-general",
            anchor_sha=ANCHOR_SHA,
            raw_artifact_path=full_attempt_path,
        )
        flow = JavaCoverageFlow(
            artifacts=self.artifacts,
            executor=executor,
            checkout_path=checkout_path,
            environment=OciEnvironment(
                image_digest="sha256:" + "d" * 64,
                user="65532:65532",
                locale="C.UTF-8",
                timezone="UTC",
                network="none",
            ),
        )
        conditions = flow.consolidate(
            qualification,
            condition_ids=condition_ids(),
            scoped_source_paths=scoped_source_paths(),
            manifest_path="manifest.locked.json",
            tool_profile_id="jacoco-0-8-16-fixture",
        )
        return flow, conditions

    def assert_cross_checks(self, records: tuple[dict[str, object], ...]) -> None:
        by_condition: dict[str, list[dict[str, object]]] = {}
        for record in records:
            by_condition.setdefault(str(record["condition_id"]), []).append(record)
        full = by_condition[condition_ids()["full"]]
        fields = (
            "source_path",
            "eligible_lines",
            "covered_lines",
            "missed_lines",
            "line_coverage",
            "eligible_branches",
            "covered_branches",
            "missed_branches",
            "branch_coverage",
        )
        for window in WINDOWS[1:]:
            expected = derive_jacoco_coverage_from_full(full, scoped_source_paths()[window])
            observed = by_condition[condition_ids()[window]]
            self.assertEqual(
                [tuple(record[field] for field in fields) for record in observed],
                [tuple(record[field] for field in fields) for record in expected],
            )

    def assert_actual_full_qualification(self) -> None:
        raw_path = self.artifacts.path(
            f"conditions/{condition_ids()['full']}/attempts/attempt-1/raw/jacoco.xml"
        )
        actual = qualify_java_coverage(
            raw_path,
            source_paths=SOURCE_PATHS,
            source_roots=SOURCE_ROOTS,
            unit_id="java-general",
            anchor_sha=ANCHOR_SHA,
            raw_artifact_path=(
                f"conditions/{condition_ids()['full']}/attempts/attempt-1/raw/jacoco.xml"
            ),
        )
        expected = qualify_java_coverage(
            FULL_REPORT,
            source_paths=SOURCE_PATHS,
            source_roots=SOURCE_ROOTS,
            unit_id="java-general",
            anchor_sha=ANCHOR_SHA,
            raw_artifact_path=(
                f"conditions/{condition_ids()['full']}/attempts/attempt-1/raw/jacoco.xml"
            ),
        )
        self.assertEqual(actual, expected)


class JavaCoverageFlowTests(JavaCoverageFlowFixture, unittest.TestCase):
    def test_consolidates_five_filters_normalizes_and_reuses_completed_attempts(self) -> None:
        executor = FixtureOciExecutor()
        flow, conditions = self.run_flow(executor, FIXTURE_ROOT)

        self.assertEqual(len(conditions), 5)
        self.assertEqual(
            [read_jacoco_filter(self.artifacts.path(condition.filter_config_path)) for condition in conditions],
            [
                ("example/Selected", "example/Selected$Inner", "example/Unselected"),
                ("example/Selected", "example/Selected$Inner"),
                ("example/Selected", "example/Selected$Inner"),
                ("example/Selected", "example/Selected$Inner"),
                ("example/Selected", "example/Selected$Inner"),
            ],
        )

        first = flow.run(conditions)
        self.assertEqual(executor.calls, 5)
        self.assert_actual_full_qualification()
        self.assert_cross_checks(first.coverage_records)

        second = flow.run(conditions)
        self.assertEqual(executor.calls, 5)
        self.assertEqual(second.coverage_records, first.coverage_records)
        mappings = read_csv_records(
            self.artifacts.path("tool-scope-mappings.csv"),
            "tool-scope-mappings",
            condition_order=tuple(condition_ids().values()),
        )
        self.assertEqual(len(mappings), 11)
        pilot_runs = read_csv_records(
            self.artifacts.path("pilot-runs.csv"),
            "pilot-runs",
            condition_order=tuple(condition_ids().values()),
        )
        self.assertEqual(len(pilot_runs), 5)
        self.assertTrue(all(record["result_status"] == "completed" for record in pilot_runs))
        self.assertTrue(all(self.artifacts.path(str(record["result_path"])).is_file() for record in pilot_runs))

        report = flow.report(self.manifest_path, checked_at_utc=CHECKED_AT)
        summary = report.summary_path.read_text(encoding="utf-8")
        track_records = read_csv_records(self.artifacts.path("validation-results.csv"), "validation-results")
        statuses = {
            (record["language"], record["track"]): record["status"]
            for record in track_records
            if record["rule"] == "track-status"
        }
        self.assertEqual(report.decision, "no-go")
        self.assertEqual(report.reason_code, "conditions-incomplete")
        self.assertEqual(set(statuses), set(TRACK_COMBINATIONS))
        self.assertIn("coverage-results.csv", summary)
        self.assertIn("6 record(s)", summary)
        self.assertIn("not-executed", summary)


@unittest.skipUnless(docker_is_available(), "Docker Linux containers are unavailable")
class JavaCoverageOciIntegrationTests(JavaCoverageFlowFixture, unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.executor = DockerOciExecutor()
        cls.image = cls.executor.build_image(
            recipe_path=FIXTURE_ROOT / "Dockerfile",
            build_context=FIXTURE_ROOT,
            image_tag="temporal-analysis-t09-jacoco-fixture:0.8.16",
        )

    @classmethod
    def tearDownClass(cls) -> None:
        if hasattr(cls, "image"):
            subprocess.run(
                ["docker", "image", "rm", "--force", cls.image.image_digest],
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )

    def test_five_real_coverage_runs_are_traceable_and_resume_without_jacoco(self) -> None:
        checkout = self.root / "checkout"
        shutil.copytree(FIXTURE_ROOT, checkout)
        executor = CountingOciExecutor(self.executor)
        flow, conditions = self.run_flow(executor, checkout)
        flow.environment = OciEnvironment(
            image_digest=self.image.image_digest,
            user="65532:65532",
            locale="C.UTF-8",
            timezone="UTC",
            network="none",
        )

        first = flow.run(conditions)
        self.assertEqual(executor.calls, 5)
        self.assert_actual_full_qualification()
        self.assert_cross_checks(first.coverage_records)
        for condition in conditions:
            report = self.artifacts.path(condition.raw_artifact_path).read_text(encoding="utf-8")
            if condition.window != "full":
                self.assertNotIn('sourcefile name="Unselected.java"', report)

        flow.run(conditions)
        self.assertEqual(executor.calls, 5)
        report = flow.report(self.manifest_path, checked_at_utc=CHECKED_AT)
        self.assertEqual(report.decision, "no-go")
        self.assertIn("not-executed", report.summary_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
