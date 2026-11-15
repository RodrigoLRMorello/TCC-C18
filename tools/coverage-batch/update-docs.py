"""Regenerate the generated blocks of docs/methodology/coverage-batch-run-pt-br.md.

    update-docs.py

The status table, the summary and the per-repository observations are rebuilt from the CSV files
of data/results/coverage/, between the markers <!-- generated:NAME:start --> and
<!-- generated:NAME:end -->. Everything outside the markers is written by hand and left untouched.
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

from batch_common import DATA, REPO_ROOT

DOC = REPO_ROOT / "docs" / "methodology" / "coverage-batch-run-pt-br.md"
STATUS_PT = {"completed": "concluído", "blocked": "bloqueado", "failed": "falhou", "pending": "pendente"}


def accepted(repo: dict) -> bool:
    """A failed run whose result was accepted as valid afterwards (Section 2.6 of the document)."""
    return repo.get("review", "") == "accepted"


def excluded(repo: dict) -> bool:
    """A repository taken out of the sample afterwards (Section 2.7 of the document)."""
    return repo.get("review", "") == "excluded"


def valid(repo: dict) -> bool:
    return (repo["status"] == "completed" or accepted(repo)) and not excluded(repo)


def status_label(repo: dict) -> str:
    if accepted(repo):
        return f"{STATUS_PT[repo['status']]} (aceito)"
    if excluded(repo):
        return f"{STATUS_PT[repo['status']]} (excluído da amostra)"
    return STATUS_PT[repo["status"]]


def read(name: str) -> list[dict]:
    path = DATA / name
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def number(value: str, digits: int = 2) -> str:
    return f"{float(value):.{digits}f}".replace(".", ",") if value != "" else "—"


def integer(value: str) -> str:
    return f"{int(float(value)):,}".replace(",", ".") if value != "" else "—"


def status_table() -> str:
    order = read("coverage-batch-order.csv")
    repositories = {row["repo_id"]: row for row in read("coverage-batch-repositories.csv")}
    windows = read("coverage-batch-windows.csv")

    def window(repo_id: str, name: str) -> dict:
        return next((w for w in windows if w["repo_id"] == repo_id and w["window"] == name), {})

    lines = [
        "| # | Repositório | Linguagem | Situação | Arquivos (full / 3m) | % linhas (full) | % linhas (3m) | Testes | Tempo (min) | Parada |",
        "|---:|---|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for item in order:
        repo = repositories.get(item["repo_id"])
        if repo is None:
            lines.append(f"| {item['position']} | {item['repo_id']} | {item['language']} | pendente | — | — | — | — | — | |")
            continue
        full, three = window(item["repo_id"], "full"), window(item["repo_id"], "3")
        stop = f"{repo['stop_stage']}: {repo['stop_reason'][:70]}" if repo["stop_stage"] else ""
        files = f"{full.get('files', '—')} / {three.get('files', '—')}"
        minutes = f"{float(repo['total_seconds']) / 60:.1f}".replace(".", ",") if repo["total_seconds"] else "—"
        lines.append(
            f"| {item['position']} | {item['repo_id']} | {item['language']} | {status_label(repo)} | {files} | "
            f"{number(full.get('line_coverage_pct', ''))} | {number(three.get('line_coverage_pct', ''))} | "
            f"{integer(repo['tests_total'])} | {minutes} | {stop.replace('|', '/')} |"
        )
    return "\n".join(lines)


def summary_block() -> str:
    order = read("coverage-batch-order.csv")
    repositories = read("coverage-batch-repositories.csv")
    counts = {key: sum(1 for r in repositories if r["status"] == key) for key in STATUS_PT}
    done = len(repositories)
    usable = [r for r in repositories if valid(r)]
    n_accepted = sum(1 for r in repositories if accepted(r))
    failed = f"{counts['failed']} com falha"
    if n_accepted and n_accepted == counts["failed"]:
        failed += ", todos aceitos como válidos"
    elif n_accepted:
        failed += f", {n_accepted} deles aceitos como válidos"
    text = [
        f"- Repositórios processados: **{done} de {len(order)}** "
        f"({counts['completed']} concluídos, {counts['blocked']} bloqueados, {failed}).",
    ]
    out = [r for r in repositories if excluded(r)]
    if out:
        names = ", ".join(r["slug"] for r in out)
        text.append(f"- Excluídos da amostra: **{len(out)}** ({names}; ver Seção 2.7). "
                    f"A amostra fica com **{len(order) - len(out)}** repositórios.")
    if n_accepted:
        text.append(f"- Resultados válidos: **{len(usable)}** ({counts['completed']} concluídos e {n_accepted} aceitos).")
    if usable:
        windows = read("coverage-batch-windows.csv")
        deltas = []
        for repo in usable:
            full = next((w for w in windows if w["repo_id"] == repo["repo_id"] and w["window"] == "full"), None)
            three = next((w for w in windows if w["repo_id"] == repo["repo_id"] and w["window"] == "3"), None)
            if full and three and full["line_coverage_pct"] and three["line_coverage_pct"]:
                deltas.append(float(three["line_coverage_pct"]) - float(full["line_coverage_pct"]))
        if deltas:
            deltas.sort()
            middle = deltas[len(deltas) // 2]
            text.append(
                f"- Diferença de cobertura de linhas entre a janela de 3 meses e a `full` (pontos percentuais), "
                f"nos {len(deltas)} resultados válidos: mínimo {number(str(deltas[0]))}, mediana {number(str(middle))}, "
                f"máximo {number(str(deltas[-1]))}."
            )
    return "\n".join(text)


def notes_block() -> str:
    repositories = read("coverage-batch-repositories.csv")
    order = {r["repo_id"]: int(r["position"]) for r in read("coverage-batch-order.csv")}
    lines = []
    for repo in sorted(repositories, key=lambda r: order.get(r["repo_id"], 999)):
        parts = []
        if repo["notes"]:
            parts.append(repo["notes"])
        if repo["stop_stage"]:
            parts.append(f"**Parada em `{repo['stop_stage']}`:** {repo['stop_reason']}")
        if accepted(repo):
            parts.append("**Resultado aceito como válido** apesar da verificação cruzada (ver Seção 2.6).")
        if excluded(repo):
            parts.append("**Excluído da amostra** (ver Seção 2.7).")
        if repo["tests_deselected"] not in ("", "0"):
            parts.append(f"{repo['tests_deselected']} teste(s) ou classe(s) excluídos por falharem no ambiente isolado "
                         f"(ver `coverage-batch-deselected-tests.csv`).")
        if repo["adjust_rounds"] not in ("", "0"):
            parts.append(f"Rodadas de ajuste do ambiente: {repo['adjust_rounds']}.")
        lines.append(f"### {order.get(repo['repo_id'], '?')}. {repo['repo_id']}\n\n" + (" ".join(parts) or "Sem observações."))
    return "\n\n".join(lines)


def replace_block(text: str, name: str, content: str) -> str:
    pattern = re.compile(
        rf"(<!-- generated:{name}:start -->\n).*?(<!-- generated:{name}:end -->)", re.S
    )
    if not pattern.search(text):
        raise SystemExit(f"marker {name} not found in {DOC}")
    return pattern.sub(lambda m: m.group(1) + content + "\n" + m.group(2), text)


def main() -> int:
    text = DOC.read_text(encoding="utf-8")
    text = replace_block(text, "summary", summary_block())
    text = replace_block(text, "status", status_table())
    text = replace_block(text, "notes", notes_block())
    DOC.write_text(text, encoding="utf-8")
    print(f"updated {DOC}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
