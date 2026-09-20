from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from temporal_analysis.contracts import (
    ContractValidationError,
    DuplicateJsonKeyError,
    load_json,
    validate_document,
    validate_file,
)


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
FIXTURES_DIRECTORY = PACKAGE_ROOT / "tests" / "fixtures"
SHA = "a" * 40
FIXED_SHA = "b" * 40
DIGEST = f"sha256:{'c' * 64}"
TIMESTAMP = "2026-09-12T12:00:00Z"


def command() -> dict[str, object]:
    return {
        "argv": ["tool", "{repo}", "{output}", "{filter}"],
        "cwd": "repo-root",
        "env": {},
        "timeout_seconds": 60,
        "expected_exit_codes": [0],
        "expected_artifacts": ["raw/output.xml"],
    }


def environment() -> dict[str, object]:
    return {
        "environment_id": "java-fixture",
        "runtime": "docker",
        "image_recipe_path": "containers/java.Dockerfile",
        "runtime_versions": {"java": "17.0.0"},
        "dependencies_path": "containers/dependencies.txt",
        "user": "runner",
        "locale": "C.UTF-8",
        "timezone": "UTC",
        "network": "none",
        "image_digest": DIGEST,
    }


def tool_profile() -> dict[str, object]:
    return {
        "tool_profile_id": "jacoco-fixture",
        "tool": "jacoco",
        "tool_version": "1.0.0",
        "track": "coverage",
        "install_command": command(),
        "baseline_command": command(),
        "restricted_probe_command": command(),
        "run_command": command(),
        "native_format": "xml",
        "native_schema_path": "schemas/native.xml",
        "filter_contract": {
            "native_entity_type": "class",
            "application_stage": "instrumentation",
            "serialization": "newline-file",
            "argument_binding": "include-file",
            "observability_check": "report-entities",
        },
        "status_mapping": {},
        "evidence_paths": [],
    }


def unit(language: str, role: str) -> dict[str, object]:
    result: dict[str, object] = {
        "unit_id": f"{language}-{role}",
        "language": language,
        "role": role,
        "repository_family_id": f"{language}-fixture",
        "repository_url": f"https://fixtures.invalid/{language}",
        "anchor_sha": SHA,
        "anchor_committer_date_utc": TIMESTAMP,
        "production_roots": ["src/main"],
        "test_roots": ["src/test"],
        "excluded_paths": [],
        "test_inventory_path": f"inventories/{language}-tests.json",
        "environment_id": "java-fixture",
    }
    if role == "benchmark-defect":
        result.update(
            {
                "benchmark": "fixture-benchmark",
                "benchmark_revision": "fixture-1",
                "bug_id": "1",
                "fixed_sha": FIXED_SHA,
                "checkout_provenance_path": f"raw/{language}-checkout.json",
                "ground_truth_path": f"inventories/{language}-ground-truth.json",
            }
        )
    return result


def prepared_unit(language: str, role: str) -> dict[str, object]:
    base = {
        "unit_id": f"{language}-{role}",
        "scopes_path": f"inventories/{language}-{role}-scopes.json",
        "mapping_path": f"filters/{language}-{role}-mapping.json",
        "evidence_path": f"raw/{language}-{role}-evidence.json",
    }
    if role == "general":
        return {
            **base,
            "coverage_inventory_path": f"inventories/{language}-coverage.json",
            "operator_catalog_path": f"inventories/{language}-operators.json",
            "mutation_opportunities_path": f"inventories/{language}-opportunities.json",
            "mutation_target_paths": ["src/main/Target.java"],
        }
    return {
        **base,
        "entity_inventory_path": f"inventories/{language}-entities.json",
        "ground_truth_path": f"inventories/{language}-ground-truth.json",
    }


def screening() -> dict[str, int]:
    return {
        "minimum_age_months": 24,
        "maximum_inactivity_months": 6,
        "minimum_collected_tests": 100,
    }


def qualified_manifest() -> dict[str, object]:
    return {
        "manifest_schema_version": 1,
        "stage": "qualified",
        "queue_version": 1,
        "screening": screening(),
        "input_path": "manifest.input.json",
        "units": [
            unit("java", "general"),
            unit("java", "benchmark-defect"),
            unit("python", "general"),
            unit("python", "benchmark-defect"),
        ],
        "environments": [environment()],
        "tool_profiles": [tool_profile()],
        "qualification_path": "raw/preflight/qualification.json",
        "prepared_units": [
            prepared_unit("java", "general"),
            prepared_unit("java", "benchmark-defect"),
            prepared_unit("python", "general"),
            prepared_unit("python", "benchmark-defect"),
        ],
    }


def coverage_condition(identifier: str) -> dict[str, object]:
    return {
        "condition_id": identifier,
        "unit_id": "java-general",
        "language": "java",
        "role": "general",
        "track": "coverage",
        "tool": "jacoco",
        "tool_version": "1.0.0",
        "window": "full",
        "environment_id": "java-fixture",
        "tool_profile_id": "jacoco-fixture",
        "mapping_path": "filters/java-mapping.json",
        "filter_config_path": "filters/java-filter.txt",
        "command": command(),
        "inventory_path": "inventories/java-coverage.json",
    }


def preliminary_manifest() -> dict[str, object]:
    return {
        "manifest_schema_version": 1,
        "stage": "preliminary",
        "queue_version": 1,
        "screening": screening(),
        "project_profiles": [
            "profiles/java-csv.json",
            "profiles/java-jsoup.json",
            "profiles/java-codec.json",
            "profiles/python-tornado.json",
            "profiles/python-luigi.json",
            "profiles/python-scrapy.json",
        ],
    }


def valid_documents() -> dict[str, object]:
    qualified = qualified_manifest()
    locked = copy.deepcopy(qualified)
    locked.update(
        {
            "stage": "locked",
            "csv_contract_version": 2,
            "artifact_layout": "single-artifacts-root",
            "conditions": [
                coverage_condition(f"java-general-coverage-jacoco-full-{index}")
                for index in range(30)
            ],
        }
    )
    profile_environment = copy.deepcopy(environment())
    profile_environment.pop("image_digest")

    return {
        "manifest-preliminary": preliminary_manifest(),
        "manifest-qualified": qualified,
        "manifest-locked": locked,
        "project-profile": {
            "profile_id": "java-fixture",
            "language": "java",
            "repository_family_id": "java-fixture",
            "repository_url": "https://fixtures.invalid/java",
            "benchmark": "fixture-benchmark",
            "production_roots": ["src/main"],
            "test_roots": ["src/test"],
            "excluded_paths": [],
            "environment": profile_environment,
            "tools": [tool_profile()],
            "benchmark_commands": {"checkout-buggy": command()},
        },
        "coverage-inventory": {
            "unit_id": "java-general",
            "anchor_sha": SHA,
            "tool": "jacoco",
            "tool_version": "1.0.0",
            "raw_artifact_path": "raw/coverage.xml",
            "files": [{
                "source_path": "src/main/Target.java",
                "eligible_line_numbers": [1, 2],
                "covered_line_numbers": [1],
                "excluded_line_numbers": [],
            }],
        },
        "sfl-inventory": {
            "tests": [{"test_id": "case-1", "outcome": "failed", "raw_artifact_path": "raw/tests.json"}],
            "entities": [{"source_path": "src/main/Target.java", "line_number": 1}],
            "ground_truth": [{
                "source_path": "src/main/Target.java",
                "line_number": 1,
                "patch_path": "raw/patch.diff",
                "buggy_sha": SHA,
                "fixed_sha": FIXED_SHA,
            }],
        },
        "operator-catalog": {
            "tool": "pit",
            "tool_version": "1.0.0",
            "evidence_path": "raw/operators.txt",
            "families": [{"native_name": "MATH", "operators": ["MATH"]}],
        },
        "mutation-opportunities": {
            "opportunities": [{
                "source_path": "src/main/Target.java",
                "line_number": 1,
                "operator_family": "MATH",
                "operator_native": "MATH",
                "native_mutant_key": "fixture-key",
                "covered_by_baseline": True,
                "evidence_path": "raw/opportunity.json",
            }],
        },
        "decision-request": {
            "decision_id": "pilot-go-fixture",
            "kind": "pilot-go",
            "manifest_path": "manifest.locked.json",
            "evidence_paths": ["pilot-summary.md"],
        },
        "decisions": [{
            "decision_id": "pilot-go-fixture",
            "decision": "approve",
            "approved_by": "fixture-user",
            "decided_at_utc": TIMESTAMP,
            "request_path": "decisions/pilot-go.json",
        }],
        "attempt": {
            "condition_id": "java-general-coverage-jacoco-full",
            "attempt_number": 1,
            "manifest_path": "manifest.locked.json",
            "mapping_path": "filters/java-mapping.json",
            "filter_config_path": "filters/java-filter.txt",
            "tool_profile_id": "jacoco-fixture",
            "command": command(),
            "image_digest": DIGEST,
            "container_name": "java-coverage-fixture",
            "recorded_at_utc": TIMESTAMP,
        },
        "native-exit": {
            "command": command(),
            "started_at_utc": TIMESTAMP,
            "completed_at_utc": TIMESTAMP,
            "native_exit_code": 0,
            "raw_artifact_paths": ["raw/coverage.xml"],
        },
        "result": {
            "condition_id": "java-general-coverage-jacoco-full",
            "attempt_number": 1,
            "result_status": "failed-technical",
            "reason_code": "controller-interrupted",
            "message": "No native process start was recoverable.",
            "started_at_utc": None,
            "completed_at_utc": None,
            "execution_duration_seconds": None,
            "native_exit_code": None,
            "raw_artifact_paths": [],
            "retry_reason": None,
        },
    }


class ContractValidationTests(unittest.TestCase):
    def test_each_valid_document_passes_its_schema(self) -> None:
        for document_kind, document in valid_documents().items():
            with self.subTest(document_kind=document_kind):
                validate_document(document, document_kind)

    def test_preliminary_manifest_preserves_the_six_fixed_positions(self) -> None:
        example = load_json(PACKAGE_ROOT / "examples" / "manifest.preliminary.json")

        validate_document(example, "manifest-preliminary")

        self.assertEqual(example["project_profiles"], preliminary_manifest()["project_profiles"])

    def test_locked_manifest_preserves_qualified_provenance(self) -> None:
        qualified = qualified_manifest()
        locked = valid_documents()["manifest-locked"]

        self.assertEqual(locked["input_path"], qualified["input_path"])
        self.assertEqual(locked["qualification_path"], qualified["qualification_path"])
        self.assertEqual(locked["units"], qualified["units"])
        self.assertEqual(locked["prepared_units"], qualified["prepared_units"])

    def test_environment_accepts_only_the_approved_native_suite_sysctl(self) -> None:
        document = qualified_manifest()
        document["environments"][0]["sysctls"] = {
            "net.ipv4.ip_unprivileged_port_start": "1024"
        }
        validate_document(document, "manifest-qualified")

        document["environments"][0]["sysctls"] = {
            "net.ipv4.ip_unprivileged_port_start": "0"
        }
        with self.assertRaises(ContractValidationError):
            validate_document(document, "manifest-qualified")

        document["environments"][0]["sysctls"] = {"kernel.shmmax": "1024"}
        with self.assertRaises(ContractValidationError):
            validate_document(document, "manifest-qualified")

    def test_duplicate_key_identifies_the_field(self) -> None:
        with self.assertRaises(DuplicateJsonKeyError) as context:
            load_json(FIXTURES_DIRECTORY / "duplicate-key.json")

        self.assertIn("$.manifest_schema_version", str(context.exception))
        self.assertIn("duplicate", str(context.exception))

    def test_invalid_documents_identify_field_and_reason(self) -> None:
        cases = [
            ("unknown", "manifest-preliminary", lambda value: value.update({"unexpected": True}), "unexpected"),
            ("reference", "manifest-locked", lambda value: value["conditions"][0].update({"unit_id": "missing-unit"}), "does not reference a unit"),
            ("placeholder", "manifest-qualified", lambda value: value["units"][0].update({"repository_family_id": "$" + "{UNRESOLVED}"}), "unresolved placeholder"),
            ("type", "manifest-preliminary", lambda value: value["screening"].update({"minimum_age_months": "24"}), "$.screening.minimum_age_months"),
        ]
        for name, document_kind, mutate, expected in cases:
            with self.subTest(name=name):
                document = copy.deepcopy(valid_documents()[document_kind])
                mutate(document)
                with self.assertRaises(ContractValidationError) as context:
                    validate_document(document, document_kind)
                self.assertIn(expected, str(context.exception))

    def test_preliminary_profile_references_are_checked_when_loading_a_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            manifest_path = Path(temporary_directory) / "manifest.json"
            manifest_path.write_text(json.dumps(preliminary_manifest()), encoding="utf-8")

            with self.assertRaises(ContractValidationError) as context:
                validate_file(manifest_path, "manifest-preliminary")

        self.assertIn("$.project_profiles[0]", str(context.exception))
        self.assertIn("does not exist", str(context.exception))


if __name__ == "__main__":
    unittest.main()
