"""The small Python fixture repository of the adapter tests (plan, Section 9).

Each production file exists to exercise one rule of the coverage.py adapter; the table in
docs/t10-coverage-py-pt-br.md says which. The history has the dates of the Java fixture, so the
two languages produce the same five windows and can be compared. The fixture is not a candidate
of the real queues.
"""

from __future__ import annotations

from pathlib import Path
from textwrap import dedent

from git_fixtures import FixtureCommit, build_repository
from temporal_analysis.temporal_scopes import Roots

ANCHOR_DATE = "2026-08-31T12:00:00Z"
ROOTS = Roots(
    production=("src/fixture",),
    tests=("tests",),
    excluded=("src/fixture/generated",),
)
MAIN = "src/fixture"
TEST = "tests"


def python(text: str) -> str:
    return dedent(text).lstrip("\n")


# Zero executable statements: the file is applicable to the track but has nothing to measure.
INIT = ""
# Imported by old.py, so its class and method statements run; the method body never does.
SHAPE = python('''
    """A structural type: the bodies of its methods never run."""

    from typing import Protocol


    class Shape(Protocol):
        def area(self) -> float:
            ...
    ''')
OLD = python('''
    """The oldest module of the fixture."""

    from fixture.shape import Shape


    def add(first: int, second: int) -> int:
        return first + second


    def area_of(shape: Shape) -> float:
        return shape.area()
    ''')
# Never imported by the suite: absent from a restricted report, reconciled with the inventory.
UNCOVERED = python('''
    """Never imported by the suite."""


    def never_called() -> str:
        return "unreachable by the tests"
    ''')
STUB = python('''
    """Generated code: the excluded root keeps it out of every window."""


    def zero() -> int:
        return 0
    ''')
HELPERS = python('''
    """Two helpers: one covered, one not."""


    def triple(value: int) -> int:
        return value * 3


    def quadruple(value: int) -> int:
        return value * 4
    ''')
# A partial branch and a frozen exclusion: the pragma line and its body leave the denominator.
PARTIAL = python('''
    """One branch taken, one not, and a block excluded by the frozen configuration."""


    def sign(value: int) -> str:
        if value > 0:
            return "positive"
        return "other"


    def unsupported() -> str:  # pragma: no cover
        raise NotImplementedError("the frozen configuration excludes this block")
    ''')
# One file, one native entity: JaCoCo needs two classes for the same source file.
OUTER = python('''
    """A nested class and a closure, which in Java would be three classes."""


    class Outer:
        class Inner:
            def value(self) -> int:
                return 2

        def inner_value(self) -> int:
            return Outer.Inner().value()

        def doubler(self):
            def double(value: int) -> int:
                return value * 2

            return double
    ''')
COUNTER = python('''
    """A counter with state, covered by its own test."""


    class Counter:
        def __init__(self) -> None:
            self._count = 0

        def increment(self) -> None:
            self._count += 1

        @property
        def value(self) -> int:
            return self._count
    ''')
# The smallest covered file of the three-month window: the target of the restricted probe.
RECENT = python('''
    """The newest module."""


    def twice(value: int) -> int:
        return value * 2
    ''')
# In the three-month window and never imported: zero validated against the inventory.
TINY = python('''
    """In the window, never imported."""


    def one() -> int:
        return 1
    ''')


def test_module(imports: str, body: str) -> str:
    return python(imports) + "\n\n\n" + python(body)


OLD_TEST = test_module(
    "from fixture.old import add",
    """
    def test_adds_two_numbers() -> None:
        assert add(1, 2) == 3
    """,
)
STUB_TEST = test_module(
    "from fixture.generated.stub import zero",
    """
    def test_generated_code_runs() -> None:
        assert zero() == 0
    """,
)
HELPERS_TEST = test_module(
    "from fixture.helpers import triple",
    """
    def test_triples() -> None:
        assert triple(2) == 6
    """,
)
PARTIAL_TEST = test_module(
    "from fixture.partial import sign",
    """
    def test_positive_branch_only() -> None:
        assert sign(1) == "positive"
    """,
)
OUTER_TEST = test_module(
    "from fixture.outer import Outer",
    """
    def test_nested_and_closure() -> None:
        assert Outer().inner_value() == 2
        assert Outer().doubler()(3) == 6
    """,
)
RECENT_TEST = test_module(
    "from fixture.recent import twice",
    """
    def test_twice() -> None:
        assert twice(2) == 4
    """,
)
COUNTER_TEST = test_module(
    "from fixture.counter import Counter",
    """
    def test_counts() -> None:
        counter = Counter()
        counter.increment()
        assert counter.value == 1
    """,
)

INITIAL = {
    "README.md": "Python fixture of the temporal-analysis tests.\n",
    f"{MAIN}/__init__.py": INIT,
    f"{MAIN}/old.py": OLD,
    f"{MAIN}/uncovered.py": UNCOVERED,
    f"{MAIN}/shape.py": SHAPE,
    f"{MAIN}/generated/__init__.py": INIT,
    f"{MAIN}/generated/stub.py": STUB,
    f"{TEST}/test_old.py": OLD_TEST,
    f"{TEST}/test_stub.py": STUB_TEST,
}
HELPERS_ADDED = {
    **INITIAL, f"{MAIN}/helpers.py": HELPERS, f"{TEST}/test_helpers.py": HELPERS_TEST,
}
PARTIAL_ADDED = {
    **HELPERS_ADDED, f"{MAIN}/partial.py": PARTIAL, f"{TEST}/test_partial.py": PARTIAL_TEST,
}
OUTER_ADDED = {**PARTIAL_ADDED, f"{MAIN}/outer.py": OUTER, f"{TEST}/test_outer.py": OUTER_TEST}
RECENT_ADDED = {
    **OUTER_ADDED,
    f"{MAIN}/counter.py": COUNTER,
    f"{MAIN}/recent.py": RECENT,
    f"{MAIN}/tiny.py": TINY,
    f"{TEST}/test_counter.py": COUNTER_TEST,
    f"{TEST}/test_recent.py": RECENT_TEST,
}
ANCHOR = {
    **RECENT_ADDED, "README.md": "Python fixture of the temporal-analysis tests (anchor).\n",
}

# The dates of the Java fixture: with the anchor at 2026-08-31T12:00:00Z the cutoffs are
# 2026-05-31, 2026-02-28, 2025-11-30 and 2025-08-31, all at 12:00:00Z.
HISTORY = (
    FixtureCommit("initial", "2024-03-01T09:00:00Z", INITIAL),
    FixtureCommit("helpers", "2025-10-15T09:00:00Z", HELPERS_ADDED, ("initial",)),
    FixtureCommit("partial", "2026-01-20T09:00:00Z", PARTIAL_ADDED, ("helpers",)),
    FixtureCommit("outer", "2026-04-10T09:00:00Z", OUTER_ADDED, ("partial",)),
    FixtureCommit("recent", "2026-07-15T09:00:00Z", RECENT_ADDED, ("outer",)),
    FixtureCommit("anchor", ANCHOR_DATE, ANCHOR, ("recent",)),
)
EXPECTED_WINDOWS = {
    "full": {
        f"{MAIN}/{name}.py"
        for name in ("__init__", "counter", "helpers", "old", "outer", "partial", "recent",
                     "shape", "tiny", "uncovered")
    },
    "3": {f"{MAIN}/{name}.py" for name in ("counter", "recent", "tiny")},
    "6": {f"{MAIN}/{name}.py" for name in ("counter", "outer", "recent", "tiny")},
    "9": {f"{MAIN}/{name}.py" for name in ("counter", "outer", "partial", "recent", "tiny")},
    "12": {
        f"{MAIN}/{name}.py"
        for name in ("counter", "helpers", "outer", "partial", "recent", "tiny")
    },
}


def build_python_fixture(folder: Path) -> dict[str, str]:
    """Create the fixture repository in folder; return the SHA of each commit label."""
    return build_repository(folder, HISTORY, head="anchor")
