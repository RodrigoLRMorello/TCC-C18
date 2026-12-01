# Projeto Codec (commons-codec): SFL com janelas temporais (Java)

Documento do projeto, escrito em 2026-11-09 a partir das tabelas consolidadas (`results/java-*.csv`), no mesmo formato de `csv-project-pt-br.md`. Registra como o projeto foi configurado, o que deu errado, como reproduzir e o que resultou. As regras citadas (A, B, C) estão em `sfl-experiment-rules-pt-br.md`.

## 1. Resumo

| | |
|---|---|
| Bugs no Defects4J v3.0.1 | 18 |
| Com gabarito (candidatos) | 16 |
| Elegíveis (gabarito na janela de 3 meses) | 7 |
| **Analisados** | **6** |
| Fora depois da triagem | Codec-16 (não ranqueado, C2) |
| Testes executados por bug | 224 a 842 |
| Testes excluídos por nós | `PhoneticEngineTest`, que o próprio Defects4J exclui (seção 2) |
| Tempo de preparação por bug | Cerca de 1 minuto (não cronometrado bug a bug) |

**Na janela de 3 meses (Ochiai, posição média), 2 dos 6 bugs sobem e o ranking mantém 88,5% das linhas.** Os ganhos são grandes: 21 posições no Codec-2 e 5 no Codec-18, que chega à 1ª posição. Nenhum bug piora, porque a janela só remove concorrentes.

## 2. Configuração

Vale tudo o que está em `csv-project-pt-br.md` (seção 2): as mesmas imagens, Jaguar2 0.0.2, JaCoCo 0.8.7 e surefire 2.22.2. O que o Codec acrescentou:

| Item | Valor | Por quê |
|---|---|---|
| Locale no contêiner do Defects4J | `LC_ALL=C.UTF-8` | Os testes têm caracteres acentuados em UTF-8; sem locale, o Java 11 lê os fontes como ASCII e não compila |
| Codificação no Maven | `-Dcommons.encoding=UTF-8 -Dproject.build.sourceEncoding=UTF-8` | Os poms antigos declaram ISO-8859-1, mas os fontes estão em UTF-8 |
| Nível do Java no pom | 1.4 vira 1.6 nos bugs 2, 8, 9 e 10; 1.6 é mantido nos bugs 15, 16 e 18 | O Java 11 não compila abaixo de 1.6 |
| JUnit | 3.8 vira 4.12 nos bugs 2, 8, 9 e 10, **só na cópia com o Jaguar2** | O listener do Jaguar2 é do JUnit 4, e o JUnit 4 roda testes do JUnit 3. A referência usa o JUnit original, e os totais precisam coincidir |
| surefire | Fixado em 2.22.2 **no pom com o Jaguar2** | Os poms antigos fixam o 2.4.3 de um jeito que a opção de linha de comando não alcança |
| `commons-lang3` (`PROJECT_ALIGNMENT`) | 3.3.2 e 3.4 viram 3.8.1 nos bugs 15, 16 e 18, antes da referência | As versões antigas dão `NullPointerException` em `isJavaVersionAtLeast` no Java 11. O Defects4J contorna isso colocando o 3.8.1 no classpath |
| Exclusão (`PROJECT_ALIGNMENT`) | `**/*PhoneticEngineTest.java`, antes da referência | O build do Defects4J para o Codec exclui essa classe; sem isso, o Maven roda testes que o benchmark não roda |
| Pasta das fontes | `src/java` nos bugs 2, 8, 9 e 10; `src/main/java` nos demais | Muda ao longo do projeto; o `run-bug-java.py` lê do `prepare-summary.json` |
| Clone do histórico | `repos/commons-codec` | Os commits com bug do Defects4J existem no clone (conferido a cada coleta) |

**Como os poms mudam ao longo do tempo (bugs elegíveis):**

| Bugs | Projeto-pai | Java do pom | JUnit | `commons-lang3` |
|---|---|---|---|---|
| 2 | 11 | 1.4 | 3.8.1 | não usa |
| 8, 9 | 17 | 1.4 | 3.8.2 | não usa |
| 10 | 18 | 1.4 | 3.8.2 | não usa |
| 15, 16 | 35, 36 | 1.6 | 4.12 | 3.3.2 |
| 18 | 41 | 1.6 | 4.12 | 3.4 |

## 3. Problemas encontrados

| # | Sintoma | Causa | Solução | Efeito |
|---|---|---|---|---|
| 1 | `defects4j test` não compila (Codec-2) | Imagem sem locale: `unmappable character for encoding US-ASCII` | `LC_ALL=C.UTF-8` | Reprodução passa |
| 2 | Maven não compila os testes | Poms antigos com `commons.encoding` ISO-8859-1 | Forçar UTF-8 | Compila |
| 3 | O Jaguar2 não gera saída | JUnit 3.8 e surefire 2.4.3; o listener é do JUnit 4 | JUnit 4.12 e surefire 2.22.2 na cópia com o Jaguar2 | Bugs 2, 8, 9 e 10 passam; totais iguais aos da referência |
| 4 | `DigestUtilsTest.testSha224` falha só no Maven (15, 16) | `commons-lang3` antigo no Java 11 | Versão 3.8.1, como o Defects4J | Mesmas falhas do Defects4J |
| 5 | 8 testes a mais no Maven (18) | O Defects4J exclui `PhoneticEngineTest` | Mesma exclusão no pom | Mesmos testes |
| 6 | Teste "a mais" no Maven (15) | **Erro do script:** o leitor do `all_tests` recusava nomes com espaço ou parênteses, comuns em testes parametrizados | Leitor corrigido | Comparação correta |
| 7 | Codec-16 não ranqueado | A linha 99 é parte de uma tabela constante (`static final byte[]`), que roda uma só vez, ao carregar a classe | Registrado como C2 | 1 bug sem posição |
| 8 | Linhas do gabarito fora do ranking | No Codec-8, a assinatura do método (419) e as linhas só com `}` (424, 171) não entram | Sem efeito: 7 das 10 linhas são ranqueadas (C1) | Nenhum |

Os problemas 1 a 6 foram pegos pelas verificações do `prepare-bug-java.py`: nenhum virou resultado errado em silêncio.

## 4. Como reproduzir

Pré-requisitos: Docker aberto, as duas imagens, volume `sfl-d4j-work`, clone em `experiments/sfl/repos/commons-codec` (feito com `-c core.autocrlf=false`). Comandos no Git Bash.

**Inventário e triagem** (etapas 1 e 2), um comando:

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/inventory && python collect-inventory-java.py --project Codec --repo ../repos/commons-codec
```

**Preparação** (etapas 4 e 5):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && for b in 2 8 9 10 15 16 18; do python prepare-bug-java.py --project Codec --bug $b; echo "Codec-$b: exit $?"; done
```

Esperado: `exit 0` em todos.

**Ranking, janelas e consolidação** (etapas 6 e 7):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && for b in 2 8 9 10 15 16 18; do python run-bug-java.py --project Codec --bug $b --jaguar-xml ../bugs/codec-$b/maven-jaguar/jaguar2.xml --repo ../repos/commons-codec > /dev/null 2>&1; echo "Codec-$b: exit $?"; done; python consolidate-results-java.py --projects Csv Codec
```

Esperado: `exit 0` em todos, menos o Codec-16, com `exit 2` (C2).

## 5. Os 18 bugs

Idade: dias entre a última modificação real do arquivo do gabarito e o commit com bug; com mais de um arquivo, vale o mais antigo. F: testes que falham na execução com o Jaguar2. Datas em UTC.

| Bug | Commit com bug | Gabarito | Idade (dias) | F | Executados | Situação |
|---|---|---|---|---|---|---|
| 1 | 2008-04-27 | `Caverphone`, `Metaphone`, `SoundexUtils` | 514,8 | | | Fora: só cabe na completa |
| 2 | 2009-07-13 | `Base64.java`: 446 | 0,0 | 2 | 224 | Analisado |
| 3 | 2009-08-02 | `DoubleMetaphone` | 462,1 | | | Fora: só cabe na completa |
| 4 | 2010-03-26 | `Base64` | 232,3 | | | Fora da janela de 3 meses (cabe na de 9) |
| 5 | 2010-06-01 | | | | | Só linhas adicionadas (B2) |
| 6 | 2011-01-20 | `Base64InputStream` | 299,7 | | | Fora da janela de 3 meses (cabe na de 12) |
| 7 | 2011-01-22 | `Base64` | 234,3 | | | Fora da janela de 3 meses (cabe na de 9) |
| 8 | 2011-01-23 | `Base64.java`: 419 a 425; `Base64InputStream.java`: 169 a 171 | 2,2 | 1 | 313 | Analisado |
| 9 | 2011-01-26 | `Base64.java`: 827 | 0,2 | 1 | 331 | Analisado |
| 10 | 2011-03-01 | `Caverphone.java`: 76 | 1,1 | 1 | 358 | Analisado |
| 11 | 2012-03-02 | `QuotedPrintableCodec` | 203,1 | | | Fora da janela de 3 meses (cabe na de 9) |
| 12 | 2012-03-18 | | | | | Só linhas adicionadas (B2) |
| 13 | 2014-04-10 | `DoubleMetaphone` | 139,6 | | | Fora da janela de 3 meses (cabe na de 6) |
| 14 | 2014-06-29 | `Lang`, `PhoneticEngine` | 223,2 | | | Fora da janela de 3 meses (cabe na de 9) |
| 15 | 2015-03-22 | `Soundex.java`: 188 a 192 | 2,8 | 1 | 675 | Analisado |
| 16 | 2015-06-04 | `Base32.java`: 99 | 0,0 | 1 | 676 | Não ranqueado (C2) |
| 17 | 2016-11-19 | `StringUtils` | 739,5 | | | Fora: só cabe na completa |
| 18 | 2017-03-26 | `StringUtils.java`: 81 | 0,0 | 2 | 842 | Analisado |

- **Dois grupos de idade, sem meio-termo:** os 7 elegíveis têm idade de até 2,8 dias, e os 9 não elegíveis, de 139,6 dias ou mais.
- **Idade 0,0 tem causas diferentes.** No Codec-2 e no Codec-16, o próprio commit com bug modificou o arquivo. No Codec-18, a última modificação foi 56 minutos antes do commit com bug.

## 6. Resultados

### Posição do bug por janela (Ochiai, posição média)

| Bug | Completa | 12 m | 9 m | 6 m | 3 m | Linhas, completa → 3 m | EXAM, completa → 3 m |
|---|---|---|---|---|---|---|---|
| 2 | 54 | **33** | 33 | 33 | 33 | 82 → 61 | 65,9% → 40,2% |
| 8 | 9,5 | 9,5 | 9,5 | 9,5 | 9,5 | 68 → 68 | 14,0% → 14,0% |
| 9 | 17,5 | 17,5 | 17,5 | 17,5 | 17,5 | 84 → 84 | 20,8% → 20,8% |
| 10 | 31,5 | 31,5 | 31,5 | 31,5 | 31,5 | 62 → 62 | 50,8% → 50,8% |
| 15 | 3 | 3 | 3 | 3 | 3 | 37 → 28 | 8,1% → 8,1% |
| 18 | 6 | **1** | 1 | 1 | 1 | 15 → 5 | 40,0% → 6,7% |

### Efeito por janela (soma dos 6 bugs, 348 linhas na execução completa)

| Janela | Linhas mantidas | Bugs que sobem |
|---|---|---|
| 12, 9, 6 e 3 meses | 88,5% | 2 |

As quatro janelas dão o mesmo resultado: os arquivos que saem estão parados há mais de 12 meses. Na janela de 3 meses, a fração de linhas mantidas por bug vai de 33% (Codec-18) a 100% (bugs 8, 9 e 10).

O número de bugs que sobem depende da regra de empate: **2 nas regras média e pessimista, 1 na otimista**. No Codec-18, o defeito já estava em 1º pela regra otimista, então o ganho não aparece nela.

### Execução completa × 3 meses (Ochiai, posição média)

| | Completa | 3 meses |
|---|---|---|
| Posição mediana | 13,5 | 13,5 |
| Top-1 | 0 | 1 |
| Top-5 | 1 | 2 |
| Top-10 | 3 | 3 |
| Top-20 e Top-30 | 4 | 4 |
| EXAM mediano | 30,4% | 17,4% |
| EXAM médio | 33,3% | 23,4% |

### Fórmulas

Ochiai, Tarantula e Jaccard dão as mesmas posições em todos os bugs, na execução completa e na janela de 3 meses, inclusive nos dois com F = 2 (Codec-2 e Codec-18).

### Sensibilidade à exclusão de testes

Não se aplica: a única exclusão é a do próprio benchmark.

## 7. Leitura

**O que sai na janela:**

| Bug | O que sai | Linhas |
|---|---|---|
| Codec-2 | `Base64OutputStream.java` (21) | 21 de 82 |
| Codec-15 | `SoundexUtils.java` (9) | 9 de 37 |
| Codec-18 | `CharSequenceUtils.java` (10) | 10 de 15 |

Nos bugs 8, 9 e 10, o ranking só tem os arquivos do gabarito, que estão na janela por definição, então ela não remove nada. O filtro por arquivo não consegue separar linhas dentro do mesmo arquivo.

**Codec-2: o ganho depende da regra A4.** O `Base64OutputStream.java` teve um commit em 2009-07-13, o mesmo dia do bug, mas ele só trocou espaços em comentários (`*` por `* `). Como mudança só de espaços não conta (A4), a última modificação real do arquivo é de 2008-06-21, e ele sai de todas as janelas. Se o commit contasse, o arquivo ficaria e o defeito não subiria.

**Codec-16: a elegibilidade vem de um comentário.** O commit com bug só muda referências no Javadoc de `Base32.java` ("Table 3" para "Table 4"), e a modificação anterior é de 2014-08-22, fora da janela. Como comentários contam (A4), o bug é elegível. Sem isso, seriam 6 elegíveis em vez de 7. O bug não foi ranqueado, então só a H1 é afetada.

**Codec-10: empate de 60 linhas.** O método é uma sequência linear de `replaceAll`, e 60 das 62 linhas têm exatamente a mesma nota. A posição do defeito é 2, 31,5 ou 61, conforme a regra de empate. Isso pesa na escolha da regra principal e na ideia de análise por bloco.

**Codec-18: a janela desfaz um empate.** As 10 linhas de `CharSequenceUtils.java` empatam com o defeito. Sem elas, a posição média vai de 6 para 1.

Isso é observação sobre um projeto: a comparação com os demais fica para a análise conjunta.

## 8. Limitações específicas

- **JUnit trocado nos bugs 2, 8, 9 e 10:** o espectro vem do JUnit 4.12, e não do 3.8 do projeto. Os totais de testes e de falhas coincidem com a referência.
- **`commons-lang3` trocado nos bugs 15, 16 e 18:** segue o Defects4J, mas é uma diferença em relação ao pom original.
- **Maven em vez do processo padronizado do Defects4J:** verificado em cada bug (mesmos testes e mesmas falhas).
- **Comentários contam como modificação real (A4):** seção 7.
- **Limitações do JaCoCo:** inicializadores estáticos ficam fora do ranking (Codec-16).
- **Bugs não elegíveis:** 9 dos 16 candidatos. A proporção de elegíveis (44%) é bem menor que a do Csv (89%).
- **Idade baixa do gabarito:** 5 dos 7 elegíveis têm idade de até 1,1 dia. A escolha do commit com bug pelo benchmark pode favorecer a H1. A discutir com o orientador.
- **Poucos bugs:** 6 analisados; só 2 com F = 2.

## 9. Arquivos

| O quê | Onde (em `experiments/sfl/`) |
|---|---|
| Entradas do inventário | `inventory/codec-query.csv`, `codec-git.csv`, `patches/Codec/` |
| Inventário, histórico e triagem | `inventory/codec-inventory.csv`, `codec-file-history.csv`, `codec-triage.csv` |
| Scripts | `inventory/collect-inventory-java.py`, `tool/prepare-bug-java.py`, `run-bug-java.py`, `consolidate-results-java.py` |
| Preparação por bug | `bugs/codec-<n>/` (`prepare-summary.json`, `logs/`, `maven/pom.original.xml`, `pom.baseline.xml`, `pom.xml`, `maven-baseline-reports/`, `maven-jaguar/`) |
| Resultado por bug | `results/codec-<n>-results.csv`, `-ranking.csv`, `-status.json` |
| Tabelas consolidadas | `results/java-bugs.csv`, `java-results.csv` |
