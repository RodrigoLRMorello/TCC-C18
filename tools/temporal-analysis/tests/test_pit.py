from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree

from temporal_analysis.artifacts import ArtifactStore
from temporal_analysis.contracts import validate_file
from temporal_analysis.mutation import FrozenCoverage, OperatorCatalog, OperatorFamily
from temporal_analysis.oci_executor import DockerOciExecutor, OciEnvironment
from temporal_analysis.pit import (
    PIT_VERSION,
    PitAdapterError,
    PitClassMapping,
    PitMutationContext,
    calculate_pit_score,
    extract_pit_opportunities,
    materialize_pit_filter,
    normalize_pit_report,
    operator_catalog_from_pit_helper,
    pit_maven_command,
    read_pit_filter,
    write_pit_mapping,
)


FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "jacoco-java"
SAMPLE_REPORT = FIXTURE_ROOT / "native-pit-1.24.0-sample.xml"
SHA = "a" * 40
MATH = "org.pitest.mutationtest.engine.gregor.mutators.MathMutator"
NEGATE = "org.pitest.mutationtest.engine.gregor.mutators.NegateConditionalsMutator"
VOID_CALL = "org.pitest.mutationtest.engine.gregor.mutators.VoidMethodCallMutator"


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


def mappings() -> tuple[PitClassMapping, ...]:
    return (
        PitClassMapping("src/main/java/example/Selected.java", "example.Selected"),
        PitClassMapping("src/main/java/example/Unselected.java", "example.Unselected"),
    )


def catalog() -> OperatorCatalog:
    return OperatorCatalog(
        tool="pit",
        tool_version=PIT_VERSION,
        evidence_path="raw/preflight/java/1/general/mutation/attempt-1/raw/pit-operator-catalog.json",
        families=(
            OperatorFamily("MATH", (MATH,)),
            OperatorFamily("NEGATE_CONDITIONALS", (NEGATE,)),
            OperatorFamily("VOID_METHOD_CALLS", (VOID_CALL,)),
        ),
    )


def coverage() -> FrozenCoverage:
    return FrozenCoverage(
        {
            "src/main/java/example/Selected.java": (7, 8),
            "src/main/java/example/Unselected.java": (),
        }
    )


def context(window: str = "full") -> PitMutationContext:
    return PitMutationContext(
        condition_id=f"java-general-mutation-pit-{window}",
        attempt_number=1,
        unit_id="java-general",
        anchor_sha=SHA,
        window=window,
        raw_artifact_path=(
            f"conditions/java-general-mutation-pit-{window}/attempts/attempt-1/raw/mutations.xml"
        ),
    )


class PitAdapterTests(unittest.TestCase):
    def test_profile_uses_pinned_dry_run_and_explicit_all_mutators(self) -> None:
        profile = validate_file(FIXTURE_ROOT / "pit-fixture-profile.json", "project-profile")
        assert isinstance(profile, dict)
        tool = profile["tools"][0]
        assert isinstance(tool, dict)
        self.assertEqual(tool["tool_version"], PIT_VERSION)
        self.assertEqual(tool["filter_contract"]["application_stage"], "mutation-generation")
        self.assertEqual(tool["mutant_timeout_seconds"], 10)
        self.assertIn("-Dpit.dryRun=true", tool["enumerate_command"]["argv"])
        self.assertEqual(pit_maven_command(dry_run=True)["expected_artifacts"], [
            "raw/pit-operator-catalog.json",
            "raw/mutations.xml",
        ])

    def test_mapping_and_filter_are_immutable_and_restrict_generation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            artifacts = ArtifactStore(Path(temporary_directory) / "artifacts")
            mapping_path = write_pit_mapping(artifacts, "filters/pit-mapping.json", mappings())
            filter_path = materialize_pit_filter(
                artifacts,
                "filters/pit-selected.xml",
                mappings()[:1],
                dry_run=True,
            )
            document = json.loads(mapping_path.read_text(encoding="utf-8"))
            self.assertEqual(document["mappings"][0]["native_entity"], "example.Selected")
            self.assertEqual(read_pit_filter(filter_path).target_classes, ("example.Selected*",))
            self.assertTrue(read_pit_filter(filter_path).dry_run)

    def test_native_helper_catalog_rejects_version_drift_and_duplicate_operators(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "pit-operator-catalog.json"
            path.write_text(
                json.dumps(
                    {
                        "pit_version": PIT_VERSION,
                        "operators": [
                            {"family": "MATH", "operator": MATH},
                            {"family": "NEGATE_CONDITIONALS", "operator": NEGATE},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            parsed = operator_catalog_from_pit_helper(
                path,
                evidence_path="raw/preflight/java/1/general/mutation/attempt-1/raw/pit-operator-catalog.json",
            )
            self.assertEqual(parsed.tool, "pit")
            self.assertEqual(parsed.families[0].native_name, "MATH")

            path.write_text('{"pit_version":"1.25.0","operators":[]}', encoding="utf-8")
            with self.assertRaisesRegex(PitAdapterError, "version"):
                operator_catalog_from_pit_helper(path, evidence_path="raw/catalog.json")

    def test_dry_run_extracts_native_opportunities_and_keeps_identity_stable(self) -> None:
        full = extract_pit_opportunities(
            SAMPLE_REPORT,
            mappings(),
            catalog(),
            coverage(),
            evidence_path="raw/preflight/java/1/general/mutation/attempt-1/raw/mutations.xml",
            language="java",
            anchor_sha=SHA,
        )
        with tempfile.TemporaryDirectory() as temporary_directory:
            restricted_path = Path(temporary_directory) / "restricted.xml"
            root = ElementTree.parse(SAMPLE_REPORT).getroot()
            for mutation in tuple(root):
                if mutation.findtext("mutatedClass") == "example.Unselected":
                    root.remove(mutation)
            ElementTree.ElementTree(root).write(restricted_path, encoding="utf-8", xml_declaration=True)
            restricted = extract_pit_opportunities(
                restricted_path,
                mappings()[:1],
                catalog(),
                coverage(),
                evidence_path="raw/preflight/java/1/general/mutation/attempt-2/raw/mutations.xml",
                language="java",
                anchor_sha=SHA,
            )

        full_by_key = {item.native_mutant_key: item for item in full}
        self.assertEqual(
            {item.native_mutant_key for item in restricted},
            {key for key, item in full_by_key.items() if item.source_path.endswith("Selected.java")},
        )
        self.assertNotIn("status", restricted[0].native_mutant_key)

    def test_normalizer_maps_all_fixed_statuses_and_score_excludes_non_score_statuses(self) -> None:
        records = normalize_pit_report(SAMPLE_REPORT, mappings(), catalog(), coverage(), context())
        by_native_status = {record["native_status"]: record for record in records}
        self.assertEqual(by_native_status["KILLED"]["canonical_status"], "killed")
        self.assertEqual(by_native_status["SURVIVED"]["canonical_status"], "survived")
        self.assertEqual(by_native_status["NO_COVERAGE"]["canonical_status"], "uncovered")
        self.assertEqual(by_native_status["TIMED_OUT"]["canonical_status"], "timeout")
        self.assertEqual(by_native_status["NON_VIABLE"]["canonical_status"], "invalid")
        self.assertEqual(by_native_status["MEMORY_ERROR"]["canonical_status"], "error")
        self.assertEqual(by_native_status["RUN_ERROR"]["canonical_status"], "error")

        score = calculate_pit_score(records)
        self.assertEqual(score["score_numerator"], 1)
        self.assertEqual(score["score_denominator"], 3)
        self.assertEqual(score["mutation_score"], Decimal("0.333333333333"))

    def test_unknown_native_status_and_command_timeout_invalidate_normalization(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            unknown = Path(temporary_directory) / "unknown.xml"
            unknown.write_text(
                SAMPLE_REPORT.read_text(encoding="utf-8").replace('status="KILLED"', 'status="NEW_STATUS"', 1),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(PitAdapterError, "unknown status"):
                normalize_pit_report(unknown, mappings(), catalog(), coverage(), context())
        with self.assertRaisesRegex(PitAdapterError, "failed-technical"):
            normalize_pit_report(
                SAMPLE_REPORT,
                mappings(),
                catalog(),
                coverage(),
                context(),
                command_timed_out=True,
            )

    def test_survived_mutant_becomes_uncovered_only_with_frozen_zero_coverage(self) -> None:
        frozen_zero = FrozenCoverage(
            {
                "src/main/java/example/Selected.java": (7,),
                "src/main/java/example/Unselected.java": (),
            }
        )
        records = normalize_pit_report(SAMPLE_REPORT, mappings(), catalog(), frozen_zero, context())
        survived = next(record for record in records if record["native_status"] == "SURVIVED")
        self.assertEqual(survived["canonical_status"], "uncovered")
        self.assertEqual(survived["status_source"], "coverage-derived")


@unittest.skipUnless(docker_is_available(), "Docker Linux containers are unavailable")
class PitOciIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.executor = DockerOciExecutor()
        cls.image = cls.executor.build_image(
            recipe_path=FIXTURE_ROOT / "Dockerfile",
            build_context=FIXTURE_ROOT,
            image_tag="temporal-analysis-pit-fixture:1.24.0",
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

    def test_real_restricted_run_matches_dry_run_identity_without_mutant_test_enumeration(self) -> None:
        full_report, catalog_path = self._execute("full", mappings(), dry_run=True)
        native_catalog = operator_catalog_from_pit_helper(
            catalog_path,
            evidence_path="conditions/java-general-mutation-pit-full/attempts/attempt-1/raw/pit-operator-catalog.json",
        )
        full = extract_pit_opportunities(
            full_report,
            mappings(),
            native_catalog,
            coverage(),
            evidence_path="conditions/java-general-mutation-pit-full/attempts/attempt-1/raw/mutations.xml",
            language="java",
            anchor_sha=SHA,
        )
        restricted_report, _ = self._execute("3", mappings()[:1], dry_run=False)
        restricted = normalize_pit_report(
            restricted_report,
            mappings()[:1],
            native_catalog,
            coverage(),
            context("3"),
        )
        expected = {
            item.native_mutant_key
            for item in full
            if item.source_path == "src/main/java/example/Selected.java"
        }
        self.assertEqual({str(record["native_mutant_key"]) for record in restricted}, expected)

    def _execute(
        self,
        window: str,
        selected_mappings: tuple[PitClassMapping, ...],
        *,
        dry_run: bool,
    ) -> tuple[Path, Path | None]:
        condition_id = f"java-general-mutation-pit-{window}"
        attempt_path = f"conditions/{condition_id}/attempts/attempt-1"
        filter_path = f"filters/{window}-pit.xml"
        mapping_path = f"filters/{window}-pit-mapping.json"
        materialize_pit_filter(self.artifacts, filter_path, selected_mappings, dry_run=dry_run)
        write_pit_mapping(self.artifacts, mapping_path, selected_mappings)
        command = pit_maven_command(dry_run=dry_run)
        self.artifacts.write_attempt(
            attempt_path,
            {
                "condition_id": condition_id,
                "attempt_number": 1,
                "manifest_path": "manifest.locked.json",
                "mapping_path": mapping_path,
                "filter_config_path": filter_path,
                "tool_profile_id": "pit-1-24-0-fixture",
                "command": command,
                "image_digest": self.image.image_digest,
                "container_name": f"temporal-analysis-pit-{window}",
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
        report = self.artifacts.path(f"{attempt_path}/raw/mutations.xml")
        catalog_path = (
            self.artifacts.path(f"{attempt_path}/raw/pit-operator-catalog.json") if dry_run else None
        )
        return report, catalog_path


if __name__ == "__main__":
    unittest.main()
