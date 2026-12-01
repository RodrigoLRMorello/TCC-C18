# Projeto Jsoup: SFL com janelas temporais (Java)

Documento do projeto, escrito em 2026-11-09 a partir das tabelas consolidadas (`results/java-*.csv`), no mesmo formato de `csv-project-pt-br.md` e `codec-project-pt-br.md`. Registra como o projeto foi configurado, o que deu errado, como reproduzir e o que resultou. As regras citadas (A, B, C) estão em `sfl-experiment-rules-pt-br.md`.

## 1. Resumo

| | |
|---|---|
| Bugs no Defects4J v3.0.1 | 93 |
| Só linhas adicionadas (B2) | 32 |
| Histórico reescrito (A5) | 12 |
| Com gabarito e data válida (candidatos) | 49 |
| Elegíveis (gabarito na janela de 3 meses) | 26 |
| **Analisados** | **23** |
| Fora depois da triagem | Jsoup-25, 74 e 89 (não ranqueados, C2) |
| Testes executados por bug | 324 a 669 |
| Testes excluídos por nós | Nenhum |
| Tempo de preparação por bug | 30 a 50 s nos dois bugs cronometrados |

**Na janela de 3 meses (Ochiai, posição média), 9 dos 23 bugs sobem e o ranking mantém 66,6% das linhas.** É o maior efeito entre os três projetos Java até aqui: a posição mediana vai de 14,5 para 8,5. Nenhum bug piora, porque a janela só remove concorrentes.

## 2. Configuração

Vale tudo o que está em `csv-project-pt-br.md` e `codec-project-pt-br.md` (seção 2): as mesmas imagens, Jaguar2 0.0.2, JaCoCo 0.8.7, locale e codificação UTF-8. O que é próprio do Jsoup:

| Item | Valor | Por quê |
|---|---|---|
| Projeto-pai | Nenhum | O pom é autônomo; `-Dcommons.surefire.version` não tem efeito |
| Nível do Java | 1.5 vira 1.6 em 15 dos 26 elegíveis; 1.7 é mantido nos outros 11 | O nível fica fixo na configuração do compilador, então a troca é feita no pom, antes da referência, e não por `-D` |
| surefire | Na referência, a versão padrão do Maven (3.5.4). No pom com o Jaguar2, 2.22.2 | O pom não fixa o surefire; o Jaguar2 foi validado com o 2.22.2 |
| Pasta das fontes | `src/main/java` em todos | |
| `PROJECT_ALIGNMENT` | Nenhum | O Maven rodou os mesmos testes do Defects4J sem ajuste de exclusão ou de biblioteca |
| Clone do histórico | `repos/jsoup` | Os commits com bug existem no clone (conferido a cada coleta) |

## 3. Problemas encontrados

| # | Sintoma | Causa | Solução | Efeito |
|---|---|---|---|---|
| 1 | 12 bugs elegíveis com idade 0,0 e a mesma âncora (2011-07-02) | **A história foi reescrita:** 433 commits, com datas de autor de 2009-12 a 2011-07, têm a mesma data de commit | **Regra A5:** bugs com a data de commit nesse dia saem da análise, com motivo registrado | 12 candidatos a menos (seção 7) |
| 2 | Pom não compila no Java 11 | Java 1.5 fixo na configuração do compilador, fora do alcance de `-D` | Passa a 1.6 no pom, antes da referência | 15 bugs compilam |
| 3 | Testes com falha tratados como erro de build | A referência usa o surefire 3.5.4, que escreve a mensagem final de outro jeito | Detecção pelo resumo `Tests run:`, sem depender do texto | Jsoup-89 e demais passam |
| 4 | Jsoup-25 não ranqueado | A linha do gabarito é um inicializador estático (`private static final String[] preserveWhitespaceTags`) | C2 | 1 bug sem posição |
| 5 | Jsoup-74 não ranqueado | A linha do gabarito é só `else {`, sem código executável | C2 | 1 bug sem posição |
| 6 | Jsoup-89 não ranqueado | A linha `Attribute.java:88` lança `NullPointerException`, e o JaCoCo não marca linhas que lançam exceção (rastro conferido) | C2 | 1 bug sem posição |

As 255 linhas de gabarito dos 61 bugs com gabarito (antes da regra A5) foram conferidas aplicando cada patch à versão corrigida. Algumas são só `}` ou em branco; elas não entram no ranking, e a posição vem das outras linhas do bug (C1).

## 4. Como reproduzir

Pré-requisitos: Docker aberto, as duas imagens, volume `sfl-d4j-work`, clone em `experiments/sfl/repos/jsoup` (feito com `-c core.autocrlf=false`). Comandos no Git Bash.

**Inventário e triagem** (etapas 1 e 2):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/inventory && python collect-inventory-java.py --project Jsoup --repo ../repos/jsoup
```

**Preparação** (etapas 4 e 5). A lista é a dos elegíveis:

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && for b in 23 25 27 32 37 41 42 43 45 46 47 48 51 57 61 63 64 66 68 70 73 74 75 77 88 89; do python prepare-bug-java.py --project Jsoup --bug $b > ../logs/prepare-jsoup-$b.txt 2>&1; echo "Jsoup-$b: exit $?"; done
```

Esperado: `exit 0` em todos.

**Ranking, janelas e consolidação** (etapas 6 e 7):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && for b in 23 25 27 32 37 41 42 43 45 46 47 48 51 57 61 63 64 66 68 70 73 74 75 77 88 89; do python run-bug-java.py --project Jsoup --bug $b --jaguar-xml ../bugs/jsoup-$b/maven-jaguar/jaguar2.xml --repo ../repos/jsoup > /dev/null 2>&1; echo "Jsoup-$b: exit $?"; done; python consolidate-results-java.py --projects Csv Codec Jsoup
```

Esperado: `exit 0` em todos, menos Jsoup-25, 74 e 89, com `exit 2` (C2).

## 5. Os bugs

**Fora antes da triagem:**

- **Só linhas adicionadas (B2), 32 bugs:** 2, 7, 10, 11, 13, 14, 19, 20, 26, 31, 33, 35, 38, 39, 44, 53, 54, 55, 59, 60, 67, 69, 71, 72, 76, 78, 80, 81, 82, 90, 91 e 93.
- **Histórico reescrito (A5), 12 bugs:** 1, 3, 4, 5, 6, 8, 9, 12, 15, 16, 17 e 18.

**Os 49 candidatos.** Idade: dias entre a última modificação real do arquivo do gabarito e o commit com bug; com mais de um arquivo, vale o mais antigo. Gabarito: arquivos e número de linhas. F: testes que falham na execução com o Jaguar2. Datas em UTC.

| Bug | Commit com bug | Gabarito | Idade (dias) | F | Executados | Situação |
|---|---|---|---|---|---|---|
| 21 | 2012-04-03 | `QueryParser` (9) | 275,6 | | | Fora (cabe na de 12) |
| 22 | 2012-04-06 | `Element`, `Node` (2) | 220,1 | | | Fora (cabe na de 9) |
| 23 | 2012-04-14 | `Tokeniser` (1) | 24,5 | 1 | 324 | Analisado |
| 24 | 2012-04-14 | `TokeniserState` (1) | 230,5 | | | Fora (cabe na de 9) |
| 25 | 2012-05-28 | `Tag` (1) | 1,8 | 1 | 330 | Não ranqueado (C2) |
| 27 | 2012-07-18 | `DataUtil` (1) | 50,4 | 2 | 345 | Analisado |
| 28 | 2012-09-22 | `Entities`, `Tokeniser` (38) | 160,0 | | | Fora (cabe na de 6) |
| 29 | 2012-09-23 | `Document` (1) | 117,9 | | | Fora (cabe na de 6) |
| 30 | 2012-09-24 | `Cleaner` (8) | 111,9 | | | Fora (cabe na de 6) |
| 32 | 2012-12-23 | `Element` (1) | 0,0 | 1 | 363 | Analisado |
| 34 | 2013-10-06 | `CharacterReader` (1) | 489,8 | | | Fora (só na completa) |
| 36 | 2013-11-11 | `DataUtil` (1) | 334,6 | | | Fora (cabe na de 12) |
| 37 | 2013-11-16 | `Element` (1) | 0,0 | 1 | 405 | Analisado |
| 40 | 2014-09-27 | `DocumentType` (1) | 313,8 | | | Fora (cabe na de 12) |
| 41 | 2015-03-30 | `Element` (1) | 0,1 | 1 | 433 | Analisado |
| 42 | 2015-04-03 | `FormElement` (1) | 4,2 | 2 | 435 | Analisado |
| 43 | 2015-04-17 | `Element` (1) | 8,8 | 2 | 451 | Analisado |
| 45 | 2015-07-06 | `HtmlTreeBuilder` (1) | 0,0 | 1 | 457 | Analisado |
| 46 | 2015-07-06 | `Entities` (1) | 90,2 | 1 | 460 | Analisado |
| 47 | 2015-07-14 | `Entities` (1) | 8,0 | 1 | 463 | Analisado |
| 48 | 2015-08-30 | `HttpConnection` (1) | 47,6 | 1 | 465 | Analisado |
| 49 | 2016-04-04 | `Node` (1) | 246,0 | | | Fora (cabe na de 9) |
| 50 | 2016-04-05 | `DataUtil` (7) | 353,9 | | | Fora (cabe na de 12) |
| 51 | 2016-04-05 | `CharacterReader` (1) | 3,1 | 1 | 475 | Analisado |
| 52 | 2016-05-06 | `DataUtil`, `XmlDeclaration`, `XmlTreeBuilder` (25) | 554,9 | | | Fora (só na completa) |
| 56 | 2016-10-24 | `DocumentType`, `HtmlTreeBuilderState`, `XmlTreeBuilder` (3) | 192,3 | | | Fora (cabe na de 9) |
| 57 | 2016-10-25 | `Attributes` (1) | 60,1 | 1 | 510 | Analisado |
| 58 | 2016-11-24 | `Jsoup`, `Cleaner` (2) | 1.522,9 | | | Fora (só na completa) |
| 61 | 2017-01-18 | `Element` (1) | 80,0 | 2 | 526 | Analisado |
| 62 | 2017-06-10 | `HtmlTreeBuilderState` (1) | 228,9 | | | Fora (cabe na de 9) |
| 63 | 2017-06-25 | `HtmlTreeBuilder`, `Tokeniser` (14) | 7,3 | 3 | 543 | Analisado |
| 64 | 2017-06-27 | `HtmlTreeBuilderState` (1) | 1,4 | 2 | 546 | Analisado |
| 65 | 2017-10-07 | `HtmlTreeBuilder`, `HtmlTreeBuilderState` (4) | 97,7 | | | Fora (cabe na de 6) |
| 66 | 2017-10-09 | `Element` (5) | 0,8 | 1 | 571 | Analisado |
| 68 | 2017-11-05 | `HtmlTreeBuilder` (4) | 9,2 | 1 | 594 | Analisado |
| 70 | 2017-11-12 | `Element` (2) | 8,2 | 1 | 603 | Analisado |
| 73 | 2017-11-17 | `W3CDom` (3) | 39,2 | 1 | 611 | Analisado |
| 74 | 2017-11-18 | `StringUtil` (1) | 23,0 | 1 | 612 | Não ranqueado (C2) |
| 75 | 2017-12-03 | `Attributes` (2) | 55,1 | 1 | 632 | Analisado |
| 77 | 2017-12-22 | `XmlTreeBuilder` (1) | 28,2 | 1 | 637 | Analisado |
| 79 | 2018-04-14 | `LeafNode` (1) | 286,6 | | | Fora (cabe na de 12) |
| 83 | 2018-04-29 | `CharacterReader`, `TokeniserState` (2) | 157,0 | | | Fora (cabe na de 6) |
| 84 | 2018-04-29 | `W3CDom` (1) | 162,1 | | | Fora (cabe na de 6) |
| 85 | 2018-12-23 | `Attribute` (1) | 224,9 | | | Fora (cabe na de 9) |
| 86 | 2018-12-23 | `Comment` (1) | 237,3 | | | Fora (cabe na de 9) |
| 87 | 2018-12-23 | `HtmlTreeBuilder`, `HtmlTreeBuilderState` (55) | 224,9 | | | Fora (cabe na de 9) |
| 88 | 2018-12-24 | `Attribute` (1) | 0,2 | 1 | 668 | Analisado |
| 89 | 2018-12-24 | `Attribute` (1) | 0,0 | 1 | 669 | Não ranqueado (C2) |
| 92 | 2019-07-04 | `Attributes`, `Token` (2) | 418,6 | | | Fora (só na completa) |

Nos 26 elegíveis, a idade tem mediana de 8,1 dias, com máximo de 90,2; 7 têm menos de 1 dia. Os 23 não elegíveis têm idade de 97,7 dias ou mais.

## 6. Resultados

### Posição do bug por janela (Ochiai, posição média)

| Bug | Completa | 12 m | 9 m | 6 m | 3 m | Linhas, completa → 3 m | EXAM, completa → 3 m |
|---|---|---|---|---|---|---|---|
| 23 | 31,5 | 31,5 | **26,5** | **18,5** | 18,5 | 662 → 439 | 4,8% → 2,8% |
| 27 | 3,5 | 3,5 | 3,5 | 3,5 | 3,5 | 6 → 6 | 58,3% → 58,3% |
| 32 | 14,5 | **8** | 8 | **7** | 7 | 603 → 296 | 2,4% → 1,2% |
| 37 | 20 | **19** | **18** | 18 | 18 | 621 → 407 | 3,2% → 2,9% |
| 41 | 8,5 | 8,5 | 8,5 | 8,5 | 8,5 | 804 → 414 | 1,1% → 1,1% |
| 42 | 2,5 | 2,5 | 2,5 | 2,5 | 2,5 | 1.009 → 441 | 0,2% → 0,2% |
| 43 | 16,5 | 16,5 | 16,5 | 16,5 | 16,5 | 793 → 493 | 2,1% → 2,1% |
| 45 | 209,5 | 209,5 | 209,5 | 209,5 | **61,5** | 741 → 328 | 28,3% → 8,3% |
| 46 | 2 | 2 | 2 | 2 | 2 | 1.028 → 532 | 0,2% → 0,2% |
| 47 | 6 | 6 | 6 | 6 | 6 | 839 → 491 | 0,7% → 0,7% |
| 48 | 1,5 | 1,5 | 1,5 | 1,5 | 1,5 | 40 → 36 | 3,8% → 3,8% |
| 51 | 311,5 | **251,5** | **205** | **84** | 84 | 578 → 224 | 53,9% → 14,5% |
| 57 | 6 | 6 | 6 | 6 | 6 | 745 → 682 | 0,8% → 0,8% |
| 61 | 4,5 | 4,5 | 4,5 | 4,5 | 4,5 | 839 → 618 | 0,5% → 0,5% |
| 63 | 26,5 | **17,5** | 17,5 | **16,5** | 16,5 | 911 → 866 | 2,9% → 1,8% |
| 64 | 20 | 20 | 20 | 20 | 20 | 735 → 672 | 2,7% → 2,7% |
| 66 | 40 | 40 | 40 | 40 | **39** | 1.018 → 552 | 3,9% → 3,8% |
| 68 | 1 | 1 | 1 | 1 | 1 | 546 → 299 | 0,2% → 0,2% |
| 70 | 121 | 121 | 121 | 121 | 121 | 703 → 538 | 17,2% → 17,2% |
| 73 | 2,5 | 2,5 | 2,5 | 2,5 | 2,5 | 1.093 → 890 | 0,2% → 0,2% |
| 75 | 65 | 65 | 65 | 65 | 65 | 792 → 706 | 8,2% → 8,2% |
| 77 | 15,5 | 15,5 | 15,5 | 15,5 | **13,5** | 563 → 466 | 2,8% → 2,4% |
| 88 | 10 | 10 | 10 | **4** | 4 | 605 → 444 | 1,7% → 0,7% |

### Efeito por janela (soma dos 23 bugs, 16.274 linhas na execução completa)

| Janela | Linhas mantidas | Bugs que sobem (as três fórmulas) |
|---|---|---|
| 12 meses | 95,0% | 4 |
| 9 meses | 91,9% | 5 |
| 6 meses | 86,7% | 6 |
| 3 meses | 66,6% | 9 |

Na janela de 3 meses, a fração de linhas mantidas por bug vai de 39% a 100% (mediana de 66%). Bugs que sobem por regra de empate, na janela de 3 meses: 8 na otimista, 9 na média e 9 na pessimista.

### Execução completa × 3 meses (posição média)

| | Ochiai, completa | Ochiai, 3 m | Tarantula, completa | Tarantula, 3 m | Jaccard, completa | Jaccard, 3 m |
|---|---|---|---|---|---|---|
| Posição mediana | 14,5 | 8,5 | 14,5 | 13,5 | 14,5 | 13,5 |
| Top-1 | 1 | 1 | 1 | 1 | 1 | 1 |
| Top-5 | 7 | 8 | 5 | 6 | 6 | 7 |
| Top-10 | 11 | 12 | 10 | 11 | 10 | 11 |
| Top-20 | 16 | 18 | 15 | 16 | 15 | 16 |
| Top-30 | 17 | 18 | 16 | 18 | 16 | 18 |
| EXAM mediano | 2,7% | 2,1% | 2,8% | 2,7% | 2,8% | 2,6% |
| EXAM médio | 8,7% | 5,9% | 8,8% | 6,0% | 8,8% | 6,0% |

### Fórmulas

As fórmulas dão posições diferentes em 4 bugs, todos com F ≥ 2. O Ochiai fica igual ou melhor que as outras duas.

| Bug | F | Ochiai | Tarantula | Jaccard |
|---|---|---|---|---|
| 42 | 2 | 2,5 | 8 | 2,5 |
| 43 | 2 | 16,5 | 22,5 | 22,5 |
| 61 | 2 | 4,5 | 14,5 | 14,5 |
| 63 | 3 | 26,5 → 16,5 | 34,5 → 24,5 | 33,5 → 23,5 |

(Completa → 3 meses; um só valor quando a janela não muda a posição.) Nos outros 2 bugs com F = 2 (27 e 64), as três coincidem.

### Sensibilidade à exclusão de testes

Não se aplica: nenhum teste foi excluído por nós.

## 7. Leitura

**Por que o efeito é maior aqui.** Os rankings são grandes (mediana de 741 linhas), e o projeto concentra o código em arquivos que mudam em ritmos diferentes: parte do parser fica parada por meses enquanto outra é modificada. A janela de 3 meses remove arquivos inteiros que concentram muitas linhas do ranking:

| Bug | O que mais sai na janela de 3 meses | Linhas que saem |
|---|---|---|
| Jsoup-45 | `HtmlTreeBuilderState` (259), `CharacterReader` (58), `Tokeniser` (50), `Node` (19), `Validate` (10) | 413 de 741 |
| Jsoup-66 | `CharacterReader` (123), `Token` (106), `TokeniserState` (86), `TreeBuilder` (26), `Tag` (24) | 466 de 1.018 |
| Jsoup-51 | `HtmlTreeBuilderState` (75), `HtmlTreeBuilder` (52), `Tokeniser` (48), `TreeBuilder` (28), `Tag` (25) | 354 de 578 |
| Jsoup-32 | `HtmlTreeBuilder` (61), `Tokeniser` (35), `Attributes` (26), `CharacterReader` (26), `QueryParser` (23) | 307 de 603 |
| Jsoup-23 | `CharacterReader` (49), `TokeniserState` (35), `Tag` (23), `NodeTraversor` (19), `Document` (14) | 223 de 662 |

**O ganho não é proporcional às linhas removidas.** O Jsoup-42 perde 568 linhas sem mudar de posição, porque elas estavam abaixo do defeito. Já o Jsoup-63 perde só 45 linhas e sobe 10 posições, porque pelo menos 10 delas estavam acima dele.

**A regra A5 foi necessária.** Antes dela, os 12 bugs do período reescrito apareciam como elegíveis com idade 0,0, e nenhuma janela removia nada neles. A H1 ficaria inflada (38 elegíveis de 61, contra 26 de 49) e a H2, diluída (9 bugs sem chance de melhora). Os arquivos de ranking desses bugs continuam em `results/`, mas a consolidação os ignora.

**Comentários contam como modificação real (A4).** No Jsoup-25, todas as modificações do arquivo do gabarito na janela de 3 meses são só de comentário, segundo uma verificação automática simples (linhas que começam com `*`, `/*` ou `//`). Nos outros 25 elegíveis, pelo menos uma modificação na janela altera código. O Jsoup-25 acabou não ranqueado, então só a H1 é afetada.

Isso é observação sobre um projeto: a comparação com os demais fica para a análise conjunta.

## 8. Limitações específicas

- **12 bugs excluídos por histórico reescrito (A5).** A alternativa, não testada, seria usar a data do autor nesses commits.
- **Só linhas adicionadas (B2):** 32 dos 93 bugs (34%).
- **Limitações do JaCoCo:** 3 dos 26 elegíveis sem posição (seção 3, itens 4 a 6).
- **surefire diferente na referência e na execução com o Jaguar2:** 3.5.4 e 2.22.2. Os totais de testes coincidem em todos os bugs.
- **Maven em vez do processo padronizado do Defects4J:** verificado em cada bug (mesmos testes e mesmas falhas). O nível de Java 1.5 foi compilado como 1.6.
- **Comentários contam como modificação real (A4):** seção 7.
- **Idade baixa do gabarito:** 7 dos 26 elegíveis têm menos de 1 dia. A escolha do commit com bug pelo benchmark pode favorecer a H1. A discutir com o orientador.

## 9. Arquivos

| O quê | Onde (em `experiments/sfl/`) |
|---|---|
| Entradas do inventário | `inventory/jsoup-query.csv`, `jsoup-git.csv`, `patches/Jsoup/` |
| Inventário, histórico e triagem | `inventory/jsoup-inventory.csv`, `jsoup-file-history.csv`, `jsoup-triage.csv` |
| Scripts | `inventory/collect-inventory-java.py`, `build-bug-inventory.py`; `tool/prepare-bug-java.py`, `run-bug-java.py`, `consolidate-results-java.py` |
| Preparação por bug | `bugs/jsoup-<n>/` (`prepare-summary.json`, `logs/`, `maven/`, `maven-baseline-reports/`, `maven-jaguar/`) |
| Log do lote | `logs/prepare-jsoup-<n>.txt` |
| Resultado por bug | `results/jsoup-<n>-results.csv`, `-ranking.csv`, `-status.json` |
| Tabelas consolidadas | `results/java-bugs.csv`, `java-results.csv` |
