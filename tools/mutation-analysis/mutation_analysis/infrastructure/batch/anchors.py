"""Select and preserve default-branch anchors without downloading source trees."""

from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import re
import subprocess
import tempfile

from mutation_analysis.evidence.artifacts import write_immutable_bytes
from mutation_analysis.infrastructure.batch.common import BatchError, https_repository
from mutation_analysis.reproducibility.manifest import identifier, json_bytes, read_json


_SHA = re.compile(r"[0-9a-f]{40}")


def utc_timestamp(value: str) -> datetime:
    """Require a complete timezone-aware instant, normalized to UTC."""
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if "T" not in value or result.utcoffset() is None:
            raise ValueError
        return result.astimezone(timezone.utc)
    except (AttributeError, TypeError, ValueError) as error:
        raise BatchError("anchor timestamps require an ISO datetime with timezone") from error


def first_commit_before(history: str, cutoff: datetime) -> tuple[str, str] | None:
    """Choose the first eligible first-parent entry, not the greatest timestamp."""
    for line in history.splitlines():
        fields = line.split("\t")
        if len(fields) != 2 or not _SHA.fullmatch(fields[0]):
            raise BatchError("invalid Git anchor history")
        instant = utc_timestamp(fields[1])
        if instant <= cutoff:
            return fields[0], instant.isoformat()
    return None


def _git(repository: Path, *arguments: str) -> str:
    environment = {key: value for key, value in os.environ.items() if not key.upper().startswith("GIT_")}
    environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                       GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1", LANG="C", LC_ALL="C")
    argv = ["git", "--no-replace-objects", "-c", "protocol.version=2", "-c", "gc.auto=0",
            "-c", "maintenance.auto=false", "-C", str(repository), *arguments]
    try:
        result = subprocess.run(argv, capture_output=True, timeout=180, env=environment, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise BatchError("Git anchor lookup unavailable or timed out") from error
    if result.returncode:
        raise BatchError(f"Git anchor lookup failed during {arguments[0]}; no anchor selected")
    if b"filtering not recognized" in result.stderr:
        raise BatchError("remote does not support metadata-only Git filtering")
    return result.stdout.decode("utf-8")


def resolve_anchor(repository_url: str, cutoff: datetime) -> dict[str, str]:
    """Pin remote HEAD and deepen commit-only history until the cutoff is reached."""
    https_repository(repository_url)
    with tempfile.TemporaryDirectory(prefix="mutation-anchor-") as temporary:
        repository = Path(temporary)
        _git(repository, "init", "--bare", ".")
        lines = _git(repository, "ls-remote", "--symref", "--", repository_url, "HEAD").splitlines()
        branch = next((line[5:].split("\t")[0] for line in lines if line.startswith("ref: ")), "")
        head = next((line.split("\t")[0] for line in lines if line.endswith("\tHEAD")
                     and not line.startswith("ref: ")), "")
        if not branch.startswith("refs/heads/") or not _SHA.fullmatch(head):
            raise BatchError("remote HEAD must identify a default branch and a full commit SHA")
        _git(repository, "fetch", "--no-tags", "--filter=tree:0", "--depth=1", "--", repository_url, head)
        while True:
            history = _git(repository, "log", "--first-parent", "--format=%H%x09%cI", head, "--")
            selected = first_commit_before(history, cutoff)
            if selected is not None:
                return {"repository_url": repository_url, "branch": branch,
                        "observed_head_sha": head, "anchor_sha": selected[0],
                        "anchor_committer_date_utc": selected[1]}
            if _git(repository, "rev-parse", "--is-shallow-repository").strip() == "false":
                raise BatchError("default branch has no commit at or before the cutoff")
            _git(repository, "fetch", "--no-tags", "--filter=tree:0", "--deepen=64", "--", repository_url, head)


def read_selection(path: Path) -> dict:
    """Validate the small scientific selection record without contacting a remote."""
    data = read_json(path)
    if (set(data) != {"schema_version", "cutoff_utc", "selected_at_utc", "repositories"}
            or type(data["schema_version"]) is not int or data["schema_version"] != 1):
        raise BatchError("invalid anchor selection document")
    cutoff = utc_timestamp(data["cutoff_utc"])
    if cutoff > utc_timestamp(data["selected_at_utc"]):
        raise BatchError("anchor cutoff must not be later than selection time")
    if not isinstance(data["repositories"], list) or not data["repositories"]:
        raise BatchError("anchor selection requires repositories")
    seen = set()
    fields = {"project_id", "repository_url", "branch", "observed_head_sha", "anchor_sha", "anchor_committer_date_utc"}
    for item in data["repositories"]:
        if (not isinstance(item, dict) or set(item) != fields
                or not isinstance(item["project_id"], str) or item["project_id"] in seen
                or not isinstance(item["repository_url"], str)
                or not isinstance(item["branch"], str) or not item["branch"].startswith("refs/heads/")
                or not item["branch"][len("refs/heads/"):]
                or any(character.isspace() or ord(character) < 32 for character in item["branch"])
                or any(not isinstance(item[key], str) or not _SHA.fullmatch(item[key])
                       for key in ("anchor_sha", "observed_head_sha"))):
            raise BatchError("invalid or duplicate anchor repository record")
        identifier(item["project_id"])
        if utc_timestamp(item["anchor_committer_date_utc"]) > cutoff:
            raise BatchError("selected commit is newer than the common cutoff")
        seen.add(item["project_id"])
    return data


def select_anchors(spec: dict, destination: Path, cutoff: str | None = None) -> dict:
    """Resolve once for the campaign; an existing record is never refreshed."""
    expected = {(task["project_id"], task["repository_url"]) for task in spec["tasks"]}
    if destination.exists():
        data = read_selection(destination)
        if ({(item["project_id"], item["repository_url"]) for item in data["repositories"]} != expected
                or (cutoff is not None and utc_timestamp(cutoff) != utc_timestamp(data["cutoff_utc"]))):
            raise BatchError("anchor selection already exists with different repositories or cutoff; use a new destination")
        return data
    now = datetime.now(timezone.utc)
    instant = utc_timestamp(cutoff) if cutoff is not None else now
    if instant > now:
        raise BatchError("anchor cutoff cannot be in the future")
    repositories = [{"project_id": task["project_id"], **resolve_anchor(task["repository_url"], instant)}
                    for task in spec["tasks"]]
    data = {"schema_version": 1, "cutoff_utc": instant.isoformat(),
            "selected_at_utc": now.isoformat(), "repositories": repositories}
    write_immutable_bytes(destination.parent, destination.name, json_bytes(data))
    return read_selection(destination)
