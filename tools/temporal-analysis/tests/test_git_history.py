from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

TESTS_ROOT = Path(__file__).resolve().parent
PACKAGE_ROOT = TESTS_ROOT.parent
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(TESTS_ROOT))

from git_fixtures import (
    GIT_AVAILABLE,
    FixtureCommit,
    build_repository,
    clone,
    git,
    write_commit_object,
)
from temporal_analysis.git_history import (
    GitRepository,
    HistoryError,
    count_lines,
    parse_changes,
    parse_log,
    parse_tree,
    recorded_command,
    supported_version,
)

SHA_A = "a" * 40
SHA_B = "b" * 40
BLOB_1 = "1" * 40
BLOB_2 = "2" * 40
ZERO = "0" * 40
BODY = "".join(f"shared line {number}\n" for number in range(30))


def header(sha: str, parents: str, timestamp: int) -> bytes:
    return f"\x01commit\x01{sha}\x01{parents}\x01{timestamp}".encode()


def entry(old_mode: str, new_mode: str, old: str, new: str, status: str, *paths: bytes) -> bytes:
    return f":{old_mode} {new_mode} {old} {new} {status}".encode() + b"\0" + b"\0".join(paths)


class TestParsing(unittest.TestCase):
    def test_a_log_becomes_commits_with_their_changes(self) -> None:
        output = b"\0".join([
            header(SHA_B, SHA_A, 1767312000),
            b"\n"
            + entry("100644", "100644", BLOB_1, BLOB_2, "R087", b"old name.py", b"new\tname.py"),
            entry("000000", "100644", ZERO, BLOB_1, "A", "café.py".encode()),
            header(SHA_A, "", 1767225600),
            b"\n" + entry("000000", "100644", ZERO, BLOB_1, "A", b"old name.py"),
        ]) + b"\0"

        commits = parse_log(output)

        self.assertEqual([commit.sha for commit in commits], [SHA_B, SHA_A])
        self.assertEqual(commits[0].parents, (SHA_A,))
        self.assertEqual(commits[1].parents, ())
        self.assertEqual(commits[0].committer_date, datetime(2026, 1, 2, tzinfo=timezone.utc))
        rename, added = commits[0].changes
        self.assertEqual((rename.status, rename.score), ("R", 87))
        self.assertEqual((rename.source_path, rename.path), ("old name.py", "new\tname.py"))
        self.assertEqual((added.status, added.score, added.path), ("A", None, "café.py"))

    def test_a_commit_without_changes_is_kept(self) -> None:
        output = b"\0".join([
            header(SHA_B, SHA_A, 10),
            header(SHA_A, "", 5),
            b"\n" + entry("000000", "100644", ZERO, BLOB_1, "A", b"a.py"),
        ]) + b"\0"

        commits = parse_log(output)

        self.assertEqual([len(commit.changes) for commit in commits], [0, 1])

    def test_paths_are_read_by_position_whatever_they_contain(self) -> None:
        tricky = b"\x01commit\x01 looks like a header\n.py"
        output = b"\0".join([
            header(SHA_A, "", 5),
            b"\n" + entry("000000", "100644", ZERO, BLOB_1, "A", tricky),
            entry("000000", "100644", ZERO, BLOB_2, "A", b":1 2 3 4 A"),
        ]) + b"\0"

        commits = parse_log(output)

        self.assertEqual(len(commits), 1)
        self.assertEqual([change.path for change in commits[0].changes], [
            tricky.decode(), ":1 2 3 4 A",
        ])

    def test_a_path_that_is_not_utf8_survives_the_reading(self) -> None:
        output = b"\0".join([
            header(SHA_A, "", 5),
            b"\n" + entry("000000", "100644", ZERO, BLOB_1, "A", b"latin\xe9.py"),
        ]) + b"\0"

        path = parse_log(output)[0].changes[0].path

        self.assertEqual(path.encode("utf-8", "surrogateescape"), b"latin\xe9.py")

    def test_unexpected_output_is_reported(self) -> None:
        cases = {
            "change before a commit": entry("000000", "100644", ZERO, BLOB_1, "A", b"a.py"),
            "entry with missing fields": header(SHA_A, "", 5) + b"\0\n:100644 A\0a.py",
            "rename without its destination": header(SHA_A, "", 5)
            + b"\0\n" + entry("100644", "100644", BLOB_1, BLOB_1, "R100", b"a.py"),
            "rename cut before its destination": header(SHA_A, "", 5)
            + b"\0\n" + entry("100644", "100644", BLOB_1, BLOB_1, "R100", b"a.py") + b"\0",
        }
        for label, output in cases.items():
            with self.subTest(label), self.assertRaises(HistoryError) as context:
                parse_log(output)
            self.assertEqual(context.exception.code, "git-failed")

    def test_a_diff_tree_output_becomes_changes(self) -> None:
        output = entry("100644", "100644", BLOB_1, BLOB_1, "C100", b"a.py", b"b.py") + b"\0"

        (change,) = parse_changes(output)

        self.assertEqual((change.status, change.source_path, change.path), ("C", "a.py", "b.py"))
        self.assertFalse(change.changes_content)

    def test_a_tree_lists_blobs_and_skips_submodules(self) -> None:
        output = (
            f"100644 blob {BLOB_1}\tsrc/a b.py\0".encode()
            + f"160000 commit {SHA_A}\tvendor/module\0".encode()
            + f"120000 blob {BLOB_2}\tsrc/link.py\0".encode()
        )

        files = parse_tree(output)

        self.assertEqual([(file.path, file.mode) for file in files], [
            ("src/a b.py", "100644"), ("src/link.py", "120000"),
        ])

    def test_physical_lines_count_line_feeds_and_a_last_open_line(self) -> None:
        for content, expected in (
            (b"", 0),
            (b"a", 1),
            (b"a\n", 1),
            (b"a\nb", 2),
            (b"a\r\nb\r\n", 2),
            (b"\n\n", 2),
            (b"a\rb\r", 1),
        ):
            with self.subTest(content):
                self.assertEqual(count_lines(content), expected)

    def test_only_a_git_that_diffs_merges_against_the_first_parent_is_accepted(self) -> None:
        for text, expected in (
            ("git version 2.43.0.windows.1\n", "2.43.0.windows.1"),
            ("git version 2.39.3 (Apple Git-145)", "2.39.3 (Apple Git-145)"),
            ("git version 2.31.0", "2.31.0"),
        ):
            with self.subTest(text):
                self.assertEqual(supported_version(text), expected)
        for text in ("git version 2.30.9", "git version 1.99.0", "hub version 2.14.2"):
            with self.subTest(text), self.assertRaises(HistoryError) as context:
                supported_version(text)
            self.assertEqual(context.exception.code, "unsupported-git")

    def test_the_recorded_command_has_no_host_path(self) -> None:
        command = recorded_command(SHA_A)

        self.assertEqual(command[0], "git")
        self.assertEqual(command[-2:], [SHA_A, "--"])
        self.assertNotIn("-C", command)
        for option in ("--first-parent", "--diff-merges=first-parent", "-M50%", "-C50%",
                       "--find-copies-harder", "-l0", "--no-rename-empty"):
            self.assertIn(option, command)

    def test_a_missing_git_is_reported(self) -> None:
        repository = GitRepository(Path("."), executable="git-that-does-not-exist")

        with self.assertRaises(HistoryError) as context:
            repository.version()

        self.assertEqual(context.exception.code, "git-unavailable")


@unittest.skipUnless(GIT_AVAILABLE, "git is not installed")
class GitTestCase(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)

    def build(self, commits: list[FixtureCommit], head: str, name: str = "repo") -> dict[str, str]:
        self.path = self.folder / name
        return build_repository(self.path, commits, head)

    def assert_history_error(self, code: str, action) -> HistoryError:
        with self.assertRaises(HistoryError) as context:
            action()
        self.assertEqual(context.exception.code, code, context.exception.message)
        return context.exception


class TestFirstParentHistory(GitTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.shas = self.build([
            FixtureCommit("root", "2026-01-01T10:00:00+03:00", {"a.py": "a\n", "b.py": BODY}),
            FixtureCommit("side", "2026-01-05T00:00:00Z",
                          {"a.py": "a\n", "b.py": BODY, "side.py": "side\n"}, ("root",)),
            FixtureCommit("main", "2026-01-03T00:00:00Z",
                          {"a.py": "a2\n", "b.py": BODY}, ("root",)),
            FixtureCommit("empty", "2026-01-02T00:00:00Z",
                          {"a.py": "a2\n", "b.py": BODY}, ("main",)),
            FixtureCommit("merge", "2026-01-06T00:00:00Z",
                          {"a.py": "a2\n", "b.py": BODY, "side.py": "side\n"},
                          ("empty", "side")),
        ], head="merge")
        self.repository = GitRepository(self.path)

    def test_the_walk_follows_the_first_parent_to_the_root(self) -> None:
        history = self.repository.first_parent_history(self.shas["merge"])

        self.assertEqual([commit.sha for commit in history], [
            self.shas["merge"], self.shas["empty"], self.shas["main"], self.shas["root"],
        ])
        self.assertNotIn(self.shas["side"], [commit.sha for commit in history])

    def test_dates_are_the_committer_dates_in_utc_even_when_not_monotonic(self) -> None:
        history = self.repository.first_parent_history(self.shas["merge"])

        self.assertEqual([commit.committer_date for commit in history], [
            datetime(2026, 1, 6, tzinfo=timezone.utc),
            datetime(2026, 1, 2, tzinfo=timezone.utc),
            datetime(2026, 1, 3, tzinfo=timezone.utc),
            datetime(2026, 1, 1, 7, tzinfo=timezone.utc),
        ])

    def test_a_merge_is_compared_with_its_first_parent_and_the_root_with_nothing(self) -> None:
        merge, empty, main, root = self.repository.first_parent_history(self.shas["merge"])

        self.assertEqual([(c.status, c.path) for c in merge.changes], [("A", "side.py")])
        self.assertEqual(empty.changes, ())
        self.assertEqual([(c.status, c.path) for c in main.changes], [("M", "a.py")])
        self.assertEqual(sorted((c.status, c.path) for c in root.changes), [
            ("A", "a.py"), ("A", "b.py"),
        ])

    def test_the_tree_and_its_line_counts_come_from_the_objects(self) -> None:
        files = self.repository.tree_files(self.shas["merge"])
        counts = self.repository.line_counts(file.blob for file in files)

        self.assertEqual([file.path for file in files], ["a.py", "b.py", "side.py"])
        self.assertEqual([counts[file.blob] for file in files], [1, 30, 1])

    def test_the_anchor_must_be_the_full_sha_of_a_commit(self) -> None:
        tree = git(self.path, "rev-parse", f"{self.shas['merge']}^{{tree}}").decode().strip()
        git(self.path, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
            "tag", "--annotate", "--message=fixture", "v1", self.shas["merge"])
        tag = git(self.path, "rev-parse", "v1").decode().strip()
        for label, anchor in (
            ("abbreviated", self.shas["merge"][:12]),
            ("uppercase", self.shas["merge"].upper()),
            ("unknown", "f" * 40),
            ("a tree", tree),
            ("an annotated tag", tag),
            ("a branch name", "main"),
        ):
            with self.subTest(label):
                self.assert_history_error(
                    "invalid-anchor", lambda: self.repository.resolve_commit(anchor)
                )
        self.assertEqual(self.repository.resolve_commit(self.shas["main"]), self.shas["main"])

    def test_the_clone_is_complete(self) -> None:
        self.repository.check_complete()
        self.assertTrue(self.repository.version())

    def test_git_variables_of_the_caller_are_ignored(self) -> None:
        nowhere = str(self.folder / "nowhere")
        with mock.patch.dict(os.environ, {"GIT_DIR": nowhere, "GIT_WORK_TREE": nowhere}):
            resolved = self.repository.resolve_commit(self.shas["main"])

        self.assertEqual(resolved, self.shas["main"])

    def test_the_configuration_of_the_host_is_ignored(self) -> None:
        home = self.folder / "home"
        (home / "git").mkdir(parents=True)
        for broken in (home / ".gitconfig", home / "git" / "config"):
            broken.write_text("[broken\n", encoding="ascii")
        with mock.patch.dict(os.environ, {"HOME": str(home), "XDG_CONFIG_HOME": str(home)}):
            history = self.repository.first_parent_history(self.shas["merge"])

        self.assertEqual(len(history), 4)


class TestIncompleteHistories(GitTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.shas = self.build([
            FixtureCommit("first", "2026-01-01T00:00:00Z", {"a.py": "a1\n"}),
            FixtureCommit("second", "2026-01-02T00:00:00Z", {"a.py": "a2\n"}, ("first",)),
            FixtureCommit("third", "2026-01-03T00:00:00Z", {"a.py": "a3\n"}, ("second",)),
        ], head="third")

    def test_a_shallow_clone_is_refused(self) -> None:
        shallow = GitRepository(clone(self.path, self.folder / "shallow", "--depth", "2"))

        self.assert_history_error("shallow-history", shallow.check_complete)

    def test_a_partial_clone_is_refused(self) -> None:
        partial = GitRepository(clone(self.path, self.folder / "partial", "--filter=blob:none"))

        self.assert_history_error("incomplete-history", partial.check_complete)

    def test_a_clone_with_grafts_is_refused(self) -> None:
        grafted = clone(self.path, self.folder / "grafted")
        grafts = grafted / ".git" / "info" / "grafts"
        grafts.parent.mkdir(parents=True, exist_ok=True)
        grafts.write_text(f"{self.shas['third']} {self.shas['first']}\n", encoding="ascii")

        self.assert_history_error("rewritten-history", GitRepository(grafted).check_complete)

    def test_replacement_objects_do_not_rewrite_the_history(self) -> None:
        replaced = clone(self.path, self.folder / "replaced")
        git(replaced, "replace", self.shas["second"], self.shas["first"])
        # Without the isolation, git would show the replacement, which has no parent.
        honored = subprocess.run(
            ["git", "-C", str(replaced), "-c", "log.showSignature=false", "log", "--format=%H",
             self.shas["third"]],
            capture_output=True,
            env={k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")},
            check=True,
        )

        history = GitRepository(replaced).first_parent_history(self.shas["third"])

        self.assertEqual(len(honored.stdout.split()), 2)
        self.assertEqual([commit.sha for commit in history], [
            self.shas["third"], self.shas["second"], self.shas["first"],
        ])

    def test_an_absent_parent_is_refused(self) -> None:
        repository = GitRepository(self.path)
        ghost = "e" * 40
        for label, parents in (
            ("absent first parent", [ghost]),
            ("absent second parent", [self.shas["third"], ghost]),
        ):
            with self.subTest(label):
                damaged = write_commit_object(self.path, self.shas["third"], parents)
                error = self.assert_history_error(
                    "missing-parent", lambda: repository.first_parent_history(damaged)
                )
                self.assertIn(ghost, error.message)


class TestRenameDetection(GitTestCase):
    def test_excluding_the_chosen_source_reveals_an_equal_one(self) -> None:
        other = "".join(f"other line {number}\n" for number in range(30))
        shas = self.build([
            FixtureCommit("before", "2026-01-01T00:00:00Z",
                          {"one.py": BODY, "two.py": BODY, "three.py": other}),
            FixtureCommit("after", "2026-01-02T00:00:00Z",
                          {"two.py": BODY, "three.py": other, "moved.py": BODY}, ("before",)),
        ], head="after")
        repository = GitRepository(self.path)
        after = repository.first_parent_history(shas["after"])[0]
        (chosen,) = after.changes

        alternatives = repository.changes_without_source(after, chosen.source_path)

        self.assertEqual((chosen.status, chosen.score), ("R", 100))
        (alternative,) = [change for change in alternatives if change.path == "moved.py"]
        self.assertEqual((alternative.status, alternative.score), ("C", 100))
        self.assertNotEqual(alternative.source_path, chosen.source_path)

    def test_empty_files_are_never_paired(self) -> None:
        shas = self.build([
            FixtureCommit("before", "2026-01-01T00:00:00Z", {"a.py": "", "b.py": ""}),
            FixtureCommit("after", "2026-01-02T00:00:00Z",
                          {"b.py": "", "c.py": ""}, ("before",)),
        ], head="after")

        after = GitRepository(self.path).first_parent_history(shas["after"])[0]

        self.assertEqual(sorted((c.status, c.path) for c in after.changes), [
            ("A", "c.py"), ("D", "a.py"),
        ])

    def test_a_commit_beyond_the_default_rename_limit_is_read_in_full(self) -> None:
        # 1001 new files against 1000 old ones pass the default limit of 1000 x 1000 pairs.
        old = {f"src/old_{number}.py": f"old unique {number}\n" * 3 for number in range(1000)}
        new = {f"src/new_{number}.py": f"new unique {number}\n" * 3 for number in range(1001)}
        shas = self.build([
            FixtureCommit("before", "2026-01-01T00:00:00Z", old),
            FixtureCommit("after", "2026-01-02T00:00:00Z", {**old, **new}, ("before",)),
        ], head="after")

        after = GitRepository(self.path).first_parent_history(shas["after"])[0]

        self.assertEqual(len(after.changes), 1001)

    def test_a_skipped_detection_is_refused(self) -> None:
        shas = self.build([
            FixtureCommit("before", "2026-01-01T00:00:00Z",
                          {"a.py": BODY, "b.py": BODY + "b\n", "c.py": BODY + "c\n"}),
            FixtureCommit("after", "2026-01-02T00:00:00Z",
                          {"a.py": BODY, "d.py": BODY + "d\n", "e.py": BODY + "e\n"},
                          ("before",)),
        ], head="after")
        repository = GitRepository(self.path)

        error = self.assert_history_error("undemonstrable-provenance", lambda: repository.run(
            "diff-tree", "-r", "-z", "-M50%", "-C50%", "--find-copies-harder", "-l1",
            shas["before"], shas["after"],
        ))

        self.assertIn("skipped", error.message)

    def test_a_permission_change_keeps_the_blob(self) -> None:
        shas = self.build([
            FixtureCommit("before", "2026-01-01T00:00:00Z", {"tool.py": BODY}),
            FixtureCommit("after", "2026-01-02T00:00:00Z",
                          {"tool.py": (BODY, "100755")}, ("before",)),
        ], head="after")

        (change,) = GitRepository(self.path).first_parent_history(shas["after"])[0].changes

        self.assertEqual(
            (change.status, change.old_mode, change.new_mode), ("M", "100644", "100755")
        )
        self.assertFalse(change.changes_content)


if __name__ == "__main__":
    unittest.main()
