from __future__ import annotations

from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT
from support.java_mapping import class_bytes, SOURCES, JavaBuildFixture
import json
import os
import struct
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from mutation_analysis.config import ProjectConfig
from mutation_analysis.java_mapping import JavaMappingError, build_java_mapping, map_java_classes, parse_class_metadata, selected_classes
from mutation_analysis.oci_executor import DockerOciExecutor, NativeExecution
from support.history_scopes import GitFixture


@unittest.skipUnless(os.environ.get("MUTATION_JAVA_TEST_IMAGE"),
                     "native class compilation not executed: set MUTATION_JAVA_TEST_IMAGE")
class RealJavaMappingTests(unittest.TestCase):
    def setUp(self):
        BuildMappingTests.setUp(self)
        fixture = FIXTURES / "java-maven/src/main/java"
        self.native_sources = {}
        for path in sorted(fixture.rglob("*.java")):
            relative = "src/main/java/" + path.relative_to(fixture).as_posix()
            content = path.read_text(encoding="utf-8")
            self.native_sources[relative] = content
            self.git.write(relative, content)
        sha = self.git.commit("2026-01-02T00:00:00Z")
        self.config = replace(self.config, anchor_sha=sha)

    def test_native_javac_metadata_exact_mapping_and_original_checkout(self):
        image = os.environ["MUTATION_JAVA_TEST_IMAGE"]
        evidence = Path(os.environ.get("MUTATION_JAVA_TEST_EVIDENCE", str(self.output)))
        with patch("mutation_analysis.adapters.pit.mapping.require_baseline", return_value={"image_digest": image}):
            mapping = build_java_mapping(self.config, evidence)
        self.assertEqual(selected_classes(mapping, ("src/main/java/a/Foo.java",)),
                         ("a.Foo", "a.Foo$Inner"))
        self.assertEqual(mapping["src/main/java/b/Foo.java"], ("b.Foo",))
        self.assertEqual(mapping["src/main/java/a/Foobar.java"], ("a.Foobar",))
        for path, content in self.native_sources.items():
            self.assertEqual((self.git.repository / path).read_bytes(), content.encode("utf-8"))
        self.assertEqual(self.git.run("status", "--porcelain"), "")
