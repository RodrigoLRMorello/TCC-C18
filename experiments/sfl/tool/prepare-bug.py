"""Stages 4-5 (Python): prepare one bug and collect its spectrum, inside Docker.

Run in a container of the bug's Python version, with the volume and the lab mounted:

    MSYS_NO_PATHCONV=1 docker run --rm -v sfl-py-work:/work \
        -v "C:/Users/rodmo/Documents/TCC/experiments/sfl:/lab" python:3.8 \
        python /lab/tool/prepare-bug.py --project luigi --bug 7

Steps (the manual luigi-3 procedure, docs/luigi-3-runbook-pt-br.md):
    1. export the buggy and fixed versions from the local clone (/lab/repos/<project>)
       with `git archive`; the buggy version gets the fixed version's test files;
    2. clean requirements.txt (rule P3) and build one venv per version;
    3. run the benchmark tests: they must fail on buggy and pass on fixed;
    4. run the whole suite on both versions; tests failing on fixed are broken by the
       environment (P6); extra failures on buggy are re-run: consistent ones are kept
       as bug-revealing, intermittent ones are excluded as flaky;
    5. rule P6, option C: list the excluded tests that execute a ground-truth line and
       keep the coverage of all excluded tests (run-bug.py --sensitivity counts them as
       passing);
    6. check the exclusions on the fixed version (nothing may fail);
    7. collect the spectrum with collect-coverage.sh; failures that appear only under
       coverage are treated as flaky and the collection is repeated (at most twice);
    8. copy the results to /lab/bugs/<project>-<bug>/.

Exit codes: 0 ok; 1 error; 2 bug not reproduced; 3 P6 violated (only with --strict-p6);
4 suite timed out.
Written for the container's own Python (3.7 or 3.8): no newer syntax.
"""

import argparse
import csv
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from bisect import bisect_right

TOOL = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.dirname(TOOL)
INSTRUMENTS = ["pytest-json-report==1.5.0", "pytest-metadata==1.11.0"]
DEFAULT_PYTEST = ["pytest==5.4.3", "pytest-cov==2.9.0", "coverage==5.1"]
SUITE_TIMEOUT = 1800  # seconds; luigi takes about 2-4 minutes
INFO_LINE = re.compile(r'^\s*(\w+)\s*=\s*"(.*)"\s*$')
# "FAILED test/x.py::T::t - message". The name starts right after one space: captured
# log lines look like "ERROR    luigi-interface:worker.py:212 ..." (several spaces).
# Parameters in brackets may contain " - " (thefuck ids), so the id is "path::name"
# plus an optional "[...]" before the " - message".
SUMMARY_LINE = re.compile(r"^(FAILED|ERROR) (\S[^\[\s]*(?:\[.*?\])?)(?: - .*)?$")
SUMMARY_HEADER = "short test summary info"


class PrepareError(Exception):
    def __init__(self, message, code=1):
        Exception.__init__(self, message)
        self.code = code


class Log:
    def __init__(self, path):
        self.handle = open(path, "a", encoding="utf-8")

    def __call__(self, message):
        line = "[{}] {}".format(time.strftime("%H:%M:%S"), message)
        print(line, flush=True)
        self.handle.write(line + "\n")
        self.handle.flush()


# ---------------------------------------------------------------- inputs

def read_info(path):
    info = {}
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            match = INFO_LINE.match(line)
            if match:
                info[match.group(1)] = match.group(2)
    return info


def read_inventory(project, bug):
    path = os.path.join(LAB, "inventory", project + "-inventory.csv")
    with open(path, encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row["bug"] == str(bug):
                return row
    raise PrepareError("bug {} not in {}".format(bug, path))


def read_requirements(path):
    raw = open(path, "rb").read()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = raw.decode("utf-16")
    else:
        text = raw.decode("utf-8-sig", errors="replace")
    return [line.strip() for line in text.splitlines() if line.strip()]


def benchmark_nodeids(inventory, root):
    """run_test.sh ids as pytest node ids (unittest dotted names are converted)."""
    ids = inventory["testes_falhando"].split(";")
    if inventory["executor"] == "pytest":
        return ids
    return [dotted_to_nodeid(name, root) for name in ids]


def dotted_to_nodeid(name, root):
    """'tornado.test.websocket_test.WebSocketTest.test_nodelay' ->
    'tornado/test/websocket_test.py::WebSocketTest::test_nodelay'."""
    parts = name.split(".")
    for size in range(len(parts), 0, -1):
        module = os.path.join(*parts[:size])
        for candidate in (module + ".py", os.path.join(module, "__init__.py")):
            if os.path.isfile(os.path.join(root, candidate)):
                return "::".join([candidate.replace(os.sep, "/")] + parts[size:])
    raise PrepareError("cannot find the module of test {}".format(name))


# ---------------------------------------------------------------- versions

def run(command, log=None, **kwargs):
    if log:
        log("$ " + " ".join(shlex.quote(part) for part in command))
    return subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          universal_newlines=True, **kwargs)


def export_version(repo, commit, target, log):
    os.makedirs(target)
    archive = subprocess.Popen(["git", "-c", "safe.directory=*", "-C", repo, "archive",
                                commit], stdout=subprocess.PIPE)
    extract = subprocess.run(["tar", "-x", "-C", target], stdin=archive.stdout)
    archive.stdout.close()
    if archive.wait() != 0 or extract.returncode != 0:
        raise PrepareError("git archive of {} failed".format(commit[:8]))
    log("exported {} to {}".format(commit[:8], target))


def overlay_test_files(repo, fixed, test_files, target, log):
    """BugsInPy: the buggy version runs the fixed version's test files."""
    for path in test_files:
        result = run(["git", "-c", "safe.directory=*", "-C", repo, "show",
                      "{}:{}".format(fixed, path)])
        if result.returncode != 0:
            raise PrepareError("{} not found in the fixed commit".format(path))
        destination = os.path.join(target, path)
        os.makedirs(os.path.dirname(destination), exist_ok=True)
        with open(destination, "w", encoding="utf-8", newline="") as handle:
            handle.write(result.stdout)
        log("buggy version gets the fixed {}".format(path))


def package_name(line):
    return re.split(r"[=<>!~;\[ ]", line, maxsplit=1)[0].strip().lower().replace("_", "-")


def clean_requirements(source, drop_patterns, added, pinned, target, log):
    """`added`: test dependencies of the project's real runner that BugsInPy left out
    (scrapy's pytest-twisted, rule P2). `pinned`: versions of this bug that replace the
    BugsInPy ones, when BugsInPy pins a version outside the range the project itself
    declares at that commit (fastapi 9 and 11: pydantic 0.32.2 for a project that
    requires pydantic 0.30.0)."""
    lines = read_requirements(source)
    replace = {package_name(line): line for line in pinned}
    kept, dropped, changed = [], [], []
    for line in lines:
        if any(re.search(pattern, line) for pattern in drop_patterns):
            dropped.append(line)
        elif package_name(line) in replace:
            changed.append("{} -> {}".format(line, replace[package_name(line)]))
            kept.append(replace[package_name(line)])
        else:
            kept.append(line)
    if len(changed) != len(replace):
        raise PrepareError("requirements_pin names a package that is not in the bug's "
                           "requirements: {}".format(sorted(replace)))
    with open(target, "w", encoding="utf-8") as handle:
        handle.write("\n".join(kept + added) + "\n")
    log("requirements: {} kept, dropped (P3): {}, added (P2): {}, pinned (P3): {}".format(
        len(kept), dropped or "none", added or "none", changed or "none"))
    return dropped, changed


def build_venv(version_dir, requirements, package, log, install="editable", no_deps=False):
    """install="pth": put the version folder on the venv's path with a .pth file instead
    of `pip install -e`. It is what an editable install does underneath, for projects that
    no longer build: fastapi's pyproject.toml uses [tool.flit.metadata], which current
    flit_core refuses, and there is no setup.py."""
    venv = os.path.join(version_dir, "venv")
    python = os.path.join(venv, "bin", "python")
    ready = os.path.join(venv, ".prepared")  # written only after every step succeeded
    with open(requirements, encoding="utf-8") as handle:
        wanted = handle.read()                # kept in .prepared: a changed list rebuilds
    if os.path.exists(ready):
        with open(ready, encoding="utf-8") as handle:
            if handle.read() == wanted:
                log("venv already prepared: " + venv)
                return python
        log("requirements changed since this venv was built, rebuilding: " + venv)
        shutil.rmtree(venv)
    if os.path.exists(venv):
        log("incomplete venv from an earlier run, rebuilding: " + venv)
        shutil.rmtree(venv)
    steps = [
        [sys.executable, "-m", "venv", venv],
        # no_deps: the BugsInPy list is a complete `pip freeze`; installing it as is
        # reproduces that environment when today's resolver refuses a conflict the old
        # pip accepted (sanic-1: h11 0.9.0 with httpcore 0.3.0).
        [python, "-m", "pip", "install", "-q", "-r", requirements] + (["--no-deps"] if no_deps else []),
    ]
    if install == "editable":
        steps.append([python, "-m", "pip", "install", "-q", "-e", version_dir, "--no-deps"])
    for command in steps:
        result = run(command, log)
        if result.returncode != 0:
            raise PrepareError("failed: {}\n{}".format(" ".join(command), result.stdout[-2000:]))
    if install == "pth":
        site = run([python, "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"])
        with open(os.path.join(site.stdout.strip(), "sfl-version.pth"), "w") as handle:
            handle.write(version_dir + "\n")
        log("version folder on the venv path through sfl-version.pth (no build)")

    installed = run([python, "-m", "pip", "freeze"]).stdout.lower()
    tools = [] if "pytest==" in installed else list(DEFAULT_PYTEST)
    if not tools and "pytest-cov==" not in installed:
        tools += ["pytest-cov==2.9.0"] + ([] if "coverage==" in installed else ["coverage==5.1"])
    tools += INSTRUMENTS
    result = run([python, "-m", "pip", "install", "-q"] + tools, log)
    if result.returncode != 0:
        raise PrepareError("failed to install the instruments:\n" + result.stdout[-2000:])

    coverage_version = run([python, "-c", "import coverage; print(coverage.__version__)"])
    if int(coverage_version.stdout.strip().split(".")[0]) < 5:
        raise PrepareError("coverage {} has no per-test contexts; 5 or newer is needed".format(
            coverage_version.stdout.strip()))

    found = run([python, "-c", "import {0}; print({0}.__file__)".format(package)]).stdout.strip()
    if not found.startswith(version_dir):
        raise PrepareError("{} is imported from {}, not from {}".format(package, found, version_dir))
    with open(os.path.join(version_dir, "pip-freeze.txt"), "w") as handle:
        handle.write(run([python, "-m", "pip", "freeze"]).stdout)
    with open(ready, "w", encoding="utf-8") as handle:
        handle.write(wanted)
    return python


# ---------------------------------------------------------------- tests

def activated(python, env):
    """The environment of `source venv/bin/activate`: tests that call the project's
    command-line scripts (luigi's cmdline_test runs `luigi`) need venv/bin in PATH."""
    environment = dict(os.environ)
    environment.update(env)
    environment["VIRTUAL_ENV"] = os.path.dirname(os.path.dirname(python))
    environment["PATH"] = os.path.dirname(python) + os.pathsep + environment["PATH"]
    return environment


def pytest(python, cwd, args, env, log, timeout=SUITE_TIMEOUT, extra_opts=""):
    environment = activated(python, env)
    # SFL_PYTEST_OPTS (projects.json, "env"): options that every run of the project needs
    environment["PYTEST_ADDOPTS"] = (environment.get("SFL_PYTEST_OPTS", "") + " " + extra_opts).strip()
    # SFL_CLEAN_FILES (projects.json, "env"): files that tests leave in the version folder
    # and that change the next run (fastapi's tutorial writes ./test.db and never removes
    # it). Removing them makes every run start like a fresh checkout in the project's CI.
    for name in environment.get("SFL_CLEAN_FILES", "").split():
        target = os.path.join(cwd, name)
        if os.path.isfile(target):
            os.remove(target)
    command = [python, "-m", "pytest", "-p", "no:sugar", "-p", "no:cacheprovider"] + args
    started = time.time()
    try:
        result = run(command, log, cwd=cwd, env=environment, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise PrepareError("pytest did not finish in {} s: a test keeps the process alive; "
                           "add it to base_excludes in projects.json".format(timeout), code=4)
    log("  exit {} in {:.0f} s; {}".format(result.returncode, time.time() - started,
                                           last_line(result.stdout)))
    return result


def last_line(text):
    lines = [line for line in text.splitlines() if line.strip()]
    return lines[-1].strip("= ") if lines else ""


def broken_items(output):
    """FAILED / ERROR items of the `-rfE` short summary.

    Only the lines after the "short test summary info" header count: earlier, pytest
    prints captured logs, and luigi logs lines that start with "ERROR" (luigi-30, 33).
    """
    items = set()
    in_summary = False
    for line in output.splitlines():
        if SUMMARY_HEADER in line:
            in_summary = True
            continue
        if in_summary:
            match = SUMMARY_LINE.match(line)
            if match:
                items.add((match.group(1), match.group(2)))
    return items


def matches(test, expected):
    """A benchmark id may name a test case, a parametrized one or a whole class (tornado-3)."""
    return any(test == e or test.startswith((e + "[", e + "::")) for e in expected)


def exclusion_args(items):
    """FAILED test -> --deselect; ERROR file (collection error) -> --ignore= (rule P6)."""
    args = []
    for kind, name in sorted(items):
        if kind == "ERROR" and "::" not in name:
            args.append("--ignore=" + shlex.quote(name))
        else:
            args.append("--deselect " + shlex.quote(name))
    return args


def statement_of(line, statements):
    index = bisect_right(statements, line) - 1
    return statements[index] if index >= 0 else None


def selection(test):
    """One test as pytest arguments. pytest 5.4 cannot select a test inside an __init__.py
    by node id (scrapy's tests/test_settings/__init__.py): use its folder and -k."""
    path, _, rest = test.partition("::")
    if os.path.basename(path) != "__init__.py":
        return [test]
    return [os.path.dirname(path), "-k", rest.replace("::", " and ")]


def run_selected(python, cwd, tests, env, log):
    """Exit code of running these tests: 1 if any fails, 0 if all pass."""
    plain = [t for t in tests if len(selection(t)) == 1]
    groups = ([plain] if plain else []) + \
        [selection(t) for t in tests if len(selection(t)) > 1]
    return max(pytest(python, cwd, group + ["-q"], env, log).returncode for group in groups)


def forced_test_files(config, expected, root, log):
    """The project's list of test files to skip on Python 3 (scrapy's tests/py3-ignores.txt)
    must not hide the benchmark test: its file stays in the suite (rule P2)."""
    listed = os.path.join(root, config.get("ignore_list", ""))
    if not config.get("ignore_list") or not os.path.exists(listed):
        return []
    with open(listed, encoding="utf-8") as handle:
        ignored = {line.strip() for line in handle}
    forced = sorted({test.split("::")[0] for test in expected} & ignored)
    if forced:
        log("benchmark test files kept in the suite despite {}: {}".format(
            config["ignore_list"], forced))
    return forced


def outcome_of(test):
    """pytest-json-report says 'error' when the teardown fails too; a test whose call
    failed is still a failing test (same rule as sfltool/spectrum.py)."""
    if test["outcome"] == "error" and test.get("call", {}).get("outcome") == "failed":
        return "failed"
    return test["outcome"]


def check_p6(python, buggy, config, inventory, excluded_tests, log, workdir, strict):
    """Rule P6, option C (decided 2026-10-25): excluded tests MAY execute ground-truth
    lines. They are listed per ground-truth line, and the coverage of every excluded test
    (one context per test case) is kept for the sensitivity analysis, in which run-bug.py
    counts them as passing. With --strict-p6 (option A) the bug is stopped instead.

    Returns ({ground-truth item: [test ids]}, path of the coverage report or None).
    """
    if not excluded_tests:
        return {}, None
    report = os.path.join(workdir, "p6-coverage.json")
    rcfile = os.path.join(workdir, "coveragerc-sfl")  # same settings as the collection (P7)
    with open(rcfile, "w") as handle:
        handle.write("[run]\nomit = */test/*,*/tests/*\n")
    environment = {"COVERAGE_FILE": os.path.join(workdir, ".coverage-p6")}
    environment.update(config["env"])
    selectable = sorted(t for t in excluded_tests if len(selection(t)) == 1)
    if len(selectable) < len(excluded_tests):
        log("left out of the P6 coverage (inside an __init__.py): {}".format(
            sorted(excluded_tests - set(selectable))))
    if not selectable:
        return {}, None
    pytest(python, buggy, selectable + [
        "-q", "--cov=" + config["package"], "--cov-config=" + rcfile, "--cov-context=test",
        "--cov-report="], environment, log, extra_opts=" ".join(config["base_excludes"]))
    # pytest-cov 2.9 (pinned by luigi) has no JSON report: export with coverage itself.
    export_env = activated(python, {"COVERAGE_FILE": environment["COVERAGE_FILE"]})
    exported = run([os.path.join(os.path.dirname(python), "coverage"), "json",
                    "--rcfile=" + rcfile, "--show-contexts", "-o", report], log, cwd=buggy,
                   env=export_env)
    if exported.returncode != 0:
        raise PrepareError("coverage json failed in the P6 check:\n" + exported.stdout[-2000:])
    with open(report, encoding="utf-8") as handle:
        files = json.load(handle)["files"]

    hits = {}
    for item in inventory["linhas_gabarito"].split(";"):
        path, _, line = item.rpartition(":")
        data = files.get(path)
        if not data:
            continue
        statements = sorted(set(data["executed_lines"]) | set(data["missing_lines"]))
        target = statement_of(int(line), statements)
        tests = set()
        for line_text, labels in data["contexts"].items():
            if statement_of(int(line_text), statements) == target:
                tests.update(label.rpartition("|")[0] for label in labels if label)
        if tests:
            hits[item] = sorted(tests)

    if not hits:
        log("P6: no excluded test executes a ground-truth line")
    else:
        for item, tests in sorted(hits.items()):
            log("P6: {} is executed by {} excluded test(s): {}".format(item, len(tests), tests))
        if strict:
            raise PrepareError("P6 violated (--strict-p6): see the log", code=3)
    return hits, report


# ---------------------------------------------------------------- main flow

def prepare(args):
    config = json.load(open(os.path.join(TOOL, "projects.json"), encoding="utf-8"))[args.project]
    name = "{}-{}".format(args.project, args.bug)
    workdir = os.path.join("/work", name)
    labdir = os.path.join(LAB, "bugs", name)
    if args.clean and os.path.exists(workdir):
        shutil.rmtree(workdir)
    os.makedirs(workdir, exist_ok=True)
    log = Log(os.path.join(workdir, "prepare.log"))
    log("=== {} (project validated: {})".format(name, config["validated"]))

    inventory = read_inventory(args.project, args.bug)
    bug_dir = os.path.join(LAB, "BugsInPy", "projects", args.project, "bugs", str(args.bug))
    info = read_info(os.path.join(bug_dir, "bug.info"))
    wanted = ".".join(info["python_version"].split(".")[:2])
    # python_override (projects.json, per bug): BugsInPy's version is later than the bug
    # and the project did not support it then (sanic-5, 2018: Python 3.8 breaks its server;
    # its CI ran 3.5-3.7). The newest version the project supported is used (rule P5).
    override = config.get("python_override", {}).get(str(args.bug))
    if override:
        log("Python {} instead of BugsInPy's {} (python_override)".format(override, wanted))
        wanted = override
    running = "{}.{}".format(*sys.version_info[:2])
    if wanted != running:
        raise PrepareError("bug needs Python {}, container has {}: use python:{}".format(
            wanted, running, wanted))

    repo = os.path.join(LAB, "repos", args.project)
    buggy, fixed = os.path.join(workdir, "buggy"), os.path.join(workdir, "fixed")
    if not os.path.exists(buggy):
        export_version(repo, inventory["commit_buggy"], buggy, log)
        overlay_test_files(repo, info["fixed_commit_id"], info["test_file"].split(";"), buggy, log)
    if not os.path.exists(fixed):
        export_version(repo, info["fixed_commit_id"], fixed, log)

    requirements = os.path.join(workdir, "requirements.txt")
    dropped, pinned = clean_requirements(
        os.path.join(bug_dir, "requirements.txt"), config["requirements_drop"],
        config.get("requirements_add", []) +
        config.get("requirements_add_bug", {}).get(str(args.bug), []),
        config.get("requirements_pin", {}).get(str(args.bug), []), requirements, log)
    py_buggy = build_venv(buggy, requirements, config["package"], log,
                         config.get("install", "editable"), config.get("pip_no_deps", False))
    py_fixed = build_venv(fixed, requirements, config["package"], log,
                         config.get("install", "editable"), config.get("pip_no_deps", False))

    # 3. benchmark tests: fail on buggy, pass on fixed
    expected = benchmark_nodeids(inventory, buggy)
    log("benchmark tests: {}".format(expected))
    on_buggy = run_selected(py_buggy, buggy, expected, config["env"], log)
    on_fixed = run_selected(py_fixed, fixed, expected, config["env"], log)
    if on_buggy != 1 or on_fixed != 0:
        raise PrepareError("not reproduced: buggy exit {}, fixed exit {}".format(
            on_buggy, on_fixed), code=2)

    # 4. whole suite on both versions
    suite_args = [config["tests"], "-q", "--continue-on-collection-errors", "-rfE"]
    forced = forced_test_files(config, expected, buggy, log)
    base = " ".join(forced + config["base_excludes"])
    outputs = {}
    for version, python, folder in (("buggy", py_buggy, buggy), ("fixed", py_fixed, fixed)):
        result = pytest(python, folder, suite_args, config["env"], log, extra_opts=base)
        outputs[version] = result.stdout
        with open(os.path.join(workdir, "suite-{}.txt".format(version)), "w") as handle:
            handle.write(result.stdout)
    broken_fixed = broken_items(outputs["fixed"])
    broken_buggy = broken_items(outputs["buggy"])
    if any(matches(name, expected) for _, name in broken_fixed):
        raise PrepareError("a benchmark test fails on the fixed version", code=2)

    extra = sorted({name for kind, name in broken_buggy - broken_fixed
                    if not matches(name, expected)})
    consistent, flaky = [], []
    for test in extra:
        failures = sum(pytest(py_buggy, buggy, selection(test) + ["-q"], config["env"], log,
                              extra_opts=base).returncode == 1 for _ in range(2))
        (consistent if failures == 2 else flaky).append(test)
    log("broken by the environment: {}; extra failures on buggy kept as bug-revealing: {}; "
        "flaky: {}".format(len(broken_fixed), consistent, flaky))

    # 5. rule P6
    excluded_tests = {name for kind, name in broken_fixed if "::" in name} | set(flaky)
    p6_hits, p6_report = check_p6(py_buggy, buggy, config, inventory, excluded_tests, log,
                                  workdir, args.strict_p6)

    exclusions = exclusion_args(broken_fixed) + list(config["base_excludes"]) + forced + \
        ["--deselect " + shlex.quote(test) for test in flaky]
    exclude_file = os.path.join(workdir, "exclude-args.txt")

    def write_exclusions():
        with open(exclude_file, "w") as handle:
            handle.write("\n".join(exclusions) + "\n")

    write_exclusions()

    # 6. nothing may fail on fixed with the exclusions
    check = pytest(py_fixed, fixed, [config["tests"], "-q"], config["env"], log,
                   extra_opts=" ".join(exclusions))
    if check.returncode != 0:
        raise PrepareError("the fixed version still fails with the exclusions: " +
                           last_line(check.stdout))

    # 7. collection; failures only under coverage are flaky (luigi-3: worker_test)
    allowed = set(expected) | set(consistent)
    for attempt in range(3):
        environment = activated(py_buggy, config["env"])
        result = run(["bash", os.path.join(TOOL, "collect-coverage.sh"), config["package"],
                      config["tests"], exclude_file, workdir], log, cwd=buggy, env=environment)
        log("  " + last_line(result.stdout))
        if result.returncode != 0:
            raise PrepareError("collection failed:\n" + result.stdout[-2000:])
        report = json.load(open(os.path.join(workdir, "outcomes.json"), encoding="utf-8"))
        failed = [t["nodeid"] for t in report["tests"] if outcome_of(t) == "failed"]
        unexpected = [t for t in failed if not matches(t, allowed)]
        if not unexpected:
            break
        if attempt == 2:
            raise PrepareError("still failing only under coverage: {}".format(unexpected))
        log("failing only under coverage (flaky): {}; collecting again".format(unexpected))
        flaky += unexpected
        exclusions += ["--deselect " + shlex.quote(test) for test in unexpected]
        write_exclusions()
    if not any(matches(t, expected) for t in failed):
        raise PrepareError("no benchmark test failed in the collection", code=2)

    collected = report["summary"].get("collected", 0)
    summary = {
        "projeto": args.project, "bug": args.bug,
        "python": sys.version.split()[0],
        "requirements_removidos": dropped,
        "python_bugsinpy": info["python_version"],
        "requirements_adicionados": config.get("requirements_add", []) +
        config.get("requirements_add_bug", {}).get(str(args.bug), []),
        "requirements_fixados": pinned,
        "testes_coletados": collected,
        "testes_falhando": failed,
        "falhas_extras_mantidas": consistent,
        "quebrados_ambiente": sorted(name for _, name in broken_fixed),
        "instaveis": flaky,
        "exclusoes_base": config["base_excludes"],
        "p6_gabarito_executado_por_excluidos": p6_hits,
        "deselecionados": report["summary"].get("deselected", 0),
        "pct_excluido": round(100.0 * report["summary"].get("deselected", 0) / collected, 2)
        if collected else None,
    }
    with open(os.path.join(workdir, "prepare-summary.json"), "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2, ensure_ascii=False)

    # 8. copy to the lab
    os.makedirs(labdir, exist_ok=True)
    copies = {"coverage.json": "pb-coverage.json", "outcomes.json": "pb-outcomes.json"}
    sources = ["requirements.txt", "exclude-args.txt", "suite-buggy.txt", "suite-fixed.txt",
               "prepare-summary.json", "prepare.log", "coverage.json", "outcomes.json"]
    if p6_report:
        sources.append("p6-coverage.json")  # excluded tests, for run-bug.py --sensitivity
    for source in sources:
        shutil.copy(os.path.join(workdir, source), os.path.join(labdir, copies.get(source, source)))
    log("done: results in {}".format(labdir))
    return 0


def main():
    parser = argparse.ArgumentParser(description="Prepare one bug and collect its spectrum")
    parser.add_argument("--project", required=True)
    parser.add_argument("--bug", required=True, type=int)
    parser.add_argument("--clean", action="store_true",
                        help="delete /work/<project>-<bug> and start from scratch")
    parser.add_argument("--strict-p6", action="store_true",
                        help="stop when an excluded test executes a ground-truth line "
                             "(option A of rule P6; the default is option C)")
    args = parser.parse_args()
    try:
        return prepare(args)
    except PrepareError as error:
        print("error: {}".format(error), file=sys.stderr)
        return error.code


if __name__ == "__main__":
    sys.exit(main())
