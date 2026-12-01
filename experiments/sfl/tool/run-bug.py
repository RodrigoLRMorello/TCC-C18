"""Module 8: ranking, windows and metrics for one bug (stage 3a of the Python SFL plan).

Usage:
    python run-bug.py --project luigi --bug 3 \
        --coverage ../bugs/luigi-3/pb-coverage.json \
        --outcomes ../bugs/luigi-3/pb-outcomes.json \
        --repo ../repos/luigi \
        [--sensitivity ../bugs/luigi-3/p6-coverage.json]

Inputs:
    --coverage, --outcomes   plan B collection of the buggy version (prepare-bug.py or
                             collect-coverage.sh)
    --repo                   full clone of the project (file history for the windows)
    --sensitivity            optional: coverage of the excluded tests (p6-coverage.json);
                             adds a second result where they count as passing (rule P6,
                             option C)
    <inventory-dir>/<project>-inventory.csv and <project>-triage.csv (stages 1 and 2)

Outputs (in --out-dir):
    <project>-<bug>-results.csv               one row per window x formula (rules §6)
    <project>-<bug>-ranking.csv               audit table of the full ranking
    <project>-<bug>-results-sensibilidade.csv with --sensitivity, same columns
    <project>-<bug>-status.json               always: ranked or not (C2), F, P, size of
                                              the full ranking (read by the consolidation)

Exit codes: 0 ok, 1 error, 2 bug not ranked (rule C2), 3 bug not eligible.
"""

import argparse
import csv
import json
import sys
from pathlib import Path

from sfltool.formulas import FORMULAS, counts, score
from sfltool.metrics import bug_position, exam, ground_truth_statements, parse_ground_truth
from sfltool.ranking import positions
from sfltool.spectrum import SpectrumError, load_spectrum, with_excluded_as_passing
from sfltool.windows import WINDOWS, WindowError, in_window, last_real_change, parse_utc, \
    smallest_window

RESULT_COLUMNS = [
    "projeto", "bug", "janela", "formula", "linhas_no_ranking",
    "posicao_otimista", "posicao_media", "posicao_pessimista",
    "exam_otimista", "exam_media", "exam_pessimista",
]
RANKING_COLUMNS = [
    "arquivo", "linha", "ef", "ep", "nf", "np", "ochiai", "tarantula", "jaccard",
    "ultima_modificacao_arquivo", "menor_janela_arquivo", "gabarito",
]


class RunError(Exception):
    """A problem that must stop the run."""


def read_row(path, bug):
    with open(path, encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row["bug"] == str(bug):
                return row
    raise RunError(f"bug {bug} not found in {path.name}")


def check_failed_tests(inventory, spectrum):
    """Warn when a failing test case is not the benchmark's (prepare-bug.py keeps the
    extra ones that fail consistently on the buggy version as bug-revealing)."""
    if inventory["executor"] != "pytest":
        return  # unittest ids are dotted names; prepare-bug.py converts and checks them
    expected = inventory["testes_falhando"].split(";")
    unexpected = [t for t in spectrum.failed
                  if not any(t == e or t.startswith(e + "[") for e in expected)]
    if unexpected:
        print(f"note: failing test cases besides run_test.sh: {sorted(unexpected)}",
              file=sys.stderr)


def full_ranking(spectrum):
    """Rule P9/C6: the full ranking is every statement with ef > 0."""
    all_counts = counts(spectrum)
    for key, c in all_counts.items():  # invariants of the counts
        if not (0 <= c.ef <= len(spectrum.failed) and 0 <= c.ep <= len(spectrum.passed)):
            raise RunError(f"impossible counts at {key}: {c}")
    return {key: c for key, c in all_counts.items() if c.ef > 0}


def evaluate(project, bug, ranked, truth, file_window):
    """Result rows (rules §6) for every window x formula."""
    full_size = len(ranked)
    rows, previous = [], None
    for window in WINDOWS:
        kept = {key for key in ranked if in_window(file_window[key[0]], window)}
        if previous is not None and not kept <= previous:
            raise RunError(f"windows are not nested at {window}")  # rule A2 sanity check
        previous = kept
        for formula in FORMULAS:
            found = bug_position(positions({key: score(formula, ranked[key]) for key in kept}),
                                 truth)
            row = {"projeto": project, "bug": bug, "janela": window, "formula": formula,
                   "linhas_no_ranking": len(kept)}
            if found is not None:
                row.update(
                    posicao_otimista=found.optimistic, posicao_media=found.average,
                    posicao_pessimista=found.pessimistic,
                    exam_otimista=round(exam(found.optimistic, full_size), 6),
                    exam_media=round(exam(found.average, full_size), 6),
                    exam_pessimista=round(exam(found.pessimistic, full_size), 6))
            rows.append(row)
    return rows


def print_rows(label, rows, ranked, spectrum):
    print(f"{label}: F={len(spectrum.failed)} P={len(spectrum.passed)}, "
          f"{len(ranked)} statements in the full ranking")
    for row in rows:
        if row["formula"] == "ochiai":
            print(f"  janela {row['janela']!s:>8}: {row['linhas_no_ranking']:>5} linhas, "
                  f"posicao {row.get('posicao_otimista', '-')}/{row.get('posicao_media', '-')}"
                  f"/{row.get('posicao_pessimista', '-')} (ochiai)")


def run(args):
    inventory = read_row(args.inventory_dir / f"{args.project}-inventory.csv", args.bug)
    triage = read_row(args.inventory_dir / f"{args.project}-triage.csv", args.bug)
    if triage["elegivel"] != "sim" and not args.force:
        print(f"bug {args.bug} not eligible: {triage['motivo']}", file=sys.stderr)
        return 3

    spectrum = load_spectrum(args.coverage, args.outcomes)
    check_failed_tests(inventory, spectrum)
    ranked = full_ranking(spectrum)
    truth = ground_truth_statements(parse_ground_truth(inventory["linhas_gabarito"]), spectrum)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    prefix = f"{args.project}-{args.bug}"
    status = {"projeto": args.project, "bug": args.bug,
              "status": "ranqueado" if truth & ranked.keys() else "nao ranqueado (C2)",
              "testes_falhando": len(spectrum.failed), "testes_aprovados": len(spectrum.passed),
              "linhas_ranking_completo": len(ranked),
              "gabarito_comandos": [f"{p}:{l}" for p, l in sorted(truth)],
              "gabarito_ranqueado": [f"{p}:{l}" for p, l in sorted(truth & ranked.keys())]}
    with open(args.out_dir / f"{prefix}-status.json", "w", encoding="utf-8") as handle:
        json.dump(status, handle, indent=2, ensure_ascii=False)
    if not truth & ranked.keys():
        print(f"bug {args.bug}: not ranked (C2); ground truth {sorted(truth)}", file=sys.stderr)
        return 2

    anchor = parse_utc(inventory["data_ancora_utc"])
    last_change = {}

    def window_of_files(keys):
        for path in sorted({path for path, _ in keys} - last_change.keys()):
            last_change[path] = last_real_change(args.repo, inventory["commit_buggy"], path)
        return {path: smallest_window(anchor, date) for path, date in last_change.items()}

    file_window = window_of_files(ranked)
    rows = evaluate(args.project, args.bug, ranked, truth, file_window)

    write_csv(args.out_dir / f"{prefix}-results.csv", RESULT_COLUMNS, rows)
    write_csv(args.out_dir / f"{prefix}-ranking.csv", RANKING_COLUMNS, [
        {"arquivo": path, "linha": line, "ef": c.ef, "ep": c.ep, "nf": c.nf, "np": c.np,
         **{name: score(name, c) for name in FORMULAS},
         "ultima_modificacao_arquivo": last_change[path].strftime("%Y-%m-%dT%H:%M:%SZ"),
         "menor_janela_arquivo": file_window[path],
         "gabarito": "sim" if (path, line) in truth else "nao"}
        for (path, line), c in sorted(ranked.items())])
    print(f"ground truth {sorted(truth)}")
    print_rows(prefix, rows, ranked, spectrum)

    if args.sensitivity:
        # Rule P6, option C: the excluded tests counted as passing. The set of ranked
        # statements (ef > 0) cannot change, because only passing tests are added.
        # prepare-bug.py writes p6-coverage.json only when some test was excluded; with
        # none (fastapi-1), the sensitivity result is the main result.
        wide = (with_excluded_as_passing(spectrum, args.sensitivity)
                if args.sensitivity.exists() else spectrum)
        wide_ranked = full_ranking(wide)
        if wide_ranked.keys() != ranked.keys():
            raise RunError("the sensitivity analysis changed the set of ranked statements")
        wide_rows = evaluate(args.project, args.bug, wide_ranked, truth, file_window)
        write_csv(args.out_dir / f"{prefix}-results-sensibilidade.csv", RESULT_COLUMNS,
                  wide_rows)
        print_rows(prefix + " (sensibilidade P6: excluidos como aprovados)", wide_rows,
                   wide_ranked, wide)
    return 0


def write_csv(path, columns, rows):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="SFL ranking and windows for one bug")
    parser.add_argument("--project", required=True)
    parser.add_argument("--bug", required=True, type=int)
    parser.add_argument("--coverage", required=True, type=Path)
    parser.add_argument("--outcomes", required=True, type=Path)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--sensitivity", type=Path,
                        help="p6-coverage.json: also rank with the excluded tests as passing")
    parser.add_argument("--inventory-dir", type=Path, default=here.parent / "inventory")
    parser.add_argument("--out-dir", type=Path, default=here.parent / "results")
    parser.add_argument("--force", action="store_true", help="run a non-eligible bug too")
    args = parser.parse_args()
    try:
        return run(args)
    except (RunError, SpectrumError, WindowError, FileNotFoundError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
