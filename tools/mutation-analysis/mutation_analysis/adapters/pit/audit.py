"""adapters: pit: audit."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Sequence
from pathlib import Path
from xml.etree import ElementTree
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.history.git import GitRepository as _GitRepository
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.adapters.pit.models import PitBlockedError, PitMutation


def _original_excluded_group(
    config: ProjectConfig, output_dir: Path, image_digest: str, excluded_groups: Sequence[str],
) -> dict[str, object]:
    """Accept a single original Failsafe tag only with anchored baseline evidence."""
    from mutation_analysis.execution.baseline import require_baseline

    if config.build_system != "maven" or len(excluded_groups) != 1:
        raise PitBlockedError("unsupported original excluded groups")
    tag = excluded_groups[0]
    if not re.fullmatch(r"[A-Za-z0-9_-]+", tag):
        raise PitBlockedError("unsupported original excluded group expression")
    roots = [parent for parent in output_dir.resolve().parents
             if parent.name == config.project_id and (parent / "project.lock.json").is_file()]
    if len(roots) != 1:
        raise PitBlockedError("original excluded group lacks baseline root")
    root = roots[0]
    if require_baseline(config, root.parent)["image_digest"] != image_digest:
        raise PitBlockedError("excluded group and baseline image differ")
    git = _GitRepository(config.repository_path)
    pom_bytes = git.file_bytes(config.anchor_sha, "pom.xml")
    try:
        pom = ElementTree.fromstring(pom_bytes)
    except ElementTree.ParseError as error:
        raise PitBlockedError("original excluded group requires a valid anchor POM") from error
    ns = "{http://maven.apache.org/POM/4.0.0}"
    plugins = [plugin for plugin in pom.findall(f"{ns}build/{ns}plugins/{ns}plugin")
               if plugin.findtext(f"{ns}artifactId") == "maven-failsafe-plugin"]
    values = [node.text.strip() if node.text else "" for plugin in plugins
              for node in plugin.findall(f"{ns}configuration/{ns}excludedGroups")]
    if len(values) != 1:
        raise PitBlockedError("original Failsafe excluded group is missing or ambiguous")
    prop = re.fullmatch(r"\$\{([A-Za-z0-9_.-]+)\}", values[0])
    if prop:
        values = [node.text.strip() if node.text else ""
                  for node in pom.findall(f"{ns}properties/{ns}{prop.group(1)}")]
    if values != [tag]:
        raise PitBlockedError("PIT excluded group differs from anchor POM")
    logs = "\n".join(contained_path(root, f"baseline/{name}.log").read_text(encoding="utf-8")
                     for name in ("stdout", "stderr"))
    logs = re.sub(r"\x1b\[[0-9;]*m", "", logs)
    blocks = re.findall(r"\[DEBUG\] Configuring mojo[^\r\n]*maven-failsafe-plugin:[^\r\n]*:integration-test[^\r\n]*\r?\n"
                        r"(.*?)\[DEBUG\] -- end configuration --", logs, flags=re.DOTALL)
    effective = (re.findall(r"\[DEBUG\]\s+\([sf]\) excludedGroups = ([^\r\n]+)", blocks[0])
                 if len(blocks) == 1 else [])
    if effective != [tag]:
        raise PitBlockedError("PIT excluded group differs from effective baseline Failsafe")

    sources = {}
    for entry in git.tree_entries(config.anchor_sha):
        if entry.object_type == "blob" and entry.path.startswith("src/test/") and entry.path.endswith(".java"):
            try:
                sources[entry.path] = git.file_bytes(config.anchor_sha, entry.path).decode("utf-8")
            except UnicodeDecodeError as error:
                raise PitBlockedError("excluded group sources must be UTF-8") from error
    tagged = []
    annotation = re.compile(r'@Tag\s*\(\s*"' + re.escape(tag) + r'"\s*\)\s*(?:public\s+)?class\s+(\w+)')
    for path, source in sources.items():
        if "@Tags" in source or re.search(r"@(?:[\w.]+\.)?Tag\s*\(\s*(?!\")", source):
            raise PitBlockedError("excluded group tag usage requires separate verification")
        if tag not in source:
            continue
        # Refuse composite annotations, method tags, and nonliteral uses rather
        # than guessing whether a baseline test was removed by PIT globally.
        matches = annotation.findall(source)
        uses = re.findall(r'@Tag\s*\(\s*"' + re.escape(tag) + r'"\s*\)', source)
        if len(matches) != len(uses) or "@interface" in source or re.search(r"@[\w.]+\.Tag\s*\(", source):
            raise PitBlockedError("excluded group usage is not a simple class tag")
        if matches:
            package = re.search(r"\bpackage\s+([\w.]+)\s*;", source)
            if len(matches) != 1 or not package:
                raise PitBlockedError("excluded group class is ambiguous")
            tagged.append((path, package.group(1) + "." + matches[0], matches[0]))
    if not tagged:
        raise PitBlockedError("excluded group has no verified tagged class")
    for path, name, simple in tagged:
        if re.search(r"\[INFO\]\s+Running\s+" + re.escape(name) + r"(?:\s|$)", logs):
            raise PitBlockedError("excluded group removes a baseline test")
        if any(re.search(r"\bextends\s+(?:[\w.]+\.)?" + re.escape(simple) + r"\b", text)
               for text in sources.values()):
            raise PitBlockedError("excluded group inheritance requires separate verification")
    return {"contract": "original-failsafe-group-v1", "anchor_sha": config.anchor_sha,
            "image_digest": image_digest, "group": tag,
            "tagged_sources": [path for path, _, _ in tagged],
            "baseline_receipt_path": "baseline/receipt.json"}


def _original_suite_exclusions(
    config: ProjectConfig, output_dir: Path, image_digest: str, excluded_tests: Sequence[str],
) -> dict[str, object]:
    """Bind Maven exclusions to anchor POM and successful effective baseline options."""
    from mutation_analysis.execution.baseline import require_baseline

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
        exact = re.fullmatch(r"(?:\*\*/)?(?:[A-Za-z_$][\w$]*/)*[A-Za-z_$][\w$]*\.java", pattern)
        suffix = re.fullmatch(r"\*\*/\*[A-Za-z_$][\w$]*\.java", pattern)
        if not (exact or suffix):
            raise PitBlockedError(f"unsupported original Surefire exclusion pattern: {pattern}")
        prefix = r"(?:.*\.)*" if pattern.startswith("**/") else ""
        path = pattern[3:] if prefix else pattern
        literal = re.escape(path[:-5].replace("/", "."))
        expected.append("^" + prefix + literal.replace(r"\*", ".*") + "$")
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
    # PIT can embed newlines in Maven's argLine; only indented continuation
    # lines belong to the same log entry, never a subsequent PIT message.
    options = re.findall(r"Running report with (ReportOptions\[[^\n]*(?:\n[ \t]+[^\n]*)*)", logs)
    if (len(options) != 1 or not options[0].rstrip().endswith("]")
            or options[0].count("[") != options[0].count("]")):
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
                "includedGroups", "excludedRunners", "includedTestMethods"):
        if collection(key):
            raise PitBlockedError(f"PIT candidate reduces the available suite or opportunities: {key}")
    excluded_groups = collection("excludedGroups")
    group_evidence = (_original_excluded_group(config, output_dir, request["image_digest"], excluded_groups)
                      if excluded_groups else None)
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
        **({"original_excluded_group": group_evidence} if group_evidence else {}),
    }


def _read_json(root: Path, relative: str) -> dict[str, object]:
    try:
        data = json.loads(contained_path(root, relative).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise PitBlockedError(f"native JSON is not an object: {relative}")
        return data
    except (OSError, ValueError) as error:
        raise PitBlockedError(f"native evidence {relative}: {error}") from error
