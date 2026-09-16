"""Serialization, parsing and validation of the CSV datasets of the pilot (plan, Section 7)."""

from __future__ import annotations

import csv
import io
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_EVEN, Context, Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any

from temporal_analysis.document_rules import UNIT_IDS
from temporal_analysis.json_documents import (
    ROOT_FIELD,
    DocumentProblem,
    InvalidDocumentError,
    schema_contents,
)

# Plan, Section 7.1: a change in any column, type, rule or serialization increments this version.
CSV_CONTRACT_VERSION = 2
# Plan, Section 7.1: decimals have at most 12 places, rounded half-even; the proposal fixes 40
# significant digits for the canonical computation.
DECIMAL_CONTEXT = Context(prec=40, rounding=ROUND_HALF_EVEN)
DECIMAL_QUANTUM = Decimal("1e-12")
INTEGER_TEXT = re.compile(r"-?(?:0|[1-9][0-9]*)")
DECIMAL_TEXT = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]{0,11}[1-9])?")
TIMESTAMP_FORMATS = ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S.%fZ")
CONDITION_PARTS = re.compile(
    r"(java|python)-(general|benchmark-defect)-(coverage|mutation|sfl)-(.+)-(full|3m|6m|9m|12m)"
)
TRACK_ORDER = ("coverage", "mutation", "sfl")
WINDOW_LABEL_ORDER = ("full", "3m", "6m", "9m", "12m")
UTF8_BOM = b"\xef\xbb\xbf"

# Column kinds validated by a pattern of common.schema.json, shared with the JSON documents.
PATTERN_DEFINITIONS = {
    "slug": "slug",
    "url": "https-url",
    "git-sha": "git-sha",
    "image-digest": "image-digest",
    "repo-path": "relative-path",
    "artifact-path": "relative-path",
    "condition-id": "condition-id",
}
KINDS = frozenset({"string", "enum", "int", "decimal", "bool", "timestamp", *PATTERN_DEFINITIONS})

Row = dict[str, Any]
# A row rule returns (column, reason) pairs for a row whose cells are already valid.
RowRule = Callable[[Row], list[tuple[str, str]]]


@dataclass(frozen=True)
class Column:
    """One column of a CSV contract: name, kind, nullability and allowed values."""

    name: str
    kind: str
    required: bool = True
    values: tuple[str, ...] = ()
    minimum: int | Decimal | None = None
    maximum: int | Decimal | None = None

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"unknown column kind: {self.kind!r}")
        if (self.kind == "enum") != bool(self.values):
            raise ValueError(f"column {self.name!r}: only enum columns declare values")


@dataclass(frozen=True)
class CsvContract:
    """Columns in their exact order, key, record order and row rules of one dataset."""

    name: str
    columns: tuple[Column, ...]
    key: tuple[str, ...]
    order: tuple[str, ...]
    rules: tuple[RowRule, ...] = ()

    @property
    def file_name(self) -> str:
        return f"{self.name}.csv"

    @property
    def header(self) -> list[str]:
        return [column.name for column in self.columns]

    def column(self, name: str) -> Column:
        return next(column for column in self.columns if column.name == name)


class _CellError(ValueError):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def serialize_csv(contract: CsvContract, rows: Iterable[Mapping[str, Any]]) -> str:
    """Validate rows and write them as canonical CSV text, sorted by the contract order."""
    records: list[tuple[int, list[str], Row]] = []
    problems = []
    for index, row in enumerate(rows):
        for name in sorted(set(row) - set(contract.header)):
            problems.append(DocumentProblem(f"$[{index}].{name}", "unknown column"))
        cells, values, cell_problems = [], {}, []
        for column in contract.columns:
            try:
                text = format_cell(column, row.get(column.name))
                values[column.name] = parse_cell(column, text)
                cells.append(text)
            except _CellError as error:
                cell_problems.append(DocumentProblem(f"$[{index}].{column.name}", error.reason))
        problems += cell_problems
        if not cell_problems:
            records.append((index, cells, values))
    problems += _dataset_problems(contract, [(index, values) for index, _, values in records])
    _raise_if_any(contract.file_name, problems)
    records.sort(key=lambda record: order_key(contract, record[2]))
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
    writer.writerow(contract.header)
    writer.writerows(cells for _, cells, _ in records)
    return output.getvalue()


def parse_csv(contract: CsvContract, text: str, source: str) -> list[Row]:
    """Parse CSV text and validate header, cells, row rules, keys and record order."""
    _raise_if_any(source, _text_problems(text))
    try:
        records = list(csv.reader(io.StringIO(text, newline=""), strict=True))
    except csv.Error as error:
        problem = DocumentProblem(ROOT_FIELD, f"malformed CSV: {error}")
        raise InvalidDocumentError(source, [problem]) from error
    if not records or records[0] != contract.header:
        problem = DocumentProblem(ROOT_FIELD, f"header must be {','.join(contract.header)}")
        raise InvalidDocumentError(source, [problem])
    rows: list[tuple[int, Row]] = []
    problems = []
    for index, cells in enumerate(records[1:]):
        if len(cells) != len(contract.columns):
            reason = f"has {len(cells)} fields; expected {len(contract.columns)}"
            problems.append(DocumentProblem(f"$[{index}]", reason))
            continue
        values, cell_problems = {}, []
        for column, text in zip(contract.columns, cells):
            try:
                values[column.name] = parse_cell(column, text)
            except _CellError as error:
                cell_problems.append(DocumentProblem(f"$[{index}].{column.name}", error.reason))
        problems += cell_problems
        if not cell_problems:
            rows.append((index, values))
    problems += _dataset_problems(contract, rows)
    problems += _order_problems(contract, rows)
    _raise_if_any(source, problems)
    return [values for _, values in rows]


def read_csv(path: Path, contract: CsvContract) -> list[Row]:
    """Read a UTF-8 CSV file without byte order mark and validate it against a contract."""
    raw = path.read_bytes()
    if raw.startswith(UTF8_BOM):
        problem = DocumentProblem(ROOT_FIELD, "file starts with a UTF-8 byte order mark")
        raise InvalidDocumentError(str(path), [problem])
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        problem = DocumentProblem(ROOT_FIELD, f"file is not valid UTF-8: {error.reason}")
        raise InvalidDocumentError(str(path), [problem]) from error
    return parse_csv(contract, text, str(path))


def format_cell(column: Column, value: Any) -> str:
    """Canonical text of a Python value; None is the empty field."""
    if value is None:
        return ""
    kind = column.kind
    if kind == "bool":
        _require_type(value, bool, column)
        return "true" if value else "false"
    if kind == "int":
        _require_type(value, int, column)
        return str(value)
    if kind == "decimal":
        if isinstance(value, bool) or not isinstance(value, (Decimal, int)):
            raise _CellError(f"must be a Decimal or int, not {type(value).__name__}")
        return format_decimal(value)
    if kind == "timestamp":
        _require_type(value, datetime, column)
        return format_timestamp(value)
    _require_type(value, str, column)
    return value


def parse_cell(column: Column, text: str) -> Any:
    """Python value of a canonical cell text; the empty field is None."""
    if text == "":
        if column.required:
            raise _CellError("must not be empty")
        return None
    kind = column.kind
    if kind == "string":
        if not text.strip():
            raise _CellError(_definition("text")["description"])
        return text
    if kind == "enum":
        if text not in column.values:
            raise _CellError(f"{text!r} is not one of {list(column.values)}")
        return text
    if kind == "bool":
        if text not in ("true", "false"):
            raise _CellError(f"{text!r} must be true or false")
        return text == "true"
    if kind == "timestamp":
        value = parse_timestamp(text)
        if value is None:
            raise _CellError(f"{text!r} {_definition('timestamp')['description']}")
        return value
    if kind in PATTERN_DEFINITIONS:
        definition = _definition(PATTERN_DEFINITIONS[kind])
        if not re.search(definition["pattern"], text):
            raise _CellError(f"{text!r} {definition['description']}")
        return text
    number: int | Decimal
    if kind == "int":
        if not INTEGER_TEXT.fullmatch(text):
            raise _CellError(f"{text!r} must be a base-10 integer without leading zeros")
        number = int(text)
    else:
        if not DECIMAL_TEXT.fullmatch(text) or text == "-0":
            raise _CellError(
                f"{text!r} must be a finite decimal with a dot, at most 12 places, "
                "no exponent and no trailing zeros"
            )
        number = Decimal(text)
    if column.minimum is not None and number < column.minimum:
        raise _CellError(f"{text} is less than the minimum of {column.minimum}")
    if column.maximum is not None and number > column.maximum:
        raise _CellError(f"{text} is greater than the maximum of {column.maximum}")
    return number


def format_decimal(value: Decimal | int) -> str:
    """Round half-even to 12 places and write without exponent or trailing zeros."""
    rounded = round_decimal(Decimal(value))
    if rounded.is_zero():
        return "0"
    return format(rounded.normalize(DECIMAL_CONTEXT), "f")


def round_decimal(value: Decimal) -> Decimal:
    """Canonical rounding of Section 7.1: half-even to 12 decimal places."""
    if not value.is_finite():
        raise _CellError(f"{value} is not a finite decimal")
    return value.quantize(DECIMAL_QUANTUM, context=DECIMAL_CONTEXT)


def divide(numerator: int | Decimal, denominator: int | Decimal) -> Decimal:
    """Exact division in the canonical context, rounded as a persisted decimal."""
    return round_decimal(DECIMAL_CONTEXT.divide(Decimal(numerator), Decimal(denominator)))


def format_timestamp(value: datetime) -> str:
    """YYYY-MM-DDTHH:MM:SS[.ffffff]Z; the fraction is written only when not zero."""
    if value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise _CellError("must be a timezone-aware datetime in UTC")
    text = (
        f"{value.year:04d}-{value.month:02d}-{value.day:02d}"
        f"T{value.hour:02d}:{value.minute:02d}:{value.second:02d}"
    )
    if value.microsecond:
        text += f".{value.microsecond:06d}"
    return text + "Z"


def parse_timestamp(text: str) -> datetime | None:
    """Timezone-aware UTC datetime of a valid timestamp text, or None."""
    if not re.search(_definition("timestamp")["pattern"], text):
        return None
    for timestamp_format in TIMESTAMP_FORMATS:
        try:
            return datetime.strptime(text, timestamp_format).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def order_key(contract: CsvContract, row: Row) -> tuple[tuple[Any, ...], ...]:
    """Record order of the contract: nulls first, enums in declared order, conditions by 2.1."""
    return tuple(_sort_value(contract.column(name), row[name]) for name in contract.order)


def condition_order(condition_id: str) -> tuple[int, int, int, str]:
    """Position of a condition in Section 2.1: unit, track and window, then tool."""
    match = CONDITION_PARTS.fullmatch(condition_id)
    if match is None:
        raise ValueError(f"not a condition id: {condition_id!r}")
    language, role, track, tool, window = match.groups()
    return (
        UNIT_IDS.index(f"{language}-{role}"),
        TRACK_ORDER.index(track),
        WINDOW_LABEL_ORDER.index(window),
        tool,
    )


def _dataset_problems(contract: CsvContract, rows: list[tuple[int, Row]]) -> list[DocumentProblem]:
    problems = []
    first_index_by_key: dict[tuple[Any, ...], int] = {}
    for index, row in rows:
        for rule in contract.rules:
            problems += [
                DocumentProblem(f"$[{index}].{column}", reason) for column, reason in rule(row)
            ]
        # Plan, Section 7.9: nulls are normalized to the empty field when comparing keys.
        key = tuple("" if row[name] is None else row[name] for name in contract.key)
        if key in first_index_by_key:
            reason = f"repeats the key {list(contract.key)} of $[{first_index_by_key[key]}]"
            problems.append(DocumentProblem(f"$[{index}]", reason))
        else:
            first_index_by_key[key] = index
    return problems


def _order_problems(contract: CsvContract, rows: list[tuple[int, Row]]) -> list[DocumentProblem]:
    for (previous_index, previous), (index, row) in zip(rows, rows[1:]):
        if order_key(contract, row) < order_key(contract, previous):
            reason = f"must come before $[{previous_index}] in the order {list(contract.order)}"
            return [DocumentProblem(f"$[{index}]", reason)]
    return []


def _text_problems(text: str) -> list[DocumentProblem]:
    """RFC 4180 details the csv module accepts silently: CR line breaks and stray quotes."""
    problems = []
    if text and not text.endswith("\n"):
        problems.append(DocumentProblem(ROOT_FIELD, "the last record must end with LF"))
    state, line = "start", 1
    carriage_return = stray_quote = False
    for character in text:
        if state == "quoted":
            if character == '"':
                state = "quote"
            elif character == "\n":
                line += 1
            continue
        if state == "quote":
            if character == '"':
                state = "quoted"
                continue
            state = "field"
        if character == "\r" and not carriage_return:
            carriage_return = True
            reason = f"line {line}: records must end with LF, not CR"
            problems.append(DocumentProblem(ROOT_FIELD, reason))
        elif character == "\n":
            state, line = "start", line + 1
        elif character == ",":
            state = "start"
        elif character == '"' and state == "start":
            state = "quoted"
        elif character == '"' and not stray_quote:
            stray_quote = True
            reason = f"line {line}: a quote may only open a quoted field"
            problems.append(DocumentProblem(ROOT_FIELD, reason))
        else:
            state = "field"
    return problems


def _sort_value(column: Column, value: Any) -> tuple[Any, ...]:
    if value is None:
        return (0,)
    if column.kind == "enum":
        return (1, column.values.index(value))
    if column.kind == "condition-id":
        return (1, condition_order(value))
    return (1, value)


def _require_type(value: Any, expected: type, column: Column) -> None:
    wrong_bool = expected is int and isinstance(value, bool)
    if wrong_bool or not isinstance(value, expected):
        raise _CellError(
            f"must be {expected.__name__} in a {column.kind} column, not {type(value).__name__}"
        )


@lru_cache(maxsize=None)
def _definition(name: str) -> dict[str, Any]:
    return schema_contents("common")["$defs"][name]


def _raise_if_any(source: str, problems: list[DocumentProblem]) -> None:
    if problems:
        raise InvalidDocumentError(source, problems)
