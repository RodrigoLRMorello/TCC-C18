"""Explicit project inputs; validation never runs a project's commands."""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from mutation_analysis.evidence.paths import is_relative_posix_path
from mutation_analysis.configuration.profiles import MutationProfile, load_profile
from mutation_analysis.acceptance.policy import POLICY_ID


class ConfigValidationError(ValueError):
    """An input field fails the project configuration contract."""


_COMMON = {
    "project_id", "language", "repository_path", "anchor_sha", "production_roots",
    "excluded_paths", "dockerfile", "build_context", "container_user",
    "baseline_argv", "baseline_timeout_seconds", "mutation_timeout_seconds",
}
_JAVA = {"build_system", "build_argv", "class_output_paths", "pit_argv"}
_PYTHON = {"mutant_timeout_seconds"}
_RESEARCH_REFERENCES = {"screening_reference", "research_approval"}
_EXECUTION_OPTIONS = {"workers"}
_DECISION_OPTIONS = {"decision_policy", "screening_record"}


@dataclass(frozen=True)
class ProjectConfig:
    project_id: str
    language: str
    repository_path: Path
    anchor_sha: str
    production_roots: tuple[str, ...]
    excluded_paths: tuple[str, ...]
    dockerfile: Path
    build_context: Path
    container_user: str
    baseline_argv: tuple[str, ...]
    baseline_timeout_seconds: int
    mutation_timeout_seconds: int
    build_system: str | None = None
    build_argv: tuple[str, ...] | None = None
    class_output_paths: tuple[str, ...] | None = None
    pit_argv: tuple[str, ...] | None = None
    mutant_timeout_seconds: int | None = None
    screening_reference: Path | None = None
    research_approval: Path | None = None
    workers: int = 1
    decision_policy: str | None = None
    screening_record: str | None = None

    @property
    def mutation_argv(self) -> tuple[str, ...]:
        """Keep the supplied test selection; add only the runner's fail-fast flag."""
        argv = self.baseline_argv
        if self.language != "python":
            return argv
        if Path(argv[0]).stem in {"pytest", "py.test"} or argv[1:3] == ("-m", "pytest"):
            if "-x" in argv or "--exitfirst" in argv:
                return argv
            boundary = argv.index("--") if "--" in argv else len(argv)
            return (*argv[:boundary], "-x", *argv[boundary:])
        if argv[1:3] == ("-m", "unittest"):
            return argv if "-f" in argv or "--failfast" in argv else (*argv, "-f")
        return argv

    @property
    def profile(self) -> MutationProfile:
        return load_profile(self.language)

    @classmethod
    def from_mapping(cls, data: Mapping[str, object], *, base_path: Path) -> ProjectConfig:
        language = _text(data, "language")
        if language not in {"java", "python"}:
            raise ConfigValidationError("language: expected java or python")
        required = _COMMON | (_JAVA if language == "java" else _PYTHON)
        extra = set(data) - required - _RESEARCH_REFERENCES - _EXECUTION_OPTIONS - _DECISION_OPTIONS
        missing = required - set(data)
        if missing:
            raise ConfigValidationError(f"{sorted(missing)[0]}: required field is missing")
        if extra:
            raise ConfigValidationError(
                f"{sorted(extra)[0]}: unknown field; overrides are not allowed"
            )
        decision_policy = data.get("decision_policy")
        screening_record = data.get("screening_record")
        if decision_policy is not None:
            if decision_policy != POLICY_ID:
                raise ConfigValidationError(f"decision_policy: expected {POLICY_ID}")
            if data.get("research_approval") is not None:
                raise ConfigValidationError("decision_policy and research_approval are mutually exclusive")
            screening_record = _text(data, "screening_record")
            if any(character in screening_record for character in "\r\n"):
                raise ConfigValidationError("screening_record: expected one repository URL")
            if data.get("screening_reference") is None:
                raise ConfigValidationError("screening_reference is required for automatic decisions")
        elif screening_record is not None:
            raise ConfigValidationError("screening_record requires decision_policy")
        project_id = _text(data, "project_id")
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", project_id) or not (
            is_relative_posix_path(project_id)
        ):
            raise ConfigValidationError("project_id: expected a safe kebab-case identifier")
        repository = _local_path(data, "repository_path", base_path, directory=True)
        sha = _text(data, "anchor_sha")
        if not re.fullmatch(r"[0-9a-fA-F]{40}", sha):
            raise ConfigValidationError("anchor_sha: expected a complete 40-digit commit SHA")
        _require_commit(repository, sha)
        workers = data.get("workers", 1)
        if type(workers) is not int or workers <= 0:
            raise ConfigValidationError("workers: expected a positive integer")
        build_system = None
        build_argv = None
        class_output_paths = None
        pit_argv = None
        mutant_timeout_seconds = None
        if language == "java":
            build_system = _text(data, "build_system")
            if build_system not in {"maven", "gradle"}:
                raise ConfigValidationError("build_system: expected maven or gradle")
            pit_argv = _argv(data, "pit_argv")
            flag = "--settings" if build_system == "maven" else "--init-script"
            if sum(argument.count("{filter}") for argument in pit_argv) != 1:
                raise ConfigValidationError("pit_argv: requires exactly one {filter} marker")
            if "{filter}" not in pit_argv or pit_argv.index("{filter}") == 0 or (
                pit_argv[pit_argv.index("{filter}") - 1] != flag
            ):
                raise ConfigValidationError(f"pit_argv: {{filter}} must follow {flag}")
            build_argv = _argv(data, "build_argv")
            class_output_paths = _paths(data, "class_output_paths", nonempty=True)
        else:
            mutant_timeout_seconds = _timeout(data, "mutant_timeout_seconds")
        config = cls(
            project_id=project_id,
            language=language,
            repository_path=repository,
            anchor_sha=sha.lower(),
            production_roots=_paths(data, "production_roots", nonempty=True, allow_root=True),
            excluded_paths=_paths(data, "excluded_paths"),
            dockerfile=_local_path(data, "dockerfile", base_path, directory=False),
            build_context=_local_path(data, "build_context", base_path, directory=True),
            container_user=_text(data, "container_user"),
            baseline_argv=_argv(data, "baseline_argv"),
            baseline_timeout_seconds=_timeout(data, "baseline_timeout_seconds"),
            mutation_timeout_seconds=_timeout(data, "mutation_timeout_seconds"),
            build_system=build_system,
            build_argv=build_argv,
            class_output_paths=class_output_paths,
            pit_argv=pit_argv,
            mutant_timeout_seconds=mutant_timeout_seconds,
            screening_reference=_reference_path(data, "screening_reference", base_path),
            research_approval=_reference_path(data, "research_approval", base_path),
            workers=workers,
            decision_policy=decision_policy,
            screening_record=screening_record,
        )
        load_profile(language)
        return config


def _text(data: Mapping[str, object], field_name: str) -> str:
    value = data.get(field_name)
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
        raise ConfigValidationError(f"{field_name}: expected a nonempty string without NUL")
    return value


def _argv(data: Mapping[str, object], field_name: str) -> tuple[str, ...]:
    value = data[field_name]
    if not isinstance(value, list) or not value:
        raise ConfigValidationError(f"{field_name}: expected a nonempty argument list")
    for argument in value:
        _text({field_name: argument}, field_name)
    return tuple(value)


def _paths(
    data: Mapping[str, object], field_name: str, *, nonempty: bool = False,
    allow_root: bool = False,
) -> tuple[str, ...]:
    value = data[field_name]
    if not isinstance(value, list) or (nonempty and not value):
        requirement = "a nonempty" if nonempty else "a"
        raise ConfigValidationError(f"{field_name}: expected {requirement} path list")
    if not all(is_relative_posix_path(path, allow_root=allow_root) for path in value):
        raise ConfigValidationError(
            f"{field_name}: expected safe relative POSIX paths without globs"
        )
    return tuple(value)


def _timeout(data: Mapping[str, object], field_name: str) -> int:
    value = data[field_name]
    if type(value) is not int or value <= 0:
        raise ConfigValidationError(f"{field_name}: expected a positive integer in seconds")
    return value


def _local_path(
    data: Mapping[str, object], field_name: str, base_path: Path, *, directory: bool,
) -> Path:
    value = Path(_text(data, field_name))
    path = (base_path / value).resolve()
    if not (path.is_dir() if directory else path.is_file()):
        kind = "directory" if directory else "file"
        raise ConfigValidationError(f"{field_name}: expected an existing local {kind}: {path}")
    return path


def _reference_path(data: Mapping[str, object], field_name: str, base_path: Path) -> Path | None:
    """Resolve optional research evidence; it may be supplied after native checks."""
    if data.get(field_name) is None:
        return None
    path = (base_path / _text(data, field_name)).resolve()
    if path.exists() and not path.is_file():
        raise ConfigValidationError(f"{field_name}: expected a local file reference: {path}")
    return path


def _require_commit(repository: Path, sha: str) -> None:
    try:
        result = subprocess.run(
            ["git", "-C", str(repository), "cat-file", "-t", sha],
            capture_output=True, text=True, encoding="utf-8", timeout=30, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ConfigValidationError(
            f"anchor_sha: unable to inspect local Git object: {error}"
        ) from error
    if result.returncode != 0 or result.stdout.strip() != "commit":
        raise ConfigValidationError("anchor_sha: object must exist as a commit in repository_path")


def unique_config_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ConfigValidationError(f"{key}: duplicate JSON key")
        result[key] = value
    return result


def load_config(path: Path) -> ProjectConfig:
    """Read one UTF-8 object; local relative inputs resolve beside the JSON."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_config_object)
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ConfigValidationError(f"config: cannot read UTF-8 JSON: {error}") from error
    if not isinstance(data, dict):
        raise ConfigValidationError("config: expected one project JSON object")
    return ProjectConfig.from_mapping(data, base_path=path.resolve().parent)
