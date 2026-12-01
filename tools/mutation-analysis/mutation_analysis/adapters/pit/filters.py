"""adapters: pit: filters."""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path
from xml.etree import ElementTree
from mutation_analysis.evidence.artifacts import write_immutable_bytes
from mutation_analysis.adapters.pit.mapping import validate_binary_name
from mutation_analysis.configuration.profiles import load_profile
from mutation_analysis.adapters.pit.models import PitBlockedError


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
