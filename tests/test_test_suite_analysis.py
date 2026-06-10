from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from repository_validation.test_suite_analysis import (
    analyze_repository_tests,
    candidate_files_for_language,
)
from repository_validation.test_validation_models import TestValidationThresholds


class TestTestSuiteAnalysis(unittest.TestCase):
    def test_detects_pytest_and_counts_python_test_cases(self) -> None:
        tree_entries = [
            {"path": "pyproject.toml", "type": "blob"},
            {"path": "tests/test_api.py", "type": "blob"},
        ]
        file_contents = {
            "pyproject.toml": "[tool.pytest.ini_options]\naddopts = '-q'\n",
            "tests/test_api.py": (
                "import pytest\n\n"
                "def test_one():\n    assert True\n\n"
                "class TestSuite:\n"
                "    def test_two(self):\n        assert True\n"
            ),
        }

        result = analyze_repository_tests(
            "Python", tree_entries, file_contents, TestValidationThresholds(min_test_cases=2)
        )

        self.assertEqual(result.framework_detected, "pytest")
        self.assertEqual(result.test_case_count, 2)
        self.assertEqual(result.test_files_count, 1)
        self.assertEqual(result.tests_approved, "approved")

    def test_detects_unittest_and_rejects_below_threshold(self) -> None:
        tree_entries = [{"path": "tests/test_math.py", "type": "blob"}]
        file_contents = {
            "tests/test_math.py": (
                "import unittest\n\n"
                "class TestMath(unittest.TestCase):\n"
                "    def test_add(self):\n        self.assertEqual(2, 2)\n"
            )
        }

        result = analyze_repository_tests(
            "Python", tree_entries, file_contents, TestValidationThresholds(min_test_cases=2)
        )

        self.assertEqual(result.framework_detected, "unittest")
        self.assertIn("fewer than 2 detected test cases", result.validation_reasons)
        self.assertEqual(result.tests_approved, "rejected")

    def test_detects_junit_and_counts_annotations(self) -> None:
        tree_entries = [
            {"path": "pom.xml", "type": "blob"},
            {"path": "src/test/java/org/example/SampleTest.java", "type": "blob"},
        ]
        file_contents = {
            "pom.xml": "<dependency>junit-jupiter</dependency>",
            "src/test/java/org/example/SampleTest.java": (
                "import org.junit.jupiter.api.Test;\n"
                "class SampleTest {\n"
                "    @Test\n"
                "    void first() {}\n"
                "    @Test\n"
                "    void second() {}\n"
                "}\n"
            ),
        }

        result = analyze_repository_tests(
            "Java", tree_entries, file_contents, TestValidationThresholds(min_test_cases=2)
        )

        self.assertEqual(result.framework_detected, "junit")
        self.assertEqual(result.test_case_count, 2)
        self.assertEqual(result.tests_approved, "approved")

    def test_detects_testng_from_gradle(self) -> None:
        tree_entries = [
            {"path": "build.gradle", "type": "blob"},
            {"path": "src/test/java/org/example/SampleIT.java", "type": "blob"},
        ]
        file_contents = {
            "build.gradle": "testImplementation 'org.testng:testng:7.10.2'",
            "src/test/java/org/example/SampleIT.java": (
                "import org.testng.annotations.Test;\n"
                "class SampleIT {\n"
                "    @Test\n"
                "    public void integration() {}\n"
                "}\n"
            ),
        }

        result = analyze_repository_tests(
            "Java", tree_entries, file_contents, TestValidationThresholds(min_test_cases=1)
        )

        self.assertEqual(result.framework_detected, "testng")
        self.assertEqual(result.test_case_count, 1)
        self.assertEqual(result.tests_approved, "approved")

    def test_rejects_when_no_framework_is_detected(self) -> None:
        tree_entries = [{"path": "src/main/python/latest_test_data.py", "type": "blob"}]

        result = analyze_repository_tests(
            "Python", tree_entries, {}, TestValidationThresholds(min_test_cases=1)
        )

        self.assertEqual(result.framework_detected, "")
        self.assertIn("test framework was not detected", result.validation_reasons)
        self.assertEqual(result.tests_approved, "rejected")

    def test_candidate_selection_ignores_production_file_named_test(self) -> None:
        tree_entries = [
            {"path": "src/main/python/latest_test_data.py", "type": "blob"},
            {"path": "tests/test_real.py", "type": "blob"},
        ]

        candidates = candidate_files_for_language("Python", tree_entries)

        self.assertEqual(candidates, ["tests/test_real.py"])

    def test_summarizes_very_large_framework_evidence_for_spreadsheets(self) -> None:
        tree_entries = [{"path": f"src/test/java/org/example/Test{i}Test.java", "type": "blob"} for i in range(1500)]
        tree_entries.insert(0, {"path": "pom.xml", "type": "blob"})
        file_contents = {"pom.xml": "<dependency>junit-jupiter</dependency>"}
        for i in range(1500):
            file_contents[f"src/test/java/org/example/Test{i}Test.java"] = (
                "import org.junit.jupiter.api.Test;\n"
                "class SampleTest {\n"
                "    @Test\n"
                "    void sample() {}\n"
                "}\n"
            )

        result = analyze_repository_tests(
            "Java", tree_entries, file_contents, TestValidationThresholds(min_test_cases=1)
        )

        self.assertLessEqual(len(result.framework_evidence), 30000)
        self.assertIn("omitted for spreadsheet compatibility", result.framework_evidence)


if __name__ == "__main__":
    unittest.main()
