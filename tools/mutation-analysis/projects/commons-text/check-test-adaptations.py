"""Run inside a Linux image with this recipe mounted at /opt/mutation."""

from pathlib import Path
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest


RECIPE = Path("/opt/mutation")
TESTS = {
    "TextStringBuilderTest.java": "testOutOfMemoryError",
    "StringSubstitutorWithInterpolatorStringLookupTest.java": "testDnsLookupAddress",
    "lookup/UrlStringLookupTest.java": "testHttpScheme",
}


class TestAdaptationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.originals = {}
        with tarfile.open(RECIPE / "source.tar.gz") as archive:
            for name in TESTS:
                relative = "src/test/java/org/apache/commons/text/" + name
                member = next(
                    item for item in archive.getmembers()
                    if item.name.endswith("/" + relative)
                )
                with archive.extractfile(member) as source:
                    original = source.read()
                path = self.root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(original)
                self.originals[path] = original

    def prepare(self):
        return subprocess.run(
            ["sh", str(RECIPE / "prepare-tests")], cwd=self.root,
            capture_output=True, check=False, timeout=30,
        )

    def run_maven_wrapper(self, arguments):
        binary = self.root / "bin/mvn"
        binary.parent.mkdir(exist_ok=True)
        binary.write_text(
            f"#!{sys.executable}\n"
            "import json, os, sys\n"
            "print(json.dumps({'argv': sys.argv[1:], "
            "'java_options': os.environ.get('JAVA_TOOL_OPTIONS')}))\n",
            encoding="utf-8",
        )
        binary.chmod(0o755)
        result = subprocess.run(
            ["sh", str(RECIPE / "run-maven"), *arguments], cwd=self.root,
            env={**os.environ, "PATH": str(binary.parent) + ":" + os.environ["PATH"],
                 "JAVA_TOOL_OPTIONS": "-Dresearch.check=preserved"},
            capture_output=True, text=True, check=False, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout.splitlines()[-1])

    def test_only_the_three_authorized_methods_change(self):
        result = self.prepare()
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        for path, original in self.originals.items():
            adapted = path.read_bytes()
            lines = adapted.splitlines(keepends=True)
            annotations = [line for line in lines if b"@org.junit.jupiter.api.Disabled(" in line]
            self.assertEqual(len(annotations), 1, path)
            self.assertEqual(adapted.replace(annotations[0], b""), original)
            name = path.relative_to(self.root / "src/test/java/org/apache/commons/text").as_posix()
            self.assertIn(annotations[0] + f"    void {TESTS[name]}(".encode(), adapted)

    def test_reapplication_keeps_identical_bytes(self):
        self.assertEqual(self.prepare().returncode, 0)
        adapted = {path: path.read_bytes() for path in self.originals}
        self.assertEqual(self.prepare().returncode, 0)
        self.assertEqual({path: path.read_bytes() for path in self.originals}, adapted)

    def test_each_changed_original_is_rejected_before_any_writing(self):
        for changed_path in self.originals:
            with self.subTest(path=changed_path):
                for path, original in self.originals.items():
                    path.write_bytes(original)
                changed_path.write_bytes(self.originals[changed_path] + b"\n// unexpected change\n")
                before = {path: path.read_bytes() for path in self.originals}
                self.assertNotEqual(self.prepare().returncode, 0)
                self.assertEqual({path: path.read_bytes() for path in self.originals}, before)

    def test_changed_adapted_source_is_rejected_without_writing(self):
        self.assertEqual(self.prepare().returncode, 0)
        path = next(iter(self.originals))
        path.write_bytes(path.read_bytes() + b"\n// unexpected change\n")
        before = {path: path.read_bytes() for path in self.originals}
        self.assertNotEqual(self.prepare().returncode, 0)
        self.assertEqual({path: path.read_bytes() for path in self.originals}, before)

    def test_partial_adaptation_is_rejected_without_writing(self):
        self.assertEqual(self.prepare().returncode, 0)
        path = next(iter(self.originals))
        path.write_bytes(self.originals[path])
        before = {path: path.read_bytes() for path in self.originals}
        self.assertNotEqual(self.prepare().returncode, 0)
        self.assertEqual({path: path.read_bytes() for path in self.originals}, before)

    def test_offline_wrapper_keeps_arguments_options_and_local_hostname(self):
        for flag in ("--offline", "-o"):
            with self.subTest(flag=flag):
                arguments = [flag, "--settings", "path with spaces.xml", "test"]
                result = self.run_maven_wrapper(arguments)
                self.assertEqual(result["argv"], arguments)
                self.assertEqual(
                    result["java_options"],
                    "-Dresearch.check=preserved -Djdk.net.hosts.file=/tmp/commons-text-hosts",
                )
                hostname = Path("/proc/sys/kernel/hostname").read_text().strip()
                self.assertEqual(
                    Path("/tmp/commons-text-hosts").read_text(),
                    f"127.0.0.1 localhost {hostname}\n::1 ip6-localhost\n",
                )

    def test_online_image_build_keeps_system_resolver(self):
        result = self.run_maven_wrapper(["-B", "test"])
        self.assertEqual(result["argv"], ["-B", "test"])
        self.assertEqual(result["java_options"], "-Dresearch.check=preserved")


if __name__ == "__main__":
    unittest.main(verbosity=2)
