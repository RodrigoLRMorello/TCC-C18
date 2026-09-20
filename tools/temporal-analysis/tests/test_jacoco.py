from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from temporal_analysis.artifacts import ArtifactStore
from temporal_analysis.contracts import validate_file
from temporal_analysis.jacoco import (
    JACOCO_VERSION,
    JacocoAdapterError,
    JacocoClassMapping,
    JacocoCoverageContext,
    ValidatedZeroPolicy,
    build_jacoco_coverage_inventory,
    jacoco_maven_command,
    map_jacoco_source_classes,
    materialize_jacoco_filter,
    normalize_jacoco_report,
    read_jacoco_filter,
    write_jacoco_mapping,
)
from temporal_analysis.oci_executor import DockerOciExecutor, OciEnvironment


FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "jacoco-java"
FULL_REPORT = FIXTURE_ROOT / "native-jacoco-0.8.16-full.xml"
RESTRICTED_REPORT = FIXTURE_ROOT / "native-jacoco-0.8.16-restricted.xml"
SOURCE_ROOTS = ("src/main/java",)
SOURCE_PATHS = (
    "src/main/java/example/Selected.java",
    "src/main/java/example/Unselected.java",
)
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


def context(window: str = "full") -> JacocoCoverageContext:
    return JacocoCoverageContext(
        condition_id=f"java-general-coverage-jacoco-{window}",
        attempt_number=1,
        unit_id="java-general",
        anchor_sha=ANCHOR_SHA,
        window=window,
        raw_artifact_path=(
            f"conditions/java-general-coverage-jacoco-{window}/attempts/attempt-1/raw/jacoco.xml"
        ),
    )


class JacocoAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.mappings = map_jacoco_source_classes(FULL_REPORT, SOURCE_PATHS, SOURCE_ROOTS)
        self.inventory = build_jacoco_coverage_inventory(
            FULL_REPORT,
            self.mappings,
            unit_id="java-general",
            anchor_sha=ANCHOR_SHA,
            raw_artifact_path="raw/preflight/java/1/general/coverage/attempt-1/raw/jacoco.xml",
        )

    def test_profile_is_fixed_and_uses_filter_at_instrumentation(self) -> None:
        profile = validate_file(FIXTURE_ROOT / "jacoco-fixture-profile.json", "project-profile")
        assert isinstance(profile, dict)
        tool = profile["tools"][0]
        assert isinstance(tool, dict)

        self.assertEqual(tool["tool_version"], JACOCO_VERSION)
        self.assertEqual(tool["filter_contract"]["application_stage"], "instrumentation")
        self.assertEqual(jacoco_maven_command(), tool["run_command"])
        pom = (FIXTURE_ROOT / "pom.xml").read_text(encoding="utf-8")
        self.assertNotIn("<jacoco.includes>*</jacoco.includes>", pom)

    def test_mapping_filter_and_inventory_are_deterministic(self) -> None:
        self.assertEqual(
            self.mappings,
            (
                JacocoClassMapping("src/main/java/example/Selected.java", "example/Selected"),
                JacocoClassMapping("src/main/java/example/Selected.java", "example/Selected$Inner"),
                JacocoClassMapping("src/main/java/example/Unselected.java", "example/Unselected"),
            ),
        )
        with tempfile.TemporaryDirectory() as temporary_directory:
            artifacts = ArtifactStore(Path(temporary_directory) / "artifacts")
            mapping_path = write_jacoco_mapping(
                artifacts,
                "filters/java-mapping.json",
                self.mappings,
            )
            filter_path = materialize_jacoco_filter(
                artifacts,
                "filters/java-full.xml",
                self.mappings,
            )

            mapping_document = json.loads(mapping_path.read_text(encoding="utf-8"))
            self.assertEqual(mapping_document["mappings"][1]["native_entity"], "example/Selected$Inner")
            self.assertEqual(
                read_jacoco_filter(filter_path),
                tuple(mapping.class_name for mapping in self.mappings),
            )

        inventory_by_path = {item["source_path"]: item for item in self.inventory["files"]}
        self.assertEqual(
            inventory_by_path["src/main/java/example/Selected.java"]["eligible_line_numbers"],
            [7, 8, 10, 18],
        )
        self.assertEqual(
            inventory_by_path["src/main/java/example/Selected.java"]["covered_line_numbers"],
            [7, 8, 18],
        )

    def test_normalizer_uses_sourcefile_aggregate_and_partial_line_is_covered(self) -> None:
        records = normalize_jacoco_report(FULL_REPORT, self.mappings, self.inventory, context())
        by_path = {record["source_path"]: record for record in records}
        selected = by_path["src/main/java/example/Selected.java"]
        unselected = by_path["src/main/java/example/Unselected.java"]

        self.assertEqual(len(records), 2)
        self.assertEqual(selected["eligible_lines"], 4)
        self.assertEqual(selected["covered_lines"], 3)
        self.assertEqual(selected["missed_lines"], 1)
        self.assertEqual(selected["eligible_branches"], 2)
        self.assertEqual(selected["covered_branches"], 1)
        self.assertEqual(unselected["eligible_lines"], 1)
        self.assertEqual(unselected["covered_lines"], 0)

    def test_restricted_report_rejects_source_expansion(self) -> None:
        selected_mappings = self.mappings[:2]
        selected_inventory = {
            **self.inventory,
            "files": [self.inventory["files"][0]],
        }
        with self.assertRaisesRegex(JacocoAdapterError, "does not map unambiguously"):
            normalize_jacoco_report(FULL_REPORT, selected_mappings, selected_inventory, context("3"))

    def test_denominator_divergence_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            divergent_report = Path(temporary_directory) / "jacoco.xml"
            divergent_report.write_text(
                FULL_REPORT.read_text(encoding="utf-8").replace(
                    '      <line nr="10" mi="1" ci="0" mb="0" cb="0"/>\n',
                    "",
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(JacocoAdapterError, "denominator diverges"):
                normalize_jacoco_report(divergent_report, self.mappings, self.inventory, context())

    def test_omitted_file_needs_all_validated_zero_preconditions(self) -> None:
        with self.assertRaisesRegex(JacocoAdapterError, "validated-zero evidence"):
            normalize_jacoco_report(RESTRICTED_REPORT, self.mappings, self.inventory, context("3"))

        records = normalize_jacoco_report(
            RESTRICTED_REPORT,
            self.mappings,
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
        unselected = by_path["src/main/java/example/Unselected.java"]
        self.assertEqual(unselected["report_status"], "validated-zero")
        self.assertEqual(unselected["covered_lines"], 0)


@unittest.skipUnless(docker_is_available(), "Docker Linux containers are unavailable")
class JacocoOciIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.executor = DockerOciExecutor()
        cls.image = cls.executor.build_image(
            recipe_path=FIXTURE_ROOT / "Dockerfile",
            build_context=FIXTURE_ROOT,
            image_tag="temporal-analysis-jacoco-fixture:0.8.16",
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
        self.full_mappings = (
            JacocoClassMapping("src/main/java/example/Selected.java", "example/Selected"),
            JacocoClassMapping("src/main/java/example/Selected.java", "example/Selected$Inner"),
            JacocoClassMapping("src/main/java/example/Unselected.java", "example/Unselected"),
        )

    def test_baseline_and_restricted_oci_reports_preserve_real_artifacts(self) -> None:
        baseline_report = self._execute("full", self.full_mappings)
        baseline_mappings = map_jacoco_source_classes(baseline_report, SOURCE_PATHS, SOURCE_ROOTS)
        inventory = build_jacoco_coverage_inventory(
            baseline_report,
            baseline_mappings,
            unit_id="java-general",
            anchor_sha=ANCHOR_SHA,
            raw_artifact_path="conditions/java-general-coverage-jacoco-full/attempts/attempt-1/raw/jacoco.xml",
        )
        baseline = normalize_jacoco_report(baseline_report, baseline_mappings, inventory, context())
        self.assertEqual(len(baseline), 2)

        selected_mappings = baseline_mappings[:2]
        restricted_report = self._execute("3", selected_mappings)
        self.assertNotIn('sourcefile name="Unselected.java"', restricted_report.read_text(encoding="utf-8"))
        selected_inventory = {**inventory, "files": [inventory["files"][0]]}
        restricted = normalize_jacoco_report(
            restricted_report,
            selected_mappings,
            selected_inventory,
            context("3"),
        )
        self.assertEqual([record["source_path"] for record in restricted], [SOURCE_PATHS[0]])

    def _execute(self, window: str, mappings: tuple[JacocoClassMapping, ...]) -> Path:
        condition_id = f"java-general-coverage-jacoco-{window}"
        attempt_path = f"conditions/{condition_id}/attempts/attempt-1"
        filter_path = f"filters/{window}.xml"
        mapping_path = f"filters/{window}-mapping.json"
        materialize_jacoco_filter(self.artifacts, filter_path, mappings)
        write_jacoco_mapping(self.artifacts, mapping_path, mappings)
        self.artifacts.write_attempt(
            attempt_path,
            {
                "condition_id": condition_id,
                "attempt_number": 1,
                "manifest_path": "manifest.locked.json",
                "mapping_path": mapping_path,
                "filter_config_path": filter_path,
                "tool_profile_id": "jacoco-0-8-16-fixture",
                "command": jacoco_maven_command(),
                "image_digest": self.image.image_digest,
                "container_name": f"temporal-analysis-jacoco-{window}",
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
        self.assertIn("raw/jacoco.xml", execution.raw_artifact_paths)
        return self.artifacts.path(f"{attempt_path}/raw/jacoco.xml")


if __name__ == "__main__":
    unittest.main()
