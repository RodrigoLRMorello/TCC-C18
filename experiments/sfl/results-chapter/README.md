# Figuras e tabelas da trilha de SFL

Esta pasta gera as figuras e as tabelas da trilha de SFL para o capítulo 5 da monografia. Elas são feitas a partir das tabelas consolidadas do experimento.

## Como gerar

```
python make-figures-tables.py
```

Requisitos: Python 3, pandas e matplotlib 3.8 ou mais novo (o `Axes.ecdf` só existe a partir da 3.8). A execução leva poucos segundos e sobrescreve `figures/` e `tables/`.

Rode de dentro desta pasta (`experiments/sfl/results-chapter/`). Opções: `--data DIR` lê os CSV de outra pasta e `--out DIR` grava as saídas em outra pasta.

## Entradas (`../results/`)

O script lê direto os arquivos consolidados da pasta de resultados do laboratório: `java-bugs.csv`, `java-results.csv`, `python-bugs.csv`, `python-results.csv` e `python-results-sensibilidade.csv`. Se os consolidados forem gerados de novo, basta rodar o script outra vez.

## Convenções

- Fórmula **Ochiai** e **posição média** (regra de empate C5) em todas as saídas. As exceções são a Tabela E, que compara as fórmulas, e a Tabela G, que compara as regras de empate.
- Java e Python ficam sempre lado a lado e nunca são somados (seção 3.5.6).
- A H2 é calculada só sobre os bugs analisados: elegíveis na janela de 3 meses, reproduzidos e com ranking.
- Números com vírgula decimal e ponto de milhar.
- Top-n: bug cuja posição média é menor ou igual a n.

## Figuras (`figures/`, PDF vetorial para o LaTeX e PNG para conferência)

| Arquivo | O que mostra | Pergunta |
|---|---|---|
| `figura-a-curva-inclusao` | Fração dos candidatos cujo gabarito está contido em cada janela | H1 |
| `figura-b-idade-gabarito` | Distribuição acumulada da idade do gabarito, até 24 meses, com marcas nas janelas. A legenda dá quantos candidatos têm idade menor que 1 dia e quantos passam de 24 meses | H1 (e a ameaça da idade zero) |
| `figura-c-dispersao-posicao` | Posição na execução completa × posição na janela de 3 meses, em escala log. Pontos abaixo da diagonal são bugs em que o defeito sobe | H2 |
| `figura-d-compromisso-janelas` | Três painéis por janela: candidatos incluídos (H1), analisados em que o defeito sobe (H2) e fração do ranking mantida (H2) | H1 + H2 juntas |

A Figura D repete, no painel (a), a curva da Figura A. Se o espaço for curto, a Figura A pode sair. A legenda da Figura D deve dizer que os painéis (b) e (c) usam só os bugs elegíveis na janela de 3 meses.

Na Figura C, bugs com a mesma posição nas duas condições ficam sobrepostos na diagonal: a contagem exata está no título de cada painel e na Tabela C.

## Tabelas e quadros (`tables/`, `.tex` para `\input` e `.csv` com os mesmos números)

| Arquivo | Conteúdo | Onde usar |
|---|---|---|
| `tabela-a-funil-selecao` | Bugs → B2/A5 → candidatos → elegíveis (% = H1) → excluídos na execução, C2 → analisados, por projeto | 5.x.1 / H1 |
| `quadro-b-causas-c2` | Causas dos bugs não ranqueados (C2), com a lista de bugs | 5.x.1 |
| `tabela-c-h2-por-janela` | Indicadores da seção 3.5.6 por janela: elementos no ranking, fração mantida (soma e mediana por bug), bugs que sobem, subida mediana, posição mediana, EXAM mediano, Top-5/10/20/30 | H2 |
| `tabela-d-h2-por-projeto-3m` | Mesmos indicadores por projeto, na janela de 3 meses, com o peso de cada projeto no total de linhas | H2 |
| `tabela-e-formulas-nf2` | Ochiai × Tarantula × Jaccard nos bugs com NF ≥ 2 | Fórmulas |
| `tabela-f-sensibilidade-p6` | Bugs Python cuja posição muda quando os testes excluídos (P6) entram como aprovados | Sensibilidade |
| `tabela-g-regras-empate` | Posição mediana pelas regras otimista, média e pessimista | Apêndice |
| `tabela-h-bugs-java`, `tabela-h-bugs-python` | Resultados bug a bug (idade, NF, \|R\|, \|R3\|, posição completa e em 3 meses), em `longtable` | Apêndice |
| `quadro-c-casos-ilustrativos` | Quatro casos (ganho grande, janela sem efeito, A4, P6): os números são calculados e a coluna "Mecanismo" vem dos documentos de projeto | Discussão |

Os textos dos quadros B e C ficam no próprio script (`C2_CAUSES` e `CASES`). O script confere se a lista de bugs C2 do quadro B é igual à das tabelas de bugs e para com erro se não for.

NF é a quantidade de testes que falham na coleta. Em Java, vem da coluna `testes_falhando_jaguar`. Em Python, vem de `testes_falhando_coleta`, que inclui os testes extras que revelam o bug. Não use `n_testes_falhando`, que conta só os testes do benchmark.

## Handover para a escrita

`sfl-results-writing-handover-pt-br.md` é o arquivo para levar ao Claude Chat. Ele reúne o contexto, todos os números, a leitura de cada tabela e figura, o que se pode e o que não se pode afirmar e a ligação com as ameaças à validade. Os números dele foram tirados das saídas deste script: se os dados mudarem, ele precisa ser revisto.

## Pacotes do LaTeX

- `\fonte{...}` é o comando do abnTeX2.
- Os quadros usam o ambiente `quadro`. Se o modelo da monografia usar outro nome, troque nas duas linhas `\begin{quadro}` e `\end{quadro}` do `.tex`.
- As tabelas H precisam do pacote `longtable`.
- As figuras usam fonte serifada (Times New Roman), com 16 cm de largura útil. Inclua com `\includegraphics[width=\textwidth]{...pdf}` (A e B são mais estreitas: `0.65\textwidth` e `0.8\textwidth`).
