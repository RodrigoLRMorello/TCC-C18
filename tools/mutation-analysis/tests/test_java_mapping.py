from __future__ import annotations

import json
import os
import struct
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from mutation_analysis.config import ProjectConfig
from mutation_analysis.java_mapping import (
    JavaMappingError, build_java_mapping, map_java_classes, parse_class_metadata,
    selected_classes,
)
from mutation_analysis.oci_executor import DockerOciExecutor, NativeExecution
from test_history_scopes import GitFixture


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


class JavaMappingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.classes = self.root / "target/classes"
        self.classes.mkdir(parents=True)
        self.sources = {path: content.encode("utf-8") for path, content in SOURCES.items()}

    def write_class(self, name, source="Foo.java"):
        path = self.classes / f"{name}.class"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(class_bytes(name, source))
        return path

    def test_inner_homonym_and_prefix_collisions_have_exact_targets(self):
        for name, source in (("a/Foo", "Foo.java"), ("a/Foo$Inner", "Foo.java"),
                             ("a/Foobar", "Foobar.java"), ("b/Foo", "Foo.java")):
            self.write_class(name, source)
        mapping = map_java_classes(self.sources, self.root, ("target/classes",))
        self.assertEqual(selected_classes(mapping, ("src/main/java/a/Foo.java",)),
                         ("a.Foo", "a.Foo$Inner"))
        self.assertEqual(mapping["src/main/java/b/Foo.java"], ("b.Foo",))
        self.assertEqual(mapping["src/main/java/a/Foobar.java"], ("a.Foobar",))
        self.assertEqual(list(mapping), sorted(self.sources))
        self.assertEqual(mapping, map_java_classes(
            dict(reversed(list(self.sources.items()))), self.root, ("target/classes",)))

    def test_source_attribute_unknown_pool_and_every_truncated_prefix(self):
        data = class_bytes("a/Foo$1")
        self.assertEqual(parse_class_metadata(data).binary_class_name, "a.Foo$1")
        self.assertEqual(parse_class_metadata(data).source_file, "Foo.java")
        for length in range(len(data)):
            with self.subTest(length=length), self.assertRaises(JavaMappingError):
                parse_class_metadata(data[:length])
        bad_tag = bytearray(data)
        bad_tag[10] = 99
        with self.assertRaisesRegex(JavaMappingError, "unknown constant pool tag"):
            parse_class_metadata(bytes(bad_tag))
        for changed in (data + b"extra", b"bad!" + data[4:], data[:-2] + b"\x00\x02",
                        data[:-8] + struct.pack(">HIH", 3, 3, 4) + b"x",
                        data[:-10] + b"\x00\x00"):
            with self.subTest(data=changed), self.assertRaises(JavaMappingError):
                parse_class_metadata(changed)
        unknown_version = bytearray(data)
        unknown_version[6:8] = struct.pack(">H", 70)
        with self.assertRaisesRegex(JavaMappingError, "unsupported class file version"):
            parse_class_metadata(bytes(unknown_version))

    def test_all_known_pool_tags_including_double_slots_are_skipped_safely(self):
        sizes = {3: 4, 4: 4, 5: 8, 6: 8, 8: 2, 9: 4, 10: 4, 11: 4,
                 12: 4, 15: 3, 16: 2, 17: 4, 18: 4, 19: 2, 20: 2}
        for tag, size in sizes.items():
            with self.subTest(tag=tag):
                parsed = parse_class_metadata(class_bytes(
                    extra=bytes([tag]) + bytes(size), extra_slots=2 if tag in {5, 6} else 1))
                self.assertEqual(parsed.binary_class_name, "a.Foo")

    def test_missing_ambiguous_source_package_mismatch_and_duplicate_classes_block(self):
        self.write_class("a/Foo")
        for sources in ({}, {"elsewhere/Foo.java": b"package b; class Foo {}"},
                        {**self.sources, "another/Foo.java": b"package a; class Foo {}"}):
            with self.subTest(sources=sources), self.assertRaisesRegex(JavaMappingError, "verified source"):
                map_java_classes(sources, self.root, ("target/classes",))
        self.write_class("duplicate").write_bytes(class_bytes("a/Foo"))
        with self.assertRaisesRegex(JavaMappingError, "duplicate binary class"):
            map_java_classes(self.sources, self.root, ("target/classes",))

    def test_package_verification_ignores_comments_literals_and_source_directory_layout(self):
        self.write_class("a/Foo")
        source = b'/* package b; */ package a; class Foo { String x = "package c;"; }'
        mapping = map_java_classes({"other-layout/Foo.java": source}, self.root, ("target/classes",))
        self.assertEqual(mapping, {"other-layout/Foo.java": ("a.Foo",)})
        for content in (b"package a; package b; class Foo {}", b"package a", b"\\u0070ackage a;"):
            with self.assertRaises(JavaMappingError):
                map_java_classes({"Foo.java": content}, self.root, ("target/classes",))

    def test_non_ascii_unicode_in_comments_and_literals_preserves_exact_package(self):
        self.write_class("a/Foo")
        bodies = (
            br'String separator = "\u2028\u0085\u2029";',
            br"char separator = '\u2028';",
            br'/* Surrogates: \uD800-\uDBFF, \uDC00-\uDFFF. package b; */',
            b'// Surrogate: \\uD800. package b;\r\n',
            b'String text = """\n\\u2028 package b;\n""";',
            br'String separator = "\uuuu2028";',
        )
        for body in bodies:
            with self.subTest(body=body):
                source = b"package a; class Foo { " + body + b" }"
                self.assertEqual(map_java_classes({"Foo.java": source}, self.root, ("target/classes",)),
                                 {"Foo.java": ("a.Foo",)})
        source = b'/* \\u2028 */ package b; class Foo {}'
        with self.assertRaisesRegex(JavaMappingError, "verified source"):
            map_java_classes({"Foo.java": source}, self.root, ("target/classes",))

    def test_ascii_unicode_escapes_block_before_comments_and_literals_are_removed(self):
        self.write_class("a/Foo")
        sources = (
            br'\u0070ackage a; class Foo {}',
            br'// \u000A package b;\u000D package a; class Foo {}',
            br'/* \u002A\u002F package b; */ package a; class Foo {}',
            br'package a; class Foo { String x = "\u0022"; }',
            br"package a; class Foo { char x = '\u0027'; }",
            br'package a; class Foo { String x = "\u005C\u2028"; }',
            br'package a; class Foo { String x = "\uuuu0070"; }',
            br'/* \u2028 */ package a; class Foo { String x = "\u000A"; }',
        )
        for source in sources:
            with self.subTest(source=source), self.assertRaisesRegex(JavaMappingError, "Unicode-escaped"):
                map_java_classes({"Foo.java": source}, self.root, ("target/classes",))

    def test_non_ascii_unicode_in_source_tokens_remains_blocked(self):
        self.write_class("a/Foo")
        sources = (
            br'package \u00E9; class Foo {}',
            br'package a; class \u00E9 {}',
            br'/* \u2028 */ package a; class Foo { int \u00E9; }',
            b'package a; // comment\rclass Foo { int \\u00E9; }',
            b'package a; class Foo { String text = """\n\\u2028\n"""; int \\u00E9; }',
        )
        for source in sources:
            with self.subTest(source=source), self.assertRaisesRegex(JavaMappingError, "Unicode-escaped"):
                map_java_classes({"Foo.java": source}, self.root, ("target/classes",))

    def test_empty_scope_never_becomes_a_glob_or_native_command(self):
        self.assertEqual(selected_classes({}, ()), ())
        self.assertEqual(selected_classes({"Foo.java": ("a.Foo",)}, ()), ())
        for mapping, paths in (({}, ("Foo.java",)), ({"Foo.java": ()}, ("Foo.java",)),
                               ({"Foo.java": ("a.Foo*",)}, ("Foo.java",))):
            with self.assertRaises(JavaMappingError):
                selected_classes(mapping, paths)

    def test_missing_output_and_linked_classes_block(self):
        with self.assertRaisesRegex(JavaMappingError, "missing"):
            map_java_classes(self.sources, self.root, ("absent",))
        with self.assertRaisesRegex(JavaMappingError, "no class files"):
            map_java_classes(self.sources, self.root, ("target/classes",))
        with self.assertRaises(ValueError):
            map_java_classes(self.sources, self.root, ("../outside",))
        path = self.write_class("a/Foo")
        original = Path.is_symlink
        with patch.object(Path, "is_symlink", lambda value: value == path or original(value)):
            with self.assertRaisesRegex(ValueError, "link"):
                map_java_classes(self.sources, self.root, ("target/classes",))

    def test_sourcefile_duplicate_and_unknown_attributes(self):
        data = class_bytes()
        duplicate = data[:-10] + b"\x00\x02" + data[-8:] * 2
        with self.assertRaisesRegex(JavaMappingError, "exactly one"):
            parse_class_metadata(duplicate)
        # Pool index 1 names a structurally unknown attribute, safely length-skipped.
        unknown = data[:-10] + b"\x00\x02" + data[-8:] + struct.pack(">HI", 1, 3) + b"abc"
        self.assertEqual(parse_class_metadata(unknown).binary_class_name, "a.Foo")

    def test_modified_utf8_constants_and_wrong_references(self):
        data = class_bytes(extra=b"\x01\x00\x08\xc0\x80\xed\xa0\xbd\xed\xb8\x80", extra_slots=1)
        self.assertEqual(parse_class_metadata(data).source_file, "Foo.java")
        for raw in (b"\x00", b"\xf0\x9f\x98\x80", b"\xc1\x81", b"\xe0\x80\x80"):
            with self.assertRaises(JavaMappingError):
                parse_class_metadata(class_bytes(extra=b"\x01" + struct.pack(">H", len(raw)) + raw,
                                                 extra_slots=1))
        bad = class_bytes()[:-2] + b"\x00\x05"
        with self.assertRaisesRegex(JavaMappingError, "reference"):
            parse_class_metadata(bad)


class BuildMappingTests(unittest.TestCase):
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

    def test_build_uses_frozen_image_commands_capture_and_preserves_map(self):
        executor = DockerOciExecutor()

        def execute(**kwargs):
            self.assertEqual(kwargs["argv"], self.config.build_argv)
            self.assertEqual(kwargs["capture_paths"], self.config.class_output_paths)
            self.assertEqual(kwargs["image_digest"], "sha256:" + "a" * 64)
            for name, source in (("a/Foo", "Foo.java"), ("a/Foo$Inner", "Foo.java"),
                                 ("a/Foobar", "Foobar.java"), ("b/Foo", "Foo.java")):
                path = kwargs["output_dir"] / f"native/workspace/target/classes/{name}.class"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(class_bytes(name, source))
            return NativeExecution(kwargs["image_digest"], "completed", 0, False, 1.0,
                                   kwargs["output_dir"] / "receipt.json")

        with patch("mutation_analysis.adapters.pit.mapping.require_baseline", return_value={
            "image_digest": "sha256:" + "a" * 64,
        }), patch.object(executor, "execute", side_effect=execute):
            mapping = build_java_mapping(self.config, self.output, executor=executor)
        self.assertEqual(mapping["src/main/java/a/Foo.java"], ("a.Foo", "a.Foo$Inner"))
        path = self.output / "java-fixture/qualification/native/java-mapping.json"
        self.assertEqual(json.loads(path.read_text())["anchor_sha"], self.config.anchor_sha)
        self.assertEqual(self.git.run("status", "--porcelain"), "")

    def test_failed_build_and_missing_baseline_block_without_mapping(self):
        executor = DockerOciExecutor()
        with self.assertRaises(ValueError), patch.object(executor, "execute") as execute:
            build_java_mapping(self.config, self.output, executor=executor)
        execute.assert_not_called()
        for state, code, timeout in (("failed", 7, False), ("timeout", None, True),
                                     ("blocked", 0, False)):
            result = NativeExecution("sha256:" + "a" * 64, state, code, timeout, 1.0,
                                     self.root / "receipt.json")
            with patch("mutation_analysis.adapters.pit.mapping.require_baseline", return_value={
                "image_digest": result.image_digest,
            }), patch.object(executor, "execute", return_value=result), self.assertRaises(JavaMappingError):
                build_java_mapping(self.config, self.output, executor=executor)
        self.assertFalse((self.output / "java-fixture/qualification/native/java-mapping.json").exists())
        with self.assertRaises(JavaMappingError):
            build_java_mapping(replace(self.config, language="python"), self.output)


@unittest.skipUnless(os.environ.get("MUTATION_JAVA_TEST_IMAGE"),
                     "native class compilation not executed: set MUTATION_JAVA_TEST_IMAGE")
class RealJavaMappingTests(unittest.TestCase):
    def setUp(self):
        BuildMappingTests.setUp(self)
        fixture = Path(__file__).parent / "fixtures/java-maven/src/main/java"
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
