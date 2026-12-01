"""Render the mutation result appendices as local HTML pages."""

from __future__ import annotations

import re
from html import escape
from pathlib import Path

from markdown_it import MarkdownIt


OUTPUT = Path(__file__).resolve().parent
PAGES = {
    "index": "Visão geral",
    "tables-pt-br": "Tabelas completas",
    "matched-scores-pt-br": "Escore dos mesmos mutantes",
}


def render_document(source: str) -> tuple[str, str, str]:
    markdown = MarkdownIt("commonmark", {"html": False}).enable("table")
    tokens = markdown.parse(source)
    title = tokens[1].content
    headings = []
    skipped = {0, 1, 2}

    def open_table(renderer, stream, index, options, env):
        caption_id = f"table-caption-{index}"
        disclosure = (
            '<details class="calculation"><summary>Ver cálculo</summary>\n'
            if stream[index].meta["calculation"] else ""
        )
        return (
            disclosure +
            f'<div class="table-scroll detail-table" role="region" tabindex="0" '
            f'aria-labelledby="{caption_id}">\n<table>\n'
            f'<caption id="{caption_id}">{stream[index].meta["caption"]}</caption>\n'
        )

    def close_table(renderer, stream, index, options, env):
        disclosure = "</details>\n" if stream[index].meta["calculation"] else ""
        return "</table>\n</div>\n" + disclosure

    markdown.add_render_rule("table_open", open_table)
    markdown.add_render_rule("table_close", close_table)

    calculation = False
    for index, token in enumerate(tokens):
        if token.type == "heading_open" and token.tag in {"h2", "h3"}:
            label = tokens[index + 1].content
            anchor = re.sub(r"[^\w -]", "", label.lower()).replace(" ", "-")
            token.attrSet("id", anchor)
            headings.append((token.tag, anchor, label))
        elif token.type == "table_open":
            paragraph = tokens[index - 2]
            if paragraph.type != "inline" or not paragraph.content.startswith("**Tabela — "):
                raise ValueError("Expected a table title immediately before each Markdown table")
            calculation = paragraph.content.startswith("**Tabela — Memória de cálculo")
            token.meta["calculation"] = calculation
            token.meta["caption"] = escape(paragraph.content.removeprefix("**").removesuffix("**"))
            skipped.update(range(index - 3, index))
        elif token.type == "table_close":
            token.meta["calculation"] = calculation
        elif token.type in {"th_open", "td_open"}:
            token.attrs.pop("style", None)
            if token.type == "th_open":
                token.attrSet("scope", "col")
            elif tokens[index - 1].type == "tr_open":
                token.tag = "th"
                token.attrSet("scope", "row")
                tokens[index + 2].tag = "th"

    navigation = "\n".join(
        f'          <a class="toc-{level}" href="#{escape(anchor)}">{escape(label)}</a>'
        for level, anchor, label in headings
    )
    body_tokens = [token for index, token in enumerate(tokens) if index not in skipped]
    body = markdown.renderer.render(body_tokens, markdown.options, {})
    return title, navigation, body


def write_page(name: str) -> None:
    source = (OUTPUT / f"{name}.md").read_text(encoding="utf-8")
    title, navigation, body = render_document(source)
    current_page = ' aria-current="page"'
    links = "\n".join(
        f'        <a href="{target}.html"{current_page if target == name else ""}>'
        f'{escape(label)}</a>'
        for target, label in PAGES.items()
    )
    matched = name == "matched-scores-pt-br"
    script = '  <script src="project-filter.js" defer></script>\n' if matched else ""
    filter_control = """<div class="project-filter" hidden>
        <label for="projeto">Filtrar por projeto</label>
        <select id="projeto"><option value="">Todos os projetos</option></select>
        <p class="filter-count" role="status"></p>
      </div>
""" if matched else ""
    if matched:
        body = body.replace("<h2", f"{filter_control}<h2", 1)
    page = f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(title)} · Análise de resultados da trilha de mutação</title>
  <link rel="stylesheet" href="presentation.css">
{script}</head>
<body class="report-layout">
  <a class="skip-link" href="#conteudo">Ir para o conteúdo</a>
  <aside class="report-sidebar">
    <a class="brand" href="index.html"><span class="brand-mark" aria-hidden="true">C18</span> Trilha de mutação</a>
    <nav class="report-routes" aria-label="Páginas do relatório">
{links}
    </nav>
    <nav class="detail-nav" aria-label="Ir para uma seção ou projeto">
      <strong>Nesta página</strong>
{navigation}
    </nav>
  </aside>
  <div class="report-page">
  <main id="conteudo">
    <header class="hero detail-hero">
      <div class="shell">
        <p class="eyebrow">Resultados parciais · <time datetime="2026-11-29">29 de novembro de 2026</time></p>
        <h1>{escape(title)}</h1>
        <a class="text-link" href="{name}.md">Consultar o arquivo Markdown</a>
      </div>
    </header>
    <div class="shell detail-layout">
      <article class="detail-content">
{body}
      </article>
    </div>
  </main>
  <footer class="footer">
    <div class="shell footer-inner">
      <p>TCC-C18 · Avaliação temporal de repositórios de software</p>
      <a href="#conteudo">Voltar ao início ↑</a>
    </div>
  </footer>
  </div>
</body>
</html>
"""
    (OUTPUT / f"{name}.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    for page_name in ("tables-pt-br", "matched-scores-pt-br"):
        write_page(page_name)
