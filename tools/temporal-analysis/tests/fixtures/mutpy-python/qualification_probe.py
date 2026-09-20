"""Record one real MutPy qualification command without invoking a shell."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


_NAME_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    arguments = parser.parse_args(argv)
    if not _NAME_PATTERN.fullmatch(arguments.name):
        parser.error("name must use kebab-case")
    command = tuple(arguments.command)
    if command[:1] == ("--",):
        command = command[1:]
    if not command or any(not token for token in command):
        parser.error("a non-empty command is required after --")

    completed = subprocess.run(command, check=False, capture_output=True)
    arguments.output.mkdir(parents=True, exist_ok=True)
    stdout_name = f"{arguments.name}.stdout.log"
    stderr_name = f"{arguments.name}.stderr.log"
    arguments.output.joinpath(stdout_name).write_bytes(completed.stdout)
    arguments.output.joinpath(stderr_name).write_bytes(completed.stderr)
    document = {
        "argv": list(command),
        "exit_code": completed.returncode,
        "stderr_path": stderr_name,
        "stdout_path": stdout_name,
    }
    arguments.output.joinpath(f"{arguments.name}.json").write_text(
        json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return completed.returncode


if __name__ == "__main__":
    sys.exit(main())
