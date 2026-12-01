"""Gera as figuras e as tabelas da trilha de SFL a partir das tabelas consolidadas.

Entradas (pasta --data, padrão: ../results/, a pasta de resultados do laboratório):
    java-bugs.csv, java-results.csv, python-bugs.csv, python-results.csv,
    python-results-sensibilidade.csv

Saídas:
    figures/*.pdf (vetorial, para o LaTeX) e figures/*.png (pré-visualização)
    tables/*.tex (prontas para \\input no LaTeX) e tables/*.csv (mesmos números)

Convenções (iguais às da monografia, seção 3.5.6):
    - fórmula Ochiai e posição média (regra de empate C5) em tudo, salvo quando
      a tabela diz outra coisa (Tabela E compara fórmulas; Tabela G, empates);
    - Java e Python nunca são somados;
    - H2 só sobre os bugs analisados (elegíveis em 3 meses, com ranking).

Uso:
    python make-figures-tables.py [--data DIR] [--out DIR]
"""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

# --------------------------------------------------------------------------
# Parâmetros fixos
# --------------------------------------------------------------------------

LANGS = {"java": "Java", "python": "Python"}
PROJECT_ORDER = {
    "java": ["Csv", "Codec", "Compress", "Jsoup", "Gson", "JacksonCore",
             "JacksonDatabind", "JacksonXml"],
    "python": ["luigi", "tornado", "scrapy", "fastapi", "sanic"],
}
WINDOWS = ["completa", "12", "9", "6", "3"]          # ordem das colunas
MONTHS = [3, 6, 9, 12]                              # eixo x das figuras
WINDOW_RANK = {"3": 3, "6": 6, "9": 9, "12": 12, "completa": 99}
FORMULAS = ["ochiai", "tarantula", "jaccard"]
FORMULA_NAME = {"ochiai": "Ochiai", "tarantula": "Tarantula", "jaccard": "Jaccard"}
TOP_N = [5, 10, 20, 30]
NF_COLUMN = {"java": "testes_falhando_jaguar", "python": "testes_falhando_coleta"}
FONTE = "Elaborado pelos autores."

# Causas dos bugs não ranqueados (C2), conferidas nos documentos de projeto
# (experiments/sfl/docs/<projeto>-project-pt-br.md). O script confere se o
# conjunto bate com o status "nao ranqueado (C2)" das tabelas de bugs.
C2_CAUSES = {
    "java": [
        ("Linha que lança exceção ou bloco que termina em exceção: o JaCoCo "
         "não marca a linha como executada",
         [("Csv", 4), ("Compress", 12), ("Compress", 32), ("JacksonCore", 1),
          ("JacksonDatabind", 66), ("Jsoup", 89)]),
        ("Inicializador estático ou campo estático, executado na carga da "
         "classe e não pelo teste",
         [("Csv", 12), ("Codec", 16), ("Jsoup", 25)]),
        ("Linha sem código executável (declaração de classe, \\texttt{else \\{})",
         [("JacksonDatabind", 26), ("Jsoup", 74)]),
        ("Correção quase só de adição: a regra B1 escolhe como gabarito linhas "
         "que o teste que falha não executa",
         [("JacksonCore", 2), ("JacksonDatabind", 81)]),
        ("Gabarito formado só por linha em branco (artefato do patch)",
         [("Gson", 1)]),
    ],
    "python": [
        ("Código executado na definição (importação, rotas, modelos, "
         "decoradores), descartado pela regra P7",
         [("luigi", 22), ("tornado", 6), ("scrapy", 13), ("fastapi", 2),
          ("fastapi", 5), ("fastapi", 8), ("fastapi", 9), ("fastapi", 11),
          ("fastapi", 13), ("fastapi", 14), ("sanic", 5)]),
        ("Linha \\texttt{else:} associada ao comando anterior (regra P8), em "
         "outro bloco",
         [("scrapy", 22)]),
        ("Gabarito em um ramo que o teste que falha não alcança: a falha ocorre "
         "antes, e as linhas acrescentadas pela correção não entram no gabarito (B1)",
         [("sanic", 3)]),
    ],
}

# Casos ilustrativos (Quadro C). O texto da coluna "mecanismo" vem dos
# documentos de projeto; os números são calculados abaixo.
CASES = [
    ("Ganho grande", "java", "JacksonDatabind", 12,
     "A janela retira a maior parte dos elementos que competiam com o defeito."),
    ("Janela sem efeito", "java", "Csv", 1,
     "Todos os arquivos do ranking foram modificados nos 3 meses anteriores."),
    ("Modificação só em comentário (A4)", "java", "Gson", 3,
     "O arquivo do gabarito só entra na janela de 3 meses por uma correção "
     "de digitação no Javadoc."),
    ("Sensibilidade à exclusão de testes (P6)", "python", "scrapy", 27,
     "O ganho da janela desaparece quando os testes excluídos entram como "
     "aprovados."),
]

# Cores (paleta de referência validada: slots 1 e 2) e tinta do texto.
COLOR = {"java": "#2a78d6", "python": "#eb6834"}
MUTED = "#9b9a95"
INK = "#0b0b0b"
INK_2 = "#52514e"
GRID = "#e4e3df"

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "DejaVu Serif"],
    "font.size": 10,
    "axes.titlesize": 10,
    "axes.labelsize": 10,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "legend.fontsize": 9,
    "axes.edgecolor": INK_2,
    "axes.labelcolor": INK,
    "xtick.color": INK_2,
    "ytick.color": INK_2,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 0.6,
    "axes.axisbelow": True,
    "lines.linewidth": 2,
    "pdf.fonttype": 42,
    "savefig.bbox": "tight",
})
FIG_WIDTH = 6.3  # polegadas, ~16 cm de largura útil da página A4 da ABNT


# --------------------------------------------------------------------------
# Formatação (vírgula decimal, ponto de milhar)
# --------------------------------------------------------------------------

def num(x, decimals=None):
    """14 -> '14'; 14.5 -> '14,5'; 3.75 -> '3,75'; 49400 -> '49.400'."""
    if pd.isna(x):
        return "--"
    if decimals is None:
        decimals = 0 if float(x).is_integer() else (1 if round(x, 1) == round(x, 2) else 2)
    text = f"{x:,.{decimals}f}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def pct(x, decimals=1, latex=True):
    return num(100 * x, decimals) + ("\\%" if latex else "%")


def plain(text):
    """Versão sem LaTeX de uma célula, para os CSV."""
    for a, b in [("\\%", "%"), ("$\\geq$", ">="), ("\\textbf{", ""), ("\\texttt{", ""),
                 ("\\{", "{"), ("\\}", "}"), ("}", ""), ("$|R|$", "|R|"),
                 ("$|R_3|$", "|R3|"), ("$\\to$", "->"), ("\\,", "")]:
        text = text.replace(a, b)
    return text


# --------------------------------------------------------------------------
# Dados
# --------------------------------------------------------------------------

def load(data_dir):
    data = {}
    for lang in LANGS:
        bugs = pd.read_csv(data_dir / f"{lang}-bugs.csv")
        res = pd.read_csv(data_dir / f"{lang}-results.csv", dtype={"janela": str})
        data[lang] = {"bugs": bugs, "results": res}
    data["python"]["sens"] = pd.read_csv(
        data_dir / "python-results-sensibilidade.csv", dtype={"janela": str})
    for lang, d in data.items():
        b = d["bugs"]
        d["candidates"] = b[b["status"] != "excluido (inventario)"]
        d["analysed"] = b[b["status"] == "analisado"]
        res = d["results"]
        pos = res.pivot_table(index=["projeto", "bug", "janela"], columns="formula",
                              values="posicao_media")
        d["pos_formula"] = pos
        och = res[res["formula"] == "ochiai"]
        d["pos"] = och.pivot_table(index=["projeto", "bug"], columns="janela",
                                   values="posicao_media")[WINDOWS]
        d["size"] = och.pivot_table(index=["projeto", "bug"], columns="janela",
                                    values="linhas_no_ranking")[WINDOWS]
        d["exam"] = och.pivot_table(index=["projeto", "bug"], columns="janela",
                                    values="exam_media")[WINDOWS]
        d["ochiai"] = och
        n_analysed = len(d["analysed"])
        assert len(d["pos"]) == n_analysed, (lang, len(d["pos"]), n_analysed)
    return data


def inclusion(d):
    """Fração dos candidatos cujo gabarito está contido em cada janela (H1)."""
    rank = d["candidates"]["menor_janela"].astype(str).map(WINDOW_RANK)
    assert rank.notna().all()
    return {m: (rank <= m).mean() for m in MONTHS}


def risers(d, w):
    return d["pos"][w] < d["pos"]["completa"]


def kept_sum(d, w):
    return d["size"][w].sum() / d["size"]["completa"].sum()


# --------------------------------------------------------------------------
# Escrita das tabelas
# --------------------------------------------------------------------------

class Table:
    def __init__(self, name, caption, label, header, colspec, kind="table",
                 note=None, long=False):
        self.name, self.caption, self.label = name, caption, label
        self.header, self.colspec, self.kind = header, colspec, kind
        self.note, self.long = note, long
        self.rows = []          # (cells, flags)

    def add(self, cells, bold=False, rule_before=False):
        self.rows.append(([str(c) for c in cells], bold, rule_before))

    def _body(self):
        lines = []
        for cells, bold, rule in self.rows:
            if rule:
                lines.append("\\hline")
            if bold:
                cells = [f"\\textbf{{{c}}}" if c else c for c in cells]
            lines.append(" & ".join(cells) + " \\\\")
        return lines

    def write(self, out_dir):
        head = " & ".join(self.header) + " \\\\"
        gen = "% Gerado por experiments/sfl/results-chapter/make-figures-tables.py. Não editar à mão."
        if self.long:
            lines = [gen, f"\\begin{{longtable}}{{{self.colspec}}}",
                     f"\\caption{{{self.caption}}}\\label{{{self.label}}} \\\\",
                     "\\hline", head, "\\hline", "\\endfirsthead",
                     "\\hline", head, "\\hline", "\\endhead",
                     "\\hline", "\\endfoot",
                     *self._body(), "\\hline",
                     f"\\multicolumn{{{len(self.header)}}}{{l}}{{\\footnotesize Fonte: {FONTE}}} \\\\",
                     "\\end{longtable}"]
        else:
            env = self.kind
            lines = [gen, f"\\begin{{{env}}}[htbp]", "\\centering",
                     f"\\caption{{{self.caption}}}", f"\\label{{{self.label}}}",
                     "\\footnotesize" if env == "table" else "\\small",
                     f"\\begin{{tabular}}{{{self.colspec}}}", "\\hline", head, "\\hline",
                     *self._body(), "\\hline", "\\end{tabular}"]
            if self.note:
                lines.append(f"\\par\\smallskip{{\\footnotesize {self.note}}}")
            lines += [f"\\fonte{{{FONTE}}}", f"\\end{{{env}}}"]
        (out_dir / f"{self.name}.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
        with open(out_dir / f"{self.name}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow([plain(h) for h in self.header])
            for cells, _, _ in self.rows:
                w.writerow([plain(c) for c in cells])


def table_a_funnel(data):
    t = Table("tabela-a-funil-selecao",
              "Seleção dos bugs da trilha de SFL, por projeto",
              "tab:sfl-funil",
              ["Projeto", "Bugs", "B2", "A5", "Candidatos", "Elegíveis",
               "\\% eleg.", "Excl. exec.", "C2", "Analisados"],
              "lrrrrrrrrr",
              note="B2: correção só com linhas adicionadas; A5: histórico reescrito; "
                   "\\% eleg.: elegíveis sobre candidatos (H1); Excl. exec.: bug que "
                   "não se reproduz no ambiente de coleta; C2: gabarito sem nota "
                   "positiva (não ranqueado).")
    for i, lang in enumerate(LANGS):
        b = data[lang]["bugs"]

        def counts(g):
            mot = g["motivo"].fillna("")
            cand = (g["status"] != "excluido (inventario)").sum()
            eleg = (g["elegivel"] == "sim").sum()
            return [len(g), mot.str.contains(r"\(B2\)").sum(), mot.str.contains(r"\(A5\)").sum(),
                    cand, eleg, eleg / cand if cand else float("nan"),
                    (g["status"] == "excluido (execucao)").sum(),
                    (g["status"] == "nao ranqueado (C2)").sum(),
                    (g["status"] == "analisado").sum()]

        first = True
        for p in PROJECT_ORDER[lang]:
            c = counts(b[b["projeto"] == p])
            t.add([p] + [num(x) for x in c[:5]] + [pct(c[5], 0)] + [num(x) for x in c[6:]],
                  rule_before=(first and i > 0))
            first = False
        c = counts(b)
        assert c[0] == c[1] + c[2] + c[3] and c[4] == c[6] + c[7] + c[8], (lang, c)
        t.add([f"Total {LANGS[lang]}"] + [num(x) for x in c[:5]] + [pct(c[5], 1)]
              + [num(x) for x in c[6:]], bold=True, rule_before=True)
    return t


def quadro_b_c2(data):
    t = Table("quadro-b-causas-c2",
              "Causas dos bugs elegíveis não ranqueados (regra C2)",
              "qua:sfl-c2",
              ["Linguagem", "Causa", "Bugs", "n"],
              "|l|p{6.2cm}|p{4.6cm}|r|", kind="quadro")
    for lang in LANGS:
        b = data[lang]["bugs"]
        actual = {(p, int(n)) for p, n in
                  b[b["status"] == "nao ranqueado (C2)"][["projeto", "bug"]].values}
        listed = {x for _, bugs in C2_CAUSES[lang] for x in bugs}
        assert actual == listed, (lang, actual ^ listed)
        for j, (cause, bugs) in enumerate(C2_CAUSES[lang]):
            names = ", ".join(f"{p}-{n}" for p, n in bugs)
            t.add([LANGS[lang] if j == 0 else "", cause, names, len(bugs)], rule_before=True)
        t.add([f"Total {LANGS[lang]}", "", "", len(actual)], bold=True, rule_before=True)
    return t


def table_c_windows(data):
    t = Table("tabela-c-h2-por-janela",
              "Efeito das janelas sobre o ranking (H2), Ochiai, posição média",
              "tab:sfl-h2-janelas",
              ["Indicador", "Completa", "12 meses", "9 meses", "6 meses", "3 meses"],
              "lrrrrr",
              note="Fração mantida: $|R_m|/|R|$, somada sobre os bugs e mediana por bug. "
                   "Subida: posições ganhas pelos bugs em que o defeito sobe. Top-$n$: "
                   "bugs com posição média $\\leq n$.")
    for i, lang in enumerate(LANGS):
        d = data[lang]
        n = len(d["pos"])
        t.add([f"\\textbf{{{LANGS[lang]} ({n} bugs analisados)}}", "", "", "", "", ""],
              rule_before=(i > 0))
        rows = {
            "Elementos no ranking (soma)": lambda w: num(d["size"][w].sum()),
            "Fração mantida, soma": lambda w: pct(kept_sum(d, w)),
            "Fração mantida, mediana por bug": lambda w: pct(
                (d["size"][w] / d["size"]["completa"]).median()),
            "Bugs em que o defeito sobe": lambda w: "--" if w == "completa" else num(risers(d, w).sum()),
            "Subida mediana (posições)": lambda w: "--" if w == "completa" or not risers(d, w).any()
            else num((d["pos"]["completa"] - d["pos"][w])[risers(d, w)].median()),
            "Posição mediana": lambda w: num(d["pos"][w].median()),
            "EXAM mediano": lambda w: pct(d["exam"][w].median()),
        }
        for k in TOP_N:
            rows[f"Top-{k} (bugs)"] = (lambda k: lambda w: num((d["pos"][w] <= k).sum()))(k)
        for label, f in rows.items():
            t.add([label] + [f(w) for w in WINDOWS])
    return t


def table_d_projects(data):
    t = Table("tabela-d-h2-por-projeto-3m",
              "Efeito da janela de 3 meses por projeto, Ochiai, posição média",
              "tab:sfl-h2-projetos",
              ["Projeto", "Analisados", "Sobem", "$|R|$ (soma)", "\\% de $|R|$",
               "Mantido", "Pos. completa", "Pos. 3 meses"],
              "lrrrrrrr",
              note="$|R|$: elementos no ranking da execução completa; \\% de $|R|$: "
                   "participação do projeto no total da linguagem; Mantido: "
                   "$|R_3|/|R|$ somado sobre os bugs; Pos.: posição mediana.")
    for i, lang in enumerate(LANGS):
        d = data[lang]
        total = d["size"]["completa"].sum()
        first = True
        for p in PROJECT_ORDER[lang]:
            pos, size = d["pos"].loc[p], d["size"].loc[p]
            up = (pos["3"] < pos["completa"]).sum()
            t.add([p, num(len(pos)), num(up), num(size["completa"].sum()),
                   pct(size["completa"].sum() / total), pct(size["3"].sum() / size["completa"].sum()),
                   num(pos["completa"].median()), num(pos["3"].median())],
                  rule_before=(first and i > 0))
            first = False
        t.add([f"Total {LANGS[lang]}", num(len(d["pos"])), num(risers(d, "3").sum()),
               num(total), pct(1.0), pct(kept_sum(d, "3")),
               num(d["pos"]["completa"].median()), num(d["pos"]["3"].median())],
              bold=True, rule_before=True)
    return t


def table_e_formulas(data):
    header = ["Fórmula"]
    for lang in LANGS:
        header += [f"{LANGS[lang]}: completa", "3 meses", "Melhor"]
    stats = {}
    for lang in LANGS:
        d = data[lang]
        nf = d["analysed"].set_index(["projeto", "bug"])[NF_COLUMN[lang]]
        multi = set(nf[nf >= 2].index)
        pf = d["pos_formula"]
        pf = pf[[(p, b) in multi for p, b, _ in pf.index]]
        full, w3 = pf.xs("completa", level=2), pf.xs("3", level=2)
        differ = (full.nunique(axis=1) > 1).sum()
        best = {f: int((full[f] < full.drop(columns=f).min(axis=1)).sum()) for f in FORMULAS}
        stats[lang] = (len(multi), differ, full, w3, best)
    note = "; ".join(
        f"{LANGS[l]}: {s[0]} bugs com NF $\\geq$ 2, fórmulas com posições diferentes em {s[1]}"
        for l, s in stats.items())
    t = Table("tabela-e-formulas-nf2",
              "Comparação das fórmulas nos bugs com dois ou mais testes que falham",
              "tab:sfl-formulas",
              header, "l" + "rrr" * len(LANGS),
              note=f"Posição mediana (média dos empates) na execução completa e na janela "
                   f"de 3 meses; Melhor: bugs em que a fórmula fica estritamente à frente "
                   f"das outras duas na execução completa. {note}.")
    for f in FORMULAS:
        row = [FORMULA_NAME[f]]
        for lang in LANGS:
            _, _, full, w3, best = stats[lang]
            row += [num(full[f].median()), num(w3[f].median()), num(best[f])]
        t.add(row)
    return t


def table_f_sensitivity(data):
    d = data["python"]
    base, sens = d["results"], d["sens"]
    m = base.merge(sens, on=["projeto", "bug", "janela", "formula"], suffixes=("", "_s"))
    m = m[m["formula"] == "ochiai"]
    changed = m[m["posicao_media"] != m["posicao_media_s"]][["projeto", "bug"]].drop_duplicates()
    with_sens = m[["projeto", "bug"]].drop_duplicates()
    missing = sorted(set(map(tuple, d["pos"].index)) - set(map(tuple, with_sens.values)))
    missing_txt = (" Sem análise de sensibilidade: " + ", ".join(f"{p}-{b}" for p, b in missing)
                   + " (piloto preparado à mão).") if missing else ""
    bugs = d["bugs"].set_index(["projeto", "bug"])
    t = Table("tabela-f-sensibilidade-p6",
              "Bugs Python cuja posição muda na análise de sensibilidade da regra P6",
              "tab:sfl-sensibilidade",
              ["Bug", "Testes excluídos", "Completa: base", "sensib.", "3 meses: base", "sensib."],
              "lrrrrr",
              note=f"Ochiai, posição média. Na sensibilidade, os testes excluídos entram como "
                   f"aprovados. Nos demais {len(with_sens) - len(changed)} bugs com "
                   f"sensibilidade, nenhuma posição muda.{missing_txt}")
    mi = m.set_index(["projeto", "bug", "janela"])
    for p, b in changed.sort_values(["projeto", "bug"]).values:
        r_full, r_3 = mi.loc[(p, b, "completa")], mi.loc[(p, b, "3")]
        t.add([f"{p}-{b}", num(bugs.loc[(p, b), "pct_testes_excluidos"], 2) + "\\%",
               num(r_full["posicao_media"]), num(r_full["posicao_media_s"]),
               num(r_3["posicao_media"]), num(r_3["posicao_media_s"])])
    return t


def table_g_ties(data):
    t = Table("tabela-g-regras-empate",
              "Posição mediana do defeito pelas três regras de empate, Ochiai",
              "tab:sfl-empates",
              ["Linguagem", "Regra", "Completa", "12 meses", "9 meses", "6 meses", "3 meses"],
              "llrrrrr")
    col = {"Otimista": "posicao_otimista", "Média": "posicao_media",
           "Pessimista": "posicao_pessimista"}
    for i, lang in enumerate(LANGS):
        och = data[lang]["ochiai"]
        for j, (rule, c) in enumerate(col.items()):
            med = och.groupby("janela")[c].median()
            t.add([LANGS[lang] if j == 0 else "", rule] + [num(med[w]) for w in WINDOWS],
                  rule_before=(j == 0 and i > 0))
    return t


def table_h_per_bug(data, lang):
    d = data[lang]
    b = d["analysed"].set_index(["projeto", "bug"])
    t = Table(f"tabela-h-bugs-{lang}",
              f"Resultados por bug analisado, {LANGS[lang]}, Ochiai, posição média",
              f"tab:sfl-bugs-{lang}",
              ["Projeto", "Bug", "Idade (dias)", "NF", "$|R|$", "$|R_3|$", "Completa", "3 meses"],
              "lrrrrrrr", long=True)
    for p in PROJECT_ORDER[lang]:
        for bug in sorted(d["pos"].loc[p].index):
            r = b.loc[(p, bug)]
            t.add([p, bug, num(r["idade_dias"], 1), num(r[NF_COLUMN[lang]]),
                   num(d["size"].loc[(p, bug), "completa"]), num(d["size"].loc[(p, bug), "3"]),
                   num(d["pos"].loc[(p, bug), "completa"]), num(d["pos"].loc[(p, bug), "3"])])
    return t


def quadro_cases(data):
    t = Table("quadro-c-casos-ilustrativos",
              "Casos ilustrativos dos efeitos da janela de 3 meses",
              "qua:sfl-casos",
              ["Caso", "Bug", "Números (Ochiai, posição média)", "Mecanismo"],
              "|p{2.6cm}|l|p{4.2cm}|p{5cm}|", kind="quadro")
    for case, lang, p, bug, mech in CASES:
        d = data[lang]
        pos, size = d["pos"].loc[(p, bug)], d["size"].loc[(p, bug)]
        nums = (f"Posição {num(pos['completa'])} $\\to$ {num(pos['3'])}; "
                f"ranking {num(size['completa'])} $\\to$ {num(size['3'])} elementos")
        if lang == "python" and case.startswith("Sensibilidade"):
            s = d["sens"]
            s = s[(s["projeto"] == p) & (s["bug"] == bug) & (s["formula"] == "ochiai")
                  ].set_index("janela")["posicao_media"]
            nums += f"; na sensibilidade, {num(s['completa'])} $\\to$ {num(s['3'])}"
        if case.startswith("Modificação"):
            nums += f"; idade do gabarito {num(d['bugs'].set_index(['projeto', 'bug']).loc[(p, bug), 'idade_dias'], 1)} dias"
        t.add([case, f"{p}-{bug}", nums, mech], rule_before=True)
    return t


# --------------------------------------------------------------------------
# Figuras
# --------------------------------------------------------------------------

def save(fig, out_dir, name):
    for ext in ("pdf", "png"):
        fig.savefig(out_dir / f"{name}.{ext}", dpi=200)
    plt.close(fig)


def pct_axis(ax):
    ax.set_ylim(0, 1.04)
    ax.set_yticks([0, .25, .5, .75, 1])
    ax.set_yticklabels(["0%", "25%", "50%", "75%", "100%"])


def window_axis(ax):
    ax.set_xticks(MONTHS)
    ax.set_xlim(2, 13)
    ax.grid(axis="x", visible=False)


def fig_a_inclusion(data, out_dir):
    fig, ax = plt.subplots(figsize=(FIG_WIDTH * 0.62, 2.8))
    for lang in LANGS:
        inc = inclusion(data[lang])
        n = len(data[lang]["candidates"])
        y = [inc[m] for m in MONTHS]
        ax.plot(MONTHS, y, color=COLOR[lang], marker="o", markersize=5,
                markeredgecolor="white", markeredgewidth=1,
                label=f"{LANGS[lang]} ({n} candidatos)")
        for m in (3, 12):
            dy = -11 if lang == "java" else 7
            ax.annotate(pct(inc[m], 1, latex=False), (m, inc[m]), textcoords="offset points",
                        xytext=(0, dy), ha="center", fontsize=8.5, color=INK)
    window_axis(ax)
    pct_axis(ax)
    ax.set_xlabel("Janela (meses)")
    ax.set_ylabel("Candidatos com o gabarito\ncontido na janela")
    ax.legend(loc="lower right", frameon=False)
    save(fig, out_dir, "figura-a-curva-inclusao")


def fig_b_age(data, out_dir):
    limit = 24
    fig, ax = plt.subplots(figsize=(FIG_WIDTH * 0.75, 2.9))
    for m in MONTHS:
        ax.axvline(m, color=GRID, linewidth=1, zorder=0)
        ax.text(m, 1.06, f"{m} m", ha="center", va="bottom", fontsize=8, color=INK_2)
    for lang in LANGS:
        age = data[lang]["candidates"]["idade_dias"]
        assert age.notna().all()
        months = age / 30.4375
        n = len(age)
        zero = (age < 1).sum()
        above = (months > limit).sum()
        ax.ecdf(months, color=COLOR[lang],
                label=(f"{LANGS[lang]} ({n} candidatos; {zero} com idade < 1 dia; "
                       f"{above} acima de {limit} meses)"))
    ax.set_xlim(0, limit)
    ax.set_xticks(range(0, limit + 1, 3))
    ax.grid(axis="x", visible=False)
    pct_axis(ax)
    ax.set_xlabel("Idade do gabarito na âncora (meses; 1 mês = 30,4 dias)")
    ax.set_ylabel("Fração acumulada\ndos candidatos")
    ax.legend(loc="lower right", frameon=False, fontsize=8)
    save(fig, out_dir, "figura-b-idade-gabarito")


def fig_c_scatter(data, out_dir):
    fig, axes = plt.subplots(1, 2, figsize=(FIG_WIDTH, 3.0))
    for ax, lang in zip(axes, LANGS):
        pos = data[lang]["pos"]
        up = risers(data[lang], "3")
        hi = max(pos["completa"].max(), 10) * 1.6
        ax.plot([0.8, hi], [0.8, hi], color=INK_2, linewidth=0.8, linestyle="--", zorder=1)
        ax.scatter(pos["completa"][~up], pos["3"][~up], s=22, color=MUTED, alpha=0.7,
                   edgecolors="white", linewidths=0.6, zorder=2, label="posição igual")
        ax.scatter(pos["completa"][up], pos["3"][up], s=26, color=COLOR[lang],
                   edgecolors="white", linewidths=0.6, zorder=3, label="defeito sobe")
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlim(0.8, hi)
        ax.set_ylim(0.8, hi)
        ax.set_aspect("equal")
        ax.set_title(f"{LANGS[lang]}: sobe em {up.sum()} de {len(pos)} bugs", color=INK)
        ax.set_xlabel("Posição na execução completa")
        fmt = matplotlib.ticker.FuncFormatter(lambda v, _: num(v))
        ax.xaxis.set_major_formatter(fmt)
        ax.yaxis.set_major_formatter(fmt)
        ax.legend(loc="upper left", frameon=False, fontsize=8, handletextpad=0.2)
    axes[0].set_ylabel("Posição na janela de 3 meses")
    fig.tight_layout()
    save(fig, out_dir, "figura-c-dispersao-posicao")


def fig_d_tradeoff(data, out_dir):
    panels = [
        ("(a) Candidatos incluídos (H1)", lambda d, m: inclusion(d)[m]),
        ("(b) Analisados em que o\ndefeito sobe (H2)",
         lambda d, m: risers(d, str(m)).mean()),
        ("(c) Ranking mantido,\nsoma sobre os bugs (H2)", lambda d, m: kept_sum(d, str(m))),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(FIG_WIDTH, 2.7), sharey=True)
    for ax, (title, f) in zip(axes, panels):
        series = {lang: [f(data[lang], m) for m in MONTHS] for lang in LANGS}
        for lang, y in series.items():
            ax.plot(MONTHS, y, color=COLOR[lang], marker="o", markersize=5,
                    markeredgecolor="white", markeredgewidth=1, label=LANGS[lang])
        # rótulo acima da linha mais alta e abaixo da mais baixa, só em 3 e 12 meses
        for i in (0, len(MONTHS) - 1):
            top = max(series, key=lambda l: series[l][i])
            for lang, y in series.items():
                ax.annotate(pct(y[i], 0, latex=False), (MONTHS[i], y[i]),
                            textcoords="offset points", xytext=(0, 6 if lang == top else -12),
                            ha="center", fontsize=8, color=INK)
        ax.set_title(title, fontsize=9, color=INK)
        window_axis(ax)
        ax.set_xlabel("Janela (meses)")
    pct_axis(axes[0])
    axes[0].set_ylim(-0.08, 1.06)   # espaço para os rótulos abaixo das linhas
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=2, frameon=False,
               bbox_to_anchor=(0.5, 1.07))
    fig.tight_layout()
    save(fig, out_dir, "figura-d-compromisso-janelas")


# --------------------------------------------------------------------------

def main():
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", type=Path, default=here.parent / "results")
    ap.add_argument("--out", type=Path, default=here)
    args = ap.parse_args()
    data = load(args.data)
    fig_dir, tab_dir = args.out / "figures", args.out / "tables"
    fig_dir.mkdir(parents=True, exist_ok=True)
    tab_dir.mkdir(parents=True, exist_ok=True)

    fig_a_inclusion(data, fig_dir)
    fig_b_age(data, fig_dir)
    fig_c_scatter(data, fig_dir)
    fig_d_tradeoff(data, fig_dir)

    tables = [table_a_funnel(data), quadro_b_c2(data), quadro_cases(data),
              table_c_windows(data), table_d_projects(data), table_e_formulas(data),
              table_f_sensitivity(data), table_g_ties(data),
              table_h_per_bug(data, "java"), table_h_per_bug(data, "python")]
    for t in tables:
        t.write(tab_dir)
    print(f"{len(list(fig_dir.glob('*.pdf')))} figuras em {fig_dir}")
    print(f"{len(tables)} tabelas/quadros em {tab_dir}")


if __name__ == "__main__":
    main()
