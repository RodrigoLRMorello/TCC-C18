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
from mutation_analysis.java_mapping import (
    JavaMappingError, build_java_mapping, map_java_classes, parse_class_metadata,
    selected_classes,
)
from mutation_analysis.oci_executor import DockerOciExecutor, NativeExecution
from support.history_scopes import GitFixture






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

    def test_safe_ascii_control_escapes_in_comments_and_literals_preserve_exact_package(self):
        self.write_class("a/Foo")
        controls = [value for value in range(0x20) if value not in {0x0A, 0x0D}] + [0x7F]
        for value in controls:
            escape = ("\\u%04X" % value).encode("ascii")
            bodies = (
                b'String control = "' + escape + b'";',
                b"char control = '" + escape + b"';",
                b"/* " + escape + b" package b; */",
                b"// " + escape + b" package b;\r\n",
                b'String text = """\n' + escape + b' package b;\n""";',
            )
            for body in bodies:
                with self.subTest(value=value, body=body):
                    source = b"package a; class Foo { " + body + b" }"
                    self.assertEqual(map_java_classes({"Foo.java": source}, self.root, ("target/classes",)),
                                     {"Foo.java": ("a.Foo",)})
        source = br'/* \uuuu000B */ package b; class Foo {}'
        with self.assertRaisesRegex(JavaMappingError, "verified source"):
            map_java_classes({"Foo.java": source}, self.root, ("target/classes",))

    def test_ascii_control_escapes_in_source_tokens_remain_blocked(self):
        self.write_class("a/Foo")
        for value in [value for value in range(0x20) if value not in {0x0A, 0x0D}] + [0x7F]:
            escape = ("\\u%04X" % value).encode("ascii")
            for source in (b"package a" + escape + b"; class Foo {}",
                           b"package a; class Foo { int x" + escape + b"; }"):
                with self.subTest(source=source), self.assertRaisesRegex(JavaMappingError, "Unicode-escaped"):
                    map_java_classes({"Foo.java": source}, self.root, ("target/classes",))

    def test_selected_printable_ascii_escapes_are_limited_to_comments_and_literals(self):
        self.write_class("a/Foo")
        for value in (0x20, 0x21, 0x41, 0x7E):
            escape = ("\\u%04X" % value).encode("ascii")
            for body in (b'/* ' + escape + b' */', b'// ' + escape + b'\n',
                         b'String x = "' + escape + b'";', b"char x = '" + escape + b"';",
                         b'String x = """\n' + escape + b'\n""";'):
                with self.subTest(value=value, body=body):
                    source = b"package a; class Foo { " + body + b" }"
                    self.assertEqual(map_java_classes({"Foo.java": source}, self.root, ("target/classes",)),
                                     {"Foo.java": ("a.Foo",)})
            for source in (b"package a" + escape + b"; class Foo {}",
                           b"package a; class Foo { int x" + escape + b"; }"):
                with self.subTest(value=value, source=source), self.assertRaisesRegex(JavaMappingError, "Unicode-escaped"):
                    map_java_classes({"Foo.java": source}, self.root, ("target/classes",))

    def test_other_printable_ascii_and_line_terminator_escapes_remain_blocked_in_literals(self):
        self.write_class("a/Foo")
        for value in [0x0A, 0x0D, *(v for v in range(0x20, 0x7F) if v not in {0x20, 0x21, 0x41, 0x7E})]:
            escape = ("\\u%04X" % value).encode("ascii")
            source = b'package a; class Foo { String x = "' + escape + b'"; }'
            with self.subTest(value=value), self.assertRaisesRegex(JavaMappingError, "Unicode-escaped"):
                map_java_classes({"Foo.java": source}, self.root, ("target/classes",))

    def test_structural_ascii_escapes_block_before_comments_and_literals_are_removed(self):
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


class BuildMappingTests(JavaBuildFixture):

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
