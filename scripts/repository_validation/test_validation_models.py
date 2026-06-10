from __future__ import annotations

from dataclasses import dataclass


TEST_VALIDATION_FIELDNAMES = [
    "test_framework_detected",
    "test_framework_evidence",
    "test_case_count",
    "test_files_count",
    "test_validation_reasons",
    "tests_approved",
    "test_collection_error",
]


@dataclass(frozen=True)
class TestValidationThresholds:
    min_test_cases: int = 500


@dataclass(frozen=True)
class TestInspectionResult:
    framework_detected: str
    framework_evidence: str
    test_case_count: int
    test_files_count: int
    validation_reasons: str
    tests_approved: str

