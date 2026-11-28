from __future__ import annotations

from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT

from support.pit import MATH, BOUNDARY, NEGATE, MAPPING, mutation_xml

import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from xml.etree import ElementTree

import support.java_mapping as java_tests
from mutation_analysis.artifacts import ImmutableArtifactError
from mutation_analysis.pit import (
    PitBlockedError, _original_suite_exclusions, audit_pit_execution, execute_pit, materialize_pit_filter, parse_pit_xml,
)
from mutation_analysis.oci_executor import DockerOciExecutor, NativeExecution
from mutation_analysis.profiles import load_profile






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

    def test_fallback_uses_deterministic_untried_sources_and_requires_execution(self):
        from mutation_analysis.execution.samples import java_next_fallback

        def record(source, status="NOT_STARTED", tests=0, key=None):
            return SimpleNamespace(operator_native="increment", source_path=source,
                                   native_mutant_key=key or source,
                                   native_status=status, number_of_tests_run=tests)

        enumerated = [record("first"), record("z"), record("z", key="z2"),
                      record("a"), record("a", key="a2")]
        observed = [record("first", "NO_COVERAGE")]
        self.assertEqual(java_next_fallback(enumerated, observed, ["first"]), ("increment", "a"))
        observed.append(record("a", "NO_COVERAGE"))
        self.assertEqual(java_next_fallback(enumerated, observed, ["first", "a"]), ("increment", "z"))
        with self.assertRaisesRegex(ValueError, "unexecuted operator"):
            java_next_fallback(enumerated, observed, ["first", "a", "z"])
        observed.append(record("z", "KILLED", 1))
        self.assertIsNone(java_next_fallback(enumerated, observed, ["first", "a", "z"]))

    def test_uncovered_operator_requires_every_native_mutant_and_no_coverage(self):
        from mutation_analysis.execution.samples import java_next_fallback, java_uncovered_operators

        def record(key, status, tests=0):
            return SimpleNamespace(operator_native="increment", source_path="a.java",
                                   native_mutant_key=key, native_status=status,
                                   number_of_tests_run=tests)

        enumerated = [record("a", "NOT_STARTED"), record("b", "NOT_STARTED")]
        observed = [record("a", "NO_COVERAGE"), record("b", "NO_COVERAGE")]
        self.assertEqual(java_uncovered_operators(enumerated, observed), ["increment"])
        self.assertIsNone(java_next_fallback(enumerated, observed, ["a.java"]))
        for invalid in ([observed[0]], [observed[0], record("b", "RUN_ERROR")],
                        [observed[0], record("other", "NO_COVERAGE")]):
            self.assertEqual(java_uncovered_operators(enumerated, invalid), [])
            with self.assertRaisesRegex(ValueError, "unexecuted operator"):
                java_next_fallback(enumerated, invalid, ["a.java"])

    def test_fallback_audit_rejects_changed_source_and_mutant_identity(self):
        from mutation_analysis.execution.qualification_audit import audit_technical, RunBlockedError
        from mutation_analysis.execution.samples import java_sample

        def record(source, key, status="NOT_STARTED", tests=0):
            return SimpleNamespace(operator_native=MATH, source_path=source, native_mutant_key=key,
                                   native_status=status, number_of_tests_run=tests)

        full = [record("a.java", "a"), record("b.java", "b")]
        sample = [record("a.java", "a", "NO_COVERAGE")]
        fallback = [record("b.java", "b", "KILLED", 1)]
        selection = java_sample(full)
        selection["fallbacks"] = [{"operator": MATH, "source_path": "b.java"}]
        checks = [{"window": window, "stage": stage,
                   "evidence_directory": f"qualification/native/{window}/{stage}", "target_tests": ["tests"]}
                  for window, stage in (("full", "enumeration"), ("sample", "mutation"),
                                        ("fallback-0001", "mutation"))]
        decision = {"mutation_argv": ["test"], "workers": 1, "native_checks": checks, "sample": selection}
        config = SimpleNamespace(language="java", mutation_argv=("test",), workers=1, build_argv=("build",))
        scopes = {"production_files": [{"source_path": "a.java"}, {"source_path": "b.java"}],
                  "windows": {"full": {"files": [{"source_path": "a.java"}, {"source_path": "b.java"}]}}}
        def parse(path, *_args, **_kwargs):
            return full if "/full/" in path.as_posix() else fallback if "/fallback-" in path.as_posix() else sample

        with patch("mutation_analysis.execution.qualification_audit._receipt", return_value={"argv": ["build"]}), \
             patch("mutation_analysis.execution.qualification_audit.scope_groups", return_value={"full": "full"}), \
             patch("mutation_analysis.execution.qualification_audit.selected_classes", return_value=("Class",)), \
             patch("mutation_analysis.execution.qualification_audit.parse_pit_xml", side_effect=parse), \
             patch("mutation_analysis.execution.qualification_audit.audit_pit_execution", return_value={"target_tests": ["tests"]}):
            # Enumeration must remain a dry run; the execution records must not.
            with patch("mutation_analysis.execution.qualification_audit._read", side_effect=lambda directory, _name: {
                "workers": 1, "full_mutation_matrix": False,
                "dry_run": "/full/" in directory.as_posix() + "/"}):
                audit_technical(config, self.root, {"image_digest": "image"}, scopes, {}, decision)
                selection["fallbacks"][0]["source_path"] = "tampered.java"
                with self.assertRaisesRegex(RunBlockedError, "deterministic selection"):
                    audit_technical(config, self.root, {"image_digest": "image"}, scopes, {}, decision)
                selection["fallbacks"][0]["source_path"] = "b.java"
                fallback[0].native_mutant_key = "tampered"
                with self.assertRaisesRegex(RunBlockedError, "mutation identities"):
                    audit_technical(config, self.root, {"image_digest": "image"}, scopes, {}, decision)

    def test_audit_requires_uncovered_operator_record_to_match_evidence(self):
        from mutation_analysis.execution.qualification_audit import audit_technical, RunBlockedError
        from mutation_analysis.execution.samples import java_sample

        full = [SimpleNamespace(operator_native=MATH, source_path="a.java", native_mutant_key="a",
                                native_status="NOT_STARTED", number_of_tests_run=0)]
        observed = [SimpleNamespace(operator_native=MATH, source_path="a.java", native_mutant_key="a",
                                    native_status="NO_COVERAGE", number_of_tests_run=0)]
        selection = java_sample(full)
        selection["uncovered_operators"] = [MATH]
        checks = [{"window": window, "stage": stage,
                   "evidence_directory": f"qualification/native/{window}/{stage}", "target_tests": ["tests"]}
                  for window, stage in (("full", "enumeration"), ("sample", "mutation"))]
        decision = {"mutation_argv": ["test"], "workers": 1, "native_checks": checks, "sample": selection}
        config = SimpleNamespace(language="java", mutation_argv=("test",), workers=1, build_argv=("build",))
        scopes = {"production_files": [{"source_path": "a.java"}],
                  "windows": {"full": {"files": [{"source_path": "a.java"}]}}}
        with patch("mutation_analysis.execution.qualification_audit._receipt", return_value={"argv": ["build"]}), \
             patch("mutation_analysis.execution.qualification_audit.scope_groups", return_value={"full": "full"}), \
             patch("mutation_analysis.execution.qualification_audit.selected_classes", return_value=("Class",)), \
             patch("mutation_analysis.execution.qualification_audit.parse_pit_xml",
                   side_effect=lambda path, *_args, **_kwargs: full if "/full/" in path.as_posix() else observed), \
             patch("mutation_analysis.execution.qualification_audit.audit_pit_execution", return_value={"target_tests": ["tests"]}), \
             patch("mutation_analysis.execution.qualification_audit._read", side_effect=lambda directory, _name: {
                 "workers": 1, "full_mutation_matrix": False, "dry_run": "/full/" in directory.as_posix() + "/"}):
            audit_technical(config, self.root, {"image_digest": "image"}, scopes, {}, decision)
            selection["uncovered_operators"] = []
            with self.assertRaisesRegex(RunBlockedError, "uncovered operators"):
                audit_technical(config, self.root, {"image_digest": "image"}, scopes, {}, decision)

    def test_maven_exact_filter_fixed_profile_timeouts_xml_and_no_test_reduction(self):
        path = materialize_pit_filter(self.root, "maven", ("a.Foo$Inner", "a.Foo"), dry_run=True)
        root = ElementTree.parse(path).getroot()
        values = {element.tag: element.text for element in root.findall("./profiles/profile/properties/*")}
        self.assertEqual(values["targetClasses"], "a.Foo,a.Foo$Inner")
        self.assertEqual(values["mutators"], ",".join(load_profile("java").operators))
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

    def test_json_selection_drives_filter_parser_and_sample_together(self):
        from mutation_analysis.execution.samples import java_sample
        profile = load_profile("java")
        resource = COMPONENT / "mutation_analysis/profiles/pit.json"
        definition = json.loads(resource.read_text())
        definition["operators"] = [item for item in definition["operators"] if item["id"] != "MATH"]
        resources = self.root / "resources"
        (resources / "profiles").mkdir(parents=True)
        (resources / "profiles/pit.json").write_text(json.dumps(definition))
        math_report = self.report(mutation_xml(operator=MATH))
        with patch("mutation_analysis.configuration.profiles.files", return_value=resources):
            config = materialize_pit_filter(self.root / "reduced", "maven", ("a.Foo",), dry_run=True)
            values = ElementTree.parse(config).findtext("./profiles/profile/properties/mutators").split(",")
            self.assertEqual(values, [name for name in profile.operators if name != "MATH"])
            with self.assertRaisesRegex(PitBlockedError, "outside selected profile"):
                parse_pit_xml(math_report, MAPPING, ("src/a/Foo.java",))
            accepted = parse_pit_xml(self.report(mutation_xml(operator=BOUNDARY)), MAPPING, ("src/a/Foo.java",))
            sample = java_sample(accepted)
            self.assertNotIn(MATH, sample["opportunity_counts"])
            self.assertEqual(set(sample["opportunity_counts"]), set(load_profile("java").native_operators))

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
        self.assertIn(f"extension.mutators.set({list(load_profile('java').operators)!r})", text)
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
        java_tests.JavaBuildFixture.setUp(self)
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
            f"mutators=[{', '.join(load_profile('java').operators)}], numberOfThreads=1, "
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
        multiline = options.replace(
            "numberOfThreads=1",
            "argLine=-ea\n    --add-opens java.base/java.lang=ALL-UNNAMED, numberOfThreads=1",
        )
        (execution / "stderr.log").write_text(multiline, encoding="utf-8")
        audit_pit_execution(self.config, self.output, classes, records, dry_run=False)
        with self.assertRaises(PitBlockedError):
            (execution / "stderr.log").write_text(
                multiline.replace("numberOfThreads=1", "numberOfThreads=2"), encoding="utf-8",
            )
            audit_pit_execution(self.config, self.output, classes, records, dry_run=False)
        with self.assertRaisesRegex(PitBlockedError, "missing or ambiguous"):
            (execution / "stderr.log").write_text(multiline[:-1], encoding="utf-8")
            audit_pit_execution(self.config, self.output, classes, records, dry_run=False)
        with self.assertRaisesRegex(PitBlockedError, "missing or ambiguous"):
            (execution / "stderr.log").write_text(multiline + "\n" + options, encoding="utf-8")
            audit_pit_execution(self.config, self.output, classes, records, dry_run=False)
        (execution / "stderr.log").write_text(options, encoding="utf-8")
        for old, new in (("pitest-1.24.0", "pitest-1.19.0"),
                         ("numberOfThreads=1", "numberOfThreads=2"),
                         ("mutators=[" + ", ".join(load_profile("java").operators) + "]", "mutators=[ALL]"), ("excludedClasses=[]", "excludedClasses=[a.Foo]"),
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

    def test_original_failsafe_group_requires_equivalent_baseline_and_sources(self):
        from mutation_analysis.adapters.pit.audit import _original_excluded_group

        root, native, image, _, _ = self.original_exclusion_evidence()
        pom = b'''<project xmlns="http://maven.apache.org/POM/4.0.0">
            <properties><group.name>long-running</group.name></properties>
            <build><plugins><plugin><artifactId>maven-failsafe-plugin</artifactId>
            <configuration><excludedGroups>${group.name}</excludedGroups></configuration>
            </plugin></plugins></build></project>'''
        baseline = ("[DEBUG] Configuring mojo execution 'org.apache.maven.plugins:maven-failsafe-plugin:3.6.0:integration-test:default'\n"
                    "[DEBUG]   (s) excludedGroups = long-running\n[DEBUG] -- end configuration --\n")
        path = "src/test/java/example/SlowIT.java"
        source = b'package example;\n@Tag("long-running")\npublic class SlowIT {}\n'
        entries = [SimpleNamespace(object_type="blob", path=path)]
        with patch("mutation_analysis.execution.baseline.require_baseline", return_value={"image_digest": image}), \
                patch("mutation_analysis.adapters.pit.audit._GitRepository") as git:
            git.return_value.tree_entries.return_value = entries
            def contents(_sha, name):
                return pom if name == "pom.xml" else source
            git.return_value.file_bytes.side_effect = contents
            log = root / "baseline/stdout.log"
            log.write_text(baseline, encoding="utf-8")
            evidence = _original_excluded_group(self.config, native, image, ["long-running"])
            self.assertEqual(evidence["tagged_sources"], [path])
            for changed in (baseline.replace("long-running", "other"), "", baseline + baseline,
                            baseline + "[INFO] Running example.SlowIT\n"):
                with self.subTest(log=changed), self.assertRaises(PitBlockedError):
                    log.write_text(changed, encoding="utf-8")
                    _original_excluded_group(self.config, native, image, ["long-running"])
            log.write_text(baseline, encoding="utf-8")
            for groups in ([], ["other"], ["long-running", "other"]):
                with self.subTest(groups=groups), self.assertRaises(PitBlockedError):
                    _original_excluded_group(self.config, native, image, groups)
            for changed in (b'package example; class SlowIT { @Tag("long-running") void test() {} }',
                            source + b' class Child extends SlowIT {}',
                            source + b' @Tag(SOME_CONSTANT) class Other {}'):
                with self.subTest(source=changed), self.assertRaises(PitBlockedError):
                    source = changed
                    _original_excluded_group(self.config, native, image, ["long-running"])

    def test_recursive_filename_suffix_preserves_native_surefire_exclusions(self):
        root, native, image, pom, baseline = self.original_exclusion_evidence()
        pattern = "**/*PerformanceTest.java"
        pom = pom.replace(b"**/perf/PerformanceTest.java", pattern.encode())
        baseline = baseline.replace("**/perf/PerformanceTest.java", pattern)
        (root / "baseline/stdout.log").write_text(baseline, encoding="utf-8")
        expected = r"^(?:.*\.)*.*PerformanceTest$"
        with patch("mutation_analysis.execution.baseline.require_baseline", return_value={"image_digest": image}), \
                patch("mutation_analysis.adapters.pit.audit._GitRepository") as git:
            git.return_value.file_bytes.return_value = pom
            evidence = _original_suite_exclusions(self.config, native, image, [expected])
            for changed in ([], [expected, "^OtherTest$"], ["^OtherTest$"]):
                with self.subTest(changed=changed), self.assertRaises(PitBlockedError):
                    _original_suite_exclusions(self.config, native, image, changed)
        self.assertEqual(evidence["surefire_excludes"], [pattern])
        import re
        for name in ("PerformanceTest", "p.PerformanceTest", "p.q.CodecPerformanceTest"):
            self.assertRegex(name, expected)
        self.assertIsNone(re.fullmatch(expected, "p.CodecPerformanceTestHelper"))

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
