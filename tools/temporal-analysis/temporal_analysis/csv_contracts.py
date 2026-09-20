"""Version 2 CSV contracts for the temporal-analysis pilot.

The module owns the common serialization, parsing, validation, key, and
ordering rules for the eight public datasets. It deliberately does not create
artifacts atomically or decide pilot state; those responsibilities belong to
later tasks.
"""

from __future__ import annotations

import csv
import io
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from pathlib import Path
from types import MappingProxyType

from temporal_analysis.path_validation import is_relative_posix_path


CSV_CONTRACT_VERSION = 2

LANGUAGES = ("java", "python")
WINDOWS = ("full", "3", "6", "9", "12")
TRACKS = ("coverage", "mutation", "sfl")
TOOLS = (
    "jacoco",
    "coverage.py",
    "pit",
    "mutpy",
    "cosmic-ray",
    "mutmut",
    "jaguar",
    "charmfl",
)

_STAGES = (
    "screening-recheck",
    "build",
    "history-scopes",
    "tests",
    "coverage",
    "mutation-capability",
    "python-mutation-tool",
    "benchmark-reproduce",
    "sfl-spectrum",
    "scope-mapping",
    "queue-disposition",
)
_FORMULAS = ("ochiai", "tarantula", "jaccard")
_VALIDATION_SCOPES = ("manifest", "dataset", "condition", "track", "pilot")

_GIT_SHA_PATTERN = re.compile(r"^[0-9a-f]{40}$")
_OCI_DIGEST_PATTERN = re.compile(r"^sha256:[0-9a-f]{64}$")
_TIMESTAMP_PATTERN = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z$"
)
_INTEGER_PATTERN = re.compile(r"^-?(?:0|[1-9][0-9]*)$")
_DECIMAL_PATTERN = re.compile(r"^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$")
_DECIMAL_QUANTUM = Decimal("0.000000000001")


@dataclass(frozen=True)
class CsvColumn:
    """One column in a versioned public CSV contract."""

    name: str
    value_type: str
    nullable: bool = False
    allowed_values: tuple[str, ...] = ()
    minimum: int | None = None
    maximum: Decimal | None = None


@dataclass(frozen=True)
class CsvContract:
    """Schema, key, and filename for one public CSV dataset."""

    name: str
    filename: str
    columns: tuple[CsvColumn, ...]
    key_fields: tuple[str, ...]

    @property
    def headers(self) -> tuple[str, ...]:
        """Return the exact documented header order."""
        return tuple(column.name for column in self.columns)


@dataclass(frozen=True)
class CsvValidationIssue:
    """A field-specific CSV contract validation error."""

    field: str
    reason: str


class CsvContractError(ValueError):
    """Raised when a CSV record or file violates a public CSV contract."""

    def __init__(self, issues: Sequence[CsvValidationIssue]) -> None:
        self.issues = tuple(issues)
        message = "; ".join(f"{issue.field}: {issue.reason}" for issue in self.issues)
        super().__init__(message)


def _column(
    name: str,
    value_type: str,
    *,
    nullable: bool = False,
    allowed_values: tuple[str, ...] = (),
    minimum: int | None = None,
    maximum: Decimal | None = None,
) -> CsvColumn:
    return CsvColumn(
        name=name,
        value_type=value_type,
        nullable=nullable,
        allowed_values=allowed_values,
        minimum=minimum,
        maximum=maximum,
    )


def _enum(
    name: str,
    values: tuple[str, ...],
    *,
    nullable: bool = False,
) -> CsvColumn:
    return _column(name, "enum", nullable=nullable, allowed_values=values)


_CONTRACTS = (
    CsvContract(
        name="repository-qualification",
        filename="repository-qualification.csv",
        columns=(
            _enum("language", LANGUAGES),
            _column("candidate_rank", "int", minimum=1),
            _column("repository_family_id", "string"),
            _column("repository_url", "string"),
            _enum("benchmark", ("defects4j", "bugsinpy")),
            _column("qualification_subject", "string"),
            _column("benchmark_bug_id", "string", nullable=True),
            _enum("stage", _STAGES),
            _column("attempt_number", "int", minimum=0),
            _enum(
                "status",
                (
                    "passed",
                    "failed",
                    "selected",
                    "not-reached",
                    "blocked",
                    "pending-decision",
                ),
            ),
            _column("failure_code", "string", nullable=True),
            _column("message", "string"),
            _column("evidence_path", "artifact-path", nullable=True),
            _column("image_digest", "string", nullable=True),
            _column("checked_at_utc", "timestamp"),
        ),
        key_fields=(
            "language",
            "candidate_rank",
            "qualification_subject",
            "stage",
            "attempt_number",
        ),
    ),
    CsvContract(
        name="temporal-scopes",
        filename="temporal-scopes.csv",
        columns=(
            _column("unit_id", "string"),
            _enum("window", WINDOWS),
            _column("source_path", "repo-path"),
            _column("anchor_sha", "git-sha"),
            _column("cutoff_utc", "timestamp", nullable=True),
            _column("evidence_commit_sha", "git-sha"),
            _column("evidence_committer_date_utc", "timestamp"),
            _column("evidence_first_parent_distance", "int", minimum=0),
            _column("source_loc", "int", minimum=0),
        ),
        key_fields=("unit_id", "window", "source_path"),
    ),
    CsvContract(
        name="tool-scope-mappings",
        filename="tool-scope-mappings.csv",
        columns=(
            _column("condition_id", "string"),
            _column("unit_id", "string"),
            _enum("language", LANGUAGES),
            _enum("track", TRACKS),
            _enum("tool", TOOLS),
            _column("tool_version", "string"),
            _enum("window", WINDOWS),
            _column("source_path", "repo-path"),
            _enum("track_scope_status", ("applicable", "not-applicable")),
            _column("native_entity_type", "string", nullable=True),
            _column("native_entity", "string", nullable=True),
            _enum("mapping_relationship", ("direct", "derived"), nullable=True),
            _enum("mapping_status", ("mapped", "not-applicable", "failed")),
            _column("mapping_reason", "string", nullable=True),
            _column("provenance", "string", nullable=True),
            _column("filter_config_path", "artifact-path", nullable=True),
        ),
        key_fields=(
            "condition_id",
            "source_path",
            "native_entity_type",
            "native_entity",
        ),
    ),
    CsvContract(
        name="pilot-runs",
        filename="pilot-runs.csv",
        columns=(
            _column("condition_id", "string"),
            _column("unit_id", "string"),
            _enum("language", LANGUAGES),
            _enum("track", TRACKS),
            _enum("tool", TOOLS),
            _column("tool_version", "string"),
            _enum("window", WINDOWS),
            _column("attempt_number", "int", minimum=1),
            _enum(
                "result_status",
                ("completed", "failed-technical", "failed-tool", "invalid"),
            ),
            _column("retry_reason", "string", nullable=True),
            _column("started_at_utc", "timestamp", nullable=True),
            _column("completed_at_utc", "timestamp", nullable=True),
            _column("execution_duration_seconds", "decimal", nullable=True, minimum=0),
            _column("native_exit_code", "int", nullable=True),
            _column("result_path", "artifact-path"),
        ),
        key_fields=("condition_id", "attempt_number"),
    ),
    CsvContract(
        name="coverage-results",
        filename="coverage-results.csv",
        columns=(
            _column("condition_id", "string"),
            _column("attempt_number", "int", minimum=1),
            _column("unit_id", "string"),
            _enum("language", LANGUAGES),
            _enum("tool", ("jacoco", "coverage.py")),
            _column("tool_version", "string"),
            _column("anchor_sha", "git-sha"),
            _enum("window", WINDOWS),
            _column("source_path", "repo-path"),
            _enum("report_status", ("reported", "validated-zero", "not-applicable")),
            _column("eligible_lines", "int", minimum=0),
            _column("covered_lines", "int", minimum=0),
            _column("missed_lines", "int", minimum=0),
            _column(
                "line_coverage",
                "decimal",
                nullable=True,
                minimum=0,
                maximum=Decimal("1"),
            ),
            _column("eligible_branches", "int", nullable=True, minimum=0),
            _column("covered_branches", "int", nullable=True, minimum=0),
            _column("missed_branches", "int", nullable=True, minimum=0),
            _column(
                "branch_coverage",
                "decimal",
                nullable=True,
                minimum=0,
                maximum=Decimal("1"),
            ),
            _enum("validation_status", ("valid", "invalid")),
            _column("raw_artifact_path", "artifact-path"),
        ),
        key_fields=("condition_id", "source_path"),
    ),
    CsvContract(
        name="mutation-results",
        filename="mutation-results.csv",
        columns=(
            _column("condition_id", "string"),
            _column("attempt_number", "int", minimum=1),
            _column("unit_id", "string"),
            _enum("language", LANGUAGES),
            _enum("tool", ("pit", "mutpy", "cosmic-ray", "mutmut")),
            _column("tool_version", "string"),
            _column("anchor_sha", "git-sha"),
            _enum("window", WINDOWS),
            _column("native_mutant_key", "string"),
            _column("source_path", "repo-path"),
            _column("line_number", "int", minimum=1),
            _column("operator_family", "string"),
            _column("operator_native", "string"),
            _column("native_status", "string", nullable=True),
            _enum(
                "canonical_status",
                ("killed", "survived", "uncovered", "timeout", "invalid", "error", "excluded"),
            ),
            _enum("status_source", ("native", "coverage-derived", "adapter")),
            _column("status_detail", "string"),
            _column("raw_artifact_path", "artifact-path"),
        ),
        key_fields=(
            "condition_id",
            "source_path",
            "line_number",
            "operator_native",
            "native_mutant_key",
        ),
    ),
    CsvContract(
        name="sfl-results",
        filename="sfl-results.csv",
        columns=(
            _column("condition_id", "string"),
            _column("attempt_number", "int", minimum=1),
            _column("unit_id", "string"),
            _column("bug_id", "string"),
            _enum("language", LANGUAGES),
            _enum("collector_tool", ("jaguar", "charmfl")),
            _column("collector_tool_version", "string"),
            _enum("formula", _FORMULAS),
            _enum("window", WINDOWS),
            _column("source_path", "repo-path"),
            _column("line_number", "int", minimum=1),
            _column("in_scope", "bool"),
            _column("instrumented", "bool"),
            _column("ranked", "bool"),
            _column("ef", "int", nullable=True, minimum=0),
            _column("ep", "int", nullable=True, minimum=0),
            _column("nf", "int", nullable=True, minimum=0),
            _column("np", "int", nullable=True, minimum=0),
            _column(
                "suspiciousness",
                "decimal",
                nullable=True,
                minimum=0,
                maximum=Decimal("1"),
            ),
            _column("window_rank", "int", nullable=True, minimum=1),
            _column("tie_size", "int", nullable=True, minimum=1),
            _column("is_ground_truth", "bool"),
            _column("is_in_top_5", "bool"),
            _column("is_in_top_10", "bool"),
            _column("is_in_top_20", "bool"),
            _column("is_in_top_30", "bool"),
            _column("exam_numerator", "int", nullable=True, minimum=1),
            _column("exam_denominator", "int", nullable=True, minimum=1),
            _column("exam", "decimal", nullable=True, minimum=0, maximum=Decimal("1")),
            _column("raw_artifact_path", "artifact-path"),
        ),
        key_fields=("condition_id", "formula", "source_path", "line_number"),
    ),
    CsvContract(
        name="validation-results",
        filename="validation-results.csv",
        columns=(
            _enum("validation_scope", _VALIDATION_SCOPES),
            _column("condition_id", "string", nullable=True),
            _column("attempt_number", "int", nullable=True, minimum=1),
            _column("unit_id", "string", nullable=True),
            _enum("language", LANGUAGES, nullable=True),
            _enum("track", TRACKS, nullable=True),
            _enum("window", WINDOWS, nullable=True),
            _column("artifact", "string"),
            _column("rule", "string"),
            _column("observed_value", "string", nullable=True),
            _column("expected_value", "string", nullable=True),
            _enum("status", ("valid", "invalid", "blocked", "not-applicable")),
            _column("message", "string"),
            _column("evidence_path", "artifact-path", nullable=True),
            _column("checked_at_utc", "timestamp"),
        ),
        key_fields=(
            "validation_scope",
            "language",
            "track",
            "unit_id",
            "condition_id",
            "attempt_number",
            "artifact",
            "rule",
        ),
    ),
)

CSV_CONTRACTS = MappingProxyType({contract.name: contract for contract in _CONTRACTS})
CSV_FILENAMES = MappingProxyType(
    {contract.name: contract.filename for contract in _CONTRACTS}
)

_CONTRACT_BY_FILENAME = {contract.filename: contract for contract in _CONTRACTS}
_LANGUAGE_ORDER = {value: index for index, value in enumerate(LANGUAGES)}
_WINDOW_ORDER = {value: index for index, value in enumerate(WINDOWS)}
_STAGE_ORDER = {value: index for index, value in enumerate(_STAGES)}
_FORMULA_ORDER = {value: index for index, value in enumerate(_FORMULAS)}
_VALIDATION_SCOPE_ORDER = {
    value: index for index, value in enumerate(_VALIDATION_SCOPES)
}
_CONDITION_ORDERED_DATASETS = frozenset(
    {
        "tool-scope-mappings",
        "pilot-runs",
        "coverage-results",
        "mutation-results",
        "sfl-results",
        "validation-results",
    }
)


def get_csv_contract(dataset: str) -> CsvContract:
    """Return the CSV contract identified by its stable name or filename."""
    if not isinstance(dataset, str):
        raise ValueError("CSV dataset must be a string")

    contract = CSV_CONTRACTS.get(dataset) or _CONTRACT_BY_FILENAME.get(dataset)
    if contract is None:
        raise ValueError(f"unknown CSV dataset: {dataset}")
    return contract


def csv_headers(dataset: str) -> tuple[str, ...]:
    """Return the required header sequence for one public dataset."""
    return get_csv_contract(dataset).headers


def validate_csv_records(
    dataset: str,
    records: Sequence[Mapping[str, object]],
    *,
    condition_order: Sequence[str] | None = None,
) -> tuple[dict[str, object], ...]:
    """Validate typed records, including duplicate keys and persisted order.

    Records returned from this function are normalized: decimals are
    :class:`~decimal.Decimal` values and timestamps are UTC-aware datetimes.
    Callers that persist rows should normally use :func:`serialize_csv_records`,
    which applies the same rules and writes the documented deterministic order.
    """
    contract = get_csv_contract(dataset)
    normalized_records, issues = _normalize_records(contract, records, from_csv=False)
    _append_duplicate_key_issues(contract, normalized_records, issues)
    condition_positions = _condition_positions(
        contract,
        normalized_records,
        condition_order,
        issues,
    )
    if not issues:
        _append_order_issues(contract, normalized_records, condition_positions, issues)
    _raise_if_issues(issues)
    return tuple(normalized_records)


def serialize_csv_records(
    dataset: str,
    records: Sequence[Mapping[str, object]],
    *,
    condition_order: Sequence[str] | None = None,
) -> str:
    """Serialize validated records as canonical UTF-8-compatible RFC 4180 CSV.

    The returned text uses comma delimiters and LF line endings, includes the
    exact header even for an empty dataset, and always ends with LF.
    """
    contract = get_csv_contract(dataset)
    normalized_records, issues = _normalize_records(contract, records, from_csv=False)
    _append_duplicate_key_issues(contract, normalized_records, issues)
    condition_positions = _condition_positions(
        contract,
        normalized_records,
        condition_order,
        issues,
    )
    _raise_if_issues(issues)

    ordered_records = sorted(
        normalized_records,
        key=lambda record: _record_order_key(contract, record, condition_positions),
    )
    output = io.StringIO(newline="")
    writer = csv.DictWriter(
        output,
        fieldnames=contract.headers,
        delimiter=",",
        lineterminator="\n",
        quoting=csv.QUOTE_MINIMAL,
        doublequote=True,
        extrasaction="raise",
    )
    writer.writeheader()
    for record in ordered_records:
        writer.writerow(
            {
                column.name: _format_value(column, record[column.name])
                for column in contract.columns
            }
        )
    return output.getvalue()


def write_csv_records(
    path: Path,
    dataset: str,
    records: Sequence[Mapping[str, object]],
    *,
    condition_order: Sequence[str] | None = None,
) -> None:
    """Write a canonical CSV file without adding T04 persistence policy.

    Atomic replacement and no-overwrite decisions are deliberately outside this
    T03 contract layer and are implemented by the artifact layer in T04.
    """
    path.write_bytes(
        serialize_csv_records(dataset, records, condition_order=condition_order).encode(
            "utf-8"
        )
    )


def read_csv_records(
    path: Path,
    dataset: str,
    *,
    condition_order: Sequence[str] | None = None,
) -> tuple[dict[str, object], ...]:
    """Read and validate one persisted public CSV file."""
    return parse_csv_records(
        path.read_bytes(),
        dataset,
        condition_order=condition_order,
    )


def parse_csv_records(
    content: bytes | str,
    dataset: str,
    *,
    condition_order: Sequence[str] | None = None,
) -> tuple[dict[str, object], ...]:
    """Parse canonical CSV text or UTF-8 bytes and validate every record."""
    contract = get_csv_contract(dataset)
    text = _decode_csv_content(content)
    raw_records = _read_raw_records(contract, text)
    normalized_records, issues = _normalize_records(contract, raw_records, from_csv=True)
    _append_duplicate_key_issues(contract, normalized_records, issues)
    condition_positions = _condition_positions(
        contract,
        normalized_records,
        condition_order,
        issues,
    )
    if not issues:
        _append_order_issues(contract, normalized_records, condition_positions, issues)
    _raise_if_issues(issues)
    return tuple(normalized_records)


def _decode_csv_content(content: bytes | str) -> str:
    if isinstance(content, bytes):
        if content.startswith(b"\xef\xbb\xbf"):
            raise CsvContractError(
                [CsvValidationIssue("$", "UTF-8 BOM is not permitted")]
            )
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError as error:
            raise CsvContractError(
                [CsvValidationIssue("$", "CSV is not valid UTF-8")]
            ) from error
    elif isinstance(content, str):
        text = content
        if text.startswith("\ufeff"):
            raise CsvContractError(
                [CsvValidationIssue("$", "UTF-8 BOM is not permitted")]
            )
    else:
        raise CsvContractError([CsvValidationIssue("$", "CSV content must be bytes or text")])

    if "\r" in text:
        raise CsvContractError(
            [CsvValidationIssue("$", "CSV must use LF line endings")]
        )
    if not text.endswith("\n"):
        raise CsvContractError(
            [CsvValidationIssue("$", "CSV must end with LF")]
        )
    return text


def _read_raw_records(contract: CsvContract, text: str) -> list[dict[str, str]]:
    try:
        rows = list(csv.reader(io.StringIO(text, newline=""), strict=True))
    except csv.Error as error:
        raise CsvContractError(
            [CsvValidationIssue("$", f"malformed RFC 4180 CSV: {error}")]
        ) from error

    if not rows:
        raise CsvContractError([CsvValidationIssue("header", "missing header")])
    if tuple(rows[0]) != contract.headers:
        raise CsvContractError(
            [
                CsvValidationIssue(
                    "header",
                    f"must be exactly {', '.join(contract.headers)}",
                )
            ]
        )

    records: list[dict[str, str]] = []
    for index, row in enumerate(rows[1:]):
        if len(row) != len(contract.headers):
            raise CsvContractError(
                [
                    CsvValidationIssue(
                        f"records[{index}]",
                        f"expected {len(contract.headers)} columns, found {len(row)}",
                    )
                ]
            )
        records.append(dict(zip(contract.headers, row, strict=True)))
    return records


def _normalize_records(
    contract: CsvContract,
    records: Sequence[Mapping[str, object]],
    *,
    from_csv: bool,
) -> tuple[list[dict[str, object]], list[CsvValidationIssue]]:
    if isinstance(records, Mapping) or isinstance(records, (str, bytes)):
        return [], [CsvValidationIssue("records", "must be a sequence of records")]

    try:
        record_list = list(records)
    except TypeError:
        return [], [CsvValidationIssue("records", "must be a sequence of records")]

    normalized_records: list[dict[str, object]] = []
    issues: list[CsvValidationIssue] = []
    required_fields = set(contract.headers)
    for index, record in enumerate(record_list):
        prefix = f"records[{index}]"
        if not isinstance(record, Mapping):
            issues.append(CsvValidationIssue(prefix, "must be an object"))
            continue

        record_fields = set(record)
        for missing in sorted(required_fields - record_fields):
            issues.append(CsvValidationIssue(f"{prefix}.{missing}", "missing required column"))
        for unknown in sorted(record_fields - required_fields, key=str):
            issues.append(CsvValidationIssue(f"{prefix}.{unknown}", "unknown column"))
        if record_fields != required_fields:
            continue

        normalized: dict[str, object] = {}
        row_issues: list[CsvValidationIssue] = []
        for column in contract.columns:
            field = f"{prefix}.{column.name}"
            value, value_issues = _normalize_value(
                column,
                record[column.name],
                field,
                from_csv=from_csv,
            )
            normalized[column.name] = value
            row_issues.extend(value_issues)
        if not row_issues:
            row_issues.extend(_semantic_issues(contract, normalized, prefix))
        issues.extend(row_issues)
        normalized_records.append(normalized)
    return normalized_records, issues


def _normalize_value(
    column: CsvColumn,
    value: object,
    field: str,
    *,
    from_csv: bool,
) -> tuple[object, list[CsvValidationIssue]]:
    if value == "":
        value = None
    if value is None:
        if column.nullable:
            return None, []
        return None, [CsvValidationIssue(field, "must not be null")]

    try:
        normalized = _convert_value(column, value, from_csv=from_csv)
    except ValueError as error:
        return None, [CsvValidationIssue(field, str(error))]

    if column.minimum is not None and normalized < column.minimum:
        return None, [
            CsvValidationIssue(field, f"must be greater than or equal to {column.minimum}")
        ]
    if column.maximum is not None and normalized > column.maximum:
        return None, [
            CsvValidationIssue(field, f"must be less than or equal to {column.maximum}")
        ]
    return normalized, []


def _convert_value(column: CsvColumn, value: object, *, from_csv: bool) -> object:
    if column.value_type == "string":
        return _nonempty_string(value)
    if column.value_type == "enum":
        text = _nonempty_string(value)
        if text not in column.allowed_values:
            allowed = ", ".join(column.allowed_values)
            raise ValueError(f"must be one of: {allowed}")
        return text
    if column.value_type == "int":
        return _integer(value)
    if column.value_type == "decimal":
        decimal_value = _decimal(value)
        if from_csv and isinstance(value, str) and _format_decimal(decimal_value) != value:
            raise ValueError("must use canonical decimal serialization")
        return decimal_value
    if column.value_type == "bool":
        return _boolean(value)
    if column.value_type == "timestamp":
        return _timestamp(value)
    if column.value_type == "git-sha":
        text = _nonempty_string(value)
        if not _GIT_SHA_PATTERN.fullmatch(text):
            raise ValueError("must be a complete lowercase Git SHA")
        return text
    if column.value_type in {"repo-path", "artifact-path"}:
        text = _nonempty_string(value)
        if not _safe_relative_posix_path(text):
            raise ValueError("must be a safe relative POSIX path")
        return text
    raise ValueError(f"unknown CSV value type: {column.value_type}")


def _nonempty_string(value: object) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError("must be a non-empty string")
    if "\r" in value:
        raise ValueError("must not contain carriage returns")
    return value


def _integer(value: object) -> int:
    if isinstance(value, bool):
        raise ValueError("must be an integer")
    if isinstance(value, int):
        return value
    if isinstance(value, str) and _INTEGER_PATTERN.fullmatch(value):
        return int(value)
    raise ValueError("must be a base-10 integer")


def _decimal(value: object) -> Decimal:
    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError("must be a Decimal, integer, or decimal string")
    if isinstance(value, int):
        decimal_value = Decimal(value)
    elif isinstance(value, Decimal):
        decimal_value = value
    elif isinstance(value, str) and _DECIMAL_PATTERN.fullmatch(value):
        decimal_value = Decimal(value)
    else:
        raise ValueError("must be a finite base-10 decimal without exponent notation")

    if not decimal_value.is_finite():
        raise ValueError("must be finite")
    return _round_decimal(decimal_value)


def _round_decimal(value: Decimal) -> Decimal:
    digits = len(value.as_tuple().digits)
    with localcontext() as context:
        context.prec = max(50, digits + 13)
        return value.quantize(_DECIMAL_QUANTUM, rounding=ROUND_HALF_EVEN)


def _format_decimal(value: Decimal) -> str:
    rounded = _round_decimal(value)
    if rounded == 0:
        return "0"
    serialized = format(rounded, "f").rstrip("0").rstrip(".")
    return serialized or "0"


def _boolean(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value in {"true", "false"}:
        return value == "true"
    raise ValueError("must be true or false")


def _timestamp(value: object) -> datetime:
    if isinstance(value, datetime):
        timestamp = value
    elif isinstance(value, str) and _TIMESTAMP_PATTERN.fullmatch(value):
        try:
            timestamp = datetime.fromisoformat(value[:-1] + "+00:00")
        except ValueError as error:
            raise ValueError("must be a valid UTC ISO 8601 timestamp") from error
    else:
        raise ValueError("must be a UTC ISO 8601 timestamp")

    if timestamp.tzinfo is None or timestamp.utcoffset() != timedelta(0):
        raise ValueError("must be in UTC")
    return timestamp.astimezone(timezone.utc)


def _format_timestamp(value: datetime) -> str:
    timestamp = _timestamp(value)
    base = timestamp.strftime("%Y-%m-%dT%H:%M:%S")
    if timestamp.microsecond == 0:
        return f"{base}Z"
    fraction = f"{timestamp.microsecond:06d}".rstrip("0")
    return f"{base}.{fraction}Z"


def _safe_relative_posix_path(value: str) -> bool:
    return is_relative_posix_path(value) and all(
        segment not in {"", ".", ".."} for segment in value.split("/")
    )


def _semantic_issues(
    contract: CsvContract,
    record: Mapping[str, object],
    prefix: str,
) -> list[CsvValidationIssue]:
    validators = {
        "repository-qualification": _qualification_issues,
        "temporal-scopes": _temporal_scope_issues,
        "tool-scope-mappings": _mapping_issues,
        "pilot-runs": _pilot_run_issues,
        "coverage-results": _coverage_issues,
        "mutation-results": _mutation_issues,
        "sfl-results": _sfl_issues,
        "validation-results": _validation_result_issues,
    }
    return validators[contract.name](record, prefix)


def _issue(prefix: str, field: str, reason: str) -> CsvValidationIssue:
    return CsvValidationIssue(f"{prefix}.{field}", reason)


def _qualification_issues(
    record: Mapping[str, object],
    prefix: str,
) -> list[CsvValidationIssue]:
    issues: list[CsvValidationIssue] = []
    stage = record["stage"]
    attempt_number = record["attempt_number"]
    if stage == "queue-disposition" and attempt_number != 0:
        issues.append(_issue(prefix, "attempt_number", "must be 0 for queue-disposition"))
    if stage != "queue-disposition" and attempt_number not in {1, 2}:
        issues.append(_issue(prefix, "attempt_number", "must be 1 or 2 for an executed stage"))

    status = record["status"]
    failure_code = record["failure_code"]
    failure_statuses = {"failed", "blocked", "pending-decision"}
    if status in failure_statuses and failure_code is None:
        issues.append(_issue(prefix, "failure_code", "is required for this status"))
    if status not in failure_statuses and failure_code is not None:
        issues.append(_issue(prefix, "failure_code", "must be empty for this status"))
    if attempt_number != 0 and record["evidence_path"] is None:
        issues.append(_issue(prefix, "evidence_path", "is required for an executed stage"))

    image_digest = record["image_digest"]
    if image_digest is not None and not _OCI_DIGEST_PATTERN.fullmatch(str(image_digest)):
        issues.append(_issue(prefix, "image_digest", "must be an immutable OCI digest"))
    return issues


def _temporal_scope_issues(
    record: Mapping[str, object],
    prefix: str,
) -> list[CsvValidationIssue]:
    cutoff = record["cutoff_utc"]
    if record["window"] == "full" and cutoff is not None:
        return [_issue(prefix, "cutoff_utc", "must be empty for full")]
    if record["window"] != "full" and cutoff is None:
        return [_issue(prefix, "cutoff_utc", "is required for a restricted window")]
    return []


def _mapping_issues(record: Mapping[str, object], prefix: str) -> list[CsvValidationIssue]:
    issues: list[CsvValidationIssue] = []
    status = record["mapping_status"]
    scope_status = record["track_scope_status"]
    entity_type = record["native_entity_type"]
    entity = record["native_entity"]
    relationship = record["mapping_relationship"]
    reason = record["mapping_reason"]
    provenance = record["provenance"]
    filter_path = record["filter_config_path"]

    if (entity_type is None) != (entity is None):
        issues.append(
            _issue(prefix, "native_entity", "must be empty exactly when native_entity_type is empty")
        )
    if status == "mapped":
        if scope_status != "applicable":
            issues.append(_issue(prefix, "track_scope_status", "must be applicable for mapped"))
        if entity_type is None:
            issues.append(_issue(prefix, "native_entity_type", "is required for mapped"))
        if relationship is None:
            issues.append(_issue(prefix, "mapping_relationship", "is required for mapped"))
        if reason is not None:
            issues.append(_issue(prefix, "mapping_reason", "must be empty for mapped"))
        if filter_path is None:
            issues.append(_issue(prefix, "filter_config_path", "is required for mapped"))
        if relationship == "derived" and provenance is None:
            issues.append(_issue(prefix, "provenance", "is required for a derived mapping"))
        if relationship != "derived" and provenance is not None:
            issues.append(_issue(prefix, "provenance", "must be empty unless mapping is derived"))
    elif status == "not-applicable":
        if scope_status != "not-applicable":
            issues.append(
                _issue(prefix, "track_scope_status", "must be not-applicable for not-applicable")
            )
        for field, value in (
            ("native_entity_type", entity_type),
            ("native_entity", entity),
            ("mapping_relationship", relationship),
            ("provenance", provenance),
            ("filter_config_path", filter_path),
        ):
            if value is not None:
                issues.append(_issue(prefix, field, "must be empty for not-applicable"))
        if reason is None:
            issues.append(_issue(prefix, "mapping_reason", "is required for not-applicable"))
    else:
        if scope_status != "applicable":
            issues.append(_issue(prefix, "track_scope_status", "must be applicable for failed"))
        if relationship is not None:
            issues.append(_issue(prefix, "mapping_relationship", "must be empty for failed"))
        if provenance is not None:
            issues.append(_issue(prefix, "provenance", "must be empty for failed"))
        if filter_path is not None:
            issues.append(_issue(prefix, "filter_config_path", "must be empty for failed"))
        if reason is None:
            issues.append(_issue(prefix, "mapping_reason", "is required for failed"))
    return issues


def _pilot_run_issues(record: Mapping[str, object], prefix: str) -> list[CsvValidationIssue]:
    issues: list[CsvValidationIssue] = []
    attempt_number = record["attempt_number"]
    retry_reason = record["retry_reason"]
    if attempt_number not in {1, 2}:
        issues.append(_issue(prefix, "attempt_number", "must be 1 or 2"))
    if attempt_number == 1 and retry_reason is not None:
        issues.append(_issue(prefix, "retry_reason", "must be empty for attempt 1"))
    if attempt_number == 2 and retry_reason is None:
        issues.append(_issue(prefix, "retry_reason", "is required for attempt 2"))

    started = record["started_at_utc"]
    completed = record["completed_at_utc"]
    duration = record["execution_duration_seconds"]
    exit_code = record["native_exit_code"]
    if (started is None or completed is None) and duration is not None:
        issues.append(
            _issue(prefix, "execution_duration_seconds", "must be empty without both timestamps")
        )
    if started is not None and completed is not None and started > completed:
        issues.append(_issue(prefix, "completed_at_utc", "must not precede started_at_utc"))
    if record["result_status"] == "completed":
        for field, value in (
            ("started_at_utc", started),
            ("completed_at_utc", completed),
            ("execution_duration_seconds", duration),
            ("native_exit_code", exit_code),
        ):
            if value is None:
                issues.append(_issue(prefix, field, "is required for completed"))
    return issues


def _coverage_issues(record: Mapping[str, object], prefix: str) -> list[CsvValidationIssue]:
    issues: list[CsvValidationIssue] = []
    eligible = record["eligible_lines"]
    covered = record["covered_lines"]
    missed = record["missed_lines"]
    line_coverage = record["line_coverage"]
    if covered + missed != eligible:
        issues.append(_issue(prefix, "missed_lines", "covered_lines + missed_lines must equal eligible_lines"))
    if eligible == 0:
        if line_coverage is not None:
            issues.append(_issue(prefix, "line_coverage", "must be empty when eligible_lines is 0"))
        if record["report_status"] != "not-applicable":
            issues.append(_issue(prefix, "report_status", "must be not-applicable when eligible_lines is 0"))
    else:
        if line_coverage is None:
            issues.append(_issue(prefix, "line_coverage", "is required when eligible_lines is positive"))
        elif line_coverage != _ratio(covered, eligible):
            issues.append(_issue(prefix, "line_coverage", "must equal covered_lines / eligible_lines"))

    branch_values = (
        record["eligible_branches"],
        record["covered_branches"],
        record["missed_branches"],
    )
    branch_coverage = record["branch_coverage"]
    if branch_values[0] is None:
        if any(value is not None for value in branch_values[1:]) or branch_coverage is not None:
            issues.append(_issue(prefix, "eligible_branches", "all branch fields must be empty together"))
    else:
        eligible_branches, covered_branches, missed_branches = branch_values
        if covered_branches is None or missed_branches is None:
            issues.append(_issue(prefix, "covered_branches", "is required when branches are provided"))
        elif covered_branches + missed_branches != eligible_branches:
            issues.append(
                _issue(
                    prefix,
                    "missed_branches",
                    "covered_branches + missed_branches must equal eligible_branches",
                )
            )
        if eligible_branches == 0:
            if branch_coverage is not None:
                issues.append(_issue(prefix, "branch_coverage", "must be empty when eligible_branches is 0"))
        elif branch_coverage is None:
            issues.append(_issue(prefix, "branch_coverage", "is required for positive eligible_branches"))
        elif covered_branches is not None and branch_coverage != _ratio(
            covered_branches, eligible_branches
        ):
            issues.append(
                _issue(prefix, "branch_coverage", "must equal covered_branches / eligible_branches")
            )
    return issues


def _mutation_issues(record: Mapping[str, object], prefix: str) -> list[CsvValidationIssue]:
    if record["status_source"] == "native" and record["native_status"] is None:
        return [_issue(prefix, "native_status", "is required when status_source is native")]
    return []


def _sfl_issues(record: Mapping[str, object], prefix: str) -> list[CsvValidationIssue]:
    issues: list[CsvValidationIssue] = []
    counts = ("ef", "ep", "nf", "np", "suspiciousness")
    ranks = ("window_rank", "tie_size")
    top_fields = ("is_in_top_5", "is_in_top_10", "is_in_top_20", "is_in_top_30")
    exam_fields = ("exam_numerator", "exam_denominator", "exam")
    in_scope = record["in_scope"]
    ranked = record["ranked"]

    if not in_scope:
        if record["instrumented"]:
            issues.append(_issue(prefix, "instrumented", "must be false outside scope"))
        if ranked:
            issues.append(_issue(prefix, "ranked", "must be false outside scope"))
        for field in counts + ranks + exam_fields:
            if record[field] is not None:
                issues.append(_issue(prefix, field, "must be empty outside scope"))
        for field in top_fields:
            if record[field]:
                issues.append(_issue(prefix, field, "must be false outside scope"))
        return issues

    for field in counts:
        if record[field] is None:
            issues.append(_issue(prefix, field, "is required in scope"))
    if not ranked:
        issues.append(_issue(prefix, "ranked", "must be true in scope"))
    if ranked:
        for field in ranks:
            if record[field] is None:
                issues.append(_issue(prefix, field, "is required when ranked"))
        window_rank = record["window_rank"]
        if window_rank is not None:
            for limit, field in ((5, "is_in_top_5"), (10, "is_in_top_10"), (20, "is_in_top_20"), (30, "is_in_top_30")):
                if record[field] != (window_rank <= limit):
                    issues.append(_issue(prefix, field, "must agree with window_rank"))
    else:
        for field in ranks:
            if record[field] is not None:
                issues.append(_issue(prefix, field, "must be empty when not ranked"))
        for field in top_fields:
            if record[field]:
                issues.append(_issue(prefix, field, "must be false when not ranked"))

    is_ground_truth = record["is_ground_truth"]
    if is_ground_truth:
        for field in exam_fields:
            if record[field] is None:
                issues.append(_issue(prefix, field, "is required for ground truth in scope"))
        numerator = record["exam_numerator"]
        denominator = record["exam_denominator"]
        exam = record["exam"]
        if numerator is not None and record["window_rank"] is not None and numerator != record["window_rank"]:
            issues.append(_issue(prefix, "exam_numerator", "must equal window_rank"))
        if numerator is not None and denominator is not None and exam is not None and exam != _ratio(numerator, denominator):
            issues.append(_issue(prefix, "exam", "must equal exam_numerator / exam_denominator"))
    else:
        for field in exam_fields:
            if record[field] is not None:
                issues.append(_issue(prefix, field, "must be empty for non-ground-truth"))
    return issues


def _validation_result_issues(
    record: Mapping[str, object],
    prefix: str,
) -> list[CsvValidationIssue]:
    issues: list[CsvValidationIssue] = []
    scope = record["validation_scope"]
    condition_fields = ("condition_id", "unit_id", "language", "track", "window")
    if scope == "condition":
        for field in condition_fields:
            if record[field] is None:
                issues.append(_issue(prefix, field, "is required for condition scope"))
    elif scope == "track":
        if record["language"] is None:
            issues.append(_issue(prefix, "language", "is required for track scope"))
        if record["track"] is None:
            issues.append(_issue(prefix, "track", "is required for track scope"))

    if record["rule"] == "track-status":
        if scope != "track":
            issues.append(_issue(prefix, "validation_scope", "must be track for track-status"))
        if record["observed_value"] not in {"validated", "blocked", "invalid"}:
            issues.append(_issue(prefix, "observed_value", "must be validated, blocked, or invalid"))
    if record["rule"] == "main-study-readiness":
        if scope != "pilot":
            issues.append(_issue(prefix, "validation_scope", "must be pilot for main-study-readiness"))
        if record["observed_value"] not in {"go", "no-go"}:
            issues.append(_issue(prefix, "observed_value", "must be go or no-go"))
    return issues


def _ratio(numerator: int, denominator: int) -> Decimal:
    with localcontext() as context:
        context.prec = 50
        return _round_decimal(Decimal(numerator) / Decimal(denominator))


def _append_duplicate_key_issues(
    contract: CsvContract,
    records: Sequence[Mapping[str, object]],
    issues: list[CsvValidationIssue],
) -> None:
    seen: dict[tuple[object, ...], int] = {}
    for index, record in enumerate(records):
        key = tuple(record[field] for field in contract.key_fields)
        previous_index = seen.get(key)
        if previous_index is not None:
            fields = ", ".join(contract.key_fields)
            issues.append(
                CsvValidationIssue(
                    f"records[{index}]",
                    f"duplicates key ({fields}) first used by records[{previous_index}]",
                )
            )
        else:
            seen[key] = index


def _condition_positions(
    contract: CsvContract,
    records: Sequence[Mapping[str, object]],
    condition_order: Sequence[str] | None,
    issues: list[CsvValidationIssue],
) -> dict[str, int]:
    if contract.name not in _CONDITION_ORDERED_DATASETS:
        return {}
    condition_ids = {record["condition_id"] for record in records if record["condition_id"] is not None}
    if not condition_ids:
        return {}
    if condition_order is None:
        if len(condition_ids) > 1:
            issues.append(
                CsvValidationIssue(
                    "condition_order",
                    "is required when records span more than one condition",
                )
            )
            return {}
        return {str(next(iter(condition_ids))): 0}
    if isinstance(condition_order, (str, bytes)):
        issues.append(CsvValidationIssue("condition_order", "must be a sequence of condition IDs"))
        return {}

    positions: dict[str, int] = {}
    for index, condition_id in enumerate(condition_order):
        if not isinstance(condition_id, str) or not condition_id:
            issues.append(
                CsvValidationIssue(f"condition_order[{index}]", "must be a non-empty condition ID")
            )
        elif condition_id in positions:
            issues.append(
                CsvValidationIssue(f"condition_order[{index}]", "duplicates a condition ID")
            )
        else:
            positions[condition_id] = index
    for condition_id in sorted(str(value) for value in condition_ids):
        if condition_id not in positions:
            issues.append(
                CsvValidationIssue(
                    "condition_order",
                    f"does not include condition_id {condition_id}",
                )
            )
    return positions


def _append_order_issues(
    contract: CsvContract,
    records: Sequence[Mapping[str, object]],
    condition_positions: Mapping[str, int],
    issues: list[CsvValidationIssue],
) -> None:
    previous_key: tuple[object, ...] | None = None
    for index, record in enumerate(records):
        key = _record_order_key(contract, record, condition_positions)
        if previous_key is not None and key < previous_key:
            issues.append(
                CsvValidationIssue(
                    f"records[{index}]",
                    "is not in the documented deterministic order",
                )
            )
        previous_key = key


def _record_order_key(
    contract: CsvContract,
    record: Mapping[str, object],
    condition_positions: Mapping[str, int],
) -> tuple[object, ...]:
    name = contract.name
    if name == "repository-qualification":
        return (
            _LANGUAGE_ORDER[record["language"]],
            record["candidate_rank"],
            _text_key(record["qualification_subject"]),
            _STAGE_ORDER[record["stage"]],
            record["attempt_number"],
        )
    if name == "temporal-scopes":
        return (
            _text_key(record["unit_id"]),
            _WINDOW_ORDER[record["window"]],
            _text_key(record["source_path"]),
        )
    if name == "tool-scope-mappings":
        return (
            _condition_key(record, condition_positions),
            _text_key(record["source_path"]),
            _text_key(record["native_entity_type"]),
            _text_key(record["native_entity"]),
        )
    if name == "pilot-runs":
        return (_condition_key(record, condition_positions), record["attempt_number"])
    if name == "coverage-results":
        return (_condition_key(record, condition_positions), _text_key(record["source_path"]))
    if name == "mutation-results":
        return (
            _condition_key(record, condition_positions),
            _text_key(record["source_path"]),
            record["line_number"],
            _text_key(record["operator_native"]),
            _text_key(record["native_mutant_key"]),
        )
    if name == "sfl-results":
        return (
            _condition_key(record, condition_positions),
            _FORMULA_ORDER[record["formula"]],
            _text_key(record["source_path"]),
            record["line_number"],
        )
    if name == "validation-results":
        return (
            _VALIDATION_SCOPE_ORDER[record["validation_scope"]],
            _text_key(record["language"]),
            _text_key(record["track"]),
            _text_key(record["unit_id"]),
            _condition_key(record, condition_positions),
            _nullable_int_key(record["attempt_number"]),
            _text_key(record["artifact"]),
            _text_key(record["rule"]),
        )
    raise AssertionError(f"missing sort key for {name}")


def _condition_key(record: Mapping[str, object], positions: Mapping[str, int]) -> tuple[int, str]:
    condition_id = record.get("condition_id")
    if condition_id is None:
        return (-1, "")
    text = str(condition_id)
    return (positions.get(text, len(positions)), text)


def _text_key(value: object) -> str:
    return "" if value is None else str(value)


def _nullable_int_key(value: object) -> int:
    return -1 if value is None else int(value)


def _format_value(column: CsvColumn, value: object) -> str:
    if value is None:
        return ""
    if column.value_type == "decimal":
        return _format_decimal(value)
    if column.value_type == "bool":
        return "true" if value else "false"
    if column.value_type == "timestamp":
        return _format_timestamp(value)
    return str(value)


def _raise_if_issues(issues: Sequence[CsvValidationIssue]) -> None:
    if issues:
        raise CsvContractError(sorted(issues, key=lambda issue: (issue.field, issue.reason)))
