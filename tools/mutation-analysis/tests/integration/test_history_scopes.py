from __future__ import annotations

from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT

from support.history_scopes import GitFixture

import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from mutation_analysis.cli import main
from mutation_analysis.history_scopes import (
    AmbiguousLineageError, HistoryScopesError, ShallowRepositoryError,
    TemporalScopes, _GitRepository, _history_records, _raw_changes,
    build_temporal_scopes, scopes_document,
    subtract_calendar_months, validate_checkout,
)




class HistoryScopesTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.git = GitFixture(self.root)

    def scopes(self, sha: str, language: str = "python", roots: tuple[str, ...] = (".",),
               excluded: tuple[str, ...] = ()) -> TemporalScopes:
        return build_temporal_scopes(self.git.repository, sha, roots, excluded, language)

    def test_real_history_rename_copy_skew_permissions_exact_cutoff_and_nesting(self) -> None:
        for path in ("old.py", "legacy.py", "copy-source.py", "skew.py", "removed.py"):
            self.git.write(path, f"value = {path!r}\n")
        self.git.write("Only.java", "class Only {}\n")
        original = self.git.commit("2024-01-01T00:00:00Z")
        self.git.write("skew.py", "value = 1\n")
        recent = self.git.commit("2026-02-01T00:00:00Z")
        self.git.write("skew.py", "value = 2\n")
        nearest = self.git.commit("2025-01-01T00:00:00Z")
        self.git.write("copy.py", "value = 'copy-source.py'\n")
        copied = self.git.commit("2025-11-01T00:00:00Z")
        self.git.run("mv", "legacy.py", "renamed.py")
        renamed = self.git.commit("2025-12-31T23:30:00Z")
        self.git.run("update-index", "--chmod=+x", "old.py")
        permission = self.git.commit("2026-02-02T00:00:00Z", stage=False)
        self.git.run("rm", "removed.py")
        sha = self.git.commit("2026-03-31T20:30:00-03:00")
        result = self.scopes(sha)
        full = set(result.source_paths("full"))
        self.assertEqual(full, {"old.py", "renamed.py", "copy-source.py", "skew.py", "copy.py"})
        sets = [set(result.source_paths(window)) for window in ("3", "6", "9", "12", "full")]
        self.assertTrue(all(left <= right for left, right in zip(sets, sets[1:])))
        self.assertEqual(sets[0], {"renamed.py", "skew.py"})
        self.assertIn("copy.py", sets[1])
        full_evidence = {item.source_path: item for item in result.scopes["full"]}
        three = {item.source_path: item for item in result.scopes["3"]}
        self.assertEqual(full_evidence["skew.py"].evidence_commit_sha, nearest)
        self.assertEqual(three["skew.py"].evidence_commit_sha, recent)
        self.assertEqual(full_evidence["copy.py"].evidence_commit_sha, copied)
        self.assertEqual(full_evidence["old.py"].evidence_commit_sha, original)
        self.assertNotEqual(full_evidence["old.py"].evidence_commit_sha, permission)
        self.assertEqual(three["renamed.py"].evidence_commit_sha, renamed)
        self.assertEqual(three["renamed.py"].evidence_committer_date_utc,
                         datetime(2025, 12, 31, 23, 30, tzinfo=timezone.utc))
        self.assertEqual(three["skew.py"].evidence_first_parent_distance, 5)
        document = scopes_document("fixture", result)
        self.assertEqual(document, scopes_document("fixture", self.scopes(sha)))
        for window in document["windows"].values():
            for item in window["files"]:
                self.assertEqual(len(item["evidence_commit_sha"]), 40)
                self.assertTrue(item["evidence_committer_date_utc"].endswith("Z"))
                self.assertGreaterEqual(item["evidence_first_parent_distance"], 0)

    def test_empty_windows_and_equal_windows_are_valid(self) -> None:
        self.git.write("source.py", "x = 1\n")
        self.git.commit("2020-01-01T00:00:00Z")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        result = self.scopes(sha)
        for window in ("3", "6", "9", "12"):
            self.assertEqual(result.source_paths(window), ())
            self.assertEqual(scopes_document("fixture", result)["windows"][window]["files"], [])
        self.git.write("source.py", "x = 2\n")
        sha = self.git.commit("2026-01-02T00:00:00Z")
        result = self.scopes(sha)
        self.assertEqual(result.source_paths("3"), result.source_paths("full"))
        self.assertEqual(self.scopes(sha, roots=("missing-production",)).source_paths("full"), ())

    def test_language_roots_and_exclusions_are_literal(self) -> None:
        for path in ("root.py", "src/a.py", "src/test.py", "src-more/b.py", "src/A.java"):
            self.git.write(path, "value\n")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        self.assertEqual(self.scopes(sha, roots=("src",), excluded=("src/test.py",)).source_paths("full"),
                         ("src/a.py",))
        self.assertEqual(self.scopes(sha, language="java").source_paths("full"), ("src/A.java",))
        for roots in (("../outside",), ("src/*",), ()):
            with self.assertRaises(ValueError):
                self.scopes(sha, roots=roots)
        with self.assertRaises(HistoryScopesError):
            self.scopes(sha, language="ruby")

    def test_first_parent_uses_merge_event_and_never_side_branch_date(self) -> None:
        self.git.write("base.py", "base = 1\n")
        self.git.commit("2020-01-01T00:00:00Z")
        self.git.run("checkout", "-b", "topic")
        self.git.write("side.py", "side = 1\n")
        self.git.commit("2026-01-01T00:00:00Z")
        self.git.run("checkout", "main")
        self.git.run("merge", "--no-ff", "topic", "-m", "Fixture merge",
                     date="2026-02-01T00:00:00Z")
        merged = self.git.run("rev-parse", "HEAD")
        sha = self.git.commit("2026-03-01T00:00:00Z")
        evidence = next(item for item in self.scopes(sha).scopes["3"] if item.source_path == "side.py")
        self.assertEqual(evidence.evidence_commit_sha, merged)
        self.assertEqual(evidence.evidence_first_parent_distance, 1)

    def test_equal_copy_sources_start_the_same_destination_lineage(self) -> None:
        self.git.write("a.py", "same = 1\n")
        self.git.write("b.py", "same = 1\n")
        self.git.commit("2020-01-01T00:00:00Z")
        self.git.write("c.py", "same = 1\n")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        result = self.scopes(sha)
        copied = next(item for item in result.scopes["full"] if item.source_path == "c.py")
        self.assertEqual(copied.evidence_commit_sha, sha)
        self.assertEqual(result.source_paths("3"), ("c.py",))

    def test_empty_files_are_additions_even_when_another_empty_file_is_removed(self) -> None:
        self.git.write("a.py", "")
        self.git.write("b.py", "")
        self.git.commit("2020-01-01T00:00:00Z")
        self.git.run("rm", "a.py")
        self.git.write("c.py", "")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        result = self.scopes(sha)
        self.assertEqual(result.source_paths("3"), ("c.py",))
        copied = next(item for item in result.scopes["full"] if item.source_path == "c.py")
        self.assertEqual((copied.evidence_commit_sha, copied.source_loc), (sha, 0))

    def test_rename_tied_with_a_kept_copy_source_blocks(self) -> None:
        for path in ("a.py", "b.py"):
            self.git.write(path, "same = 1\n")
        self.git.commit("2020-01-01T00:00:00Z")
        self.git.run("mv", "a.py", "c.py")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        with self.assertRaises(AmbiguousLineageError):
            self.scopes(sha)

    def test_nonidentical_rename_with_equal_similarity_sources_blocks(self) -> None:
        original = "".join(f"value_{index} = {index}\n" for index in range(30))
        for path in ("a.py", "b.py"):
            self.git.write(path, original)
        self.git.commit("2020-01-01T00:00:00Z")
        self.git.run("mv", "a.py", "c.py")
        self.git.write("c.py", original + "another = 100\n")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        with self.assertRaises(AmbiguousLineageError):
            self.scopes(sha)

    def test_copy_never_inherits_a_source_modification_inside_the_window(self) -> None:
        self.git.write("a.py", "same = 1\n")
        self.git.commit("2026-01-01T00:00:00Z")
        self.git.write("c.py", "same = 1\n")
        copied = self.git.commit("2020-01-01T00:00:00Z")
        sha = self.git.commit("2026-02-01T00:00:00Z")
        result = self.scopes(sha)
        self.assertEqual(result.source_paths("3"), ("a.py",))
        evidence = next(item for item in result.scopes["full"] if item.source_path == "c.py")
        self.assertEqual(evidence.evidence_commit_sha, copied)

    def test_partial_clone_blocks_without_network_fetch(self) -> None:
        self.git.write("a.py", "value = 1\n")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        self.git.run("config", "remote.origin.promisor", "true")
        with self.assertRaisesRegex(HistoryScopesError, "partial clone"):
            self.scopes(sha)

    def test_git_queries_allow_five_minutes_and_still_report_timeout(self) -> None:
        repository = _GitRepository(self.git.repository)

        def slow_query(argv, **kwargs):
            self.assertEqual(kwargs["timeout"], 300)
            return subprocess.CompletedProcess(argv, 0, b"history", b"")

        with patch("mutation_analysis.history.git.subprocess.run", side_effect=slow_query):
            self.assertEqual(repository._run("log", "--first-parent"), b"history")
        with patch("mutation_analysis.history.git.subprocess.run",
                   side_effect=subprocess.TimeoutExpired(["git", "log"], 300)):
            with self.assertRaisesRegex(HistoryScopesError, "timed out"):
                repository._run("log", "--first-parent")

    def test_host_git_configuration_and_repository_variables_do_not_change_scopes(self) -> None:
        self.git.write("a.py", "value = 1\n")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        expected = scopes_document("fixture", self.scopes(sha))
        global_config = self.root / "global.gitconfig"
        global_config.write_text("[log]\n\tshowRoot = false\n\tshowSignature = true\n",
                                 encoding="utf-8")
        with patch.dict(os.environ, {
            "GIT_CONFIG_GLOBAL": str(global_config), "GIT_DIR": str(self.root / "absent"),
            "GIT_WORK_TREE": str(self.root / "other"), "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "log.showRoot", "GIT_CONFIG_VALUE_0": "false",
        }):
            self.assertEqual(scopes_document("fixture", self.scopes(sha)), expected)

    def test_skipped_detection_blocks_even_when_git_exits_zero(self) -> None:
        self.git.write("a.py", "value = 1\n")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        native_run = subprocess.run

        def warning(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess:
            result = native_run(argv, **kwargs)
            if "--raw" in argv:
                return subprocess.CompletedProcess(argv, 0, result.stdout,
                                                   b"warning: rename detection was skipped")
            return result

        with patch("mutation_analysis.history.git.subprocess.run", side_effect=warning):
            with self.assertRaisesRegex(HistoryScopesError, "skipped"):
                self.scopes(sha)

    def test_raw_diff_parser_consumes_paths_by_position_and_rejects_truncation(self) -> None:
        metadata = b":100644 100644 " + b"1" * 40 + b" " + b"2" * 40 + b" R90\0"
        entry, = _raw_changes(metadata + b"old name.py\0new name.py\0")
        self.assertEqual((entry.old_path, entry.new_path), ("old name.py", "new name.py"))
        # The parser consumes the apparent header as a path; the Git metadata
        # path contract then rejects its control bytes rather than inventing a commit.
        with self.assertRaisesRegex(HistoryScopesError, "unsafe repository path"):
            _raw_changes(metadata + b"old.py\0\x01commit\x01new.py\0")
        for broken in (metadata, metadata + b"old.py\0", b":bad\0name.py\0",
                       metadata + b"old.py\0new.py"):
            with self.subTest(broken=broken), self.assertRaises(HistoryScopesError):
                _raw_changes(broken)
        with self.assertRaises(HistoryScopesError):
            _history_records(metadata + b"a.py\0b.py\0")

    def test_local_rename_limit_cannot_disable_similarity_detection(self) -> None:
        original = "".join(f"common_{index} = {index}\n" for index in range(30))
        for index in range(3):
            self.git.write(f"before-{index}.py", original + f"identity = {index}\n")
        self.git.commit("2020-01-01T00:00:00Z")
        self.git.run("config", "diff.renameLimit", "1")
        for index in range(3):
            self.git.run("mv", f"before-{index}.py", f"after-{index}.py")
            self.git.write(f"after-{index}.py", original + f"identity = {index}\nchanged = 1\n")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        repository = _GitRepository(self.git.repository)
        repository.ensure_complete_first_parent_history(sha, include_changes=True)
        changes = repository.diff_entries(self.git.run("rev-parse", "HEAD^"), sha)
        self.assertEqual([item.kind for item in changes], ["R", "R", "R"])

    def test_ambiguous_rename_blocks(self) -> None:
        self.git.write("a.py", "same = 1\n")
        self.git.write("b.py", "same = 1\n")
        self.git.commit("2020-01-01T00:00:00Z")
        self.git.run("mv", "a.py", "c.py")
        self.git.run("rm", "b.py")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        with self.assertRaises(AmbiguousLineageError):
            self.scopes(sha)

    def test_old_ambiguous_lineage_preserves_full_evidence(self) -> None:
        self.git.write("a.py", "same = 1\n")
        self.git.write("b.py", "same = 1\n")
        self.git.commit("2020-01-01T00:00:00Z")
        self.git.run("mv", "a.py", "c.py")
        self.git.run("rm", "b.py")
        renamed = self.git.commit("2021-01-01T00:00:00Z")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        result = self.scopes(sha)
        self.assertEqual(result.source_paths("full"), ("c.py",))
        self.assertEqual(result.scopes["full"][0].evidence_commit_sha, renamed)
        self.assertEqual(result.source_paths("12"), ())

    def test_old_ambiguous_lineage_blocks_if_older_commit_has_recent_date(self) -> None:
        self.git.write("a.py", "same = 1\n")
        self.git.write("b.py", "same = 1\n")
        self.git.commit("2025-06-01T00:00:00Z")
        self.git.run("mv", "a.py", "c.py")
        self.git.run("rm", "b.py")
        self.git.commit("2021-01-01T00:00:00Z")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        with self.assertRaises(AmbiguousLineageError):
            self.scopes(sha)

    def test_old_ambiguous_lineage_keeps_newer_window_evidence(self) -> None:
        self.git.write("a.py", "same = 1\n")
        self.git.write("b.py", "same = 1\n")
        self.git.commit("2020-01-01T00:00:00Z")
        self.git.run("mv", "a.py", "c.py")
        self.git.run("rm", "b.py")
        self.git.commit("2021-01-01T00:00:00Z")
        self.git.write("c.py", "same = 2\n")
        recent = self.git.commit("2025-12-01T00:00:00Z")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        result = self.scopes(sha)
        self.assertEqual(result.scopes["full"][0].evidence_commit_sha, recent)
        self.assertEqual(result.scopes["3"][0].evidence_commit_sha, recent)

    def test_grafted_history_blocks(self) -> None:
        self.git.write("a.py", "a = 1\n")
        self.git.commit("2020-01-01T00:00:00Z")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        (self.git.repository / ".git/info/grafts").write_text(sha + "\n", encoding="utf-8")
        with self.assertRaisesRegex(HistoryScopesError, "grafted"):
            self.scopes(sha)

    def test_one_batch_checks_all_objects_without_duplicate_history_walk(self) -> None:
        self.git.write("a.py", "a = 1\n")
        self.git.commit("2020-01-01T00:00:00Z")
        self.git.commit("2025-01-01T00:00:00Z")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        native_run = subprocess.run
        with patch("mutation_analysis.history.git.subprocess.run", wraps=native_run) as run:
            result = self.scopes(sha)
        self.assertEqual(result.source_paths("full"), ("a.py",))
        object_checks = [call for call in run.call_args_list if "cat-file" in call.args[0]]
        history_walks = [call for call in run.call_args_list if "log" in call.args[0]]
        self.assertEqual(len(object_checks), 1)
        self.assertEqual(len(history_walks), 1)
        self.assertIn("--diff-merges=first-parent", history_walks[0].args[0])
        self.assertIn("--no-rename-empty", history_walks[0].args[0])
        self.assertFalse(any("diff-tree" in call.args[0] for call in run.call_args_list))
        self.assertEqual(len(object_checks[0].kwargs["input"].splitlines()), 3)

    def test_missing_object_is_rejected_even_after_a_successful_audit(self) -> None:
        self.git.write("a.py", "a = 1\n")
        ancestor = self.git.commit("2020-01-01T00:00:00Z")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        self.assertEqual(validate_checkout(self.git.repository, sha), sha)
        repository = _GitRepository(self.git.repository)
        history = repository._text("log", "--first-parent", "--format=%H%x09%P%x09%cI", sha)
        object_path = self.git.repository / ".git/objects" / ancestor[:2] / ancestor[2:]
        object_path.chmod(0o600)
        object_path.unlink()
        native_text = repository._text

        def captured_history(*arguments: str) -> str:
            return history if arguments[0] == "log" else native_text(*arguments)

        # Keep the earlier real log response while the native object audit sees
        # the missing object. git cat-file --batch-check exits zero for missing.
        with patch.object(repository, "_text", side_effect=captured_history):
            with self.assertRaises(HistoryScopesError):
                repository.ensure_complete_first_parent_history(sha)
        with self.assertRaises(HistoryScopesError):
            validate_checkout(self.git.repository, sha)

    def test_partial_wrong_type_reordered_and_extra_batch_records_block(self) -> None:
        self.git.write("a.py", "a = 1\n")
        parent = self.git.commit("2020-01-01T00:00:00Z")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        native_run = subprocess.run
        responses = (
            b"", f"{sha} commit\n".encode(),
            f"{sha} commit\n{parent} missing\n".encode(),
            f"{sha} commit\n{parent} blob\n".encode(),
            f"{parent} commit\n{sha} commit\n".encode(),
            f"{sha} commit\n{sha} commit\n".encode(),
            f"{sha} commit\n{parent} commit\n{parent} commit\n".encode(),
        )
        for response in responses:
            def altered_batch(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess:
                if "cat-file" in argv and any(arg.startswith("--batch-check") for arg in argv):
                    return subprocess.CompletedProcess(argv, 0, response, b"")
                return native_run(argv, **kwargs)

            with self.subTest(response=response), \
                    patch("mutation_analysis.history.git.subprocess.run", side_effect=altered_batch):
                with self.assertRaises(HistoryScopesError):
                    _GitRepository(self.git.repository).ensure_complete_first_parent_history(sha)

    def test_separate_checkout_audits_recheck_history_objects(self) -> None:
        self.git.write("a.py", "a = 1\n")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        native_run = subprocess.run
        with patch("mutation_analysis.history.git.subprocess.run", wraps=native_run) as run:
            self.assertEqual(validate_checkout(self.git.repository, sha), sha)
            self.assertEqual(validate_checkout(self.git.repository, sha), sha)
        checks = [call for call in run.call_args_list if "cat-file" in call.args[0]]
        self.assertEqual(len(checks), 2)

    def test_discontinuous_truncated_wrong_anchor_and_invalid_identity_logs_block(self) -> None:
        self.git.write("a.py", "a = 1\n")
        self.git.commit("2020-01-01T00:00:00Z")
        self.git.commit("2025-01-01T00:00:00Z")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        repository = _GitRepository(self.git.repository)
        rows = repository._text("log", "--first-parent", "--format=%H%x09%P%x09%cI", sha).splitlines()
        native_text = repository._text
        responses = (
            "\n".join((rows[0], rows[2])), "\n".join(rows[:-1]),
            "\n".join(rows[1:]), "\n".join(rows).replace(sha, "invalid", 1),
        )
        for response in responses:
            def altered_log(*arguments: str) -> str:
                return response if arguments[0] == "log" else native_text(*arguments)

            with self.subTest(response=response), patch.object(repository, "_text", side_effect=altered_log):
                with self.assertRaises(HistoryScopesError):
                    repository.ensure_complete_first_parent_history(sha)

    def test_shallow_dirty_untracked_and_divergent_checkouts_block(self) -> None:
        self.git.write("a.py", "a = 1\n")
        old = self.git.commit("2020-01-01T00:00:00Z")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        with self.assertRaisesRegex(HistoryScopesError, "diverges"):
            self.scopes(old)
        with self.assertRaisesRegex(HistoryScopesError, "complete"):
            self.scopes("HEAD")
        self.git.write("untracked", "data\n")
        with self.assertRaisesRegex(HistoryScopesError, "clean"):
            self.scopes(sha)
        (self.git.repository / "untracked").unlink()
        self.git.write("a.py", "a = 2\n")
        with self.assertRaisesRegex(HistoryScopesError, "clean"):
            self.scopes(sha)
        self.git.run("checkout", "--", "a.py")
        shallow = self.root / "shallow"
        subprocess.run(["git", "clone", "--no-local", "--depth=1",
                        "--config", "core.autocrlf=false", "--config", "core.eol=lf",
                        str(self.git.repository), str(shallow)],
                       check=True, shell=False, capture_output=True, timeout=30)
        with self.assertRaises(ShallowRepositoryError):
            build_temporal_scopes(shallow, sha, (".",), (), "python")

    def test_calendar_months_clamp_and_require_utc_aware_input(self) -> None:
        for year, day in ((2024, 29), (2026, 28)):
            result = subtract_calendar_months(datetime(year, 3, 31, tzinfo=timezone.utc), 1)
            self.assertEqual(result, datetime(year, 2, day, tzinfo=timezone.utc))
        with self.assertRaises(ValueError):
            subtract_calendar_months(datetime(2026, 1, 1), 3)
        for months in (-1, True, 1.5):
            with self.assertRaises(ValueError):
                subtract_calendar_months(datetime(2026, 1, 1, tzinfo=timezone.utc), months)

    def test_scopes_cli_writes_once_without_docker(self) -> None:
        self.git.write("a.py", "a = 1\n")
        sha = self.git.commit("2026-01-01T00:00:00Z")
        dockerfile = self.root / "Dockerfile"
        dockerfile.write_text("FROM scratch\n", encoding="utf-8")
        config = {
            "project_id": "fixture", "language": "python",
            "repository_path": str(self.git.repository), "anchor_sha": sha,
            "production_roots": ["."], "excluded_paths": [],
            "dockerfile": str(dockerfile), "build_context": str(self.root),
            "container_user": "65532:65532", "baseline_argv": ["python", "-m", "unittest"],
            "baseline_timeout_seconds": 30, "mutation_timeout_seconds": 30,
            "mutant_timeout_seconds": 10,
        }
        path = self.root / "project.json"
        path.write_text(json.dumps(config), encoding="utf-8")
        output = self.root / "output"
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["scopes", "--config", str(path), "--output", str(output)]), 0)
        document = json.loads((output / "fixture/scopes.json").read_text(encoding="utf-8"))
        self.assertEqual(document["anchor_sha"], sha)
        self.assertEqual(document["windows"]["3"]["files"][0]["source_path"], "a.py")


if __name__ == "__main__":
    unittest.main()
