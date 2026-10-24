"""Require every native integration case to execute successfully, without skips."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import traceback
import unittest
from collections.abc import Iterator
from pathlib import Path
from typing import TextIO

COMPONENT = Path(__file__).resolve().parent
EXPECTED_CASES = 14
OUTPUT_VARIABLES = {
    "MUTATION_TEST_EVIDENCE": "oci", "MUTATION_JAVA_TEST_EVIDENCE": "java",
    "MUTATION_COSMIC_NATIVE_EVIDENCE": "cosmic", "MUTATION_TIMEOUT_EVIDENCE": "timeout",
    "MUTATION_PIT_NATIVE_EVIDENCE": "pit", "MUTATION_RESULTS_EVIDENCE": "results",
    "MUTATION_RUNNER_EVIDENCE": "runner", "MUTATION_OPTIMIZED_NATIVE_EVIDENCE": "optimized",
    "MUTATION_NATIVE_PACKAGE_EVIDENCE": "installation",
}


def cases(suite: unittest.TestSuite) -> Iterator[unittest.TestCase]:
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from cases(item)
        else:
            yield item


def execute_suite(suite: unittest.TestSuite, stream: TextIO, expected: int) -> dict[str, object]:
    discovered = suite.countTestCases()
    if discovered != expected or not expected:
        raise ValueError(f"Expected {expected} native cases; discovered {discovered}")
    result = unittest.TextTestRunner(stream=stream, verbosity=2, failfast=True).run(suite)
    passed = result.wasSuccessful() and not result.skipped and result.testsRun == expected
    return {
        "state": "passed" if passed else "blocked", "expected": expected,
        "executed": result.testsRun, "skipped": [(case.id(), reason) for case, reason in result.skipped],
        "failures": [(case.id(), detail) for case, detail in result.failures],
        "errors": [(case.id(), detail) for case, detail in result.errors],
    }


def prepare_fixtures(suite: unittest.TestSuite) -> dict[str, object]:
    """Exercise per-case setup without running native bodies or class-level I/O."""
    errors = []
    count = 0
    for case in cases(suite):
        count += 1
        try:
            case.setUp()
            case.tearDown()
        except Exception:
            errors.append((case.id(), traceback.format_exc()))
        finally:
            if not case.doCleanups():
                errors.append((case.id(), "Fixture cleanup failed"))
    return {"state": "preparation-failed" if errors else "prepared-only",
            "prepared": count, "errors": errors, "native_validated": False}


def require_executable_workspace(temporary: Path) -> None:
    probe = temporary / "executable-probe.sh"
    probe.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8", newline="\n")
    probe.chmod(0o755)
    if os.name != "nt" and not os.access(probe, os.X_OK):
        raise ValueError("Native TEMP must permit execution; choose a filesystem without noexec")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New immutable attempt directory")
    parser.add_argument("--python-image", help="Cached tagged Python image with setuptools>=68 and wheel")
    parser.add_argument("--java-image", help="Cached Java/Maven image without PIT in its offline cache")
    parser.add_argument("--historical-evidence", type=Path, help="Explicit original bundles; otherwise generate fresh fixtures")
    parser.add_argument("--prepare-only", action="store_true", help="Check fixture setup; never grants native validation")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    temporary = output / "temporary"
    temporary.mkdir()
    os.environ.update(TEMP=str(temporary), TMP=str(temporary), GIT_CEILING_DIRECTORIES=str(temporary))
    # tempfile can have been imported before environment preparation.
    import tempfile
    tempfile.tempdir = str(temporary)
    for variable, relative in OUTPUT_VARIABLES.items():
        os.environ[variable] = str(output / relative)
    os.environ["MUTATION_TEST_IMAGE"] = args.python_image or "preparation-only"
    os.environ["MUTATION_TEST_BASE_IMAGE"] = args.python_image or "preparation-only"
    os.environ["MUTATION_JAVA_TEST_IMAGE"] = args.java_image or "preparation-only"
    os.environ.pop("MUTATION_HISTORICAL_EVIDENCE", None)
    if args.historical_evidence:
        os.environ["MUTATION_HISTORICAL_EVIDENCE"] = str(args.historical_evidence.resolve())
    summary = {"state": "blocked", "native_validated": False}
    images = {}
    try:
        if not args.prepare_only:
            if not args.python_image or not args.java_image:
                raise ValueError("--python-image and --java-image are required for native execution")
            if args.python_image.startswith("sha256:"):
                raise ValueError("--python-image requires a cached tag usable in Dockerfile FROM, not an image ID")
            require_executable_workspace(temporary)
            # Each execution retains the executor's Linux-image and container checks.
            for variable, image in (("MUTATION_TEST_IMAGE", args.python_image),
                                    ("MUTATION_JAVA_TEST_IMAGE", args.java_image)):
                inspected = subprocess.run(["docker", "image", "inspect", "--format", "{{.Id}} {{.Os}}", image],
                                           check=True, capture_output=True, text=True, timeout=15)
                fields = inspected.stdout.split()
                if len(fields) != 2 or fields[1] != "linux":
                    raise ValueError(f"Native validation requires a cached Linux image: {image}")
                os.environ[variable] = fields[0]
                images[variable] = {"reference": image, "image_id": fields[0], "os": fields[1]}
        suite = unittest.defaultTestLoader.discover(
            str(COMPONENT / "tests/integration"), pattern="test_native_*.py",
            top_level_dir=str(COMPONENT / "tests"),
        )
        identifiers = [case.id() for case in cases(suite)]
        if len(identifiers) != EXPECTED_CASES or any("_FailedTest" in name for name in identifiers):
            raise ValueError(f"Native discovery failed: expected {EXPECTED_CASES} cases; found {identifiers}")
        if args.prepare_only:
            summary = prepare_fixtures(suite)
        else:
            with (output / "tests.log").open("w", encoding="utf-8") as log:
                summary = execute_suite(suite, log, EXPECTED_CASES)
            summary["native_validated"] = summary["state"] == "passed"
        summary.update(case_ids=identifiers, results_reference=(
            "historical-bundles" if args.historical_evidence else "fresh-native-fixtures"))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        summary["error"] = str(error)
    summary["images"] = images
    (output / "validation.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary["state"] in {"passed", "prepared-only"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
