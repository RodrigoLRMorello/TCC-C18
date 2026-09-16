from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

TESTS_ROOT = Path(__file__).resolve().parent
PACKAGE_ROOT = TESTS_ROOT.parent
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(TESTS_ROOT))

from document_cases import InvalidCase, assert_invalid_cases, set_field
from temporal_analysis.csv_documents import (
    Column,
    CsvContract,
    format_decimal,
    parse_csv,
    read_csv,
    serialize_csv,
)
from temporal_analysis.json_documents import InvalidDocumentError

SAMPLE = CsvContract(
    name="sample",
    columns=(
        Column("name", "string"),
        Column("window", "enum", values=("full", "3", "6", "9", "12")),
        Column("count", "int", minimum=0),
        Column("ratio", "decimal", required=False, minimum=Decimal(0), maximum=Decimal(1)),
        Column("flag", "bool"),
        Column("moment", "timestamp", required=False),
        Column("path", "repo-path"),
    ),
    key=("name", "window"),
    order=("window", "name"),
)
HEADER = "name,window,count,ratio,flag,moment,path\n"


def row(**changes: Any) -> dict[str, Any]:
    values = {
        "name": "alpha",
        "window": "full",
        "count": 2,
        "ratio": Decimal("0.5"),
        "flag": True,
        "moment": datetime(2026, 1, 31, 12, 0, tzinfo=timezone.utc),
        "path": "src/main/java/fixture/Old.java",
    }
    values.update(changes)
    return values


def serialize(rows: Any, _contract_name: str = "", _source: str = "") -> None:
    serialize_csv(SAMPLE, rows)


def parse(text: str) -> list[dict[str, Any]]:
    return parse_csv(SAMPLE, text, "inline")


def problems_of(call: Any) -> list[tuple[str, str]]:
    try:
        call()
    except InvalidDocumentError as error:
        return [(problem.field, problem.reason) for problem in error.problems]
    raise AssertionError("expected InvalidDocumentError")


class TestSerialization(unittest.TestCase):
    def test_values_survive_a_round_trip(self) -> None:
        # Already in the contract order: window full, then 3, then 12.
        rows = [
            row(name='quotes "and", commas', ratio=None, moment=None),
            row(name="line\nbreak", window="3", count=0, flag=False),
            row(name="acentuação", window="12", ratio=Decimal("1")),
        ]

        text = serialize_csv(SAMPLE, rows)

        self.assertEqual(parse(text), rows)

    def test_canonical_text_follows_the_serialization_rules(self) -> None:
        rows = [row(name="with,comma", ratio=Decimal("0.6666666666665"), moment=None)]

        text = serialize_csv(SAMPLE, rows)

        self.assertEqual(
            text,
            HEADER + '"with,comma",full,2,0.666666666666,true,,src/main/java/fixture/Old.java\n',
        )

    def test_records_are_written_in_the_contract_order(self) -> None:
        rows = [row(name="b", window="3"), row(name="a", window="full"), row(name="a", window="3")]

        text = serialize_csv(SAMPLE, rows)

        self.assertEqual([line.split(",")[:2] for line in text.splitlines()[1:]],
                         [["a", "full"], ["a", "3"], ["b", "3"]])

    def test_a_dataset_without_records_keeps_its_header(self) -> None:
        text = serialize_csv(SAMPLE, [])

        self.assertEqual(text, HEADER)
        self.assertEqual(parse(text), [])

    def test_decimals_are_rounded_half_even_without_trailing_zeros(self) -> None:
        cases = {
            Decimal("1.50"): "1.5",
            Decimal("1"): "1",
            5: "5",
            Decimal("100"): "100",
            Decimal("0.0000000000005"): "0",
            Decimal("0.0000000000015"): "0.000000000002",
            Decimal("0.666666666666500"): "0.666666666666",
            Decimal("0.666666666667500"): "0.666666666668",
        }
        for value, expected in cases.items():
            with self.subTest(str(value)):
                self.assertEqual(format_decimal(value), expected)

    def test_python_values_of_the_wrong_type_are_rejected(self) -> None:
        naive = datetime(2026, 1, 31, 12, 0)
        assert_invalid_cases(self, [row()], "sample", [
            ("text in an int column", set_field((0, "count"), "2"), "$[0].count", "must be int"),
            ("bool in an int column", set_field((0, "count"), True), "$[0].count", "must be int"),
            ("float in a decimal column", set_field((0, "ratio"), 0.5),
             "$[0].ratio", "must be a Decimal or int"),
            ("int in a bool column", set_field((0, "flag"), 1), "$[0].flag", "must be bool"),
            ("naive datetime", set_field((0, "moment"), naive),
             "$[0].moment", "must be a timezone-aware datetime in UTC"),
            ("text in a timestamp column", set_field((0, "moment"), "2026-01-31T12:00:00Z"),
             "$[0].moment", "must be datetime"),
            ("missing required value", set_field((0, "name"), None),
             "$[0].name", "must not be empty"),
            ("unknown column", set_field((0, "extra"), "x"), "$[0].extra", "unknown column"),
            ("value out of range", set_field((0, "ratio"), Decimal("2")),
             "$[0].ratio", "greater than the maximum of 1"),
        ], validate=serialize)

    def test_duplicate_keys_are_rejected(self) -> None:
        rows = [row(), row(count=3)]

        self.assertEqual(
            problems_of(lambda: serialize_csv(SAMPLE, rows)),
            [("$[1]", "repeats the key ['name', 'window'] of $[0]")],
        )


class TestParsing(unittest.TestCase):
    def test_cell_texts_are_validated(self) -> None:
        cases: list[InvalidCase] = [
            ("decimal with a trailing zero", "0.50", "$[0].ratio", "no trailing zeros"),
            ("decimal in exponent form", "1e-3", "$[0].ratio", "no trailing zeros"),
            ("negative zero", "-0", "$[0].ratio", "no trailing zeros"),
            ("decimal with 13 places", "0.1234567890123", "$[0].ratio", "at most 12 places"),
        ]
        for label, text, field, reason in cases:
            with self.subTest(label):
                record = f"alpha,full,2,{text},true,,src/main/java/fixture/Old.java\n"

                problems = problems_of(lambda: parse(HEADER + record))

                self.assertIn(reason, dict(problems)[field])

    def test_invalid_cells_report_column_and_reason(self) -> None:
        records = {
            "integer with a leading zero": ("alpha,full,02,0.5,true,,src/Old.java", "$[0].count",
                                           "must be a base-10 integer"),
            "capitalized boolean": ("alpha,full,2,0.5,True,,src/Old.java", "$[0].flag",
                                    "must be true or false"),
            "impossible date": ("alpha,full,2,0.5,true,2026-02-30T00:00:00Z,src/Old.java",
                                "$[0].moment", "must be a UTC timestamp"),
            "timestamp with an offset": (
                "alpha,full,2,0.5,true,2026-01-31T12:00:00+00:00,src/Old.java",
                "$[0].moment", "must be a UTC timestamp"),
            "unknown window": ("alpha,24,2,0.5,true,,src/Old.java", "$[0].window", "is not one of"),
            "absolute path": ("alpha,full,2,0.5,true,,/src/Old.java", "$[0].path",
                              "must be a relative path"),
            "blank text": (" ,full,2,0.5,true,,src/Old.java", "$[0].name",
                           "at least one character other than whitespace"),
            "negative count": ("alpha,full,-1,0.5,true,,src/Old.java", "$[0].count",
                               "less than the minimum of 0"),
        }
        for label, (record, field, reason) in records.items():
            with self.subTest(label):
                problems = problems_of(lambda: parse(HEADER + record + "\n"))

                self.assertIn(reason, dict(problems)[field])

    def test_file_shape_problems_report_the_root(self) -> None:
        valid = "alpha,full,2,0.5,true,,src/Old.java\n"
        cases = {
            "no header": ("", "header must be"),
            "header out of order": ("window,name,count,ratio,flag,moment,path\n", "header must be"),
            "missing field": (HEADER + "alpha,full,2,0.5,true,\n", "has 6 fields; expected 7"),
            "extra field": (HEADER + "alpha,full,2,0.5,true,,src/Old.java,x\n",
                            "has 8 fields; expected 7"),
            "without the final LF": (HEADER + valid.rstrip("\n"), "must end with LF"),
            "CR line break": (HEADER + valid.replace("\n", "\r\n"), "must end with LF, not CR"),
            "quote inside an unquoted field": (HEADER + 'al"pha,full,2,0.5,true,,src/Old.java\n',
                                               "a quote may only open a quoted field"),
            "unterminated quote": (HEADER + '"alpha,full,2,0.5,true,,src/Old.java\n',
                                   "malformed CSV"),
        }
        for label, (text, reason) in cases.items():
            with self.subTest(label):
                problems = problems_of(lambda: parse(text))

                self.assertTrue(any(reason in text for _, text in problems), problems)

    def test_records_out_of_order_or_repeated_are_rejected(self) -> None:
        first = "alpha,full,2,0.5,true,,src/Old.java\n"
        second = "alpha,3,2,0.5,true,,src/Old.java\n"

        out_of_order = problems_of(lambda: parse(HEADER + second + first))
        repeated = problems_of(lambda: parse(HEADER + first + first))

        self.assertIn("must come before $[0]", dict(out_of_order)["$[1]"])
        self.assertIn("repeats the key", dict(repeated)["$[1]"])

    def test_files_are_read_as_utf8_without_a_byte_order_mark(self) -> None:
        contents = {
            "byte order mark": "﻿".encode() + HEADER.encode(),
            "invalid UTF-8": HEADER.encode() + b"alpha,full,2,0.5,true,,src/\xff.java\n",
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.csv"
            for label, raw in contents.items():
                with self.subTest(label):
                    path.write_bytes(raw)

                    problems = problems_of(lambda: read_csv(path, SAMPLE))

                    self.assertEqual([field for field, _ in problems], ["$"])

    def test_a_valid_file_is_read_from_disk(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.csv"
            path.write_text(serialize_csv(SAMPLE, [row()]), encoding="utf-8", newline="\n")

            rows = read_csv(path, SAMPLE)

        self.assertEqual(rows, [row()])


if __name__ == "__main__":
    unittest.main()
