# Projeto Gson (google/gson): SFL com janelas temporais (Java)

Documento do projeto, escrito em 2026-11-15 a partir das tabelas consolidadas (`results/java-*.csv`), no mesmo formato dos outros projetos. Registra como o projeto foi configurado, o que deu errado, como reproduzir e o que resultou. As regras citadas (A, B, C) estão em `sfl-experiment-rules-pt-br.md`.

## 1. Resumo

| | |
|---|---|
| Bugs no Defects4J v3.0.1 | 18 |
| Só linhas adicionadas (B2) | 8 |
| Com gabarito (candidatos) | 10 |
| Elegíveis (gabarito na janela de 3 meses) | 6 (60%) |
| **Analisados** | **5** |
| Fora depois da triagem | Gson-1 (não ranqueado, C2: o gabarito é uma linha em branco) |
| Testes executados por bug | 720 a 1.018 |
| Testes excluídos por nós | Nenhum |
| Tempo de preparação por bug | 1 a 2 minutos |

**Na janela de 3 meses (Ochiai, posição média), 3 dos 5 bugs sobem e o ranking mantém 72,3% das linhas.** O Gson-3 vai de 34º a 21º, o Gson-7 de 10,5º a 7,5º e o Gson-10 de 47º a 43º. Nenhum bug piora.

**É o primeiro projeto com o pom numa subpasta.** O código está no módulo `gson/`, e os scripts passaram a tratar isso (seção 2).

## 2. Configuração

Vale tudo o que está em `csv-project-pt-br.md` e `codec-project-pt-br.md` (seção 2): as mesmas imagens, Jaguar2 0.0.2, JaCoCo 0.8.7 e surefire 2.22.2 no pom com o Jaguar2. O que é próprio do Gson:

| Item | Valor | Por quê |
|---|---|---|
| Módulo Maven (`modulo_maven`) | O Maven roda em `gson/`, a pasta acima de `src/main/java` informada pelo Defects4J (`gson/src/main/java`) | O Defects4J monta o Gson dentro de `gson/` (`basedir="${d4j.workdir}/gson"`). Do Gson-2 em diante, a raiz tem um pom agregador; rodando nela, o Maven executaria também os testes de outros módulos |
| `pom.xml` no inventário | Aceito na raiz ou um nível abaixo | O Gson-1 (2010) só tem `gson/pom.xml`; antes do ajuste, o inventário o daria como "sem pom.xml" |
| Plugin Cobertura (`PROJECT_ALIGNMENT`, `remove_plugins`) | Retirado do pom do Gson-1 antes da execução de referência | O pom de 2010 liga o Cobertura à fase `clean`, e ele depende do `tools.jar`, que o Java 11 não tem mais. É uma ferramenta de cobertura, sem efeito nos testes, e o Defects4J não a usa |
| JUnit | 3.8.2 vira 4.12 **só na cópia com o Jaguar2** nos bugs 1, 2, 3, 7 e 10; o Gson-13 já usa 4.12 | O listener do Jaguar2 é do JUnit 4. Nos bugs 7 e 10, o pom do módulo declara o JUnit sem versão (o 3.8.2 vem do pom agregador da raiz); a versão efetiva passa a ser lida do processo de construção do Defects4J |
| Nível do Java | 1.5 vira 1.6 nos bugs 1 e 2 (escrito na configuração do compilador); 1.6 nos outros | O Java 11 não compila abaixo de 1.6 |
| Classes com `$` no início do nome | `$Gson$Types` e `$Gson$Preconditions` são classes de primeiro nível (arquivos `$Gson$Types.java` etc.) | O `run-bug-java.py` procurava a classe externa cortando o nome no primeiro `$` e ficava com um nome vazio; agora testa os prefixos até achar um arquivo-fonte |
| Pasta das fontes | `gson/src/main/java` em todos | |
| Clone do histórico | `repos/gson` (3.575 commits) | Os commits com bug existem no clone (conferido a cada coleta) |

**Como os poms mudam ao longo do tempo (bugs elegíveis):**

| Bugs | Pom na raiz | Pai do módulo `gson/` | JUnit | Java do pom |
|---|---|---|---|---|
| 1 | Não há | Nenhum | 3.8.2 | 1.5 |
| 2, 3 | Agregador | `oss-parent` 9 | 3.8.2 | 1.5 (bug 2) e 1.6 (bug 3) |
| 7, 10 | Agregador | `gson-parent` 2.6.3-SNAPSHOT (o pom da raiz, lido do disco) | 3.8.2, definido na raiz | 1.6 |
| 13 | Agregador | `gson-parent` 2.8.1-SNAPSHOT | 4.12 | 1.6 |

O pai `-SNAPSHOT` dos bugs 7, 10 e 13 é o próprio pom da raiz, que o Maven lê do checkout; não há o problema do JacksonDatabind.

## 3. Problemas encontrados

| # | Sintoma | Causa | Solução | Efeito |
|---|---|---|---|---|
| 1 | Gson-1 sairia como "sem pom.xml" | O inventário só procurava o pom na raiz | Pom na raiz ou num módulo, um nível abaixo | 18 bugs no inventário |
| 2 | Maven no lugar errado | Na raiz, o Maven rodaria o agregador | Maven no módulo `gson/` | Mesmos testes do Defects4J |
| 3 | O Maven não monta o Gson-1 (`Could not find artifact com.sun:tools:jar`) | Plugin Cobertura ligado à fase `clean` | Plugin retirado antes da referência | Mesmos testes e falhas |
| 4 | Gson-7 e 10: os testes rodam, mas o Jaguar2 não gera o `jaguar2.xml` | O JUnit do módulo não tem versão, o 3.8.2 vem do agregador, e o script só trocava a versão escrita no próprio pom. Com o JUnit 3, o surefire usa um executor que ignora o listener | Versão efetiva lida do processo de construção do Defects4J; se for 3.x, vira 4.12 na cópia com o Jaguar2 | Totais iguais aos da referência |
| 5 | Ranking do Gson-2 e 3 falha (`com/google/gson/internal/.java is not a source file`) | Classes de primeiro nível com `$` no início do nome | A classe externa é o menor prefixo antes de um `$` que existe entre os arquivos-fonte | Ranking correto. O ranking de Csv-16, Compress-41, JacksonDatabind-12 e Jsoup-45, refeito com o código novo, saiu idêntico ao guardado |
| 6 | Gson-1 não ranqueado | O único `+` do patch do Defects4J é uma **linha em branco** (sobra do recorte da correção); o resto do patch são as 40 linhas que a correção acrescenta. O gabarito ficou com essa linha, sem código | C2. **Decisão do grupo (2026-11-15):** manter a regra B1 como está, sem descartar linhas em branco do gabarito | 1 bug sem posição. O mesmo acontece no JacksonDatabind-77, que não é elegível |

Os problemas 1 a 5 foram pegos pelas verificações dos scripts: nenhum virou resultado errado em silêncio.

**A alternativa ao item 6, não adotada:** ignorar linhas só com espaços no gabarito. O Gson-1 e o JacksonDatabind-77 passariam a "só linhas adicionadas" (B2): o Gson ficaria com 5 elegíveis em 9 candidatos, e o databind com 70 candidatos. Nenhum outro patch dos 8 projetos tem linhas `+` em branco.

## 4. Como reproduzir

Pré-requisitos: **Docker Desktop aberto**, as duas imagens, volume `sfl-d4j-work`, clone em `experiments/sfl/repos/gson` (feito com `-c core.autocrlf=false`). Comandos no Git Bash.

**Inventário e triagem** (etapas 1 e 2):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/inventory && python collect-inventory-java.py --project Gson --repo ../repos/gson
```

**Preparação, ranking, janelas e consolidação** (etapas 4 a 7):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && for b in 1 2 3 7 10 13; do python prepare-bug-java.py --project Gson --bug $b > ../logs/prepare-gson-$b.txt 2>&1; echo "prepare Gson-$b: exit $?"; done; for b in 1 2 3 7 10 13; do python run-bug-java.py --project Gson --bug $b --jaguar-xml ../bugs/gson-$b/maven-jaguar/jaguar2.xml --repo ../repos/gson > /dev/null 2>&1; echo "run Gson-$b: exit $?"; done; python consolidate-results-java.py --projects Csv Codec Jsoup Compress JacksonCore JacksonXml JacksonDatabind Gson
```

Esperado: `exit 0` na preparação dos 6; no ranking, `exit 2` no Gson-1 (C2) e `exit 0` nos outros.

## 5. Os bugs

**Fora antes da triagem. Só linhas adicionadas (B2), 8 bugs (44%):** 5, 6, 8, 11, 12, 14, 16 e 18.

**Os 10 candidatos.** Idade: dias entre a última modificação real do arquivo do gabarito e o commit com bug. Gabarito: arquivos e número de linhas. F: testes que falham na execução com o Jaguar2. Datas em UTC.

| Bug | Commit com bug | Gabarito | Idade (dias) | F | Executados | Situação |
|---|---|---|---|---|---|---|
| 1 | 2010-11-02 | `TypeInfoFactory` (1, linha em branco) | 34,4 | 1 | 720 | Não ranqueado (C2) |
| 2 | 2015-10-21 | `TypeAdapters` (1) | 17,8 | 1 | 967 | Analisado |
| 3 | 2015-11-05 | `ConstructorConstructor` (1) | 38,5 | 2 | 971 | Analisado |
| 4 | 2016-01-18 | `JsonReader`, `JsonWriter` (19) | 113,7 | | | Fora (cabe na de 6) |
| 7 | 2016-03-05 | `JsonReader` (2) | 47,1 | 3 | 989 | Analisado |
| 9 | 2016-04-22 | `TypeAdapters` (4) | 156,6 | | | Fora (cabe na de 6) |
| 10 | 2016-05-17 | `ReflectiveTypeAdapterFactory` (2) | 20,3 | 1 | 996 | Analisado |
| 13 | 2017-04-18 | `JsonReader` (1) | 60,1 | 1 | 1.018 | Analisado |
| 15 | 2017-05-31 | `JsonWriter` (1) | 403,0 | | | Fora (só na completa) |
| 17 | 2017-09-18 | `DefaultDateTypeAdapter` (2) | 110,2 | | | Fora (cabe na de 6) |

Nos 6 elegíveis, a idade tem mediana de 36,5 dias, com máximo de 60,1; **nenhum tem menos de 1 dia**, ao contrário dos outros projetos Java. Os 4 não elegíveis têm idade de 110,2 dias ou mais.

**Comentários contam como modificação real (A4): o Gson-3 depende disso.** A única modificação de `ConstructorConstructor.java` nos 3 meses anteriores ao bug é a correção de um erro de digitação no Javadoc ("subytpes" → "subtypes", commit `9b6a3812`, 2015-09-27). A modificação de código anterior é de 2013-05. Sem a regra A4, o bug não seria elegível, e é um dos 3 que sobem. Nos outros 5 elegíveis, pelo menos uma modificação na janela altera código (mesma verificação dos outros projetos, com o diff contra o primeiro pai e ignorando espaços).

**História reescrita (A5):** não se aplica. Os 10 commits com data de autor mais de 30 dias antes da data de commit são de 2020 e 2021, depois de todos os bugs.

## 6. Resultados

### Posição do bug por janela (Ochiai, posição média)

| Bug | Completa | 12 m | 9 m | 6 m | 3 m | Linhas, completa → 3 m | EXAM, completa → 3 m |
|---|---|---|---|---|---|---|---|
| 2 | 1 | 1 | 1 | 1 | 1 | 276 → 143 | 0,4% → 0,4% |
| 3 | 34 | 34 | **21** | 21 | 21 | 504 → 315 | 6,7% → 4,2% |
| 7 | 10,5 | 10,5 | 10,5 | 10,5 | **7,5** | 507 → 403 | 2,1% → 1,5% |
| 10 | 47 | **43** | 43 | 43 | 43 | 460 → 368 | 10,2% → 9,3% |
| 13 | 28 | 28 | 28 | 28 | 28 | 121 → 121 | 23,1% → 23,1% |

(Em negrito, a janela em que a posição muda.)

### Efeito por janela (soma dos 5 bugs, 1.868 linhas na execução completa)

| Janela | Linhas mantidas | Sobem (as três fórmulas) |
|---|---|---|
| 12 meses | 93,8% | 1 |
| 9 meses | 79,7% | 2 |
| 6 meses | 77,4% | 2 |
| 3 meses | 72,3% | 3 |

As três regras de empate dão os mesmos 3 bugs que sobem.

### Fórmulas

As fórmulas só diferem no Gson-7 (F = 3), em que o **Tarantula fica à frente**: 8º na execução completa e 7º na de 3 meses, contra 10,5º e 7,5º do Ochiai (o Jaccard acompanha o Ochiai). No Gson-3 (F = 2), as três coincidem. F nos 5 analisados: 3 bugs com 1 teste, 1 com 2 e 1 com 3.

### Sensibilidade à exclusão de testes

Não se aplica: nenhuma exclusão de teste.

## 7. Leitura

**O que sai na janela de 3 meses:**

| Bug | O que mais sai | Linhas que saem |
|---|---|---|
| Gson-2 | `JsonReader` (103), `JsonPrimitive` (10), `TypeToken` (8) | 133 de 276 |
| Gson-3 | `JsonReader` (151), `TypeToken` (18), `Excluder` (13) | 189 de 504 |
| Gson-7 | `ConstructorConstructor` (27), `TypeToken` (18), `TypeAdapters` (16) | 104 de 507 |
| Gson-10 | `Excluder` (23), `TypeAdapterRuntimeTypeWrapper` (16), `$Gson$Types` (11) | 92 de 460 |
| Gson-13 | Nada | 0 de 121 |

**O `JsonReader` decide os dois primeiros casos.** É um dos dois maiores arquivos dos rankings, ao lado do `Gson.java`. No Gson-2 e no Gson-3, ele estava parado havia 9 a 12 meses e sai a partir da janela de 9 meses; no Gson-3, isso leva o defeito de 34º a 21º. No Gson-2, o defeito já era o 1º. No Gson-7 e no Gson-13, cujo gabarito está no próprio `JsonReader`, ele fica em todas as janelas.

**Gson-13: a janela não remove nada.** Todos os arquivos do ranking foram modificados nos 3 meses anteriores ao bug.

**O Gson-3 sobe por causa de um comentário.** O arquivo do gabarito só entra na janela de 3 meses por causa da correção de um erro de digitação no Javadoc (seção 5). Sem a regra A4, o bug sairia da H1 e da H2.

Isso é observação sobre um projeto: a comparação com os demais fica para a análise conjunta.

## 8. Limitações específicas

- **Só linhas adicionadas (B2):** 8 dos 18 bugs (44%).
- **Gabarito de linha em branco (Gson-1):** mantido por decisão do grupo (seção 3, item 6); o bug conta como elegível na H1 e sai da H2 como não ranqueado.
- **Elegibilidade por comentário (Gson-3):** ver seção 5.
- **JUnit trocado nos bugs 1, 2, 3, 7 e 10:** o espectro vem do JUnit 4.12, e não do 3.8.2 do projeto. Os totais de testes e de falhas coincidem com a referência.
- **Cobertura retirado do Gson-1 e Java 1.5 compilado como 1.6 nos bugs 1 e 2.**
- **Maven em vez do processo padronizado do Defects4J:** verificado em cada bug (mesmos testes e mesmas falhas).
- **Poucos bugs:** 5 analisados.

## 9. Arquivos

| O quê | Onde (em `experiments/sfl/`) |
|---|---|
| Entradas do inventário | `inventory/gson-query.csv`, `gson-git.csv`, `patches/Gson/` |
| Inventário, histórico e triagem | `inventory/gson-inventory.csv`, `gson-file-history.csv`, `gson-triage.csv` |
| Scripts | `inventory/collect-inventory-java.py`, `build-bug-inventory.py`; `tool/prepare-bug-java.py`, `run-bug-java.py`, `consolidate-results-java.py` |
| Preparação por bug | `bugs/gson-<n>/` (`prepare-summary.json`, `logs/`, `maven/`, `maven-baseline-reports/`, `maven-jaguar/`) |
| Log do lote | `logs/prepare-gson-<n>.txt` |
| Resultado por bug | `results/gson-<n>-results.csv`, `-ranking.csv`, `-status.json` |
| Tabelas consolidadas | `results/java-bugs.csv`, `java-results.csv` |
