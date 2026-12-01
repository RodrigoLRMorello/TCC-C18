from __future__ import annotations

from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT
from support.pit import MATH, BOUNDARY, NEGATE, MAPPING, mutation_xml
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree
import support.java_mapping as java_tests
from mutation_analysis.artifacts import ImmutableArtifactError
from mutation_analysis.pit import PitBlockedError, _original_suite_exclusions, audit_pit_execution, execute_pit, materialize_pit_filter, parse_pit_xml
from mutation_analysis.oci_executor import DockerOciExecutor, NativeExecution
from mutation_analysis.profiles import load_profile


@unittest.skipUnless(os.environ.get("MUTATION_JAVA_TEST_IMAGE"),
                     "native PIT attempt not executed: set MUTATION_JAVA_TEST_IMAGE")
class RealPitPrerequisiteTests(unittest.TestCase):
    def setUp(self):
        java_tests.JavaBuildFixture.setUp(self)

    def test_cached_image_missing_pit_preserves_native_failure(self):
        from dataclasses import replace

        fixture = FIXTURES / "java-maven"
        for path in sorted(fixture.rglob("*")):
            if path.is_file():
                self.git.write(path.relative_to(fixture).as_posix(), path.read_text(encoding="utf-8"))
        sha = self.git.commit("2026-01-02T00:00:00Z")
        self.config = replace(self.config, anchor_sha=sha, pit_argv=(
            "mvn", "--offline", "-Dmaven.repo.local=/opt/temporal-analysis-m2", "--settings",
            "{filter}", "org.pitest:pitest-maven:1.24.0:mutationCoverage",
        ))
        self.mapping = {"src/main/java/a/Foo.java": ("a.Foo", "a.Foo$Inner")}
        evidence = Path(os.environ.get("MUTATION_JAVA_TEST_EVIDENCE", str(self.output))) / "pit-missing"
        with self.assertRaises(PitBlockedError):
            execute_pit(self.config, os.environ["MUTATION_JAVA_TEST_IMAGE"], self.mapping,
                        tuple(self.mapping), evidence, dry_run=True)
        receipt = json.loads((evidence / "execution/receipt.json").read_text())
        self.assertEqual(receipt["state"], "blocked")
        self.assertNotEqual(receipt["native_exit_code"], 0)
        stdout = (evidence / "execution/stdout.log").read_text()
        self.assertIn("pitest-maven:1.24.0", stdout)
        self.assertIn("offline", stdout.lower())
        self.assertFalse((evidence / "execution/native/output/raw/mutations.xml").exists())


@unittest.skipUnless(os.environ.get("MUTATION_PIT_NATIVE_EVIDENCE"),
                     "native Maven/Gradle proof not executed: set MUTATION_PIT_NATIVE_EVIDENCE")
class RealPitTests(unittest.TestCase):
    def prove(self, system):
        from mutation_analysis.baseline import normalized_config, prepare_baseline
        from mutation_analysis.cli import main
        from mutation_analysis.config import ProjectConfig
        from support.history_scopes import GitFixture

        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        git = GitFixture(Path(temporary.name))
        fixture = (FIXTURES / f"java-{system}").resolve()
        for path in sorted(fixture.rglob("*")):
            if path.is_file():
                git.write(path.relative_to(fixture).as_posix(), path.read_text(encoding="utf-8"))
        git.commit("2024-01-01T00:00:00Z")
        source = "src/main/java/a/Foo.java"
        git.write(source, (git.repository / source).read_text(encoding="utf-8") + "\n")
        sha = git.commit("2026-01-01T00:00:00Z")
        if system == "maven":
            command = ("mvn", "--offline", "-Dmaven.repo.local=/opt/mutation-m2")
            baseline, build = (*command, "test"), (*command, "test-compile")
            pit = (*command, "--settings", "{filter}", "test-compile",
                   "org.pitest:pitest-maven:1.24.0:mutationCoverage")
            outputs = ("target/classes",)
        else:
            command = ("mutation-gradle", "--offline", "--no-daemon")
            baseline, build = (*command, "test"), (*command, "testClasses")
            pit = (*command, "--init-script", "{filter}", "pitest")
            outputs = ("build/classes/java/main",)
        config = ProjectConfig(
            f"java-{system}-fixture", "java", git.repository, sha, ("src/main/java",), (),
            fixture / "Dockerfile", fixture, "65532:65532", baseline, 180, 300,
            system, build, outputs, pit,
        )
        evidence = Path(os.environ["MUTATION_PIT_NATIVE_EVIDENCE"]).resolve() / system
        config_path = Path(temporary.name) / "config.json"
        values = {key: value for key, value in normalized_config(config).items() if value is not None}
        config_path.write_text(json.dumps(values), encoding="utf-8")
        prepare_baseline(config, evidence)
        self.assertEqual(main(["qualify", "--config", str(config_path), "--output", str(evidence)]), 0)
        root = evidence / config.project_id
        decision = json.loads((root / "qualification/decision.json").read_text(encoding="utf-8"))
        self.assertEqual(decision["state"], "complete")
        self.assertFalse(decision["profile"]["qualified"])
        self.assertEqual(decision["tool_version"], "1.24.0")
        self.assertEqual(set(decision["sample"]["operator_sources"]), set(config.profile.native_operators))
        self.assertEqual(decision["sample"]["absent_operators"], [])
        checks = decision["native_checks"]
        full = next(item for item in checks if item["stage"] == "enumeration" and item["window"] == "full")
        selected = next(item for item in checks if item["stage"] == "mutation" and item["window"] == "sample")
        self.assertEqual(full["target_tests"], selected["target_tests"])
        self.assertEqual(selected["target_classes"], ["a.Foo", "a.Foo$Inner"])
        self.assertEqual(set(full["target_classes"]), {"a.Foo", "a.Foo$Inner", "a.Foobar", "b.Foo"})
        self.assertEqual(selected["mutation_count"], 40)
        self.assertEqual(full["mutation_count"], 44)
        self.assertGreater(full["mutation_count"], selected["mutation_count"])
        mapping = json.loads((root / "qualification/native/java-mapping.json").read_text(encoding="utf-8"))
        records = parse_pit_xml(root / "qualification/native/sample/mutation/execution/native/output/raw/mutations.xml",
                                mapping["source_classes"], (source,))
        math = [item for item in records if item.operator_native == MATH]
        self.assertEqual(len(math), 19)
        descriptions = "\n".join(item.description for item in math).lower()
        for operation in ("addition", "subtraction", "multiplication", "division", "modulus",
                          "and", "or", "xor", "shift left", "shift right", "unsigned shift"):
            self.assertIn(operation, descriptions)
        self.assertTrue(any(item.binary_class_name == "a.Foo$Inner" for item in records))
        self.assertTrue(any(item.number_of_tests_run > 0 for item in records))
        baseline_log = (root / "baseline/stdout.log").read_text(encoding="utf-8")
        self.assertIn("Tests run: 2" if system == "maven" else
                      "MUTATION_FIXTURE_TESTS: tests=2, failures=0, skipped=0", baseline_log)
        if system == "maven":
            semantic_output = root / "qualification/native/xml-semantics"
            native = DockerOciExecutor().execute(
                image_digest=decision["image_digest"], checkout_path=git.repository,
                argv=("javap", "-c", "-p", "-classpath",
                      "/opt/mutation-m2/org/pitest/pitest-entry/1.24.0/pitest-entry-1.24.0.jar",
                      "org.pitest.mutationtest.report.xml.XMLReportFactory",
                      "org.pitest.mutationtest.report.xml.XMLReportListener"),
                cwd=".", env={}, timeout=60, input_files={}, capture_paths=(),
                output_dir=semantic_output,
            )
            self.assertEqual(native.state, "completed")
            bytecode = (semantic_output / "stdout.log").read_text(encoding="utf-8")
            self.assertIn("shouldReportCoverage", bytecode)
            self.assertIn("partialCoverage", bytecode)
        self.assertEqual(git.run("status", "--porcelain"), "")

    def test_maven_native_enumeration_execution_full_suite_and_all_math(self):
        self.prove("maven")

    def test_gradle_native_execution_full_suite_and_all_math(self):
        self.prove("gradle")
