"""Turn the tests that failed in the isolated baseline into the deselect list of a profile.

    deselect.py <slug>

Reads failing_tests from batch-work/<slug>/summary.json (written by run-flow.py when the baseline
fails) and writes profiles/<slug>/deselected-tests.txt: pytest node ids for Python, test classes
for Maven and Gradle. The list is added to what was already there, and deselect_rounds in the
config is increased. The next run-flow.py excludes these tests in every window, so all five
windows run the same suite.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from batch_common import CLONES, PROFILES, WORK


def python_node_id(classname: str, name: str, tracked: set[str]) -> str | None:
    parts = classname.split(".")
    for end in range(len(parts), 0, -1):
        path = "/".join(parts[:end]) + ".py"
        if path in tracked:
            return "::".join([path, *parts[end:], name])
    return None


def main(slug: str) -> int:
    summary = json.loads((WORK / slug / "summary.json").read_text(encoding="utf-8"))
    config_file = PROFILES / slug / "config.json"
    config = json.loads(config_file.read_text(encoding="utf-8"))
    failing = summary.get("failing_tests", [])
    if not failing:
        print("no failing tests recorded")
        return 1
    ids: set[str] = set()
    if config["build"] == "python":
        tracked = set(subprocess.run(
            ["git", "-C", str(CLONES / slug), "ls-files", "*.py"], check=True, capture_output=True, text=True
        ).stdout.split())
        for test in failing:
            node = python_node_id(test["classname"], test["name"], tracked)
            if node is None:
                print(f"cannot map {test['classname']} {test['name']}")
                return 1
            ids.add(node)
    else:
        ids = {test["classname"].split("$")[0] for test in failing if test["classname"]}
    target = PROFILES / slug / "deselected-tests.txt"
    existing = {line for line in target.read_text(encoding="utf-8").splitlines() if line.strip()} if target.exists() else set()
    target.write_text("".join(f"{line}\n" for line in sorted(existing | ids)), encoding="utf-8")
    config["deselect_rounds"] = config.get("deselect_rounds", 0) + 1
    config_file.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(ids)} new entries, {len(existing | ids)} in total -> {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
