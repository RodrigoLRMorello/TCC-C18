"""The small Java fixture repository of the adapter tests (plan, Section 9).

Each production file exists to exercise one rule of the coverage adapter; the table in
docs/t07-jacoco-coverage-pt-br.md says which. The history puts the files in known windows of an
anchor at a month end. The fixture is not a candidate of the real queues.
"""

from __future__ import annotations

from pathlib import Path
from textwrap import dedent, indent

from git_fixtures import FixtureCommit, build_repository
from temporal_analysis.temporal_scopes import Roots

ANCHOR_DATE = "2026-08-31T12:00:00Z"
ROOTS = Roots(
    production=("src/main/java",),
    tests=("src/test/java",),
    excluded=("src/main/java/fixture/generated",),
)
MAIN = "src/main/java/fixture"
TEST = "src/test/java/fixture"


def java(text: str) -> str:
    return dedent(text).lstrip("\n")


def test_class(name: str, body: str, imports: str = "") -> str:
    head = "package fixture;\n\n" + imports
    head += "import static org.junit.jupiter.api.Assertions.assertEquals;\n\n"
    head += "import org.junit.jupiter.api.Test;\n\n"
    return head + f"class {name} {{\n" + indent(dedent(body).strip("\n"), "    ") + "\n}\n"


OLD = java("""
    package fixture;

    public final class Old {
        private Old() {
        }

        public static int add(int left, int right) {
            return left + right;
        }
    }
    """)
UNCOVERED = java("""
    package fixture;

    public final class Uncovered {
        private Uncovered() {
        }

        public static int magnitude(int value) {
            if (value > 0) {
                return value;
            }
            return -value;
        }
    }
    """)
SHAPE = java("""
    package fixture;

    public interface Shape {
        double area();
    }
    """)
PACKAGE_INFO = java("""
    /** Classes of the Java fixture of the temporal-analysis tests. */
    package fixture;
    """)
STUB = java("""
    package fixture.generated;

    public final class Stub {
        private Stub() {
        }

        public static int zero() {
            return 0;
        }
    }
    """)
HELPERS = java("""
    package fixture;

    public final class Helpers {
        private Helpers() {
        }

        public static int triple(int value) {
            return Multiplier.times(value, 3);
        }
    }

    final class Multiplier {
        private Multiplier() {
        }

        static int times(int value, int factor) {
            return value * factor;
        }
    }
    """)
PARTIAL = java("""
    package fixture;

    public final class Partial {
        private Partial() {
        }

        public static String sign(int value) {
            return value >= 0 ? "non-negative" : "negative";
        }
    }
    """)
# Line 17 holds code of Outer and of the anonymous class Outer$1.
OUTER = java("""
    package fixture;

    import java.util.function.IntSupplier;

    public final class Outer {
        private final int base;

        public Outer(int base) {
            this.base = base;
        }

        public int viaInner() {
            return new Inner().value();
        }

        public int viaAnonymous() {
            IntSupplier supplier = new IntSupplier() { public int getAsInt() { return base + 1; } };
            return supplier.getAsInt();
        }

        public int viaLambda() {
            IntSupplier supplier = () -> base + 2;
            return supplier.getAsInt();
        }

        private final class Inner {
            int value() {
                return base * 10;
            }
        }
    }
    """)
COUNTER = java("""
    package fixture;

    public final class Counter {
        private int count;

        public void increment() {
            count++;
        }

        public int value() {
            return count;
        }
    }
    """)
RECENT = java("""
    package fixture;

    public final class Recent {
        private Recent() {
        }

        public static int twice(int value) {
            return value * 2;
        }
    }
    """)
TINY = java("""
    package fixture;

    public final class Tiny {
        public static int one() {
            return 1;
        }
    }
    """)

OLD_TEST = test_class("OldTest", """
    @Test
    void addsTwoNumbers() {
        assertEquals(3, Old.add(1, 2));
    }
    """)
STUB_TEST = test_class("StubTest", """
    @Test
    void generatedCodeRuns() {
        assertEquals(0, Stub.zero());
    }
    """, imports="import fixture.generated.Stub;\n\n")
HELPERS_TEST = test_class("HelpersTest", """
    @Test
    void triplesThroughTheSecondClass() {
        assertEquals(6, Helpers.triple(2));
    }
    """)
PARTIAL_TEST = test_class("PartialTest", """
    @Test
    void onlyThePositiveSideRuns() {
        assertEquals("non-negative", Partial.sign(5));
    }
    """)
OUTER_TEST = test_class("OuterTest", """
    @Test
    void everyNestedFormRuns() {
        Outer outer = new Outer(1);
        assertEquals(10, outer.viaInner());
        assertEquals(2, outer.viaAnonymous());
        assertEquals(3, outer.viaLambda());
    }
    """)
RECENT_TEST = test_class("RecentTest", """
    @Test
    void doubles() {
        assertEquals(4, Recent.twice(2));
    }

    @Test
    void countsWhileDoubling() {
        Counter counter = new Counter();
        counter.increment();
        assertEquals(2, Recent.twice(counter.value()));
    }
    """)

INITIAL = {
    "README.md": "Java fixture of the temporal-analysis tests.\n",
    f"{MAIN}/Old.java": OLD,
    f"{MAIN}/Uncovered.java": UNCOVERED,
    f"{MAIN}/Shape.java": SHAPE,
    f"{MAIN}/package-info.java": PACKAGE_INFO,
    f"{MAIN}/generated/Stub.java": STUB,
    f"{TEST}/OldTest.java": OLD_TEST,
    f"{TEST}/StubTest.java": STUB_TEST,
}
HELPERS_ADDED = {
    **INITIAL, f"{MAIN}/Helpers.java": HELPERS, f"{TEST}/HelpersTest.java": HELPERS_TEST,
}
PARTIAL_ADDED = {
    **HELPERS_ADDED, f"{MAIN}/Partial.java": PARTIAL, f"{TEST}/PartialTest.java": PARTIAL_TEST,
}
OUTER_ADDED = {**PARTIAL_ADDED, f"{MAIN}/Outer.java": OUTER, f"{TEST}/OuterTest.java": OUTER_TEST}
RECENT_ADDED = {
    **OUTER_ADDED,
    f"{MAIN}/Counter.java": COUNTER,
    f"{MAIN}/Recent.java": RECENT,
    f"{MAIN}/Tiny.java": TINY,
    f"{TEST}/RecentTest.java": RECENT_TEST,
}
ANCHOR = {**RECENT_ADDED, "README.md": "Java fixture of the temporal-analysis tests (anchor).\n"}

# With the anchor at 2026-08-31T12:00:00Z the cutoffs are 2026-05-31, 2026-02-28, 2025-11-30
# and 2025-08-31, all at 12:00:00Z.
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
        f"{MAIN}/{name}.java"
        for name in ("Counter", "Helpers", "Old", "Outer", "Partial", "Recent", "Shape", "Tiny",
                     "Uncovered", "package-info")
    },
    "3": {f"{MAIN}/{name}.java" for name in ("Counter", "Recent", "Tiny")},
    "6": {f"{MAIN}/{name}.java" for name in ("Counter", "Outer", "Recent", "Tiny")},
    "9": {f"{MAIN}/{name}.java" for name in ("Counter", "Outer", "Partial", "Recent", "Tiny")},
    "12": {
        f"{MAIN}/{name}.java"
        for name in ("Counter", "Helpers", "Outer", "Partial", "Recent", "Tiny")
    },
}


def build_java_fixture(folder: Path) -> dict[str, str]:
    """Create the fixture repository in folder; return the SHA of each commit label."""
    return build_repository(folder, HISTORY, head="anchor")
