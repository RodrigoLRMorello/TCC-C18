# Experimento de SFL com janelas temporais

Trilha de localização de defeitos baseada em espectro (SFL) do TCC. O experimento mede se restringir o ranking às partes do código modificadas recentemente (janelas de 3, 6, 9 e 12 meses) mantém o defeito no ranking (H1) e melhora a posição dele (H2). Java usa o Defects4J com o Jaguar2. Python usa o BugsInPy com uma ferramenta própria, validada contra o CharmFL.

A pasta tem a mesma estrutura do laboratório em que o experimento foi feito. Os scripts acham as pastas vizinhas pela posição relativa (`tool/` lê `../inventory`, `../results`, `../bugs`, `../repos` e `../BugsInPy`), então a estrutura não deve mudar.

## Escopo final

| | Java (Defects4J) | Python (BugsInPy) |
|---|---|---|
| Projetos | Codec, Compress, Csv, Gson, JacksonCore, JacksonDatabind, JacksonXml, Jsoup | luigi, tornado, scrapy, fastapi, sanic |
| Bugs no benchmark | 334 | 110 |
| Candidatos | 211 | 95 |
| Elegíveis na janela de 3 meses | 118 | 72 |
| Analisados | 103 | 56 |

Os números e as leituras estão em `results-chapter/sfl-results-writing-handover-pt-br.md`.

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `tool/` | Preparação dos bugs no Docker, cálculo do ranking e das janelas, consolidação e testes. Detalhes em `tool/README.md` |
| `inventory/` | Scripts e tabelas do inventário e da triagem por projeto; `patches/` tem os patches do Defects4J usados como gabarito |
| `results/` | Por bug: `*-results.csv`, `*-ranking.csv`, `*-status.json` e, no Python, `*-results-sensibilidade.csv`. Consolidados: `java-bugs.csv`, `java-results.csv`, `python-bugs.csv`, `python-results.csv`, `python-results-sensibilidade.csv` |
| `results-chapter/` | Script que gera as figuras e as tabelas do capítulo de resultados a partir dos consolidados |
| `docs/` | Regras do experimento (`sfl-experiment-rules*-pt-br.md`), um documento por projeto, os pilotos (csv-1, luigi-3, thefuck-1) e os guias de escrita |
| `docker/defects4j/` | Dockerfile da imagem `defects4j:3.0.1` (o oficial, fixado na tag v3.0.1) |
| `bugs/<projeto>-<bug>/` | Só o `prepare-summary.json` de cada bug: versões, ajustes de build e testes excluídos. Os pilotos feitos à mão (csv-1, luigi-3, thefuck-1) e o httpie-5 não têm esse arquivo |

## O que fica fora do git

Listado no `.gitignore` da raiz. Para rodar de novo, recrie localmente:

| Pasta | Origem |
|---|---|
| `repos/` | Clones dos projetos (comandos nos documentos de cada projeto em `docs/`) |
| `BugsInPy/` | Clone de `soarsmu/BugsInPy`, commit `11c5f1e` |
| `CharmFL/` | Clone do CharmFL, commit `8b56a56` (só para `tool/validate-against-charmfl.py`) |
| `bugs/` (o resto) | Cobertura, saídas do Maven e do Jaguar2, gerados por `tool/prepare-bug*.py` |
| `logs/` | Logs das execuções em lote |

## Reproduzir as figuras e tabelas

```
cd experiments/sfl/results-chapter
python make-figures-tables.py
```

Os comandos de preparação e execução por bug estão em `tool/README.md`. Os comandos `docker run -v` dos documentos montam a pasta do laboratório original (`C:/Users/rodmo/Documents/TCC/experiments/sfl`); ao rodar a partir do repositório, monte `experiments/sfl` do clone.
