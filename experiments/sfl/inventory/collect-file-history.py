"""History of every ground-truth file, up to the buggy commit (input of stage 2).

Usage: python collect-file-history.py --project luigi --repo ../repos/luigi

Reads <project>-inventory.csv (only "candidato" rows) and writes
<project>-file-history.csv with the same columns as the Java side
(csv-file-history.csv), so that triage-eligibility.py can be used unchanged.

For each candidate bug and ground-truth file it runs
    git log --first-parent --diff-merges=first-parent --follow -w --numstat
            <commit_buggy> -- <file>
which applies rules A3 (main line of history, following renames) and A4
(whitespace-only changes and pure moves count 0 added / 0 removed lines).

The Python projects merge pull requests into the main line, so a merge commit
must be measured against its first parent (--diff-merges=first-parent, git >= 2.31).
Without it, older git versions show no diff for merges and the file would look
unchanged in that commit.
"""

import argparse
import subprocess
import sys
from datetime import timezone
from pathlib import Path

import pandas as pd

OUTPUT_COLUMNS = [
    "bug",
    "arquivo_gabarito",
    "commit",
    "data_commit",
    "linhas_add",
    "linhas_del",
    "caminho_no_commit",
]

COMMIT_MARK = "@@commit "


class HistoryError(Exception):
    """An input that cannot be trusted: stop instead of writing a wrong history."""


def file_history(repo, commit, path):
    """[(commit, committer date in UTC, added, removed, path in that commit)]."""
    result = subprocess.run(
        ["git", "-C", str(repo), "log", "--first-parent", "--diff-merges=first-parent",
         "--follow", "-w", "--numstat",
         f"--format={COMMIT_MARK}%H %cI", commit, "--", path],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        raise HistoryError(f"git log failed for {path} at {commit[:8]}: {result.stderr.strip()}")

    rows = []
    current = None
    for line in result.stdout.splitlines():
        if line.startswith(COMMIT_MARK):
            if current is not None:
                rows.append(current)
            sha, date = line[len(COMMIT_MARK):].split(" ", 1)
            moment = pd.Timestamp(date).tz_convert(timezone.utc)
            # A commit with no numstat line under -w changed only whitespace: 0 / 0.
            current = [sha, moment.isoformat(), 0, 0, path]
        elif line.strip() and current is not None:
            added, removed, shown_path = line.split("\t", 2)
            if added == "-" or removed == "-":
                raise HistoryError(f"binary change to {path} in {current[0][:8]}")
            current[2:] = [int(added), int(removed), shown_path]
    if current is not None:
        rows.append(current)
    return rows


def main():
    script_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="Ground-truth file history (stage 2 input)")
    parser.add_argument("--project", required=True, help="BugsInPy project, e.g. luigi")
    parser.add_argument("--repo", type=Path, required=True, help="full clone of the project")
    parser.add_argument("--inventory-dir", type=Path, default=script_dir,
                        help="folder with the inventory and for the output (default: here)")
    args = parser.parse_args()

    prefix = args.project.lower()
    try:
        inventory = pd.read_csv(args.inventory_dir / f"{prefix}-inventory.csv", dtype=str,
                                keep_default_na=False)
        candidates = inventory[inventory["status"] == "candidato"]
        rows = []
        for _, bug in candidates.iterrows():
            for path in bug["arquivos_gabarito"].split(";"):
                history = file_history(args.repo, bug["commit_buggy"], path)
                if not history:
                    raise HistoryError(f"bug {bug['bug']}: no history for {path}")
                rows.extend([bug["bug"], path, *entry] for entry in history)
    except (HistoryError, FileNotFoundError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    output = args.inventory_dir / f"{prefix}-file-history.csv"
    table = pd.DataFrame(rows, columns=OUTPUT_COLUMNS)
    table.to_csv(output, index=False, encoding="utf-8", lineterminator="\n")
    print(f"{output.name}: {len(table)} linhas, {candidates.shape[0]} bugs candidatos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
