"""Module 2: the spectrum, built from the plan B collection.

Inputs:
    coverage.json   `coverage json --show-contexts`, after `pytest --cov-context=test`
    outcomes.json   pytest-json-report

Output: which passing and which failing test cases executed each statement.

Rules (docs/sfl-experiment-rules-python-pt-br.md):
    P7  one context per test case; the phases of a test case (setup, run, teardown)
        are merged; the empty context (code run outside any test, e.g. at import) is
        ignored; continuation lines are folded into their statement.
    P8  the unit is the statement, identified by its first line.
    P10 only production code is ranked: test folders inside the measured package
        (tornado/test/) stay out.
"""

import json
from bisect import bisect_right
from dataclasses import dataclass

PHASES = {"setup", "run", "teardown"}
TEST_DIRS = {"test", "tests"}
COUNTED_OUTCOMES = {"passed", "failed"}
# Neither a pass nor a failure: these test cases stay out of the spectrum.
IGNORED_OUTCOMES = {"skipped", "xfailed", "xpassed"}


class SpectrumError(Exception):
    """Collected data that cannot be trusted: stop instead of ranking wrong data."""


@dataclass(frozen=True)
class Spectrum:
    failed: frozenset      # ids of the failing test cases
    passed: frozenset      # ids of the passing test cases
    executions: dict       # (path, statement line) -> frozenset of test case ids
    statements: dict       # path -> sorted tuple of the first lines of its statements


def is_production(path):
    """Rule P10: the path has no test folder ('tornado/test/web_test.py' does)."""
    return not TEST_DIRS.intersection(path.replace("\\", "/").split("/")[:-1])


def test_id(context):
    """'test/x.py::T::t[a|b]|run' -> 'test/x.py::T::t[a|b]'.

    The phase is always the text after the last "|"; parameters may contain "|" too.
    """
    head, separator, phase = context.rpartition("|")
    if not separator or phase not in PHASES:
        raise SpectrumError(f"unexpected context label: {context!r}")
    return head


def statement_of(line, statements):
    """First line of the statement that contains `line` (rule P8), or None.

    `statements` is the sorted list of statement first lines of a file. A line that
    is not itself a statement belongs to the closest statement that starts before it.
    """
    index = bisect_right(statements, line) - 1
    return statements[index] if index >= 0 else None


def outcome_of(test):
    """pytest-json-report says 'error' when the teardown fails too; a test whose call
    failed is still a failing test (scrapy-24)."""
    if test["outcome"] == "error" and test.get("call", {}).get("outcome") == "failed":
        return "failed"
    return test["outcome"]


def load_outcomes(path):
    """(failed ids, passed ids, every test case id in the report)."""
    with open(path, encoding="utf-8") as handle:
        report = json.load(handle)

    failed, passed, known = set(), set(), set()
    for test in report["tests"]:
        nodeid, outcome = test["nodeid"], outcome_of(test)
        known.add(nodeid)
        if outcome == "failed":
            failed.add(nodeid)
        elif outcome == "passed":
            passed.add(nodeid)
        elif outcome == "error":
            raise SpectrumError(f"{nodeid}: outcome 'error'; the suite is not clean (rule P6)")
        elif outcome not in IGNORED_OUTCOMES:
            raise SpectrumError(f"{nodeid}: unknown outcome {outcome!r}")
    if not failed:
        raise SpectrumError("no failing test case: nothing to localize")
    return failed, passed, known


def load_spectrum(coverage_path, outcomes_path):
    failed, passed, known = load_outcomes(outcomes_path)
    counted = failed | passed

    with open(coverage_path, encoding="utf-8") as handle:
        coverage = json.load(handle)
    if not coverage.get("meta", {}).get("show_contexts"):
        raise SpectrumError("coverage.json has no contexts: export it with --show-contexts")

    executions, statements = {}, {}
    for path, data in coverage["files"].items():
        if not is_production(path):
            continue
        file_statements = sorted(set(data["executed_lines"]) | set(data["missing_lines"]))
        statements[path] = tuple(file_statements)

        for line_text, labels in data["contexts"].items():
            tests = {test_id(label) for label in labels if label}  # "" = outside tests
            unknown = tests - known
            if unknown:
                raise SpectrumError(f"{path}:{line_text}: tests missing from the report: "
                                    f"{sorted(unknown)[:3]}")
            tests &= counted
            if not tests:
                continue
            statement = statement_of(int(line_text), file_statements)
            if statement is None:
                raise SpectrumError(f"{path}:{line_text}: line before the first statement")
            key = (path, statement)
            executions[key] = executions.get(key, frozenset()) | frozenset(tests)

    return Spectrum(frozenset(failed), frozenset(passed), executions, statements)


def with_excluded_as_passing(spectrum, coverage_path):
    """Sensitivity analysis of rule P6 (option C).

    `coverage_path` is the per-test coverage of the tests excluded from the run
    (p6-coverage.json, written by prepare-bug.py). Those tests failed only because of
    the environment; here they are counted as PASSING, with the lines they executed
    before failing. Comparing both rankings shows how much the exclusion matters.
    """
    with open(coverage_path, encoding="utf-8") as handle:
        coverage = json.load(handle)

    already = spectrum.failed | spectrum.passed
    extra, executions = set(), dict(spectrum.executions)
    for path, data in coverage["files"].items():
        if not is_production(path):
            continue
        file_statements = list(spectrum.statements.get(path) or
                               sorted(set(data["executed_lines"]) | set(data["missing_lines"])))
        for line_text, labels in data["contexts"].items():
            tests = {test_id(label) for label in labels if label} - already
            if not tests:
                continue
            statement = statement_of(int(line_text), file_statements)
            if statement is None:
                continue
            extra |= tests
            key = (path, statement)
            executions[key] = executions.get(key, frozenset()) | frozenset(tests)

    return Spectrum(spectrum.failed, spectrum.passed | frozenset(extra), executions,
                    spectrum.statements)
