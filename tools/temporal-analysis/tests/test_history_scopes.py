from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from temporal_analysis.csv_contracts import parse_csv_records, serialize_csv_records
from temporal_analysis.history_scopes import (
    AmbiguousLineageError,
    ScopeInvariantError,
    ShallowRepositoryError,
    build_temporal_scopes,
    inventory_production_files,
    subtract_calendar_months,
    temporal_scope_records,
)


JAVA_ROOT = "src/main/java"
PYTHON_ROOT = "src/main/python"
PRODUCTION_ROOTS = (JAVA_ROOT, PYTHON_ROOT)


@dataclass(frozen=True)
class HistoryFixture:
    repository: Path
    anchor_sha: str
    copy_sha: str
    merge_sha: str
    date_skew_newer_sha: str
    date_skew_nearer_sha: str
    permission_sha: str


class GitFixture:
    """Create a local Git fixture with only deterministic commit metadata."""

    def __init__(self, root: Path) -> None:
        self.repository = root / "repository"
        self.repository.mkdir(parents=True)
        self.run("init")
        self.run("branch", "-M", "main")
        self.run("config", "user.name", "Temporal Fixture")
        self.run("config", "user.email", "temporal-fixture@example.invalid")
        self.run("config", "core.fileMode", "true")

    def run(self, *arguments: str, date: str | None = None) -> str:
        environment = os.environ.copy()
        if date is not None:
            environment["GIT_AUTHOR_DATE"] = date
            environment["GIT_COMMITTER_DATE"] = date
        completed = subprocess.run(
            ["git", "-C", str(self.repository), *arguments],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=environment,
        )
        if completed.returncode != 0:
            self.fail(arguments, completed.stderr)
        return completed.stdout.strip()

    def write(self, path: str, content: str) -> None:
        destination = self.repository / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content, encoding="utf-8", newline="\n")

    def commit(self, message: str, date: str, *, stage: bool = True) -> str:
        if stage:
            self.run("add", "--all")
        self.run("commit", "-m", message, date=date)
        return self.run("rev-parse", "HEAD")

    @staticmethod
    def fail(arguments: tuple[str, ...], stderr: str) -> None:
        raise AssertionError(f"Git fixture command failed: {arguments!r}: {stderr}")


class HistoryScopesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.fixture = self._create_history_fixture(Path(self.temporary_directory.name))

    def test_inventory_and_scopes_preserve_git_lineage_and_evidence(self) -> None:
        result = build_temporal_scopes(
            self.fixture.repository,
            self.fixture.anchor_sha,
            PRODUCTION_ROOTS,
            (),
        )
        inventory = inventory_production_files(
            self.fixture.repository,
            self.fixture.anchor_sha,
            PRODUCTION_ROOTS,
            (),
        )
        paths_by_window = {
            window: set(result.source_paths(window))
            for window in ("full", "3", "6", "9", "12")
        }

        self.assertEqual(
            [item.source_path for item in inventory],
            sorted(item.source_path for item in inventory),
        )
        self.assertNotIn(f"{JAVA_ROOT}/Removed.java", paths_by_window["full"])
        self.assertIn(f"{JAVA_ROOT}/Copied.java", paths_by_window["6"])
        self.assertNotIn(f"{JAVA_ROOT}/Copied.java", paths_by_window["3"])
        self.assertIn(f"{JAVA_ROOT}/Old.java", paths_by_window["9"])
        self.assertNotIn(f"{JAVA_ROOT}/Old.java", paths_by_window["6"])
        self.assertIn(f"{JAVA_ROOT}/BranchOnly.java", paths_by_window["3"])
        self.assertIn(f"{PYTHON_ROOT}/Permission.py", paths_by_window["full"])

        self.assertTrue(paths_by_window["3"] <= paths_by_window["6"])
        self.assertTrue(paths_by_window["6"] <= paths_by_window["9"])
        self.assertTrue(paths_by_window["9"] <= paths_by_window["12"])
        self.assertTrue(paths_by_window["12"] <= paths_by_window["full"])
        self.assertTrue(any(paths_by_window[window] < paths_by_window["full"] for window in ("3", "6", "9", "12")))

        full_by_path = {item.source_path: item for item in result.scopes["full"]}
        six_month_by_path = {item.source_path: item for item in result.scopes["6"]}
        self.assertEqual(
            full_by_path[f"{JAVA_ROOT}/Copied.java"].evidence_commit_sha,
            self.fixture.copy_sha,
        )
        self.assertEqual(
            full_by_path[f"{JAVA_ROOT}/BranchOnly.java"].evidence_commit_sha,
            self.fixture.merge_sha,
        )
        self.assertEqual(
            full_by_path[f"{JAVA_ROOT}/DateSkew.java"].evidence_commit_sha,
            self.fixture.date_skew_nearer_sha,
        )
        self.assertEqual(
            six_month_by_path[f"{JAVA_ROOT}/DateSkew.java"].evidence_commit_sha,
            self.fixture.date_skew_newer_sha,
        )
        self.assertNotEqual(
            full_by_path[f"{PYTHON_ROOT}/Permission.py"].evidence_commit_sha,
            self.fixture.permission_sha,
        )

    def test_records_use_inclusive_utc_cutoffs_and_csv_contract_without_author_dates(self) -> None:
        result = build_temporal_scopes(
            self.fixture.repository,
            self.fixture.anchor_sha,
            PRODUCTION_ROOTS,
            (),
        )
        records = temporal_scope_records("java-general", result)
        parsed = parse_csv_records(
            serialize_csv_records("temporal-scopes", records),
            "temporal-scopes",
        )
        by_window_and_path = {
            (record["window"], record["source_path"]): record for record in parsed
        }

        cutoff_record = by_window_and_path[("3", f"{JAVA_ROOT}/Renamed.java")]
        self.assertEqual(
            cutoff_record["evidence_committer_date_utc"],
            cutoff_record["cutoff_utc"],
        )
        self.assertIsNone(by_window_and_path[("full", f"{JAVA_ROOT}/Anchor.java")]["cutoff_utc"])
        self.assertTrue(
            all("author_date" not in record for record in records),
        )

    def test_calendar_cutoffs_clamp_at_end_of_month_in_utc(self) -> None:
        march = datetime(2026, 3, 31, 23, 30, tzinfo=timezone.utc)
        leap_year_march = datetime(2024, 3, 31, 1, 2, 3, tzinfo=timezone.utc)

        self.assertEqual(
            subtract_calendar_months(march, 1),
            datetime(2026, 2, 28, 23, 30, tzinfo=timezone.utc),
        )
        self.assertEqual(
            subtract_calendar_months(leap_year_march, 1),
            datetime(2024, 2, 29, 1, 2, 3, tzinfo=timezone.utc),
        )

    def test_shallow_history_is_rejected(self) -> None:
        shallow = Path(self.temporary_directory.name) / "shallow"
        completed = subprocess.run(
            [
                "git",
                "clone",
                "--no-local",
                "--depth=1",
                str(self.fixture.repository),
                str(shallow),
            ],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)

        with self.assertRaises(ShallowRepositoryError):
            build_temporal_scopes(shallow, "HEAD", PRODUCTION_ROOTS, ())

    def test_ambiguous_exact_copy_origin_is_rejected(self) -> None:
        root = Path(self.temporary_directory.name) / "ambiguous"
        fixture = GitFixture(root)
        fixture.write(f"{JAVA_ROOT}/First.java", "class Same {}\n")
        fixture.write(f"{JAVA_ROOT}/Second.java", "class Same {}\n")
        fixture.commit("Create identical sources", "2025-12-01T12:00:00+00:00")
        fixture.write(f"{JAVA_ROOT}/Third.java", "class Same {}\n")
        anchor = fixture.commit("Copy ambiguous source", "2026-03-31T12:00:00+00:00")

        with self.assertRaises(AmbiguousLineageError):
            build_temporal_scopes(fixture.repository, anchor, (JAVA_ROOT,), ())

    def test_undifferentiated_restricted_scopes_are_rejected(self) -> None:
        root = Path(self.temporary_directory.name) / "undifferentiated"
        fixture = GitFixture(root)
        fixture.write(f"{JAVA_ROOT}/Only.java", "class Only {}\n")
        anchor = fixture.commit("Create only source", "2026-03-31T12:00:00+00:00")

        with self.assertRaises(ScopeInvariantError):
            build_temporal_scopes(fixture.repository, anchor, (JAVA_ROOT,), ())

    @staticmethod
    def _create_history_fixture(root: Path) -> HistoryFixture:
        fixture = GitFixture(root)
        fixture.write(f"{JAVA_ROOT}/Old.java", "class Old { int value() { return 0; } }\n")
        fixture.write(f"{JAVA_ROOT}/Legacy.java", "class Legacy {}\n")
        fixture.write(f"{JAVA_ROOT}/CopySource.java", "class CopySource {}\n")
        fixture.write(f"{JAVA_ROOT}/DateSkew.java", "class DateSkew { int value() { return 0; } }\n")
        fixture.write(f"{JAVA_ROOT}/Removed.java", "class Removed {}\n")
        fixture.write(f"{PYTHON_ROOT}/Permission.py", "def permission():\n    return 1\n")
        fixture.write("src/test/java/ExampleTest.java", "class ExampleTest {}\n")
        fixture.commit("Create initial sources", "2025-01-31T23:30:00+00:00")

        fixture.write(f"{JAVA_ROOT}/DateSkew.java", "class DateSkew { int value() { return 1; } }\n")
        date_skew_newer_sha = fixture.commit("Modify date skew later", "2025-10-15T12:00:00+00:00")
        fixture.write(f"{JAVA_ROOT}/DateSkew.java", "class DateSkew { int value() { return 2; } }\n")
        date_skew_nearer_sha = fixture.commit("Modify date skew earlier", "2025-05-01T12:00:00+00:00")

        fixture.write(f"{JAVA_ROOT}/Old.java", "class Old { int value() { return 1; } }\n")
        fixture.commit("Modify at nine-month cutoff", "2025-06-30T23:30:00+00:00")
        fixture.write(f"{JAVA_ROOT}/Copied.java", "class CopySource {}\n")
        copy_sha = fixture.commit("Copy source file", "2025-10-31T12:00:00+00:00")
        fixture.run("mv", f"{JAVA_ROOT}/Legacy.java", f"{JAVA_ROOT}/Renamed.java")
        fixture.commit("Rename at three-month cutoff", "2025-12-31T23:30:00+00:00")
        fixture.run("update-index", "--chmod=+x", f"{PYTHON_ROOT}/Permission.py")
        permission_sha = fixture.commit(
            "Change permission only",
            "2026-01-15T12:00:00+00:00",
            stage=False,
        )
        fixture.run("rm", f"{JAVA_ROOT}/Removed.java")
        fixture.commit("Remove old source", "2026-01-20T12:00:00+00:00")

        fixture.run("branch", "topic")
        fixture.write(f"{JAVA_ROOT}/Current.java", "class Current {}\n")
        fixture.commit("Add current main source", "2026-02-15T12:00:00+00:00")
        fixture.run("checkout", "topic")
        fixture.write(f"{JAVA_ROOT}/BranchOnly.java", "class BranchOnly {}\n")
        fixture.commit("Add branch source", "2026-02-10T12:00:00+00:00")
        fixture.run("checkout", "main")
        fixture.run("merge", "--no-ff", "topic", "-m", "Merge topic", date="2026-03-01T12:00:00+00:00")
        merge_sha = fixture.run("rev-parse", "HEAD")
        fixture.write(f"{JAVA_ROOT}/Anchor.java", "class Anchor {}\n")
        anchor_sha = fixture.commit("Create anchor source", "2026-03-31T23:30:00+00:00")

        return HistoryFixture(
            repository=fixture.repository,
            anchor_sha=anchor_sha,
            copy_sha=copy_sha,
            merge_sha=merge_sha,
            date_skew_newer_sha=date_skew_newer_sha,
            date_skew_nearer_sha=date_skew_nearer_sha,
            permission_sha=permission_sha,
        )
