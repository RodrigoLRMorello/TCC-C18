from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from importlib import resources
from pathlib import Path
from typing import Any

TESTS_ROOT = Path(__file__).resolve().parent
PACKAGE_ROOT = TESTS_ROOT.parent
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(TESTS_ROOT))

from jsonschema import Draft202012Validator

from document_cases import Change, InvalidCase, assert_invalid_cases, remove_field, set_field
from temporal_analysis.json_documents import (
    SCHEMA_FILE_SUFFIX,
    SCHEMA_ID_PREFIX,
    DocumentProblem,
    InvalidDocumentError,
    load_document,
    parse_json_document,
    read_json_document,
    validate_document,
)

PRELIMINARY_EXAMPLE = PACKAGE_ROOT / "examples" / "pilot-input.json"
RELATIVE_PATH_RULE = "must be a relative path"


def set_first_profile(value: Any) -> Change:
    return set_field(("project_profiles", 0), value)


class TestReadingJson(unittest.TestCase):
    def test_parses_a_valid_object(self) -> None:
        document = parse_json_document('{"stage": "preliminary"}', "inline")

        self.assertEqual(document, {"stage": "preliminary"})

    def test_rejects_duplicate_keys(self) -> None:
        with self.assertRaises(InvalidDocumentError) as context:
            parse_json_document('{"stage": "preliminary", "stage": "locked"}', "inline")

        self.assertEqual(
            context.exception.problems,
            (DocumentProblem("$..stage", "key appears more than once in the same object"),),
        )

    def test_rejects_malformed_json_with_its_position(self) -> None:
        with self.assertRaises(InvalidDocumentError) as context:
            parse_json_document('{"stage": }', "inline")

        (problem,) = context.exception.problems
        self.assertEqual(problem.field, "$")
        self.assertIn("malformed JSON at line 1, column 11", problem.reason)

    def test_rejects_non_standard_numbers(self) -> None:
        for value in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(value=value):
                with self.assertRaises(InvalidDocumentError) as context:
                    parse_json_document(f'{{"queue_version": {value}}}', "inline")

                (problem,) = context.exception.problems
                self.assertIn(f"non-standard JSON value {value}", problem.reason)

    def test_rejects_files_that_are_not_plain_utf8_json(self) -> None:
        contents = {
            "invalid UTF-8": b'{"stage": "\xff"}',
            "UTF-8 with byte order mark": b'\xef\xbb\xbf{"stage": "preliminary"}',
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "document.json"
            for label, raw in contents.items():
                with self.subTest(label):
                    path.write_bytes(raw)

                    with self.assertRaises(InvalidDocumentError) as context:
                        read_json_document(path)

                    (problem,) = context.exception.problems
                    self.assertEqual(problem.field, "$")


class TestPackageSchemas(unittest.TestCase):
    def test_every_schema_is_valid_and_declares_its_id(self) -> None:
        schema_directory = resources.files("temporal_analysis").joinpath("schemas")
        schema_files = [
            entry for entry in schema_directory.iterdir() if entry.name.endswith(SCHEMA_FILE_SUFFIX)
        ]

        self.assertGreater(len(schema_files), 0)
        for entry in schema_files:
            with self.subTest(schema=entry.name):
                schema = json.loads(entry.read_text(encoding="utf-8"))

                Draft202012Validator.check_schema(schema)
                expected_id = SCHEMA_ID_PREFIX + entry.name.removesuffix(SCHEMA_FILE_SUFFIX)
                self.assertEqual(schema["$id"], expected_id)

    def test_unknown_schema_name_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            validate_document({}, "no-such-schema", "inline")


class TestPreliminaryManifest(unittest.TestCase):
    def setUp(self) -> None:
        self.example = json.loads(PRELIMINARY_EXAMPLE.read_text(encoding="utf-8"))

    def test_example_is_valid(self) -> None:
        document = load_document(PRELIMINARY_EXAMPLE, "manifest-preliminary")

        self.assertEqual(document["stage"], "preliminary")
        self.assertEqual(len(document["project_profiles"]), 6)

    def test_nested_relative_paths_are_accepted(self) -> None:
        document = copy.deepcopy(self.example)
        set_first_profile("profiles/java/csv.profile.json")(document)

        validate_document(document, "manifest-preliminary", "inline")

    def test_invalid_documents_report_field_and_reason(self) -> None:
        cases: list[InvalidCase] = [
            ("missing stage", remove_field(("stage",)),
             "$.stage", "required field is missing"),
            ("missing screening", remove_field(("screening",)),
             "$.screening", "required field is missing"),
            ("other stage", set_field(("stage",), "locked"),
             "$.stage", "'preliminary' was expected"),
            ("schema version 2", set_field(("manifest_schema_version",), 2),
             "$.manifest_schema_version", "1 was expected"),
            ("queue version as text", set_field(("queue_version",), "1"),
             "$.queue_version", "1 was expected"),
            ("unknown root field", set_field(("notes",), "draft"),
             "$.notes", "unknown field"),
            ("unknown screening field", set_field(("screening", "minimum_stars"), 100),
             "$.screening.minimum_stars", "unknown field"),
            ("other inactivity threshold",
             set_field(("screening", "maximum_inactivity_months"), 12),
             "$.screening.maximum_inactivity_months", "6 was expected"),
            ("five profiles", lambda d: d["project_profiles"].pop(),
             "$.project_profiles", "is too short"),
            ("seven profiles", lambda d: d["project_profiles"].append("profiles/extra.json"),
             "$.project_profiles", "is too long"),
            ("repeated profile", set_field(("project_profiles", 5), "profiles/java-csv.json"),
             "$.project_profiles", "non-unique elements"),
            ("path is not text", set_first_profile(7),
             "$.project_profiles[0]", "is not of type 'string'"),
            ("absolute path", set_first_profile("/profiles/java-csv.json"),
             "$.project_profiles[0]", RELATIVE_PATH_RULE),
            ("drive letter", set_first_profile("C:/profiles/java-csv.json"),
             "$.project_profiles[0]", RELATIVE_PATH_RULE),
            ("URI", set_first_profile("https://example.org/java-csv.json"),
             "$.project_profiles[0]", RELATIVE_PATH_RULE),
            ("backslash", set_first_profile("profiles\\java-csv.json"),
             "$.project_profiles[0]", RELATIVE_PATH_RULE),
            ("parent segment", set_first_profile("../profiles/java-csv.json"),
             "$.project_profiles[0]", RELATIVE_PATH_RULE),
            ("dot segment", set_first_profile("profiles/./java-csv.json"),
             "$.project_profiles[0]", RELATIVE_PATH_RULE),
            ("empty segment", set_first_profile("profiles//java-csv.json"),
             "$.project_profiles[0]", RELATIVE_PATH_RULE),
            ("trailing slash", set_first_profile("profiles/"),
             "$.project_profiles[0]", RELATIVE_PATH_RULE),
        ]

        assert_invalid_cases(self, self.example, "manifest-preliminary", cases)

    def test_every_problem_is_reported_in_a_stable_order(self) -> None:
        document = copy.deepcopy(self.example)
        remove_field(("stage",))(document)
        set_field(("notes",), "draft")(document)
        set_first_profile("/absolute.json")(document)

        with self.assertRaises(InvalidDocumentError) as context:
            validate_document(document, "manifest-preliminary", "inline")

        self.assertEqual(
            [problem.field for problem in context.exception.problems],
            ["$.notes", "$.project_profiles[0]", "$.stage"],
        )
        self.assertIn("inline is invalid:", str(context.exception))

    def test_array_positions_are_ordered_as_numbers(self) -> None:
        error = InvalidDocumentError(
            "inline",
            [
                DocumentProblem("$.conditions[10].window", "b"),
                DocumentProblem("$.conditions[2].window", "b"),
                DocumentProblem("$.conditions", "a"),
                DocumentProblem("$.conditions[2].window", "a"),
            ],
        )

        self.assertEqual(
            [(problem.field, problem.reason) for problem in error.problems],
            [
                ("$.conditions", "a"),
                ("$.conditions[2].window", "a"),
                ("$.conditions[2].window", "b"),
                ("$.conditions[10].window", "b"),
            ],
        )


if __name__ == "__main__":
    unittest.main()
