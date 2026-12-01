"""Archive integrity, deterministic serialization and extraction boundaries."""

from __future__ import annotations

import io
import tarfile
import tempfile
import unittest
from pathlib import Path

from mutation_analysis.reproducibility.archive import check_archive, create_archive
from mutation_analysis.reproducibility.manifest import PackageError, inventory, tree_sources


class PackageArchiveTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        source = self.root / "source"
        source.mkdir()
        (source / "data.bin").write_bytes(b"native\x00bytes\r\n")
        (source / "empty").mkdir()
        script = source / "runner.sh"
        script.write_bytes(b"#!/bin/sh\nexit 0\n")
        script.chmod(0o755)
        self.sources = tree_sources(source)

    def test_deterministic_bytes_restore_files_empty_directories_and_modes(self):
        first, second = self.root / "first.tar.gz", self.root / "second.tar.gz"
        records = create_archive(first, self.sources)
        create_archive(second, self.sources)
        self.assertEqual(first.read_bytes(), second.read_bytes())
        destination = self.root / "restored"
        check_archive(first, records, destination)
        self.assertEqual(inventory(tree_sources(destination)), records)

    def test_duplicate_unlisted_members_links_and_traversal_are_rejected(self):
        for name, link, duplicate in (("../escape", False, False), ("/escape", False, False),
                                      ("data.bin", True, False), ("data.bin", False, True)):
            with self.subTest(name=name, link=link, duplicate=duplicate):
                archive = self.root / "malformed.tar.gz"
                with tarfile.open(archive, "w:gz") as stream:
                    entry = tarfile.TarInfo(name)
                    entry.mode = 0o644
                    if link:
                        entry.type, entry.linkname = tarfile.SYMTYPE, "../../outside"
                    else:
                        entry.size = len(self.sources["data.bin"].read_bytes())
                    data = self.sources["data.bin"].read_bytes()
                    stream.addfile(entry, None if link else io.BytesIO(data))
                    if duplicate:
                        stream.addfile(entry, io.BytesIO(data))
                records = inventory({"data.bin": self.sources["data.bin"]})
                with self.assertRaises(PackageError):
                    check_archive(archive, records, self.root / "destination")
                self.assertFalse((self.root / "escape").exists())

    def test_truncated_archive_and_changed_member_bytes_are_rejected(self):
        archive = self.root / "original.tar.gz"
        records = create_archive(archive, self.sources)
        broken = self.root / "broken.tar.gz"
        broken.write_bytes(archive.read_bytes()[:30])
        with self.assertRaises(PackageError):
            check_archive(broken, records)
        records[0] = {**records[0], "sha256": "0" * 64}
        with self.assertRaises(PackageError):
            check_archive(archive, records)

    def test_missing_member_is_rejected_and_existing_files_are_never_overwritten(self):
        archive = self.root / "original.tar.gz"
        records = create_archive(archive, self.sources)
        extra = {**records[0], "path": "missing.bin"}
        with self.assertRaises(PackageError):
            check_archive(archive, [*records, extra])
        target = self.root / "restored"
        target.mkdir()
        (target / "data.bin").write_bytes(b"preserve")
        with self.assertRaises(FileExistsError):
            check_archive(archive, records, target)
        self.assertEqual((target / "data.bin").read_bytes(), b"preserve")
