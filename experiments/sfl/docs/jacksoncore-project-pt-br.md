# Projeto JacksonCore (jackson-core): SFL com janelas temporais (Java)

Documento do projeto, escrito em 2026-11-10 a partir das tabelas consolidadas (`results/java-*.csv`), no mesmo formato de `csv-project-pt-br.md`, `codec-project-pt-br.md`, `jsoup-project-pt-br.md` e `compress-project-pt-br.md`. Registra como o projeto foi configurado, o que deu errado, como reproduzir e o que resultou. As regras citadas (A, B, C) estão em `sfl-experiment-rules-pt-br.md`.

## 1. Resumo

| | |
|---|---|
| Bugs no Defects4J v3.0.1 | 26 |
| Só linhas adicionadas (B2) | 10 |
| Com gabarito (candidatos) | 16 |
| Elegíveis (gabarito na janela de 3 meses) | 11 |
| **Analisados** | **8** |
| Fora depois da triagem | JacksonCore-1 e 2 (não ranqueados, C2); JacksonCore-25 (excluído na execução: o Maven não reproduz o bug) |
| Testes executados por bug | 206 a 580 |
| Testes excluídos por nós | Os que o próprio Defects4J não roda (seção 2) |
| Tempo de preparação por bug | 75 a 80 s nos bugs cronometrados (1 e 12) |

**Na janela de 3 meses (Ochiai, posição média), 4 dos 8 bugs sobem e o ranking mantém 65,0% das linhas.** O JacksonCore-8 passa de 7º a 1º e o JacksonCore-6 de 29º a 15º. Nenhum bug piora, porque a janela só remove concorrentes. É o projeto em que a janela mais corta linhas até aqui (Compress: 86,2%).

## 2. Configuração

Vale tudo o que está em `csv-project-pt-br.md` e `codec-project-pt-br.md` (seção 2): as mesmas imagens, Jaguar2 0.0.2, JaCoCo 0.8.7 e surefire 2.22.2 no pom com o Jaguar2. O que é próprio do JacksonCore:

| Item | Valor | Por quê |
|---|---|---|
| Arquivo gerado (`PackageVersion.java`) | A cópia que o Defects4J põe no checkout é renomeada para `.java.d4j` antes do Maven (registrado em `gerados_pelo_maven`) | O Jackson gera `PackageVersion.java` a partir de um modelo `PackageVersion.java.in`. O build Ant do Defects4J não roda o gerador, então o Defects4J grava o arquivo pronto no checkout. O Maven gera de novo e acusa classe duplicada |
| Exclusões (`PROJECT_ALIGNMENT`) | `**/read/TrailingCommasTest.java`, `**/async/AsyncMissingValuesInArrayTest.java` e `**/async/AsyncMissingValuesInObjectTest.java` | São classes JUnit 4 `@RunWith(Parameterized)`. O `failing_tests` do próprio framework do Defects4J as lista como quebradas (`has no public constructor TestCase`), e o Defects4J nunca as roda. Só o JacksonCore tem entradas de classe inteira nesse arquivo; Databind, Xml, Gson e Time têm zero |
| Projeto-pai (`PROJECT_ALIGNMENT`) | `jackson-base` 2.10.0-SNAPSHOT vira 2.9.8, só no JacksonCore-24 | A versão de desenvolvimento de janeiro de 2019 não existe mais em repositório nenhum. A 2.9.8 é a última publicada antes do commit e dá o mesmo classpath de teste do `maven-build.xml` gerado pelo Defects4J (junit 4.12, hamcrest-core 1.3, Java 1.6). É o pai que o JacksonCore-25 já usa |
| Nível do Java | 1.6 em todos, sem ajuste | O Java 11 compila 1.6 |
| JUnit | Sem troca: 4.8.2, 4.11 ou 4.12, todos já JUnit 4 | O listener do Jaguar2 roda com qualquer um deles |
| Codificação | UTF-8, como nos outros projetos | |
| Pasta das fontes | `src/main/java` em todos | |
| Clone do histórico | `repos/jackson-core` | Os commits com bug existem no clone (conferido a cada coleta) |

As exclusões e a troca do pai só aparecem em `ajustes_pom_baseline` nos bugs 22 e 24. Os bugs 1 a 20 foram preparados antes desses ajustes existirem e não precisam ser refeitos: a conferência teria acusado qualquer classe a mais no Maven, então as três classes não existiam neles.

**Como os poms mudam ao longo do tempo (bugs elegíveis).** O Java e o JUnit vêm do `maven-build.xml` gerado pelo Defects4J, porque a partir do bug 6 o pom guarda o nível numa propriedade (`${javac.src.version}`) e o JUnit no projeto-pai:

| Bugs | Projeto-pai | Java | JUnit |
|---|---|---|---|
| 1, 2 | `oss-parent` 11 | 1.6 | 4.8.2 |
| 6 | `jackson-parent` 2.4 | 1.6 | 4.8.2 |
| 8 | `jackson-parent` 2.5 | 1.6 | 4.11 |
| 10 | `jackson-parent` 2.6.1 | 1.6 | 4.11 |
| 12 | `jackson-parent` 2.6.2 | 1.6 | 4.12 |
| 14 | `jackson-parent` 2.7 | 1.6 | 4.12 |
| 20 | `jackson-parent` 2.8 | 1.6 | 4.12 |
| 22 | `jackson-parent` 2.9 | 1.6 | 4.12 |
| 24 | `jackson-base` 2.10.0-SNAPSHOT (usado: 2.9.8) | 1.6 | 4.12 |
| 25 | `jackson-base` 2.9.8 | 1.6 | 4.12 |

**Coluna `java_pom`:** em `results/java-bugs.csv`, ela mostra `${javac.src.version}` nos bugs 6 a 22 e fica vazia no 24, porque o script só lê o valor literal do pom. O nível real é 1.6 em todos. Não afeta a execução, porque o ajuste de Java só vale para 1.3 a 1.5.

## 3. Problemas encontrados

| # | Sintoma | Causa | Solução | Efeito |
|---|---|---|---|---|
| 1 | `duplicate class: PackageVersion` no Maven | O Defects4J grava no checkout o `PackageVersion.java` que o Maven gera de novo a partir do `.java.in` | A cópia do Defects4J vira `.java.d4j` | Compila |
| 2 | 208 testes a mais no Maven (JacksonCore-22) | `TrailingCommasTest` é `Parameterized`, e o Defects4J não o roda (seção 2) | Mesma exclusão no pom | Mesmos testes |
| 3 | 40 testes a mais no Maven (JacksonCore-24, depois de resolvido o item 4) | Duas outras classes `Parameterized` na mesma lista do Defects4J | As três classes da lista, para o projeto todo | 580 testes nos dois lados |
| 4 | O Maven não monta o build (JacksonCore-24) | Pai `jackson-base:2.10.0-SNAPSHOT` não existe mais | Pai 2.9.8 (seção 2) | Mesmo classpath de teste do Defects4J |
| 5 | JacksonCore-25 não reproduz o bug | O teste que revela o bug (`NonStandardUnquotedNamesTest`) falha sozinho (`-Dtest=...`, com `ArrayIndexOutOfBoundsException`) e no Defects4J, mas passa na suíte completa do Maven. O Jackson reaproveita buffers entre testes da mesma JVM, e a ordem dos testes muda o caminho do código | Bug excluído, com o motivo (regra "Bug que o Maven não reproduz", §2 das regras; `EXCLUDED_BUGS` em `consolidate-results-java.py`) | 1 elegível fora, com status `excluido (execucao)` |
| 6 | JacksonCore-1 não ranqueado | As linhas do gabarito são os dois `if` de `TextBuffer.contentsAsDecimal()` (390 e 394) que a correção alterou. A linha seguinte a cada um chama `NumberInput.parseBigDecimal`, que lança a `NumberFormatException` do teste. O JaCoCo não marca o bloco que termina numa exceção, e o `if` está nesse bloco | C2 | 1 bug sem posição |
| 7 | JacksonCore-2 não ranqueado | **Causa nova.** A correção quase só **adiciona** linhas (chamadas a `_verifyRootSpace` em `ReaderBasedJsonParser` e `UTF8StreamJsonParser`). As únicas linhas que ela remove são um `if (i < 32) { _throwInvalidSpace(i); }` em `_skipWSOrEnd` (2575–2577), uma limpeza num caminho que o teste não percorre. Pela regra B, o gabarito fica só com essas linhas acessórias | C2 | 1 bug sem posição. Ponto para o orientador, junto com a B2 |

Os problemas 1 a 5 foram pegos pelas verificações do `prepare-bug-java.py`: nenhum virou resultado errado em silêncio.

## 4. Como reproduzir

Pré-requisitos: Docker aberto, as duas imagens, volume `sfl-d4j-work`, clone em `experiments/sfl/repos/jackson-core` (feito com `-c core.autocrlf=false`). Comandos no Git Bash.

**Inventário e triagem** (etapas 1 e 2):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/inventory && python collect-inventory-java.py --project JacksonCore --repo ../repos/jackson-core
```

**Preparação** (etapas 4 e 5). A lista é a dos elegíveis, sem o 25:

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && for b in 1 2 6 8 10 12 14 20 22 24; do python prepare-bug-java.py --project JacksonCore --bug $b > ../logs/prepare-jacksoncore-$b.txt 2>&1; echo "JacksonCore-$b: exit $?"; done
```

Esperado: `exit 0` em todos. Rodar o 25 dá `exit 4` (o Maven não falha no teste que o Defects4J falha).

**Ranking, janelas e consolidação** (etapas 6 e 7):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && for b in 1 2 6 8 10 12 14 20 22 24; do python run-bug-java.py --project JacksonCore --bug $b --jaguar-xml ../bugs/jacksoncore-$b/maven-jaguar/jaguar2.xml --repo ../repos/jackson-core > /dev/null 2>&1; echo "JacksonCore-$b: exit $?"; done; python consolidate-results-java.py --projects Csv Codec Jsoup Compress JacksonCore
```

Esperado: `exit 0` em todos, menos JacksonCore-1 e 2, com `exit 2` (C2).

## 5. Os bugs

**Fora antes da triagem. Só linhas adicionadas (B2), 10 bugs:** 3, 7, 9, 11, 13, 15, 19, 21, 23 e 26.

**Os 16 candidatos.** Idade: dias entre a última modificação real do arquivo do gabarito e o commit com bug; com mais de um arquivo, vale o mais antigo. Gabarito: arquivos e número de linhas. F: testes que falham na execução com o Jaguar2. Datas em UTC.

| Bug | Commit com bug | Gabarito | Idade (dias) | F | Executados | Situação |
|---|---|---|---|---|---|---|
| 1 | 2013-08-29 | `TextBuffer` (2) | 83,2 | 1 | 206 | Não ranqueado (C2) |
| 2 | 2013-09-19 | `UTF8StreamJsonParser` (3) | 0,0 | 2 | 214 | Não ranqueado (C2) |
| 4 | 2014-09-25 | `TextBuffer` (1) | 242,4 | | | Fora (cabe na de 9) |
| 5 | 2014-11-25 | `JsonPointer` (1) | 255,2 | | | Fora (cabe na de 9) |
| 6 | 2014-12-07 | `JsonPointer` (2) | 0,0 | 1 | 241 | Analisado |
| 8 | 2015-02-17 | `TextBuffer` (1) | 24,8 | 1 | 269 | Analisado |
| 10 | 2015-07-31 | `ByteQuadsCanonicalizer` (2) | 0,0 | 4 | 330 | Analisado |
| 12 | 2015-11-26 | `ReaderBasedJsonParser`, `UTF8StreamJsonParser` (6) | 0,0 | 1 | 342 | Analisado |
| 14 | 2016-02-27 | `IOContext` (3) | 72,8 | 1 | 344 | Analisado |
| 16 | 2016-06-30 | `JsonParserSequence` (6) | 928,8 | | | Fora (só na completa) |
| 17 | 2016-07-23 | `UTF8JsonGenerator` (3) | 150,9 | | | Fora (cabe na de 6) |
| 18 | 2016-08-19 | `UTF8JsonGenerator`, `WriterBasedJsonGenerator` (8) | 178,6 | | | Fora (cabe na de 6) |
| 20 | 2016-09-01 | `JsonGenerator` (1) | 41,3 | 2 | 384 | Analisado |
| 22 | 2017-06-03 | `FilteringParserDelegate` (3) | 0,1 | 12 | 479 | Analisado |
| 24 | 2019-01-16 | `ParserBase`, `ParserMinimalBase` (8) | 78,1 | 8 | 580 | Analisado |
| 25 | 2019-01-17 | `ReaderBasedJsonParser` (1) | 57,0 | | | Excluído (execução) |

Nos 11 elegíveis, a idade tem mediana de 24,8 dias, com máximo de 83,2; 5 têm menos de 1 dia. Os 5 não elegíveis têm idade de 150,9 dias ou mais.

**Idade 0,0 tem causas diferentes.** No JacksonCore-6, 10 e 12, o próprio commit com bug modificou o arquivo do gabarito. No JacksonCore-2, a última modificação veio 11 segundos antes do commit com bug; no JacksonCore-22 (0,1), 3 horas antes.

**História reescrita (A5):** não se aplica. Nenhum dos 6.009 commits do clone tem data de autor mais de 30 dias antes da data de commit; só 80 têm as duas datas diferentes.

## 6. Resultados

### Posição do bug por janela (Ochiai, posição média)

| Bug | Completa | 12 m | 9 m | 6 m | 3 m | Linhas, completa → 3 m | EXAM, completa → 3 m |
|---|---|---|---|---|---|---|---|
| 6 | 29 | 29 | 29 | **15** | 15 | 39 → 25 | 74,4% → 38,5% |
| 8 | 7 | 7 | 7 | **1** | 1 | 22 → 16 | 31,8% → 4,5% |
| 10 | 12,5 | 12,5 | 12,5 | 12,5 | 12,5 | 687 → 509 | 1,8% → 1,8% |
| 12 | 6 | 6 | 6 | 6 | **3** | 262 → 135 | 2,3% → 1,1% |
| 14 | 1 | 1 | 1 | 1 | 1 | 28 → 12 | 3,6% → 3,6% |
| 20 | 1 | 1 | 1 | 1 | 1 | 84 → 48 | 1,2% → 1,2% |
| 22 | 127 | **125** | **122** | 122 | **118** | 1001 → 717 | 12,7% → 11,8% |
| 24 | 4,5 | 4,5 | 4,5 | 4,5 | 4,5 | 626 → 326 | 0,7% → 0,7% |

### Efeito por janela (soma dos 8 bugs, 2.749 linhas na execução completa)

| Janela | Linhas mantidas | Sobem (Ochiai e Jaccard) | Sobem (Tarantula) |
|---|---|---|---|
| 12 meses | 87,6% | 1 | 0 |
| 9 meses | 85,9% | 1 | 0 |
| 6 meses | 81,2% | 3 | 2 |
| 3 meses | 65,0% | 4 | 3 |

Na janela de 3 meses, a fração de linhas mantidas por bug vai de 43% (JacksonCore-14) a 74% (JacksonCore-10), com mediana de 61%: **a janela remove linhas em todos os 8 bugs**. No Compress, ela não removia nada em 14 de 25. As três regras de empate dão os mesmos 4 bugs que sobem (Ochiai).

### Execução completa × 3 meses (posição média)

| | Ochiai, completa | Ochiai, 3 m | Tarantula, completa | Tarantula, 3 m | Jaccard, completa | Jaccard, 3 m |
|---|---|---|---|---|---|---|
| Posição mediana | 6,5 | 3,75 | 7 | 5 | 6,5 | 3,75 |
| Top-1 | 2 | 3 | 2 | 3 | 2 | 3 |
| Top-5 | 3 | 5 | 2 | 4 | 3 | 5 |
| Top-10 | 5 | 5 | 6 | 6 | 5 | 5 |
| Top-20 | 6 | 7 | 6 | 7 | 6 | 7 |
| Top-30 | 7 | 7 | 8 | 8 | 7 | 7 |
| EXAM mediano | 2,9% | 2,7% | 2,9% | 2,5% | 2,9% | 2,7% |
| EXAM médio | 16,1% | 7,9% | 14,9% | 6,8% | 16,0% | 7,9% |

**A queda do EXAM médio vem de dois bugs com rankings pequenos.** O JacksonCore-6 (39 linhas) vai de 74,4% a 38,5%, e o JacksonCore-8 (22 linhas) de 31,8% a 4,5%. O EXAM mediano quase não muda. Com só 8 bugs, cada um pesa 12,5% nos Top-n.

### Fórmulas

As fórmulas dão posições diferentes em 3 bugs, todos com F ≥ 4. **Ao contrário do Compress, o Ochiai não é sempre o melhor:** no JacksonCore-22, o Tarantula põe o defeito em 7º, e o Ochiai em 127º.

| Bug | F | Ochiai | Tarantula | Jaccard |
|---|---|---|---|---|
| 10 | 4 | 12,5 | 25,5 | 12,5 |
| 22 | 12 | 127 → 118 | 7 | 123 → 114 |
| 24 | 8 | 4,5 | 9 | 4,5 |

(Completa → 3 meses; um só valor quando a janela não muda a posição.) No outro bug com F ≥ 2 (JacksonCore-20, F=2), as três coincidem. F nos 8 analisados: 4 bugs com 1 teste, 1 com 2, 1 com 4, 1 com 8 e 1 com 12.

**Por que o JacksonCore-22 se separa.** Cada linha do gabarito é executada só por parte dos 12 testes que falham. A linha 417 é executada por 2 deles e por nenhum teste que passa: o Tarantula dá a nota máxima (1,0), e o Ochiai dá 0,41, porque desconta os 10 testes que falham sem passar por ela. A melhor linha do gabarito no Ochiai é a 717 (8 dos 12 que falham, 4 que passam), com 0,64. É o padrão esperado quando um bug tem mais de um modo de falhar.

### Sensibilidade à exclusão de testes

Não se aplica: as únicas exclusões são as do próprio benchmark.

## 7. Leitura

**O que sai na janela de 3 meses:**

| Bug | O que mais sai | Linhas que saem |
|---|---|---|
| JacksonCore-6 | `NumberInput` (14) | 14 de 39 |
| JacksonCore-8 | `BufferRecycler` (6) | 6 de 22 |
| JacksonCore-12 | `CharsToNameCanonicalizer` (54), `JsonFactory` (23), `JsonReadContext` (20) | 127 de 262 |
| JacksonCore-22 | `WriterBasedJsonGenerator` (151), `CharsToNameCanonicalizer` (67), `GeneratorBase` (14) | 284 de 1001 |

**O efeito aparece cedo em dois bugs.** No JacksonCore-6 e no JacksonCore-8, a posição já muda na janela de 6 meses e não muda mais na de 3: os arquivos que saem (`NumberInput`, `BufferRecycler`) foram modificados entre 6 e 9 meses antes do bug. No JacksonCore-12, só na de 3. O JacksonCore-22 sobe aos poucos, em todas as janelas.

**O ganho não é proporcional às linhas removidas.** O JacksonCore-24 perde 300 linhas (de 626) e o JacksonCore-10 perde 178 sem mudar de posição: as linhas que saem estavam atrás do defeito. O JacksonCore-8 perde 6 e vira o 1º.

**Os rankings pequenos são os que mais ganham.** No JacksonCore-6, o defeito empata no Ochiai com outras 20 linhas, entre a 19ª e a 39ª posição, e 18 linhas ficam à frente. A janela tira 14 dessas 18 (todas de `NumberInput`), e o empate passa a ocupar da 5ª à 25ª posição. A janela não desfaz o empate; ela remove concorrentes que estavam acima dele.

**Comentários contam como modificação real (A4).** Nenhum elegível depende só de commits de comentário: em todos, pelo menos uma modificação do arquivo do gabarito na janela de 3 meses altera código. Usei a mesma verificação automática do Jsoup e do Compress (linhas que começam com `*`, `/*` ou `//`), com o diff contra o primeiro pai e ignorando espaços. Sem o primeiro pai, dois casos pareciam só de comentário por engano: o JacksonCore-14 (`IOContext`, commit de merge `54340b63`) e o JacksonCore-24 (`ParserMinimalBase`, merge `0337c1ff`). Os dois alteram código. O efeito da regra A4 nos arquivos que **saem** das janelas não foi conferido bug a bug.

Isso é observação sobre um projeto: a comparação com os demais fica para a análise conjunta.

## 8. Limitações específicas

- **Só linhas adicionadas (B2):** 10 dos 26 bugs (38%). No Compress eram 26%, no Csv 44% e no Jsoup 47%.
- **Gabarito com linhas acessórias (JacksonCore-2):** quando a correção quase só adiciona linhas, a regra B pode escolher linhas que não têm relação com a falha (seção 3, item 7).
- **Limitações do JaCoCo:** JacksonCore-1 sem posição por bloco que termina em exceção (seção 3, item 6).
- **Testes dependentes da ordem:** JacksonCore-25 excluído (seção 3, item 5). Nos outros bugs, a ordem do surefire pode deixar o espectro levemente diferente do que o Defects4J produziria. Os totais de testes e de falhas coincidem com a referência em todos.
- **Pai trocado no JacksonCore-24:** o build usa o `jackson-base` 2.9.8 no lugar do 2.10.0-SNAPSHOT. O classpath de teste é o mesmo do Defects4J; plugins e configurações de build do pai podem diferir, sem efeito nos testes executados nem nas falhas.
- **Maven em vez do processo padronizado do Defects4J:** verificado em cada bug (mesmos testes e mesmas falhas).
- **Poucos bugs:** 8 analisados. Cada bug muda 12,5 pontos percentuais nos Top-n.
- **Idade baixa do gabarito:** 5 dos 11 elegíveis têm menos de 1 dia. A escolha do commit com bug pelo benchmark pode favorecer a H1. A discutir com o orientador.

## 9. Arquivos

| O quê | Onde (em `experiments/sfl/`) |
|---|---|
| Entradas do inventário | `inventory/jacksoncore-query.csv`, `jacksoncore-git.csv`, `patches/JacksonCore/` |
| Inventário, histórico e triagem | `inventory/jacksoncore-inventory.csv`, `jacksoncore-file-history.csv`, `jacksoncore-triage.csv` |
| Scripts | `inventory/collect-inventory-java.py`, `build-bug-inventory.py`; `tool/prepare-bug-java.py`, `run-bug-java.py`, `consolidate-results-java.py` |
| Preparação por bug | `bugs/jacksoncore-<n>/` (`prepare-summary.json`, `logs/`, `maven/`, `maven-baseline-reports/`, `maven-jaguar/`) |
| Log do lote | `logs/prepare-jacksoncore-<n>.txt` |
| Resultado por bug | `results/jacksoncore-<n>-results.csv`, `-ranking.csv`, `-status.json` |
| Tabelas consolidadas | `results/java-bugs.csv`, `java-results.csv` |
