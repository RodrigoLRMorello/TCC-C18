"""Run tornado's official test runner and also write a JUnit XML with its totals.

    python tornado_junit.py <junit-xml-path> [runtests arguments...]

The suite, its warning filters, its log counting and its exit code are the ones of
tornado.test.runtests.main(): the only change is that the runner it builds also writes the
totals of the result to the given path, which is what the coverage adapter reads.
"""
from __future__ import annotations

import sys
from xml.etree import ElementTree

import tornado.test.runtests as runtests

junit_path = sys.argv.pop(1)
official_factory = runtests.test_runner_factory


def factory_writing_junit(stderr):
    official_runner = official_factory(stderr)

    class RunnerWritingJunit(official_runner):
        def run(self, test):
            result = super().run(test)
            suite = ElementTree.Element(
                "testsuite",
                name="tornado.test.runtests",
                tests=str(result.testsRun),
                failures=str(len(result.failures) + len(result.unexpectedSuccesses)),
                errors=str(len(result.errors)),
                skipped=str(len(result.skipped) + len(result.expectedFailures)),
            )
            ElementTree.ElementTree(suite).write(junit_path, encoding="utf-8", xml_declaration=True)
            return result

    return RunnerWritingJunit


runtests.test_runner_factory = factory_writing_junit
# With no test names, tornado.testing.main() loads "all" from __main__, which is runtests itself
# under "python -m tornado.test.runtests"; here __main__ is this script, so it exposes the same.
all = runtests.all  # noqa: A001
runtests.main()
