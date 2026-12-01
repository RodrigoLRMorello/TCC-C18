"""Evidence persistence tests; report contents here are illustrative fixtures."""

from __future__ import annotations

from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT

import json
import os
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from mutation_analysis.artifacts import (
    ImmutableArtifactError,
    write_file_once,
    write_immutable_bytes,
    write_json_once,
    write_report_projection,
)
from mutation_analysis.paths import PathValidationError


class ArtifactTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.root = self.directory / "output" / "example"

    def test_artifacts_publish_without_windows_reparse_constants(self) -> None:
        # POSIX stat has no IO_REPARSE_TAG_MOUNT_POINT constant.
        with patch("mutation_analysis.evidence.paths.stat", SimpleNamespace()):
            destination = write_json_once(self.root, "input.json", {"platform": "posix"})
        self.assertEqual(json.loads(destination.read_text(encoding="utf-8")),
                         {"platform": "posix"})

    def test_second_write_preserves_original_bytes(self) -> None:
        for relative_path in (
            "project.lock.json", "native/stdout.log",
            "runs/full/development/rep-1/input.json",
        ):
            with self.subTest(path=relative_path):
                destination = write_immutable_bytes(self.root, relative_path, b"first")
                with self.assertRaises(ImmutableArtifactError):
                    write_immutable_bytes(self.root, relative_path, b"second")
                self.assertEqual(destination.read_bytes(), b"first")
                self.assertEqual(list(destination.parent.glob("*.tmp")), [])

    def test_json_is_sorted_utf8_and_written_once(self) -> None:
        destination = write_json_once(self.root, "input.json", {"z": None, "a": "mutação"})
        expected = '{\n  "a": "mutação",\n  "z": null\n}\n'.encode("utf-8")
        self.assertEqual(destination.read_bytes(), expected)
        with self.assertRaises(ImmutableArtifactError):
            write_json_once(self.root, "input.json", {"a": "changed"})
        self.assertEqual(destination.read_bytes(), expected)
        with self.assertRaises(ValueError):
            write_json_once(self.root, "invalid.json", {"score": float("nan")})
        self.assertFalse((self.root / "invalid.json").exists())

    def test_native_file_is_an_independent_copy(self) -> None:
        source = self.directory / "native.xml"
        source.write_bytes(b"original native output")
        destination = write_file_once(self.root, "native/report.xml", source)
        source.write_bytes(b"changed source")
        self.assertEqual(destination.read_bytes(), b"original native output")
        with self.assertRaises(ImmutableArtifactError):
            write_file_once(self.root, "native/report.xml", source)
        for source_path in (self.directory, self.directory / "missing"):
            with self.assertRaises(ValueError):
                write_file_once(self.root, "native/invalid", source_path)

    def test_concurrent_publication_has_one_winner_and_no_partial_artifact(self) -> None:
        self.root.mkdir(parents=True)
        contents = (b"a" * 200000, b"b" * 200000)

        def publish(content: bytes) -> bool:
            try:
                write_immutable_bytes(self.root, "native.bin", content)
                return True
            except ImmutableArtifactError:
                return False

        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(publish, contents))
        self.assertEqual(outcomes.count(True), 1)
        self.assertIn((self.root / "native.bin").read_bytes(), contents)
        self.assertEqual(list(self.root.glob("*.tmp")), [])

    def test_failed_publication_leaves_no_destination_or_temporary_file(self) -> None:
        with patch("mutation_analysis.evidence.artifacts.os.link", side_effect=OSError("failed link")):
            with self.assertRaises(OSError):
                write_immutable_bytes(self.root, "native.bin", b"evidence")
        self.assertFalse((self.root / "native.bin").exists())
        self.assertEqual(list(self.root.iterdir()), [])

    def test_traversal_absolute_and_nonportable_paths_fail_for_every_writer(self) -> None:
        source = self.directory / "source.log"
        source.write_bytes(b"log")
        for path in (
            "../outside", "native/../../outside", "/absolute", "C:/absolute",
            "native\\outside", "native//log", "./log", "", "log\x00",
            "NUL.txt", "log:stream",
        ):
            with self.subTest(path=path):
                for writer in (
                    lambda: write_immutable_bytes(self.root, path, b"bytes"),
                    lambda: write_json_once(self.root, path, {}),
                    lambda: write_file_once(self.root, path, source),
                    lambda: write_report_projection(self.root, path, {}),
                ):
                    with self.assertRaises(PathValidationError):
                        writer()
        self.assertFalse(self.root.exists())

    def test_symlink_guard_rejects_leaf_parent_and_root(self) -> None:
        # Windows may deny symlink creation; exercise each position at the I/O boundary.
        for relative in ("native", "native/file.log", "."):
            target = self.root / relative
            original = Path.is_symlink

            def is_symlink(candidate: Path) -> bool:
                return candidate == target or original(candidate)

            with self.subTest(link=relative), patch.object(Path, "is_symlink", is_symlink):
                with self.assertRaises(PathValidationError):
                    write_immutable_bytes(self.root, "native/file.log", b"evidence")
                if relative == ".":
                    with self.assertRaises(PathValidationError):
                        write_report_projection(self.root, "report.json", {})

    def test_source_symlink_is_rejected(self) -> None:
        source = self.directory / "source.log"
        source.write_bytes(b"evidence")
        with patch.object(Path, "is_symlink", return_value=True):
            with self.assertRaises(ValueError):
                write_file_once(self.root, "native/source.log", source)

    def test_real_directory_link_cannot_write_outside_root(self) -> None:
        self.root.mkdir(parents=True)
        outside = self.directory / "outside"
        outside.mkdir()
        link = self.root / "native"
        if os.name == "nt":
            subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(link), str(outside)],
                check=True, capture_output=True, timeout=30,
            )
        else:
            link.symlink_to(outside, target_is_directory=True)
        try:
            with self.assertRaises(PathValidationError):
                write_immutable_bytes(self.root, "native/log.txt", b"escape")
            self.assertEqual(list(outside.iterdir()), [])
        finally:
            if os.name == "nt":
                link.rmdir()
            else:
                link.unlink()

    def test_only_root_reports_are_rebuildable(self) -> None:
        for path in ("input.json", "native/stdout.log", "project.lock.json", "nested/report.json",
                     "nested/summary.json"):
            with self.assertRaises(ValueError):
                write_report_projection(self.root, path, {})
        for path in ("report.json", "report.md", "summary.json"):
            with self.assertRaises(ValueError):
                write_immutable_bytes(self.root, path, b"evidence")
        with self.assertRaises(ValueError):
            write_report_projection(self.root, "report.json", "not a JSON object")
        with self.assertRaises(ValueError):
            write_report_projection(self.root, "report.md", {})
        with self.assertRaises(ValueError):
            write_report_projection(self.root, "summary.json", "not a JSON object")
        summary = write_report_projection(self.root, "summary.json", {"execution_state": "complete"})
        write_report_projection(self.root, "summary.json", {"execution_state": "complete", "schema_version": 1})
        self.assertEqual(json.loads(summary.read_text()), {"execution_state": "complete", "schema_version": 1})

    def test_reports_rebuild_from_preserved_inputs_without_changing_logs(self) -> None:
        input_path = write_json_once(
            self.root, "runs/full/development/rep-1/input.json", {"window": "full"},
        )
        log_path = write_immutable_bytes(
            self.root, "native/stdout.log", b"illustrative fixture log",
        )
        originals = {path: path.read_bytes() for path in (input_path, log_path)}

        def rebuild() -> tuple[Path, Path]:
            data = json.loads(input_path.read_text(encoding="utf-8"))
            return (
                write_report_projection(self.root, "report.json", {"mode": "development", **data}),
                write_report_projection(
                    self.root, "report.md", f"Illustrative window: {data['window']}\n",
                ),
            )

        reports = rebuild()
        expected = [report.read_bytes() for report in reports]
        for report in reports:
            report.write_bytes(b"outdated projection")
        self.assertEqual([report.read_bytes() for report in rebuild()], expected)
        self.assertEqual({path: path.read_bytes() for path in originals}, originals)


if __name__ == "__main__":
    unittest.main()
