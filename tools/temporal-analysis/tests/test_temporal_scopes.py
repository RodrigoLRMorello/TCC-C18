from __future__ import annotations

import json
import sys
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

TESTS_ROOT = Path(__file__).resolve().parent
PACKAGE_ROOT = TESTS_ROOT.parent
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(TESTS_ROOT))

from document_cases import assert_invalid_cases, remove_field, set_field
from git_fixtures import GIT_AVAILABLE, FixtureCommit, build_repository
from temporal_analysis.artifacts import ArtifactRuleError, ArtifactsRoot
from temporal_analysis.csv_contracts import TEMPORAL_SCOPES, WINDOWS
from temporal_analysis.csv_documents import parse_csv, serialize_csv
from temporal_analysis.document_rules import check_document
from temporal_analysis.git_history import Change, Commit, GitRepository, HistoryError, TreeFile
from temporal_analysis.json_documents import load_document
from temporal_analysis.temporal_scopes import (
    Modification,
    ProvenanceEvent,
    Roots,
    calendar_cutoff,
    evidence_document,
    evidence_for,
    is_source_tie,
    is_under,
    mine_unit,
    needs_tie_check,
    preserve_scopes,
    production_files,
    scope_problems,
    scope_rows,
    trace_lineages,
)

UTC = timezone.utc
BLOB = "1" * 40
OTHER_BLOB = "2" * 40
ZERO = "0" * 40
EVIDENCE_FIXTURE = TESTS_ROOT / "fixtures" / "records" / "history-evidence.json"


def moment(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(UTC)


def body(name: str, lines: int = 10) -> str:
    return "".join(f"{name} line {number}\n" for number in range(lines))


def change(status: str, path: str, source: str | None = None, **values: Any) -> Change:
    fields: dict[str, Any] = {
        "status": status,
        "score": None,
        "old_mode": "100644",
        "new_mode": "100644",
        "old_blob": ZERO if status == "A" else BLOB,
        "new_blob": OTHER_BLOB,
        "path": path,
        "source_path": source,
    }
    if status in ("R", "C"):
        fields["score"] = 90
    fields.update(values)
    return Change(**fields)


def commit(sha: str, *changes: Change, date: str = "2026-01-01T00:00:00Z") -> Commit:
    return Commit(sha=sha * 40, parents=(), committer_date=moment(date), changes=changes)


class TestCalendarCutoff(unittest.TestCase):
    def test_months_are_subtracted_on_the_calendar(self) -> None:
        for anchor, months, expected in (
            ("2026-05-31T12:00:00Z", 3, "2026-02-28T12:00:00Z"),
            ("2024-05-31T12:00:00Z", 3, "2024-02-29T12:00:00Z"),
            ("2026-08-31T00:00:00Z", 6, "2026-02-28T00:00:00Z"),
            ("2026-03-31T08:30:00Z", 1, "2026-02-28T08:30:00Z"),
            ("2026-05-31T12:00:00Z", 6, "2025-11-30T12:00:00Z"),
            ("2026-05-31T12:00:00Z", 9, "2025-08-31T12:00:00Z"),
            ("2026-12-31T23:59:59Z", 9, "2026-03-31T23:59:59Z"),
            ("2024-02-29T00:00:00Z", 12, "2023-02-28T00:00:00Z"),
            ("2026-02-15T10:00:00Z", 3, "2025-11-15T10:00:00Z"),
            ("2026-01-31T10:00:00Z", 12, "2025-01-31T10:00:00Z"),
        ):
            with self.subTest(anchor=anchor, months=months):
                self.assertEqual(calendar_cutoff(moment(anchor), months), moment(expected))


class TestProductionFiles(unittest.TestCase):
    ROOTS = Roots(
        production=("lib", "tool.py"),
        tests=("lib/tests",),
        excluded=("lib/_generated.py", "lib/vendor"),
    )

    def test_production_is_selected_by_roots_language_and_mode(self) -> None:
        tree = [
            TreeFile("lib/a.py", "100644", BLOB),
            TreeFile("lib/run.py", "100755", BLOB),
            TreeFile("lib/tests/test_a.py", "100644", BLOB),
            TreeFile("lib/_generated.py", "100644", BLOB),
            TreeFile("lib/vendor/six.py", "100644", BLOB),
            TreeFile("lib/link.py", "120000", BLOB),
            TreeFile("lib/notes.txt", "100644", BLOB),
            TreeFile("lib/A.java", "100644", BLOB),
            TreeFile("lib/a.pyc", "100644", BLOB),
            TreeFile("library/b.py", "100644", BLOB),
            TreeFile("tool.py", "100644", BLOB),
            TreeFile("setup.py", "100644", BLOB),
        ]

        files = production_files(tree, "python", self.ROOTS)

        self.assertEqual([file.path for file in files], ["lib/a.py", "lib/run.py", "tool.py"])

    def test_java_files_are_selected_by_their_extension(self) -> None:
        roots = Roots(production=("src/main/java",), tests=("src/test/java",), excluded=())
        tree = [
            TreeFile("src/main/java/A.java", "100644", BLOB),
            TreeFile("src/main/java/B.kt", "100644", BLOB),
            TreeFile("src/test/java/ATest.java", "100644", BLOB),
        ]

        files = production_files(tree, "java", roots)

        self.assertEqual([file.path for file in files], ["src/main/java/A.java"])

    def test_a_root_is_a_folder_or_a_file(self) -> None:
        for path, root, expected in (
            ("lib/a.py", "lib", True),
            ("lib", "lib", True),
            ("libx/a.py", "lib", False),
            ("lib/a.py", "lib/a.py", True),
            ("lib/a.pyc", "lib/a.py", False),
        ):
            with self.subTest(path=path, root=root):
                self.assertEqual(is_under(path, root), expected)

    def test_a_production_path_the_datasets_cannot_hold_is_refused(self) -> None:
        for path in ("lib/back\\slash.py", "lib/latin\udce9.py"):
            with self.subTest(path), self.assertRaises(HistoryError) as context:
                production_files([TreeFile(path, "100644", BLOB)], "python", self.ROOTS)
            self.assertEqual(context.exception.code, "unrepresentable-path")


class TestLineages(unittest.TestCase):
    def test_a_rename_continues_the_lineage_and_an_addition_ends_it(self) -> None:
        history = [
            commit("c", change("M", "new.py")),
            commit("b", change("R", "new.py", "old.py")),
            commit("a", change("A", "old.py")),
        ]

        lineages = trace_lineages(history, ["new.py"])

        self.assertEqual([m.distance for m in lineages.modifications["new.py"]], [0, 1, 2])
        self.assertEqual(len(lineages.provenance_events), 1)

    def test_names_move_only_after_every_change_of_the_commit_is_read(self) -> None:
        # x becomes y and z becomes x in the same commit.
        history = [
            commit("b", change("R", "y.py", "x.py"), change("R", "x.py", "z.py")),
            commit("a", change("A", "x.py"), change("A", "z.py")),
        ]

        lineages = trace_lineages(history, ["x.py", "y.py"])

        self.assertEqual([m.commit_sha for m in lineages.modifications["y.py"]],
                         ["b" * 40, "a" * 40])
        self.assertEqual([m.commit_sha for m in lineages.modifications["x.py"]],
                         ["b" * 40, "a" * 40])

    def test_a_copy_begins_a_new_lineage(self) -> None:
        history = [
            commit("b", change("C", "copy.py", "base.py")),
            commit("a", change("A", "base.py")),
        ]

        lineages = trace_lineages(history, ["base.py", "copy.py"])

        self.assertEqual([m.distance for m in lineages.modifications["copy.py"]], [0])
        self.assertEqual([m.distance for m in lineages.modifications["base.py"]], [1])

    def test_a_permission_change_is_not_a_modification(self) -> None:
        history = [
            commit("c", change("M", "a.py", old_blob=BLOB, new_blob=BLOB, new_mode="100755")),
            commit("b", change("T", "a.py", old_blob=BLOB, new_blob=BLOB, old_mode="120000")),
            commit("a", change("A", "a.py")),
        ]

        lineages = trace_lineages(history, ["a.py"])

        self.assertEqual([m.distance for m in lineages.modifications["a.py"]], [2])

    def test_changes_outside_the_lineages_are_ignored(self) -> None:
        history = [
            commit("b", change("M", "other.py"), change("D", "gone.py"), change("A", "new.py")),
            commit("a", change("A", "a.py"), change("A", "other.py"), change("A", "gone.py")),
        ]

        lineages = trace_lineages(history, ["a.py"])

        self.assertEqual([m.distance for m in lineages.modifications["a.py"]], [1])
        self.assertEqual(lineages.provenance_events, ())

    def test_an_impossible_history_is_refused(self) -> None:
        # Each history has a beginning for every lineage, so only the named rule can fail.
        for label, history, anchor_paths, reason in (
            ("a file of the anchor deleted before the anchor",
             [commit("b", change("D", "a.py")), commit("a", change("A", "a.py"))],
             ["a.py"], "is deleted"),
            ("a lineage without a beginning", [commit("a", change("M", "a.py"))], ["a.py"],
             "without a beginning"),
            ("one source renamed twice",
             [commit("b", change("R", "x.py", "s.py"), change("R", "y.py", "s.py")),
              commit("a", change("A", "s.py"))],
             ["x.py", "y.py"], "renamed twice"),
            ("a renamed file that still exists",
             [commit("b", change("R", "x.py", "y.py"), change("M", "y.py")),
              commit("a", change("A", "y.py"))],
             ["x.py", "y.py"], "still exists"),
            ("an unmerged entry",
             [commit("b", change("U", "a.py")), commit("a", change("A", "a.py"))],
             ["a.py"], "unexpected status"),
        ):
            with self.subTest(label), self.assertRaises(HistoryError) as context:
                trace_lineages(history, anchor_paths)
            self.assertEqual(context.exception.code, "inconsistent-history")
            self.assertIn(reason, context.exception.message)


class TestEvidenceAndTies(unittest.TestCase):
    def test_the_evidence_is_the_nearest_modification_inside_the_window(self) -> None:
        anchor = moment("2026-05-31T12:00:00Z")
        cutoff = moment("2026-02-28T12:00:00Z")
        late = Modification(1, "late", moment("2026-06-01T00:00:00Z"))
        old = Modification(2, "old", moment("2025-01-01T00:00:00Z"))
        at_cutoff = Modification(3, "at-cutoff", cutoff)
        at_anchor = Modification(0, "at-anchor", anchor)
        before_cutoff = Modification(4, "before", moment("2026-02-28T11:59:59Z"))

        self.assertEqual(evidence_for([late, old, at_cutoff], anchor, cutoff), at_cutoff)
        self.assertEqual(evidence_for([at_anchor, old], anchor, cutoff), at_anchor)
        self.assertIsNone(evidence_for([late, old, before_cutoff], anchor, cutoff))
        self.assertEqual(evidence_for([late, old], anchor, None), late)
        self.assertIsNone(evidence_for([], anchor, None))

    def test_only_an_equal_source_that_involves_a_rename_is_a_tie(self) -> None:
        rename = change("R", "a.py", "s.py", score=80)
        copy = change("C", "a.py", "s.py", score=80)
        for label, chosen, alternative, expected in (
            ("no alternative", rename, None, False),
            ("an addition", rename, change("A", "a.py"), False),
            ("rename and rename", rename, change("R", "a.py", "t.py", score=80), True),
            ("rename and copy", rename, change("C", "a.py", "t.py", score=80), True),
            ("copy and rename", copy, change("R", "a.py", "t.py", score=80), True),
            ("copy and copy", copy, change("C", "a.py", "t.py", score=80), False),
            ("a weaker source", rename, change("R", "a.py", "t.py", score=79), False),
            ("a stronger copy", rename, change("C", "a.py", "t.py", score=81), False),
        ):
            with self.subTest(label):
                self.assertEqual(is_source_tie(chosen, alternative), expected)

    def test_a_copy_is_checked_only_when_its_commit_deletes_or_renames(self) -> None:
        copy = change("C", "a.py", "s.py")
        for label, others, expected in (
            ("alone", (), False),
            ("with a modification", (change("M", "b.py"),), False),
            ("with a deletion", (change("D", "b.py"),), True),
            ("with a rename", (change("R", "c.py", "b.py"),), True),
        ):
            with self.subTest(label):
                event = ProvenanceEvent(commit("a", copy, *others), copy)
                self.assertEqual(needs_tie_check(event), expected)
        rename = change("R", "a.py", "s.py")
        self.assertTrue(needs_tie_check(ProvenanceEvent(commit("a", rename), rename)))


class TestScopeProblems(unittest.TestCase):
    VALID = {
        "full": {"a.py", "b.py", "c.py"},
        "3": {"a.py"},
        "6": {"a.py"},
        "9": {"a.py", "b.py"},
        "12": {"a.py", "b.py"},
    }

    def codes(self, scopes: dict[str, set[str]], within: set[str] | None = None) -> list[str]:
        return [problem.code for problem in scope_problems(scopes, within)]

    def test_nested_non_empty_and_different_scopes_are_accepted(self) -> None:
        self.assertEqual(self.codes(self.VALID), [])
        self.assertEqual(self.codes({**self.VALID, "3": {"a.py", "b.py"}, "6": {"a.py", "b.py"}}),
                         [])

    def test_each_broken_rule_is_reported(self) -> None:
        for label, changes, expected in (
            ("3 not inside 6", {"3": {"a.py", "c.py"}}, ["window-not-nested"]),
            ("12 not inside full", {"12": {"a.py", "b.py", "d.py"}}, ["window-not-nested"]),
            ("empty window", {"3": set(), "6": set()}, ["empty-window", "empty-window"]),
            ("no difference",
             {window: {"a.py", "b.py", "c.py"} for window in ("3", "6", "9", "12")},
             ["no-restricted-difference"]),
        ):
            with self.subTest(label):
                self.assertEqual(self.codes({**self.VALID, **changes}), expected)

    def test_the_rules_apply_to_the_intersection_with_a_target(self) -> None:
        self.assertEqual(self.codes(self.VALID, within={"a.py", "c.py"}), [])
        self.assertEqual(self.codes(self.VALID, within={"b.py", "c.py"}),
                         ["empty-window", "empty-window"])
        self.assertEqual(self.codes(self.VALID, within={"a.py"}), ["no-restricted-difference"])


class TestHistoryEvidenceSchema(unittest.TestCase):
    def base(self) -> Any:
        return json.loads(EVIDENCE_FIXTURE.read_text(encoding="utf-8"))

    def test_the_fixture_is_valid(self) -> None:
        load_document(EVIDENCE_FIXTURE, "history-evidence")
        check_document(self.base(), "history-evidence", "fixture")

    def test_invalid_evidence_reports_field_and_reason(self) -> None:
        def swap_windows(document: Any) -> None:
            windows = document["windows"]
            windows[1], windows[2] = windows[2], windows[1]

        def extra_window(document: Any) -> None:
            document["windows"].append(dict(document["windows"][4]))

        assert_invalid_cases(self, self.base(), "history-evidence", [
            ("restricted window without cutoff", set_field(("windows", 1, "cutoff_utc"), None),
             "$.windows[1].cutoff_utc", "is not of type 'string'"),
            ("full window with cutoff",
             set_field(("windows", 0, "cutoff_utc"), "2026-01-01T00:00:00Z"),
             "$.windows[0].cutoff_utc", "is not of type 'null'"),
            ("windows out of order", swap_windows, "$.windows[1].window", "'3' was expected"),
            ("four windows", remove_field(("windows", 4)), "$.windows", "is too short"),
            ("six windows", extra_window, "$.windows", "Expected at most 5 items"),
            ("author date", set_field(("author_date_utc",), "2026-01-01T00:00:00Z"),
             "$.author_date_utc", "unknown field"),
            ("missing git version", remove_field(("git_version",)),
             "$.git_version", "required field is missing"),
            ("another program", set_field(("git_command", 0), "hg"),
             "$.git_command[0]", "'git' was expected"),
            ("lowercase variable", set_field(("git_environment",), {"lc_all": "C"}),
             "$.git_environment", "does not match"),
            ("abbreviated root", set_field(("root_commit_sha",), "2222222"),
             "$.root_commit_sha", "must be a full Git object SHA"),
            ("no commit", set_field(("first_parent_commits",), 0),
             "$.first_parent_commits", "less than the minimum of 1"),
            ("negative loc", set_field(("windows", 2, "loc"), -1),
             "$.windows[2].loc", "less than the minimum of 0"),
            ("test root with a backslash", set_field(("test_roots",), ["src\\tests"]),
             "$.test_roots[0]", "must be a relative path"),
        ])

    def test_semantic_problems_report_field_and_reason(self) -> None:
        assert_invalid_cases(self, self.base(), "history-evidence", [
            ("unsorted exclusions", set_field(("excluded_paths",), ["src/vendor", "src/a.py"]),
             "$.excluded_paths", "must be in ascending order"),
            ("unmatched path that is not excluded",
             set_field(("unmatched_excluded_paths",), ["src/other"]),
             "$.unmatched_excluded_paths", "are not excluded paths"),
            ("command without the anchor", set_field(("git_command", 12), "HEAD"),
             "$.git_command", "must name the anchor commit"),
            ("window 3 larger than window 6", set_field(("windows", 1, "files"), 9),
             "$.windows[1].files", "must not exceed the files of the window 6"),
            ("window 12 with more lines than full", set_field(("windows", 4, "loc"), 201),
             "$.windows[4].loc", "must not exceed the loc of the window full"),
            ("cutoff after the anchor",
             set_field(("windows", 1, "cutoff_utc"), "2026-06-01T00:00:00Z"),
             "$.windows[1].cutoff_utc", "must be earlier"),
            ("cutoffs out of order",
             set_field(("windows", 3, "cutoff_utc"), "2025-12-01T00:00:00Z"),
             "$.windows[3].cutoff_utc", "must be earlier"),
            ("impossible date",
             set_field(("anchor_committer_date_utc",), "2026-02-30T00:00:00Z"),
             "$.anchor_committer_date_utc", "is not a valid date and time"),
        ], validate=check_document)


ROOT_FILES: dict[str, Any] = {
    "README.md": "fixture\n",
    "src/__init__.py": "",
    "src/anchor_touch.py": body("anchor"),
    "src/boundary.py": body("boundary"),
    "src/core.py": body("core", 20),
    "src/deleted.py": body("deleted"),
    "src/future.py": body("future"),
    "src/generated.py": body("generated"),
    "src/just_outside.py": body("outside"),
    "src/link.py": ("core.py", "120000"),
    "src/merged.py": body("merged"),
    "src/naïve file.py": "first\nsecond",
    "src/nonmono.py": body("nonmono"),
    "src/old_name.py": body("renamed", 20),
    "src/perm.py": "perm 1\r\nperm 2\r\n",
    "src/readded.py": body("readded"),
    "src/tests/test_core.py": body("test"),
    "src/vendor/lib.py": body("vendor"),
}


def rich_history() -> list[FixtureCommit]:
    """Month end, non-monotonic dates, rename, copy, removal, merge and permission change."""
    root = dict(ROOT_FILES)
    early = {**root, "src/core.py": body("core v2", 20), "src/pkg/__init__.py": "",
             "src/pkg/mod.py": body("mod")}
    rename = {path: content for path, content in early.items()
              if path not in ("src/old_name.py", "src/deleted.py", "src/readded.py")}
    rename["src/new_name.py"] = early["src/old_name.py"]
    outside = {**rename, "src/just_outside.py": body("outside v2")}
    module = {**outside, "src/pkg/mod.py": body("mod v2")}
    side = {**module, "src/merged.py": body("merged v2"), "src/from_side.py": body("side")}
    boundary = {**module, "src/boundary.py": body("boundary v2")}
    recent = {**boundary, "src/nonmono.py": body("nonmono v2"),
              "src/readded.py": body("readded v2")}
    skewed = {**recent, "src/nonmono.py": body("nonmono v3")}
    merge = {**skewed, "src/merged.py": side["src/merged.py"],
             "src/from_side.py": side["src/from_side.py"]}
    copied_text = "changed first line\n" + body("core v2", 20).split("\n", 1)[1]
    copy = {**merge, "src/perm.py": (root["src/perm.py"], "100755"), "src/copied.py": copied_text}
    future = {**copy, "src/future.py": body("future v2")}
    anchor = {**future, "src/anchor_touch.py": body("anchor v2"),
              "src/tests/test_core.py": body("test v2"), "src/vendor/lib.py": body("vendor v2"),
              "src/generated.py": body("generated v2")}
    return [
        FixtureCommit("root", "2024-01-10T09:00:00Z", root),
        FixtureCommit("early", "2025-03-01T00:00:00Z", early, ("root",)),
        FixtureCommit("rename", "2025-06-15T00:00:00Z", rename, ("early",)),
        FixtureCommit("outside", "2025-11-30T11:59:59Z", outside, ("rename",)),
        # The author date falls in the 3-month window; only the committer date may count.
        FixtureCommit("module", "2025-12-01T00:00:00Z", module, ("outside",),
                      author_date="2026-05-30T00:00:00Z"),
        FixtureCommit("side", "2025-02-01T00:00:00Z", side, ("module",)),
        FixtureCommit("boundary", "2026-02-28T12:00:00Z", boundary, ("module",)),
        FixtureCommit("recent", "2026-03-10T00:00:00Z", recent, ("boundary",)),
        FixtureCommit("skewed", "2025-01-01T00:00:00Z", skewed, ("recent",)),
        FixtureCommit("merge", "2026-04-01T00:00:00Z", merge, ("skewed", "side")),
        FixtureCommit("copy", "2026-05-01T00:00:00Z", copy, ("merge",)),
        FixtureCommit("future", "2026-07-01T00:00:00Z", future, ("copy",)),
        FixtureCommit("anchor", "2026-05-31T12:00:00Z", anchor, ("future",)),
    ]


RICH_ROOTS = Roots(
    production=("src",),
    tests=("src/tests",),
    excluded=("src/generated.py", "src/ghost", "src/vendor"),
)
# Evidence expected for each production file, by window; a missing window leaves the file out.
EXPECTED_EVIDENCE = {
    "src/__init__.py": {"full": "root"},
    "src/anchor_touch.py": dict.fromkeys(WINDOWS, "anchor"),
    "src/boundary.py": dict.fromkeys(WINDOWS, "boundary"),
    "src/copied.py": dict.fromkeys(WINDOWS, "copy"),
    "src/core.py": {"full": "early"},
    "src/from_side.py": dict.fromkeys(WINDOWS, "merge"),
    "src/future.py": {"full": "future"},
    "src/just_outside.py": {"full": "outside", "9": "outside", "12": "outside"},
    "src/merged.py": dict.fromkeys(WINDOWS, "merge"),
    "src/naïve file.py": {"full": "root"},
    "src/new_name.py": {"full": "rename", "12": "rename"},
    "src/nonmono.py": {"full": "skewed", "3": "recent", "6": "recent", "9": "recent",
                       "12": "recent"},
    "src/perm.py": {"full": "root"},
    "src/pkg/__init__.py": {"full": "early"},
    "src/pkg/mod.py": {"full": "module", "6": "module", "9": "module", "12": "module"},
    "src/readded.py": dict.fromkeys(WINDOWS, "recent"),
}
FIRST_PARENT_LINE = ("anchor", "future", "copy", "merge", "skewed", "recent", "boundary",
                     "module", "outside", "rename", "early", "root")


@unittest.skipUnless(GIT_AVAILABLE, "git is not installed")
class TestMiningARichHistory(unittest.TestCase):
    """The verification of task T06: expected sets and SHAs on a deterministic history."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.directory = tempfile.TemporaryDirectory()
        cls.path = Path(cls.directory.name) / "repo"
        cls.shas = build_repository(cls.path, rich_history(), head="anchor")
        cls.scopes = mine_unit(
            GitRepository(cls.path),
            unit_id="python-general",
            anchor_sha=cls.shas["anchor"],
            language="python",
            roots=RICH_ROOTS,
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls.directory.cleanup()

    def test_each_window_holds_the_expected_files(self) -> None:
        for window in WINDOWS:
            with self.subTest(window):
                expected = {path for path, by_window in EXPECTED_EVIDENCE.items()
                            if window in by_window}
                self.assertEqual(set(self.scopes.windows[window]), expected)

    def test_each_file_has_the_expected_evidence_and_distance(self) -> None:
        for path, by_window in EXPECTED_EVIDENCE.items():
            for window, label in by_window.items():
                with self.subTest(path=path, window=window):
                    evidence = self.scopes.windows[window][path].evidence
                    self.assertEqual(evidence.commit_sha, self.shas[label])
                    self.assertEqual(evidence.distance, FIRST_PARENT_LINE.index(label))

    def test_the_evidence_date_is_the_committer_date(self) -> None:
        dates = {commit.label: moment(commit.date) for commit in rich_history()}
        for window in WINDOWS:
            for path, file in self.scopes.windows[window].items():
                label = EXPECTED_EVIDENCE[path][window]
                with self.subTest(path=path, window=window):
                    self.assertEqual(file.evidence.committer_date, dates[label])

    def test_the_cutoffs_follow_the_calendar_from_a_month_end(self) -> None:
        self.assertEqual(self.scopes.anchor_committer_date, moment("2026-05-31T12:00:00Z"))
        self.assertEqual(self.scopes.cutoffs, {
            "3": moment("2026-02-28T12:00:00Z"),
            "6": moment("2025-11-30T12:00:00Z"),
            "9": moment("2025-08-31T12:00:00Z"),
            "12": moment("2025-05-31T12:00:00Z"),
        })

    def test_lines_are_counted_on_the_anchor_objects(self) -> None:
        full = self.scopes.windows["full"]
        self.assertEqual(full["src/naïve file.py"].loc, 2)
        self.assertEqual(full["src/perm.py"].loc, 2)
        self.assertEqual(full["src/pkg/__init__.py"].loc, 0)
        self.assertEqual(full["src/core.py"].loc, 20)

    def test_the_walk_and_its_checks_are_recorded(self) -> None:
        self.assertEqual(self.scopes.first_parent_commits, len(FIRST_PARENT_LINE))
        self.assertEqual(self.scopes.root_commit_sha, self.shas["root"])
        self.assertNotIn(self.shas["side"], {
            file.evidence.commit_sha
            for files in self.scopes.windows.values() for file in files.values()
        })
        # The rename of new_name.py is checked; the copy shares its commit with no deletion.
        self.assertEqual(self.scopes.provenance_checks, 1)
        self.assertEqual(self.scopes.unmatched_excluded_paths, ("src/ghost",))
        self.assertTrue(self.scopes.git_version)

    def test_the_scopes_follow_the_rules_of_the_proposal(self) -> None:
        self.assertEqual(scope_problems(self.scopes.path_sets()), [])

    def test_the_rows_follow_the_temporal_scopes_contract(self) -> None:
        rows = scope_rows(self.scopes)
        text = serialize_csv(TEMPORAL_SCOPES, rows)

        parsed = parse_csv(TEMPORAL_SCOPES, text, "temporal-scopes.csv")

        self.assertEqual(len(parsed), sum(len(files) for files in self.scopes.windows.values()))
        self.assertEqual({row["anchor_sha"] for row in parsed}, {self.shas["anchor"]})
        self.assertEqual(
            {row["window"]: row["cutoff_utc"] for row in parsed},
            {"full": None, **self.scopes.cutoffs},
        )
        self.assertNotIn("author", text.splitlines()[0])

    def test_the_evidence_document_is_valid_and_consistent(self) -> None:
        document = evidence_document(self.scopes)

        check_document(document, "history-evidence", "history-evidence.json")
        self.assertEqual([window["files"] for window in document["windows"]], [16, 7, 8, 9, 10])
        self.assertEqual([window["loc"] for window in document["windows"]],
                         [154, 80, 90, 100, 120])
        self.assertEqual(document["git_command"][-2], self.shas["anchor"])
        self.assertEqual(document["unmatched_excluded_paths"], ["src/ghost"])
        self.assertNotIn("2026-05-30", json.dumps(document))

    def test_the_scopes_are_preserved_as_sources(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = ArtifactsRoot(Path(directory))
            folder = root.path / "raw" / "preflight" / "python" / "1" / "general"

            written = preserve_scopes(root, folder, self.scopes)
            again = preserve_scopes(root, folder, self.scopes)

            self.assertEqual(written, again)
            self.assertEqual([path.name for path in written],
                             ["history-evidence.json", "temporal-scopes.csv"])
            root.read_json(root.relative(written[0]), "history-evidence")
            other = replace(self.scopes, unit_id="python-benchmark-defect")
            with self.assertRaises(ArtifactRuleError):
                preserve_scopes(root, folder, other)


@unittest.skipUnless(GIT_AVAILABLE, "git is not installed")
class TestProvenance(unittest.TestCase):
    ROOTS = Roots(production=("src",), tests=("tests",), excluded=())
    SHARED = body("shared", 30)
    OTHER = body("other", 30)

    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)

    def mine(self, before: dict[str, Any], after: dict[str, Any]) -> tuple[dict[str, str], Any]:
        return self.mine_history([
            FixtureCommit("before", "2026-01-01T00:00:00Z", before),
            FixtureCommit("after", "2026-05-01T00:00:00Z", after, ("before",)),
        ])

    def mine_history(self, commits: list[FixtureCommit]) -> tuple[dict[str, str], Any]:
        path = self.folder / "repo"
        shas = build_repository(path, commits, head=commits[-1].label)
        scopes = mine_unit(GitRepository(path), unit_id="python-general",
                           anchor_sha=shas[commits[-1].label], language="python",
                           roots=self.ROOTS)
        return shas, scopes

    def test_a_rename_with_an_equal_source_that_changes_no_window_is_accepted(self) -> None:
        # Both origins are older than every window, so the choice moves no file (amendment of 4.1).
        before = {"src/one.py": self.SHARED, "src/two.py": self.SHARED, "src/three.py": self.OTHER}
        after = {"src/two.py": self.SHARED, "src/three.py": self.OTHER, "src/moved.py": self.SHARED}

        shas, scopes = self.mine(before, after)

        self.assertIn("src/moved.py", scopes.path_sets()["full"])

    def test_a_copy_with_equal_sources_that_are_both_kept_is_accepted(self) -> None:
        before = {"src/one.py": self.SHARED, "src/two.py": self.SHARED, "src/gone.py": self.OTHER}
        after = {"src/one.py": self.SHARED, "src/two.py": self.SHARED, "src/copy.py": self.SHARED}

        shas, scopes = self.mine(before, after)

        self.assertEqual(scopes.provenance_checks, 1)
        self.assertEqual(scopes.windows["3"]["src/copy.py"].evidence.commit_sha, shas["after"])

    def test_new_empty_files_are_additions_and_not_copies(self) -> None:
        before = {"src/a.py": "", "src/b.py": "", "src/keep.py": self.SHARED}
        after = {"src/b.py": "", "src/c.py": "", "src/keep.py": self.SHARED}

        shas, scopes = self.mine(before, after)

        self.assertEqual(scopes.provenance_checks, 0)
        self.assertEqual(scopes.windows["3"]["src/c.py"].evidence.commit_sha, shas["after"])

    def test_a_similar_copy_of_a_kept_file_is_accepted(self) -> None:
        before = {"src/base.py": self.SHARED, "src/gone.py": self.OTHER}
        after = {"src/base.py": self.SHARED, "src/derived.py": self.SHARED + "extra\n"}

        shas, scopes = self.mine(before, after)

        self.assertEqual(scopes.provenance_checks, 1)
        self.assertEqual(set(scopes.windows["3"]), {"src/derived.py"})

    def test_a_modified_rename_is_checked_and_accepted(self) -> None:
        before = {"src/old.py": self.SHARED, "src/other.py": self.OTHER}
        after = {"src/new.py": self.SHARED + "extra\n", "src/other.py": self.OTHER}

        shas, scopes = self.mine(before, after)

        self.assertEqual(scopes.provenance_checks, 1)
        self.assertEqual(scopes.windows["full"]["src/new.py"].evidence.commit_sha, shas["after"])
        self.assertEqual(set(scopes.windows["3"]), {"src/new.py"})

    def test_the_lineage_crosses_a_rename_to_find_older_evidence(self) -> None:
        # The rename carries a skewed date outside the window; the edit under the old name
        # is inside it, so only a lineage that crosses the rename finds it.
        shas, scopes = self.mine_history([
            FixtureCommit("created", "2025-01-01T00:00:00Z",
                          {"src/old.py": self.SHARED, "src/other.py": self.OTHER}),
            FixtureCommit("edited", "2026-04-01T00:00:00Z",
                          {"src/old.py": self.SHARED + "edit\n", "src/other.py": self.OTHER},
                          ("created",)),
            FixtureCommit("renamed", "2025-06-01T00:00:00Z",
                          {"src/new.py": self.SHARED + "edit\n", "src/other.py": self.OTHER},
                          ("edited",)),
            FixtureCommit("anchor", "2026-05-01T00:00:00Z",
                          {"src/new.py": self.SHARED + "edit\n",
                           "src/other.py": self.OTHER + "more\n"},
                          ("renamed",)),
        ])

        full = scopes.windows["full"]["src/new.py"].evidence
        recent = scopes.windows["3"]["src/new.py"].evidence
        self.assertEqual((full.commit_sha, full.distance), (shas["renamed"], 1))
        self.assertEqual((recent.commit_sha, recent.distance), (shas["edited"], 2))

    def test_renames_and_copies_need_half_of_the_content(self) -> None:
        def spliced(kept: str, fresh: str, count: int) -> str:
            """The first `count` lines of one text followed by the other lines of another."""
            return "".join(kept.splitlines(keepends=True)[:count] + (
                fresh.splitlines(keepends=True)[count:]
            ))

        keep = body("keep", 30)
        # Git reports 59% for the first file, 38% for the second and 57% for the copy.
        similar = spliced(self.SHARED, body("fresh", 30), 18)
        dissimilar = spliced(self.OTHER, body("fresh", 30), 12)
        copied = spliced(keep, body("novel", 30), 18)
        created = {"src/near.py": body("near v0", 30), "src/far.py": body("far v0", 30),
                   "src/keep.py": keep, "src/touch.py": "touch\n"}
        edited = {**created, "src/near.py": self.SHARED, "src/far.py": self.OTHER}
        moved = {"src/near_moved.py": similar, "src/far_moved.py": dissimilar,
                 "src/copy.py": copied, "src/keep.py": keep, "src/touch.py": "touch\n"}
        anchor = {**moved, "src/touch.py": "touch v2\n"}

        shas, scopes = self.mine_history([
            FixtureCommit("created", "2025-01-01T00:00:00Z", created),
            FixtureCommit("edited", "2026-04-01T00:00:00Z", edited, ("created",)),
            FixtureCommit("moved", "2025-06-01T00:00:00Z", moved, ("edited",)),
            FixtureCommit("anchor", "2026-05-01T00:00:00Z", anchor, ("moved",)),
        ])

        # Only the rename carries the lineage back to the edit inside the window.
        self.assertEqual(set(scopes.windows["3"]), {"src/near_moved.py", "src/touch.py"})
        self.assertEqual(scopes.windows["3"]["src/near_moved.py"].evidence.commit_sha,
                         shas["edited"])
        self.assertEqual(scopes.provenance_checks, 2)

    def test_a_path_with_a_line_break_reaches_the_dataset(self) -> None:
        before = {"src/line\nbreak.py": self.SHARED, "src/other.py": self.OTHER}
        after = {"src/line\nbreak.py": self.SHARED + "extra\n", "src/other.py": self.OTHER}

        _, scopes = self.mine(before, after)
        rows = parse_csv(TEMPORAL_SCOPES, serialize_csv(TEMPORAL_SCOPES, scope_rows(scopes)), "x")

        self.assertIn("src/line\nbreak.py", {row["source_path"] for row in rows})

    def test_a_unit_without_production_files_is_refused(self) -> None:
        before = {"tests/test_a.py": self.SHARED, "docs/conf.py": self.OTHER}
        after = {"tests/test_a.py": self.SHARED + "extra\n", "docs/conf.py": self.OTHER}

        with self.assertRaises(HistoryError) as context:
            self.mine(before, after)

        self.assertEqual(context.exception.code, "empty-production")


if __name__ == "__main__":
    unittest.main()


class FakeRepository:
    """Only the history of the alternative origin, as git log --first-parent would list it."""

    def __init__(self, dates: list[str]) -> None:
        self.dates = dates

    def run(self, *arguments: str) -> bytes:
        return "".join(f"{date}\n" for date in self.dates).encode()


class TestTieWindows(unittest.TestCase):
    """The amended rule of Section 4.1: a tie refuses only when the choice moves a window.

    The rename commit itself is an eligible modification of the file, with its own date; the older
    modifications come from the chosen origin, and from the alternative origin when it is the choice.
    """

    CUTOFFS = {"3": datetime(2026, 2, 1, tzinfo=timezone.utc)}
    ANCHOR = datetime(2026, 5, 1, tzinfo=timezone.utc)

    def check(self, commit_date: str, chosen_older: list[str], alternative_older: list[str]) -> bool:
        from temporal_analysis.git_history import Change, Commit
        from temporal_analysis.temporal_scopes import Lineages, Modification, ProvenanceEvent, tie_changes_windows
        parsed = lambda text: datetime.fromisoformat(text).astimezone(UTC)  # noqa: E731
        commit_when = parsed(commit_date)
        commit = Commit(sha="tie", parents=("parent",), committer_date=commit_when, changes=())
        change = Change("R", 90, "100644", "100644", "a", "b", "src/moved.py", "src/one.py")
        alternative = Change("C", 90, "100644", "100644", "a", "b", "src/moved.py", "src/two.py")
        mods = [Modification(distance=0, commit_sha="tie", committer_date=commit_when)]
        mods += [Modification(distance=i + 1, commit_sha=f"old{i}", committer_date=parsed(date))
                 for i, date in enumerate(chosen_older)]
        lineages = Lineages(modifications={"src/moved.py": tuple(mods)}, provenance_events=())
        event = ProvenanceEvent(commit, change)
        return tie_changes_windows(FakeRepository(alternative_older), event, alternative, lineages,
                                   self.ANCHOR, self.CUTOFFS)

    def test_no_window_changes_when_both_origins_are_outside_the_window(self) -> None:
        self.assertFalse(self.check("2025-06-01T00:00:00+00:00", ["2025-03-01T00:00:00+00:00"],
                                    ["2025-01-01T00:00:00+00:00"]))

    def test_the_choice_changes_the_window_when_only_the_chosen_origin_is_recent(self) -> None:
        self.assertTrue(self.check("2025-06-01T00:00:00+00:00", ["2026-04-20T00:00:00+00:00"],
                                   ["2025-01-01T00:00:00+00:00"]))

    def test_a_rename_inside_the_window_settles_it_whatever_the_origin(self) -> None:
        self.assertFalse(self.check("2026-04-01T00:00:00+00:00", ["2025-01-01T00:00:00+00:00"],
                                    ["2025-01-01T00:00:00+00:00"]))

    def test_no_history_to_compare_counts_as_a_change(self) -> None:
        self.assertTrue(self.check("2025-06-01T00:00:00+00:00", ["2026-04-20T00:00:00+00:00"], []))
