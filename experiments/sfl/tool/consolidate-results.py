"""Stage 7 (Python): consolidate every bug into the two tables of the rules (§6).

Usage: python consolidate-results.py [--projects luigi tornado scrapy fastapi]

Inputs (experiments/sfl/):
    inventory/<project>-inventory.csv, inventory/<project>-triage.csv   stages 1 and 2
    bugs/<project>-<bug>/pb-outcomes.json, exclude-args.txt,
        prepare-summary.json (absent for luigi-3, prepared by hand)      stages 4-5
    results/<project>-<bug>-status.json, -results.csv,  (or --results-dir)
        -results-sensibilidade.csv                                       stage 6
Outputs (results/):
    python-bugs.csv                    one row per inventory bug (H1); the columns of
                                       rules §6 first, then Python-only columns
    python-results.csv                 one row per analysed bug x window x formula (H2)
    python-results-sensibilidade.csv   the same with the excluded tests as passing (P6, C)

Columns of the bugs table:
    elegivel   the triage result (rule B5): the ground-truth files changed in the last
               3 months. It is the H1 measure, so pipeline problems do not change it.
    status     where the bug stands in the pipeline: analisado, nao ranqueado (C2),
               preparado sem ranking, pendente, or excluido (inventory, triage, or
               execution: "excluded_bugs" in projects.json).
    motivo     why a bug is excluded or not analysed.
"""

import argparse
import csv
import json
import sys
from pathlib import Path

from sfltool.spectrum import outcome_of

LAB = Path(__file__).resolve().parent.parent
DEFAULT_RESULTS = LAB / "results"

BUG_COLUMNS = [
    # rules §6
    "projeto", "bug", "commit_buggy", "data_ancora", "n_testes_falhando",
    "arquivos_gabarito", "linhas_gabarito", "ultima_modificacao", "elegivel", "motivo",
    # Python only
    "status", "idade_dias", "menor_janela", "python_version", "executor",
    "testes_falhando_coleta", "testes_extras_que_revelam_bug", "testes_coletados",
    "testes_excluidos", "arquivos_de_teste_ignorados", "pct_testes_excluidos",
    "excluidos_que_executam_gabarito", "linhas_ranking_completo",
]


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def read_json(path):
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def collection_numbers(bug_dir):
    """F, collected, deselected and ignored files, from the collection itself."""
    outcomes = read_json(bug_dir / "pb-outcomes.json")
    if outcomes is None:
        return {}
    summary = outcomes["summary"]
    failed = sum(1 for test in outcomes["tests"] if outcome_of(test) == "failed")
    ignored = 0
    exclude = bug_dir / "exclude-args.txt"
    if exclude.exists():
        ignored = sum(1 for line in exclude.read_text(encoding="utf-8").splitlines()
                      if line.startswith("--ignore="))
    collected, deselected = summary.get("collected", 0), summary.get("deselected", 0)
    return {
        "testes_falhando_coleta": failed,
        "testes_coletados": collected,
        "testes_excluidos": deselected,
        "arquivos_de_teste_ignorados": ignored,
        "pct_testes_excluidos": round(100.0 * deselected / collected, 2) if collected else "",
    }


def bug_row(project, inv, tri, results_dir, excluded):
    bug = inv["bug"]
    row = {
        "projeto": project, "bug": int(bug), "commit_buggy": inv["commit_buggy"],
        "data_ancora": inv["data_ancora_utc"], "n_testes_falhando": inv["n_testes_falhando"],
        "arquivos_gabarito": inv["arquivos_gabarito"], "linhas_gabarito": inv["linhas_gabarito"],
        "python_version": inv["python_version"], "executor": inv["executor"],
    }
    if inv["status"] != "candidato":
        row.update(elegivel="nao", status="excluido (inventario)", motivo=inv["motivo"])
        return row

    row.update(ultima_modificacao=tri["ultima_modificacao"], idade_dias=tri["idade_dias"],
               menor_janela=tri["menor_janela"], elegivel=tri["elegivel"])
    if tri["elegivel"] != "sim":
        row.update(status="excluido (triagem)", motivo=tri["motivo"])
        return row
    if bug in excluded:
        row.update(status="excluido (execucao)", motivo=excluded[bug])
        return row

    name = f"{project}-{bug}"
    bug_dir = LAB / "bugs" / name
    row.update(collection_numbers(bug_dir))
    summary = read_json(bug_dir / "prepare-summary.json")
    if summary:
        row["testes_extras_que_revelam_bug"] = ";".join(summary["falhas_extras_mantidas"])
        # distinct excluded tests that execute at least one ground-truth line (P6, C)
        row["excluidos_que_executam_gabarito"] = len(set().union(
            *summary["p6_gabarito_executado_por_excluidos"].values()))

    status = read_json(results_dir / f"{name}-status.json")
    if status is not None:
        row["linhas_ranking_completo"] = status["linhas_ranking_completo"]
        if status["status"] == "ranqueado":
            row["status"] = "analisado"
        else:
            row.update(status=status["status"],
                       motivo="o teste que falha nao executa o gabarito (C2)")
    elif row.get("testes_coletados"):
        row.update(status="preparado sem ranking", motivo="falta rodar o run-bug.py")
    else:
        row.update(status="pendente", motivo="falta preparar o bug (prepare-bug.py)")
    return row


def main():
    parser = argparse.ArgumentParser(description="Consolidate the Python SFL results")
    parser.add_argument("--projects", nargs="+",
                        help="default: every project in projects.json")
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS,
                        help="folder with the run-bug.py outputs and for the tables")
    args = parser.parse_args()
    out = args.results_dir

    configs = read_json(Path(__file__).resolve().parent / "projects.json")
    bugs, results, sensitivity = [], [], []
    for project in args.projects or list(configs):
        inventory = read_csv(LAB / "inventory" / f"{project}-inventory.csv")
        triage = {row["bug"]: row for row in read_csv(LAB / "inventory" / f"{project}-triage.csv")}
        excluded = configs[project].get("excluded_bugs", {})
        for inv in inventory:
            row = bug_row(project, inv, triage.get(inv["bug"]), out, excluded)
            bugs.append(row)
            if row["status"] == "analisado":
                name = f"{project}-{inv['bug']}"
                results += read_csv(out / f"{name}-results.csv")
                extra = out / f"{name}-results-sensibilidade.csv"
                if extra.exists():
                    sensitivity += read_csv(extra)

    write(out / "python-bugs.csv", BUG_COLUMNS, bugs)
    result_columns = list(results[0].keys()) if results else []
    write(out / "python-results.csv", result_columns, results)
    write(out / "python-results-sensibilidade.csv", result_columns, sensitivity)
    report(bugs, results, out)
    return 0


def write(path, columns, rows):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def report(bugs, results, out):
    print("projeto   bugs  candidatos  elegiveis  analisados  nao_ranqueados  pendentes")
    for project in sorted({row["projeto"] for row in bugs}):
        rows = [row for row in bugs if row["projeto"] == project]
        count = lambda test: sum(1 for row in rows if test(row))  # noqa: E731
        print(f"{project:<9} {len(rows):>4} "
              f"{count(lambda r: r['status'] != 'excluido (inventario)'):>11} "
              f"{count(lambda r: r['elegivel'] == 'sim'):>10} "
              f"{count(lambda r: r['status'] == 'analisado'):>11} "
              f"{count(lambda r: r['status'].startswith('nao ranqueado')):>15} "
              f"{count(lambda r: r['status'] in ('pendente', 'preparado sem ranking')):>10}")

    # H2 at a glance: Ochiai, average position, full ranking versus 3 months.
    by_bug = {}
    for row in results:
        if row["formula"] == "ochiai" and row["janela"] in ("completa", "3"):
            by_bug.setdefault((row["projeto"], row["bug"]), {})[row["janela"]] = row
    better = same = 0
    for pair in by_bug.values():
        full, recent = float(pair["completa"]["posicao_media"]), float(pair["3"]["posicao_media"])
        better += recent < full
        same += recent == full
    print(f"\nOchiai, posicao media, janela de 3 meses x completa: {better} bugs sobem, "
          f"{same} ficam iguais (de {len(by_bug)} analisados)")
    print(f"tabelas em {out}")


if __name__ == "__main__":
    sys.exit(main())
