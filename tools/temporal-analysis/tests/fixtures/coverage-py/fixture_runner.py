"""Run the fixture's complete pytest suite and emit a native coverage.py report."""

from __future__ import annotations

import argparse
import configparser
import json
from pathlib import Path

from coverage import Coverage
import pytest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rcfile", required=True)
    parser.add_argument("--output", required=True)
    arguments = parser.parse_args()

    coverage = Coverage(config_file=arguments.rcfile)
    coverage.start()
    try:
        exit_code = pytest.main(["-q"])
    finally:
        coverage.stop()
        coverage.save()
    output = Path(arguments.output) / "raw" / "coverage.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    coverage.json_report(outfile=str(output))
    inventory_path = output.with_name("coverage-inventory.json")
    inventory_path.write_text(
        json.dumps(_native_inventory(coverage, Path(arguments.rcfile)), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return int(exit_code)


def _native_inventory(coverage: Coverage, rcfile: Path) -> dict[str, object]:
    parser = configparser.ConfigParser(interpolation=None)
    with rcfile.open("r", encoding="utf-8") as stream:
        parser.read_file(stream)
    source_paths = [line.strip() for line in parser["run"]["include"].splitlines() if line.strip()]
    files: dict[str, dict[str, list[int]]] = {}
    for source_path in source_paths:
        _, statements, excluded, missing, _ = coverage.analysis2(source_path)
        excluded_lines = sorted(set(excluded))
        missing_lines = sorted(set(missing).difference(excluded_lines))
        eligible_lines = set(statements).difference(excluded_lines)
        files[source_path] = {
            "executed_lines": sorted(eligible_lines.difference(missing_lines)),
            "missing_lines": missing_lines,
            "excluded_lines": excluded_lines,
        }
    return {
        "meta": {
            "format": 3,
            "version": coverage.__version__,
            "branch_coverage": False,
        },
        "files": files,
    }


if __name__ == "__main__":
    raise SystemExit(main())
