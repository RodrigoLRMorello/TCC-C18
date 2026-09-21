"""Coverage results shared by the coverage adapters (plan, Section 6.2; proposal, Section 5.1).

An adapter turns its native report into the lines of each source file; this module reconciles
those lines with the inventory of the baseline and writes the rows of coverage-results.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from temporal_analysis.csv_documents import divide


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
