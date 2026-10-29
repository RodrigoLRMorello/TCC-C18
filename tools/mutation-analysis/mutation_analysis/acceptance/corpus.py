"""acceptance: corpus."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Mapping, Sequence
from mutation_analysis.evidence.artifacts import write_json_once
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.execution.contracts import FLOW_CONTRACT
from mutation_analysis.acceptance.candidate import _SCREENING_BLOCKER, _candidate
from mutation_analysis.acceptance.models import CorpusBlockedError
from mutation_analysis.acceptance.policy import POLICY_ID


def load_project_list(path: Path) -> tuple[Path, ...]:
    """Read only a JSON list of paths; resolve relative entries beside the list."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise CorpusBlockedError(f"configs: cannot read UTF-8 project list: {error}") from error
    if not isinstance(data, list) or not data:
        raise CorpusBlockedError("configs: responsible-supplied project paths are required")
    result = []
    for index, value in enumerate(data):
        if not isinstance(value, str) or not value.strip() or any(ord(char) < 32 for char in value):
            raise CorpusBlockedError(f"configs[{index}]: expected a nonempty local config path")
        candidate = (path.resolve().parent / value).resolve()
        if candidate in result:
            raise CorpusBlockedError(f"configs[{index}]: duplicate config path: {candidate}")
        result.append(candidate)
    return tuple(result)


def corpus_document(
    configs_path: Path, candidates: Sequence[Mapping[str, object]], *,
    list_blocker: str | None = None,
) -> dict[str, object]:
    """Keep input order and report the Java/Python prerequisites independently."""
    languages = {}
    for language in ("java", "python"):
        matching = [item for item in candidates if item.get("language") == language]
        accepted = [item["project_id"] for item in matching if item.get("decision") == "accepted"]
        collectable = [item["project_id"] for item in matching
                       if item.get("decision") in {"accepted", "ready-for-collection"}]
        languages[language] = {
            "state": "ready" if collectable else "blocked",
            "accepted_project_ids": accepted,
            "collection_ready_project_ids": collectable,
            "blockers": [] if collectable else ([list_blocker] if list_blocker else [
                {"config_path": item["config_path"], "reasons": item["reasons"]}
                for item in matching
            ] or [f"No responsible-supplied {language} candidate."]),
        }
    coverage_complete = all(item["state"] == "ready" for item in languages.values())
    automatic_batch = any(item.get("decision_policy") == POLICY_ID for item in candidates)
    ready = (any(item["collection_ready_project_ids"] for item in languages.values())
             if automatic_batch else coverage_complete)
    return {
        "configs_path": str(configs_path.resolve()),
        "state": "ready" if ready else "blocked",
        "official_batch_ready": ready,
        **({"language_coverage_complete": coverage_complete} if automatic_batch else {}),
        "list_blocker": list_blocker,
        "candidates": [dict(item) for item in candidates],
        "languages": languages,
        "limitations": [
            "Screening counts do not prove a clean original suite.",
            ("Automatic decisions preserve individual screening and native evidence."
             if automatic_batch else _SCREENING_BLOCKER),
            "Native fixtures and local tests do not qualify research profiles or candidates.",
            "Corpus consolidation does not execute tools or authorize official collection.",
        ],
    }


def consolidate_corpus(configs_path: Path, output: Path) -> Path:
    """Publish one immutable decision, including missing-list and language blockers."""
    destination = contained_path(output, "corpus/mutation-corpus.json")
    if destination.exists():
        raise CorpusBlockedError(f"corpus evidence already exists; use a fresh output: {destination}")
    candidates = []
    list_blocker = None
    try:
        paths = load_project_list(configs_path)
    except CorpusBlockedError as error:
        paths, list_blocker = (), str(error)
    identifiers = {}
    for path in paths:
        candidate = _candidate(path, output)
        identifier = candidate["project_id"]
        if identifier is not None:
            if identifier in identifiers:
                reason = f"Duplicate project_id shares one evidence directory: {identifier}"
                candidate["reasons"].append(reason)
                identifiers[identifier]["reasons"].append(reason)
                candidate["decision"] = "blocked"
                identifiers[identifier]["decision"] = "blocked"
            else:
                identifiers[identifier] = candidate
        candidates.append(candidate)
    document = corpus_document(configs_path, candidates, list_blocker=list_blocker)
    readiness = any(item.get("qualification", {}).get("flow_contract") == FLOW_CONTRACT
                    and not item["qualification"].get("collection_started") for item in candidates)
    relative = "corpus/collection-readiness.json" if readiness else "corpus/mutation-corpus.json"
    path = write_json_once(output, relative, {**document, "phase": "collection-readiness" if readiness else "acceptance"})
    if not document["official_batch_ready"]:
        raise CorpusBlockedError(f"corpus blocked; Java/Python prerequisites and decisions preserved: {path}")
    return path
