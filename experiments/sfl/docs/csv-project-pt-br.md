# Projeto Csv (commons-csv): SFL com janelas temporais (Java)

Documento do projeto, escrito em 2026-11-09 a partir das tabelas consolidadas (`results/java-*.csv`), no mesmo formato dos documentos dos projetos Python (`luigi-project-pt-br.md` e outros). Registra como o projeto foi configurado, o que deu errado, como reproduzir e o que resultou. O passo a passo manual do início está em `csv-1-runbook-pt-br.md`, anterior à decisão pelo Maven. As regras citadas (A, B, C) estão em `sfl-experiment-rules-pt-br.md`.

## 1. Resumo

| | |
|---|---|
| Bugs no Defects4J v3.0.1 | 16 |
| Com gabarito (candidatos) | 9 |
| Elegíveis (gabarito na janela de 3 meses) | 8 |
| **Analisados** | **6** |
| Fora depois da triagem | Csv-4 e Csv-12 (não ranqueados, C2) |
| Testes executados por bug | 54 a 293 |
| Testes excluídos por nós | Nenhum (o Defects4J já remove os quebrados e instáveis no checkout) |
| Tempo de preparação por bug | Cerca de 1 minuto (53 s medidos no Csv-16) |

**Na janela de 3 meses (Ochiai, posição média), 1 dos 6 bugs sobe e o ranking mantém 83,7% das linhas.** O ganho é de 3 posições, no Csv-16. Em 2 bugs o defeito já estava em 1º. Nenhum bug piora, porque a janela só remove concorrentes.

## 2. Configuração

| Item | Valor | Por quê |
|---|---|---|
| Benchmark | Defects4J v3.0.1, imagem `defects4j:3.0.1` | Dockerfile oficial, com a versão fixada na tag v3.0.1 |
| Maven | 3.9.16, imagem `maven:3.9.16-eclipse-temurin-11` | Via oficial do Java: Jaguar2 publicado, via Maven |
| Java | 11 | Exigência do Defects4J |
| Ferramenta de SFL | Jaguar2 0.0.2, listener do surefire | Versão publicada |
| Agente de cobertura | JaCoCo 0.8.7 | A versão com que o Jaguar2 0.0.2 é construído |
| Executor dos testes | surefire 2.22.2 (`-Dcommons.surefire.version=2.22.2`) | Os poms fixam versões de 2.9 a 2.20.1; uma versão só para todos os bugs |
| Nível do Java no pom | 1.5 vira 1.6 nos bugs 1, 4, 8 e 11; 1.6 e 1.7 são mantidos | O Java 11 não compila abaixo de 1.6. Os níveis mais novos não podem ser rebaixados, porque o código pode depender deles |
| Perfil JaCoCo do projeto-pai | Desligado (`-P !jacoco`) | Do Csv-12 em diante, o pai ativa uma versão própria e antiga do JaCoCo; dois agentes corromperiam a cobertura |
| Verificações de publicação | `-Drat.skip=true -Danimal.sniffer.skip=true` | Não afetam os testes |
| Fuso horário | `TZ=America/Los_Angeles` | Exigência do Defects4J |
| Pasta das fontes | `src/main/java` | `defects4j export -p dir.src.classes`, igual em todos os bugs |
| Clone do histórico | `repos/commons-csv` | Conferido: dá as mesmas datas que o repositório guardado pelo Defects4J |

**Como os poms mudam ao longo do tempo:**

| Bugs | Projeto-pai | Java do pom | JUnit | surefire já configurado? | Perfil JaCoCo do pai? |
|---|---|---|---|---|---|
| 1 | 23 | 1.5 | 4.10 | não (sem `<build>`) | não |
| 4, 8, 11 | 32 a 34 | 1.5 | 4.11 | sim (exclui `PerformanceTest`) | não |
| 12 | 34 | 1.6 | 4.11 | sim | sim |
| 14, 15, 16 | 40 a 43 | 1.7 | 4.12 | sim | sim |

## 3. Problemas encontrados

| # | Sintoma | Causa | Solução | Efeito |
|---|---|---|---|---|
| 1 | Gabarito errado, sem erro aparente (risco evitado) | O patch do Defects4J vai da versão corrigida para a versão com bug: as linhas com defeito são as `+` | O inventário lê o lado `+` e confere o tamanho de cada trecho | Linhas conferidas aplicando cada patch de verdade |
| 2 | Pom antigo não compila | Os bugs até 2014 pedem Java 1.5 | Troca para 1.6 pela linha de comando, só nesses poms | 4 bugs passam a compilar |
| 3 | Não dá para colar o bloco do Csv-1 no pom | Do Csv-4 em diante, o pom já declara o surefire; um segundo surefire duplicaria o plugin | A edição entende a estrutura do pom e acrescenta o listener à configuração existente | Conferido: no Csv-1, sai o mesmo pom da edição manual |
| 4 | Dois agentes JaCoCo possíveis | Perfil do projeto-pai, ativado por um arquivo do repositório | `-P !jacoco` | Só o nosso agente roda |
| 5 | Contagem impossível na linha 523 do `CSVParser` (Csv-16) | **O `jaguar2.xml` soma as classes que compartilham uma linha**: `CSVParser` e a classe anônima `CSVParser$1`, com ef = 2 e um único teste falhando | Contagens lidas do `jaguar2.csv` (uma entrada por classe); o XML só dá os totais e a lista de arquivos | A linha compartilhada vira duas entradas no ranking |
| 6 | Csv-4 não ranqueado | **O JaCoCo não marca linhas que lançam exceção.** A linha 288 chama `new LinkedHashMap<>(this.headerMap)` com `headerMap` nulo, e a exceção sai dentro do construtor. O JaCoCo só considera executado o código seguido de uma sonda alcançada (FAQ do JaCoCo) | Registrado como C2 | 1 bug sem posição |
| 7 | Csv-12 não ranqueado | A única linha do gabarito é um inicializador estático (`public static final CSVFormat EXCEL = ...`), que roda uma só vez por execução. Medido: ef = 0. Não conferi qual teste carrega a classe | Registrado como C2 | 1 bug sem posição |
| 8 | Linhas do gabarito fora do ranking | Linhas só com `}` não têm código executável (Csv-8, linhas 670 e 671; Csv-16, linha 571) | Sem efeito: outras linhas do gabarito desses bugs são ranqueadas (C1) | Nenhum |
| 9 | `defects4j query -H` não gera arquivo | `-H` lista os campos disponíveis; não existe opção de cabeçalho | O cabeçalho é escrito à parte | Nenhum |
| 10 | Commits de merge não eram medidos na primeira coleta do histórico | O `git` da imagem do Defects4J é antigo e a coleta no contêiner não comparava o merge com o primeiro pai | Coleta feita no host com `collect-file-history.py`, que mede os merges | Nenhum no Csv: a triagem sai idêntica |

**Diferença entre as duas vias do Jaguar2.** No Csv-1, a versão publicada (Maven) e a de desenvolvimento (linha de comando, commit `c5465a4`) coincidem em 115 das 125 linhas. As outras 10, o construtor de `CSVFormat`, diferem em um teste que passa (ep 19 contra 20). A posição do defeito é a mesma. Foram descartadas como causa a ordem das classes de teste, a compilação (bytes idênticos) e a versão do Jaguar2. Restam o executor dos testes, a versão do JaCoCo e a compilação do Java 11. A causa exata não foi investigada até o fim.

## 4. Como reproduzir

Pré-requisitos: Docker aberto, imagens `defects4j:3.0.1` e `maven:3.9.16-eclipse-temurin-11`, volume `sfl-d4j-work`, clone em `experiments/sfl/repos/commons-csv` (feito com `-c core.autocrlf=false`). Comandos no Git Bash.

**Entradas do inventário** (etapa 1), pelo Docker:

```bash
MSYS_NO_PATHCONV=1 docker run --rm -v "C:/Users/rodmo/Documents/TCC/experiments/sfl:/lab" defects4j:3.0.1 bash -c 'mkdir -p /lab/inventory && { echo "bug.id,revision.id.buggy,revision.date.buggy,tests.trigger,classes.modified"; defects4j query -p Csv -q "revision.id.buggy,revision.date.buggy,tests.trigger,classes.modified"; } > /lab/inventory/csv-query.csv'
```

```bash
MSYS_NO_PATHCONV=1 docker run --rm -v "C:/Users/rodmo/Documents/TCC/experiments/sfl:/lab" defects4j:3.0.1 bash -c 'P=Csv; R=$(defects4j info -p $P 2>/dev/null | awk "/Repository:/{print \$2}"); { echo "bug.id,revision.id.buggy,revision.id.fixed,committer_date,has_pom"; defects4j query -p $P -q "revision.id.buggy,revision.id.fixed" 2>/dev/null | while IFS=, read b rb rf; do d=$(git --git-dir=$R log -1 --format=%cI $rb); p=$(git --git-dir=$R ls-tree --name-only $rf | grep -qx pom.xml && echo yes || echo no); echo "$b,$rb,$rf,$d,$p"; done; } > /lab/inventory/csv-git.csv'
```

```bash
MSYS_NO_PATHCONV=1 docker run --rm -v "C:/Users/rodmo/Documents/TCC/experiments/sfl:/lab" defects4j:3.0.1 bash -c 'mkdir -p /lab/inventory/patches/Csv && cp /defects4j/framework/projects/Csv/patches/*.src.patch /lab/inventory/patches/Csv/'
```

**Inventário e triagem** (etapas 1 e 2), na pasta `inventory`:

```bash
python build-bug-inventory.py --project Csv
```

```bash
python collect-file-history.py --project Csv --repo ../repos/commons-csv
```

```bash
python triage-eligibility.py --project Csv
```

**Preparação** (etapas 4 e 5). O Csv-1 fica fora do laço porque foi preparado à mão (seção 8):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && for b in 4 8 11 12 14 15 16; do python prepare-bug-java.py --project Csv --bug $b; echo "Csv-$b: exit $?"; done
```

Esperado: `exit 0` em todos.

**Ranking e janelas** (etapa 6):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && for b in 1 4 8 11 12 14 15 16; do python run-bug-java.py --project Csv --bug $b --jaguar-xml ../bugs/csv-$b/maven-jaguar/jaguar2.xml --repo ../repos/commons-csv --src-dir src/main/java > /dev/null 2>&1; echo "Csv-$b: exit $?"; done
```

Esperado: `exit 0` em todos, menos Csv-4 e Csv-12, com `exit 2` (C2).

**Consolidação** (etapa 7):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && python consolidate-results-java.py
```

## 5. Os 16 bugs

Idade: dias entre a última modificação real do arquivo do gabarito e o commit com bug; com dois arquivos, vale o mais antigo. F: testes que falham na execução com o Jaguar2. Os arquivos estão em `src/main/java/org/apache/commons/csv/`. Datas em UTC.

| Bug | Commit com bug | Gabarito | Idade (dias) | F | Executados | Situação |
|---|---|---|---|---|---|---|
| 1 | 2012-03-27 | `ExtendedBufferedReader.java`: 58 | 9,5 | 1 | 54 | Analisado (piloto) |
| 2 | 2013-04-08 | | | | | Só linhas adicionadas (B2) |
| 3 | 2013-05-03 | | | | | Só linhas adicionadas (B2) |
| 4 | 2013-09-14 | `CSVParser.java`: 288 | 0,0 | 1 | 185 | Não ranqueado (C2) |
| 5 | 2014-03-12 | | | | | Só linhas adicionadas (B2) |
| 6 | 2014-04-08 | | | | | Só linhas adicionadas (B2) |
| 7 | 2014-05-04 | | | | | Só linhas adicionadas (B2) |
| 8 | 2014-05-06 | `CSVFormat.java`: 665 a 671 | 0,0 | 1 | 197 | Analisado |
| 9 | 2014-05-15 | | | | | Só linhas adicionadas (B2) |
| 10 | 2014-06-02 | | | | | Só linhas adicionadas (B2) |
| 11 | 2014-07-10 | `CSVParser.java`: 384 | 21,1 | 1 | 207 | Analisado |
| 12 | 2014-08-27 | `CSVFormat.java`: 219 | 17,2 | 1 | 206 | Não ranqueado (C2) |
| 13 | 2016-01-19 | `CSVFormat.java`: 319; `CSVPrinter.java`: 139 | 107,6 | | | Fora da janela de 3 meses (cabe na de 6) |
| 14 | 2016-07-31 | `CSVFormat.java`: 1039 | 0,5 | 6 | 257 | Analisado |
| 15 | 2017-12-10 | `CSVFormat.java`: 1189 a 1191 | 50,5 | 1 | 290 | Analisado |
| 16 | 2018-05-18 | `CSVParser.java`: 523 e 571 | 3,1 | 1 | 293 | Analisado |

- **Só linhas adicionadas:** 7 dos 16 bugs (44%). A correção só acrescenta código, então não há linha com defeito na versão com bug.
- **Csv-13:** `CSVPrinter.java` teve a última modificação real em 2015-10-03, 16 dias antes do início da janela (2015-10-19). O outro arquivo está dentro. Pela regra estrita (B4), o bug sai.
- **Idade 0,0 (Csv-4 e Csv-8):** o próprio commit com bug modificou o arquivo do defeito. No Csv-4, esse commit só acrescenta Javadoc; houve outras modificações no dia anterior.

## 6. Resultados

### Posição do bug por janela (Ochiai, posição média)

| Bug | Completa | 12 m | 9 m | 6 m | 3 m | Linhas, completa → 3 m | EXAM, completa → 3 m |
|---|---|---|---|---|---|---|---|
| 1 | 105 | 105 | 105 | 105 | 105 | 125 → 125 | 84,0% → 84,0% |
| 8 | 1 | 1 | 1 | 1 | 1 | 28 → 28 | 3,6% → 3,6% |
| 11 | 12,5 | 12,5 | 12,5 | 12,5 | 12,5 | 157 → 138 | 8,0% → 8,0% |
| 14 | 17,5 | 17,5 | 17,5 | 17,5 | 17,5 | 96 → 94 | 18,2% → 18,2% |
| 15 | 1 | 1 | 1 | 1 | 1 | 84 → 82 | 1,2% → 1,2% |
| 16 | 16,5 | 16,5 | **14,5** | **13,5** | 13,5 | 142 → 62 | 11,6% → 9,5% |

### Efeito por janela (soma dos 6 bugs, 632 linhas na execução completa)

| Janela | Linhas mantidas | Bugs que sobem |
|---|---|---|
| 12 meses | 98,9% | 0 |
| 9 meses | 92,7% | 1 |
| 6 meses | 84,3% | 1 |
| 3 meses | 83,7% | 1 |

O número de bugs que sobem é o mesmo nas três fórmulas e nas três regras de empate. Na janela de 3 meses, a fração de linhas mantidas por bug vai de 44% (Csv-16) a 100% (Csv-1 e Csv-8).

### Execução completa × 3 meses (Ochiai, posição média)

| | Completa | 3 meses |
|---|---|---|
| Posição mediana | 14,5 | 13 |
| Top-1 e Top-5 e Top-10 | 2 | 2 |
| Top-20 e Top-30 | 5 | 5 |
| EXAM mediano | 9,8% | 8,7% |
| EXAM médio | 21,1% | 20,7% |

Nenhum bug muda de faixa de Top-n.

### Fórmulas

**Ochiai, Tarantula e Jaccard dão as mesmas posições em todas as combinações** de bug, janela e regra de empate. Em 5 dos 6 bugs só um teste falha, e a ordem é igual por construção. No Csv-14, com 6 testes falhando, 91 das 96 linhas do ranking são executadas pelos 6, inclusive a do defeito; nessas linhas, a ordem depende só de ep.

### Sensibilidade à exclusão de testes

Não se aplica: nenhum teste foi excluído por nós.

## 7. Leitura

**Por que o efeito é pequeno:** a janela é por arquivo, e os arquivos que concentram o ranking são os mais modificados. `CSVFormat.java` e `CSVParser.java` ficam na janela de 3 meses em todos os bugs em que aparecem. O que sai são, em geral, arquivos pequenos e parados:

| Bug | O que sai na janela de 3 meses | Linhas |
|---|---|---|
| Csv-11 | `ExtendedBufferedReader.java` (10), `Token.java` (7), `Assertions.java` (2) | 19 de 157 |
| Csv-14 | `Assertions.java` (2) | 2 de 96 |
| Csv-15 | `Assertions.java` (2) | 2 de 84 |
| Csv-16 | `Lexer.java` (51), `ExtendedBufferedReader.java` (12), `CSVRecord.java` (8), `Token.java` (7), `Assertions.java` (2) | 80 de 142 |

**Csv-1: nenhuma janela remove nada.** Os 7 arquivos do ranking foram modificados entre 2012-03-17 e 2012-03-27, poucos dias antes do bug: o projeto estava em desenvolvimento intenso. Além disso, o defeito fica em 105º de 125 porque a linha está num método chamado a cada caractere lido, executada por 32 dos 53 testes que passam. O topo do ranking é o método `getLineNumber()`, onde o erro aparece, e não onde ele nasce.

**Csv-11: saem 19 linhas e o defeito não sobe.** Todas estavam abaixo dele no ranking.

**Csv-16: o único caso com ganho.** O projeto já estava maduro em 2018, e o `Lexer.java`, parado desde 2017-10-21, sai na janela de 6 meses. O ranking cai a 44%, e o defeito sobe 3 posições.

**Comentários contam como modificação real (A4), e isso aparece aqui.** O commit `431f8236` (2017-08-15, "Remove useless and old SVN @version Javadoc tags") apaga só linhas de comentário em 10 arquivos. É dele a última modificação real de `Assertions.java`, `CSVRecord.java`, `ExtendedBufferedReader.java` e `Token.java` no Csv-16. A modificação anterior desses arquivos é de 2016-08-23 ou mais antiga, então, sem esse commit, os quatro já sairiam na janela de 12 meses. O ranking encolheria mais cedo. Conferi este commit, mas não verifiquei os demais do projeto.

Isso é observação sobre um projeto: a comparação com os projetos Python fica para a análise conjunta.

## 8. Limitações específicas

- **Csv-1 preparado à mão:** é o piloto. Seguiu o mesmo procedimento, com pom equivalente, mas não tem `prepare-summary.json`. Falta prepará-lo de novo com o script, para ficar igual aos outros. Antes disso, convém guardar os arquivos do piloto, que estão na mesma pasta.
- **Bugs só com linhas adicionadas (B2):** 44% do projeto. Parte da literatura trata esses defeitos de omissão marcando uma linha vizinha como gabarito; a conferir na revisão bibliográfica.
- **Limitações do JaCoCo:** 2 dos 8 elegíveis ficaram sem posição (seção 3, itens 6 e 7).
- **Comentários contam como modificação real (A4):** seção 7. Pode esconder o efeito da janela e favorecer a H1.
- **Idade baixa do gabarito:** 3 dos 8 elegíveis têm idade abaixo de 1 dia. A escolha do commit com bug pelo benchmark pode favorecer a H1. A discutir com o orientador.
- **Versão isolada do Defects4J:** o código executado não é um commit do histórico; as datas vêm do commit com bug original.
- **Maven em vez do processo padronizado do Defects4J:** verificado em cada bug (mesmos testes e mesmas falhas), mas o ambiente não é o do benchmark. Os níveis de Java 1.5 foram compilados como 1.6.
- **Um teste falhando em 5 dos 6 bugs:** as três fórmulas não se distinguem.
- **Poucos bugs:** 6 analisados.

## 9. Arquivos

| O quê | Onde (em `experiments/sfl/`) |
|---|---|
| Entradas do inventário | `inventory/csv-query.csv`, `csv-git.csv`, `patches/Csv/` |
| Inventário, histórico e triagem | `inventory/csv-inventory.csv`, `csv-file-history.csv`, `csv-triage.csv` |
| Scripts | `inventory/build-bug-inventory.py`, `collect-file-history.py`, `triage-eligibility.py`; `tool/prepare-bug-java.py`, `run-bug-java.py`, `consolidate-results-java.py` |
| Preparação por bug | `bugs/csv-<n>/` (`prepare-summary.json`, `logs/`, `maven/pom.original.xml`, `maven/pom.xml`, `maven-baseline-reports/`, `maven-jaguar/`) |
| Piloto manual | `bugs/csv-1/`, `docs/csv-1-runbook-pt-br.md`, `docs/csv-1-methodology-pt-br.md` |
| Resultado por bug | `results/csv-<n>-results.csv`, `-ranking.csv`, `-status.json` |
| Tabelas consolidadas | `results/java-bugs.csv`, `java-results.csv` |
| Resumo para a monografia | `docs/sfl-java-writing-handover-pt-br.md` |
