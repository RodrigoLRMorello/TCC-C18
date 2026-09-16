from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from temporal_analysis.cosmic_ray import (
    COSMIC_RAY_VERSION,
    REQUIRED_COSMIC_RAY_CAPABILITIES,
    CosmicRayQualificationError,
    load_cosmic_ray_qualification,
    qualification_from_document,
)


FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "cosmic-ray-python"
QUALIFICATION_PATH = FIXTURE_ROOT / "cosmic-ray-8.7.0-tornado-qualification.json"


class CosmicRayQualificationTests(unittest.TestCase):
    def test_incomplete_native_catalog_rejects_adapter_and_permits_t15(self) -> None:
        qualification = load_cosmic_ray_qualification(QUALIFICATION_PATH)

        self.assertEqual(qualification.tool_version, COSMIC_RAY_VERSION)
        self.assertEqual(
            tuple(check.requirement for check in qualification.checks),
            REQUIRED_COSMIC_RAY_CAPABILITIES,
        )
        self.assertEqual(
            tuple(check.result for check in qualification.checks),
            (
                "passed",
                "passed",
                "passed",
                "failed",
                "passed",
                "passed",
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
        self.assertEqual(qualification.mutpy_fallback.status, "failed")
        self.assertEqual(
            qualification.mutpy_fallback.failed_requirement,
            "opportunity-enumeration",
        )
        self.assertEqual(
            qualification.candidate.anchor_sha,
            "98fa527474b163b344001b5477c8347e7be2566b",
        )
        self.assertEqual(
            qualification.environment.runtime_versions["cosmic-ray"],
            COSMIC_RAY_VERSION,
        )
        self.assertTrue((FIXTURE_ROOT / qualification.mutpy_fallback.evidence_path).is_file())
        for check in qualification.checks:
            self.assertTrue((FIXTURE_ROOT / check.evidence_path).is_file())

    def test_native_evidence_preserves_catalog_filter_and_parameter_failure(self) -> None:
        installation = _raw_json("cosmic-ray-installation.json")
        baseline = _raw_json("cosmic-ray-pytest-baseline.json")
        catalog = _raw_json("cosmic-ray-operator-catalog.json")
        enumeration = _raw_json("cosmic-ray-enumerate-escape.json")
        dump = _raw_json("cosmic-ray-enumeration-dump.json")
        parameterized = _raw_json("cosmic-ray-parameterized-operators.json")

        self.assertEqual(installation["exit_code"], 0)
        self.assertIn("Version: 8.7.0", _raw_text("cosmic-ray-installation.stdout.log"))
        self.assertEqual(baseline["exit_code"], 0)
        self.assertEqual(catalog["exit_code"], 0)
        operators = _raw_text("cosmic-ray-operator-catalog.stdout.log").splitlines()
        self.assertEqual(len(operators), 213)
        self.assertIn("core/VariableReplacer", operators)
        self.assertIn("core/VariableInserter", operators)

        self.assertEqual(enumeration["exit_code"], 0)
        session_records = [
            json.loads(line)
            for line in _raw_text("cosmic-ray-enumeration-dump.stdout.log").splitlines()
        ]
        self.assertEqual(len(session_records), 483)
        mutations = [record[0]["mutations"][0] for record in session_records]
        self.assertEqual({item["module_path"] for item in mutations}, {"tornado/escape.py"})
        observed_operators = {item["operator_name"] for item in mutations}
        self.assertNotIn("core/VariableReplacer", observed_operators)
        self.assertNotIn("core/VariableInserter", observed_operators)
        self.assertTrue((FIXTURE_ROOT / "raw" / "escape-session.sqlite").is_file())
        self.assertEqual(dump["exit_code"], 0)

        self.assertEqual(parameterized["exit_code"], 1)
        failure = _raw_text("cosmic-ray-parameterized-operators.stderr.log")
        self.assertIn("TypeError: VariableReplacer.__init__()", failure)
        self.assertIn("cause_variable", failure)

    def test_rejects_missing_fallback_out_of_order_or_premature_not_run_checks(self) -> None:
        document = _qualification_document()
        del document["mutpy_fallback"]
        with self.assertRaisesRegex(CosmicRayQualificationError, "unexpected structure"):
            qualification_from_document(document)

        document = _qualification_document()
        document["mutpy_fallback"]["status"] = "approved"
        with self.assertRaisesRegex(CosmicRayQualificationError, "failed MutPy"):
            qualification_from_document(document)

        document = _qualification_document()
        document["checks"][0]["result"] = "not-run"
        with self.assertRaisesRegex(CosmicRayQualificationError, "earlier recorded failure"):
            qualification_from_document(document)

        document = _qualification_document()
        document["checks"][0], document["checks"][1] = (
            document["checks"][1],
            document["checks"][0],
        )
        with self.assertRaisesRegex(CosmicRayQualificationError, "every required capability"):
            qualification_from_document(document)

    def test_rejects_version_drift_unsafe_evidence_and_duplicate_json_keys(self) -> None:
        document = _qualification_document()
        document["checks"][0]["tool_version"] = "8.7.1"
        with self.assertRaisesRegex(CosmicRayQualificationError, "fixed version"):
            qualification_from_document(document)

        document = _qualification_document()
        document["mutpy_fallback"]["evidence_path"] = "../mutpy.json"
        with self.assertRaisesRegex(CosmicRayQualificationError, "unsafe"):
            qualification_from_document(document)

        document = _qualification_document()
        del document["environment"]["runtime_versions"]["twisted"]
        with self.assertRaisesRegex(CosmicRayQualificationError, "complete approved"):
            qualification_from_document(document)

        with tempfile.TemporaryDirectory() as temporary_directory:
            malformed = Path(temporary_directory) / "qualification.json"
            malformed.write_text(
                '{"tool":"cosmic-ray","tool":"cosmic-ray","tool_version":"8.7.0"}',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(CosmicRayQualificationError, "duplicate object key"):
                load_cosmic_ray_qualification(malformed)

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
