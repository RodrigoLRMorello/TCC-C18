# Guia técnico: reprodução do Csv-1 (Defects4J) e teste do Jaguar2

Sessão de 2026-10-04. Frente de SFL (Rodrigo). Laboratório: `C:\Users\rodmo\Documents\TCC\experiments\sfl\`. É o par Java do `thefuck-1-runbook-pt-br.md`.

## 1. Resumo

- **Objetivo:** rodar um bug Java real de ponta a ponta, do benchmark até o ranking de SFL, e decidir se a ferramenta pronta (Jaguar) serve ou se precisamos de plano B, como no Python.
- **Bug:** Csv-1 do Defects4J (projeto commons-csv). O leitor só conta uma linha nova quando encontra `\n`; arquivos que usam só `\r` ficam com o contador parado em 0.
- **Reprodução:** o teste do bug falha na versão buggy e a suíte inteira passa na fixed. ✅
- **Jaguar2:** enxergou os 54 testes, inclusive o que falha, com cobertura exata por teste. As notas batem com o cálculo à mão. ✅
- **Ranking:** o bug ficou na posição **103 / 105 / 107** (otimista / média / pessimista) de 125 linhas suspeitas. O topo é a linha onde o erro *aparece* (`getLineNumber()`), não onde ele é *causado*.
- **Conclusão:** **no Java não precisamos de plano B.** Falta só converter a saída do Jaguar2 para o formato comum.

## 2. Glossário rápido

| Termo | Significado |
|---|---|
| Defects4J | Benchmark de bugs Java reais. É um conjunto de scripts Perl com o comando `defects4j` |
| Dockerfile | A **receita** de um ambiente Linux (base, programas, configurações) |
| Imagem | O ambiente pronto, construído a partir da receita (`defects4j:3.0.1`) |
| Contêiner | Uma cópia descartável da imagem, onde você trabalha |
| Volume | Um "disco" do Docker que **não some** quando o contêiner fecha. Fica fora do Windows e é rápido |
| `buggy` / `fixed` | Versão com bug (`1b`) / versão corrigida (`1f`) |
| Classpath | Lista de pastas e `.jar` onde o Java procura as classes |
| Agente JaCoCo | Programa que "observa" o Java rodando e marca as linhas executadas |
| cef / cnf | Testes que **falham** e executam / não executam a linha |
| cep / cnp | Testes que **passam** e executam / não executam a linha |

## 3. Onde fica cada coisa

```
SEU WINDOWS (experiments\sfl\)
├── docker\defects4j\Dockerfile        receita do Defects4J (oficial + 1 edição)
├── docker\defects4j-build.log         log do build da imagem
└── bugs\csv-1\                        resultados copiados do volume (seção 11)

IMAGEM "defects4j:3.0.1" (dentro do Docker, 5,48 GB)
└── /defects4j/                        Defects4J v3.0.1 + repositórios de todos os projetos
    ├── framework/projects/Csv/        dados dos 16 bugs do Csv (commits, patches)
    └── project_repos/commons-csv.git  repositório do commons-csv

VOLUME "sfl-d4j-work" (aparece como /work dentro do contêiner)
├── csv-1/buggy/                       checkout 1b (com o histórico do commons-csv)
├── csv-1/fixed/                       checkout 1f
├── csv-1/buggy-*.txt / .log / .exec   listas, classpath, log e dados do JaCoCo
└── tools/
    ├── jaguar2/                       código do Jaguar2 no commit c5465a4 (compilado)
    ├── m2/                            dependências baixadas pelo Maven
    ├── jaguar2-runtime/               os 11 jars que o Jaguar2 precisa (sem JUnit)
    ├── jacocoagent-0.8.11.jar         agente do JaCoCo
    └── jaguar2-build.log
```

**Diferença em relação ao Python:** no thefuck-1 você clonou o projeto no Windows e trabalhou em `/lab`. Aqui o `defects4j checkout` só existe dentro da imagem, então os checkouts são feitos dentro do contêiner, no volume. `/lab` serve só para copiar resultados para fora.

## 4. Fase 1: imagem do Defects4J

**Por que Docker e não WSL:** é o mesmo modelo de ambiente do Python, e a receita pode ser versionada e repetida pelo grupo.

**Requisitos oficiais (README v3.0.1):** Java 11, git, svn, perl, cpanm e o fuso `TZ=America/Los_Angeles`. O Dockerfile oficial já cobre todos.

```bash
docker info --format '{{.ServerVersion}} | CPUs: {{.NCPU}} | Mem: {{.MemTotal}}'
# 29.8.0 | CPUs: 12 | Mem: 8162779136

curl --create-dirs -o /c/Users/rodmo/Documents/TCC/experiments/sfl/docker/defects4j/Dockerfile https://raw.githubusercontent.com/rjust/defects4j/v3.0.1/Dockerfile
```

**A única edição (linha 39):** o arquivo oficial clona a `master`, que já tem 7 commits depois da v3.0.1 (um deles muda o projeto Codec). Trocamos por:

```dockerfile
# Pinned to the v3.0.1 tag (the official file clones master, which moved after the release)
RUN git clone --branch v3.0.1 https://github.com/rjust/defects4j.git defects4j
```

Salvar com fim de linha **LF**. Com CRLF, as linhas `RUN ... \` quebram.

```bash
docker build --progress=plain -t defects4j:3.0.1 C:/Users/rodmo/Documents/TCC/experiments/sfl/docker/defects4j 2>&1 | tee C:/Users/rodmo/Documents/TCC/experiments/sfl/docker/defects4j-build.log
```

| Etapa do build | Tempo |
|---|---|
| `apt-get install` (Java 11, svn, perl…) | 115 s |
| `git clone --branch v3.0.1` → commit `6d54320` | 14 s |
| `cpanm --installdeps` (45 módulos Perl) | 310 s |
| `init.sh` (repositórios, Major, EvoSuite, Randoop, Gradle) | 169 s |

Resultado: imagem `defects4j:3.0.1`, ID `ad1ba2ff8415`, 5,48 GB. Os 2 avisos no final (`MAINTAINER`, `ENV` sem `=`) são do arquivo oficial e são inofensivos.

**O que a receita NÃO fixa:** os pacotes do `apt` e os módulos Perl vêm na versão do dia do build. O que congela o ambiente é a imagem construída. Registrar: Dockerfile + tag v3.0.1 + ID da imagem + data do build (04/10/2026).

## 5. Fase 2: volume e contêiner

```bash
docker volume create sfl-d4j-work
MSYS_NO_PATHCONV=1 docker run --rm -it -v sfl-d4j-work:/work -v "C:/Users/rodmo/Documents/TCC/experiments/sfl:/lab" -w /work defects4j:3.0.1 bash
```

| Peça | Função |
|---|---|
| `MSYS_NO_PATHCONV=1` | Impede o Git Bash de trocar `/work` por `C:/Program Files/Git/work` |
| `--rm` | Apaga o contêiner ao sair (o volume e a imagem ficam) |
| `-v sfl-d4j-work:/work` | Volume em `/work`: onde ficam os checkouts |
| `-v "C:/...sfl:/lab"` | Pasta do Windows em `/lab`: só para copiar resultados |

O prompt vira `root@<id>:/work#`. Todos os comandos das seções 6 a 11 são dentro do contêiner.

## 6. Fase 3: dados do bug, checkouts e ground truth

```bash
defects4j info -p Csv -b 1
```

| Campo | Valor |
|---|---|
| Commit fixed | `de1838ea067f3fbc4c7c21b9eeae077c739ecb73` (2012-03-27) |
| Commit buggy original | `0833f45bffd40f44ba6f294d84e9bac8a9ba0a37` (do `active-bugs.csv`) |
| Relato | CSV-75 |
| Teste que dispara | `org.apache.commons.csv.CSVParserTest::testGetLineNumberWithCR` |
| Classe modificada | `org.apache.commons.csv.ExtendedBufferedReader` |

**Como o Defects4J monta a versão buggy** (lido em `framework/core/Project.pm`, função `checkout_vid`): pega o commit **fixed**, remove os testes quebrados/instáveis, aplica o patch `1.src.patch` (que **desfaz só a correção**) e marca tudo com tags. Por isso buggy e fixed diferem só nas linhas do conserto ("bug isolado"). O código buggy não é igual ao commit `0833f45b`.

```bash
defects4j checkout -p Csv -v 1b -w /work/csv-1/buggy
defects4j checkout -p Csv -v 1f -w /work/csv-1/fixed
diff -r --exclude=.git /work/csv-1/buggy /work/csv-1/fixed
```

Todas as etapas do checkout terminam em `OK`. O diff mostra só:
- `.defects4j.config`: `vid=1b` contra `vid=1f` (rótulo, não é código);
- `ExtendedBufferedReader.java`, **linha 58**:

```
<         if (current == '\n') {
>         if (current == '\r' || (current == '\n' && lastChar != '\r')) {
```

**Ground truth do Csv-1: `ExtendedBufferedReader.java`, linha 58** (linha modificada, lado buggy).

**Histórico (correção de 04/10):** a pasta do checkout **tem** o histórico do commons-csv. O `git log` mostra os 4 commits do Defects4J (`D4J_Csv_1_*`) em cima de `de1838ea CSV-75 …`, e as tags de release do projeto estão presentes. O repositório completo também está na imagem, em `/defects4j/project_repos/commons-csv.git`.

## 7. Fase 4: reproduzir o bug

```bash
defects4j compile -w /work/csv-1/buggy
time defects4j test -w /work/csv-1/buggy
time defects4j test -w /work/csv-1/fixed
wc -l /work/csv-1/buggy/all_tests /work/csv-1/fixed/all_tests
```

| Versão | Falhas | Testes (`all_tests`) | Tempo (`real`) |
|---|---|---|---|
| buggy | **1** (`testGetLineNumberWithCR`) | 54 | 1,7 s |
| fixed | **0** | 54 | 2,5 s |

**Não houve teste quebrado pelo ambiente**, ao contrário do thefuck-1. O Defects4J já remove esses testes no checkout (etapa `Excluding broken/flaky tests`, editando os arquivos de teste). Atenção: isso vale para os testes rodados a partir do checkout, então também vale para o Jaguar2.

## 8. Fase 5: compilar o Jaguar2

**Por que o Jaguar2 e não o Jaguar original:** o original (CLI 0.0.1, de 2018) está parado desde 2021. O Jaguar2 está ativo. A escolha será validada com o Prof. Higor em 06/10.

**Por que compilar:** a versão publicada (0.0.2, nov/2023, no Maven Central) só funciona dentro de projetos Maven. O `JaguarTestRunner` (linha de comando) e o formatter para Ant foram criados em out/2025 e só existem no código do GitHub.

```bash
git clone https://github.com/saeg/jaguar2.git /work/tools/jaguar2
git -C /work/tools/jaguar2 checkout c5465a4e946ea88b9e44baf3d14d2e4f39b1c8f8
cd /work/tools/jaguar2 && ./mvnw --batch-mode --no-transfer-progress -Dmaven.repo.local=/work/tools/m2 install 2>&1 | tee /work/tools/jaguar2-build.log
```

- O commit `c5465a4` (23/10/2025) é a versão de desenvolvimento 0.0.3-SNAPSHOT. Não existe tag, então fixamos pelo hash.
- `-Dmaven.repo.local=/work/tools/m2` guarda as dependências no volume; sem isso elas sumiriam com o contêiner.
- Resultado: **BUILD SUCCESS**, 28 módulos, 1 min 32 s, com Java 11 da própria imagem.

**Conferência do exemplo** (o `BUILD SUCCESS` não basta, porque o exemplo roda com `failOnError=false`):

```bash
cd /work/tools/jaguar2/jaguar2-examples/jaguar2-example-cli-junit4-jacoco/target && ls && ls dependency && cat jaguar2.csv
```

O exemplo gerou `jaguar2.csv` e `jaguar2.xml`. Conferência à mão: `IntArray,17,2,0,3,0,0.632456` → 2 / √(2 × 5) = 0,632456 ✅.

## 9. Fase 6: rodar o Jaguar2 no Csv-1

### 9.1 As peças

| Peça | Como obtivemos |
|---|---|
| Agente JaCoCo **0.8.11** (mesma versão do `org.jacoco.core` do Jaguar2) | `find /work/tools/m2 -name "org.jacoco.agent*.jar"` → `org.jacoco.agent-0.8.11-runtime.jar` |
| Classes de teste (5) | `defects4j export -p tests.all -w /work/csv-1/buggy -o /work/csv-1/buggy-tests-all.txt` |
| Classpath dos testes | `defects4j export -p cp.test -w /work/csv-1/buggy -o /work/csv-1/buggy-cp-test.txt` |
| Pasta das classes de produção | `defects4j export -p dir.bin.classes -w /work/csv-1/buggy -o /work/csv-1/buggy-dir-bin-classes.txt` → `target/classes` |

As 5 classes de teste: `CSVFormatTest`, `CSVLexerTest`, `CSVParserTest`, `CSVPrinterTest`, `ExtendedBufferedReaderTest`.

### 9.2 Qual JUnit

O `cp.test` tem várias versões do JUnit (3.8.1, 4.10, 4.11, 4.12), porque serve aos 16 bugs do Csv. O Java usa a classe do **primeiro** `.jar` da lista, que é o `junit-4.10.jar`. Esse é o JUnit com que o `defects4j test` rodou.

**Decisão:** classpath do Defects4J **primeiro** e depois só os jars do Jaguar2, **sem** o JUnit 4.13.2 e o hamcrest dele. Assim o Jaguar2 só observa, sem mudar como os testes rodam.

```bash
D=/work/tools/jaguar2/jaguar2-examples/jaguar2-example-cli-junit4-jacoco/target/dependency && mkdir -p /work/tools/jaguar2-runtime && cp $D/jaguar2-*.jar $D/org.jacoco.core-0.8.11.jar $D/asm-*.jar /work/tools/jaguar2-runtime/ && cp /work/tools/m2/org/jacoco/org.jacoco.agent/0.8.11/org.jacoco.agent-0.8.11-runtime.jar /work/tools/jacocoagent-0.8.11.jar && ls /work/tools/jaguar2-runtime /work/tools/jacocoagent-0.8.11.jar
```

Esperado: 11 jars (3 ASM, 7 Jaguar2, JaCoCo core) e o agente separado.

### 9.3 O comando

```bash
cd /work/csv-1/buggy && time java -javaagent:/work/tools/jacocoagent-0.8.11.jar=destfile=/work/csv-1/buggy-jacoco.exec -Djaguar2.classesDirs=target/classes -cp "$(cat /work/csv-1/buggy-cp-test.txt):/work/tools/jaguar2-runtime/*" br.usp.each.saeg.jaguar2.junit.JaguarTestRunner $(cat /work/csv-1/buggy-tests-all.txt) 2>&1 | tee /work/csv-1/buggy-jaguar2-run.log
```

| Peça | Função |
|---|---|
| `cd /work/csv-1/buggy` | O Jaguar2 grava em `target/` relativo à pasta atual |
| `-javaagent:...=destfile=...` | Liga o JaCoCo; os dados brutos ficam fora do checkout |
| `-Djaguar2.classesDirs=target/classes` | Só o código de produção entra no ranking |
| `-cp "<cp.test>:/work/tools/jaguar2-runtime/*"` | Classpath: Defects4J primeiro (JUnit 4.10) + Jaguar2 |
| `JaguarTestRunner <classes>` | Roda as 5 classes de teste com o Jaguar2 |

**Não use `output=none` no agente.** No JaCoCo 0.8.11 esse modo ignora o pedido de zerar a cobertura que o Jaguar2 faz entre testes. A cobertura se acumularia de um teste para o outro, sem erro nenhum.

**Saída:** `.....................I..............E...................`, `Tests run: 54,  Failures: 1`, o mesmo teste e a mesma mensagem (`expected:<1> but was:<0>`, `CSVParserTest.java:510`), 1,6 s. O `I` é um teste com `@Ignore`: não conta nos 54 e não entra no espectro. O código de saída do comando é 1, porque um teste falha. Isso é esperado.

## 10. Fase 7: o ranking

### 10.1 Como ler o `jaguar2.csv`

Formato: `classe,linha,cef,cnf,cep,cnp,ochiai`. Só aparecem as linhas com Ochiai > 0, ou seja, executadas por pelo menos um teste que falha.

```bash
cd /work/csv-1/buggy/target && grep -o '<tests[^>]*>' jaguar2.xml && wc -l < jaguar2.csv && sort -t, -k7,7gr jaguar2.csv | nl | head -15 && sort -t, -k7,7gr jaguar2.csv | nl | grep 'ExtendedBufferedReader,58,'
awk -F, '$7 > 0.174078 {maior++} $7 == 0.174078 {igual++} END {print "maiores:", maior, " iguais:", igual}' jaguar2.csv
```

### 10.2 Resultado

- XML: `<tests fail="1" pass="53">` ✅
- 125 linhas suspeitas, em 7 classes (CSVLexer 28, CSVFormat 27, CSVParser 24, Lexer 21, ExtendedBufferedReader 14, Token 7, CSVRecord 4).

| Posição | Linha | cef | cep | Ochiai | O que é |
|---|---|---|---|---|---|
| 1 | `CSVParser:249` | 1 | 2 | 0,577 | `return lexer.getLineNumber();`: o método que o teste chama |
| 2 | `CSVFormat:367` | 1 | 5 | 0,408 | `withLineSeparator(...)`: o teste usa `withLineSeparator("\r")` |
| 3–4 | `CSVParser:107–108` | 1 | 11 | 0,289 | |
| … | | | | | |
| **103–107** | **`ExtendedBufferedReader:58`** (bug) | 1 | **32** | **0,174** | `if (current == '\n')` |

Conta à mão: 1 / √(1 × 33) = 0,174078 ✅

**Empate da linha 58:** 102 linhas com nota maior; 5 com nota igual. As cinco são as linhas 57, 58, 61 e 62 do `read()` e a 76 (`readAgain()`).

| Regra | Cálculo | Posição |
|---|---|---|
| Competição ("1224", otimista) | 102 + 1 | **103** |
| Média | 102 + (5 + 1) / 2 | **105** |
| Pior caso ("1334") | 102 + 5 | **107** |

Fora de qualquer Top-n (5, 10, 20, 30). O EXAM ainda não pode ser calculado: falta o total de linhas executáveis (seção 13).

### 10.3 Por que o bug ficou tão para baixo

A linha 58 está no `read()`, chamado para **cada caractere** lido, e 32 dos 53 testes que passam a executam. Com um único teste falhando, a fórmula pergunta, na prática, "quão poucos testes que passam executam esta linha?". A primeira colocada é o `getLineNumber()`, que quase nenhum outro teste chama. O SFL apontou **onde o erro aparece** (a leitura do contador), e não **onde ele é causado** (a linha que deveria incrementar o contador). A linha 59 (`lineCounter++`) nem aparece, porque com `\r` o teste que falha nunca entra nela.

### 10.4 Com um teste falhando, as três fórmulas dão o mesmo ranking

Toda linha suspeita tem cef = 1 e cnf = 0 (conferido nas 125). Com F = 1 e P = 53:

| Fórmula | Vira | Linha 58 | Posições |
|---|---|---|---|
| Ochiai | 1 / √(1 + cep) | 0,174 | 103 / 105 / 107 |
| Tarantula | 1 / (1 + cep/53) | 0,624 | 103 / 105 / 107 |
| Jaccard | 1 / (1 + cep) | 0,030 | 103 / 105 / 107 |

As três só diminuem quando o cep aumenta, então a ordem é idêntica (conferido com `awk` no CSV). Comparar fórmulas só faz diferença em bugs com dois ou mais testes falhando.

## 11. Copiar os resultados para o Windows

```bash
mkdir -p /lab/bugs/csv-1 && cp /work/csv-1/buggy/target/jaguar2.csv /work/csv-1/buggy/target/jaguar2.xml /work/csv-1/buggy-jaguar2-run.log /work/csv-1/buggy-tests-all.txt /work/csv-1/buggy-cp-test.txt /work/csv-1/buggy-dir-bin-classes.txt /work/tools/jaguar2-build.log /lab/bugs/csv-1/ && ls -la /lab/bugs/csv-1
```

## 12. Armadilhas encontradas

| Armadilha | Sintoma | Solução |
|---|---|---|
| Dockerfile oficial clona a `master` | Versão do Defects4J depende do dia do build | `git clone --branch v3.0.1` |
| Editar o Dockerfile no Windows | CRLF quebra os `RUN ... \` | Salvar em LF |
| `curl: (23) Failed writing received data` no `init.sh` | Parece erro de disco | Bug de aspas no script (argumento vazio); o script tenta de novo e todos os downloads terminam em `Downloaded` |
| Trabalhar na pasta `/lab` | Lento (thefuck: ~7 min contra ~15 s) | Checkouts no volume; `/lab` só para resultados |
| Jaguar2 0.0.2 do Maven Central | Não tem `JaguarTestRunner` nem formatter Ant | Compilar o commit `c5465a4` |
| `BUILD SUCCESS` do Jaguar2 | O exemplo roda com `failOnError=false` | Conferir o `jaguar2.csv` do exemplo |
| Vários JUnit no `cp.test` | Risco de mudar como os testes rodam | Classpath do Defects4J primeiro; não incluir o JUnit do Jaguar2 |
| Agente JaCoCo com `output=none` | Cobertura acumula entre testes, sem erro | Deixar o agente gravar o `destfile` |
| Formatter Ant do Jaguar2 | Pelo código, parece regravar o CSV a cada classe de teste (não testado) | Usar o `JaguarTestRunner` com todas as classes de uma vez |
| `junit.framework.AssertionFailedError` no `defects4j info` | Parece JUnit 3 | Os testes são JUnit 4 (o rastro mostra `org.junit.Assert`); provavelmente a mensagem vem da adaptação feita pelo Ant |

## 13. Como repetir com outro bug do Defects4J

| Variável | De onde vem | Csv-1 |
|---|---|---|
| Projeto e id | sua escolha | `Csv`, `1` |
| Teste que dispara e classe modificada | `defects4j info -p <P> -b <id>` | `testGetLineNumberWithCR`, `ExtendedBufferedReader` |
| Commits buggy original e fixed | `defects4j query -p <P> -q "revision.id.buggy,revision.date.buggy,revision.id.fixed,revision.date.fixed"` | `0833f45b` / `de1838ea` |
| Ground truth | `diff -r` entre `buggy` e `fixed` (ou `framework/projects/<P>/patches/<id>.src.patch`) | linha 58 |
| Classes de teste, classpath, classes de produção | `defects4j export -p tests.all` / `cp.test` / `dir.bin.classes` | 5 classes / … / `target/classes` |
| Versão do JUnit dos testes | primeiro `junit-*.jar` do `cp.test` | 4.10 |

Ordem: info → checkout buggy e fixed → diff (ground truth) → compile e test nas duas → contar `all_tests` → exports → rodar o Jaguar2 no buggy → conferir o total de testes no XML → ranking e empates → copiar para `/lab`.

## 14. Python × Java, lado a lado

| Item | thefuck-1 (Python) | Csv-1 (Java) |
|---|---|---|
| Ambiente | Imagem `python:3.7` pronta | Imagem `defects4j:3.0.1` construída por nós |
| Checkout | Manual, com git, no Windows | `defects4j checkout`, no volume |
| Testes quebrados pelo ambiente | 1 (`go`), excluído à mão | 0 (o Defects4J já remove) |
| Ferramenta | CharmFL 1.9.3 | Jaguar2 (commit `c5465a4`) |
| Vê o teste que falha? | ❌ (parametrizado descartado) | ✅ |
| Cobertura por caso | ❌ | ✅ |
| Saída | Notas arredondadas (2 casas) | Contagens + Ochiai (6 casas) |
| Plano B necessário? | Sim | **Não** |

## 15. Pendências

- **Terça, 06/10, com o Prof. Higor:**
  - validar o uso do Jaguar2 em vez do Jaguar original;
  - o Jaguar2 necessário não tem versão publicada (usamos o commit `c5465a4`): há previsão de uma 0.0.3?
  - com 1 teste falhando, as três fórmulas dão o mesmo ranking: isso deve influenciar a escolha dos bugs?
- **Denominador do EXAM:** o Jaguar2 só exporta linhas com nota > 0. O total de linhas executáveis precisa vir de outro lugar (por exemplo, `jacococli report` com o `buggy-jacoco.exec` e `target/classes`). A definir junto com a decisão 4 do thefuck-1.
- **Janelas do Csv-1:** data do commit buggy original (`defects4j query ... revision.date.buggy`) e `git log --first-parent` no histórico (seção 6).
- **Adaptador Java:** converter o `jaguar2.csv` para o formato comum de espectro. As fórmulas saem das contagens.
- Rodar o Jaguar2 na `fixed` não é necessário: sem teste falhando, toda nota é 0.
