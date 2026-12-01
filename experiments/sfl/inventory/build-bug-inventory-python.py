"""Bug inventory (stage 1 of the Python SFL plan) for one BugsInPy project.

Usage: python build-bug-inventory-python.py --project luigi --repo ../repos/luigi

Inputs:
    <bugsinpy>/projects/<project>/bugs/<id>/   bug.info, run_test.sh, bug_patch.txt,
                                               requirements.txt (BugsInPy metadata)
    --repo                                     full clone of the project, for commit dates
Output: <project>-inventory.csv in the inventory folder, one row per bug.

Rules (docs/sfl-experiment-rules-python-pt-br.md): A1 anchor = committer date in UTC,
B2/P12 bugs without ground-truth lines are excluded, P4 pinned pytest older than 3.8
is excluded, P10 production files only, P11 ground truth = removed or changed lines
on the buggy side, without blank or comment-only lines.
"""

import argparse
import re
import subprocess
import sys
from datetime import timezone
from pathlib import Path, PurePosixPath

import pandas as pd

OUTPUT_COLUMNS = [
    "projeto",
    "bug",
    "commit_buggy",
    "data_ancora_utc",
    "n_testes_falhando",
    "testes_falhando",
    "arquivos_gabarito",
    "linhas_gabarito",
    "n_linhas_gabarito",
    "so_adicao",
    "python_version",
    "pytest_fixado",
    "executor",
    "status",
    "motivo",
]

# "@@ -a,b +c,d @@"; a missing length means 1.
HUNK_HEADER = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
INFO_LINE = re.compile(r'^\s*(\w+)\s*=\s*"(.*)"\s*$')
PYTEST_PIN = re.compile(r"^pytest==([\w.]+)\s*$", re.IGNORECASE | re.MULTILINE)
MIN_PYTEST = (3, 8)  # rule P4: pytest-json-report needs pytest >= 3.8
TEST_DIRS = {"test", "tests"}


class InventoryError(Exception):
    """An input that cannot be trusted: stop instead of writing a wrong inventory."""


def parse_patch(text):
    """Removed or changed lines on the buggy side: [(path, line number, text)].

    BugsInPy patches go from the buggy to the fixed version, so the ground truth is
    the "-" lines, numbered from the "-a" side of each hunk header.
    """
    removed = []
    current_file = None
    old_left = new_left = 0
    line_no = None

    for raw in text.splitlines():
        in_hunk = old_left > 0 or new_left > 0

        if not in_hunk:
            header = HUNK_HEADER.match(raw)
            if header:
                line_no = int(header.group(1))
                old_left = int(header.group(2)) if header.group(2) is not None else 1
                new_left = int(header.group(4)) if header.group(4) is not None else 1
            elif raw.startswith("--- "):
                path = raw[4:].strip()
                current_file = None if path == "/dev/null" else path.removeprefix("a/")
            # "diff --git", "index", "+++ b/..." and similar headers need no action.
            continue

        if raw.startswith("\\"):  # "\ No newline at end of file"
            continue
        if raw.startswith("-"):
            if current_file is None:
                raise InventoryError(f"removed line without a file at line {line_no}")
            removed.append((current_file, line_no, raw[1:]))
            line_no += 1
            old_left -= 1
        elif raw.startswith("+"):
            new_left -= 1
        else:  # context line; an empty line is an empty context line
            line_no += 1
            old_left -= 1
            new_left -= 1

        if old_left < 0 or new_left < 0:
            raise InventoryError(f"hunk longer than its header near buggy line {line_no}")

    if old_left > 0 or new_left > 0:
        raise InventoryError("patch ended inside a hunk")

    return removed


def is_production(path, package):
    """Rule P10: a .py file inside the project package and outside test folders."""
    parts = PurePosixPath(path).parts
    return (path.endswith(".py") and len(parts) > 1 and parts[0] == package
            and not TEST_DIRS.intersection(parts[1:-1]))


def is_rankable(text):
    """Rule P11: blank and comment-only lines can never be ranked."""
    stripped = text.strip()
    return bool(stripped) and not stripped.startswith("#")


def read_info(path):
    info = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = INFO_LINE.match(line)
        if match:
            info[match.group(1)] = match.group(2)
    for key in ("python_version", "buggy_commit_id", "fixed_commit_id"):
        if not info.get(key):
            raise InventoryError(f"{path}: missing {key}")
    return info


def parse_run_test(text):
    """Test runner and test ids, as BugsInPy writes them in run_test.sh."""
    runners, tests = set(), []
    for line in text.splitlines():
        words = line.split()
        if not words:
            continue
        if words[0] in ("pytest", "py.test"):
            runner, args = "pytest", words[1:]
        elif words[0] in ("python", "python3") and words[1:3] == ["-m", "pytest"]:
            runner, args = "pytest", words[3:]
        elif words[0] in ("python", "python3") and words[1:3] == ["-m", "unittest"]:
            runner, args = "unittest", words[3:]
        else:
            raise InventoryError(f"unknown test command: {line!r}")
        runners.add(runner)
        tests.extend(arg for arg in args if not arg.startswith("-"))
    if len(runners) != 1 or not tests:
        raise InventoryError(f"expected one runner and at least one test, got {runners}")
    return runners.pop(), tests


def read_requirements(path):
    """BugsInPy requirements come in UTF-8 or UTF-16 (luigi), with or without a BOM."""
    if not path.exists():
        return ""
    raw = path.read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    return raw.decode("utf-8-sig", errors="replace")


def version_tuple(text):
    return tuple(int(part) for part in re.findall(r"\d+", text)[:3])


def commit_date_utc(repo, commit):
    result = subprocess.run(["git", "-C", str(repo), "show", "-s", "--format=%cI", commit],
                            capture_output=True, text=True)
    if result.returncode != 0:
        raise InventoryError(f"commit {commit} not found in {repo}")
    moment = pd.Timestamp(result.stdout.strip())
    return moment.tz_convert(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def check_against_source(repo, bug_id, commit, removed):
    """Each removed line must be, word for word, that line of the file at the buggy commit."""
    contents = {}
    for path, line_no, text in removed:
        if path not in contents:
            result = subprocess.run(["git", "-C", str(repo), "show", f"{commit}:{path}"],
                                    capture_output=True, text=True, encoding="utf-8",
                                    errors="replace")
            if result.returncode != 0:
                raise InventoryError(f"bug {bug_id}: {path} not found at {commit[:8]}")
            contents[path] = result.stdout.splitlines()
        lines = contents[path]
        if line_no > len(lines) or lines[line_no - 1].rstrip() != text.rstrip():
            raise InventoryError(f"bug {bug_id}: {path}:{line_no} differs from the patch")


def warn_if_not_parent(repo, bug_id, buggy, fixed):
    """The fixed commit should be a child of the buggy one (checked in thefuck-1, luigi-3)."""
    result = subprocess.run(["git", "-C", str(repo), "rev-parse", f"{fixed}^1"],
                            capture_output=True, text=True)
    if result.returncode != 0 or result.stdout.strip() != buggy:
        print(f"warning: bug {bug_id}: fixed commit's first parent is not the buggy commit",
              file=sys.stderr)


def inventory_row(project, package, bug_dir, repo):
    bug_id = int(bug_dir.name)
    info = read_info(bug_dir / "bug.info")
    runner, tests = parse_run_test((bug_dir / "run_test.sh").read_text(encoding="utf-8"))
    requirements = read_requirements(bug_dir / "requirements.txt")
    pin = PYTEST_PIN.search(requirements)
    pytest_pin = pin.group(1) if pin else ""

    try:
        removed = parse_patch((bug_dir / "bug_patch.txt").read_text(encoding="utf-8"))
    except InventoryError as error:
        raise InventoryError(f"bug {bug_id} (bug_patch.txt): {error}") from error

    production = [(path, line, text) for path, line, text in removed
                  if is_production(path, package)]
    faulty = sorted({(path, line) for path, line, text in production if is_rankable(text)})
    files = sorted({path for path, _ in faulty})

    buggy, fixed = info["buggy_commit_id"], info["fixed_commit_id"]
    anchor = commit_date_utc(repo, buggy)
    check_against_source(repo, bug_id, buggy, production)
    warn_if_not_parent(repo, bug_id, buggy, fixed)

    reasons = []
    if not production:
        reasons.append("so linhas adicionadas (B2)")
    elif not faulty:
        reasons.append("so comentarios ou linhas em branco (P11)")
    if pytest_pin and version_tuple(pytest_pin) < MIN_PYTEST:
        reasons.append(f"pytest fixado {pytest_pin} < 3.8 (P4)")

    return {
        "projeto": project,
        "bug": bug_id,
        "commit_buggy": buggy,
        "data_ancora_utc": anchor,
        "n_testes_falhando": len(tests),
        "testes_falhando": ";".join(tests),
        "arquivos_gabarito": ";".join(files),
        "linhas_gabarito": ";".join(f"{path}:{line}" for path, line in faulty),
        "n_linhas_gabarito": len(faulty),
        "so_adicao": "sim" if not production else "nao",
        "python_version": info["python_version"],
        "pytest_fixado": pytest_pin,
        "executor": runner,
        "status": "excluido" if reasons else "candidato",
        "motivo": "; ".join(reasons),
    }


def main():
    script_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="Bug inventory (stage 1, Python)")
    parser.add_argument("--project", required=True, help="BugsInPy project, e.g. luigi")
    parser.add_argument("--repo", type=Path, required=True,
                        help="full clone of the project (for commit dates)")
    parser.add_argument("--package", help="production package folder (default: --project)")
    parser.add_argument("--bugsinpy", type=Path, default=script_dir.parent / "BugsInPy",
                        help="BugsInPy clone (default: ../BugsInPy)")
    parser.add_argument("--inventory-dir", type=Path, default=script_dir,
                        help="output folder (default: this script's folder)")
    args = parser.parse_args()
    package = args.package or args.project

    try:
        bugs_dir = args.bugsinpy / "projects" / args.project / "bugs"
        bug_dirs = sorted((d for d in bugs_dir.iterdir() if d.name.isdigit()),
                          key=lambda d: int(d.name))
        if not bug_dirs:
            raise InventoryError(f"no bugs found in {bugs_dir}")
        rows = [inventory_row(args.project, package, d, args.repo) for d in bug_dirs]
    except (InventoryError, FileNotFoundError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    output = args.inventory_dir / f"{args.project.lower()}-inventory.csv"
    inventory = pd.DataFrame(rows, columns=OUTPUT_COLUMNS)
    inventory.to_csv(output, index=False, encoding="utf-8", lineterminator="\n")

    candidates = (inventory["status"] == "candidato").sum()
    print(f"{output.name}: {len(inventory)} bugs, {candidates} candidatos, "
          f"{len(inventory) - candidates} excluidos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
