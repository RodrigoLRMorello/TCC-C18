"""PIT filter and native XML audit foundations; these do not qualify a profile."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree

from mutation_analysis.artifacts import write_immutable_bytes, write_json_once
from mutation_analysis.baseline import require_baseline
from mutation_analysis.config import ProjectConfig
from mutation_analysis.history_scopes import _GitRepository, build_temporal_scopes, validate_checkout
from mutation_analysis.java_mapping import build_java_mapping, selected_classes, validate_binary_name
from mutation_analysis.oci_executor import DockerOciExecutor, OciExecutionError
from mutation_analysis.paths import contained_path
from mutation_analysis.profiles import load_profile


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
    output_dir: Path, build_system: str, classes: Sequence[str], *, dry_run: bool,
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
    profile = load_profile("java")
    if build_system == "gradle":
        if dry_run:
            raise PitBlockedError("Gradle enumeration uses complete execution XML; no dry-run API assumed")
        return write_immutable_bytes(output_dir, "filter", _gradle_filter(classes))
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
        "outputFormats": "XML", "timestampedReports": "false", "threads": "1",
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


def _gradle_filter(classes: Sequence[str]) -> bytes:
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
            extension.threads.set(1)
            extension.timeoutFactor.set(new BigDecimal('1.25'))
            extension.timeoutConstInMillis.set(4000)
            extension.verbosity.set('VERBOSE_NO_SPINNER')
            project.tasks.named('pitest').configure { task ->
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
    return script.replace("OPERATORS", operators).replace("TARGETS", targets).encode("utf-8")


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
    filter_path = materialize_pit_filter(output_dir, config.build_system, classes, dry_run=dry_run)
    argv = tuple("/input/filter" if item == "{filter}" else item for item in config.pit_argv)
    write_json_once(output_dir, "request.json", {
        "anchor_sha": config.anchor_sha, "image_digest": image_digest,
        "argv": list(argv), "target_classes": list(classes), "dry_run": dry_run,
        "profile": {"tool": config.profile.tool, "version": config.profile.version,
                    "operators": list(config.profile.operators), "qualified": False},
        "timeout_factor": 1.25, "timeout_constant_milliseconds": 4000,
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
        "numberOfThreads": "1", "timeoutFactor": "1.25", "timeoutConstant": "4000",
        "shouldCreateTimestampedReports": "false", "reportDir": "/output/raw",
        "mode": "DRY_RUN" if dry_run else "NORMAL", "skipFailingTests": "false",
    }
    for key, value in expected.items():
        if scalar(key) != value:
            raise PitBlockedError(f"PIT ignored or overrode fixed option: {key}")
    if set(collection("targetClasses")) != set(classes):
        raise PitBlockedError("PIT ignored exact class filter")
    if set(collection("mutators")) != set(config.profile.operators) or collection("outputs") != ["XML"]:
        raise PitBlockedError("PIT ignored selected mutators or XML output")
    for key in ("excludedMethods", "excludedClasses", "excludedTestClasses",
                "excludedGroups", "includedGroups", "excludedRunners", "includedTestMethods"):
        if collection(key):
            raise PitBlockedError(f"PIT candidate reduces the available suite or opportunities: {key}")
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
    """Preserve project-native capability checks, keeping corpus qualification separate."""
    if config.language != "java":
        raise PitBlockedError("PIT native checks require Java")
    lock = require_baseline(config, output)
    root = contained_path(output, config.project_id)
    if (root / "qualification").exists():
        raise PitBlockedError("qualification evidence already exists; use a fresh baseline/output")
    profile = {"tool": config.profile.tool, "version": config.profile.version,
               "operators": list(config.profile.operators), "qualified": False}
    write_json_once(root, "qualification/profile.json", profile)
    state, reason = "blocked", None
    evidence: list[dict[str, object]] = []
    observations: list[dict[str, object]] = []
    try:
        scopes = build_temporal_scopes(
            config.repository_path, config.anchor_sha, config.production_roots,
            config.excluded_paths, config.language,
        )
        mapping = build_java_mapping(config, output, executor=executor, scopes=scopes)
        full_paths = scopes.source_paths("full")
        windows = ["full"]
        if scopes.source_paths("3") and scopes.source_paths("3") != full_paths:
            windows.append("3")
        full_tests = None
        full_records: tuple[PitMutation, ...] = ()
        for window in windows:
            paths = scopes.source_paths(window)
            classes = selected_classes(mapping, paths)
            enumerated = None
            if config.build_system == "maven":
                directory = root / f"qualification/native/{window}/enumeration"
                enumerated = execute_pit(config, lock["image_digest"], mapping, paths,
                                         directory, dry_run=True, executor=executor)
                audit = audit_pit_execution(config, directory, classes, enumerated, dry_run=True)
                audit.update(window=window, stage="enumeration",
                             evidence_directory=f"qualification/native/{window}/enumeration")
                evidence.append(audit)
            directory = root / f"qualification/native/{window}/mutation"
            records = execute_pit(config, lock["image_digest"], mapping, paths,
                                  directory, dry_run=False, executor=executor)
            audit = audit_pit_execution(config, directory, classes, records, dry_run=False)
            audit.update(window=window, stage="mutation",
                         enumeration_separate=enumerated is not None,
                         evidence_directory=f"qualification/native/{window}/mutation")
            evidence.append(audit)
            if enumerated is not None and {
                item.native_mutant_key for item in enumerated
            } != {item.native_mutant_key for item in records}:
                raise PitBlockedError("PIT enumeration/execution native identities disagree")
            if window == "full":
                full_tests, full_records = audit["target_tests"], records
            elif audit["target_tests"] != full_tests:
                raise PitBlockedError("PIT changed available tests when restricting production")
        git = _GitRepository(config.repository_path)
        for native_id, selected_id in _NATIVE_OPERATORS.items():
            matches = [item for item in full_records if item.operator_native == native_id]
            executed = [item for item in matches if item.number_of_tests_run > 0
                        and item.native_status in {"KILLED", "SURVIVED", "TIMED_OUT"}]
            if not matches or not executed:
                raise PitBlockedError(f"operator lacks native opportunity/execution: {selected_id}")
            sample = executed[0]
            lines = git.file_bytes(config.anchor_sha, sample.source_path).decode("utf-8").splitlines()
            if sample.line_number > len(lines):
                raise PitBlockedError("PIT source line falls outside the canonical source")
            observations.append({
                "selected_id": selected_id, "operator_native": native_id,
                "opportunity_count": len(matches), "executed_count": len(executed),
                "source_path": sample.source_path, "line_number": sample.line_number,
                "source_line": lines[sample.line_number - 1], "native_description": sample.description,
                "native_mutant_key": sample.native_mutant_key, "native_status": sample.native_status,
            })
        validate_checkout(config.repository_path, config.anchor_sha)
        state = "complete"
    except (ValueError, OSError, OciExecutionError) as error:
        reason = str(error)
    path = write_json_once(root, "qualification/decision.json", {
        "state": state, "reason": reason, "anchor_sha": config.anchor_sha,
        "image_digest": lock["image_digest"], "profile": profile,
        "tool_version": config.profile.version if state == "complete" else None,
        "native_checks": evidence, "operator_observations": observations,
        "candidate_acceptance": "not-evaluated; corpus decision belongs to M13",
        "limitations": ["Native implementation proof does not qualify a research profile or corpus candidate."],
    })
    if state != "complete":
        raise PitBlockedError(f"{reason}; evidence: {path}")
    return path
