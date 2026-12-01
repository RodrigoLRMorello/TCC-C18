"""Safety checks for Git symlinks used in reproducibility packages."""

from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest

from mutation_analysis.reproducibility.manifest import PackageError
from mutation_analysis.reproducibility.package import validate_git_links


class Repository:
    def __init__(self, links, extra=()):
        self.links = links
        self.extra = extra

    def tree_entries(self, sha):
        return tuple(SimpleNamespace(path=path, mode="120000", object_sha=path)
                     for path in self.links) + self.extra

    def blob_bytes(self, identities):
        return {identity: self.links[identity] for identity in identities}


class PackageGitLinksTests(unittest.TestCase):
    def test_safe_relative_and_chained_links(self):
        repository = Repository({"docs/examples/link": b"../../src",
                                 "alias": b"docs/examples/link"})
        validate_git_links(repository, "anchor")

    def test_rejects_escape_absolute_metadata_cycle_and_submodule(self):
        examples = (
            {"docs/link": b"../../outside"},
            {"docs/link": b"/etc/passwd"},
            {"docs/link": b"C:/outside"},
            {"docs/link": b"../.git/config"},
            {"a": b"b", "b": b"../../outside"},
            {"a": b"b", "b": b"a"},
            {"docs/link": b"\xff"},
        )
        for links in examples:
            with self.subTest(links=links), self.assertRaises(PackageError):
                validate_git_links(Repository(links), "anchor")
        with self.assertRaises(PackageError):
            validate_git_links(Repository({}, (SimpleNamespace(mode="160000"),)), "anchor")

    def test_checkout_must_contain_the_exact_link(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            try:
                (root / "link").symlink_to("target")
            except OSError as error:
                self.skipTest(f"symlink creation unavailable: {error}")
            validate_git_links(Repository({"link": b"target"}), "anchor", checkout=root)
            with self.assertRaises(PackageError):
                validate_git_links(Repository({"link": b"other"}), "anchor", checkout=root)


if __name__ == "__main__":
    unittest.main()
