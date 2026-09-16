from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from temporal_analysis.mutpy import (
    MUTPY_VERSION,
    REQUIRED_MUTPY_CAPABILITIES,
    MutPyQualificationError,
    load_mutpy_qualification,
    qualification_from_document,
)


FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "mutpy-python"
QUALIFICATION_PATH = FIXTURE_ROOT / "mutpy-0.6.1-tornado-qualification.json"
EXPECTED_OPERATORS = {
    "AOD",
    "AOR",
    "ASR",
    "BCR",
    "CDI",
    "COD",
    "COI",
    "CRP",
    "DDL",
    "EHD",
    "EXS",
    "IHD",
    "IOD",
    "IOP",
    "LCR",
    "LOD",
    "LOR",
    "OIL",
    "RIL",
    "ROR",
    "SCD",
    "SCI",
    "SDI",
    "SDL",
    "SIR",
    "SVD",
    "ZIL",
}


class MutPyQualificationTests(unittest.TestCase):
    def test_native_enumeration_failure_rejects_adapter_and_permits_t14(self) -> None:
        qualification = load_mutpy_qualification(QUALIFICATION_PATH)

        self.assertEqual(qualification.tool_version, MUTPY_VERSION)
        self.assertEqual(
            tuple(check.requirement for check in qualification.checks),
            REQUIRED_MUTPY_CAPABILITIES,
        )
        self.assertEqual(
            tuple(check.result for check in qualification.checks),
            (
                "passed",
                "passed",
                "passed",
                "failed",
                "passed",
                "not-run",
                "not-run",
            ),
        )
        self.assertEqual(
            qualification.failed_requirements,
            ("opportunity-enumeration",),
        )
        self.assertEqual(qualification.status, "failed")
        self.assertFalse(qualification.adapter_permitted)
        self.assertTrue(qualification.fallback_permitted)
        self.assertEqual(
            qualification.candidate.anchor_sha,
            "98fa527474b163b344001b5477c8347e7be2566b",
        )
        self.assertEqual(qualification.environment.runtime_versions["python"], "3.11.14")
        for check in qualification.checks:
            self.assertTrue((FIXTURE_ROOT / check.evidence_path).is_file())

    def test_native_evidence_preserves_baseline_catalog_and_failure(self) -> None:
        baseline = _raw_json("baseline.json")
        pytest_receipt = _raw_json("pytest-runner.json")
        enumeration = _raw_json("opportunity-enumeration.json")
        catalog = _raw_json("mutpy-operator-catalog.json")
        full_filter = _raw_json("mutpy-full-filter.json")
        diagnostic_filter = _raw_json("diagnostic-asyncio-filter.json")

        self.assertEqual(baseline["exit_code"], 0)
        baseline_log = _raw_text("baseline.stderr.log")
        self.assertIn("Ran 1314 tests", baseline_log)
        self.assertIn("OK (skipped=6)", baseline_log)
        self.assertEqual(pytest_receipt["exit_code"], 0)
        self.assertIn("11 tests passed", _raw_text("pytest-runner.stdout.log"))
        self.assertEqual(enumeration["exit_code"], 1)
        failure = _raw_text("opportunity-enumeration.stderr.log")
        self.assertIn("mutpy/operators/inheritance.py", failure)
        self.assertIn("AttributeError: 'If' object has no attribute 'name'", failure)
        diagnostic = _raw_text("iod-asyncio-diagnostic.stderr.log")
        self.assertIn("AttributeError: 'If' object has no attribute 'name'", diagnostic)
        self.assertEqual(len(full_filter["targets"]), 34)
        self.assertNotIn(
            "tornado/platform/__init__.py",
            {item["source_path"] for item in full_filter["targets"]},
        )
        self.assertEqual(
            diagnostic_filter["targets"],
            [
                {
                    "module": "tornado.platform.asyncio",
                    "source_path": "tornado/platform/asyncio.py",
                }
            ],
        )

        operators = catalog["operators"]
        self.assertEqual({item["operator"] for item in operators}, EXPECTED_OPERATORS)
        self.assertEqual(len(operators), 27)
        self.assertEqual(len({item["operator"] for item in operators}), 27)

    def test_rejects_missing_out_of_order_or_premature_not_run_checks(self) -> None:
        document = _qualification_document()
        document["checks"] = document["checks"][:-1]
        with self.assertRaisesRegex(MutPyQualificationError, "every required capability"):
            qualification_from_document(document)

        document = _qualification_document()
        document["checks"][0]["result"] = "not-run"
        with self.assertRaisesRegex(MutPyQualificationError, "earlier recorded failure"):
            qualification_from_document(document)

        document = _qualification_document()
        document["checks"][0], document["checks"][1] = (
            document["checks"][1],
            document["checks"][0],
        )
        with self.assertRaisesRegex(MutPyQualificationError, "every required capability"):
            qualification_from_document(document)

    def test_rejects_version_drift_unsafe_evidence_and_duplicate_json_keys(self) -> None:
        document = _qualification_document()
        document["checks"][0]["tool_version"] = "0.6.2"
        with self.assertRaisesRegex(MutPyQualificationError, "fixed version"):
            qualification_from_document(document)

        document = _qualification_document()
        document["checks"][0]["evidence_path"] = "../outside.log"
        with self.assertRaisesRegex(MutPyQualificationError, "unsafe"):
            qualification_from_document(document)

        document = _qualification_document()
        del document["environment"]["runtime_versions"]["twisted"]
        with self.assertRaisesRegex(MutPyQualificationError, "complete approved"):
            qualification_from_document(document)

        with tempfile.TemporaryDirectory() as temporary_directory:
            malformed = Path(temporary_directory) / "qualification.json"
            malformed.write_text(
                '{"tool":"mutpy","tool":"mutpy","tool_version":"0.6.1"}',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(MutPyQualificationError, "duplicate object key"):
                load_mutpy_qualification(malformed)

    def test_complete_evidence_is_the_only_path_that_permits_an_adapter(self) -> None:
        document = _qualification_document()
        for check in document["checks"]:
            check["result"] = "passed"
        qualification = qualification_from_document(document)

        self.assertEqual(qualification.status, "approved")
        self.assertTrue(qualification.adapter_permitted)
        self.assertFalse(qualification.fallback_permitted)


def _qualification_document() -> dict[str, object]:
    return json.loads(QUALIFICATION_PATH.read_text(encoding="utf-8"))


def _raw_json(name: str) -> dict[str, object]:
    document = json.loads((FIXTURE_ROOT / "raw" / name).read_text(encoding="utf-8"))
    assert isinstance(document, dict)
    return document


def _raw_text(name: str) -> str:
    return (FIXTURE_ROOT / "raw" / name).read_text(encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
