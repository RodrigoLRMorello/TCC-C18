# Projeto Compress (commons-compress): SFL com janelas temporais (Java)

Documento do projeto, escrito em 2026-11-09 a partir das tabelas consolidadas (`results/java-*.csv`), no mesmo formato de `csv-project-pt-br.md`, `codec-project-pt-br.md` e `jsoup-project-pt-br.md`. Registra como o projeto foi configurado, o que deu errado, como reproduzir e o que resultou. As regras citadas (A, B, C) estão em `sfl-experiment-rules-pt-br.md`.

## 1. Resumo

| | |
|---|---|
| Bugs no Defects4J v3.0.1 | 47 |
| Só linhas adicionadas (B2) | 12 |
| Com gabarito (candidatos) | 35 |
| Elegíveis (gabarito na janela de 3 meses) | 27 |
| **Analisados** | **25** |
| Fora depois da triagem | Compress-12 e 32 (não ranqueados, C2) |
| Testes executados por bug | 84 a 899 |
| Testes excluídos por nós | Os que o próprio Defects4J não roda (seção 2) |
| Tempo de preparação por bug | 30 a 100 s nos bugs cronometrados |

**Na janela de 3 meses (Ochiai, posição média), 4 dos 25 bugs sobem e o ranking mantém 86,2% das linhas.** Os ganhos vão de 12 a 33 posições. Nenhum bug piora, porque a janela só remove concorrentes.

## 2. Configuração

Vale tudo o que está em `csv-project-pt-br.md` e `codec-project-pt-br.md` (seção 2): as mesmas imagens, Jaguar2 0.0.2, JaCoCo 0.8.7 e surefire 2.22.2 no pom com o Jaguar2. O que é próprio do Compress:

| Item | Valor | Por quê |
|---|---|---|
| Codificação (`PROJECT_ALIGNMENT`) | ISO-8859-1, no lugar do UTF-8 usado nos outros projetos | O build gerado pelo Defects4J compila o Compress como ISO-8859-1, e há fontes de teste antigos que não são UTF-8 válido |
| Exclusões (`PROJECT_ALIGNMENT`) | `**/*Abstract*Test.java`, `**/*Tests.java` e `**/archivers/sevenz/SevenZNativeHeapTest.java`, antes da referência | O `Compress.build.xml` deixa de fora os dois primeiros padrões de nome e exclui o terceiro; o surefire rodaria todos |
| Nível do Java | 1.4 vira 1.6 em 4 elegíveis (2, 4, 6 e 8); 1.5 vira 1.6 em 13; 1.6 é mantido em 3 (37, 38 e 39); 1.7 é mantido em 7 (40 em diante) | O Java 11 não compila abaixo de 1.6 |
| JUnit | 3.8.2 vira 4.12 nos bugs 2, 4, 6 e 8, **só na cópia com o Jaguar2** | O listener do Jaguar2 é do JUnit 4, e o JUnit 4 roda testes do JUnit 3 |
| Pasta das fontes | `src/main/java` em todos | |
| Clone do histórico | `repos/commons-compress` | Os commits com bug existem no clone (conferido a cada coleta) |

**Como os poms mudam ao longo do tempo (bugs elegíveis):**

| Bugs | Projeto-pai | Java do pom | JUnit |
|---|---|---|---|
| 2, 4 | 11 | 1.4 | 3.8.2 |
| 6 | 12 | 1.4 | 3.8.2 |
| 8 | 15 | 1.4 | 3.8.2 |
| 9 | 22 | 1.5 | 4.8.2 |
| 12, 14 | 23 | 1.5 | 4.10 |
| 15, 17 | 24 | 1.5 | 4.10 |
| 20, 21 | 32 | 1.5 | 4.11 |
| 24, 27, 28 | 33 | 1.5 | 4.11 |
| 31, 32 | 37 | 1.5 | 4.12 |
| 35 | 39 | 1.5 | 4.12 |
| 37, 38, 39 | 39 | 1.6 | 4.12 |
| 40 | 40 | 1.7 | 4.12 |
| 41 | 41 | 1.7 | 4.12 |
| 42, 43, 45, 46 | 42 | 1.7 | 4.12 |
| 47 | 43 | 1.7 | 4.12 |

## 3. Problemas encontrados

| # | Sintoma | Causa | Solução | Efeito |
|---|---|---|---|---|
| 1 | `ArchiveReadTests` falha só no Maven (Compress-21) | Os padrões de nome do Defects4J não pegam `*Tests.java`; o surefire pega | Mesma exclusão no pom | Mesmas falhas do Defects4J |
| 2 | 5 testes a mais no Maven (Compress-47) | O Defects4J exclui `*Abstract*Test` e `SevenZNativeHeapTest` | Mesmas exclusões no pom | Mesmos testes |
| 3 | 1 teste "faltando" no Maven (Compress-47) | `ZCompressorInputStreamTest` desiste com `Assume` no Java 9 ou mais: o Defects4J lista como executado, o surefire como pulado, e o relatório não o distingue de um `@Ignore` | Teste pulado no Maven fica fora da comparação | Comparação correta. O Jaguar2 também não o conta |
| 4 | Jaguar2 conta mais testes que a referência (Compress-21, F=8 P=418 contra P=394) | **Erro do script:** a conferência contava nomes distintos, e há casos com o mesmo nome (`LongPathTest::testArchive`, 25 vezes) | A conferência passa a contar execuções | Totais iguais. Os 52 bugs já preparados de Csv, Codec e Jsoup deram os mesmos totais com o código novo |
| 5 | Maven não compila os testes (Compress-8) | `unmappable character (0xB1) for encoding UTF-8` em fontes antigos | ISO-8859-1, como o Defects4J | Compila |
| 6 | Compress-12 não ranqueado | A linha do gabarito (`currEntry = new TarArchiveEntry(headerBuf);`) lança a `IllegalArgumentException` do teste, e o JaCoCo não marca linhas que lançam exceção | C2 | 1 bug sem posição |
| 7 | Compress-32 não ranqueado | A linha 501 (`setGroupId(Integer.parseInt(val))`) lança `NumberFormatException`; a 505 nem é alcançada. As linhas 498 e 500 aparecem no Jaguar2, a 501 não | C2 | 1 bug sem posição |

Os problemas 1 a 5 foram pegos pelas verificações do `prepare-bug-java.py`: nenhum virou resultado errado em silêncio.

**Caminhos longos no Windows:** os relatórios do surefire têm nomes longos neste projeto. Numa pasta de saída com caminho muito comprido, a cópia falha por passar do limite de 260 caracteres. Em `experiments/sfl/bugs/`, o caminho cabe.

## 4. Como reproduzir

Pré-requisitos: Docker aberto, as duas imagens, volume `sfl-d4j-work`, clone em `experiments/sfl/repos/commons-compress` (feito com `-c core.autocrlf=false`). Comandos no Git Bash.

**Inventário e triagem** (etapas 1 e 2):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/inventory && python collect-inventory-java.py --project Compress --repo ../repos/commons-compress
```

**Preparação** (etapas 4 e 5). A lista é a dos elegíveis:

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && for b in 2 4 6 8 9 12 14 15 17 20 21 24 27 28 31 32 35 37 38 39 40 41 42 43 45 46 47; do python prepare-bug-java.py --project Compress --bug $b > ../logs/prepare-compress-$b.txt 2>&1; echo "Compress-$b: exit $?"; done
```

Esperado: `exit 0` em todos.

**Ranking, janelas e consolidação** (etapas 6 e 7):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && for b in 2 4 6 8 9 12 14 15 17 20 21 24 27 28 31 32 35 37 38 39 40 41 42 43 45 46 47; do python run-bug-java.py --project Compress --bug $b --jaguar-xml ../bugs/compress-$b/maven-jaguar/jaguar2.xml --repo ../repos/commons-compress > /dev/null 2>&1; echo "Compress-$b: exit $?"; done; python consolidate-results-java.py --projects Csv Codec Jsoup Compress
```

Esperado: `exit 0` em todos, menos Compress-12 e 32, com `exit 2` (C2).

## 5. Os bugs

**Fora antes da triagem. Só linhas adicionadas (B2), 12 bugs:** 1, 3, 11, 13, 18, 25, 26, 29, 30, 33, 36 e 44.

**Os 35 candidatos.** Idade: dias entre a última modificação real do arquivo do gabarito e o commit com bug; com mais de um arquivo, vale o mais antigo. Gabarito: arquivos e número de linhas. F: testes que falham na execução com o Jaguar2. Datas em UTC.

| Bug | Commit com bug | Gabarito | Idade (dias) | F | Executados | Situação |
|---|---|---|---|---|---|---|
| 2 | 2009-03-30 | `ArArchiveInputStream` (7) | 0,0 | 1 | 84 | Analisado |
| 4 | 2009-04-22 | `CpioArchiveOutputStream`, `TarArchiveOutputStream`, `ZipArchiveOutputStream` (3) | 0,0 | 10 | 120 | Analisado |
| 5 | 2009-10-20 | `ZipArchiveInputStream` (2) | 175,6 | | | Fora (cabe na de 6) |
| 6 | 2009-12-13 | `ZipArchiveEntry` (3) | 0,1 | 1 | 149 | Analisado |
| 7 | 2010-05-13 | `TarUtils` (2) | 383,0 | | | Fora (só na completa) |
| 8 | 2010-06-01 | `TarUtils` (10) | 15,1 | 1 | 194 | Analisado |
| 9 | 2011-10-23 | `TarArchiveOutputStream` (1) | 77,8 | 1 | 241 | Analisado |
| 10 | 2011-12-05 | `ZipFile` (2) | 106,4 | | | Fora (cabe na de 6) |
| 12 | 2012-02-23 | `TarArchiveInputStream` (1) | 76,5 | 1 | 282 | Não ranqueado (C2) |
| 14 | 2012-02-28 | `TarUtils` (8) | 5,4 | 1 | 286 | Analisado |
| 15 | 2012-05-24 | `ZipArchiveEntry` (5) | 52,8 | 1 | 314 | Analisado |
| 16 | 2012-07-07 | `ArchiveStreamFactory` (1) | 159,3 | | | Fora (cabe na de 6) |
| 17 | 2012-07-16 | `TarUtils` (1) | 9,8 | 1 | 317 | Analisado |
| 19 | 2013-05-26 | `Zip64ExtendedInformationExtraField` (1) | 140,9 | | | Fora (cabe na de 6) |
| 20 | 2013-08-08 | `CpioArchiveInputStream` (6) | 1,1 | 1 | 364 | Analisado |
| 21 | 2013-12-20 | `SevenZOutputFile` (3) | 12,6 | 8 | 426 | Analisado |
| 22 | 2014-01-20 | `BZip2CompressorInputStream` (17) | 165,6 | | | Fora (cabe na de 6) |
| 23 | 2014-01-20 | `Coders` (1) | 97,1 | | | Fora (cabe na de 6) |
| 24 | 2014-02-20 | `TarUtils` (8) | 62,0 | 1 | 434 | Analisado |
| 27 | 2014-04-18 | `TarUtils` (4) | 56,4 | 1 | 472 | Analisado |
| 28 | 2014-04-19 | `TarArchiveInputStream` (1) | 5,9 | 1 | 473 | Analisado |
| 31 | 2015-02-20 | `TarUtils` (3) | 6,9 | 2 | 545 | Analisado |
| 32 | 2015-05-06 | `TarArchiveInputStream` (2) | 78,2 | 1 | 554 | Não ranqueado (C2) |
| 34 | 2015-08-18 | `X7875_NewUnix` (1) | 604,4 | | | Fora (só na completa) |
| 35 | 2016-02-05 | `TarUtils` (6) | 5,3 | 1 | 560 | Analisado |
| 37 | 2016-05-16 | `TarArchiveInputStream` (1) | 36,9 | 1 | 568 | Analisado |
| 38 | 2016-05-20 | `TarArchiveEntry` (1) | 41,0 | 1 | 569 | Analisado |
| 39 | 2016-06-07 | `ArchiveUtils` (1) | 42,8 | 1 | 571 | Analisado |
| 40 | 2016-06-27 | `BitInputStream` (1) | 78,7 | 2 | 579 | Analisado |
| 41 | 2016-12-09 | `ZipArchiveInputStream` (1) | 63,2 | 2 | 611 | Analisado |
| 42 | 2017-01-14 | `ZipArchiveEntry` (1) | 25,0 | 1 | 642 | Analisado |
| 43 | 2017-05-22 | `ZipArchiveOutputStream` (5) | 0,0 | 1 | 794 | Analisado |
| 45 | 2017-06-17 | `TarUtils` (1) | 0,0 | 1 | 829 | Analisado |
| 46 | 2017-07-04 | `X5455_ExtendedTimestamp` (2) | 9,6 | 1 | 834 | Analisado |
| 47 | 2018-01-13 | `ZipArchiveInputStream` (1) | 3,9 | 1 | 899 | Analisado |

Nos 27 elegíveis, a idade tem mediana de 12,6 dias, com máximo de 78,7; 5 têm menos de 1 dia. Os 8 não elegíveis têm idade de 97,1 dias ou mais.

**Idade 0,0 tem causas diferentes.** No Compress-4 e no Compress-45, o próprio commit com bug modificou o arquivo do gabarito. No Compress-2 e no Compress-43, a última modificação veio 9 e 35 minutos antes do commit com bug.

**História reescrita (A5):** não se aplica. O caso mais próximo são 6 commits em 2021 com data de autor 3 meses ou mais anterior à de commit, depois de todos os bugs.

## 6. Resultados

### Posição do bug por janela (Ochiai, posição média)

| Bug | Completa | 12 m | 9 m | 6 m | 3 m | Linhas, completa → 3 m | EXAM, completa → 3 m |
|---|---|---|---|---|---|---|---|
| 2 | 21,5 | 21,5 | 21,5 | 21,5 | 21,5 | 179 → 179 | 12,0% → 12,0% |
| 4 | 264 | 264 | 264 | 264 | 264 | 523 → 523 | 50,5% → 50,5% |
| 6 | 3,5 | 3,5 | 3,5 | 3,5 | 3,5 | 14 → 14 | 25,0% → 25,0% |
| 8 | 3,5 | 3,5 | 3,5 | 3,5 | 3,5 | 6 → 6 | 58,3% → 58,3% |
| 9 | 28 | 28 | 28 | 28 | 28 | 219 → 219 | 12,8% → 12,8% |
| 14 | 144,5 | 144,5 | 144,5 | 144,5 | 144,5 | 181 → 178 | 79,8% → 79,8% |
| 15 | 1 | 1 | 1 | 1 | 1 | 38 → 38 | 2,6% → 2,6% |
| 17 | 85 | 85 | 85 | 85 | **52** | 135 → 79 | 63,0% → 38,5% |
| 20 | 48,5 | 48,5 | 48,5 | 48,5 | 48,5 | 188 → 164 | 25,8% → 25,8% |
| 21 | 41,5 | 41,5 | 41,5 | 41,5 | 41,5 | 756 → 743 | 5,5% → 5,5% |
| 24 | 1,5 | 1,5 | 1,5 | 1,5 | 1,5 | 15 → 15 | 10,0% → 10,0% |
| 27 | 1,5 | 1,5 | 1,5 | 1,5 | 1,5 | 25 → 25 | 6,0% → 6,0% |
| 28 | 22,5 | 22,5 | 22,5 | 22,5 | **10,5** | 240 → 135 | 9,4% → 4,4% |
| 31 | 1 | 1 | 1 | 1 | 1 | 221 → 186 | 0,5% → 0,5% |
| 35 | 70 | **62** | **61** | 61 | **47** | 273 → 208 | 25,6% → 17,2% |
| 37 | 22,5 | 22,5 | 22,5 | 22,5 | 22,5 | 237 → 237 | 9,5% → 9,5% |
| 38 | 109 | 109 | 109 | 109 | 109 | 237 → 237 | 46,0% → 46,0% |
| 39 | 6 | 6 | 6 | 6 | 6 | 11 → 11 | 54,5% → 54,5% |
| 40 | 11 | 11 | 11 | 11 | 11 | 22 → 22 | 50,0% → 50,0% |
| 41 | 3 | 3 | 3 | 3 | 3 | 459 → 240 | 0,7% → 0,7% |
| 42 | 1 | 1 | 1 | 1 | 1 | 347 → 319 | 0,3% → 0,3% |
| 43 | 149 | **146** | 146 | 146 | **133** | 813 → 649 | 18,3% → 16,4% |
| 45 | 22,5 | 22,5 | 22,5 | 22,5 | 22,5 | 77 → 77 | 29,2% → 29,2% |
| 46 | 3,5 | 3,5 | 3,5 | 3,5 | 3,5 | 16 → 16 | 21,9% → 21,9% |
| 47 | 2,5 | 2,5 | 2,5 | 2,5 | 2,5 | 100 → 76 | 2,5% → 2,5% |

### Efeito por janela (soma dos 25 bugs, 5.332 linhas na execução completa)

| Janela | Linhas mantidas | Sobem (Ochiai) | Sobem (Tarantula e Jaccard) |
|---|---|---|---|
| 12 meses | 97,5% | 2 | 2 |
| 9 meses | 96,8% | 2 | 2 |
| 6 meses | 93,9% | 2 | 3 |
| 3 meses | 86,2% | 4 | 5 |

Na janela de 3 meses, a fração de linhas mantidas por bug vai de 52% a 100% (mediana de 100%): em mais da metade dos bugs, a janela não remove nada. As três regras de empate dão o mesmo número de bugs que sobem (4, Ochiai).

### Execução completa × 3 meses (posição média)

| | Ochiai, completa | Ochiai, 3 m | Tarantula, completa | Tarantula, 3 m | Jaccard, completa | Jaccard, 3 m |
|---|---|---|---|---|---|---|
| Posição mediana | 21,5 | 11 | 21,5 | 11 | 21,5 | 11 |
| Top-1 | 3 | 3 | 2 | 2 | 3 | 3 |
| Top-5 | 10 | 10 | 9 | 10 | 9 | 10 |
| Top-10 | 11 | 11 | 11 | 11 | 11 | 11 |
| Top-20 | 12 | 13 | 12 | 13 | 12 | 13 |
| Top-30 | 17 | 17 | 17 | 17 | 17 | 17 |
| EXAM mediano | 18,3% | 16,4% | 18,3% | 16,4% | 18,3% | 16,4% |
| EXAM médio | 24,8% | 23,2% | 26,0% | 24,3% | 24,9% | 23,2% |

**A queda da mediana é enganosa.** Ela vem de um único bug: o Compress-28 passa de 22,5 para 10,5 e atravessa o meio da lista. Os Top-n quase não mudam, e só 4 dos 25 bugs sobem.

### Fórmulas

As fórmulas dão posições diferentes em 4 bugs, todos com F ≥ 2. O Ochiai fica igual ou melhor que as outras duas.

| Bug | F | Ochiai | Tarantula | Jaccard |
|---|---|---|---|---|
| 4 | 10 | 264 | 380 | 267,5 |
| 21 | 8 | 41,5 | 73 | 41,5 |
| 31 | 2 | 1 | 4,5 | 1 |
| 41 | 2 | 3 | 10 → 3 | 10 → 3 |

(Completa → 3 meses; um só valor quando a janela não muda a posição.) No outro bug com F ≥ 2 (Compress-40), as três coincidem. F: 20 bugs com 1 teste, 3 com 2, 1 com 8 e 1 com 10.

No Compress-41, o Ochiai já tinha o defeito em 3º. Com Tarantula e Jaccard, ele estava em 10º, sobe a 6º na janela de 6 meses e a 3º na de 3 meses (459 → 345 → 240 linhas).

### Sensibilidade à exclusão de testes

Não se aplica: as únicas exclusões são as do próprio benchmark.

## 7. Leitura

**O que sai na janela de 3 meses:**

| Bug | O que mais sai | Linhas que saem |
|---|---|---|
| Compress-17 | `TarBuffer` (45), `ZipEncodingHelper` (6), `ArchiveInputStream` (3) | 56 de 135 |
| Compress-28 | `TarArchiveEntry` (78), `ArchiveUtils` (11), `ArchiveInputStream` (8) | 105 de 240 |
| Compress-35 | `IOUtils` (12), `ArchiveUtils` (10), `ZipLong` (9) | 65 de 273 |
| Compress-41 | `ZipArchiveEntry` (59), `ExtraFieldUtils` (37), `ZipUtil` (31) | 219 de 459 |
| Compress-43 | `StreamCompressor` (53), `GeneralPurposeBit` (32), `ZipUtil` (29) | 164 de 813 |

**O efeito aparece na janela de 3 meses.** Em 17 e 28, a posição só muda nela. Esses arquivos foram modificados entre 3 e 6 meses antes do bug, então as janelas maiores ainda os mantêm.

**O ganho não é proporcional às linhas removidas.** O Compress-41 perde 219 linhas e o defeito fica em 3º com Ochiai, porque elas estavam abaixo dele. O Compress-28 perde 105 e sobe 12 posições.

**Em 14 bugs a janela de 3 meses não remove nada:** todos os arquivos do ranking foram modificados no período. No Compress-8 e no Compress-39, com 6 e 11 linhas, o ranking só tem o arquivo do gabarito, que está na janela por definição. O filtro por arquivo não separa linhas dentro do mesmo arquivo.

**Comentários contam como modificação real (A4).** Nenhum elegível depende só de commits de comentário, segundo a mesma verificação automática usada no Jsoup (linhas que começam com `*`, `/*` ou `//`). O efeito da regra A4 nos arquivos que **saem** das janelas não foi conferido bug a bug.

Isso é observação sobre um projeto: a comparação com os demais fica para a análise conjunta.

## 8. Limitações específicas

- **Só linhas adicionadas (B2):** 12 dos 47 bugs (26%).
- **Limitações do JaCoCo:** 2 dos 27 elegíveis sem posição (seção 3, itens 6 e 7), ambos por linha que lança exceção.
- **JUnit trocado nos bugs 2, 4, 6 e 8:** o espectro vem do JUnit 4.12, e não do 3.8.2 do projeto. Os totais de testes e de falhas coincidem com a referência.
- **Maven em vez do processo padronizado do Defects4J:** verificado em cada bug (mesmos testes e mesmas falhas). Os níveis de Java 1.4 e 1.5 foram compilados como 1.6.
- **Teste com `Assume` no Compress-47:** o Defects4J considera `ZCompressorInputStreamTest` executado, e o Maven e o Jaguar2 não. Não afeta o ranking, porque o teste para antes de chegar ao código de produção.
- **Idade baixa do gabarito:** 5 dos 27 elegíveis têm menos de 1 dia. A escolha do commit com bug pelo benchmark pode favorecer a H1. A discutir com o orientador.

## 9. Arquivos

| O quê | Onde (em `experiments/sfl/`) |
|---|---|
| Entradas do inventário | `inventory/compress-query.csv`, `compress-git.csv`, `patches/Compress/` |
| Inventário, histórico e triagem | `inventory/compress-inventory.csv`, `compress-file-history.csv`, `compress-triage.csv` |
| Scripts | `inventory/collect-inventory-java.py`, `build-bug-inventory.py`; `tool/prepare-bug-java.py`, `run-bug-java.py`, `consolidate-results-java.py` |
| Preparação por bug | `bugs/compress-<n>/` (`prepare-summary.json`, `logs/`, `maven/`, `maven-baseline-reports/`, `maven-jaguar/`) |
| Log do lote | `logs/prepare-compress-<n>.txt` |
| Resultado por bug | `results/compress-<n>-results.csv`, `-ranking.csv`, `-status.json` |
| Tabelas consolidadas | `results/java-bugs.csv`, `java-results.csv` |
