"""Synthetic constructors only; these fixtures never establish qualification."""

from __future__ import annotations

import struct
import tempfile
import unittest
from pathlib import Path
from mutation_analysis.config import ProjectConfig
from support.history_scopes import GitFixture
from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT


def class_bytes(name="a/Foo", source="Foo.java", extra=b"", extra_slots=0):
    def utf8(value):
        raw = value.encode("utf-8")
        return b"\x01" + struct.pack(">H", len(raw)) + raw

    pool = utf8(name) + b"\x07\x00\x01" + utf8("SourceFile") + utf8(source)
    header = struct.pack(">IHHH", 0xCAFEBABE, 0, 65, 5 + extra_slots)
    body = struct.pack(">HHHHHHH", 0x21, 2, 0, 0, 0, 0, 1)
    return header + pool + extra + body + struct.pack(">HIH", 3, 2, 4)

SOURCES = {
    "src/main/java/a/Foo.java": "package a; public class Foo {\n"
    "    public static int value(int x) { return x < 3 ? x + 2 : x * 2; }\n"
    "    public static class Inner { public int value(int x) { return x - 1; } }\n}\n",
    "src/main/java/a/Foobar.java": "package a; public class Foobar {\n"
    "    public int value(int x) { return x + 10; }\n}\n",
    "src/main/java/b/Foo.java": "package b; public class Foo {\n"
    "    public int value(int x) { return x + 20; }\n}\n",
}

class JavaBuildFixture(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.git = GitFixture(self.root)
        for path, content in SOURCES.items():
            self.git.write(path, content)
        sha = self.git.commit("2026-01-01T00:00:00Z")
        self.config = ProjectConfig(
            "java-fixture", "java", self.git.repository, sha, ("src/main/java",), (),
            self.root / "Dockerfile", self.root, "65532:65532", ("java", "-version"), 60, 120,
            "maven", ("javac", "-g", "-d", "target/classes", *SOURCES),
            ("target/classes",), ("mvn", "--settings", "{filter}", "mutationCoverage"),
        )
        self.output = self.root / "proof"
