"""Candidate-scoped qualification evidence for Cosmic Ray 8.7.0."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from temporal_analysis.path_validation import is_relative_posix_path
from temporal_analysis.mutpy import REQUIRED_MUTPY_CAPABILITIES


COSMIC_RAY_VERSION = "8.7.0"
MUTPY_VERSION = "0.6.1"
REQUIRED_COSMIC_RAY_CAPABILITIES = (
    "installation",
    "syntax",
    "pytest",
    "opportunity-enumeration",
    "operator-catalog",
    "target-filter",
    "mutant-format",
)
_CHECK_RESULTS = frozenset({"passed", "failed", "not-run"})
_DOCUMENT_KEYS = frozenset(
    {"candidate", "checks", "environment", "mutpy_fallback", "tool", "tool_version"}
)
_CANDIDATE_KEYS = frozenset(
    {
        "anchor_committer_date_utc",
        "anchor_sha",
        "candidate_rank",
        "repository_family_id",
        "repository_url",
        "unit_id",
    }
)
_ENVIRONMENT_KEYS = frozenset(
    {"environment_id", "image_digest", "runtime_versions", "sysctls"}
)
_MUTPY_FALLBACK_KEYS = frozenset(
    {"evidence_path", "failed_requirement", "status", "tool", "tool_version"}
)
_CHECK_KEYS = frozenset(
    {
        "requirement",
        "command",
        "tool_version",
        "result",
        "evidence_path",
        "message",
    }
)
_RUNTIME_VERSION_KEYS = frozenset(
    {
        "coverage.py",
        "cosmic-ray",
        "pycares",
        "pycurl",
        "pytest",
        "python",
        "twisted",
    }
)
_APPROVED_SYSCTLS = {"net.ipv4.ip_unprivileged_port_start": "1024"}


class CosmicRayQualificationError(ValueError):
    """Raised when candidate-scoped Cosmic Ray evidence is invalid."""


@dataclass(frozen=True)
class CosmicRayQualificationCandidate:
    """The real candidate snapshot to which the decision applies."""

    candidate_rank: int
    repository_family_id: str
    repository_url: str
    unit_id: str
    anchor_sha: str
    anchor_committer_date_utc: str

    def __post_init__(self) -> None:
        if (
            not isinstance(self.candidate_rank, int)
            or isinstance(self.candidate_rank, bool)
            or self.candidate_rank < 1
        ):
            raise CosmicRayQualificationError(
                "candidate_rank must be a positive integer"
            )
        for value in (self.repository_family_id, self.repository_url, self.unit_id):
            if not isinstance(value, str) or not value:
                raise CosmicRayQualificationError(
                    "qualification candidate contains an empty field"
                )
        _require_git_sha(self.anchor_sha, "qualification anchor_sha")
        if not _is_utc_timestamp(self.anchor_committer_date_utc):
            raise CosmicRayQualificationError(
                "qualification anchor date must be an ISO UTC timestamp"
            )


@dataclass(frozen=True)
class MutPyFallback:
    """The documented MutPy failure that permits this second candidate."""

    tool_version: str
    status: str
    failed_requirement: str
    evidence_path: str

    def __post_init__(self) -> None:
        if self.tool_version != MUTPY_VERSION:
            raise CosmicRayQualificationError(
                "Cosmic Ray fallback requires the documented MutPy 0.6.1 failure"
            )
        if self.status != "failed":
            raise CosmicRayQualificationError(
                "Cosmic Ray fallback requires a failed MutPy qualification"
            )
        if self.failed_requirement not in REQUIRED_MUTPY_CAPABILITIES:
            raise CosmicRayQualificationError(
                "MutPy fallback must identify a documented failed requirement"
            )
        if not is_relative_posix_path(self.evidence_path):
            raise CosmicRayQualificationError(
                "MutPy fallback evidence path is unsafe"
            )


@dataclass(frozen=True)
class CosmicRayQualificationEnvironment:
    """The immutable OCI environment used for all capability checks."""

    environment_id: str
    image_digest: str
    runtime_versions: Mapping[str, str]
    sysctls: Mapping[str, str]

    def __post_init__(self) -> None:
        if not isinstance(self.environment_id, str) or not self.environment_id:
            raise CosmicRayQualificationError(
                "qualification environment_id must be non-empty"
            )
        if not _is_image_digest(self.image_digest):
            raise CosmicRayQualificationError(
                "qualification image_digest must be a sha256 digest"
            )
        if set(self.runtime_versions) != _RUNTIME_VERSION_KEYS or any(
            not isinstance(value, str) or not value
            for value in self.runtime_versions.values()
        ):
            raise CosmicRayQualificationError(
                "runtime_versions must fix the complete approved Python environment"
            )
        if self.runtime_versions["cosmic-ray"] != COSMIC_RAY_VERSION:
            raise CosmicRayQualificationError(
                "qualification environment has an unsupported Cosmic Ray version"
            )
        if dict(self.sysctls) != _APPROVED_SYSCTLS:
            raise CosmicRayQualificationError(
                "qualification environment must record the approved sysctl"
            )


@dataclass(frozen=True)
class CosmicRayQualificationCheck:
    """One mandatory, versioned capability outcome with native evidence."""

    requirement: str
    command: tuple[str, ...]
    tool_version: str
    result: str
    evidence_path: str
    message: str

    def __post_init__(self) -> None:
        if self.requirement not in REQUIRED_COSMIC_RAY_CAPABILITIES:
            raise CosmicRayQualificationError(
                f"unknown Cosmic Ray qualification requirement: {self.requirement!r}"
            )
        if not self.command or any(
            not isinstance(token, str) or not token for token in self.command
        ):
            raise CosmicRayQualificationError(
                "Cosmic Ray qualification command must contain non-empty tokens"
            )
        if self.tool_version != COSMIC_RAY_VERSION:
            raise CosmicRayQualificationError(
                f"Cosmic Ray qualification requires fixed version {COSMIC_RAY_VERSION}"
            )
        if self.result not in _CHECK_RESULTS:
            raise CosmicRayQualificationError(
                "Cosmic Ray qualification result is invalid"
            )
        if not is_relative_posix_path(self.evidence_path):
            raise CosmicRayQualificationError(
                "Cosmic Ray qualification evidence path is unsafe"
            )
        if not isinstance(self.message, str) or not self.message:
            raise CosmicRayQualificationError(
                "Cosmic Ray qualification message must be non-empty"
            )


@dataclass(frozen=True)
class CosmicRayQualification:
    """Complete candidate-scoped capability decision."""

    tool_version: str
    candidate: CosmicRayQualificationCandidate
    mutpy_fallback: MutPyFallback
    environment: CosmicRayQualificationEnvironment
    checks: tuple[CosmicRayQualificationCheck, ...]

    def __post_init__(self) -> None:
        if self.tool_version != COSMIC_RAY_VERSION:
            raise CosmicRayQualificationError(
                f"Cosmic Ray qualification requires fixed version {COSMIC_RAY_VERSION}"
            )
        if tuple(check.requirement for check in self.checks) != (
            REQUIRED_COSMIC_RAY_CAPABILITIES
        ):
            raise CosmicRayQualificationError(
                "Cosmic Ray qualification checks must contain every required capability in order"
            )
        failure_recorded = False
        for check in self.checks:
            if check.result == "not-run" and not failure_recorded:
                raise CosmicRayQualificationError(
                    "an unrun Cosmic Ray capability requires an earlier recorded failure"
                )
            failure_recorded = failure_recorded or check.result == "failed"

    @property
    def failed_requirements(self) -> tuple[str, ...]:
        return tuple(
            check.requirement for check in self.checks if check.result == "failed"
        )

    @property
    def status(self) -> str:
        if self.failed_requirements:
            return "failed"
        if any(check.result == "not-run" for check in self.checks):
            return "incomplete"
        return "approved"

    @property
    def adapter_permitted(self) -> bool:
        return self.status == "approved"

    @property
    def fallback_permitted(self) -> bool:
        return self.status == "failed"


def qualification_from_document(document: object) -> CosmicRayQualification:
    """Validate a candidate-scoped Cosmic Ray qualification decision."""
    if not isinstance(document, Mapping) or set(document) != _DOCUMENT_KEYS:
        raise CosmicRayQualificationError(
            "Cosmic Ray qualification document has an unexpected structure"
        )
    if (
        document["tool"] != "cosmic-ray"
        or document["tool_version"] != COSMIC_RAY_VERSION
    ):
        raise CosmicRayQualificationError(
            "Cosmic Ray qualification must identify fixed version 8.7.0"
        )
    return CosmicRayQualification(
        tool_version=COSMIC_RAY_VERSION,
        candidate=_qualification_candidate(document["candidate"]),
        mutpy_fallback=_mutpy_fallback(document["mutpy_fallback"]),
        environment=_qualification_environment(document["environment"]),
        checks=_qualification_checks(document["checks"]),
    )


def load_cosmic_ray_qualification(path: Path) -> CosmicRayQualification:
    """Load a qualification decision while rejecting unsafe JSON ambiguity."""
    return qualification_from_document(_read_json(path))


def _qualification_candidate(raw: object) -> CosmicRayQualificationCandidate:
    if not isinstance(raw, Mapping) or set(raw) != _CANDIDATE_KEYS:
        raise CosmicRayQualificationError(
            "qualification candidate has an unexpected structure"
        )
    return CosmicRayQualificationCandidate(**raw)


def _mutpy_fallback(raw: object) -> MutPyFallback:
    if not isinstance(raw, Mapping) or set(raw) != _MUTPY_FALLBACK_KEYS:
        raise CosmicRayQualificationError(
            "MutPy fallback has an unexpected structure"
        )
    if raw["tool"] != "mutpy":
        raise CosmicRayQualificationError(
            "Cosmic Ray fallback must reference MutPy"
        )
    return MutPyFallback(
        tool_version=raw["tool_version"],
        status=raw["status"],
        failed_requirement=raw["failed_requirement"],
        evidence_path=raw["evidence_path"],
    )


def _qualification_environment(raw: object) -> CosmicRayQualificationEnvironment:
    if not isinstance(raw, Mapping) or set(raw) != _ENVIRONMENT_KEYS:
        raise CosmicRayQualificationError(
            "qualification environment has an unexpected structure"
        )
    if not isinstance(raw["runtime_versions"], Mapping) or not isinstance(
        raw["sysctls"], Mapping
    ):
        raise CosmicRayQualificationError("qualification environment maps are invalid")
    return CosmicRayQualificationEnvironment(
        environment_id=raw["environment_id"],
        image_digest=raw["image_digest"],
        runtime_versions=dict(raw["runtime_versions"]),
        sysctls=dict(raw["sysctls"]),
    )


def _qualification_checks(raw: object) -> tuple[CosmicRayQualificationCheck, ...]:
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)):
        raise CosmicRayQualificationError(
            "Cosmic Ray qualification checks must be an array"
        )
    checks: list[CosmicRayQualificationCheck] = []
    for item in raw:
        if not isinstance(item, Mapping) or set(item) != _CHECK_KEYS:
            raise CosmicRayQualificationError(
                "Cosmic Ray qualification check has an unexpected structure"
            )
        command = item["command"]
        if not isinstance(command, Sequence) or isinstance(command, (str, bytes)):
            raise CosmicRayQualificationError(
                "Cosmic Ray qualification command must be an array"
            )
        checks.append(
            CosmicRayQualificationCheck(
                requirement=item["requirement"],
                command=tuple(command),
                tool_version=item["tool_version"],
                result=item["result"],
                evidence_path=item["evidence_path"],
                message=item["message"],
            )
        )
    return tuple(checks)


def _read_json(path: Path) -> object:
    if not path.is_file() or path.is_symlink():
        raise CosmicRayQualificationError(
            f"Cosmic Ray qualification is not a regular file: {path}"
        )
    try:
        return json.loads(
            path.read_text(encoding="utf-8"),
            object_pairs_hook=_unique_json_object,
        )
    except (OSError, json.JSONDecodeError) as error:
        raise CosmicRayQualificationError(
            f"Cosmic Ray qualification is invalid: {path}"
        ) from error


def _unique_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise CosmicRayQualificationError(
                f"duplicate object key in Cosmic Ray qualification: {key}"
            )
        result[key] = value
    return result


def _require_git_sha(value: object, label: str) -> None:
    if not isinstance(value, str) or len(value) != 40 or any(
        character not in "0123456789abcdef" for character in value
    ):
        raise CosmicRayQualificationError(f"{label} must be a full lowercase SHA")


def _is_image_digest(value: object) -> bool:
    return (
        isinstance(value, str)
        and value.startswith("sha256:")
        and len(value) == 71
        and all(character in "0123456789abcdef" for character in value[7:])
    )


def _is_utc_timestamp(value: object) -> bool:
    if not isinstance(value, str) or not value.endswith("Z"):
        return False
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        return False
    return (
        parsed.utcoffset() is not None
        and parsed.utcoffset().total_seconds() == 0
    )
