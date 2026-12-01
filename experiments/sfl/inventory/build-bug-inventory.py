"""
    Usage: python build-bug-inventory.py --project Csv
"""

import argparse
import re
import sys
from datetime import timezone
from pathlib import Path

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
    "tem_pom",
    "status",
    "motivo",
]

# Rule A5: days on which a project's history was rewritten. Every commit of that day has
# the same committer date whatever its real age (Jsoup: 433 commits authored from 2009-12
# to 2011-07), so the anchor and the windows of those bugs mean nothing.
REWRITTEN_HISTORY_DAYS = {"Jsoup": "2011-07-02"}

# "@@ -a,b +c,d @@"; a missing length means 1.
HUNK_HEADER = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


class InventoryError(Exception):
    """An input that cannot be trusted: stop instead of writing a wrong inventory."""


def parse_patch(text):
    faulty = []
    current_file = None
    old_left = new_left = 0
    line_no = None

    for raw in text.splitlines():
        in_hunk = old_left > 0 or new_left > 0

        if not in_hunk:
            header = HUNK_HEADER.match(raw)
            if header:
                old_left = int(header.group(2)) if header.group(2) is not None else 1
                line_no = int(header.group(3))
                new_left = int(header.group(4)) if header.group(4) is not None else 1
            elif raw.startswith("+++ "):
                path = raw[4:].strip()
                current_file = None if path == "/dev/null" else path.removeprefix("b/")
            # "diff --git", "index", "--- a/..." and similar headers need no action.
            continue

        if raw.startswith("\\"):  # "\ No newline at end of file"
            continue
        if raw.startswith("+"):
            if current_file is None:
                raise InventoryError(f"buggy line without a file at line {line_no}")
            faulty.append((current_file, line_no))
            line_no += 1
            new_left -= 1
        elif raw.startswith("-"):
            old_left -= 1
        else:  # context line; an empty line is an empty context line
            line_no += 1
            old_left -= 1
            new_left -= 1

        if old_left < 0 or new_left < 0:
            raise InventoryError(f"hunk longer than its header near buggy line {line_no}")

    if old_left > 0 or new_left > 0:
        raise InventoryError("patch ended inside a hunk")

    return sorted(set(faulty))


def to_utc(timestamp):
    """'2016-07-30T23:42:51-07:00' -> '2016-07-31T06:42:51Z'."""
    moment = pd.Timestamp(timestamp)
    if moment.tzinfo is None:
        raise InventoryError(f"date without a time zone: {timestamp}")
    return moment.tz_convert(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_inputs(inventory_dir, project):
    prefix = project.lower()
    query = pd.read_csv(inventory_dir / f"{prefix}-query.csv", dtype=str)
    git = pd.read_csv(inventory_dir / f"{prefix}-git.csv", dtype=str)

    bugs = query.merge(git, on="bug.id", how="outer", suffixes=("", "_git"), indicator=True)
    missing = bugs[bugs["_merge"] != "both"]
    if not missing.empty:
        raise InventoryError(f"bugs in only one input file: {missing['bug.id'].tolist()}")
    mismatch = bugs[bugs["revision.id.buggy"] != bugs["revision.id.buggy_git"]]
    if not mismatch.empty:
        raise InventoryError(f"buggy commit differs between inputs: {mismatch['bug.id'].tolist()}")

    bugs["bug.id"] = bugs["bug.id"].astype(int)
    return bugs.sort_values("bug.id")


def check_against_modified_classes(bug_id, files, classes_modified):
    expected = {name.replace(".", "/") + ".java" for name in classes_modified.split(";")}
    for path in files:
        if not any(path.endswith(suffix) for suffix in expected):
            print(f"warning: bug {bug_id}: {path} not in classes.modified", file=sys.stderr)


def inventory_row(project, bug, patches_dir):
    bug_id = bug["bug.id"]
    patch_file = patches_dir / f"{bug_id}.src.patch"
    try:
        faulty = parse_patch(patch_file.read_text(encoding="utf-8"))
    except InventoryError as error:
        raise InventoryError(f"bug {bug_id} ({patch_file.name}): {error}") from error

    files = sorted({path for path, _ in faulty})
    check_against_modified_classes(bug_id, files, bug["classes.modified"])

    has_pom = {"yes": "sim", "no": "nao"}.get(bug["has_pom"])
    if has_pom is None:
        raise InventoryError(f"bug {bug_id}: unexpected has_pom value {bug['has_pom']!r}")

    add_only = len(faulty) == 0
    anchor = to_utc(bug["committer_date"])
    if has_pom == "nao":
        status, reason = "excluido", "sem pom.xml"
    elif add_only:
        status, reason = "excluido", "so linhas adicionadas (B2)"
    elif anchor.startswith(REWRITTEN_HISTORY_DAYS.get(project, "-")):
        status, reason = "excluido", "historico reescrito: data do commit invalida (A5)"
    else:
        status, reason = "candidato", ""

    tests = [name for name in bug["tests.trigger"].split(";") if name]
    return {
        "projeto": project,
        "bug": bug_id,
        "commit_buggy": bug["revision.id.buggy"],
        "data_ancora_utc": anchor,
        "n_testes_falhando": len(tests),
        "testes_falhando": ";".join(tests),
        "arquivos_gabarito": ";".join(files),
        "linhas_gabarito": ";".join(f"{path}:{line}" for path, line in faulty),
        "n_linhas_gabarito": len(faulty),
        "so_adicao": "sim" if add_only else "nao",
        "tem_pom": has_pom,
        "status": status,
        "motivo": reason,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", required=True, help="Defects4J project id, e.g. Csv")
    parser.add_argument(
        "--inventory-dir",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="folder with the input files (default: this script's folder)",
    )
    args = parser.parse_args()

    try:
        bugs = load_inputs(args.inventory_dir, args.project)
        patches_dir = args.inventory_dir / "patches" / args.project
        rows = [inventory_row(args.project, bug, patches_dir) for _, bug in bugs.iterrows()]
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
