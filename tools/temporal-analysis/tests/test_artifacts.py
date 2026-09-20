from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from temporal_analysis.artifacts import (
    ArtifactKind,
    ArtifactStore,
    ArtifactStoreError,
    AttemptRecovery,
    AttemptStateError,
    ImmutableArtifactError,
    RecoveryDisposition,
)
from temporal_analysis.contracts import ContractValidationError


CONDITION_ID = "java-general-coverage-jacoco-full"
ATTEMPT_PATH = f"conditions/{CONDITION_ID}/attempts/attempt-1"
ATTEMPT_TWO_PATH = f"conditions/{CONDITION_ID}/attempts/attempt-2"
TIMESTAMP = "2026-09-12T12:00:00Z"
DIGEST = f"sha256:{'a' * 64}"


def command() -> dict[str, object]:
    return {
        "argv": ["tool", "{repo}", "{output}", "{filter}"],
        "cwd": "repo-root",
        "env": {},
        "timeout_seconds": 60,
        "expected_exit_codes": [0],
        "expected_artifacts": ["raw/report.xml"],
    }


def attempt(number: int = 1) -> dict[str, object]:
    return {
        "condition_id": CONDITION_ID,
        "attempt_number": number,
        "manifest_path": "manifest.locked.json",
        "mapping_path": "filters/java-mapping.json",
        "filter_config_path": "filters/java-filter.txt",
        "tool_profile_id": "jacoco-fixture",
        "command": command(),
        "image_digest": DIGEST,
        "container_name": "java-coverage-fixture",
        "recorded_at_utc": TIMESTAMP,
    }


def receipt() -> dict[str, object]:
    return {
        "command": command(),
        "started_at_utc": TIMESTAMP,
        "completed_at_utc": "2026-09-12T12:00:01Z",
        "native_exit_code": 0,
        "raw_artifact_paths": ["raw/report.xml"],
    }


def completed_result(number: int = 1) -> dict[str, object]:
    return {
        "condition_id": CONDITION_ID,
        "attempt_number": number,
        "result_status": "completed",
        "reason_code": None,
        "message": "Native output was normalized.",
        "started_at_utc": TIMESTAMP,
        "completed_at_utc": "2026-09-12T12:00:01Z",
        "execution_duration_seconds": 1.0,
        "native_exit_code": 0,
        "raw_artifact_paths": ["raw/report.xml"],
        "retry_reason": None if number == 1 else "controller-interrupted",
    }


class ArtifactStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.store = ArtifactStore(Path(self.temporary_directory.name) / "artifacts")
        self.recovery = AttemptRecovery(self.store)

    def test_classifies_sources_and_rebuildable_projections(self) -> None:
        self.assertEqual(
            self.store.classify("conditions/example/attempts/attempt-1/attempt.json"),
            ArtifactKind.IMMUTABLE_SOURCE,
        )
        self.assertEqual(
            self.store.classify("coverage-results.csv"),
            ArtifactKind.PROJECTION,
        )

        with self.assertRaises(ArtifactStoreError):
            self.store.write_immutable_bytes("coverage-results.csv", b"evidence")
        with self.assertRaises(ArtifactStoreError):
            self.store.write_projection_bytes("raw/native.log", b"projection")

    def test_refuses_to_overwrite_immutable_evidence_but_rebuilds_csv(self) -> None:
        path = "raw/preflight/evidence.json"
        self.store.write_immutable_bytes(path, b"first")
        with self.assertRaises(ImmutableArtifactError):
            self.store.write_immutable_bytes(path, b"second")
        self.assertEqual(self.store.path(path).read_bytes(), b"first")

        projection = self.store.rebuild_csv("coverage-results", [])
        self.store.rebuild_csv("coverage-results", [])
        self.assertEqual(projection.read_text(encoding="utf-8").count("\n"), 1)

    def test_copies_native_file_as_immutable_evidence(self) -> None:
        source = Path(self.temporary_directory.name) / "native-output.xml"
        source.write_bytes(b"first native output")

        destination = self.store.write_immutable_file("raw/native-output.xml", source)
        source.write_bytes(b"changed source")

        self.assertEqual(destination.read_bytes(), b"first native output")
        with self.assertRaises(ImmutableArtifactError):
            self.store.write_immutable_file("raw/native-output.xml", source)

    def test_valid_receipt_is_normalized_without_native_reexecution(self) -> None:
        self.store.write_attempt(ATTEMPT_PATH, attempt())
        self.store.write_immutable_bytes(
            f"{ATTEMPT_PATH}/raw/report.xml",
            b"<report />",
        )
        self.store.write_native_exit(ATTEMPT_PATH, receipt())

        normalized = self.recovery.recover(
            ATTEMPT_PATH,
            is_container_active=lambda _: False,
            normalize_receipt=lambda _, __: completed_result(),
        )

        self.assertEqual(normalized.disposition, RecoveryDisposition.REUSE_RESULT)
        self.assertEqual(
            self.store.read_result(ATTEMPT_PATH)["result_status"],
            "completed",
        )

    def test_inactive_container_without_receipt_seals_technical_failure_then_allows_retry(
        self,
    ) -> None:
        self.store.write_attempt(ATTEMPT_PATH, attempt())
        checked_containers: list[str] = []

        outcome = self.recovery.recover(
            ATTEMPT_PATH,
            is_container_active=lambda name: checked_containers.append(name) or False,
        )

        self.assertEqual(checked_containers, ["java-coverage-fixture"])
        self.assertEqual(outcome.disposition, RecoveryDisposition.RETRY_ALLOWED)
        self.assertEqual(
            self.store.read_result(ATTEMPT_PATH)["result_status"],
            "failed-technical",
        )
        self.assertEqual(
            self.recovery.next_attempt_number(
                CONDITION_ID,
                is_container_active=lambda _: False,
            ),
            2,
        )

    def test_active_or_unknown_container_is_not_classified_as_technical_failure(
        self,
    ) -> None:
        self.store.write_attempt(ATTEMPT_PATH, attempt())
        active = self.recovery.recover(
            ATTEMPT_PATH,
            is_container_active=lambda _: True,
        )
        self.assertEqual(active.disposition, RecoveryDisposition.CONTAINER_ACTIVE)
        self.assertFalse(self.store.path(f"{ATTEMPT_PATH}/result.json").exists())

        unknown = self.recovery.recover(
            ATTEMPT_PATH,
            is_container_active=lambda _: (_ for _ in ()).throw(
                RuntimeError("Docker unavailable")
            ),
        )
        self.assertEqual(
            unknown.disposition,
            RecoveryDisposition.CONTAINER_STATE_UNKNOWN,
        )
        self.assertFalse(self.store.path(f"{ATTEMPT_PATH}/result.json").exists())

    def test_invalid_receipt_is_sealed_as_invalid_without_reexecution(self) -> None:
        self.store.write_attempt(ATTEMPT_PATH, attempt())
        self.store.write_immutable_bytes(
            f"{ATTEMPT_PATH}/native-exit.json",
            b"not JSON",
        )

        outcome = self.recovery.recover(
            ATTEMPT_PATH,
            is_container_active=lambda _: self.fail(
                "receipt recovery must not query Docker"
            ),
        )

        self.assertEqual(outcome.disposition, RecoveryDisposition.BLOCKED)
        self.assertEqual(
            self.store.read_result(ATTEMPT_PATH)["result_status"],
            "invalid",
        )

    def test_second_technical_failure_blocks_a_third_attempt(self) -> None:
        self.store.write_attempt(ATTEMPT_PATH, attempt())
        self.recovery.recover(ATTEMPT_PATH, is_container_active=lambda _: False)
        self.store.write_attempt(ATTEMPT_TWO_PATH, attempt(2))
        second_outcome = self.recovery.recover(
            ATTEMPT_TWO_PATH,
            is_container_active=lambda _: False,
        )

        self.assertEqual(second_outcome.disposition, RecoveryDisposition.BLOCKED)
        with self.assertRaises(AttemptStateError) as context:
            self.recovery.next_attempt_number(
                CONDITION_ID,
                is_container_active=lambda _: False,
            )
        self.assertIn("no third attempt", str(context.exception))

        invalid_third = attempt(3)
        with self.assertRaises(ContractValidationError):
            self.store.write_attempt(
                f"conditions/{CONDITION_ID}/attempts/attempt-3",
                invalid_third,
            )

    def test_completed_result_can_rebuild_missing_projection_without_reexecution(
        self,
    ) -> None:
        self.store.write_attempt(ATTEMPT_PATH, attempt())
        self.store.write_immutable_bytes(
            f"{ATTEMPT_PATH}/raw/report.xml",
            b"<report />",
        )
        self.store.write_result(ATTEMPT_PATH, completed_result())

        outcome = self.recovery.recover(
            ATTEMPT_PATH,
            is_container_active=lambda _: self.fail(
                "completed output must not query Docker"
            ),
        )
        self.store.rebuild_csv("pilot-runs", [])

        self.assertEqual(outcome.disposition, RecoveryDisposition.REUSE_RESULT)
        self.assertTrue(self.store.path("pilot-runs.csv").is_file())

    def test_result_must_match_its_attempt_and_reference_expected_artifacts(
        self,
    ) -> None:
        self.store.write_attempt(ATTEMPT_PATH, attempt())
        self.store.write_immutable_bytes(
            f"{ATTEMPT_PATH}/raw/report.xml",
            b"<report />",
        )
        result = completed_result()
        result["condition_id"] = "python-general-coverage-coverage-py-full"

        with self.assertRaises(AttemptStateError):
            self.store.write_result(ATTEMPT_PATH, result)

        incomplete = completed_result()
        incomplete["raw_artifact_paths"] = []
        with self.assertRaises(ArtifactStoreError):
            self.store.write_result(ATTEMPT_PATH, incomplete)

    def test_missing_expected_receipt_output_becomes_invalid(self) -> None:
        self.store.write_attempt(ATTEMPT_PATH, attempt())
        self.store.write_native_exit(ATTEMPT_PATH, receipt())

        outcome = self.recovery.recover(
            ATTEMPT_PATH,
            is_container_active=lambda _: self.fail(
                "receipt recovery must not query Docker"
            ),
        )

        self.assertEqual(outcome.disposition, RecoveryDisposition.BLOCKED)
        self.assertEqual(
            self.store.read_result(ATTEMPT_PATH)["reason_code"],
            "native-evidence-invalid",
        )

if __name__ == "__main__":
    unittest.main()
