"""PIT filter and native XML audit foundations; these do not qualify a profile."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree

from mutation_analysis.evidence.artifacts import write_immutable_bytes, write_json_once
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.history.git import GitRepository as _GitRepository
from mutation_analysis.java_mapping import selected_classes, validate_binary_name
from mutation_analysis.oci_executor import DockerOciExecutor
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.configuration.profiles import load_profile


class PitBlockedError(ValueError):
    """Native evidence or a pending methodological decision prevents PIT progress."""


_NATIVE_OPERATORS = {
    "org.pitest.mutationtest.engine.gregor.mutators.ConditionalsBoundaryMutator": "CONDITIONALS_BOUNDARY",
    "org.pitest.mutationtest.engine.gregor.mutators.NegateConditionalsMutator": "NEGATE_CONDITIONALS",
    "org.pitest.mutationtest.engine.gregor.mutators.MathMutator": "MATH",
}
_STATUSES = frozenset({
    "KILLED", "SURVIVED", "NO_COVERAGE", "TIMED_OUT", "NON_VIABLE", "MEMORY_ERROR",
    "RUN_ERROR", "STARTED", "NOT_STARTED",
})


@dataclass(frozen=True)
class PitMutation:
    source_path: str
    binary_class_name: str
    mutated_method: str
    method_description: str
    line_number: int
    operator_native: str
    indexes: tuple[int, ...]
    blocks: tuple[int, ...]
    native_status: str
    number_of_tests_run: int
    description: str

    @property
    def native_mutant_key(self) -> str:
        """Retain bytecode location; descriptions and status do not define identity."""
        return json.dumps([
            self.binary_class_name, self.mutated_method, self.method_description,
            self.operator_native, list(self.indexes), list(self.blocks),
        ], ensure_ascii=False, separators=(",", ":"))


def materialize_pit_filter(
    output_dir: Path, build_system: str, classes: Sequence[str], *, dry_run: bool, workers: int = 1,
) -> Path:
    """Emit exact targets with the entire test suite available in both build systems."""
    if isinstance(classes, (str, bytes)) or not classes:
        raise PitBlockedError("empty scope must not materialize a PIT filter")
    for name in classes:
        validate_binary_name(name)
    if build_system not in {"maven", "gradle"}:
        raise PitBlockedError("unknown PIT build system")
    if type(dry_run) is not bool:
        raise PitBlockedError("dry_run must be boolean")
    if type(workers) is not int or workers < 1:
        raise PitBlockedError("workers must be a positive integer")
    profile = load_profile("java")
    if build_system == "gradle":
        return write_immutable_bytes(output_dir, "filter", _gradle_filter(classes, dry_run=dry_run, workers=workers))
    root = ElementTree.Element("settings")
    profiles = ElementTree.SubElement(root, "profiles")
    selected = ElementTree.SubElement(profiles, "profile")
    ElementTree.SubElement(selected, "id").text = "mutation-analysis-pit"
    properties = ElementTree.SubElement(selected, "properties")
    targets = ",".join(sorted(set(classes)))
    operators = ",".join(profile.operators)
    # Native Maven properties work without a candidate-specific POM bridge.
    # Retain the documented aliases for projects that already bind those properties.
    values = {
        "targetClasses": targets, "mutators": operators,
        "pitest.targetClasses": targets, "pitest.mutators": operators,
        "reportsDirectory": "/output/raw", "pitest.reportDirectory": "/output/raw",
        "outputFormats": "XML", "timestampedReports": "false", "threads": str(workers),
        "fullMutationMatrix": "false",
        "timeoutFactor": "1.25", "timeoutConstant": "4000",
        "pit.dryRun": str(dry_run).lower(), "verbose": "true",
    }
    for key, value in sorted(values.items()):
        ElementTree.SubElement(properties, key).text = value
    active = ElementTree.SubElement(root, "activeProfiles")
    ElementTree.SubElement(active, "activeProfile").text = "mutation-analysis-pit"
    ElementTree.indent(root, space="  ")
    return write_immutable_bytes(output_dir, "filter", ElementTree.tostring(
        root, encoding="utf-8", xml_declaration=True,
    ) + b"\n")


def _gradle_filter(classes: Sequence[str], *, dry_run: bool = False, workers: int = 1) -> bytes:
    """Configure extension after evaluation and record task properties before JavaExec."""
    targets = ", ".join("'" + name.replace("\\", "\\\\").replace("'", "\\'") + "'"
                        for name in sorted(set(classes)))
    operators = ", ".join(f"'{name}'" for name in load_profile("java").operators)
    script = """import groovy.json.JsonOutput

gradle.projectsEvaluated {
    gradle.rootProject.allprojects { project ->
        if (project.plugins.hasPlugin('info.solidsoft.pitest')) {
            def extension = project.extensions.getByName('pitest')
            extension.pitestVersion.set('1.24.0')
            extension.targetClasses.set([TARGETS])
            // Keep all available tests independent of the temporal production targets.
            extension.targetTests.set(['*'])
            extension.mutators.set([OPERATORS])
            extension.outputFormats.set(['XML'])
            extension.timestampedReports.set(false)
            extension.reportDir.set(new File('/output/raw'))
            extension.threads.set(WORKERS)
            extension.fullMutationMatrix.set(false)
            extension.timeoutFactor.set(new BigDecimal('1.25'))
            extension.timeoutConstInMillis.set(4000)
            extension.verbosity.set('VERBOSE_NO_SPINNER')
            project.tasks.named('pitest').configure { task ->
                DRY_RUN_ARGUMENTS
                task.doFirst {
                    def artifacts = project.configurations.getByName('pitest')
                        .resolvedConfiguration.resolvedArtifacts
                    def versions = artifacts.findAll {
                        it.moduleVersion.id.group == 'org.pitest' && it.name == 'pitest-command-line'
                    }.collect { it.moduleVersion.id.version }.unique()
                    def plugin = project.plugins.getPlugin('info.solidsoft.pitest')
                    def pluginJar = plugin.class.protectionDomain.codeSource.location.path
                    def evidence = [
                        tool_versions: versions,
                        gradle_version: gradle.gradleVersion,
                        plugin_jar: pluginJar,
                        target_classes: task.targetClasses.get().sort(),
                        target_tests: task.targetTests.get().sort(),
                        mutators: task.mutators.get().sort(),
                        output_formats: task.outputFormats.get().sort(),
                        timestamped_reports: task.timestampedReports.get(),
                        report_directory: task.reportDir.get().asFile.absolutePath,
                        threads: task.threads.get(),
                        timeout_factor: task.timeoutFactor.get(),
                        timeout_constant: task.timeoutConstInMillis.get()
                    ]
                    def output = new File('/output/raw/effective-options-' +
                        project.path.replace(':', '_') + '.json')
                    output.parentFile.mkdirs()
                    output.text = JsonOutput.prettyPrint(JsonOutput.toJson(evidence)) + '\\n'
                }
            }
        }
    }
}
"""
    dry_arguments = ("task.argumentProviders.add({ ['--dryRun', 'true'] } as "
                     "org.gradle.process.CommandLineArgumentProvider)") if dry_run else ""
    replacements = {"OPERATORS": operators, "TARGETS": targets,
                    "WORKERS": str(workers), "DRY_RUN_ARGUMENTS": dry_arguments}
    return re.sub(r"\b(?:OPERATORS|TARGETS|WORKERS|DRY_RUN_ARGUMENTS)\b",
                  lambda match: replacements[match.group()], script).encode("utf-8")


def parse_pit_xml(
    path: Path, mapping: Mapping[str, Sequence[str]], source_paths: Sequence[str],
    *, dry_run: bool = False,
) -> tuple[PitMutation, ...]:
    """Audit every record; never discard out-of-scope classes or unwanted mutators."""
    allowed = set(selected_classes(mapping, source_paths))
    by_class: dict[str, str] = {}
    for source in sorted(mapping):
        for name in mapping[source]:
            if name in by_class:
                raise PitBlockedError(f"class has multiple source mappings: {name}")
            by_class[name] = source
    if path.is_symlink() or not path.is_file():
        raise PitBlockedError("PIT XML must be a regular preserved file")
    try:
        data = path.read_bytes()
        if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
            raise PitBlockedError("PIT XML must not declare entities")
        root = ElementTree.fromstring(data)
    except (OSError, ElementTree.ParseError) as error:
        raise PitBlockedError(f"PIT XML is missing or truncated: {path}") from error
    # In PIT 1.24.0, partial is XMLReportListener.partialCoverage, not completion.
    # Command/summary/status/identity checks below establish report completeness.
    if root.tag != "mutations" or root.get("partial") not in {"false", "true"}:
        raise PitBlockedError("PIT XML requires a known native partial-coverage flag")
    records = []
    keys: set[str] = set()
    for element in root:
        if element.tag != "mutation":
            raise PitBlockedError(f"unexpected PIT report element: {element.tag}")
        children = list(element)
        if len({child.tag for child in children}) != len(children):
            raise PitBlockedError("duplicate PIT mutation field")

        def text(name: str) -> str:
            value = element.findtext(name)
            if value is None or not value.strip():
                raise PitBlockedError(f"PIT mutation missing field: {name}")
            return value.strip()

        def integer(value: str | None, label: str, minimum: int = 0) -> int:
            if value is None or not value.isdecimal() or int(value) < minimum:
                raise PitBlockedError(f"PIT mutation invalid integer: {label}")
            return int(value)

        def numbers(name: str, child_name: str) -> tuple[int, ...]:
            parent = element.find(name)
            if parent is None or not len(parent) or any(child.tag != child_name for child in parent):
                raise PitBlockedError(f"PIT mutation missing structural location: {name}")
            return tuple(integer(child.text, child_name) for child in parent)

        name, operator = text("mutatedClass"), text("mutator")
        if name not in allowed:
            raise PitBlockedError(f"PIT class outside selected map: {name}")
        if Path(by_class[name]).name != text("sourceFile"):
            raise PitBlockedError("PIT SourceFile conflicts with the verified mapping")
        if operator not in _NATIVE_OPERATORS:
            raise PitBlockedError(f"PIT mutator outside selected profile: {operator}")
        status = element.get("status")
        if status not in _STATUSES or (not dry_run and status in {"STARTED", "NOT_STARTED"}):
            raise PitBlockedError(f"PIT unknown or unfinished native status: {status}")
        record = PitMutation(
            by_class[name], name, text("mutatedMethod"), text("methodDescription"),
            integer(text("lineNumber"), "lineNumber", 1), operator,
            numbers("indexes", "index"), numbers("blocks", "block"), status,
            integer(element.get("numberOfTestsRun"), "numberOfTestsRun"), text("description"),
        )
        if record.native_mutant_key in keys:
            raise PitBlockedError("duplicate PIT native mutant identity")
        keys.add(record.native_mutant_key)
        records.append(record)
    if not records:
        raise PitBlockedError("PIT report has no mutation opportunities")
    return tuple(sorted(records, key=lambda record: (
        record.source_path, record.line_number, record.operator_native, record.native_mutant_key,
    )))


def execute_pit(
    config: ProjectConfig, image_digest: str, mapping: Mapping[str, Sequence[str]],
    source_paths: Sequence[str], output_dir: Path, *, dry_run: bool,
    executor: DockerOciExecutor | None = None,
) -> tuple[PitMutation, ...]:
    """Preserve native attempt and audited records, without claiming qualification."""
    if config.language != "java" or config.pit_argv is None:
        raise PitBlockedError("PIT requires a Java configuration")
    classes = selected_classes(mapping, source_paths)
    if not classes:
        return ()
    filter_path = materialize_pit_filter(output_dir, config.build_system, classes, dry_run=dry_run, workers=config.workers)
    argv = tuple("/input/filter" if item == "{filter}" else item for item in config.pit_argv)
    write_json_once(output_dir, "request.json", {
        "anchor_sha": config.anchor_sha, "image_digest": image_digest,
        "argv": list(argv), "target_classes": list(classes), "dry_run": dry_run,
        "profile": {"tool": config.profile.tool, "version": config.profile.version,
                    "operators": list(config.profile.operators), "qualified": False},
        "timeout_factor": 1.25, "timeout_constant_milliseconds": 4000,
        "workers": config.workers, "full_mutation_matrix": False,
    })
    runner = executor or DockerOciExecutor(user=config.container_user)
    native = runner.execute(
        image_digest=image_digest, checkout_path=config.repository_path, argv=argv,
        cwd=".", env={}, timeout=config.mutation_timeout_seconds,
        input_files={"filter": filter_path}, capture_paths=(), output_dir=output_dir / "execution",
    )
    if native.state != "completed" or native.native_exit_code != 0 or native.timed_out:
        raise PitBlockedError(f"PIT command failed or incomplete; evidence: {native.receipt_path}")
    report = contained_path(output_dir, "execution/native/output/raw/mutations.xml")
    return parse_pit_xml(report, mapping, source_paths, dry_run=dry_run)


def _original_suite_exclusions(
    config: ProjectConfig, output_dir: Path, image_digest: str, excluded_tests: Sequence[str],
) -> dict[str, object]:
    """Bind Maven exclusions to anchor POM and successful effective baseline options."""
    from mutation_analysis.baseline import require_baseline

    if config.build_system != "maven":
        raise PitBlockedError("original test exclusions require supported Maven baseline evidence")
    roots = [parent for parent in output_dir.resolve().parents
             if parent.name == config.project_id and (parent / "project.lock.json").is_file()]
    if len(roots) != 1:
        raise PitBlockedError("original test exclusions lack an unambiguous baseline root")
    root = roots[0]
    lock = require_baseline(config, root.parent)
    if lock["image_digest"] != image_digest:
        raise PitBlockedError("test exclusions and baseline image differ")
    pom_bytes = _GitRepository(config.repository_path).file_bytes(config.anchor_sha, "pom.xml")
    try:
        pom = ElementTree.fromstring(pom_bytes)
    except ElementTree.ParseError as error:
        raise PitBlockedError("original test exclusions require a valid anchor POM") from error
    namespace = "{http://maven.apache.org/POM/4.0.0}"
    plugins = [plugin for plugin in pom.findall(f"{namespace}build/{namespace}plugins/{namespace}plugin")
               if plugin.findtext(f"{namespace}artifactId") == "maven-surefire-plugin"
               and plugin.findtext(f"{namespace}groupId", "org.apache.maven.plugins") == "org.apache.maven.plugins"]
    if not plugins and not excluded_tests:
        return {}
    if len(plugins) != 1:
        raise PitBlockedError("original test exclusions require one explicit anchor Surefire configuration")
    patterns = [node.text.strip() if node.text else "" for node in
                plugins[0].findall(f"{namespace}configuration/{namespace}excludes/{namespace}exclude")]
    if not patterns and not excluded_tests:
        return {}
    if not patterns or len(set(patterns)) != len(patterns):
        raise PitBlockedError("original Surefire exclusions are absent or ambiguous")
    # Conservative subset of Maven file patterns; never compare broad regexes
    # by guessing their meaning or accepting a candidate-specific allowlist.
    expected = []
    for pattern in patterns:
        if not re.fullmatch(r"(?:\*\*/)?(?:[A-Za-z_$][\w$]*/)*[A-Za-z_$][\w$]*\.java", pattern):
            raise PitBlockedError(f"unsupported original Surefire exclusion pattern: {pattern}")
        prefix = r"(?:.*\.)*" if pattern.startswith("**/") else ""
        path = pattern[3:] if prefix else pattern
        expected.append("^" + prefix + re.escape(path[:-5].replace("/", ".")) + "$")
    baseline_logs = "\n".join(contained_path(root, f"baseline/{name}.log").read_text(encoding="utf-8")
                              for name in ("stdout", "stderr"))
    baseline_logs = re.sub(r"\x1b\[[0-9;]*m", "", baseline_logs)
    configurations = re.findall(
        r"\[DEBUG\] Configuring mojo[^\r\n]*maven-surefire-plugin:[^\r\n]*:test[^\r\n]*\r?\n"
        r"(.*?)\[DEBUG\] -- end configuration --", baseline_logs, flags=re.DOTALL,
    )
    effective = (re.findall(r"\[DEBUG\]\s+\([sf]\) excludes = \[([^\]\r\n]*)\]", configurations[0])
                 if len(configurations) == 1 else [])
    if len(effective) != 1:
        raise PitBlockedError("original test exclusions require one effective Surefire baseline excludes record; use Maven -X")
    baseline_patterns = [item.strip() for item in effective[0].split(",") if item.strip()]
    if sorted(baseline_patterns) != sorted(patterns) or sorted(excluded_tests) != sorted(expected):
        raise PitBlockedError("PIT test exclusions differ from anchor POM or effective baseline")
    return {"contract": "original-default-suite-v1", "anchor_sha": config.anchor_sha,
            "image_digest": image_digest, "source_path": "pom.xml",
            "source_sha256": hashlib.sha256(pom_bytes).hexdigest(),
            "surefire_excludes": sorted(patterns), "pit_excluded_test_classes": sorted(expected),
            "baseline_receipt_path": "baseline/receipt.json"}


def audit_pit_execution(
    config: ProjectConfig, output_dir: Path, classes: Sequence[str],
    records: Sequence[PitMutation], *, dry_run: bool,
) -> dict[str, object]:
    """Require successful native receipt, consumed options, version and complete count."""
    receipt = _read_json(output_dir, "execution/receipt.json")
    request = _read_json(output_dir, "request.json")
    if (receipt.get("state") != "completed" or receipt.get("native_exit_code") != 0
            or receipt.get("timed_out") or receipt.get("errors")
            or receipt.get("anchor_sha") != config.anchor_sha
            or receipt.get("image_digest") != request.get("image_digest")
            or receipt.get("argv") != request.get("argv")):
        raise PitBlockedError("PIT receipt is missing, partial or inconsistent")
    stdout = contained_path(output_dir, "execution/stdout.log").read_text(encoding="utf-8")
    stderr = contained_path(output_dir, "execution/stderr.log").read_text(encoding="utf-8")
    logs = re.sub(r"\x1b\[[0-9;]*m", "", stdout + "\n" + stderr)
    summaries = re.findall(r">> Generated (\d+) mutations Killed \d+", logs)
    if len(summaries) != 1 or int(summaries[0]) != len(records):
        raise PitBlockedError("PIT summary and XML disagree or a complete native summary is missing")
    options = re.findall(r"Running report with (ReportOptions\[[^\n]+)", logs)
    if len(options) != 1:
        raise PitBlockedError("PIT effective native ReportOptions are missing or ambiguous")
    native = options[0]

    def collection(name: str) -> list[str]:
        values = re.findall(r"\b" + re.escape(name) + r"=\[([^\]]*)\]", native)
        if len(values) != 1:
            raise PitBlockedError(f"PIT effective option missing: {name}")
        return [item.strip() for item in values[0].split(",") if item.strip()]

    def scalar(name: str) -> str:
        values = re.findall(r"\b" + re.escape(name) + r"=([^,\]]+)", native)
        if len(values) != 1:
            raise PitBlockedError(f"PIT effective option missing: {name}")
        return values[0].strip().strip("'")

    expected = {
        "numberOfThreads": str(config.workers), "timeoutFactor": "1.25", "timeoutConstant": "4000",
        "shouldCreateTimestampedReports": "false", "reportDir": "/output/raw",
        "mode": "DRY_RUN" if dry_run else "NORMAL", "skipFailingTests": "false",
    }
    for key, value in expected.items():
        if scalar(key) != value:
            raise PitBlockedError(f"PIT ignored or overrode fixed option: {key}")
    if "full_mutation_matrix" in request and scalar("fullMutationMatrix") != "false":
        raise PitBlockedError("PIT must stop testing a mutant after detection")
    if set(collection("targetClasses")) != set(classes):
        raise PitBlockedError("PIT ignored exact class filter")
    if set(collection("mutators")) != set(config.profile.operators) or collection("outputs") != ["XML"]:
        raise PitBlockedError("PIT ignored selected mutators or XML output")
    for key in ("excludedMethods", "excludedClasses",
                "excludedGroups", "includedGroups", "excludedRunners", "includedTestMethods"):
        if collection(key):
            raise PitBlockedError(f"PIT candidate reduces the available suite or opportunities: {key}")
    excluded_tests = collection("excludedTestClasses")
    baseline_debug = config.build_system == "maven" and any(
        argument in {"-X", "--debug"} for argument in config.baseline_argv)
    suite_exclusions = (_original_suite_exclusions(config, output_dir, request["image_digest"], excluded_tests)
                        if excluded_tests or baseline_debug else None)
    versions = set(re.findall(r"pitest-(\d+\.\d+\.\d+)\.jar", native))
    if versions != {config.profile.version}:
        raise PitBlockedError(f"effective PIT engine version differs: {sorted(versions)}")
    plugin_version = None
    if config.build_system == "maven":
        goal_versions = re.findall(r"--- pitest:([0-9.]+):mutationCoverage", stdout)
        if goal_versions != [config.profile.version]:
            raise PitBlockedError("effective Maven PIT plugin version differs or is missing")
        plugin_version = goal_versions[0]
    else:
        raw_root = contained_path(output_dir, "execution/native/output/raw")
        snapshots = sorted(raw_root.glob("effective-options-*.json"))
        if len(snapshots) != 1:
            raise PitBlockedError("Gradle requires one unambiguous native options snapshot/report")
        snapshot = _read_json(raw_root, snapshots[0].name)
        if (snapshot.get("tool_versions") != [config.profile.version]
                or snapshot.get("target_tests") != ["*"]
                or sorted(snapshot.get("target_classes", [])) != sorted(classes)
                or sorted(snapshot.get("mutators", [])) != sorted(config.profile.operators)
                or collection("targetTests") != ["^.*$"]):
            raise PitBlockedError("Gradle did not consume the fixed tool/classes/full-suite configuration")
        match = re.search(r"gradle-pitest-plugin-([0-9.]+)\.jar", str(snapshot.get("plugin_jar")))
        if not match:
            raise PitBlockedError("native Gradle PIT plugin version is missing")
        plugin_version = match[1]
    return {
        "tool_version": config.profile.version, "plugin_version": plugin_version,
        "target_classes": sorted(classes), "target_tests": collection("targetTests"),
        "mutators": list(config.profile.operators), "mutation_count": len(records),
        "report_options": native, "receipt_path": "execution/receipt.json",
        "native_xml_path": "execution/native/output/raw/mutations.xml",
        **({"original_suite_exclusions": suite_exclusions} if suite_exclusions else {}),
    }


def _read_json(root: Path, relative: str) -> dict[str, object]:
    try:
        data = json.loads(contained_path(root, relative).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise PitBlockedError(f"native JSON is not an object: {relative}")
        return data
    except (OSError, ValueError) as error:
        raise PitBlockedError(f"native evidence {relative}: {error}") from error


def qualify_pit(
    config: ProjectConfig, output: Path, *, executor: DockerOciExecutor | None = None,
) -> Path:
    """Validate distinct native filters and a representative technical sample."""
    if config.language != "java":
        raise PitBlockedError("PIT requires a Java configuration")
    from mutation_analysis.qualification import qualify_java
    return qualify_java(config, output, executor=executor)
