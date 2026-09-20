"""Atomic artifact persistence and local attempt recovery for the pilot."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
from pathlib import Path, PurePosixPath
from typing import TypeAlias

from temporal_analysis.contracts import (
    ContractValidationError,
    load_json,
    validate_document,
)
from temporal_analysis.csv_contracts import (
    CSV_FILENAMES,
    get_csv_contract,
    serialize_csv_records,
)
from temporal_analysis.path_validation import is_relative_posix_path


JsonDocument: TypeAlias = Mapping[str, object]
ContainerActivityCheck: TypeAlias = Callable[[str], bool]
ReceiptNormalizer: TypeAlias = Callable[[JsonDocument, JsonDocument], JsonDocument]

_PROJECTION_PATHS = frozenset({*CSV_FILENAMES.values(), "pilot-summary.md"})


class ArtifactStoreError(RuntimeError):
    """Raised when an artifact operation would break the pilot evidence contract."""


class ImmutableArtifactError(ArtifactStoreError):
    """Raised when code tries to replace an immutable source artifact."""


class AttemptStateError(ArtifactStoreError):
    """Raised when an attempt transition is outside the two-attempt state machine."""


class ArtifactKind(str, Enum):
    """Whether an artifact is evidence or a reconstructible projection."""

    IMMUTABLE_SOURCE = "immutable-source"
    PROJECTION = "projection"


class RecoveryDisposition(str, Enum):
    """The only local recovery actions permitted after an interrupted attempt."""

    REUSE_RESULT = "reuse-result"
    NORMALIZE_RECEIPT = "normalize-receipt"
    CONTAINER_ACTIVE = "container-active"
    CONTAINER_STATE_UNKNOWN = "container-state-unknown"
    SEAL_FAILED_TECHNICAL = "seal-failed-technical"
    SEAL_INVALID = "seal-invalid"
    RETRY_ALLOWED = "retry-allowed"
    BLOCKED = "blocked"
    INVALID_RESULT = "invalid-result"


@dataclass(frozen=True)
class RecoveryOutcome:
    """Evidence and permitted action for a single persisted attempt."""

    disposition: RecoveryDisposition
    attempt_path: str
    message: str
    attempt: JsonDocument
    receipt: JsonDocument | None = None
    result: JsonDocument | None = None


class ArtifactStore:
    """Persist pilot evidence without overwriting it and rebuild projections safely."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def classify(self, relative_path: str) -> ArtifactKind:
        """Classify one safe artifact path using the root layout from the plan."""
        self._path(relative_path)
        if relative_path in _PROJECTION_PATHS:
            return ArtifactKind.PROJECTION
        return ArtifactKind.IMMUTABLE_SOURCE

    def path(self, relative_path: str) -> Path:
        """Return a safe path contained by this artifacts root."""
        return self._path(relative_path)

    def write_immutable_bytes(self, relative_path: str, content: bytes) -> Path:
        """Atomically create source evidence once, rejecting every overwrite."""
        self._require_kind(relative_path, ArtifactKind.IMMUTABLE_SOURCE)
        destination = self._path(relative_path)
        _atomic_create(destination, content)
        return destination

    def write_immutable_file(self, relative_path: str, source: Path) -> Path:
        """Atomically copy one regular native artifact without retaining a mutable source."""
        self._require_kind(relative_path, ArtifactKind.IMMUTABLE_SOURCE)
        if source.is_symlink() or not source.is_file():
            raise ArtifactStoreError(f"native artifact is not a regular file: {source}")
        destination = self._path(relative_path)
        _atomic_create_from_file(destination, source)
        return destination

    def write_immutable_json(
        self,
        relative_path: str,
        document: JsonDocument,
        document_kind: str,
    ) -> Path:
        """Validate and preserve a JSON contract as immutable evidence."""
        validate_document(document, document_kind)
        return self.write_immutable_bytes(relative_path, _serialize_json(document))

    def write_projection_bytes(self, relative_path: str, content: bytes) -> Path:
        """Atomically replace one reconstructible CSV or the pilot summary."""
        self._require_kind(relative_path, ArtifactKind.PROJECTION)
        destination = self._path(relative_path)
        _atomic_replace(destination, content)
        return destination

    def write_projection_text(self, relative_path: str, content: str) -> Path:
        """Atomically replace a UTF-8 projection without a byte-order mark."""
        return self.write_projection_bytes(relative_path, content.encode("utf-8"))

    def rebuild_csv(
        self,
        dataset: str,
        records: Sequence[Mapping[str, object]],
        *,
        condition_order: Sequence[str] | None = None,
    ) -> Path:
        """Rebuild a public CSV solely from already preserved evidence."""
        contract = get_csv_contract(dataset)
        content = serialize_csv_records(
            dataset,
            records,
            condition_order=condition_order,
        ).encode("utf-8")
        return self.write_projection_bytes(contract.filename, content)

    def write_attempt(self, attempt_path: str, attempt: JsonDocument) -> Path:
        """Record an attempt before native execution, enforcing attempts 1 and 2."""
        validate_document(attempt, "attempt")
        number = _attempt_number(attempt)
        directory = self._attempt_directory(attempt_path, number)
        self._assert_attempt_transition(directory, number)
        return self.write_immutable_json(
            f"{attempt_path}/attempt.json",
            attempt,
            "attempt",
        )

    def write_native_exit(self, attempt_path: str, receipt: JsonDocument) -> Path:
        """Preserve the executor receipt after native process completion."""
        self.read_attempt(attempt_path)
        validate_document(receipt, "native-exit")
        return self.write_immutable_json(
            f"{attempt_path}/native-exit.json",
            receipt,
            "native-exit",
        )

    def write_result(self, attempt_path: str, result: JsonDocument) -> Path:
        """Seal a normalized result once after matching it to its attempt."""
        attempt = self.read_attempt(attempt_path)
        validate_document(result, "result")
        _assert_same_attempt(attempt, result)
        self._validate_result_paths(attempt_path, attempt, result)
        return self.write_immutable_json(
            f"{attempt_path}/result.json",
            result,
            "result",
        )

    def read_attempt(self, attempt_path: str) -> JsonDocument:
        """Read a valid immutable attempt envelope."""
        document = self._read_contract(f"{attempt_path}/attempt.json", "attempt")
        assert isinstance(document, Mapping)
        return document

    def read_native_exit(self, attempt_path: str) -> JsonDocument:
        """Read a valid immutable native exit receipt."""
        document = self._read_contract(
            f"{attempt_path}/native-exit.json",
            "native-exit",
        )
        assert isinstance(document, Mapping)
        return document

    def read_result(self, attempt_path: str) -> JsonDocument:
        """Read a valid immutable normalized result."""
        document = self._read_contract(f"{attempt_path}/result.json", "result")
        assert isinstance(document, Mapping)
        return document

    def _assert_attempt_transition(self, directory: Path, number: int) -> None:
        if number == 1:
            second_attempt = directory.parent / "attempt-2"
            if second_attempt.exists():
                raise AttemptStateError(
                    "attempt 2 already exists; attempt 1 cannot be created"
                )
            return

        first_result_path = directory.parent / "attempt-1" / "result.json"
        if not first_result_path.is_file():
            raise AttemptStateError(
                "attempt 2 requires a sealed failed-technical attempt 1"
            )
        try:
            first_result = self._read_contract_path(first_result_path, "result")
        except ContractValidationError as error:
            raise AttemptStateError(
                "attempt 1 result is not a valid contract"
            ) from error
        if (
            not isinstance(first_result, Mapping)
            or first_result["result_status"] != "failed-technical"
        ):
            raise AttemptStateError("attempt 2 requires a failed-technical attempt 1")

    def _attempt_directory(self, attempt_path: str, number: int) -> Path:
        directory = self._path(attempt_path)
        if directory.name != f"attempt-{number}":
            raise AttemptStateError(
                f"attempt path must end with attempt-{number}: {attempt_path}"
            )
        return directory

    def _read_contract(self, relative_path: str, document_kind: str) -> object:
        return self._read_contract_path(self._path(relative_path), document_kind)

    @staticmethod
    def _read_contract_path(path: Path, document_kind: str) -> object:
        document = load_json(path)
        validate_document(document, document_kind)
        return document

    def _validate_result_paths(
        self,
        attempt_path: str,
        attempt: JsonDocument,
        result: JsonDocument,
    ) -> None:
        raw_paths = result["raw_artifact_paths"]
        assert isinstance(raw_paths, list)
        self._validate_paths_within_attempt(attempt_path, raw_paths)

        if result["result_status"] == "completed":
            expected_paths = attempt["command"]
            assert isinstance(expected_paths, Mapping)
            expected = expected_paths["expected_artifacts"]
            assert isinstance(expected, list)
            missing = sorted(set(expected).difference(raw_paths))
            if missing:
                raise ArtifactStoreError(
                    "completed result does not reference expected artifacts: "
                    + ", ".join(missing)
                )

    def _validate_receipt(
        self,
        attempt_path: str,
        attempt: JsonDocument,
    ) -> JsonDocument:
        receipt = self.read_native_exit(attempt_path)
        if receipt["command"] != attempt["command"]:
            raise ArtifactStoreError(
                "native exit command does not match the recorded attempt"
            )

        raw_paths = receipt["raw_artifact_paths"]
        assert isinstance(raw_paths, list)
        self._validate_paths_within_attempt(attempt_path, raw_paths)
        command = attempt["command"]
        assert isinstance(command, Mapping)
        expected = command["expected_artifacts"]
        assert isinstance(expected, list)
        missing = sorted(set(expected).difference(raw_paths))
        if missing:
            raise ArtifactStoreError(
                "native exit receipt is missing expected artifacts: "
                + ", ".join(missing)
            )
        return receipt

    def _validate_paths_within_attempt(
        self,
        attempt_path: str,
        raw_paths: Sequence[object],
    ) -> None:
        for raw_path in raw_paths:
            if not isinstance(raw_path, str):
                raise ArtifactStoreError("raw artifact path must be a string")
            relative_path = f"{attempt_path}/{raw_path}"
            absolute_path = self._path(relative_path)
            if not absolute_path.is_file():
                raise ArtifactStoreError(
                    f"raw artifact path is missing or is not a file: {raw_path}"
                )

    def _require_kind(self, relative_path: str, expected: ArtifactKind) -> None:
        actual = self.classify(relative_path)
        if actual != expected:
            raise ArtifactStoreError(
                f"{relative_path} is a {actual.value}, not a {expected.value}"
            )

    def _path(self, relative_path: str) -> Path:
        if not is_relative_posix_path(relative_path):
            raise ArtifactStoreError(f"unsafe artifact path: {relative_path!r}")
        return self.root.joinpath(*PurePosixPath(relative_path).parts)


class AttemptRecovery:
    """Classify and seal interrupted local attempts without rerunning native tools."""

    def __init__(self, artifacts: ArtifactStore) -> None:
        self.artifacts = artifacts

    def inspect(
        self,
        attempt_path: str,
        *,
        is_container_active: ContainerActivityCheck,
    ) -> RecoveryOutcome:
        """Inspect one attempt and return the only recovery action currently allowed."""
        attempt = self.artifacts.read_attempt(attempt_path)
        result_path = self.artifacts.path(f"{attempt_path}/result.json")
        if result_path.exists():
            return self._result_outcome(attempt_path, attempt)

        receipt_path = self.artifacts.path(f"{attempt_path}/native-exit.json")
        if receipt_path.exists():
            try:
                receipt = self.artifacts._validate_receipt(attempt_path, attempt)
            except (ArtifactStoreError, ContractValidationError) as error:
                return RecoveryOutcome(
                    RecoveryDisposition.SEAL_INVALID,
                    attempt_path,
                    f"Native receipt or output is invalid: {error}",
                    attempt,
                )
            return RecoveryOutcome(
                RecoveryDisposition.NORMALIZE_RECEIPT,
                attempt_path,
                "Native receipt and expected artifacts are valid; normalize them once.",
                attempt,
                receipt=receipt,
            )

        container_name = attempt["container_name"]
        assert isinstance(container_name, str)
        try:
            active = is_container_active(container_name)
        except Exception as error:
            return RecoveryOutcome(
                RecoveryDisposition.CONTAINER_STATE_UNKNOWN,
                attempt_path,
                f"Could not confirm whether the container is active: {error}",
                attempt,
            )
        if active:
            return RecoveryOutcome(
                RecoveryDisposition.CONTAINER_ACTIVE,
                attempt_path,
                "Container is still active; do not start another process or retry.",
                attempt,
            )
        return RecoveryOutcome(
            RecoveryDisposition.SEAL_FAILED_TECHNICAL,
            attempt_path,
            "Container is inactive and no recoverable receipt exists.",
            attempt,
        )

    def recover(
        self,
        attempt_path: str,
        *,
        is_container_active: ContainerActivityCheck,
        normalize_receipt: ReceiptNormalizer | None = None,
    ) -> RecoveryOutcome:
        """Apply a permitted local action without invoking a native executor."""
        outcome = self.inspect(
            attempt_path,
            is_container_active=is_container_active,
        )
        if outcome.disposition == RecoveryDisposition.NORMALIZE_RECEIPT:
            if normalize_receipt is None:
                return outcome
            assert outcome.receipt is not None
            result = normalize_receipt(outcome.attempt, outcome.receipt)
            self.artifacts.write_result(attempt_path, result)
            return self.inspect(attempt_path, is_container_active=is_container_active)

        if outcome.disposition == RecoveryDisposition.SEAL_FAILED_TECHNICAL:
            self.artifacts.write_result(
                attempt_path,
                _recovery_result(
                    outcome.attempt,
                    result_status="failed-technical",
                    reason_code="controller-interrupted",
                    message="No recoverable native receipt was found after the container stopped.",
                ),
            )
            return self.inspect(attempt_path, is_container_active=is_container_active)

        if outcome.disposition == RecoveryDisposition.SEAL_INVALID:
            self.artifacts.write_result(
                attempt_path,
                _recovery_result(
                    outcome.attempt,
                    result_status="invalid",
                    reason_code="native-evidence-invalid",
                    message=outcome.message,
                ),
            )
            return self.inspect(attempt_path, is_container_active=is_container_active)

        return outcome

    def next_attempt_number(
        self,
        condition_id: str,
        *,
        is_container_active: ContainerActivityCheck,
    ) -> int:
        """Return 1 or 2 for an official condition, never creating attempt 3."""
        first_path = f"conditions/{condition_id}/attempts/attempt-1"
        first_attempt = self.artifacts.path(f"{first_path}/attempt.json")
        if not first_attempt.exists():
            return 1

        first_outcome = self.recover(
            first_path,
            is_container_active=is_container_active,
        )
        if first_outcome.disposition != RecoveryDisposition.RETRY_ALLOWED:
            raise AttemptStateError(
                f"condition {condition_id} cannot start a new attempt: "
                f"{first_outcome.disposition.value}"
            )

        second_path = f"conditions/{condition_id}/attempts/attempt-2"
        second_attempt = self.artifacts.path(f"{second_path}/attempt.json")
        if second_attempt.exists():
            second_outcome = self.recover(
                second_path,
                is_container_active=is_container_active,
            )
            raise AttemptStateError(
                f"condition {condition_id} has no third attempt after "
                f"{second_outcome.disposition.value}"
            )
        return 2

    def _result_outcome(
        self,
        attempt_path: str,
        attempt: JsonDocument,
    ) -> RecoveryOutcome:
        try:
            result = self.artifacts.read_result(attempt_path)
            _assert_same_attempt(attempt, result)
            self.artifacts._validate_result_paths(attempt_path, attempt, result)
        except (ArtifactStoreError, ContractValidationError) as error:
            return RecoveryOutcome(
                RecoveryDisposition.INVALID_RESULT,
                attempt_path,
                f"The immutable result cannot be reused: {error}",
                attempt,
            )

        status = result["result_status"]
        number = _attempt_number(result)
        if status == "completed":
            disposition = RecoveryDisposition.REUSE_RESULT
            message = "Result is complete and valid; rebuild projections without native execution."
        elif status == "failed-technical" and number == 1:
            disposition = RecoveryDisposition.RETRY_ALLOWED
            message = "The first attempt failed technically; one retry is allowed."
        else:
            disposition = RecoveryDisposition.BLOCKED
            message = "The sealed result blocks a further automatic attempt."
        return RecoveryOutcome(disposition, attempt_path, message, attempt, result=result)


def _atomic_create(destination: Path, content: bytes) -> None:
    """Publish fully written evidence with a new hard link that cannot overwrite."""
    temporary_path = _write_temporary(destination, content)
    try:
        try:
            os.link(temporary_path, destination)
        except FileExistsError as error:
            raise ImmutableArtifactError(
                f"immutable artifact already exists: {destination}"
            ) from error
    finally:
        temporary_path.unlink(missing_ok=True)
    _sync_directory(destination.parent)


def _atomic_create_from_file(destination: Path, source: Path) -> None:
    """Publish a copied native file only when no evidence exists at destination."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.name}.",
        suffix=".tmp",
        dir=destination.parent,
    )
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as output, source.open("rb") as input_file:
            shutil.copyfileobj(input_file, output)
            output.flush()
            os.fsync(output.fileno())
        try:
            os.link(temporary_path, destination)
        except FileExistsError as error:
            raise ImmutableArtifactError(
                f"immutable artifact already exists: {destination}"
            ) from error
    finally:
        temporary_path.unlink(missing_ok=True)
    _sync_directory(destination.parent)


def _atomic_replace(destination: Path, content: bytes) -> None:
    """Publish a fully written projection using an atomic replacement."""
    temporary_path = _write_temporary(destination, content)
    try:
        os.replace(temporary_path, destination)
    finally:
        temporary_path.unlink(missing_ok=True)
    _sync_directory(destination.parent)


def _write_temporary(destination: Path, content: bytes) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.name}.",
        suffix=".tmp",
        dir=destination.parent,
    )
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as output:
            output.write(content)
            output.flush()
            os.fsync(output.fileno())
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise
    return temporary_path


def _sync_directory(directory: Path) -> None:
    """Flush directory metadata where the platform exposes directory descriptors."""
    if os.name == "nt":
        return
    descriptor = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _serialize_json(document: JsonDocument) -> bytes:
    return (json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode(
        "utf-8"
    )


def _attempt_number(document: JsonDocument) -> int:
    value = document["attempt_number"]
    assert isinstance(value, int)
    return value


def _assert_same_attempt(attempt: JsonDocument, result: JsonDocument) -> None:
    if _attempt_number(attempt) != _attempt_number(result):
        raise AttemptStateError("result attempt_number does not match attempt.json")
    for key in ("condition_id", "qualification_key"):
        if key in attempt or key in result:
            if attempt.get(key) != result.get(key):
                raise AttemptStateError(f"result {key} does not match attempt.json")


def _recovery_result(
    attempt: JsonDocument,
    *,
    result_status: str,
    reason_code: str,
    message: str,
) -> JsonDocument:
    result: dict[str, object] = {
        "attempt_number": _attempt_number(attempt),
        "result_status": result_status,
        "reason_code": reason_code,
        "message": message,
        "started_at_utc": None,
        "completed_at_utc": None,
        "execution_duration_seconds": None,
        "native_exit_code": None,
        "raw_artifact_paths": [],
        "retry_reason": None,
    }
    if "condition_id" in attempt:
        result["condition_id"] = attempt["condition_id"]
    else:
        result["qualification_key"] = attempt["qualification_key"]
    if _attempt_number(attempt) == 2:
        result["retry_reason"] = reason_code
    return result
