"""Git metadata names are distinct from portable artifact destinations."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from support.history_scopes import GitFixture
from mutation_analysis.evidence.paths import PathValidationError, contained_path
from mutation_analysis.history.git import GitRepository, _raw_changes
from mutation_analysis.history.models import HistoryScopesError
from mutation_analysis.history.scopes import build_temporal_scopes


class GitHistoryPathTests(unittest.TestCase):
    def test_deleted_auxiliary_name_is_read_without_weakening_artifact_paths(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixture = GitFixture(root)
            fixture.write("src/module.py", "value = 1\n")
            original = fixture.commit("2026-01-01T00:00:00Z")
            original_tree = fixture.run("rev-parse", f"{original}^{{tree}}")

            def object_id(*argv: str, data: bytes) -> str:
                environment = dict(os.environ, GIT_AUTHOR_DATE="2000-01-01T00:00:00Z",
                                   GIT_COMMITTER_DATE="2026-02-01T00:00:00Z")
                return subprocess.run(
                    ["git", "-C", str(fixture.repository), *argv], input=data,
                    capture_output=True, check=True, timeout=30, env=environment,
                ).stdout.decode("ascii").strip()

            # Write Git objects directly: the historical name never needs to exist
            # on the Windows filesystem, just as in Jinja's current checkout.
            blob = object_id("hash-object", "-w", "--stdin", data=b"auxiliary\n")
            name = "Symbol List: Blocks.tmPreferences"
            auxiliary_tree = object_id(
                "mktree", data=f"100644 blob {blob}\t{name}\n".encode(),
            )
            root_entries = fixture.run("ls-tree", original).encode() + b"\n"
            historical_tree = object_id(
                "mktree", data=root_entries + f"040000 tree {auxiliary_tree}\text\n".encode(),
            )
            historical = object_id(
                "commit-tree", historical_tree, "-p", original, data=b"Add auxiliary file\n",
            )
            anchor = object_id(
                "commit-tree", original_tree, "-p", historical, data=b"Remove auxiliary file\n",
            )
            fixture.run("update-ref", "HEAD", anchor)

            scopes = build_temporal_scopes(fixture.repository, anchor, ("src",), (), "python")
            for window in ("full", "3", "6", "9", "12"):
                self.assertEqual(scopes.source_paths(window), ("src/module.py",))
                self.assertEqual(scopes.scopes[window][0].evidence_commit_sha, original)
            literal_path = f"ext/{name}"
            self.assertIn(literal_path, [entry.path for entry in GitRepository(fixture.repository).tree_entries(historical)])
            with self.assertRaises(PathValidationError):
                contained_path(root / "output", literal_path)
            self.assertFalse((root / "output").exists())

    def test_git_metadata_rejects_traversal_control_bytes_and_invalid_utf8(self) -> None:
        metadata = b":100644 100644 " + b"1" * 40 + b" " + b"2" * 40 + b" M\0"
        for path in (b"", b"/absolute", b"../escape", b"a/../b", b"a/./b",
                     b"a//b", b"a\x01b", b"\xff"):
            with self.subTest(path=path), self.assertRaises(HistoryScopesError):
                _raw_changes(metadata + path + b"\0")


if __name__ == "__main__":
    unittest.main()
