from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

import test_java_mapping as java_tests
from mutation_analysis.artifacts import ImmutableArtifactError
from mutation_analysis.pit import (
    PitBlockedError, _original_suite_exclusions, audit_pit_execution, execute_pit, materialize_pit_filter, parse_pit_xml,
)
from mutation_analysis.oci_executor import DockerOciExecutor, NativeExecution


MATH = "org.pitest.mutationtest.engine.gregor.mutators.MathMutator"
BOUNDARY = "org.pitest.mutationtest.engine.gregor.mutators.ConditionalsBoundaryMutator"
NEGATE = "org.pitest.mutationtest.engine.gregor.mutators.NegateConditionalsMutator"
MAPPING = {"src/a/Foo.java": ("a.Foo", "a.Foo$Inner"),
           "src/a/Foobar.java": ("a.Foobar",), "src/b/Foo.java": ("b.Foo",)}


def mutation_xml(operator=MATH, name="a.Foo", index=1, status="KILLED", description="native change"):
    element = ElementTree.Element("mutation", status=status, detected="true", numberOfTestsRun="1")
    for field, text in (("sourceFile", "Foo.java"), ("mutatedClass", name),
                        ("mutatedMethod", "value"), ("methodDescription", "(I)I"),
                        ("lineNumber", "3"), ("mutator", operator),
                        ("killingTest", "tests.FooTest"), ("description", description)):
        ElementTree.SubElement(element, field).text = text
    for field, child, value in (("indexes", "index", index), ("blocks", "block", 0)):
        ElementTree.SubElement(ElementTree.SubElement(element, field), child).text = str(value)
    return element


class PitTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def report(self, *records, partial="false"):
        root = ElementTree.Element("mutations", partial=partial)
        root.extend(records or (mutation_xml(),))
        path = self.root / "mutations.xml"
        path.write_bytes(ElementTree.tostring(root, encoding="utf-8"))
        return path

    def test_maven_exact_filter_fixed_profile_timeouts_xml_and_no_test_reduction(self):
        path = materialize_pit_filter(self.root, "maven", ("a.Foo$Inner", "a.Foo"), dry_run=True)
        root = ElementTree.parse(path).getroot()
        values = {element.tag: element.text for element in root.findall("./profiles/profile/properties/*")}
        self.assertEqual(values["targetClasses"], "a.Foo,a.Foo$Inner")
        self.assertEqual(values["mutators"], "CONDITIONALS_BOUNDARY,NEGATE_CONDITIONALS,MATH")
        self.assertEqual(values["pitest.mutators"], values["mutators"])
        self.assertEqual(values["reportsDirectory"], "/output/raw")
        self.assertEqual(values["outputFormats"], "XML")
        self.assertEqual(values["threads"], "1")
        self.assertEqual(values["timeoutFactor"], "1.25")
        self.assertEqual(values["timeoutConstant"], "4000")
        self.assertEqual(values["pit.dryRun"], "true")
        self.assertEqual(values["timestampedReports"], "false")
        self.assertFalse(any("test" in key.lower() and not key.startswith("pitest.") for key in values))
        self.assertNotIn("*", values["targetClasses"])
        original = path.read_bytes()
        with self.assertRaises(ImmutableArtifactError):
            materialize_pit_filter(self.root, "maven", ("a.Foo",), dry_run=False)
        self.assertEqual(path.read_bytes(), original)

    def test_empty_unsafe_and_unknown_filters_do_not_create_files(self):
        for system, classes in (("maven", ()), ("maven", ("a.Foo*",)),
                                ("maven", ("a.Foo';evil",)), ("unknown", ("a.Foo",))):
            with self.subTest(system=system, classes=classes), self.assertRaises(ValueError):
                materialize_pit_filter(self.root, system, classes, dry_run=False)
            self.assertFalse((self.root / "filter").exists())

    def test_gradle_filter_preserves_all_tests_and_exact_classes_with_native_options(self):
        path = materialize_pit_filter(self.root, "gradle", ("a.Foo$Inner", "a.Foo"), dry_run=False)
        text = path.read_text(encoding="utf-8")
        self.assertIn("extension.targetClasses.set(['a.Foo', 'a.Foo$Inner'])", text)
        self.assertIn("extension.targetTests.set(['*'])", text)
        self.assertIn("extension.pitestVersion.set('1.24.0')", text)
        self.assertIn("extension.mutators.set(['CONDITIONALS_BOUNDARY', 'NEGATE_CONDITIONALS', 'MATH'])", text)
        self.assertIn("extension.timeoutFactor.set(new BigDecimal('1.25'))", text)
        self.assertIn("extension.timeoutConstInMillis.set(4000)", text)
        self.assertIn("resolvedConfiguration.resolvedArtifacts", text)
        self.assertNotIn("excludedTest", text)
        literal = materialize_pit_filter(self.root / "literal", "gradle",
                                        ("a.OPERATORS", "a.WORKERS", "a.DRY_RUN_ARGUMENTS"), dry_run=False)
        for name in ("a.OPERATORS", "a.WORKERS", "a.DRY_RUN_ARGUMENTS"):
            self.assertIn("'" + name + "'", literal.read_text(encoding="utf-8"))
        dry = materialize_pit_filter(self.root / "dry", "gradle", ("a.Foo",), dry_run=True)
        self.assertIn("argumentProviders.add", dry.read_text(encoding="utf-8"))
        self.assertIn("['--dryRun', 'true']", dry.read_text(encoding="utf-8"))

    def test_identity_native_status_and_math_scope_are_preserved_without_text_filtering(self):
        descriptions = ("addition", "subtraction", "multiplication", "division", "modulus",
                        "bitwise AND", "bitwise OR", "XOR", "shift left", "shift right", "unsigned shift")
        path = self.report(*(mutation_xml(index=index, description=value)
                             for index, value in enumerate(descriptions)))
        records = parse_pit_xml(path, MAPPING, ("src/a/Foo.java",))
        self.assertEqual(len(records), len(descriptions))
        self.assertEqual({record.description for record in records}, set(descriptions))
        self.assertTrue(all(record.operator_native == MATH for record in records))
        self.assertTrue(all(record.native_status == "KILLED" for record in records))
        self.assertEqual(len({record.native_mutant_key for record in records}), len(records))
        self.assertTrue(all(record.source_path == "src/a/Foo.java" for record in records))
        self.assertEqual(records, parse_pit_xml(path, dict(reversed(list(MAPPING.items()))),
                                               ("src/a/Foo.java",)))

    def test_all_three_native_ids_and_inner_classes_are_audited(self):
        path = self.report(mutation_xml(BOUNDARY, index=1), mutation_xml(NEGATE, index=2),
                           mutation_xml(MATH, name="a.Foo$Inner", index=3))
        records = parse_pit_xml(path, MAPPING, ("src/a/Foo.java",))
        self.assertEqual({record.operator_native for record in records}, {BOUNDARY, NEGATE, MATH})
        changed = self.report(mutation_xml(status="SURVIVED"))
        survivor = parse_pit_xml(changed, MAPPING, ("src/a/Foo.java",))[0]
        killed = parse_pit_xml(self.report(mutation_xml()), MAPPING, ("src/a/Foo.java",))[0]
        self.assertEqual(survivor.native_mutant_key, killed.native_mutant_key)

    def test_unexpected_class_mutator_partial_truncated_and_missing_fields_block(self):
        for record in (mutation_xml(name="a.Foobar"), mutation_xml(name="b.Foo"),
                       mutation_xml(operator="MATH"), mutation_xml(operator=MATH + "Extra"),
                       mutation_xml(status="UNKNOWN"), mutation_xml(status="NOT_STARTED")):
            with self.subTest(record=record.attrib), self.assertRaises(PitBlockedError):
                parse_pit_xml(self.report(record), MAPPING, ("src/a/Foo.java",))
        for partial in ("", "FALSE"):
            with self.assertRaises(PitBlockedError):
                parse_pit_xml(self.report(partial=partial), MAPPING, ("src/a/Foo.java",))
        for field in ("sourceFile", "methodDescription", "indexes", "blocks", "lineNumber"):
            record = mutation_xml()
            record.remove(record.find(field))
            with self.assertRaises(PitBlockedError):
                parse_pit_xml(self.report(record), MAPPING, ("src/a/Foo.java",))
        path = self.report()
        path.write_bytes(path.read_bytes()[:-1])
        with self.assertRaisesRegex(PitBlockedError, "truncated"):
            parse_pit_xml(path, MAPPING, ("src/a/Foo.java",))

    def test_native_partial_coverage_flag_does_not_mean_unfinished_execution(self):
        records = parse_pit_xml(self.report(partial="true"), MAPPING, ("src/a/Foo.java",))
        self.assertEqual(records[0].native_status, "KILLED")

    def test_duplicate_identity_fields_wrong_source_and_no_records_block(self):
        for records in ((mutation_xml(), mutation_xml()),):
            with self.assertRaisesRegex(PitBlockedError, "identity"):
                parse_pit_xml(self.report(*records), MAPPING, ("src/a/Foo.java",))
        record = mutation_xml()
        record.find("sourceFile").text = "Other.java"
        with self.assertRaisesRegex(PitBlockedError, "SourceFile"):
            parse_pit_xml(self.report(record), MAPPING, ("src/a/Foo.java",))
        record = mutation_xml()
        ElementTree.SubElement(record, "lineNumber").text = "3"
        with self.assertRaisesRegex(PitBlockedError, "duplicate"):
            parse_pit_xml(self.report(record), MAPPING, ("src/a/Foo.java",))
        path = self.root / "empty.xml"
        path.write_bytes(b'<mutations partial="false"/>')
        with self.assertRaisesRegex(PitBlockedError, "no mutation"):
            parse_pit_xml(path, MAPPING, ("src/a/Foo.java",))

    def test_dry_run_preserves_pending_status_but_execution_rejects_it(self):
        path = self.report(mutation_xml(status="NOT_STARTED"), partial="true")
        record = parse_pit_xml(path, MAPPING, ("src/a/Foo.java",), dry_run=True)[0]
        self.assertEqual(record.native_status, "NOT_STARTED")
        with self.assertRaises(PitBlockedError):
            parse_pit_xml(path, MAPPING, ("src/a/Foo.java",))


class PitExecutionTests(unittest.TestCase):
    def setUp(self):
        java_tests.BuildMappingTests.setUp(self)
        self.mapping = {"src/main/java/a/Foo.java": ("a.Foo", "a.Foo$Inner")}

    def test_empty_scope_does_not_start_pit_or_write_a_filter(self):
        executor = DockerOciExecutor()
        with patch.object(executor, "execute") as execute:
            self.assertEqual(execute_pit(self.config, "sha256:" + "a" * 64,
                                        self.mapping, (), self.output, dry_run=False,
                                        executor=executor), ())
        execute.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_command_marker_native_receipt_and_audit_do_not_qualify_profile(self):
        executor = DockerOciExecutor()

        def execute(**kwargs):
            self.assertEqual(kwargs["argv"], ("mvn", "--settings", "/input/filter", "mutationCoverage"))
            self.assertEqual(kwargs["input_files"], {"filter": self.output / "filter"})
            self.assertEqual(kwargs["timeout"], 120)
            path = kwargs["output_dir"] / "native/output/raw/mutations.xml"
            path.parent.mkdir(parents=True)
            root = ElementTree.Element("mutations", partial="false")
            root.append(mutation_xml())
            path.write_bytes(ElementTree.tostring(root))
            return NativeExecution(kwargs["image_digest"], "completed", 0, False, 1.0,
                                   kwargs["output_dir"] / "receipt.json")

        with patch.object(executor, "execute", side_effect=execute):
            records = execute_pit(self.config, "sha256:" + "a" * 64, self.mapping,
                                  tuple(self.mapping), self.output, dry_run=False, executor=executor)
        self.assertEqual(len(records), 1)
        request = json.loads((self.output / "request.json").read_text())
        self.assertFalse(request["profile"]["qualified"])
        self.assertEqual(request["anchor_sha"], self.config.anchor_sha)
        self.assertEqual(self.git.run("status", "--porcelain"), "")

    def test_failed_timeout_or_partial_receipt_never_passes_xml_audit(self):
        for index, (state, code, timeout) in enumerate((
            ("failed", 7, False), ("timeout", None, True), ("blocked", 0, False),
        )):
            output = self.output / str(index)
            executor = DockerOciExecutor()
            result = NativeExecution("sha256:" + "a" * 64, state, code, timeout, 1.0,
                                     output / "execution/receipt.json")
            with patch.object(executor, "execute", return_value=result), \
                    patch("mutation_analysis.adapters.pit.execution.parse_pit_xml") as parse, \
                    self.assertRaises(PitBlockedError):
                execute_pit(self.config, result.image_digest, self.mapping,
                            tuple(self.mapping), output, dry_run=False, executor=executor)
            parse.assert_not_called()
            self.assertFalse(json.loads((output / "request.json").read_text())["profile"]["qualified"])

    def test_effective_version_options_and_complete_counts_are_required(self):
        # Model native summary/options separately from XML; editing a filter is insufficient.
        execution = self.output / "execution"
        execution.mkdir(parents=True)
        image = "sha256:" + "a" * 64
        request = {"image_digest": image, "argv": ["mvn"]}
        receipt = {**request, "anchor_sha": self.config.anchor_sha, "state": "completed",
                   "native_exit_code": 0, "timed_out": False, "errors": []}
        (self.output / "request.json").write_text(json.dumps(request), encoding="utf-8")
        receipt_path = execution / "receipt.json"
        receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
        options = (
            "Running report with ReportOptions[mode=NORMAL, targetClasses=[a.Foo, a.Foo$Inner], "
            "excludedMethods=[], excludedClasses=[], excludedTestClasses=[], "
            "reportDir='/output/raw', classPathElements=[/cache/pitest-1.24.0.jar], "
            "mutators=[CONDITIONALS_BOUNDARY, NEGATE_CONDITIONALS, MATH], numberOfThreads=1, "
            "timeoutFactor=1.25, timeoutConstant=4000, targetTests=[^tests.*$], "
            "skipFailingTests=false, outputs=[XML], excludedGroups=[], includedGroups=[], "
            "shouldCreateTimestampedReports=false, excludedRunners=[], includedTestMethods=[]]"
        )
        stdout = "--- pitest:1.24.0:mutationCoverage\n>> Generated 1 mutations Killed 1 (100%)\n"
        (execution / "stdout.log").write_text(stdout, encoding="utf-8")
        (execution / "stderr.log").write_text(options, encoding="utf-8")
        xml = execution / "mutations.xml"
        report = ElementTree.Element("mutations", partial="true")
        report.append(mutation_xml())
        xml.write_bytes(ElementTree.tostring(report))
        records = parse_pit_xml(xml, self.mapping, tuple(self.mapping))
        classes = ("a.Foo", "a.Foo$Inner")
        audit = audit_pit_execution(self.config, self.output, classes, records, dry_run=False)
        self.assertEqual(audit["mutation_count"], 1)
        self.assertEqual(audit["tool_version"], "1.24.0")
        for old, new in (("pitest-1.24.0", "pitest-1.19.0"),
                         ("numberOfThreads=1", "numberOfThreads=2"),
                         ("MATH]", "ALL]"), ("excludedClasses=[]", "excludedClasses=[a.Foo]"),
                         ("excludedTestClasses=[]", "excludedTestClasses=[a.OtherTest]"),
                         ("ReportOptions[", "IgnoredOptions[")):
            with self.subTest(change=new), self.assertRaises(PitBlockedError):
                (execution / "stderr.log").write_text(options.replace(old, new), encoding="utf-8")
                audit_pit_execution(self.config, self.output, classes, records, dry_run=False)
        (execution / "stderr.log").write_text(options, encoding="utf-8")
        (execution / "stdout.log").write_text(stdout.replace("Generated 1", "Generated 2"), encoding="utf-8")
        with self.assertRaisesRegex(PitBlockedError, "summary and XML disagree"):
            audit_pit_execution(self.config, self.output, classes, records, dry_run=False)
        (execution / "stdout.log").write_text(stdout, encoding="utf-8")
        receipt_path.write_text(json.dumps({**receipt, "state": "blocked"}), encoding="utf-8")
        with self.assertRaisesRegex(PitBlockedError, "receipt"):
            audit_pit_execution(self.config, self.output, classes, records, dry_run=False)

    def test_original_exclusions_bind_anchor_effective_baseline_and_pit_filters(self):
        root, native, image, pom, baseline = self.original_exclusion_evidence()
        with patch("mutation_analysis.execution.baseline.require_baseline", return_value={"image_digest": image}) as gate, \
                patch("mutation_analysis.adapters.pit.audit._GitRepository") as git:
            git.return_value.file_bytes.return_value = pom
            audit = _original_suite_exclusions(self.config, native, image, [r"^(?:.*\.)*perf\.PerformanceTest$"])
        gate.assert_called_once_with(self.config, root.parent)
        git.return_value.file_bytes.assert_called_once_with(self.config.anchor_sha, "pom.xml")
        self.assertEqual(audit["surefire_excludes"], ["**/perf/PerformanceTest.java"])
        self.assertEqual(audit["anchor_sha"], self.config.anchor_sha)
        self.assertEqual(audit["image_digest"], image)

    def original_exclusion_evidence(self):
        root = self.output / self.config.project_id
        native = root / "qualification/native/full/enumeration"
        native.mkdir(parents=True)
        (root / "project.lock.json").write_text("{}", encoding="utf-8")
        (root / "baseline").mkdir()
        pom = b'''<project xmlns="http://maven.apache.org/POM/4.0.0"><build><plugins><plugin>
            <artifactId>maven-surefire-plugin</artifactId><configuration><excludes>
            <exclude>**/perf/PerformanceTest.java</exclude>
            </excludes></configuration></plugin></plugins></build></project>'''
        baseline = ("[DEBUG] (s) excludes = [unrelated-resource]\n"
                    "[DEBUG] Configuring mojo execution 'org.apache.maven.plugins:maven-surefire-plugin:3.6.0:test:default-test'\n"
                    "[DEBUG]   (s) excludes = [**/perf/PerformanceTest.java]\n"
                    "[DEBUG] -- end configuration --\n")
        (root / "baseline/stdout.log").write_text(baseline, encoding="utf-8")
        (root / "baseline/stderr.log").write_text("", encoding="utf-8")
        return root, native, "sha256:" + "a" * 64, pom, baseline

    def test_additional_missing_or_changed_effective_exclusions_remain_blocked(self):
        root, native, image, pom, baseline = self.original_exclusion_evidence()
        changes = (
            (pom, baseline, []),
            (pom, baseline, [r"^(?:.*\.)*perf\.PerformanceTest$", "^OtherTest$"]),
            (pom, baseline, ["^OtherTest$"]),
            (pom, baseline.replace("[**/perf/PerformanceTest.java]", "[OtherTest.java]"), [r"^(?:.*\.)*perf\.PerformanceTest$"]),
            (pom, "", [r"^(?:.*\.)*perf\.PerformanceTest$"]),
            (pom, baseline + baseline, [r"^(?:.*\.)*perf\.PerformanceTest$"]),
            (pom.replace(b"**/perf/PerformanceTest.java", b"**/*Test.java"), baseline, [r"^(?:.*\.)*perf\.PerformanceTest$"]),
            (pom.replace(b"**/perf/PerformanceTest.java", b"OtherTest.java"), baseline, [r"^(?:.*\.)*perf\.PerformanceTest$"]),
        )
        with patch("mutation_analysis.execution.baseline.require_baseline", return_value={"image_digest": image}), \
                patch("mutation_analysis.adapters.pit.audit._GitRepository") as git:
            for original, effective, actual in changes:
                with self.subTest(effective=effective, actual=actual), self.assertRaises(PitBlockedError):
                    git.return_value.file_bytes.return_value = original
                    (root / "baseline/stdout.log").write_text(effective, encoding="utf-8")
                    _original_suite_exclusions(self.config, native, image, actual)

    def test_exclusions_cannot_bypass_failed_baseline_or_image_binding(self):
        from mutation_analysis.baseline import BaselineBlockedError
        root, native, image, pom, baseline = self.original_exclusion_evidence()
        with patch("mutation_analysis.execution.baseline.require_baseline", side_effect=BaselineBlockedError("failed baseline")), \
                self.assertRaises(BaselineBlockedError):
            _original_suite_exclusions(self.config, native, image, [r"^(?:.*\.)*perf\.PerformanceTest$"])
        with patch("mutation_analysis.execution.baseline.require_baseline", return_value={"image_digest": "sha256:" + "b" * 64}), \
                self.assertRaisesRegex(PitBlockedError, "image differ"):
            _original_suite_exclusions(self.config, native, image, [r"^(?:.*\.)*perf\.PerformanceTest$"])

    def test_native_failure_preserves_blocked_decision_and_never_qualifies_profile(self):
        from mutation_analysis.pit import qualify_pit

        profile = {"tool": self.config.profile.tool, "version": self.config.profile.version,
                   "operators": list(self.config.profile.operators), "qualified": False}
        lock = {"image_digest": "sha256:" + "a" * 64, "profile": profile}
        with patch("mutation_analysis.execution.qualification.require_baseline", return_value=lock), \
                patch("mutation_analysis.execution.qualification.build_java_mapping", return_value={
            "src/main/java/a/Foo.java": ("a.Foo", "a.Foo$Inner"),
            "src/main/java/a/Foobar.java": ("a.Foobar",),
            "src/main/java/b/Foo.java": ("b.Foo",),
        }), \
                patch("mutation_analysis.execution.qualification.execute_pit", side_effect=PitBlockedError("native failure")), \
                self.assertRaisesRegex(PitBlockedError, "native failure"):
            qualify_pit(self.config, self.output)
        decision = json.loads((self.output / self.config.project_id / "qualification/decision.json").read_text())
        self.assertEqual(decision["state"], "blocked")
        self.assertFalse(decision["profile"]["qualified"])
        self.assertIsNone(decision["tool_version"])
        original = (self.output / self.config.project_id / "qualification/decision.json").read_bytes()
        with patch("mutation_analysis.execution.qualification.require_baseline", return_value=lock), \
                self.assertRaisesRegex(PitBlockedError, "already exists"):
            qualify_pit(self.config, self.output)
        self.assertEqual((self.output / self.config.project_id / "qualification/decision.json").read_bytes(), original)


@unittest.skipUnless(os.environ.get("MUTATION_JAVA_TEST_IMAGE"),
                     "native PIT attempt not executed: set MUTATION_JAVA_TEST_IMAGE")
class RealPitPrerequisiteTests(unittest.TestCase):
    def test_cached_image_missing_pit_preserves_native_failure(self):
        java_tests.BuildMappingTests.setUp(self)
        from dataclasses import replace

        fixture = Path(__file__).parent / "fixtures/java-maven"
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
        from test_history_scopes import GitFixture

        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        git = GitFixture(Path(temporary.name))
        fixture = (Path(__file__).parent / f"fixtures/java-{system}").resolve()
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
        self.assertEqual(set(decision["sample"]["operator_sources"]), {MATH, NEGATE, BOUNDARY})
        checks = decision["native_checks"]
        full = next(item for item in checks if item["stage"] == "enumeration" and item["window"] == "full")
        selected = next(item for item in checks if item["stage"] == "mutation" and item["window"] == "sample")
        self.assertEqual(full["target_tests"], selected["target_tests"])
        self.assertEqual(selected["target_classes"], ["a.Foo", "a.Foo$Inner"])
        self.assertEqual(set(full["target_classes"]), {"a.Foo", "a.Foo$Inner", "a.Foobar", "b.Foo"})
        self.assertEqual(selected["mutation_count"], 22)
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
