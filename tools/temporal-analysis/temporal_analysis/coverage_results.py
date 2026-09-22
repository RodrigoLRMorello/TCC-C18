"""Coverage results shared by the coverage adapters (plan, Section 6.2; proposal, Section 5.1).

An adapter turns its native report into the lines of each source file; this module reconciles
those lines with the inventory of the baseline and writes the rows of coverage-results. It also
holds the vocabulary the coordinator uses to reach any coverage tool: the unit under study, the
evidence of one attempt and the operations of Section 6.1, as plain functions.
"""

from __future__ import annotations

import xml.etree.ElementTree as ElementTree
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

from temporal_analysis.csv_documents import divide
from temporal_analysis.temporal_scopes import Roots, TemporalScopes

# Proposal, Section 7.2: what the derived view and the restricted run must agree on.
CROSS_CHECK_FIELDS = (
    "eligible_lines",
    "covered_lines",
    "missed_lines",
    "line_coverage",
    "eligible_branches",
    "covered_branches",
    "branch_coverage",
)


class CoverageError(Exception):
    """A coverage run that cannot be normalized; the code names the broken rule."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


@dataclass(frozen=True)
class FileLines:
    """The lines of one source file as a native report sees them."""

    eligible: frozenset[int]
    covered: frozenset[int]
    missed_branches: int | None = None
    covered_branches: int | None = None


@dataclass(frozen=True)
class FileCoverage:
    """Coverage of one file of the window, before the fields of the condition are added."""

    source_path: str
    report_status: str
    eligible_lines: int
    covered_lines: int
    eligible_branches: int | None = None
    covered_branches: int | None = None

    @property
    def missed_lines(self) -> int:
        return self.eligible_lines - self.covered_lines

    @property
    def line_coverage(self) -> Decimal | None:
        if self.eligible_lines == 0:
            return None
        return divide(self.covered_lines, self.eligible_lines)

    @property
    def branch_coverage(self) -> Decimal | None:
        if not self.eligible_branches or self.covered_branches is None:
            return None
        return divide(self.covered_branches, self.eligible_branches)


@dataclass(frozen=True)
class ConditionContext:
    """The fields of coverage-results that come from the condition and its attempt."""

    condition_id: str
    attempt_number: int
    unit_id: str
    language: str
    tool: str
    tool_version: str
    anchor_sha: str
    window: str


@dataclass(frozen=True)
class SuiteSummary:
    """Totals of the test suite of one run, as its JUnit XML reports state them."""

    tests: int
    failures: int
    errors: int
    skipped: int


@dataclass(frozen=True)
class NativeEvidence:
    """The declared outputs of one attempt, already parsed by the adapter of its tool."""

    report: Any
    entities: frozenset[str]
    suite: SuiteSummary


@dataclass(frozen=True)
class Baseline:
    """What the baseline of a unit produces: its inventory and the map of native entities."""

    inventory: Mapping[str, Any]
    entity_map: Any


@dataclass(frozen=True)
class CoverageUnit:
    """The unit a coverage run is about: identity, frozen scopes and the files of the anchor."""

    unit_id: str
    language: str
    anchor_sha: str
    roots: Roots
    known_paths: frozenset[str]
    scopes: TemporalScopes
    candidate_rank: int = 1
    qualification_subject: str = "general"

    @property
    def role(self) -> str:
        """The role is the second part of the unit id: general or benchmark-defect."""
        return self.unit_id.split("-", 1)[1]

    def qualification_key(self, stage: str) -> dict[str, Any]:
        """Key of one qualification proof of this unit (plan, Sections 4.1 and 4.3)."""
        return {
            "language": self.language,
            "candidate_rank": self.candidate_rank,
            "qualification_subject": self.qualification_subject,
            "stage": stage,
        }


@dataclass(frozen=True)
class CoverageAdapter:
    """The operations of one coverage tool, as plain functions (plan, Section 6.1).

    Each tool module builds one instance, so the coordinator never imports a tool: it reads the
    declared outputs of an attempt, qualifies a baseline, maps a window, checks the registered
    filter and normalizes a run through these fields.
    """

    tool: str
    native_report: str
    read_evidence: Callable[[Path, Sequence[str]], NativeEvidence]
    qualify: Callable[..., Baseline]
    # The scope the baseline needs in the filter slot, or None when it measures everything by
    # itself; coverage.py has to be told the roots, or it never analyses an unimported file.
    baseline_scope: Callable[[CoverageUnit], str | None]
    probe_target: Callable[[TemporalScopes, Mapping[str, Any]], str]
    map_window: Callable[[Any, Collection[str]], Any]
    check_filter: Callable[[bytes, Any], None]
    mapping_rows: Callable[[ConditionContext, Any, str], list[dict[str, Any]]]
    normalize: Callable[[NativeEvidence, Any, Mapping[str, Any], CoverageUnit], list[FileCoverage]]


def reconcile(
    window_paths: Collection[str],
    inventory: Mapping[str, Any],
    observed: Mapping[str, FileLines],
    *,
    omits_unexecuted: bool,
) -> list[FileCoverage]:
    """Outer join of the native lines with the inventory of the baseline (plan, Section 6.2).

    The caller has already validated the completion of the run, the filter, the mapping and the
    structure of the report. `omits_unexecuted` states whether the pinned version of the tool
    leaves a never executed file out of its report; only then may an absent file count as zero.
    """
    eligible_by_path = {
        file["source_path"]: frozenset(file["eligible_line_numbers"]) for file in inventory["files"]
    }
    outside = sorted(set(observed) - set(window_paths))
    if outside:
        raise CoverageError(
            "unexpected-entity", f"the report has files outside the window: {outside[:3]}"
        )
    results = []
    for path in sorted(window_paths):
        if path not in eligible_by_path:
            raise CoverageError("missing-inventory", f"{path} is not in the baseline inventory")
        eligible = eligible_by_path[path]
        lines = observed.get(path)
        if lines is None:
            results.append(_absent(path, eligible, omits_unexecuted))
            continue
        if lines.eligible != eligible:
            reason = (
                f"{path} has {len(lines.eligible)} executable lines in the report and "
                f"{len(eligible)} in the inventory"
            )
            raise CoverageError("denominator-mismatch", reason)
        if not lines.covered <= lines.eligible:
            raise CoverageError("inconsistent-lines", f"{path} covers lines it cannot execute")
        branches = _branches(lines)
        results.append(
            FileCoverage(
                source_path=path,
                report_status="reported" if eligible else "not-applicable",
                eligible_lines=len(eligible),
                covered_lines=len(lines.covered),
                eligible_branches=branches[0],
                covered_branches=branches[1],
            )
        )
    return results


def coverage_rows(
    context: ConditionContext, results: Sequence[FileCoverage], raw_artifact_path: str
) -> list[dict[str, Any]]:
    """Rows of the coverage-results contract (plan, Section 7.6)."""
    rows = []
    for result in results:
        has_branches = result.eligible_branches is not None
        rows.append(
            {
                "condition_id": context.condition_id,
                "attempt_number": context.attempt_number,
                "unit_id": context.unit_id,
                "language": context.language,
                "tool": context.tool,
                "tool_version": context.tool_version,
                "anchor_sha": context.anchor_sha,
                "window": context.window,
                "source_path": result.source_path,
                "report_status": result.report_status,
                "eligible_lines": result.eligible_lines,
                "covered_lines": result.covered_lines,
                "missed_lines": result.missed_lines,
                "line_coverage": result.line_coverage,
                "eligible_branches": result.eligible_branches,
                "covered_branches": result.covered_branches,
                "missed_branches": (
                    result.eligible_branches - result.covered_branches if has_branches else None
                ),
                "branch_coverage": result.branch_coverage,
                "validation_status": "valid",
                "raw_artifact_path": raw_artifact_path,
            }
        )
    return rows


def derive_from_full(
    results: Sequence[FileCoverage], window_paths: Collection[str]
) -> list[FileCoverage]:
    """The restricted view of the official `full` result, used only in the cross-check.

    Plan, Section 6.1: this never creates an attempt and never replaces a real restricted run.
    """
    found = {result.source_path: result for result in results}
    missing = sorted(set(window_paths) - set(found))
    if missing:
        reason = f"the full result does not cover the whole window: {missing[:3]}"
        raise CoverageError("missing-file", reason)
    return [found[path] for path in sorted(window_paths)]


def cross_check(
    derived: Sequence[FileCoverage], observed: Sequence[FileCoverage]
) -> list[str]:
    """Differences between the derived view of `full` and the real restricted run.

    Proposal, Section 7.2: the file set, the counters of each file and the recomputed
    percentages must be equal; any difference invalidates the condition. `report_status` is
    not compared, because a tool that omits a never executed file states the same counters
    under another status.
    """
    derived_by_path = {result.source_path: result for result in derived}
    observed_by_path = {result.source_path: result for result in observed}
    differences = [
        f"{path} is only in the derived view" for path in sorted(set(derived_by_path)
                                                                 - set(observed_by_path))
    ]
    differences += [
        f"{path} is only in the restricted run" for path in sorted(set(observed_by_path)
                                                                   - set(derived_by_path))
    ]
    for path in sorted(set(derived_by_path) & set(observed_by_path)):
        for name in CROSS_CHECK_FIELDS:
            expected = getattr(derived_by_path[path], name)
            found = getattr(observed_by_path[path], name)
            if expected != found:
                differences.append(f"{path}: {name} is {found} and the full result gives "
                                   f"{expected}")
    return differences


def suite_summary(reports: Iterable[bytes]) -> SuiteSummary:
    """Totals of the JUnit XML reports of one run.

    A runner writes either one <testsuite> or a <testsuites> element with one per engine; both
    are read, and anything else is refused instead of counted as zero.
    """
    totals = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    for data in reports:
        try:
            root = ElementTree.fromstring(data)
        except ElementTree.ParseError as error:
            raise CoverageError("malformed-report", f"invalid test report: {error}") from error
        if root.tag == "testsuites":
            suites = root.findall("testsuite")
            if not suites:
                raise CoverageError("malformed-report", "<testsuites> has no <testsuite>")
        elif root.tag == "testsuite":
            suites = [root]
        else:
            raise CoverageError("malformed-report", f"unexpected test report <{root.tag}>")
        for suite in suites:
            for name in totals:
                totals[name] += _count(suite, name)
    return SuiteSummary(**totals)


def probe_target(scopes: TemporalScopes, inventory: Mapping[str, Any]) -> str:
    """The smallest covered file of the three-month window (plan, Section 6.5).

    The baseline proves the file is reachable by the suite, and the smallest one keeps the
    restricted proof cheap; the tie is broken by the path, so the choice is deterministic.
    """
    covered = {
        file["source_path"] for file in inventory["files"] if file["covered_line_numbers"]
    }
    candidates = [file for path, file in scopes.windows["3"].items() if path in covered]
    if not candidates:
        raise CoverageError("no-probe-target", "no file of the 3-month window is covered")
    return min(candidates, key=lambda file: (file.loc, file.path)).path


def check_suite_passed(summary: SuiteSummary) -> None:
    """The whole original suite ran and passed (proposal, Section 3.3)."""
    if summary.tests == 0:
        raise CoverageError("suite-failed", "no test ran")
    if summary.failures or summary.errors:
        reason = f"{summary.failures} failures and {summary.errors} errors"
        raise CoverageError("suite-failed", reason)


def _count(suite: ElementTree.Element, name: str) -> int:
    text = suite.get(name, "0")
    if not text.isdigit():
        raise CoverageError("malformed-report", f"<testsuite> has {name}={text!r}")
    return int(text)


def _absent(path: str, eligible: frozenset[int], omits_unexecuted: bool) -> FileCoverage:
    if not eligible:
        return FileCoverage(path, "not-applicable", 0, 0)
    if not omits_unexecuted:
        reason = f"{path} has executable lines but is absent from the report"
        raise CoverageError("missing-file", reason)
    # Proposal, Section 5.1: a tool that omits never executed files lets the file count as zero.
    return FileCoverage(path, "validated-zero", len(eligible), 0)


def _branches(lines: FileLines) -> tuple[int | None, int | None]:
    if lines.missed_branches is None or lines.covered_branches is None:
        return None, None
    return lines.missed_branches + lines.covered_branches, lines.covered_branches
