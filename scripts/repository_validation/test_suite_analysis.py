from __future__ import annotations

import re
from pathlib import PurePosixPath
from typing import Iterable

from repository_validation.test_validation_models import (
    TestInspectionResult,
    TestValidationThresholds,
)

PYTHON_CONFIG_FILES = {"pyproject.toml", "pytest.ini", "tox.ini", "setup.cfg"}
JAVA_CONFIG_FILES = {"pom.xml", "build.gradle", "build.gradle.kts"}
MAX_FRAMEWORK_EVIDENCE_LENGTH = 30000

PYTHON_TEST_FUNCTION_RE = re.compile(
    r"(?m)^\s*(?:async\s+def|def)\s+(test_[A-Za-z0-9_]*)\s*\("
)
JAVA_TEST_ANNOTATION_RE = re.compile(r"(?m)^\s*@Test(?:\s*\([^)]*\))?\s*$")


def analyze_repository_tests(
    language: str,
    tree_entries: list[dict[str, object]],
    file_contents: dict[str, str],
    thresholds: TestValidationThresholds,
) -> TestInspectionResult:
    normalized_language = language.strip().lower()
    blob_paths = _blob_paths(tree_entries)

    if normalized_language == "python":
        return _analyze_python_tests(blob_paths, file_contents, thresholds)
    if normalized_language == "java":
        return _analyze_java_tests(blob_paths, file_contents, thresholds)

    return TestInspectionResult(
        framework_detected="",
        framework_evidence="",
        test_case_count=0,
        test_files_count=0,
        validation_reasons="language is not python/java",
        tests_approved="rejected",
    )


def candidate_files_for_language(language: str, tree_entries: list[dict[str, object]]) -> list[str]:
    normalized_language = language.strip().lower()
    blob_paths = _blob_paths(tree_entries)

    if normalized_language == "python":
        config_files = [path for path in blob_paths if PurePosixPath(path).name in PYTHON_CONFIG_FILES]
        test_files = [path for path in blob_paths if _is_python_test_file(path)]
        return sorted(set(config_files + test_files))

    if normalized_language == "java":
        config_files = [path for path in blob_paths if PurePosixPath(path).name in JAVA_CONFIG_FILES]
        test_files = [path for path in blob_paths if _is_java_test_file(path)]
        return sorted(set(config_files + test_files))

    return []


def _blob_paths(tree_entries: list[dict[str, object]]) -> list[str]:
    paths: list[str] = []
    for entry in tree_entries:
        if entry.get("type") != "blob":
            continue
        path = entry.get("path")
        if isinstance(path, str):
            paths.append(path)
    return paths


def _analyze_python_tests(
    blob_paths: list[str], file_contents: dict[str, str], thresholds: TestValidationThresholds
) -> TestInspectionResult:
    detected_frameworks: set[str] = set()
    evidence: list[str] = []

    candidate_test_files = [path for path in blob_paths if _is_python_test_file(path)]
    config_files = [path for path in blob_paths if PurePosixPath(path).name in PYTHON_CONFIG_FILES]

    if candidate_test_files:
        evidence.append(f"python test file conventions in {len(candidate_test_files)} file(s)")

    for path in config_files:
        content = file_contents.get(path, "")
        lowered = content.lower()
        if "pytest" in lowered:
            detected_frameworks.add("pytest")
            evidence.append(f"pytest config in {path}")
        if "unittest" in lowered:
            detected_frameworks.add("unittest")
            evidence.append(f"unittest config in {path}")

    test_case_count = 0
    for path in candidate_test_files:
        content = file_contents.get(path, "")
        lowered = content.lower()
        if "import pytest" in lowered or "from pytest" in lowered:
            detected_frameworks.add("pytest")
            evidence.append(f"pytest import in {path}")
        if "import unittest" in lowered or "from unittest" in lowered:
            detected_frameworks.add("unittest")
            evidence.append(f"unittest import in {path}")
        test_case_count += len(PYTHON_TEST_FUNCTION_RE.findall(content))

    if not detected_frameworks and candidate_test_files and test_case_count > 0:
        detected_frameworks.add("pytest/unittest-conventions")
        evidence.append("python test naming and directory conventions")

    return _build_result(
        detected_frameworks=detected_frameworks,
        evidence=evidence,
        test_case_count=test_case_count,
        test_files_count=len(candidate_test_files),
        thresholds=thresholds,
    )


def _analyze_java_tests(
    blob_paths: list[str], file_contents: dict[str, str], thresholds: TestValidationThresholds
) -> TestInspectionResult:
    detected_frameworks: set[str] = set()
    evidence: list[str] = []

    candidate_test_files = [path for path in blob_paths if _is_java_test_file(path)]
    config_files = [path for path in blob_paths if PurePosixPath(path).name in JAVA_CONFIG_FILES]

    if candidate_test_files:
        evidence.append(f"java test file conventions in {len(candidate_test_files)} file(s)")

    for path in config_files:
        lowered = file_contents.get(path, "").lower()
        if "junit" in lowered:
            detected_frameworks.add("junit")
            evidence.append(f"junit dependency/config in {path}")
        if "testng" in lowered:
            detected_frameworks.add("testng")
            evidence.append(f"testng dependency/config in {path}")

    test_case_count = 0
    for path in candidate_test_files:
        content = file_contents.get(path, "")
        lowered = content.lower()
        if "org.junit" in lowered:
            detected_frameworks.add("junit")
            evidence.append(f"junit import in {path}")
        if "org.testng" in lowered:
            detected_frameworks.add("testng")
            evidence.append(f"testng import in {path}")
        test_case_count += len(JAVA_TEST_ANNOTATION_RE.findall(content))

    if not detected_frameworks and candidate_test_files and test_case_count > 0:
        detected_frameworks.add("junit/testng-conventions")
        evidence.append("java @Test usage in conventional test paths")

    return _build_result(
        detected_frameworks=detected_frameworks,
        evidence=evidence,
        test_case_count=test_case_count,
        test_files_count=len(candidate_test_files),
        thresholds=thresholds,
    )


def _build_result(
    *,
    detected_frameworks: set[str],
    evidence: Iterable[str],
    test_case_count: int,
    test_files_count: int,
    thresholds: TestValidationThresholds,
) -> TestInspectionResult:
    reasons: list[str] = []
    if not detected_frameworks:
        reasons.append("test framework was not detected")
    if test_case_count < thresholds.min_test_cases:
        reasons.append(f"repository has fewer than {thresholds.min_test_cases} detected test cases")

    return TestInspectionResult(
        framework_detected=", ".join(sorted(detected_frameworks)),
        framework_evidence=_format_framework_evidence(evidence),
        test_case_count=test_case_count,
        test_files_count=test_files_count,
        validation_reasons="; ".join(reasons),
        tests_approved="approved" if not reasons else "rejected",
    )


def _deduplicate_preserve_order(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        result.append(value)
    return result


def _format_framework_evidence(values: Iterable[str]) -> str:
    ordered_values = _deduplicate_preserve_order(values)
    full_text = "; ".join(ordered_values)
    if len(full_text) <= MAX_FRAMEWORK_EVIDENCE_LENGTH:
        return full_text

    kept_values: list[str] = []
    for index, value in enumerate(ordered_values):
        remaining_count = len(ordered_values) - (index + 1)
        suffix = f"; +{remaining_count} more evidence item(s) omitted for spreadsheet compatibility"
        candidate_values = kept_values + [value]
        candidate_text = "; ".join(candidate_values)
        if remaining_count > 0:
            candidate_text += suffix
        if len(candidate_text) > MAX_FRAMEWORK_EVIDENCE_LENGTH:
            break
        kept_values.append(value)

    omitted_count = len(ordered_values) - len(kept_values)
    trimmed_text = "; ".join(kept_values)
    if omitted_count > 0:
        trimmed_text += (
            f"; +{omitted_count} more evidence item(s) omitted for spreadsheet compatibility"
        )
    return trimmed_text


def _is_python_test_file(path: str) -> bool:
    posix_path = PurePosixPath(path)
    name = posix_path.name
    if posix_path.suffix != ".py":
        return False
    if name.startswith("test_") or name.endswith("_test.py"):
        return True
    return "tests" in posix_path.parts


def _is_java_test_file(path: str) -> bool:
    posix_path = PurePosixPath(path)
    name = posix_path.name
    if posix_path.suffix != ".java":
        return False
    if name.endswith(("Test.java", "Tests.java", "IT.java")):
        return True
    return tuple(posix_path.parts[:3]) == ("src", "test", "java")
