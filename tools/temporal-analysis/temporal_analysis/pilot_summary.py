"""The fixed summary of the pilot, in the order of Section 8 of the plan.

The summary is the document a person reads, so it is written in Portuguese, like the rest of the
methodology. The datasets keep their English identifiers.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from temporal_analysis.artifacts import ArtifactsRoot
from temporal_analysis.csv_contracts import VALIDATION_RESULTS
from temporal_analysis.csv_documents import divide, format_decimal, format_timestamp
from temporal_analysis.document_rules import WINDOWS
from temporal_analysis.pilot_report import SUMMARY_FILE, Diagnostic, validation_rows

TITLE = "Resumo do piloto de análise temporal"
STAGE_NAMES = {
    None: "nenhuma: a raiz não tem manifesto",
    "preliminary": "preliminar",
    "qualified": "qualificada",
    "locked": "bloqueada",
}
# Section 7.4 of the proposal: the report always says which action is allowed next.
NEXT_ACTION = {
    None: "colocar o manifesto preliminar na raiz e executar `preflight`",
    "preliminary": "executar `preflight`",
    "qualified": "executar `prepare`",
    "locked": "executar `run` para as condições pendentes",
}
TRACK_NAMES = {"coverage": "cobertura", "mutation": "mutação", "sfl": "SFL"}


def summary_markdown(diagnostic: Diagnostic) -> str:
    """The six sections of Section 8, in order."""
    parts = [
        f"# {TITLE}\n",
        f"Gerado em {format_timestamp(diagnostic.checked_at)} a partir de "
        f"{_source(diagnostic)}.\n",
        _decision_section(diagnostic),
        _matrix_section(diagnostic),
        _conditions_section(diagnostic),
        _results_section(diagnostic),
        _validation_section(diagnostic),
        _limits_section(diagnostic),
    ]
    return "\n".join(parts)


def write_report(root: ArtifactsRoot, diagnostic: Diagnostic) -> list[Path]:
    """Write the two projections of the report: the dataset and the summary."""
    return [
        root.write_dataset(VALIDATION_RESULTS, validation_rows(diagnostic)),
        root.write_text(SUMMARY_FILE, summary_markdown(diagnostic)),
    ]


def _source(diagnostic: Diagnostic) -> str:
    if diagnostic.manifest_name is None:
        return "uma raiz sem manifesto"
    return f"`{diagnostic.manifest_name}`"


def _decision_section(diagnostic: Diagnostic) -> str:
    confirmation = "sim" if diagnostic.human_confirmation else "pendente"
    if diagnostic.reason == "human-confirmation-rejected":
        confirmation = "recusada"
    rows = [
        ("Decisão", f"`{diagnostic.decision}`"),
        ("Prontidão técnica", "sim" if diagnostic.technical_readiness else "não"),
        ("Confirmação humana", confirmation),
        ("Etapa alcançada", STAGE_NAMES[diagnostic.stage]),
        ("Motivo", f"`{diagnostic.reason}`"),
        ("Próxima ação permitida", _next_action(diagnostic)),
    ]
    return "## 1. Decisão\n\n" + _table(("Campo", "Valor"), rows)


def _next_action(diagnostic: Diagnostic) -> str:
    if diagnostic.decision == "go":
        return "nenhuma: o piloto está validado"
    # The decision rules of the pilot scope describe the report itself, not its evidence.
    if any(rule.status == "invalid" and rule.scope != "pilot" for rule in diagnostic.rules):
        return "corrigir a evidência inválida; o piloto não avança com regra inválida"
    if diagnostic.reason == "human-confirmation-rejected":
        return "a confirmação foi recusada; rever o protocolo com o grupo"
    if diagnostic.technical_readiness:
        return "registrar a decisão humana em `decisions.json`"
    return NEXT_ACTION[diagnostic.stage]


def _matrix_section(diagnostic: Diagnostic) -> str:
    rows = [
        (
            track.language,
            TRACK_NAMES[track.track],
            f"`{track.unit_id}`" if track.unit_id else "não selecionada",
            f"`{track.tool}`" if track.tool else "—",
            f"{track.valid_conditions}/{len(WINDOWS)}",
            f"`{track.status}`",
            track.reason,
        )
        for track in diagnostic.tracks
    ]
    header = ("Linguagem", "Trilha", "Unidade", "Ferramenta", "Condições válidas", "Status",
              "Motivo")
    return "## 2. Matriz das seis combinações\n\n" + _table(header, rows)


def _conditions_section(diagnostic: Diagnostic) -> str:
    title = "## 3. Condições\n\n"
    if not diagnostic.conditions:
        return title + (
            "As 30 condições ainda não foram materializadas: não há manifesto bloqueado.\n"
        )
    rows = [
        (
            f"`{state.condition_id}`",
            state.window,
            str(state.attempt_number) if state.attempt_number else "—",
            f"`{state.status}`",
            state.reason,
            format_decimal(state.duration_seconds) if state.duration_seconds is not None else "—",
            _link(state.evidence_path),
        )
        for state in diagnostic.conditions
    ]
    header = ("Condição", "Janela", "Tentativa", "Status", "Motivo", "Duração (s)", "Evidência")
    return title + _table(header, rows)


def _results_section(diagnostic: Diagnostic) -> str:
    parts = ["## 4. Resultados por janela\n"]
    parts.append("### Cobertura\n\n" + _coverage_tables(diagnostic))
    for track, dataset in (("Mutação", "mutation-results.csv"), ("SFL", "sfl-results.csv")):
        parts.append(
            f"### {track}\n\n"
            f"`N/A` — `{dataset}` não foi produzido; a trilha ainda não executou.\n"
        )
    return "\n".join(parts)


def _coverage_tables(diagnostic: Diagnostic) -> str:
    rows = diagnostic.datasets.get("coverage-results.csv")
    if not rows:
        return "`N/A` — `coverage-results.csv` não foi produzido; a trilha ainda não executou.\n"
    totals: dict[tuple[str, str], list[int]] = {}
    for row in rows:
        if row["validation_status"] != "valid":
            continue
        counters = totals.setdefault((row["unit_id"], row["window"]), [0, 0, 0])
        counters[0] += row["eligible_lines"]
        counters[1] += row["covered_lines"]
        counters[2] += 1
    if not totals:
        return "`N/A` — nenhuma linha válida de cobertura foi preservada.\n"
    table = []
    for (unit_id, window), (eligible, covered, files) in sorted(totals.items()):
        percentage = "`N/A`" if eligible == 0 else format_decimal(divide(covered, eligible))
        table.append((f"`{unit_id}`", window, str(files), str(eligible), str(covered), percentage))
    header = ("Unidade", "Janela", "Arquivos", "Linhas executáveis", "Linhas cobertas",
              "Cobertura")
    return _table(header, table)


def _validation_section(diagnostic: Diagnostic) -> str:
    valid = [rule for rule in diagnostic.rules if rule.status == "valid"]
    broken = [rule for rule in diagnostic.rules if rule.status != "valid"]
    parts = [
        "## 5. Validações e falhas\n",
        f"{len(valid)} de {len(diagnostic.rules)} regras válidas.\n",
    ]
    if not broken:
        parts.append("Nenhuma regra inválida ou bloqueada.\n")
        return "\n".join(parts)
    rows = [
        (
            f"`{rule.rule}`",
            rule.scope,
            f"`{_object_of(rule)}`",
            rule.expected_value or "—",
            rule.observed_value or "—",
            f"`{rule.status}`",
            _link(rule.evidence_path),
        )
        for rule in broken
    ]
    header = ("Regra", "Escopo", "Objeto", "Esperado", "Observado", "Status", "Evidência")
    parts.append(_table(header, rows))
    return "\n".join(parts)


def _object_of(rule: Any) -> str:
    """What the rule looked at: a condition, a combination of the matrix or an artifact."""
    if rule.condition_id is not None:
        return rule.condition_id
    if rule.language is not None and rule.track is not None:
        return f"{rule.language} {rule.track}"
    return rule.artifact


def _limits_section(diagnostic: Diagnostic) -> str:
    lines = [
        "## 6. Qualificação e limites\n",
        f"- Etapa alcançada: {STAGE_NAMES[diagnostic.stage]}.",
        f"- Conjuntos de dados presentes na raiz: {_datasets(diagnostic)}.",
        "- A cobertura é medida por linha executável do arquivo-fonte, contada uma única vez;"
        " as semânticas de cada linguagem não são comparadas entre si.",
        "- O piloto usa uma família por linguagem e um defeito de benchmark por família, então"
        " seus valores não são estimativas populacionais.",
        "- Ausência de dado não é contagem zero nem aprovação: regras sem entrada ficam"
        " `blocked` e mantêm o `no-go`.",
    ]
    return "\n".join(lines) + "\n"


def _datasets(diagnostic: Diagnostic) -> str:
    present = sorted(name for name, rows in diagnostic.datasets.items() if rows is not None)
    return ", ".join(f"`{name}`" for name in present) if present else "nenhum"


def _link(path: str | None) -> str:
    if path is None:
        return "—"
    return f"[{path}]({path})"


def _table(header: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    lines = [
        "| " + " | ".join(header) + " |",
        "|" + "|".join("---" for _ in header) + "|",
    ]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines) + "\n"
