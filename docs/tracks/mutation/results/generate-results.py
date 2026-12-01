"""Rebuild the November 29 mutation results tables and figures."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import tarfile
from collections import Counter
from dataclasses import dataclass
from math import ceil, isclose
from pathlib import Path
from statistics import StatisticsError, correlation, median

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import TwoSlopeNorm
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator, PercentFormatter


OUTPUT = Path(__file__).resolve().parent
ROOT = OUTPUT.parents[3]
PACKAGES = ROOT / "data/experiments/mutation"
SELECTION = ROOT / "tools/mutation-analysis/projects/campaign-2026-10-31/anchor-selection-analysis.json"
WINDOWS = ("full", "3", "6", "9", "12")
LANGUAGES = {"java": "Java · PIT", "python": "Python · Cosmic Ray"}
WINDOW_STYLES = (
    ("#17617e", "o"), ("#a24d1b", "s"), ("#416a32", "^"), ("#78518f", "D"),
)
SCORED_STATUSES = ("killed", "survived", "uncovered")
PROJECTS = {
    "celery", "commons-codec", "commons-configuration", "commons-csv", "commons-math",
    "commons-text", "fastapi", "httpx", "jackson-core", "jackson-dataformat-xml",
    "jsoup", "pydantic", "spring-batch", "spring-session", "tornado", "werkzeug",
}


@dataclass(frozen=True)
class Window:
    name: str
    canonical: str
    seconds: float
    files: int
    counts: dict[str, int]
    score: float
    time_saved: float
    files_reduced: float
    mutants_reduced: float
    score_delta: float
    killed_retained: float
    survived_retained: float
    status_changes: int

    @property
    def retention(self) -> float:
        return min(self.killed_retained, self.survived_retained)


@dataclass(frozen=True)
class Project:
    name: str
    language: str
    path: str
    windows: dict[str, Window]


def read_projects() -> list[Project]:
    anchors = {
        entry["project_id"]: entry["anchor_sha"]
        for entry in json.loads(SELECTION.read_text(encoding="utf-8"))["repositories"]
    }
    with (PACKAGES / "catalog.csv").open(encoding="utf-8", newline="") as source:
        catalog = list(csv.DictReader(source))
    projects = []
    for entry in catalog:
        name = entry["project_id"]
        if name not in PROJECTS or entry["anchor_sha"] != anchors.get(name):
            continue
        folder = PACKAGES / entry["package_path"]
        manifest = json.loads(folder.joinpath("manifest.json").read_bytes())
        hashes = {item["path"]: item["sha256"] for item in manifest["files"]}
        for filename, expected in (
            ("manifest.json", entry["manifest_sha256"]),
            *((item, hashes[item]) for item in ("summary.json", "metrics.csv", "decision.json")),
        ):
            if hashlib.sha256(folder.joinpath(filename).read_bytes()).hexdigest() != expected:
                raise ValueError(f"{folder / filename}: digest mismatch")
        summary = json.loads(folder.joinpath("summary.json").read_bytes())
        decision = json.loads(folder.joinpath("decision.json").read_bytes())
        if (
            decision["scientific_acceptance"] != "accepted"
            or summary["acceptance"]["state"] != "accepted"
            or summary["anchor_sha"] != anchors[name]
            or summary["language"] != entry["language"]
            or summary["project_id"] != name
        ):
            raise ValueError(f"{folder}: acceptance or project identity mismatch")
        with (folder / "metrics.csv").open(encoding="utf-8", newline="") as source:
            metrics = {row["window"]: row for row in csv.DictReader(source)}
        raw_windows = {row["window"]: row for row in summary["windows"]}
        full = raw_windows["full"]
        windows = {}
        for label in WINDOWS:
            raw = raw_windows[label]
            counts = raw["counts"]
            canonical = raw["canonical_window"]
            row = metrics[canonical]
            comparison = raw["comparison_with_full"]
            time_saved = 1 - raw["duration_seconds"] / full["duration_seconds"]
            scored = counts["killed"] + counts["survived"] + counts["uncovered"]
            if (
                raw["state"] != "complete"
                or raw["repetition_count"] != 1
                or counts["generated"] != scored + counts["timeout"] + counts["error"] + counts["invalid"]
                or not isclose(raw["raw_score"], counts["killed"] / scored)
                or not isclose(raw["duration_seconds"], float(row["duration_seconds"]))
                or not isclose(raw["raw_score"], float(row["raw_score"]))
                or any(count != int(row[key]) for key, count in counts.items())
                or (label != "full" and (
                    not comparison["comparable"]
                    or not isclose(time_saved, comparison["time_saved_fraction"], abs_tol=1e-12)
                ))
            ):
                raise ValueError(f"{folder}: inconsistent window {label}")
            groups = comparison["full_mutants_in_scope"] if comparison else {}
            windows[label] = Window(
                label, canonical, raw["duration_seconds"], raw["selected_file_count"],
                counts, raw["raw_score"], time_saved,
                1 - raw["selected_file_count"] / full["selected_file_count"],
                1 - counts["generated"] / full["counts"]["generated"],
                raw["raw_score"] - full["raw_score"],
                groups["killed"]["retained_fraction"] if groups else 1.0,
                groups["survived"]["retained_fraction"] if groups else 1.0,
                comparison["status_change_count"] if comparison else 0,
            )
        projects.append(Project(name, entry["language"], entry["package_path"], windows))
    if len(projects) != len(PROJECTS) or {project.name for project in projects} != PROJECTS:
        raise ValueError("The snapshot requires one matching collection per project")
    return sorted(projects, key=lambda project: (project.language, project.name))


def percent(value: float, digits: int = 1) -> str:
    return f"{100 * value:.{digits}f}".replace(".", ",") + "%"


def spearman(left: list[float], right: list[float]) -> str:
    def ranks(values: list[float]) -> list[float]:
        ordered = sorted(values)
        average_ranks = {
            value: ordered.index(value) + (ordered.count(value) + 1) / 2
            for value in set(values)
        }
        return [average_ranks[value] for value in values]

    try:
        result = correlation(ranks(left), ranks(right))
    except StatisticsError:
        return "—"
    return f"{result:.2f}".replace(".", ",")


def md_row(*values: object) -> str:
    return "| " + " | ".join(map(str, values)) + " |"


def write_tables(projects: list[Project]) -> None:
    lines = [
        "# Tabelas da análise de mutação", "",
        "[Relatório e interpretação](../results-pt-br.md) · "
        "[Script de geração](generate-results.py)", "",
        "Dados dos pacotes locais em 29/11/2026. Valores arredondados apenas para exibição.",
    ]
    for language, label in LANGUAGES.items():
        group = [project for project in projects if project.language == language]
        samples = [(label, group)]
        if language == "python":
            samples.append(("Python · sem HTTPX", [p for p in group if p.name != "httpx"]))
        for title, sample in samples:
            lines.extend([
                "", f"## {title}", "",
                "As colunas percentuais, exceto a fração de projetos mais rápidos e "
                "a faixa de economia, apresentam medianas por projeto.", "",
                f"**Tabela — Síntese dos resultados por janela em {title}**", "",
                "| Meses | Mais rápidos | Economia | Faixa de economia | Menos arquivos | "
                "Menos mutantes | Ret. mortos | Ret. sobreviventes | Δ escore (p.p.) |",
                md_row(*(["---:"] * 9)),
            ])
            for label_window in WINDOWS[1:]:
                rows = [project.windows[label_window] for project in sample]
                times = [row.time_saved for row in rows]
                lines.append(md_row(
                    label_window, f"{sum(value > 0 for value in times)}/{len(rows)}",
                    percent(median(times)), f"{percent(min(times))} a {percent(max(times))}",
                    *(percent(median(getattr(row, field) for row in rows)) for field in (
                        "files_reduced", "mutants_reduced", "killed_retained", "survived_retained",
                    )),
                    f"{100 * median(row.score_delta for row in rows):+.2f}".replace(".", ","),
                ))
            lines.extend([
                "", "Correlações de Spearman (ρ) calculadas entre projetos, separadamente "
                "para cada janela. Cada linha usa um ponto por projeto. "
                "Δ escore é a diferença com sinal em relação à integral.", "",
                f"**Tabela — Correlações entre métricas por janela em {title}**", "",
                "| Meses | Arquivos × mutantes | Mutantes × tempo | Arquivos × tempo | "
                "Mutantes × Δ escore |",
                md_row(*(["---:"] * 5)),
            ])
            for label_window in WINDOWS[1:]:
                rows = [project.windows[label_window] for project in sample]
                lines.append(md_row(label_window, *(spearman(
                    [getattr(row, left) for row in rows], [getattr(row, right) for row in rows],
                ) for left, right in (
                    ("files_reduced", "mutants_reduced"), ("mutants_reduced", "time_saved"),
                    ("files_reduced", "time_saved"), ("mutants_reduced", "score_delta"),
                ))))
            lines.extend([
                "", "Projetos com alguma janela que atende simultaneamente ao limiar de "
                "retenção dos mortos e dos sobreviventes e à economia indicada.", "",
                f"**Tabela — Projetos por limite de retenção e economia em {title}**", "",
                "| Retenção mínima | Economia > 0% | Economia ≥ 5% | Economia ≥ 10% |",
                md_row(*(["---:"] * 4)),
            ])
            for threshold in (0.80, 0.90, 0.95, 0.99):
                best = [
                    max((w.time_saved for w in p.windows.values() if w.retention >= threshold))
                    for p in sample
                ]
                lines.append(md_row(
                    percent(threshold, 0), sum(t > 0 for t in best),
                    sum(t >= 0.05 for t in best), sum(t >= 0.10 for t in best),
                ))
        lines.extend([
            "", f"## Projetos · {LANGUAGES[language]}", "",
            "**Ref.** indica a execução usada quando duas janelas selecionam os mesmos arquivos. "
            "**Mud.** conta identidades classificadas como mortas ou sobreviventes na integral "
            "cujo status canônico ou nativo mudou. **—** indica comparação inaplicável à integral.", "",
        ])
        for project in group:
            lines.extend([
                f"### {project.name}", "",
                f"[Resumo do pacote](../../../../data/experiments/mutation/{project.path}/summary.json)",
                "",
                f"**Tabela — Duração e resultados de mutação por janela em {project.name}**", "",
                "| Janela | Ref. | Min | Economia | Arq. | Gerados | Mortos | Sobrev. | "
                "Sem cob. | Timeout | Erro | Inválido | Escore | Ret. mortos | Ret. sobrev. | Mud. |",
                md_row(*(["---:"] * 16)),
            ])
            for w in project.windows.values():
                is_full = w.name == "full"
                lines.append(md_row(
                    w.name, w.canonical if w.name != w.canonical else "—",
                    f"{w.seconds / 60:.2f}".replace(".", ","),
                    "—" if is_full else percent(w.time_saved, 2), w.files,
                    *(w.counts[key] for key in (
                        "generated", "killed", "survived", "uncovered", "timeout", "error", "invalid",
                    )),
                    percent(w.score, 2), "—" if is_full else percent(w.killed_retained, 2),
                    "—" if is_full else percent(w.survived_retained, 2),
                    "—" if is_full else w.status_changes,
                ))
            lines.append("")
    OUTPUT.joinpath("tables-pt-br.md").write_text("\n".join(lines), encoding="utf-8")


def write_figures(projects: list[Project]) -> None:
    for language, label in LANGUAGES.items():
        group = [project for project in projects if project.language == language]
        figure = Figure(figsize=(10, 2.6 + 0.38 * len(group)), layout="constrained")
        FigureCanvasAgg(figure)
        axes = figure.subplots(1, 2, sharey=True)
        for axis, key, title, cmap, limits in (
            (axes[0], "time_saved", "Economia de tempo", "RdBu",
             {"norm": TwoSlopeNorm(vmin=-0.10, vcenter=0, vmax=1)}),
            (axes[1], "retention", "Menor retenção entre mortos e sobreviventes", "Blues",
             {"vmin": 0, "vmax": 1}),
        ):
            values = [[getattr(project.windows[w], key) for w in WINDOWS[1:]] for project in group]
            image = axis.imshow(values, cmap=cmap, aspect="auto", **limits)
            axis.set_title(title, fontsize=10, pad=10)
            axis.set_xticks(range(4), WINDOWS[1:])
            axis.set_yticks(range(len(group)), [project.name for project in group])
            axis.set_xlabel("Janela (meses)")
            axis.tick_params(length=0)
            for i, row in enumerate(values):
                for j, value in enumerate(row):
                    rgb = image.cmap(image.norm(value))[:3]
                    luminance = sum(v * weight for v, weight in zip(rgb, (0.21, 0.72, 0.07)))
                    shared = group[i].windows[WINDOWS[j + 1]].canonical != WINDOWS[j + 1]
                    axis.text(j, i, percent(value) + ("*" if shared else ""),
                              ha="center", va="center",
                              color="white" if luminance < 0.50 else "#172033", fontsize=8)
        figure.suptitle(f"{label} · Economia de tempo e retenção de mutantes",
                        fontsize=15, fontweight="bold")
        figure.supxlabel(
            "Tempo: azul indica economia, vermelho indica aumento.  * Medição compartilhada.",
            fontsize=9,
        )
        figure.savefig(OUTPUT / f"{language}-windows.png", dpi=180)

    figure = Figure(figsize=(10, 5.3), layout="constrained")
    FigureCanvasAgg(figure)
    axes = figure.subplots(1, 2, sharex=True, sharey=True)
    for axis, (language, label) in zip(axes, LANGUAGES.items()):
        group = [project for project in projects if project.language == language]
        for project in group:
            rows = [w for w in project.windows.values() if w.name == w.canonical and w.name != "full"]
            axis.scatter([w.mutants_reduced for w in rows], [w.time_saved for w in rows],
                         color="#17617e", alpha=0.58, s=32)
            w = project.windows["3"]
            if project.name in {"commons-configuration", "spring-session", "httpx", "fastapi"}:
                axis.annotate(project.name, (w.mutants_reduced, w.time_saved),
                              xytext=(-5, 6), textcoords="offset points", ha="right", fontsize=8)
        axis.axhline(0, color="#6a7079", linewidth=0.8)
        axis.set(xlabel="Redução de mutantes em relação à integral", title=label,
                 xlim=(-0.04, 1.04), ylim=(-0.14, 1.1))
        axis.xaxis.set_major_formatter(PercentFormatter(1))
        axis.yaxis.set_major_formatter(PercentFormatter(1))
        axis.grid(alpha=0.24)
        axis.set_axisbelow(True)
    axes[0].set_ylabel("Economia de tempo em relação à integral")
    figure.suptitle("Redução de mutantes e economia de tempo", fontsize=15, fontweight="bold")
    figure.supxlabel("Um ponto por execução distinta de janela. Rótulos indicam exemplos de 3 meses.",
                      fontsize=9)
    figure.savefig(OUTPUT / "mutants-and-time.png", dpi=180)


def write_median_figures(projects: list[Project]) -> None:
    panels = (
        ("time_saved", "Economia de tempo"),
        ("files_reduced", "Redução de arquivos"),
        ("mutants_reduced", "Redução de mutantes"),
        ("killed_retained", "Retenção dos mortos"),
        ("survived_retained", "Retenção dos sobreviventes"),
        ("score_delta", "Variação do escore (p.p.)"),
    )
    for language, label in LANGUAGES.items():
        sample = [project for project in projects if project.language == language]
        figure = Figure(figsize=(12, 6.5), layout="constrained")
        FigureCanvasAgg(figure)
        axes = figure.subplots(2, 3, sharey=True)
        for axis, (attribute, title) in zip(axes.flat, panels):
            is_score = attribute == "score_delta"
            scale = 100 if is_score else 1
            for index, window in enumerate(WINDOWS[1:]):
                points = sorted(
                    (scale * getattr(project.windows[window], attribute), project.name)
                    for project in sample
                )
                values = [value for value, _ in points]
                axis.hlines(index, min(values), max(values), color="#c4cdd5", linewidth=1)
                # The vertical offset keeps close values visible within the same window row.
                for position, (value, name) in enumerate(points):
                    offset = -0.16 + 0.32 * position / (len(points) - 1)
                    color = "#ac541c" if name == "httpx" else "#247b95"
                    axis.scatter(value, index + offset, color=color, s=20, zorder=3)
                axis.scatter(median(values), index + 0.29, marker="D",
                             color="#172033", s=30, zorder=4)
                if language == "python":
                    without_httpx = [value for value, name in points if name != "httpx"]
                    axis.scatter(median(without_httpx), index + 0.44, marker="D",
                                 facecolors="white", edgecolors="#172033", s=30, zorder=4)
            if attribute in {"time_saved", "score_delta"}:
                axis.axvline(0, color="#6a7079", linewidth=0.8, linestyle="--")
            if not is_score:
                axis.xaxis.set_major_formatter(PercentFormatter(1))
            axis.set_title(title, fontsize=11, fontweight="bold")
            axis.set_yticks(range(4), [f"{window} meses" for window in WINDOWS[1:]])
            axis.set_ylim(3.65, -0.35)
            axis.grid(axis="x", color="#e4e9ee", linewidth=0.7)
            axis.tick_params(axis="both", length=0, labelsize=9)
            axis.margins(x=0.09)
            for spine in axis.spines.values():
                spine.set_visible(False)

        handles = [
            Line2D([], [], linestyle="none", marker="o", color="#247b95", label="Projeto"),
            Line2D([], [], linestyle="none", marker="D", color="#172033", label="Mediana"),
        ]
        if language == "python":
            handles.extend([
                Line2D([], [], linestyle="none", marker="o", color="#ac541c", label="HTTPX"),
                Line2D([], [], linestyle="none", marker="D", color="#172033",
                       markerfacecolor="white", label="Mediana sem HTTPX"),
            ])
        figure.suptitle(f"{label} · Valores por projeto e medianas",
                        fontsize=15, fontweight="bold")
        figure.legend(handles=handles, loc="outside lower center", ncols=len(handles), frameon=False)
        figure.savefig(OUTPUT / f"{language}-medians.png", dpi=180)


def write_retention_figure(projects: list[Project]) -> None:
    figure = Figure(figsize=(11, 8), layout="constrained")
    FigureCanvasAgg(figure)
    axes = figure.subplots(2, 2, sharex=True, sharey=True)
    for row, (language, title) in zip(axes, LANGUAGES.items()):
        group = [p for p in projects if p.language == language]
        for axis, field, group_title in zip(
            row, ("killed_retained", "survived_retained"), ("Mortos", "Sobreviventes"),
        ):
            for window, (color, marker) in zip(WINDOWS[1:], WINDOW_STYLES):
                data = [p.windows[window] for p in group if p.windows[window].canonical == window]
                axis.scatter([w.time_saved for w in data], [getattr(w, field) for w in data],
                             color=color, marker=marker, s=37, alpha=0.75,
                             edgecolors="white", linewidths=0.35, zorder=3)
            axis.axvline(0, color="#68747c", linewidth=0.8, linestyle="--")
            axis.axhline(0.95, color="#68747c", linewidth=0.8, linestyle=":")
            axis.set(title=f"{title} · {group_title}", xlim=(-0.13, 1.04), ylim=(-0.04, 1.05))
            axis.xaxis.set_major_formatter(PercentFormatter(1))
            axis.yaxis.set_major_formatter(PercentFormatter(1))
            axis.grid(alpha=0.22)
            axis.set_axisbelow(True)
    for axis in axes[-1]:
        axis.set_xlabel("Economia de tempo em relação à integral", fontsize=10)
    figure.supylabel("Retenção em relação à integral", fontsize=11)
    figure.suptitle("Economia de tempo e retenção de mutantes por janela",
                    fontsize=15, fontweight="bold")
    handles = [
        Line2D([], [], linestyle="none", color=color, marker=marker, label=f"{window} meses")
        for window, (color, marker) in zip(WINDOWS[1:], WINDOW_STYLES)
    ]
    handles.append(Line2D([], [], color="#68747c", linestyle=":", label="Retenção de 95%"))
    figure.legend(handles=handles, loc="outside lower center", ncols=len(handles), frameon=False)
    figure.savefig(OUTPUT / "time-and-retention.png", dpi=180)


def write_score_figure(projects: list[Project]) -> None:
    figure = Figure(figsize=(11, 7), layout="constrained")
    FigureCanvasAgg(figure)
    axes = figure.subplots(2, 2, sharey=True)
    for (score_axis, excluded_axis), (language, title) in zip(axes, LANGUAGES.items()):
        group = [p for p in projects if p.language == language]
        for index, label in enumerate(WINDOWS):
            windows = [p.windows[label] for p in group]
            for axis, values in (
                (score_axis, [100 * w.score_delta for w in windows] if label != "full" else []),
                (excluded_axis, [sum(w.counts[s] for s in ("timeout", "error", "invalid"))
                                 / w.counts["generated"] for w in windows]),
            ):
                if not values:
                    continue
                axis.hlines(index, min(values), max(values), color="#c4cdd5", linewidth=1)
                offsets = [index + (i % 3 - 1) * 0.10 for i in range(len(values))]
                axis.scatter(values, offsets, color="#247b95", s=27, alpha=0.75, zorder=3)
                axis.scatter(median(values), index + 0.26, color="#172033",
                             marker="D", s=27, zorder=4)
        score_axis.axvline(0, color="#68747c", linewidth=0.8, linestyle="--")
        score_axis.set_title(f"{title} · Variação do escore (p.p.)")
        excluded_axis.set_title(f"{title} · Mutantes excluídos do escore")
        excluded_axis.xaxis.set_major_formatter(PercentFormatter(1))
        for axis in (score_axis, excluded_axis):
            axis.set_yticks(range(5), ["Integral", "3 meses", "6 meses", "9 meses", "12 meses"])
            axis.set_ylim(4.55, -0.45)
            axis.grid(axis="x", alpha=0.25)
            axis.set_axisbelow(True)
            axis.margins(x=0.10)
    figure.suptitle("Escore de mutação e resultados excluídos por janela",
                    fontsize=15, fontweight="bold")
    handles = [
        Line2D([], [], linestyle="none", marker="o", color="#247b95", label="Projeto"),
        Line2D([], [], linestyle="none", marker="D", color="#172033", label="Mediana"),
    ]
    figure.legend(handles=handles, loc="outside lower center", ncols=2, frameon=False)
    figure.savefig(OUTPUT / "score-by-window.png", dpi=180)


def write_score_examples(projects: list[Project]) -> None:
    months = WINDOWS[1:]
    rows = []
    for language in LANGUAGES:
        group = [p for p in projects if p.language == language]
        row_size = ceil(len(group) / ceil(len(group) / 6))
        rows.extend(group[i:i + row_size] for i in range(0, len(group), row_size))
    figure = Figure(figsize=(15, 2.65 * len(rows)), layout="constrained")
    FigureCanvasAgg(figure)
    for row, subfigure in zip(rows, figure.subfigures(len(rows), 1, squeeze=False).flat):
        axes = subfigure.subplots(1, len(row), squeeze=False)[0]
        for axis, project in zip(axes, row):
            deltas = [100 * project.windows[w].score_delta for w in months]
            axis.axhline(0, color="#79838d", linewidth=0.8, linestyle="--")
            axis.plot(months, deltas, color="#17617e", linewidth=1.4)
            for month, delta in zip(months, deltas):
                shared = project.windows[month].canonical != month
                axis.plot(month, delta, marker="o", markersize=5, color="#17617e",
                          markerfacecolor="white" if shared else "#17617e")
            axis.set_title(project.name, fontsize=10, fontweight="bold")
            axis.yaxis.set_major_locator(MaxNLocator(nbins=4))
            axis.grid(axis="y", alpha=0.22)
        axes[0].set_ylabel(f"{row[0].language.title()} (p.p.)")
    figure.suptitle("Variação do escore de mutação por projeto e janela",
                    fontsize=15, fontweight="bold")
    figure.supxlabel("Janela (meses) · Círculo vazado indica medição compartilhada", fontsize=10)
    figure.savefig(OUTPUT / "score-lines.png", dpi=180)

    figure = Figure(figsize=(11, 6), layout="constrained")
    FigureCanvasAgg(figure)
    axes = figure.subplots(1, 2)
    for axis, (language, title) in zip(axes, LANGUAGES.items()):
        group = [p for p in projects if p.language == language]
        values = [[100 * p.windows[w].score_delta for w in months] for p in group]
        limit = max(abs(value) for row in values for value in row)
        image = axis.imshow(values, cmap="RdBu", vmin=-limit, vmax=limit, aspect="auto")
        axis.set_title(title, fontsize=12, fontweight="bold")
        axis.set_xticks(range(len(months)), months)
        axis.set_yticks(range(len(group)), [p.name for p in group])
        axis.set_xlabel("Janela (meses)")
        axis.tick_params(length=0)
        for row, project in enumerate(group):
            for col, month in enumerate(months):
                delta = values[row][col]
                shared = project.windows[month].canonical != month
                label = f"{delta:+.2f}" if round(delta, 2) else "0.00"
                label = label.replace(".", ",").replace("-", "−")
                axis.text(col, row, label + ("*" if shared else ""), ha="center", va="center",
                          fontsize=9, color="white" if abs(delta) > 0.65 * limit else "#172033")
        figure.colorbar(image, ax=axis, location="bottom", label="Variação do escore (p.p.)")
    figure.suptitle("Mapa de calor da variação do escore em relação à integral",
                    fontsize=15, fontweight="bold")
    figure.supxlabel("* Medição compartilhada. A escala de cores é própria de cada linguagem.",
                      fontsize=9)
    figure.savefig(OUTPUT / "score-heatmap.png", dpi=180)

    figure = Figure(figsize=(11, 6), layout="constrained")
    FigureCanvasAgg(figure)
    axes = figure.subplots(1, 2, sharex=True)
    for axis, (language, title) in zip(axes, LANGUAGES.items()):
        group = [p for p in projects if p.language == language]
        indices = list(range(len(group)))
        full = [p.windows["full"].score for p in group]
        window = [p.windows["3"].score for p in group]
        # A small vertical offset keeps both markers visible when the scores almost coincide.
        full_positions = [index - 0.10 for index in indices]
        window_positions = [index + 0.10 for index in indices]
        for baseline, selected, top, bottom in zip(full, window, full_positions, window_positions):
            axis.plot((baseline, selected), (top, bottom), color="#8d9ba6", linewidth=1.5)
        axis.scatter(full, full_positions, color="#172033", s=27, label="Integral", zorder=3)
        axis.scatter(window, window_positions, color="#17617e", marker="D", s=31,
                     facecolors="white", linewidths=1.5, label="3 meses", zorder=4)
        axis.set_title(title, fontsize=12, fontweight="bold")
        axis.set_yticks(indices, [p.name for p in group])
        axis.invert_yaxis()
        axis.xaxis.set_major_formatter(PercentFormatter(1))
        axis.set_xlabel("Escore operacional")
        axis.grid(axis="x", alpha=0.22)
        axis.set_axisbelow(True)
    figure.suptitle("Escore de mutação na integral e na janela de 3 meses",
                    fontsize=15, fontweight="bold")
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="outside lower center", ncols=2, frameon=False)
    figure.savefig(OUTPUT / "score-paired.png", dpi=180)


def read_mutant_statuses(project: Project, media_dir: Path) -> dict[str, dict[str, str]]:
    folder = PACKAGES / project.path
    path = folder / "evidence.tar.gz"
    manifest = json.loads((folder / "manifest.json").read_bytes())
    file_entry = next(entry for entry in manifest["files"] if entry["path"] == path.name)
    if not path.is_file() or path.stat().st_size != file_entry["size"]:
        oid = file_entry["sha256"]
        path = media_dir / oid[:2] / oid[2:4] / oid
    if not path.is_file() or path.stat().st_size != file_entry["size"]:
        raise FileNotFoundError(f"{project.name}: materialize evidence.tar.gz or provide its LFS object")
    hashes = {entry["path"]: entry["sha256"] for entry in manifest["archives"]["evidence.tar.gz"]}
    paths = {
        f"runs/{w.name}/official/rep-1/mutants.jsonl": w
        for w in project.windows.values() if w.name == w.canonical
    }
    runs = {}
    with tarfile.open(path, "r|gz") as archive:
        for member in archive:
            if member.name not in paths:
                continue
            window = paths.pop(member.name)
            source = archive.extractfile(member)
            if source is None:
                raise ValueError(f"{path}: {member.name} is not a file")
            payload = source.read()
            if hashlib.sha256(payload).hexdigest() != hashes[member.name]:
                raise ValueError(f"{path}: digest mismatch for {member.name}")
            records = [json.loads(line) for line in payload.splitlines()]
            statuses = {item["native_mutant_key"]: item["canonical_status"] for item in records}
            expected = Counter({name: count for name, count in window.counts.items()
                                if count and name != "generated"})
            if len(statuses) != len(records) or Counter(statuses.values()) != expected:
                raise ValueError(f"{path}: invalid identities or counts for {window.name}")
            runs[window.name] = statuses
            if not paths:
                break
    if paths:
        raise ValueError(f"{path}: missing evidence for {', '.join(paths)}")
    return runs


@dataclass(frozen=True)
class MatchedScore:
    project: str
    language: str
    window: str
    common: int
    full: float
    restricted: float
    observed: float
    changed: int

    @property
    def selection_delta(self) -> float:
        return self.restricted - self.full

    @property
    def classification_delta(self) -> float:
        return self.observed - self.restricted


def matched_scores(projects: list[Project], media_dir: Path) -> list[MatchedScore]:
    rows = []
    for project in projects:
        runs = read_mutant_statuses(project, media_dir)
        integral = runs["full"]
        for name, selected in runs.items():
            if name == "full":
                continue
            if not selected.keys() <= integral.keys():
                raise ValueError(f"{project.name}/{name}: mutant identities absent from full")
            counts = Counter(integral[key] for key in selected)
            restricted = counts["killed"] / sum(counts[status] for status in SCORED_STATUSES)
            rows.append(MatchedScore(
                project.name, project.language, name, len(selected),
                project.windows["full"].score, restricted, project.windows[name].score,
                sum(integral[key] != status for key, status in selected.items()),
            ))
    return sorted(rows, key=lambda row: (row.language, row.project, int(row.window)))


def points(value: float) -> str:
    rounded = round(100 * value, 2)
    return f"{rounded:+.2f}".replace(".", ",").replace("-", "−") if rounded else "0,00"


def write_matched_scores(rows: list[MatchedScore]) -> None:
    comparisons = len(rows)
    ties = sum(isclose(abs(r.selection_delta), abs(r.classification_delta), abs_tol=1e-12) for r in rows)
    selection_larger = sum(abs(r.selection_delta) > abs(r.classification_delta) + 1e-12 for r in rows)
    classification_larger = comparisons - selection_larger - ties
    unchanged_display = sum(r.changed > 0 and points(r.classification_delta) == "0,00" for r in rows)
    lines = [
        "# Comparação do escore para os mesmos mutantes", "",
        "[Relatório e método](../results-pt-br.md#escore-dos-mesmos-mutantes)", "",
        "Quanto o escore mudou porque a janela avaliou um conjunto menor de mutantes? "
        "Quanto mudou porque os mesmos mutantes tiveram resultados diferentes?", "",
        f"Em **{selection_larger} de {comparisons} comparações**, a primeira parcela foi maior em valor "
        f"absoluto. A segunda foi maior em **{classification_larger}**, com **{ties} empates**. "
        "Essa contagem usa os valores antes do arredondamento.", "",
        "- **Variação total** é a diferença entre o escore da janela e o da integral.",
        "- **Ao restringir os mutantes**, recalculamos o escore da integral usando só os mutantes que "
        "também foram gerados na janela, com as classificações registradas na integral.",
        "- **Ao usar os resultados da janela**, mantemos esses mesmos mutantes e usamos as classificações "
        "registradas na janela. Essa parcela também reflete mutantes que passam a entrar ou sair do "
        "cálculo do escore, por exemplo, quando há timeout em apenas uma execução.", "",
        "As duas parcelas somam a variação total antes do arredondamento. Valores positivos indicam aumento "
        "e negativos indicam queda. As diferenças estão em pontos percentuais (p.p.). "
        "Se duas janelas compartilham uma medição, a tabela exibe a primeira.", "",
    ]
    for language, title in LANGUAGES.items():
        group = [row for row in rows if row.language == language]
        lines.extend([
            f"## {title}", "",
            f"**Tabela — De onde veio a variação do escore em {title} (p.p.)**", "",
            "| Projeto | Meses | Variação total | Ao restringir os mutantes | Ao usar os resultados da janela |",
            md_row("---", *(["---:"] * 4)),
        ])
        lines.extend(md_row(
            row.project, row.window, points(row.observed - row.full),
            points(row.selection_delta), points(row.classification_delta),
        ) for row in group)
        lines.extend([
            "", f"**Tabela — Memória de cálculo em {title}**", "",
            "| Projeto | Meses | Escore integral | Integral só com mutantes da janela | Escore observado na janela | "
            "Mutantes em comum | Mudaram de categoria |",
            md_row("---", *(["---:"] * 6)),
        ])
        lines.extend(md_row(
            row.project, row.window, percent(row.full, 2), percent(row.restricted, 2),
            percent(row.observed, 2), row.common, row.changed,
        ) for row in group)
        lines.append("")
    lines.extend([
        "## Dois exemplos de leitura", "",
        "**Figura — Decomposição da mudança de escore em Spring Session e Celery**", "",
        "![Gráficos em cascata com o escore integral, as duas parcelas da variação e o escore da janela]"
        "(score-decomposition.png)", "",
        "- **Spring Session · 3 meses.** O escore passou de **76,60%** para **85,06%** ao restringir "
        "os mutantes. A execução da janela teve o mesmo escore e nenhum dos mutantes em comum mudou de categoria.",
        "- **Celery · 6 meses.** O escore caiu de **66,26%** para **65,47%** ao restringir os mutantes "
        "e para **64,96%** ao usar os resultados da janela. Dois mutantes que morreram na integral sobreviveram "
        "na janela. A queda de **1,30 p.p.** se divide em **0,79 p.p.** pela seleção e **0,51 p.p.** pelos "
        "resultados diferentes.", "",
        f"Em **{unchanged_display} comparações**, houve mudança de categoria em algum mutante, embora a "
        "parcela associada aos resultados da janela apareça como **0,00 p.p.**. No Commons Codec, com 6 meses, "
        "cinco mutantes mudaram de categoria. Mudanças individuais podem se compensar no escore ou produzir "
        "uma diferença menor que a precisão exibida. Como houve uma execução por conjunto de arquivos, "
        "a análise descreve o que foi observado nessas execuções.", "",
    ])
    OUTPUT.joinpath("matched-scores-pt-br.md").write_text("\n".join(lines), encoding="utf-8")


def write_score_decomposition(rows: list[MatchedScore]) -> None:
    figure = Figure(figsize=(11, 4.6), layout="constrained")
    FigureCanvasAgg(figure)
    axes = figure.subplots(1, 2, sharey=True)
    examples = {(r.project, r.window): r for r in rows}
    for axis, key, title in zip(axes, (("spring-session", "3"), ("celery", "6")),
                                ("Spring Session · 3 meses", "Celery · 6 meses")):
        row = examples[key]
        steps = [100 * score for score in (row.full, row.restricted, row.observed)]
        for index, (start, end, delta) in enumerate(zip(
            steps, steps[1:], (row.selection_delta, row.classification_delta),
        ), start=1):
            color = "#207765" if end > start else "#9e4426"
            if isclose(start, end):
                axis.hlines(start, index - 0.27, index + 0.27, color="#59656d", linewidth=2)
            else:
                axis.bar(index, abs(end - start), bottom=min(start, end), width=0.54, color=color)
            axis.text(index, max(start, end) + 0.8, f"{points(delta)} p.p.", ha="center", fontsize=10)
        for index, level in enumerate(steps):
            axis.hlines(level, index + 0.27, index + 0.73, color="#7b8790", linestyle="--")
        axis.scatter([0, 3], [steps[0], steps[2]], color="#172033", s=42, zorder=3)
        for index, value in ((0, row.full), (3, row.observed)):
            axis.text(index, 100 * value + 0.8, percent(value, 2), ha="center", fontsize=10)
        axis.set_xticks(range(4), ["Integral", "Ao restringir\nos mutantes",
                                 "Ao usar os resultados\nda janela", "Janela"])
        axis.set(title=title, ylim=(60, 90), xlim=(-0.45, 3.45))
        axis.grid(axis="y", alpha=0.22)
        axis.set_axisbelow(True)
    axes[0].set_ylabel("Escore (%)")
    figure.suptitle("O que mudou no escore de mutação", fontsize=15, fontweight="bold")
    figure.savefig(OUTPUT / "score-decomposition.png", dpi=180)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matched", action="store_true",
                        help="also read native mutation evidence and write matched-score tables")
    arguments = parser.parse_args()
    snapshot = read_projects()
    if arguments.matched:
        lfs_env = subprocess.run(["git", "lfs", "env"], cwd=ROOT, check=True,
                                 capture_output=True, text=True, encoding="utf-8").stdout
        media_dir = next(line.split("=", 1)[1] for line in lfs_env.splitlines()
                         if line.startswith("LocalMediaDir="))
        comparison_rows = matched_scores(snapshot, Path(media_dir))
        write_matched_scores(comparison_rows)
        write_score_decomposition(comparison_rows)
    write_tables(snapshot)
    write_figures(snapshot)
    write_median_figures(snapshot)
    write_retention_figure(snapshot)
    write_score_figure(snapshot)
    write_score_examples(snapshot)
