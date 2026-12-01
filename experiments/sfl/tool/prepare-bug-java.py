"""Stages 4-5 for one Defects4J bug: checkout, reproduction, Maven baseline and Jaguar2.

Usage (on the host, Docker Desktop running):
    python prepare-bug-java.py --project Csv --bug 16

Drives two Docker images on the volume sfl-d4j-work (mounted at /work):
    defects4j:3.0.1                     checkout, defects4j test, export
    maven:3.9.16-eclipse-temurin-11     mvn test without and with Jaguar2 0.0.2
Steps (the manual Csv-1 procedure, docs/csv-1-runbook-pt-br.md, made repeatable):
    1. checkout buggy and fixed into /work/<project>-<bug>/{buggy,fixed}
    2. defects4j test on both: the buggy version must fail exactly the inventory's
       trigger tests and the fixed version must pass (Defects4J already removes the
       broken and flaky tests at checkout)
    3. export dir.src.classes (the --src-dir of run-bug-java.py)
    4. copy buggy -> buggy-maven and run Maven with the ORIGINAL pom: it must run the
       same tests and fail the same ones as defects4j test (check M3)
    5. edit the pom of the copy (4 Jaguar2 dependencies, jacoco-maven-plugin 0.8.7
       prepare-agent, surefire listener and jaguar2.classesDirs) and run Maven again
    6. the totals in jaguar2.xml must equal the baseline (F failing, P passing)
    7. everything is copied to experiments/sfl/bugs/<project>-<bug>/

Exit codes: 0 ok, 1 error, 2 bug not reproduced by Defects4J, 4 Maven differs from
Defects4J, 5 Jaguar2 totals differ from the baseline.
"""

import argparse
import csv
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ElementTree
from pathlib import Path

HERE = Path(__file__).resolve().parent
D4J_IMAGE = "defects4j:3.0.1"
MAVEN_IMAGE = "maven:3.9.16-eclipse-temurin-11"
VOLUME = "sfl-d4j-work"

JAGUAR_VERSION = "0.0.2"
JAGUAR_ARTIFACTS = ["jaguar2-junit4", "jaguar2-jacoco-provider", "jaguar2-csv-exporter",
                    "jaguar2-xml-exporter"]
JACOCO_VERSION = "0.8.7"  # the JaCoCo version Jaguar2 0.0.2 is built with
LISTENER = "br.usp.each.saeg.jaguar2.junit.JaguarJUnitRunListener"
SUREFIRE_VERSION = "2.22.2"  # supports the listener
JUNIT_FOR_LISTENER = "4.12"  # only for poms on JUnit 3; the newest version the bugs use
# Test libraries that bring ASM 3 (org.objectweb.asm.ClassVisitor is an interface there),
# replaced, only in the Jaguar2 copy, by the same version with ASM repackaged inside.
# JaCoCo needs ASM 9 when Jaguar2 analyses the coverage at the end of the run, and both
# share the test classpath (JacksonDatabind-8, 9 and 12: IncompatibleClassChangeError,
# empty jaguar2.xml).
REPACKAGED_FOR_LISTENER = {("cglib", "cglib"): "cglib-nodep",
                           ("org.codehaus.groovy", "groovy"): "groovy-all"}

# The same for every bug: one surefire that supports listeners, the parent's own JaCoCo
# profile (0.6/0.7, activated by src/site/resources/profile.jacoco) switched off so only
# our agent runs, and two release checks that the tests do not need.
MAVEN_OPTIONS = ["--batch-mode", "--no-transfer-progress", "-Dmaven.repo.local=/work/tools/m2",
                 f"-Dcommons.surefire.version={SUREFIRE_VERSION}", "-P", "!jacoco",
                 "-Drat.skip=true", "-Danimal.sniffer.skip=true",
                 # old parents declare iso-8859-1, but the sources are UTF-8 (Codec)
                 "-Dcommons.encoding=UTF-8", "-Dproject.build.sourceEncoding=UTF-8"]
# Java 11 compiles nothing older than 6; newer levels are kept (the code may need them).
OLD_JAVA_LEVELS = {"1.3", "1.4", "1.5"}
JAVA_OVERRIDE = ["-Dmaven.compile.source=1.6", "-Dmaven.compile.target=1.6",
                 "-Dmaven.compiler.source=1.6", "-Dmaven.compiler.target=1.6"]

# What Defects4J does for a project in its own build and that the original pom does not,
# applied to the pom before the baseline so that Maven runs the benchmark's test suite.
# Codec: Codec.build.xml excludes PhoneticEngineTest, and the checkout puts
# commons-lang3 3.8.1 first on the classpath (3.3.2 throws a NullPointerException in
# SystemUtils.isJavaVersionAtLeast on Java 11, failing DigestUtilsTest.testSha224).
# Compress: Compress.build.xml leaves out abstract-named tests and SevenZNativeHeapTest,
# and its include patterns do not match *Tests.java, which surefire runs by default.
# Its generated build compiles as ISO-8859-1, and old test sources are not valid UTF-8.
# JacksonCore: Defects4J lists three JUnit 4 Parameterized classes as broken in its
# failing_tests ("has no public constructor TestCase"), so it never runs them; no other
# project of the scope has a class-level entry there. The parent
# jackson-base 2.10.0-SNAPSHOT of bug 24 (January 2019) is gone from the repositories;
# 2.9.8, the last release before it, gives the classpath of its maven-build.xml
# (junit 4.12, hamcrest-core 1.3, Java 1.6).
PROJECT_ALIGNMENT = {
    "Codec": {"excludes": ["**/*PhoneticEngineTest.java"],
              "dependencies": {"commons-lang3": "3.8.1"}},
    "Compress": {"excludes": ["**/*Abstract*Test.java", "**/*Tests.java",
                              "**/archivers/sevenz/SevenZNativeHeapTest.java"],
                 "encoding": "ISO-8859-1"},
    "JacksonCore": {"excludes": ["**/read/TrailingCommasTest.java",
                                 "**/async/AsyncMissingValuesInArrayTest.java",
                                 "**/async/AsyncMissingValuesInObjectTest.java"],
                    "parents": {"2.10.0-SNAPSHOT": "2.9.8"}},
    # JacksonDatabind-96 (May 2018) and 108 (January 2019): parents gone like JacksonCore-24,
    # replaced by the last release before each bug. The library versions the parent set
    # (jackson-core, jackson-annotations) are pinned to the ones of Defects4J's build,
    # -SNAPSHOT jars included (d4j_build_versions).
    "JacksonDatabind": {"parents": {"2.9.6-SNAPSHOT": "2.9.5", "2.10.0-SNAPSHOT": "2.9.8"}},
    # Gson-1 (2010) binds the Cobertura plugin to the clean phase; it needs tools.jar,
    # which Java 11 no longer has, and stops the build. It measures coverage only, and
    # Defects4J's build does not use it.
    "Gson": {"remove_plugins": ["cobertura-maven-plugin"]},
}


class PrepareError(Exception):
    def __init__(self, message, code=1):
        super().__init__(message)
        self.code = code


# --- Docker -------------------------------------------------------------------------

def docker(args, log=None):
    """Run a docker command; the output goes to `log` (a Path) when given."""
    try:
        result = subprocess.run(["docker", *args], capture_output=True, text=True,
                                encoding="utf-8", errors="replace")
    except FileNotFoundError as error:
        raise PrepareError("docker not found: is Docker Desktop installed and running?") \
            from error
    if log is not None:
        log.write_text(result.stdout + result.stderr, encoding="utf-8")
    return result


def d4j(script, out_dir, log=None):
    """bash -c `script` in the Defects4J image, with the volume and the output folder."""
    # Without a UTF-8 locale, javac reads the sources as ASCII and rejects non-ASCII test
    # strings (Codec: "ç", "é" in DoubleMetaphoneTest and SoundexTest).
    result = docker(["run", "--rm", "-e", "LC_ALL=C.UTF-8", "-v", f"{VOLUME}:/work",
                     "-v", f"{out_dir.as_posix()}:/out", D4J_IMAGE, "bash", "-c", script], log)
    if result.returncode != 0:
        raise PrepareError(f"defects4j container failed ({result.returncode}):\n"
                           f"{(result.stdout + result.stderr)[-2000:]}")
    return result.stdout


def maven(work_dir, extra, log):
    """mvn clean test in the Maven image; a test failure is expected, a build error is not."""
    result = docker(["run", "--rm", "-e", "TZ=America/Los_Angeles", "-v", f"{VOLUME}:/work",
                     "-w", work_dir, MAVEN_IMAGE, "mvn", *MAVEN_OPTIONS, *extra,
                     "clean", "test"], log)
    output = result.stdout + result.stderr
    # The surefire goal failing after a "Tests run:" summary means failing tests; the
    # wording of the final message changes with the surefire version.
    tests_failed = ("maven-surefire-plugin" in output and "Failed to execute goal" in output
                    and re.search(r"Tests run: \d+, Failures: \d+, Errors: \d+, Skipped: \d+\s*$",
                                  output, re.MULTILINE) is not None)
    if result.returncode != 0 and not tests_failed:
        raise PrepareError(f"Maven build failed before or outside the tests, see {log}:\n"
                           f"{output[-2500:]}")
    return output


# --- Defects4J ----------------------------------------------------------------------

def d4j_test(version_dir, out_dir, log):
    """defects4j test -> (failing test ids, executed test ids) as 'Class::method'."""
    output = d4j(f"defects4j test -w {version_dir} > /out/logs/{log} 2>&1; "
                 f"echo @@FAILING; cat {version_dir}/failing_tests; "
                 f"echo @@ALL; cat {version_dir}/all_tests", out_dir)
    failing_part, _, all_part = output.partition("@@ALL")
    failing = {line[4:].strip() for line in failing_part.splitlines() if line.startswith("--- ")}
    executed = set()
    for line in all_part.splitlines():  # "method(org.pkg.Class)"; a parametrized name
        # can hold spaces and parentheses, so the class is what follows the LAST "("
        match = re.fullmatch(r"\s*(.+)\(([^()\s]+)\)\s*", line)
        if match:
            executed.add(f"{match.group(2)}::{match.group(1)}")
    if not executed:
        raise PrepareError(f"defects4j test listed no tests for {version_dir}")
    return failing, executed


# --- Maven reports ------------------------------------------------------------------

def surefire_results(reports_dir):
    """TEST-*.xml -> (failing ids, executed ids, skipped ids, (failed runs, passed runs)).

    A test stopped by a JUnit assumption is reported as skipped here, but Defects4J lists it
    as executed, and the report does not tell it apart from @Ignore.
    Runs differ from ids when several cases share a name (LongPathTest::testArchive).
    """
    failing, executed, skipped = set(), set(), set()
    failed_runs = passed_runs = 0
    files = sorted(reports_dir.glob("TEST-*.xml"))
    if not files:
        raise PrepareError(f"no surefire reports in {reports_dir}")
    for report in files:
        for case in ElementTree.parse(report).getroot().iter("testcase"):
            test = f"{case.get('classname')}::{case.get('name')}"
            if case.find("skipped") is not None:
                skipped.add(test)
                continue
            executed.add(test)
            if case.find("failure") is not None or case.find("error") is not None:
                failing.add(test)
                failed_runs += 1
            else:
                passed_runs += 1
    return failing, executed, skipped, (failed_runs, passed_runs)


def compare(label, expected, found):
    """'' when equal, else a short description of the difference."""
    if expected == found:
        return ""
    missing, extra = sorted(expected - found), sorted(found - expected)
    return f"{label}: missing {missing[:10]} extra {extra[:10]} ({len(missing)}/{len(extra)})"


# --- pom ----------------------------------------------------------------------------

def java_level(pom_text):
    match = re.search(r"<(?:maven\.compiler?\.source|source)>\s*([^<\s]+)\s*<", pom_text)
    return match.group(1) if match else None


class Pom:
    """A pom.xml edited by structure (ElementTree, comments kept)."""

    def __init__(self, pom_bytes):
        self.source = pom_bytes
        parser = ElementTree.XMLParser(target=ElementTree.TreeBuilder(insert_comments=True))
        self.root = ElementTree.fromstring(pom_bytes, parser=parser)
        self.ns = self.root.tag[1:].split("}")[0] if self.root.tag.startswith("{") else ""
        ElementTree.register_namespace("", self.ns)
        ElementTree.register_namespace("xsi", "http://www.w3.org/2001/XMLSchema-instance")

    def tag(self, name):
        return f"{{{self.ns}}}{name}" if self.ns else name

    def child(self, parent, name):
        found = parent.find(self.tag(name))
        return found if found is not None else ElementTree.SubElement(parent, self.tag(name))

    def add(self, parent, name, text=None):
        element = ElementTree.SubElement(parent, self.tag(name))
        element.text = text
        return element

    def plugin(self, plugins, artifact):
        for candidate in plugins.findall(self.tag("plugin")):
            if candidate.findtext(self.tag("artifactId")) == artifact:
                return candidate
        return None

    def surefire(self):
        """The surefire plugin of <build>, created when the pom has none."""
        plugins = self.child(self.child(self.root, "build"), "plugins")
        found = self.plugin(plugins, "maven-surefire-plugin")
        if found is not None:
            return found
        created = self.add(plugins, "plugin")
        self.add(created, "groupId", "org.apache.maven.plugins")
        self.add(created, "artifactId", "maven-surefire-plugin")
        return created

    def dumps(self):
        ElementTree.indent(self.root, space="  ")
        text = ElementTree.tostring(self.root, encoding="unicode")
        # Keep what precedes <project> (the license comment), without the old declaration.
        original = self.source.decode("utf-8", errors="replace")
        start = re.search(r"<project\b", original)
        prologue = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", original[:start.start()] if start else "")
        return ('<?xml version="1.0" encoding="UTF-8"?>\n' + prologue + text + "\n").encode("utf-8")


def d4j_build_versions(project, work, out, module=""):
    """{(groupId, artifactId): version} of every jar in Defects4J's maven-build.xml. The
    -SNAPSHOT ones are installed into the Maven repository of the volume from Defects4J's
    own lib folder: public repositories do not keep snapshots, but Defects4J keeps the jars
    it built the bug with (JacksonDatabind-108: jackson-core 2.10.0-20190518.180547-60).
    """
    build = out / "maven" / "d4j-maven-build.xml"
    base = f"{work}/buggy" + (f"/{module}" if module else "")
    d4j(f"if [ -f {base}/maven-build.xml ]; then "
        f"cp {base}/maven-build.xml /out/maven/d4j-maven-build.xml; fi", out)
    if not build.exists():
        return {}
    versions = {}
    paths = sorted(set(re.findall(r"\$\{maven\.repo\.local\}/([^\"]+?/[^\"/]+\.jar)",
                                  build.read_text(encoding="utf-8", errors="replace"))))
    build.unlink()
    for path in paths:
        *group, artifact, version, jar = path.split("/")
        versions[(".".join(group), artifact)] = version
        if not version.endswith("-SNAPSHOT"):
            continue
        d4j(f"mkdir -p /work/tools/d4j-lib && "
            f"cp /defects4j/framework/projects/{project}/lib/{path} /work/tools/d4j-lib/{jar}",
            out)
        result = docker(["run", "--rm", "-v", f"{VOLUME}:/work", MAVEN_IMAGE, "mvn",
                         "--batch-mode", "--no-transfer-progress",
                         "-Dmaven.repo.local=/work/tools/m2",
                         "org.apache.maven.plugins:maven-install-plugin:2.5.2:install-file",
                         f"-Dfile=/work/tools/d4j-lib/{jar}", f"-DgroupId={'.'.join(group)}",
                         f"-DartifactId={artifact}", f"-Dversion={version}",
                         "-Dpackaging=jar", "-DgeneratePom=true"],
                        out / "logs" / f"install-{artifact}.log")
        if result.returncode != 0:
            raise PrepareError(f"could not install {path} from Defects4J's lib, see "
                               f"{out / 'logs' / f'install-{artifact}.log'}")
    return versions


def align_with_defects4j(pom_bytes, project, d4j_versions=None):
    """(pom, changes) to apply before the baseline: a Java level the JDK cannot compile
    when it is hard-coded in the compiler plugin (out of reach of the -D options), the
    project's PROJECT_ALIGNMENT, and library versions taken from Defects4J's build: the
    -SNAPSHOT ones always, all of them when the parent is replaced (the parent set them;
    JacksonDatabind-96 needs jackson-core 2.9.6, while the 2.9.5 parent gives 2.9.5).
    A pom that needs nothing is returned untouched."""
    pom, changes = Pom(pom_bytes), []
    build = pom.root.find(pom.tag("build"))
    plugins = None if build is None else build.find(pom.tag("plugins"))
    compiler = None if plugins is None else pom.plugin(plugins, "maven-compiler-plugin")
    configuration = None if compiler is None else compiler.find(pom.tag("configuration"))
    for name in ("source", "target"):
        level = None if configuration is None else configuration.find(pom.tag(name))
        if level is not None and level.text.strip() in OLD_JAVA_LEVELS:
            changes.append(f"compiler {name} {level.text.strip()} -> 1.6")
            level.text = "1.6"

    rules = PROJECT_ALIGNMENT.get(project, {})
    for name in rules.get("remove_plugins", []):
        found = None if plugins is None else pom.plugin(plugins, name)
        if found is not None:
            plugins.remove(found)
            changes.append(f"remove plugin {name}")
    parent = pom.root.find(pom.tag("parent"))
    version = None if parent is None else parent.find(pom.tag("version"))
    wanted = None if version is None else rules.get("parents", {}).get(version.text.strip())
    if wanted:
        changes.append(f"parent {version.text.strip()} -> {wanted}")
        version.text = wanted
    pins = {key: value for key, value in (d4j_versions or {}).items()
            if wanted or value.endswith("-SNAPSHOT")}
    dependencies = pom.root.find(pom.tag("dependencies"))
    for dependency in ([] if dependencies is None else dependencies):
        artifact = dependency.findtext(pom.tag("artifactId"))
        version = dependency.find(pom.tag("version"))
        wanted = rules.get("dependencies", {}).get(artifact)
        if wanted and version is not None and version.text.strip() != wanted:
            changes.append(f"{artifact} {version.text.strip()} -> {wanted}")
            version.text = wanted
        group = (dependency.findtext(pom.tag("groupId")) or "").strip()
        pinned = pins.get((group, (artifact or "").strip()))
        current = "" if version is None else (version.text or "").strip()
        if pinned and current != pinned:
            if version is None:
                version = pom.add(dependency, "version")
            changes.append(f"{artifact} {current or '(sem versao)'} -> {pinned} "
                           f"(versao do Defects4J)")
            version.text = pinned
    if rules.get("excludes"):
        configuration = pom.child(pom.surefire(), "configuration")
        excludes = configuration.find(pom.tag("excludes"))
        if excludes is None:
            excludes = pom.add(configuration, "excludes")
            pom.add(excludes, "exclude", "**/*$*")  # surefire's default, lost once set
        for pattern in rules["excludes"]:
            pom.add(excludes, "exclude", pattern)
            changes.append(f"exclude {pattern}")
    return (pom.dumps(), changes) if changes else (pom_bytes, [])


def edit_pom(pom_bytes, classes_dir="${project.build.outputDirectory}", junit_d4j=None):
    """The two insertions of the Csv-1 pom, merged into whatever the pom already has:
    an existing surefire plugin gets the listener in its own configuration instead of a
    second, duplicated plugin. `junit_d4j` is the JUnit version of Defects4J's build,
    used when the pom leaves the version to a parent (Gson-7 and 10: 3.8.2 in the
    aggregator pom, so the module's junit has no <version>).
    """
    pom = Pom(pom_bytes)
    root, tag, child, add, plugin = pom.root, pom.tag, pom.child, pom.add, pom.plugin

    dependencies = child(root, "dependencies")
    # The Jaguar2 listener is a JUnit 4 listener; JUnit 4 also runs JUnit 3 style tests.
    # Whether this changes anything is checked: the totals must equal the baseline.
    for dependency in dependencies.findall(tag("dependency")):
        version = dependency.find(tag("version"))
        if dependency.findtext(tag("artifactId")) == "junit":
            written = "" if version is None else (version.text or "").strip()
            effective = written if written and not written.startswith("$") else (junit_d4j or "")
            if effective.startswith("3."):
                if version is None:
                    version = add(dependency, "version")
                version.text = JUNIT_FOR_LISTENER
        artifact = dependency.find(tag("artifactId"))
        key = (dependency.findtext(tag("groupId"), "").strip(), (artifact.text or "").strip())
        if key in REPACKAGED_FOR_LISTENER:
            artifact.text = REPACKAGED_FOR_LISTENER[key]
    for artifact in JAGUAR_ARTIFACTS:
        if any(d.findtext(tag("artifactId")) == artifact
               for d in dependencies.findall(tag("dependency"))):
            raise PrepareError(f"pom already declares {artifact}")
        dependency = add(dependencies, "dependency")
        add(dependency, "groupId", "br.usp.each.saeg")
        add(dependency, "artifactId", artifact)
        add(dependency, "version", JAGUAR_VERSION)
        add(dependency, "scope", "test")

    plugins = child(child(root, "build"), "plugins")
    if plugin(plugins, "jacoco-maven-plugin") is not None:
        raise PrepareError("pom already declares jacoco-maven-plugin in <build>")
    jacoco = add(plugins, "plugin")
    add(jacoco, "groupId", "org.jacoco")
    add(jacoco, "artifactId", "jacoco-maven-plugin")
    add(jacoco, "version", JACOCO_VERSION)
    execution = add(add(jacoco, "executions"), "execution")
    add(execution, "id", "prepare-agent")
    add(add(execution, "goals"), "goal", "prepare-agent")

    surefire = pom.surefire()
    # Old poms pin an old surefire directly, out of reach of -Dcommons.surefire.version.
    child(surefire, "version").text = SUREFIRE_VERSION
    configuration = child(surefire, "configuration")
    if configuration.find(tag("argLine")) is not None:
        raise PrepareError("surefire <argLine> would replace the JaCoCo agent")
    properties = child(configuration, "properties")
    if any(p.findtext(tag("name")) == "listener" for p in properties.findall(tag("property"))):
        raise PrepareError("surefire already has a listener")
    listener = add(properties, "property")
    add(listener, "name", "listener")
    add(listener, "value", LISTENER)
    add(child(configuration, "systemPropertyVariables"), "jaguar2.classesDirs", classes_dir)
    return pom.dumps()


# --- one bug ------------------------------------------------------------------------

def inventory_row(inventory_dir, project, bug):
    with open(inventory_dir / f"{project.lower()}-inventory.csv", encoding="utf-8",
              newline="") as handle:
        for row in csv.DictReader(handle):
            if row["bug"] == str(bug):
                return row
    raise PrepareError(f"bug {bug} not in the inventory")


def prepare(args):
    name = f"{args.project.lower()}-{args.bug}"
    work = f"/work/{name}"
    out = args.out_dir / name
    for folder in (out, out / "logs", out / "maven", out / "maven-jaguar"):
        folder.mkdir(parents=True, exist_ok=True)
    row = inventory_row(args.inventory_dir, args.project, args.bug)
    summary = {"projeto": args.project, "bug": args.bug, "imagens": [D4J_IMAGE, MAVEN_IMAGE],
               "jaguar2": JAGUAR_VERSION, "jacoco": JACOCO_VERSION}

    print(f"[1/7] checkout {args.project}-{args.bug} buggy and fixed")
    d4j(f"rm -rf {work} && mkdir -p {work} && "
        f"defects4j checkout -p {args.project} -v {args.bug}b -w {work}/buggy && "
        f"defects4j checkout -p {args.project} -v {args.bug}f -w {work}/fixed",
        out, out / "logs" / "d4j-checkout.log")

    print("[2/7] defects4j test (buggy, fixed)")
    trigger = set(filter(None, row["testes_falhando"].split(";")))
    buggy_failing, buggy_executed = d4j_test(f"{work}/buggy", out, "d4j-test-buggy.log")
    fixed_failing, _ = d4j_test(f"{work}/fixed", out, "d4j-test-fixed.log")
    summary.update(d4j_falhas_buggy=sorted(buggy_failing), d4j_falhas_fixed=sorted(fixed_failing),
                   d4j_testes_executados=len(buggy_executed))
    problem = compare("failing tests vs inventory", trigger, buggy_failing)
    if problem or fixed_failing:
        raise PrepareError(f"not reproduced: {problem} fixed failing {sorted(fixed_failing)}", 2)

    print("[3/7] export dir.src.classes")
    src_dir = d4j(f"defects4j export -p dir.src.classes -w {work}/buggy 2>/dev/null",
                  out).strip().splitlines()[-1]
    summary["src_dir"] = src_dir
    # Maven runs in the module Defects4J builds: the folder above src/main/java
    # (Gson: gson/src/main/java -> gson/, whose parent pom is the aggregator at the root;
    # at the root, Maven would also run the tests of the other modules).
    module = src_dir.split("/src/")[0] if "/src/" in src_dir else ""
    summary["modulo_maven"] = module
    mdir = f"{work}/buggy-maven" + (f"/{module}" if module else "")

    print("[4/7] Maven with the original pom (baseline)")
    d4j(f"cp -a {work}/buggy {work}/buggy-maven && "
        f"cp {mdir}/pom.xml /out/maven/pom.original.xml", out)
    original = (out / "maven" / "pom.original.xml").read_bytes()
    level = java_level(original.decode("utf-8", errors="replace"))
    extra = list(JAVA_OVERRIDE) if level in OLD_JAVA_LEVELS else []
    encoding = PROJECT_ALIGNMENT.get(args.project, {}).get("encoding")
    if encoding:  # after MAVEN_OPTIONS: the last -D wins
        extra += [f"-Dcommons.encoding={encoding}", f"-Dproject.build.sourceEncoding={encoding}"]
    d4j_versions = d4j_build_versions(args.project, work, out, module)
    aligned, changes = align_with_defects4j(original, args.project, d4j_versions)
    summary.update(java_pom=level, opcoes_maven=MAVEN_OPTIONS + extra, ajustes_pom_baseline=changes)
    if changes:
        (out / "maven" / "pom.baseline.xml").write_bytes(aligned)
        d4j(f"cp /out/maven/pom.baseline.xml {mdir}/pom.xml", out)
    # Defects4J commits the sources that the project's build generates from *.java.in
    # templates (Jackson: PackageVersion.java), because its Ant build does not run the
    # generator. Maven generates them again (duplicate class), so the copies are set aside.
    generated = d4j(f"cd {mdir} && find src -name '*.java.in' | while read t; do "
                    f"if [ -f \"${{t%.in}}\" ]; then mv \"${{t%.in}}\" \"${{t%.in}}.d4j\"; "
                    f"echo \"${{t%.in}}\"; fi; done", out).split()
    summary["gerados_pelo_maven"] = generated
    maven(mdir, extra, out / "logs" / "maven-baseline.log")
    d4j(f"rm -rf /out/maven-baseline-reports && "
        f"cp -r {mdir}/target/surefire-reports /out/maven-baseline-reports", out)
    mvn_failing, mvn_executed, mvn_skipped, mvn_runs = surefire_results(
        out / "maven-baseline-reports")
    summary.update(maven_falhas=sorted(mvn_failing), maven_testes_executados=sum(mvn_runs))
    problem = (compare("failing tests vs defects4j", buggy_failing, mvn_failing) or
               compare("executed tests vs defects4j", buggy_executed - mvn_skipped, mvn_executed))
    if problem:
        raise PrepareError(f"Maven does not run the bug like Defects4J (M3): {problem}", 4)

    print("[5/7] pom with Jaguar2, Maven again")
    (out / "maven" / "pom.xml").write_bytes(
        edit_pom(aligned, junit_d4j=d4j_versions.get(("junit", "junit"))))
    d4j(f"cp /out/maven/pom.xml {mdir}/pom.xml", out)
    maven(mdir, extra, out / "logs" / "maven-jaguar2.log")
    d4j(f"cp {mdir}/target/jaguar2.xml {mdir}/target/jaguar2.csv /out/maven-jaguar/", out)

    print("[6/7] jaguar2.xml totals")
    tests = ElementTree.parse(out / "maven-jaguar" / "jaguar2.xml").getroot().find("tests")
    jaguar_failed, jaguar_passed = int(tests.get("fail")), int(tests.get("pass"))
    summary.update(jaguar_falhas=jaguar_failed, jaguar_aprovados=jaguar_passed)
    if (jaguar_failed, jaguar_passed) != mvn_runs:
        raise PrepareError(f"Jaguar2 counted F={jaguar_failed} P={jaguar_passed}, the baseline "
                           f"F={mvn_runs[0]} P={mvn_runs[1]}", 5)

    print("[7/7] summary")
    (out / "prepare-summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"ok: F={jaguar_failed} P={jaguar_passed}, src {src_dir}, files in {out}")
    print(f"next: python run-bug-java.py --project {args.project} --bug {args.bug} "
          f"--jaguar-xml ../bugs/{name}/maven-jaguar/jaguar2.xml "
          f"--repo ../repos/<clone> --src-dir {src_dir}")
    return 0


def main():
    parser = argparse.ArgumentParser(description="Prepare one Defects4J bug (stages 4-5)")
    parser.add_argument("--project", required=True, help="Defects4J project id, e.g. Csv")
    parser.add_argument("--bug", required=True, type=int)
    parser.add_argument("--inventory-dir", type=Path, default=HERE.parent / "inventory")
    parser.add_argument("--out-dir", type=Path, default=HERE.parent / "bugs",
                        help="where <project>-<bug>/ is written (default: experiments/sfl/bugs)")
    args = parser.parse_args()
    try:
        return prepare(args)
    except PrepareError as error:
        print(f"error: {error}", file=sys.stderr)
        return error.code
    except (OSError, ElementTree.ParseError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
