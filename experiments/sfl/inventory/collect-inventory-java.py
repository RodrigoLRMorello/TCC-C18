"""Stages 1 and 2 for one Defects4J project, in a single command.

Usage (Docker Desktop running):
    python collect-inventory-java.py --project Codec --repo ../repos/commons-codec

Steps:
    1. in the Defects4J image: defects4j query, committer date of each buggy commit
       and pom.xml presence, and a copy of the patches, into the inventory folder
       (<project>-query.csv, <project>-git.csv, patches/<Project>/)
    2. checks that every buggy commit exists in the clone (the windows use the clone)
    3. build-bug-inventory.py, collect-file-history.py and triage-eligibility.py

The history runs on the host, not in the image: the image's git (2.25) has no
--diff-merges, and without it merge commits are not measured.
"""

import argparse
import csv
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
D4J_IMAGE = "defects4j:3.0.1"

COLLECT = r"""
set -e
P="$1"; p="$2"
R=$(defects4j info -p "$P" 2>/dev/null | awk '/Repository:/{print $2}')
Q="revision.id.buggy,revision.date.buggy,tests.trigger,classes.modified"
{ echo "bug.id,$Q"; defects4j query -p "$P" -q "$Q" 2>/dev/null; } > "/out/$p-query.csv"
{ echo "bug.id,revision.id.buggy,revision.id.fixed,committer_date,has_pom"
  defects4j query -p "$P" -q "revision.id.buggy,revision.id.fixed" 2>/dev/null |
  while IFS=, read -r b rb rf; do
    d=$(git --git-dir="$R" log -1 --format=%cI "$rb")
    # pom.xml at the root or one level down, in a module folder (Gson-1: gson/pom.xml)
    if git --git-dir="$R" ls-tree -r --name-only "$rf" | grep -qE '^([^/]+/)?pom\.xml$'
    then h=yes; else h=no; fi
    echo "$b,$rb,$rf,$d,$h"
  done; } > "/out/$p-git.csv"
mkdir -p "/out/patches/$P"
cp /defects4j/framework/projects/"$P"/patches/*.src.patch "/out/patches/$P/"
"""


class CollectError(Exception):
    """A step that failed: stop before producing tables from incomplete inputs."""


def collect_inputs(project, inventory_dir):
    result = subprocess.run(
        ["docker", "run", "--rm", "-v", f"{inventory_dir.as_posix()}:/out", D4J_IMAGE,
         "bash", "-c", COLLECT, "collect", project, project.lower()],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        raise CollectError(f"Defects4J container failed:\n{result.stderr[-1500:]}")


def check_commits_in_clone(project, inventory_dir, repo):
    with open(inventory_dir / f"{project.lower()}-git.csv", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise CollectError(f"no bugs collected for {project}")
    query = "".join(f"{row['revision.id.buggy']}^{{commit}}\n" for row in rows)
    result = subprocess.run(["git", "-C", str(repo), "cat-file", "--batch-check"], input=query,
                            capture_output=True, text=True)
    if result.returncode != 0:
        raise CollectError(f"git failed on {repo}: {result.stderr.strip()}")
    missing = [row["bug.id"] for row, line in zip(rows, result.stdout.splitlines())
               if line.endswith("missing")]
    if missing:
        raise CollectError(f"buggy commits of bugs {missing} are not in {repo}")
    return len(rows)


def run_step(script, *arguments):
    result = subprocess.run([sys.executable, str(HERE / script), *arguments],
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.stderr.strip():
        print(result.stderr.strip(), file=sys.stderr)
    if result.returncode != 0:
        raise CollectError(f"{script} failed (exit {result.returncode})")
    print(result.stdout.strip())


def main():
    parser = argparse.ArgumentParser(description="Inventory and triage of a Defects4J project")
    parser.add_argument("--project", required=True, help="Defects4J project id, e.g. Codec")
    parser.add_argument("--repo", type=Path, required=True, help="full clone of the project")
    parser.add_argument("--inventory-dir", type=Path, default=HERE)
    args = parser.parse_args()
    inventory_dir = args.inventory_dir.resolve()
    common = ["--project", args.project, "--inventory-dir", str(inventory_dir)]
    try:
        collect_inputs(args.project, inventory_dir)
        bugs = check_commits_in_clone(args.project, inventory_dir, args.repo)
        print(f"{args.project}: {bugs} bugs; todos os commits com bug existem no clone")
        run_step("build-bug-inventory.py", *common)
        run_step("collect-file-history.py", *common, "--repo", str(args.repo))
        run_step("triage-eligibility.py", *common)
    except CollectError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
