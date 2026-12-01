"""Stage 7 (Java): consolidate every bug into the two tables of the rules (§6).

Usage: python consolidate-results-java.py [--projects Csv]

Inputs (experiments/sfl/):
    inventory/<project>-inventory.csv, inventory/<project>-triage.csv   stages 1 and 2
    bugs/<project>-<bug>/prepare-summary.json (absent for Csv-1, prepared by hand)
    results/<project>-<bug>-status.json and -results.csv (run-bug-java.py)
Outputs (results/):
    java-bugs.csv      one row per inventory bug (H1); the columns of rules §6 first,
                       then Java-only columns
    java-results.csv   one row per analysed bug x window x formula (H2)

The columns and the meaning of elegivel / status / motivo are the ones of the Python
consolidation (consolidate-results.py), whose writer and report are reused here.
"""

import argparse
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("consolidate", HERE / "consolidate-results.py")
python_side = importlib.util.module_from_spec(spec)
spec.loader.exec_module(python_side)
LAB, read_csv, read_json = python_side.LAB, python_side.read_csv, python_side.read_json

BUG_COLUMNS = [
    # rules §6
    "projeto", "bug", "commit_buggy", "data_ancora", "n_testes_falhando",
    "arquivos_gabarito", "linhas_gabarito", "ultima_modificacao", "elegivel", "motivo",
    # Java only
    "status", "idade_dias", "menor_janela", "java_pom", "testes_executados",
    "testes_falhando_jaguar", "testes_aprovados_jaguar", "linhas_ranking_completo",
]


# Bugs left out after preparation, with the reason (rules §2, "Bug que o Maven nao
# reproduz"); the Java side of excluded_bugs in projects.json.
EXCLUDED_BUGS = {
    "JacksonCore": {"25": "o Maven nao reproduz o bug: o teste que o revela so falha sozinho ou "
                           "na ordem do Defects4J (buffers reaproveitados entre testes)"},
}


def bug_row(inv, tri, results_dir):
    project, bug = inv["projeto"], inv["bug"]
    row = {
        "projeto": project, "bug": int(bug), "commit_buggy": inv["commit_buggy"],
        "data_ancora": inv["data_ancora_utc"], "n_testes_falhando": inv["n_testes_falhando"],
        "arquivos_gabarito": inv["arquivos_gabarito"], "linhas_gabarito": inv["linhas_gabarito"],
    }
    if inv["status"] != "candidato":
        row.update(elegivel="nao", status="excluido (inventario)", motivo=inv["motivo"])
        return row

    row.update(ultima_modificacao=tri["ultima_modificacao"], idade_dias=tri["idade_dias"],
               menor_janela=tri["menor_janela"], elegivel=tri["elegivel"])
    if tri["elegivel"] != "sim":
        row.update(status="excluido (triagem)", motivo=tri["motivo"])
        return row
    excluded = EXCLUDED_BUGS.get(project, {}).get(bug)
    if excluded:
        row.update(status="excluido (execucao)", motivo=excluded)
        return row

    name = f"{project.lower()}-{bug}"
    summary = read_json(LAB / "bugs" / name / "prepare-summary.json")
    if summary:
        row.update(java_pom=summary["java_pom"],
                   testes_executados=summary["maven_testes_executados"])

    status = read_json(results_dir / f"{name}-status.json")
    if status is not None:
        row.update(testes_falhando_jaguar=status["testes_falhando"],
                   testes_aprovados_jaguar=status["testes_aprovados"],
                   linhas_ranking_completo=status["linhas_ranking_completo"])
        if status["status"] == "ranqueado":
            row["status"] = "analisado"
        else:
            row.update(status=status["status"],
                       motivo="o teste que falha nao executa o gabarito (C2)")
    elif summary:
        row.update(status="preparado sem ranking", motivo="falta rodar o run-bug-java.py")
    else:
        row.update(status="pendente", motivo="falta preparar o bug (prepare-bug-java.py)")
    return row


def main():
    parser = argparse.ArgumentParser(description="Consolidate the Java SFL results")
    parser.add_argument("--projects", nargs="+", default=["Csv"])
    parser.add_argument("--results-dir", type=Path, default=python_side.DEFAULT_RESULTS)
    args = parser.parse_args()
    out = args.results_dir

    bugs, results = [], []
    for project in args.projects:
        prefix = project.lower()
        triage = {row["bug"]: row for row in read_csv(LAB / "inventory" / f"{prefix}-triage.csv")}
        for inv in read_csv(LAB / "inventory" / f"{prefix}-inventory.csv"):
            row = bug_row(inv, triage.get(inv["bug"]), out)
            bugs.append(row)
            if row["status"] == "analisado":
                results += read_csv(out / f"{prefix}-{inv['bug']}-results.csv")

    python_side.write(out / "java-bugs.csv", BUG_COLUMNS, bugs)
    python_side.write(out / "java-results.csv",
                      list(results[0].keys()) if results else [], results)
    python_side.report(bugs, results, out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
