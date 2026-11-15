"""Shared helpers of the coverage batch: configuration, profile rendering and result folders."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

BATCH_ROOT = Path(__file__).resolve().parent
REPO_ROOT = BATCH_ROOT.parent.parent
TEMPORAL_ANALYSIS = REPO_ROOT / "tools" / "temporal-analysis"
WORKSPACE = Path.home() / "Repositories" / "pilot-repos"
CLONES = WORKSPACE / "batch-clones"
WORK = WORKSPACE / "batch-work"
RAW = WORKSPACE / "batch-raw"
PROFILES = BATCH_ROOT / "profiles"
TEMPLATES = BATCH_ROOT / "templates"
DATA = REPO_ROOT / "data" / "results" / "coverage"
SUITE_TIMEOUT_SECONDS = 1800
BUILD_SYSTEMS = {"maven": "java", "gradle": "java", "python": "python"}


def load_config(path: str | Path) -> dict[str, Any]:
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    config.setdefault("slug", config["id"].split("/")[-1].lower())
    config.setdefault("roots", {})
    for name in ("production", "tests", "excluded"):
        config["roots"].setdefault(name, [])
    config.setdefault("params", {})
    config["language"] = BUILD_SYSTEMS[config["build"]]
    config["url"] = f"https://github.com/{config['id']}.git"
    return config


def config_path(slug: str) -> Path:
    return PROFILES / slug / "config.json"


def save_config(config: dict[str, Any]) -> None:
    saved = {key: value for key, value in config.items() if key not in ("url", "language")}
    path = config_path(config["slug"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(saved, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def resolve_image_digest(reference: str) -> str:
    """Pin a base image by digest, pulling it when it is not local."""
    subprocess.run(["docker", "pull", "-q", reference], check=True, capture_output=True)
    out = subprocess.run(
        ["docker", "image", "inspect", "--format", "{{index .RepoDigests 0}}", reference],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    return out


def render_profile(config: dict[str, Any]) -> Path:
    """Write the profile folder of a repository from the template of its build system."""
    template = TEMPLATES / config["build"]
    profile = PROFILES / config["slug"]
    profile.mkdir(parents=True, exist_ok=True)
    params = dict(config["params"])
    reference = params.pop("base", None)
    lock = template / "base-image.lock"
    if reference is None:
        if not lock.exists():
            lock.write_text(resolve_image_digest((template / "base-image.txt").read_text().strip()) + "\n")
        base = lock.read_text().strip()
    else:
        base = resolve_image_digest(reference)
    values = {
        "BASE": base,
        "SLUG": config["slug"],
        "REPO_ID": config["id"],
        "URL": config["url"],
        "ANCHOR": config["anchor"],
        "TOOL_PROFILE_ID": f"{config['slug']}-coverage",
        "TIMEOUT": str(SUITE_TIMEOUT_SECONDS),
        "PRODUCTION_ROOTS": " ".join(config["roots"]["production"]),
    }
    defaults = {
        "MVN_OPTIONS": "",
        "MAVEN_HOME_OPTS": "",
        "PYTHONPATH_EXTRA": ":$repo/src",
        "TEST_PATHS": " ".join(config["roots"]["tests"]) or ".",
        # The project's own addopts often load coverage plugins (--cov) that the image does not have;
        # the suite runs without them, so the options are cleared for every Python repository.
        "PYTEST_OPTIONS": "-o addopts=",
        "PRE_RUN": "true",
        # A suite that forks one process per test measures each fork in parallel (coverage.py
        # patches fork and _exit); every other suite keeps the single data file.
        "COVERAGE_PARALLEL": "False",
        "COVERAGE_PATCH": "",
        # Extra [report] settings, for example include_namespace_packages when production code lives
        # in folders without __init__.py, which the search for never-executed files skips otherwise.
        "COVERAGE_REPORT_OPTIONS": "",
        "GRADLE_OPTIONS": "",
        # Extra tasks and options of the Gradle prefetch (image build, with network).
        "GRADLE_PREFETCH_TASKS": "",
        "GRADLE_PREFETCH_OPTIONS": "",
        # Paths of the source that those prefetch tasks build and the offline build cannot (the
        # JavaScript bundle of spring-security, made by npm): kept in the image, put back before Gradle.
        "GRADLE_PREBUILT": "",
        # Extra Ubuntu packages of the Gradle image (another JDK a build task asks for as its toolchain).
        "APT_PACKAGES": "",
        "INSTALL": (
            'python -m pip install -q -U pip >/dev/null 2>&1 || true; '
            'pip install --no-cache-dir --group tests >/dev/null 2>&1 || true; '
            'pip install --no-cache-dir ".[test]" || pip install --no-cache-dir ".[tests]" '
            '|| pip install --no-cache-dir ".[dev]" || pip install --no-cache-dir . || true; '
            'for f in requirements-dev.txt requirements_dev.txt requirements-test.txt '
            'test-requirements.txt requirements/test.txt requirements/dev.txt requirements/tests.txt '
            'requirements/tests-pinned.txt requirements/dev-pinned.txt; do '
            '[ -f "$f" ] && pip install --no-cache-dir -r "$f" || true; done; true'
        ),
    }
    values.update(defaults)
    for key, value in params.items():
        if isinstance(value, list):
            value = "\n".join(f"    {item}" for item in value) if key.lower() == "omit" else " ".join(value)
        values[key.upper()] = str(value)
    if config["build"] == "python" and "OMIT" not in values:
        values["OMIT"] = "\n".join(f"    {root}/*" for root in config["roots"]["tests"])
    if config["build"] == "python" and "SUITE" not in values:
        # Built after the parameters, so it carries the test paths of the profile already resolved.
        values["SUITE"] = f'run_pytest "$output/junit/report.xml" {values["TEST_PATHS"]} "$@"'
    for source in sorted(template.iterdir()):
        if source.name.startswith("base-image"):
            continue
        target_name = source.name.removesuffix(".tmpl")
        text = source.read_text(encoding="utf-8")
        for key, value in values.items():
            text = text.replace("{{" + key + "}}", value)
        if "{{" in text and source.suffix == ".tmpl":
            missing = sorted({part.split("}}")[0] for part in text.split("{{")[1:]})
            raise ValueError(f"{source.name}: unresolved placeholders {missing}")
        target = profile / target_name
        target.write_text(text, encoding="utf-8")
        if source.suffix == ".sh" or target_name.endswith(".sh"):
            target.chmod(0o755)
    deselected = profile / "deselected-tests.txt"
    if not deselected.exists():
        deselected.write_text("", encoding="utf-8")
    return profile


def disk_free_gb() -> float:
    return shutil.disk_usage(Path.home()).free / 1e9


def discover_roots(clone_dir: Path, anchor: str, exclude: list[str]) -> tuple[list[str], list[str]]:
    """Source folders of a multi-module build, found in the tree of the anchor.

    Every folder ending in src/main/java (production) or src/test/java (tests) is a root, unless its
    path contains one of the excluded fragments (samples, integration projects, build logic). The
    roots are then written to the config, so the mining and the profile use the same explicit list.
    """
    listing = subprocess.run(
        ["git", "-C", str(clone_dir), "ls-tree", "-r", "--name-only", anchor],
        check=True, capture_output=True, text=True,
    ).stdout.splitlines()

    def roots_for(folder: str) -> set[str]:
        pattern = re.compile(rf"^(?:.*/)?{re.escape(folder)}/")
        found = set()
        for path in listing:
            match = pattern.match(path)
            if match is None:
                continue
            root = match.group(0).rstrip("/")
            if not any(fragment in root for fragment in exclude):
                found.add(root)
        return found

    production = sorted(roots_for("src/main/java"))
    tests = sorted(roots_for("src/test/java"))
    return production, tests


PYTHON_SKIP = {"docs", "doc", "example", "examples", "benchmark", "benchmarks", "tools", "scripts",
               "setup", "conftest", "build", "dist", "venv", ".github", "bench", "asv_bench"}


def discover_python_roots(clone_dir: Path, anchor: str, exclude: list[str]) -> tuple[list[str], list[str]]:
    """Packages and test folders of a Python project, found in the tree of the anchor.

    A production root is a top-level package (a folder with __init__.py), or the package of a src
    layout (src/<name>/__init__.py). Test roots are the tests or test folders of the packages and
    of the top level. Folders named in the exclusion list or in PYTHON_SKIP are left out.
    """
    listing = subprocess.run(
        ["git", "-C", str(clone_dir), "ls-tree", "-r", "--name-only", anchor],
        check=True, capture_output=True, text=True,
    ).stdout.splitlines()
    skip = PYTHON_SKIP | set(exclude)
    production, tests = set(), set()
    for path in listing:
        parts = path.split("/")
        if parts[-1] == "__init__.py":
            if len(parts) == 2 and parts[0] not in skip and not parts[0].startswith("."):
                production.add(parts[0])
            if len(parts) == 3 and parts[0] in ("src", "lib") and parts[1] not in skip:
                production.add(parts[0] + "/" + parts[1])
        if parts[-1].endswith(".py"):
            for index, folder in enumerate(parts[:-1]):
                if folder in ("tests", "test") and not any(name in skip for name in parts[:index]):
                    tests.add("/".join(parts[: index + 1]))
                    break
    production = {root for root in production if not any(f in root for f in exclude)}
    return sorted(production), sorted(tests)
