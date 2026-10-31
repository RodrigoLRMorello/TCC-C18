"""Common-cutoff selection uses commit metadata and survives remote movement."""

from datetime import datetime, timezone
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from mutation_analysis.cli import main
from mutation_analysis.infrastructure.batch import anchors
from mutation_analysis.infrastructure.batch.common import BatchError
from mutation_analysis.infrastructure.batch.plan import freeze
from mutation_analysis.reproducibility.manifest import json_bytes
from support.batch import batch_spec, unpack
from support.history_scopes import GitFixture


class AnchorSelectionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.spec = batch_spec(self.root, count=1)
        self.cutoff = "2026-10-31T12:00:00+00:00"
        self.item = {"repository_url": self.spec["tasks"][0]["repository_url"],
                     "branch": "refs/heads/main", "observed_head_sha": "b" * 40,
                     "anchor_sha": "c" * 40, "anchor_committer_date_utc": self.cutoff}
        clock = patch.object(anchors, "datetime", wraps=datetime)
        self.addCleanup(clock.stop)
        clock.start().now.return_value = datetime(2026, 10, 31, 20, tzinfo=timezone.utc)

    def selection(self):
        path = self.root / "anchors.json"
        with patch.object(anchors, "resolve_anchor", return_value=self.item):
            anchors.select_anchors(self.spec, path, self.cutoff)
        return path

    def test_boundary_and_non_monotonic_dates_follow_first_parent_order(self):
        history = f"{'a'*40}\t2026-11-01T00:00:00Z\n{'b'*40}\t2026-10-31T09:00:00-03:00\n{'c'*40}\t2026-10-31T10:00:00Z\n"
        self.assertEqual(anchors.first_commit_before(history, anchors.utc_timestamp(self.cutoff)),
                         ("b" * 40, self.cutoff))
        self.assertIsNone(anchors.first_commit_before(history, anchors.utc_timestamp("1990-01-01T00:00:00Z")))

    def test_invalid_or_future_cutoff_performs_no_lookup(self):
        for value in ("2026-10-31", "2026-10-31T12:00:00", "invalid", "2999-01-01T00:00:00Z"):
            with self.subTest(value=value), patch.object(anchors, "resolve_anchor") as lookup:
                with self.assertRaises(BatchError):
                    anchors.select_anchors(self.spec, self.root / "bad.json", value)
                lookup.assert_not_called()

    def test_default_cutoff_is_captured_once_and_existing_selection_never_contacts_remote(self):
        path = self.root / "anchors.json"
        old = {**self.item, "anchor_committer_date_utc": "2020-01-01T00:00:00Z"}
        with patch.object(anchors, "resolve_anchor", return_value=old) as lookup:
            original = anchors.select_anchors(self.spec, path)
        self.assertEqual(lookup.call_args.args[1].isoformat(), original["cutoff_utc"])
        with patch.object(anchors, "resolve_anchor", side_effect=AssertionError("must not refresh")):
            self.assertEqual(anchors.select_anchors(self.spec, path), original)
        self.assertEqual(original["cutoff_utc"], original["selected_at_utc"])

    def test_changed_cutoff_or_repository_cannot_overwrite_selection(self):
        path = self.selection()
        before = path.read_bytes()
        with self.assertRaises(BatchError):
            anchors.select_anchors(self.spec, path, "2026-10-30T00:00:00Z")
        self.spec["tasks"][0]["repository_url"] = "https://example.invalid/other"
        with self.assertRaises(BatchError):
            anchors.select_anchors(self.spec, path, self.cutoff)
        self.assertEqual(path.read_bytes(), before)

    def test_freeze_uses_selected_sha_and_archives_selection_without_modifying_template(self):
        path = self.selection()
        template = Path(self.spec["tasks"][0]["config"])
        before = template.read_bytes()
        plan = freeze(self.spec, self.root / "frozen", anchors=path)
        task = plan["tasks"][0]
        self.assertEqual(task["anchor_sha"], self.item["anchor_sha"])
        self.assertEqual(task["anchor_selection"]["cutoff_utc"], self.cutoff)
        snapshot = self.root / "snapshot"
        unpack(self.root / "frozen/inputs.tar.gz", snapshot, self.root / "frozen/archive-inventory.json")
        self.assertEqual((snapshot / "anchor-selection.json").read_bytes(), path.read_bytes())
        config = json.loads((snapshot / "tasks/project-0/inputs/config.json").read_text())
        self.assertEqual(config["anchor_sha"], self.item["anchor_sha"])
        self.assertEqual(template.read_bytes(), before)
        self.assertEqual(freeze(self.spec, self.root / "frozen", anchors=path), plan)
        document = json.loads(path.read_text())
        document["repositories"][0]["anchor_sha"] = "d" * 40
        path.write_bytes(json_bytes(document))
        with self.assertRaisesRegex(BatchError, "new batch_id"):
            freeze(self.spec, self.root / "frozen", anchors=path)

    def test_selection_rejects_missing_mismatched_duplicate_or_future_records(self):
        path = self.selection()
        original = json.loads(path.read_text())
        for change in ("missing", "url", "duplicate", "date", "sha"):
            document = json.loads(json.dumps(original))
            item = document["repositories"][0]
            if change == "missing":
                item["project_id"] = "other"
            if change == "url":
                item["repository_url"] = "https://example.invalid/other"
            if change == "duplicate":
                document["repositories"].append(dict(item))
            if change == "date":
                item["anchor_committer_date_utc"] = "2026-11-01T00:00:00Z"
            if change == "sha":
                item["anchor_sha"] = "main"
            path.write_bytes(json_bytes(document))
            with self.subTest(change=change), self.assertRaises(BatchError):
                freeze(self.spec, self.root / f"bad-{change}", anchors=path)

    def test_failed_lookup_leaves_no_partial_selection(self):
        path = self.root / "anchors.json"
        with patch.object(anchors, "resolve_anchor", side_effect=BatchError("network")):
            with self.assertRaises(BatchError):
                anchors.select_anchors(self.spec, path, self.cutoff)
        self.assertFalse(path.exists())

    def test_cli_selects_without_local_keys_and_start_requires_selection(self):
        (self.root / "key.pem").unlink()
        with patch.object(anchors, "resolve_anchor", return_value=self.item), redirect_stdout(io.StringIO()):
            self.assertEqual(main(["batch", "select-anchors", "--spec", str(self.root / "batch.json"),
                                   "--destination", str(self.root / "anchors.json"), "--cutoff", self.cutoff]), 0)
        with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
            main(["batch", "start", "--spec", str(self.root / "batch.json")])

    def test_real_git_metadata_deepening_ignores_side_branch_and_removes_temporary_store(self):
        git = GitFixture(self.root / "target")
        git.run("config", "uploadpack.allowFilter", "true")
        git.write("source.py", "data = 'source must not be downloaded'\n")
        git.commit("2026-10-20T00:00:00Z")
        git.run("checkout", "-b", "feature")
        git.write("feature.py", "feature = True\n")
        git.commit("2026-10-30T00:00:00Z")
        git.run("checkout", "main")
        git.write("main.py", "main = True\n")
        expected = git.commit("2026-10-25T00:00:00Z")
        git.run("merge", "--no-ff", "feature", "-m", "Merge", date="2026-11-01T00:00:00Z")
        observed = git.run("rev-parse", "HEAD")
        original = anchors._git
        stores = set()
        def local_git(repository, *args):
            stores.add(repository)
            local_args = tuple(git.repository.as_uri() if arg == self.item["repository_url"] else arg for arg in args)
            result = original(repository, *local_args)
            if args[0] == "log":
                types = original(repository, "cat-file", "--batch-all-objects", "--batch-check=%(objecttype)").splitlines()
                self.assertEqual(set(types), {"commit"})
            return result
        with patch.object(anchors, "_git", side_effect=local_git):
            selected = anchors.resolve_anchor(self.item["repository_url"], anchors.utc_timestamp(self.cutoff))
        self.assertEqual(selected["anchor_sha"], expected)
        self.assertEqual(selected["observed_head_sha"], observed)
        self.assertEqual(selected["branch"], "refs/heads/main")
        self.assertTrue(all(not path.exists() for path in stores))
        with patch.object(anchors, "_git", side_effect=local_git), self.assertRaisesRegex(BatchError, "no commit"):
            anchors.resolve_anchor(self.item["repository_url"], datetime(1990, 1, 1, tzinfo=timezone.utc))
