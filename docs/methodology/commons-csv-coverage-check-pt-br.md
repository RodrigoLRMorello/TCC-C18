# Verificação de cobertura do commons-csv (JaCoCo)

> **Situação:** concluída em 07/10/2026, como primeira execução real do fluxo de cobertura
> Java sobre um projeto de produção e a primeira com Maven. Registro complementar à Seção 8 do
> [progresso da implementação](temporal-analysis-implementation-progress-pt-br.md) e par do
> [registro do tornado](tornado-coverage-check-pt-br.md). Não é o resultado oficial do piloto
> (task T25).

## 1. O que foi verificado

- Repositório: [`apache/commons-csv`](https://github.com/apache/commons-csv), primeiro candidato Java da fila.
- Âncora: `26f2e869625ba102f5b6386d9799817e523637f7` (topo da branch `master`, em 03/10/2026), com 2.774 commits na linha principal.
- Ferramenta: JaCoCo 0.8.15 (agente e CLI), os mesmos JARs fixados por SHA-256 do repositório de teste da T07.
- Build e suíte: Maven 3.9.16 sobre Temurin JDK 21.0.12, com a suíte original do projeto (`mvn test`, 985 testes, 11 pulados), executada dentro da imagem do perfil `java-commons-csv`, sem rede e com sistema de arquivos somente leitura.
- Janelas: `full`, 12, 9, 6 e 3 meses, pelo fluxo do piloto (qualificação, consolidação, execução por condição e verificação cruzada).

Foram feitas **quatro execuções completas** do fluxo, como no tornado.

## 2. Janelas

| Janela | Data de corte (UTC) | Arquivos | Linhas de código |
|---|---|---:|---:|
| full | — | 12 | 6.626 |
| 12m | 03/10/2025 | 10 | 6.496 |
| 9m | 03/01/2026 | 10 | 6.496 |
| 6m | 03/04/2026 | 8 | 6.398 |
| 3m | 03/07/2026 | 7 | 6.308 |

A janela de 3 meses tem 7 dos 12 arquivos, mas 95% das linhas de código, porque os arquivos
alterados recentemente são os maiores (`CSVFormat.java` sozinho tem 3.369 linhas).

## 3. Resultados

As quatro execuções deram **exatamente os mesmos números**, arquivo por arquivo: linhas e ramos
cobertos, status do relatório e status de validação. Por isso há uma tabela só.

| Janela | Arquivos | Linhas elegíveis | Cobertas | % linhas | Ramos cobertos |
|---|---:|---:|---:|---:|---:|
| full | 12 | 1.356 | 1.349 | 99,48% | 876 / 896 |
| 12m | 10 | 1.354 | 1.347 | 99,48% | 876 / 896 |
| 9m | 10 | 1.354 | 1.347 | 99,48% | 876 / 896 |
| 6m | 8 | 1.344 | 1.337 | 99,48% | 876 / 896 |
| 3m | 7 | 1.342 | 1.335 | 99,48% | 876 / 896 |

**Verificação cruzada:** restrita = derivada da `full` nas quatro janelas restritas, nas quatro
execuções. Todas as 47 linhas de cada `coverage-results.csv` ficaram com `validation_status = valid`.

**Por arquivo** (janela `full`):

| Arquivo | Linhas elegíveis | Cobertas | Ramos | Menor janela |
|---|---:|---:|---:|---|
| `CSVFormat.java` | 682 | 680 | 448 / 459 | 3m |
| `CSVParser.java` | 181 | 179 | 107 / 110 | 3m |
| `CSVPrinter.java` | 119 | 119 | 51 / 51 | 3m |
| `CSVRecord.java` | 48 | 48 | 36 / 36 | 3m |
| `ExtendedBufferedReader.java` | 108 | 105 | 82 / 86 | 3m |
| `Lexer.java` | 188 | 188 | 152 / 154 | 3m |
| `Token.java` | 16 | 16 | — | 3m |
| `Constants.java` | 2 | 2 | — | 6m |
| `DuplicateHeaderMode.java` | 4 | 4 | — | 9m |
| `QuoteMode.java` | 6 | 6 | — | 9m |
| `CSVException.java` | 2 | 2 | — | full |
| `package-info.java` | 0 | 0 | — | full (não aplicável: não gera classe) |

**Duração de cada condição** (segundos, do comando nativo dentro do contêiner):

| Execução | full | 12m | 9m | 6m | 3m |
|---|---:|---:|---:|---:|---:|
| run-1 | 23,3 | 24,8 | 25,0 | 24,4 | 24,2 |
| run-2 | 23,3 | 22,7 | 22,7 | 22,9 | 21,8 |
| run-3 | 22,9 | 23,0 | 23,2 | 23,0 | 23,8 |
| run-4 | 23,1 | 23,4 | 23,3 | 23,2 | 23,4 |

Restringir a janela não reduziu o tempo: a suíte roda inteira em todas as condições, e o custo
vem do Maven, da compilação e dos testes, não da instrumentação.

## 4. O que a integração com Maven exigiu

O repositório de teste da T07 compila com `javac` direto. O commons-csv foi o primeiro caso com
Maven, e cinco pontos precisaram de tratamento, todos no perfil, sem alterar o adaptador:

1. **O projeto já traz a JaCoCo.** O `commons-parent` ativa o plugin `jacoco-maven-plugin` quando
   existe `src/site/resources/profile.jacoco`, e o plugin coloca o agente dele nos testes. O
   roteiro desliga o plugin com `-Djacoco.skip=true` e passa o nosso agente em `-DargLine`.
   Verificado: com isso, o projeto não grava `target/jacoco.exec`, e só o nosso agente gera dados.
2. **A `argLine` do projeto foi mantida.** Para JDK 21+, o `commons-parent` 105 define
   `argLine = -XX:+EnableDynamicAgentLoading`. Como a nossa `argLine` substitui a dele, o roteiro
   repete essa opção depois do agente.
3. **Um relatório JUnit por classe.** O Surefire grava um XML por classe de teste. O roteiro junta
   todos num único `junit/TEST-surefire.xml` com raiz `<testsuites>`, formato que o adaptador já
   aceita.
4. **Maven sem rede.** As dependências são baixadas na construção da imagem: o código da âncora
   entra pelo Git, fixado no SHA, e a suíte roda uma vez com as mesmas opções do roteiro; depois o
   código é apagado. Nas condições, o Maven roda com `-o`, usando o repositório da imagem como
   repositório de reserva somente leitura (`-Dmaven.repo.local.tail=/opt/m2`) e escrevendo em `/tmp`.
5. **O *entrypoint* da imagem Maven foi desligado**, porque ele escreve em `/root/.m2`, o que o
   sistema somente leitura e o usuário sem privilégio não permitem.

## 5. Achados

### 5.1. A condição `full` precisa de filtro

A execução de referência, sem filtro, instrumenta tudo o que a JVM carrega, inclusive classes do
JDK como `java.sql.DriverManager`. O adaptador recusa esse resultado como `full`
(`filter-not-applied`). O fluxo do piloto já faz o certo: a condição `full` roda com o filtro das
19 classes do projeto, e a referência só serve para o inventário.

### 5.2. O ID da imagem muda a cada construção

Construindo a mesma imagem duas vezes, com cache, o Docker 29 dá dois IDs diferentes. Verificado:
as 15 camadas, a configuração e o **manifesto da imagem são idênticos** (`sha256:56ad12fe…`). O
que muda é o atestado de proveniência que o BuildKit acrescenta, com o horário da construção. O ID
que o Docker mostra é o digest do índice OCI (manifesto mais atestado).

Consequência para o piloto: o ambiente é o mesmo em todas as execuções, mas o digest registrado
muda a cada construção, inclusive no tornado. Para que o digest identifique o ambiente congelado,
como a proposta pretende, há duas saídas: construir sem atestado (`--provenance=false`) ou
registrar o digest do manifesto da imagem. A decisão fica para o protocolo.

### 5.3. A cobertura do commons-csv é alta demais para diferenciar janelas

O próprio projeto exige no build 99% de linhas cobertas (`commons.jacoco.lineRatio`). Com 99,48%
em todas as janelas, não há espaço para a restrição temporal mostrar diferença. O fluxo funcionou,
mas, para a pergunta da pesquisa, esse projeto quase não discrimina.

### 5.4. A suíte é estável

Ao contrário do tornado, em que uma de quatro execuções divergiu numa corrida de tempo do asyncio,
as quatro execuções do commons-csv foram idênticas.

## 6. Limitações

- **Quatro execuções.** Mostram estabilidade nesta amostra, não garantem ausência de variação.
- **A exploração usou rede.** Os passos exploratórios rodaram num contêiner Maven com acesso à
  rede para baixar dependências; só as execuções oficiais rodaram sem rede.
- **Os números não são comparáveis com Python.** A JaCoCo conta linhas com instruções e o
  coverage.py conta instruções analisadas.

## 7. Reprodução

A imagem é construída a partir de
[`profiles/java-commons-csv/`](../../tools/temporal-analysis/profiles/java-commons-csv/). Os
scripts de exploração ficam fora do repositório, em `~/Repositories/pilot-repos/exploration-java/`:

- `mine_windows.py`: mineração das janelas;
- `coverage.sh`: protótipo do roteiro, usado nos passos exploratórios;
- `check_adapter.py <saída>`: passa uma execução pelo `read_evidence` e pelo `qualify` do
  adaptador e materializa os filtros;
- `compare_windows.py`: compara a restrita de 3 meses com a derivada da `full`;
- `run_flow.py <rótulo>`: fluxo completo, com saída em `out/<rótulo>/` e artefatos em `flow/<rótulo>/`;
- `repeat.sh`: repete o fluxo para run-2 a run-4.
