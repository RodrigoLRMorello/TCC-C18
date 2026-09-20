from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from temporal_analysis.artifacts import ArtifactStore
from temporal_analysis.contracts import validate_file
from temporal_analysis.coverage_py import (
    COVERAGE_PY_VERSION,
    CoveragePyAdapterError,
    CoveragePyCoverageContext,
    build_coverage_py_inventory,
    coverage_py_command,
    materialize_coverage_py_filter,
    normalize_coverage_py_report,
    read_coverage_py_filter,
    write_coverage_py_mapping,
    zero_executable_source_paths,
)
from temporal_analysis.jacoco import ValidatedZeroPolicy
from temporal_analysis.oci_executor import DockerOciExecutor, OciEnvironment


FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "coverage-py"
FULL_REPORT = FIXTURE_ROOT / "native-coverage-7.13.4-full.json"
RESTRICTED_REPORT = FIXTURE_ROOT / "native-coverage-7.13.4-restricted.json"
SOURCE_PATHS = ("src/empty.py", "src/selected.py", "src/unselected.py")
SELECTED_SOURCE = ("src/selected.py",)
EXCLUSIONS = ("pragma: no cover",)
ANCHOR_SHA = "a" * 40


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


def context(window: str = "full") -> CoveragePyCoverageContext:
    return CoveragePyCoverageContext(
        condition_id=f"python-general-coverage-coverage-py-{window}",
        attempt_number=1,
        unit_id="python-general",
        anchor_sha=ANCHOR_SHA,
        window=window,
        raw_artifact_path=(
            f"conditions/python-general-coverage-coverage-py-{window}/"
            "attempts/attempt-1/raw/coverage.json"
        ),
    )


class CoveragePyAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.inventory = build_coverage_py_inventory(
            FULL_REPORT,
            SOURCE_PATHS,
            unit_id="python-general",
            anchor_sha=ANCHOR_SHA,
            raw_artifact_path=(
                "conditions/python-general-coverage-coverage-py-full/"
                "attempts/attempt-1/raw/coverage.json"
            ),
        )

    def test_profile_is_fixed_and_filters_collection_without_changing_pytest_suite(self) -> None:
        profile = validate_file(FIXTURE_ROOT / "coverage-py-fixture-profile.json", "project-profile")
        assert isinstance(profile, dict)
        tool = profile["tools"][0]
        assert isinstance(tool, dict)

        self.assertEqual(tool["tool_version"], COVERAGE_PY_VERSION)
        self.assertEqual(tool["filter_contract"]["application_stage"], "collection")
        self.assertEqual(coverage_py_command(), tool["run_command"])
        self.assertIn('pytest.main(["-q"])', (FIXTURE_ROOT / "fixture_runner.py").read_text(encoding="utf-8"))

    def test_mapping_filter_and_inventory_are_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            artifacts = ArtifactStore(Path(temporary_directory) / "artifacts")
            mapping_path = write_coverage_py_mapping(
                artifacts,
                "filters/python-mapping.json",
                SOURCE_PATHS,
            )
            filter_path = materialize_coverage_py_filter(
                artifacts,
                "filters/python-full.ini",
                SOURCE_PATHS,
                EXCLUSIONS,
            )
            mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
            self.assertEqual(mapping["mappings"][1]["native_entity"], "src/selected.py")
            self.assertEqual(read_coverage_py_filter(filter_path).source_paths, SOURCE_PATHS)
            self.assertEqual(read_coverage_py_filter(filter_path).exclusion_patterns, EXCLUSIONS)

        inventory_by_path = {item["source_path"]: item for item in self.inventory["files"]}
        self.assertEqual(
            inventory_by_path["src/selected.py"]["eligible_line_numbers"],
            [1, 2, 3, 5, 6],
        )
        self.assertEqual(
            inventory_by_path["src/selected.py"]["covered_line_numbers"],
            [1, 2, 3],
        )
        self.assertEqual(inventory_by_path["src/selected.py"]["excluded_line_numbers"], [4])
        self.assertEqual(inventory_by_path["src/empty.py"]["eligible_line_numbers"], [])
        self.assertEqual(
            zero_executable_source_paths(FULL_REPORT, SOURCE_PATHS),
            ("src/empty.py",),
        )

    def test_normalizer_uses_native_line_sets_and_reconciles_unexecuted_files(self) -> None:
        records = normalize_coverage_py_report(FULL_REPORT, SOURCE_PATHS, self.inventory, context())
        by_path = {record["source_path"]: record for record in records}

        selected = by_path["src/selected.py"]
        self.assertEqual(selected["eligible_lines"], 5)
        self.assertEqual(selected["covered_lines"], 3)
        self.assertEqual(selected["missed_lines"], 2)
        self.assertEqual(selected["eligible_branches"], None)
        self.assertEqual(selected["report_status"], "reported")
        self.assertEqual(by_path["src/unselected.py"]["covered_lines"], 0)
        self.assertEqual(by_path["src/unselected.py"]["report_status"], "reported")
        self.assertEqual(by_path["src/empty.py"]["report_status"], "not-applicable")

    def test_restricted_report_rejects_source_expansion(self) -> None:
        selected_inventory = {**self.inventory, "files": [self.inventory["files"][1]]}
        with self.assertRaisesRegex(CoveragePyAdapterError, "unselected source"):
            normalize_coverage_py_report(FULL_REPORT, SELECTED_SOURCE, selected_inventory, context("3"))

    def test_inventory_divergence_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            divergent_report = Path(temporary_directory) / "coverage.json"
            divergent = json.loads(FULL_REPORT.read_text(encoding="utf-8"))
            divergent["files"]["src/selected.py"]["missing_lines"] = [5]
            divergent_report.write_text(json.dumps(divergent), encoding="utf-8")
            with self.assertRaisesRegex(CoveragePyAdapterError, "inventory diverges"):
                normalize_coverage_py_report(divergent_report, SOURCE_PATHS, self.inventory, context())

    def test_omitted_file_needs_validated_zero_evidence(self) -> None:
        with self.assertRaisesRegex(CoveragePyAdapterError, "validated-zero evidence"):
            normalize_coverage_py_report(RESTRICTED_REPORT, SOURCE_PATHS, self.inventory, context("3"))

        records = normalize_coverage_py_report(
            RESTRICTED_REPORT,
            SOURCE_PATHS,
            self.inventory,
            context("3"),
            validated_zero_policy=ValidatedZeroPolicy(
                command_completed=True,
                filter_verified=True,
                mapping_verified=True,
                report_structure_verified=True,
                tool_version_supports_omission=True,
            ),
        )
        by_path = {record["source_path"]: record for record in records}
        self.assertEqual(by_path["src/unselected.py"]["report_status"], "validated-zero")
        self.assertEqual(by_path["src/unselected.py"]["covered_lines"], 0)
        self.assertEqual(by_path["src/empty.py"]["report_status"], "not-applicable")

    def test_report_rejects_unsupported_format_and_overlapping_lines(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            malformed_report = Path(temporary_directory) / "coverage.json"
            malformed = json.loads(FULL_REPORT.read_text(encoding="utf-8"))
            malformed["meta"]["format"] = 2
            malformed_report.write_text(json.dumps(malformed), encoding="utf-8")
            with self.assertRaisesRegex(CoveragePyAdapterError, "unsupported format"):
                build_coverage_py_inventory(
                    malformed_report,
                    SOURCE_PATHS,
                    unit_id="python-general",
                    anchor_sha=ANCHOR_SHA,
                    raw_artifact_path="raw/coverage.json",
                )

            malformed["meta"]["format"] = 3
            malformed["files"]["src/selected.py"]["missing_lines"] = [1]
            malformed_report.write_text(json.dumps(malformed), encoding="utf-8")
            with self.assertRaisesRegex(CoveragePyAdapterError, "overlaps executed and missing"):
                build_coverage_py_inventory(
                    malformed_report,
                    SOURCE_PATHS,
                    unit_id="python-general",
                    anchor_sha=ANCHOR_SHA,
                    raw_artifact_path="raw/coverage.json",
                )


@unittest.skipUnless(docker_is_available(), "Docker Linux containers are unavailable")
class CoveragePyOciIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.executor = DockerOciExecutor()
        cls.image = cls.executor.build_image(
            recipe_path=FIXTURE_ROOT / "Dockerfile",
            build_context=FIXTURE_ROOT,
            image_tag="temporal-analysis-coverage-py-fixture:7.13.4",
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

    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        root = Path(self.temporary_directory.name)
        self.artifacts = ArtifactStore(root / "artifacts")
        self.checkout = root / "checkout"
        shutil.copytree(FIXTURE_ROOT, self.checkout)
        self.environment = OciEnvironment(
            image_digest=self.image.image_digest,
            user="65532:65532",
            locale="C.UTF-8",
            timezone="UTC",
            network="none",
        )

    def test_baseline_and_restricted_oci_reports_keep_the_full_pytest_suite(self) -> None:
        baseline_report = self._execute("full", SOURCE_PATHS)
        inventory = build_coverage_py_inventory(
            self.artifacts.path(
                "conditions/python-general-coverage-coverage-py-full/"
                "attempts/attempt-1/raw/coverage-inventory.json"
            ),
            SOURCE_PATHS,
            unit_id="python-general",
            anchor_sha=ANCHOR_SHA,
            raw_artifact_path=context().raw_artifact_path,
        )
        baseline = normalize_coverage_py_report(
            baseline_report,
            SOURCE_PATHS,
            inventory,
            context(),
            validated_zero_policy=ValidatedZeroPolicy(
                command_completed=True,
                filter_verified=True,
                mapping_verified=True,
                report_structure_verified=True,
                tool_version_supports_omission=True,
            ),
        )
        self.assertEqual(len(baseline), 3)

        restricted_report = self._execute("3", SELECTED_SOURCE)
        restricted_document = json.loads(restricted_report.read_text(encoding="utf-8"))
        self.assertEqual(set(restricted_document["files"]), {"src/selected.py"})
        selected_inventory = {**inventory, "files": [inventory["files"][1]]}
        restricted = normalize_coverage_py_report(
            restricted_report,
            SELECTED_SOURCE,
            selected_inventory,
            context("3"),
        )
        self.assertEqual([record["source_path"] for record in restricted], list(SELECTED_SOURCE))

    def _execute(self, window: str, source_paths: tuple[str, ...]) -> Path:
        condition_id = f"python-general-coverage-coverage-py-{window}"
        attempt_path = f"conditions/{condition_id}/attempts/attempt-1"
        filter_path = f"filters/{window}.ini"
        mapping_path = f"filters/{window}-mapping.json"
        materialize_coverage_py_filter(self.artifacts, filter_path, source_paths, EXCLUSIONS)
        write_coverage_py_mapping(self.artifacts, mapping_path, source_paths)
        self.artifacts.write_attempt(
            attempt_path,
            {
                "condition_id": condition_id,
                "attempt_number": 1,
                "manifest_path": "manifest.locked.json",
                "mapping_path": mapping_path,
                "filter_config_path": filter_path,
                "tool_profile_id": "coverage-py-7-13-4-fixture",
                "command": coverage_py_command(),
                "image_digest": self.image.image_digest,
                "container_name": f"temporal-analysis-coverage-py-{window}",
                "recorded_at_utc": "2026-09-13T00:00:00Z",
            },
        )
        execution = self.executor.execute(
            artifacts=self.artifacts,
            attempt_path=attempt_path,
            checkout_path=self.checkout,
            environment=self.environment,
        )
        self.assertEqual(execution.native_exit_code, 0)
        self.assertFalse(execution.timed_out)
        self.assertIn("raw/coverage.json", execution.raw_artifact_paths)
        self.assertIn("raw/coverage-inventory.json", execution.raw_artifact_paths)
        self.assertIn("1 passed", self.artifacts.path(f"{attempt_path}/stdout.log").read_text(encoding="utf-8"))
        return self.artifacts.path(f"{attempt_path}/raw/coverage.json")


if __name__ == "__main__":
    unittest.main()
