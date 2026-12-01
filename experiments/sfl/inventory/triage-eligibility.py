"""Eligibility triage (stage 2 of the Java SFL plan) for one Defects4J project.

Usage: python triage-eligibility.py --project Csv

Inputs (inventory folder, default: this script's folder):
    <project>-inventory.csv     stage 1 output (only "candidato" rows are used)
    <project>-file-history.csv  first-parent, rename-following, whitespace-insensitive
                                history of every ground-truth file, up to the buggy commit
Output: <project>-triage.csv, one row per candidate bug.

Rules (docs/sfl-experiment-rules-pt-br.md): A2 calendar windows, A4 real modification
(at least one line added or removed ignoring whitespace; pure moves count 0/0),
B4 strict (every ground-truth file must be inside the window), B5 (3-month window).
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

WINDOWS_MONTHS = [3, 6, 9, 12]

OUTPUT_COLUMNS = [
    "projeto",
    "bug",
    "data_ancora_utc",
    "corte_3m_utc",
    "ultima_modificacao",
    "idade_dias",
    "menor_janela",
    "elegivel",
    "motivo",
]


class TriageError(Exception):
    """An input that cannot be trusted: stop instead of writing a wrong triage."""


def utc_text(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def smallest_window(anchor, last_change):
    """Smallest window (3, 6, 9 or 12 months) that contains the change, else 'completa'.

    pd.DateOffset clamps to the last day of the month (May 31 - 3 months = Feb 28/29),
    which is rule A2.
    """
    for months in WINDOWS_MONTHS:
        if last_change >= anchor - pd.DateOffset(months=months):
            return str(months)
    return "completa"


def window_rank(window):
    """Order windows from the smallest to the full history, to pick the widest one."""
    return WINDOWS_MONTHS.index(int(window)) if window != "completa" else len(WINDOWS_MONTHS)


def load_inputs(inventory_dir, project):
    prefix = project.lower()
    inventory = pd.read_csv(inventory_dir / f"{prefix}-inventory.csv", dtype=str,
                            keep_default_na=False)
    candidates = inventory[inventory["status"] == "candidato"].copy()

    history = pd.read_csv(inventory_dir / f"{prefix}-file-history.csv", dtype=str)
    history["data_commit"] = pd.to_datetime(history["data_commit"], utc=True)
    history["linhas_add"] = pd.to_numeric(history["linhas_add"])
    history["linhas_del"] = pd.to_numeric(history["linhas_del"])
    # Rule A4: a real modification adds or removes at least one non-whitespace line.
    history["real"] = (history["linhas_add"] + history["linhas_del"]) > 0
    return candidates, history


def triage_row(project, bug, history):
    bug_id = bug["bug"]
    anchor = pd.Timestamp(bug["data_ancora_utc"])
    files = bug["arquivos_gabarito"].split(";")

    last_changes = {}
    for path in files:
        commits = history[(history["bug"] == bug_id) & (history["arquivo_gabarito"] == path)]
        if commits.empty:
            raise TriageError(f"bug {bug_id}: no history collected for {path}")
        late = commits[commits["data_commit"] > anchor]
        if not late.empty:
            raise TriageError(f"bug {bug_id}: {path} has commits dated after the anchor")
        real = commits[commits["real"]]
        if real.empty:
            raise TriageError(f"bug {bug_id}: {path} has no real modification in its history")
        last_changes[path] = real["data_commit"].max()

    windows = {path: smallest_window(anchor, last) for path, last in last_changes.items()}
    # Rule B4 (strict): the bug is only as recent as its least recent file.
    bug_window = max(windows.values(), key=window_rank)
    oldest_change = min(last_changes.values())
    outside = [Path(path).name for path, window in windows.items() if window != "3"]

    return {
        "projeto": project,
        "bug": int(bug_id),
        "data_ancora_utc": utc_text(anchor),
        "corte_3m_utc": utc_text(anchor - pd.DateOffset(months=3)),
        "ultima_modificacao": ";".join(f"{path}={utc_text(last)}"
                                       for path, last in sorted(last_changes.items())),
        "idade_dias": round((anchor - oldest_change).total_seconds() / 86400, 1),
        "menor_janela": bug_window,
        "elegivel": "sim" if bug_window == "3" else "nao",
        "motivo": "" if not outside else
                  f"fora da janela de 3 meses: {', '.join(sorted(outside))}",
    }


def main():
    parser = argparse.ArgumentParser(description="Eligibility triage (stage 2)")
    parser.add_argument("--project", required=True, help="Defects4J project id, e.g. Csv")
    parser.add_argument("--inventory-dir", type=Path, default=Path(__file__).resolve().parent,
                        help="folder with the input files (default: this script's folder)")
    args = parser.parse_args()

    try:
        candidates, history = load_inputs(args.inventory_dir, args.project)
        rows = [triage_row(args.project, bug, history) for _, bug in candidates.iterrows()]
    except (TriageError, FileNotFoundError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    output = args.inventory_dir / f"{args.project.lower()}-triage.csv"
    triage = pd.DataFrame(rows, columns=OUTPUT_COLUMNS).sort_values("bug")
    triage.to_csv(output, index=False, encoding="utf-8", lineterminator="\n")

    eligible = (triage["elegivel"] == "sim").sum()
    by_window = triage["menor_janela"].value_counts().to_dict()
    print(f"{output.name}: {len(triage)} candidatos, {eligible} elegiveis; "
          f"menor janela: {by_window}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
