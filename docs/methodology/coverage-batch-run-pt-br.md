# Rodada de cobertura nos repositórios aprovados

> **Situação:** em andamento (iniciada em 26/10/2026). Este documento é atualizado a cada
> repositório processado. As seções "Resumo", "Situação por repositório" e "Observações por
> repositório" são **geradas** dos arquivos de dados por
> [`tools/coverage-batch/update-docs.py`](../../tools/coverage-batch/update-docs.py); o restante é
> escrito à mão. Não é o resultado oficial do piloto (task T25): é uma varredura exploratória.

## 1. Objetivo

Rodar o fluxo de cobertura do piloto (coverage.py em Python, JaCoCo em Java) nos 44 repositórios
aprovados na triagem de testes (`tests_approved = approved` em
[`data/processed/repository-test-validation-results.csv`](../../data/processed/repository-test-validation-results.csv):
24 Java e 20 Python), nas cinco janelas temporais (`full`, 12, 9, 6 e 3 meses), e guardar os
resultados em arquivos fáceis de analisar. A pergunta de fundo é a da hipótese central: quanto a
cobertura e o custo mudam quando a análise se restringe ao código modificado recentemente.

Duas execuções anteriores serviram de prova do método:
[tornado](tornado-coverage-check-pt-br.md) (coverage.py) e
[commons-csv](commons-csv-coverage-check-pt-br.md) (JaCoCo com Maven).

## 2. Método

### 2.1. Fluxo por repositório

Cada repositório passa pelos mesmos serviços do piloto (`pilot_flow.py`), um de cada vez:

1. **Clone completo** e escolha da âncora: o topo da branch padrão no momento da execução, com o
   SHA registrado. Clones rasos são recusados pela mineração.
2. **Mineração** das cinco janelas a partir do histórico da linha principal
   (`mine_unit`): cada janela contém os arquivos de produção modificados desde a data de corte
   (3, 6, 9 e 12 meses antes do commit âncora), e `full` contém todos.
3. **Imagem** do ambiente (única etapa com rede): base fixada por digest, ferramenta de cobertura
   fixada por hash e dependências do projeto resolvidas uma vez a partir da âncora. A imagem é
   construída com `--provenance=false`, para o ID não mudar a cada construção (achado do
   [commons-csv](commons-csv-coverage-check-pt-br.md#52-o-id-da-imagem-muda-a-cada-construção)).
4. **Qualificação:** execução de referência (inventário de linhas executáveis) e prova restrita a
   um arquivo.
5. **Cinco condições**, uma por janela, com a suíte original inteira em cada uma. Em todas as
   execuções do projeto: **sem rede, sistema de arquivos somente leitura, usuário sem
   privilégios**, fuso UTC e locale `C.UTF-8`.
6. **Verificação cruzada:** o resultado de cada janela restrita deve ser igual ao resultado da
   `full` recortado nos mesmos arquivos. Qualquer diferença marca a rodada como `failed`. Um
   resultado `failed` pode ser aceito depois como válido, com o critério da Seção 2.6.

### 2.2. Ordem

Do menor para o maior número de **linhas de produção** na ponta da branch padrão (contadas com
um clone raso por [`measure-order.py`](../../tools/coverage-batch/measure-order.py) e guardadas em
`coverage-batch-order.csv`), **alternando Java e Python**. Quando uma linguagem acaba, a outra
continua. A contagem serve só para ordenar; as linhas por janela vêm da mineração.

### 2.3. Decisões e limites

| Tema | Decisão |
|---|---|
| Escopo | 44 repositórios aprovados |
| Repetições | **Uma** execução completa por repositório (a estabilidade das suítes aparece na verificação cruzada, não em repetições) |
| Testes que falham no ambiente isolado | **Excluídos por ID** (classe, em Maven; teste, em pytest) em **todas** as janelas, para manter a mesma suíte. Lista e motivo em `coverage-batch-deselected-tests.csv` |
| Tempo | **30 minutos** por execução da suíte (`timeout_seconds` do perfil) |
| Ajustes | Até **2 rodadas** de ajuste do ambiente (dependência, build, configuração) por repositório. Acima disso o repositório fica `blocked`, com a etapa e o motivo |
| Repetição automática | Nenhuma. Uma condição que falha continua falhada |
| Memória e disco | Um repositório por vez; ao fim, clone, imagem e cache são apagados e os artefatos nativos ficam compactados em `batch-raw/` (fora do repositório). A rodada para se o disco livre cair abaixo de 10 GB. Desde 14/11/2026, cada contêiner tem um teto de **5 GB** de memória, sem swap (`DEFAULT_MEMORY_LIMIT` em `oci_executor.py`). Desde 15/11/2026, uma máquina com mais memória aumenta o teto pela variável de ambiente `TCC_CONTAINER_MEMORY` (por exemplo, `12g`). Quando é diferente do padrão, o valor usado fica registrado nas observações do repositório, a partir do celery. Uma suíte que passar do teto é encerrada dentro do contêiner (código 137) e a execução falha. Antes disso, um diagnóstico do celery sem teto esgotou a memória da máquina e a travou. Nos repositórios Java, a JVM calcula o heap padrão a partir do teto do contêiner, e não mais da memória da máquina. Os contêineres também não gravam core dumps (`--ulimit core=0`, `CORE_LIMIT`): algumas suítes derrubam processos de propósito, e cada dump ia parar no disco da máquina, fora do contêiner (1,8 GB nas rodadas de 13/11). Um processo que cai continua caindo; só o arquivo não é gravado |

### 2.4. Desvios em relação à proposta do piloto

- **Exclusão de testes.** A proposta exige a suíte original completa. Aqui, testes que já falham
  na execução de referência dentro do ambiente isolado (por exemplo, os que dependem de rede) são
  excluídos de todas as janelas, o que mantém a comparação entre janelas válida, mas **não** é a
  suíte original completa. Cada exclusão está registrada.
- **Uma execução por repositório** (e não as quatro dos registros de tornado e commons-csv).
- **Âncora no dia da execução.** As âncoras são o topo da branch padrão em 26/10/2026 ou depois
  (SHA em `coverage-batch-repositories.csv`), não a data da triagem.
- **Não substitui a fila oficial do piloto** (Seção 3.2 da proposta): todos os 44 são tratados como
  unidades gerais de cobertura, sem qualificar mutação nem localização de falhas.

### 2.5. Resultado de uma condição

Uma condição fica `completed` quando a suíte passou, o filtro foi comprovado e o relatório nativo
foi reconciliado com o inventário. Arquivos da janela que a suíte nunca importa entram com
cobertura zero validada (`report_status = validated-zero` no coverage.py) e arquivos sem código
executável ficam `not-applicable`, como no contrato do piloto.

Desde 15/11/2026, nos projetos Gradle, uma condição também falha quando alguma tarefa falha por
outro motivo além de testes reprovados. A única exceção é não haver nenhum teste, quando todas as
classes de teste de um projeto foram excluídas. O Gradle usa o mesmo código de saída (1) para
testes reprovados e para qualquer outra tarefa que falhe. Uma tarefa de teste que nem começa não
deixa resultados nem dados de execução, e a medição perderia aquele projeto sem aviso: foi o que
aconteceu no spring-session (Seção 2.6). Os logs de todos os resultados Java foram conferidos, e
só o spring-session foi afetado. No Maven, o código 1 também cobre as duas situações, mas nenhum
resultado perdeu módulo. As únicas falhas, na guava e no maven, são do último módulo da build, que
não tem testes, e acontecem depois de todos os testes.

Classes que a build gera a partir de modelos ou processadores de anotação não têm arquivo fonte
versionado, e o piloto associa cada classe a um arquivo do repositório. Por isso, a linha de base
deixa essas classes fora do relatório JaCoCo. No Maven isso já valia (`target/generated-sources`,
caso do jackson-dataformat-xml). No Gradle passou a valer em 16/11/2026 (`build/generated*`),
quando o junit-framework chegou ao relatório com o enum `JRE`, gerado de um modelo jte (57
linhas). Um arquivo gerado com o nome de um arquivo versionado de uma raiz de produção continua no
relatório. Os resultados Gradle já salvos não mudam: um relatório com uma classe gerada teria sido
recusado (`untraceable-class`).

O mesmo vale, desde 16/11/2026, para os fontes versionados de outros conjuntos de fontes que a
build compila junto com as classes principais, fora das raízes de produção. O spring-boot compila
em três módulos (`spring-boot-cli`, `spring-boot-configuration-metadata` e
`spring-boot-configuration-processor`) uma cópia da biblioteca JSON do Android, que fica em
`src/json-shade/java`, num pacote próprio de cada módulo. A linha de base do spring-boot rodou os
19.015 testes sem falhas, mas foi recusada porque o relatório tinha essas 18 classes, e os seus
arquivos não estão nas raízes de produção. Agora o driver Gradle também deixa fora do relatório
as classes de primeiro nível dos arquivos `.java` em `src/<conjunto>/java` (exceto `main` e
`test`) que não têm um arquivo de mesmo caminho numa raiz de produção. O escopo da medição
continua sendo o das raízes de produção. As janelas não mudam, porque vêm da mineração dessas
raízes. Os resultados Gradle já salvos também não mudam: um relatório com uma dessas classes teria
sido recusado, como o do spring-boot.

No Gradle, uma classe excluída sai pelo filtro de testes (`excludeTestsMatching`) e, desde
16/11/2026, também da varredura de arquivos de classe, junto com as suas classes aninhadas. Só com o
filtro, uma classe da lista que herda classes `@Nested` de uma classe abstrata continuava rodando
essas classes. Foi o caso de `DefaultAnnotationMetadataTests` e `SimpleAnnotationMetadataTests` no
spring-framework. Isso foi conferido na AWS, com os testes do spring-core na imagem: os únicos
testes que deixam de rodar são essas 96 execuções aninhadas das duas classes da lista, de um total
de 5.259 testes. Nos resultados Gradle já salvos, a mudança pode no máximo tirar testes de classes
que já estavam na lista.

Algumas builds Gradle rodam o Maven dentro de uma tarefa. O spring-boot gera o help mojo do seu
plugin Maven com o `MavenCli` 3.6.3, e o Maven guarda o repositório local em `user.home`. Na
construção da imagem, que roda como root, esse repositório ficava em `/root/.m2`. Nas condições, o
usuário 1000 não lê `/root/.m2` nem consegue gravar na própria pasta (`/home/ubuntu`). Desde
16/11/2026, o modelo Gradle dá a essas JVMs o `user.home` `/opt/maven-home`, como o modelo Maven já
fazia desde a guava. A construção da imagem preenche essa pasta com rede, e as condições a leem
offline (`--offline`). Isso foi conferido com o Maven 3.6.3: o `helpmojo` roda offline, com a raiz
somente leitura e o usuário 1000. A mudança só afeta tarefas cuja classe principal é o `MavenCli`, e
nenhum resultado já salvo tem uma.

O driver Gradle apaga, ao terminar, a pasta do Gradle que fica na cópia do repositório. Quando um
processo da build ainda gravava nessa pasta, o `rm` falhava e, com `set -e`, o código de saída do
driver era trocado por 1. No spring-boot, em 16/11/2026, a saída 3 (tarefa que falhou por outro
motivo além de testes) apareceu como 1. Desde então, essa falha é ignorada e o código de saída da
build é mantido. Nos resultados Gradle já salvos, as condições `completed` terminaram com 0, então o
`rm` não falhou nelas.

O agente JaCoCo recebe as classes da janela numa única opção (`includes`). O driver Gradle passava
essa lista ao script de inicialização numa variável de ambiente. O kernel recusa uma string de
ambiente ou de argumento acima de 128 KiB, e no spring-security, em 16/11/2026, a lista tinha 279
KB na janela completa e 134 KB na de 3 meses. Todos os comandos do driver falharam com "Argument
list too long" (código 126) antes de rodar qualquer teste. Desde então, a lista vai num arquivo, e
o script de inicialização entrega a opção do agente ao JVM de teste por um arquivo de argumentos do
Java (`@arquivo`, Java 9 ou mais novo), que não tem esse limite. Isso foi conferido num projeto
Gradle 9.8.1 com uma lista de 295 KB: o JVM de teste subiu com o agente, só a classe da lista foi
medida, e, sem lista, todas as classes foram medidas. Os resultados Gradle já salvos (mockito e
spring-session) tinham listas abaixo do limite, pois as suas condições rodaram. O driver Maven
passa a lista numa única propriedade (`-DargLine`) e não mudou: todos os repositórios Maven já
foram medidos, e as suas condições rodaram, então as listas ficaram abaixo do limite.

A cópia do repositório que cada condição mede é gerada com `git archive` na âncora. Esse comando
deixa de fora os caminhos marcados `export-ignore` no `.gitattributes`, que um projeto usa para
enxugar os seus pacotes de distribuição. O pandas marca assim os seus dados de teste (`*.csv`,
`*.dta`, `*.html`, `*.json`, `*.xml`, a pasta `pandas/tests/io/parser/data` e outros), e a primeira
execução na AWS, em 15/11/2026, teve centenas de testes reprovados por arquivo ausente. Desde
então, a cópia desliga o `export-ignore` (por `$GIT_DIR/info/attributes`, que tem precedência sobre
o `.gitattributes` da árvore) e traz todos os arquivos versionados. O `export-subst` continua
aplicado. Os `.gitattributes` dos 44 repositórios, na âncora de cada um, foram conferidos: fora o
pandas, só o ansible tem `export-ignore`, e apenas em `.github/`, que não tem código nem testes
medidos. Os resultados já salvos não mudam.

Cada rodada de ajuste roda o fluxo inteiro de novo, inclusive a mineração, que na AWS levou 2 h
22 min no spring-boot e 42 min no spring-framework. Desde 16/11/2026, o `run-flow.py` guarda as
cinco janelas mineradas de cada repositório (`~/Repositories/pilot-repos/batch-mining/`) e as
reaproveita na rodada seguinte da mesma máquina somente quando não muda nada do que elas dependem:
o SHA da âncora, as raízes, a versão do Git e o código do pacote `temporal_analysis`. Qualquer
diferença em um desses itens faz o fluxo minerar de novo. Conferido no próprio repositório do TCC: a mineração
reaproveitada é igual à mineração nova.

### 2.6. Resultados aceitos apesar da verificação cruzada

A verificação cruzada exige igualdade exata. Em suítes com código concorrente, ou que depende do
relógio ou de números sorteados, porém, a mesma suíte pode cobrir algumas linhas a mais ou a menos
de uma execução para outra. Isso depende da ordem em que as threads ou os processos chegam a cada
ponto, ou do valor sorteado. Essa diferença não vem do recorte da janela.

Em 13/11/2026, foi decidido considerar **válidos** os resultados do **ansible** e do **guava**,
em 14/11/2026, pelo mesmo critério, o do **sanic**, em 15/11/2026, os do **django** e do
**sqlalchemy** e os de sete repositórios Java: **commons-configuration**, **jackson-core**,
**commons-compress**, **commons-lang**, **commons-math**, **jackson-databind** e **maven**, e, em
16/11/2026, os de três repositórios Gradle medidos na AWS: **junit-framework**,
**spring-framework** e **spring-boot**. Nesses quinze repositórios, as diferenças mudam a cobertura
de linhas da janela em no máximo 0,08 ponto percentual.

Nos sete repositórios Java, as linhas que diferem foram comparadas também com a execução de
referência (`baseline`), que mede o projeto inteiro, como a `full`. Em cinco deles
(commons-configuration, jackson-core, commons-compress, jackson-databind e maven), a referência e a
`full` já discordam nessas mesmas linhas, ou seja, a variação aparece mesmo sem recorte. No
commons-lang e no commons-math, as duas concordam, e a explicação vem do código (abaixo). Em
todos os sete, as cinco condições rodaram o mesmo número de testes, sem falhas. No commons-math,
alguns testes só passaram na repetição, porque o projeto repete os testes que falham (abaixo).

A tabela compara cada janela restrita com a `full` recortada nos mesmos arquivos. Foi feita
arquivo a arquivo em `coverage-batch-files.csv`, porque a coluna `cross_check` guarda só as três
primeiras diferenças.

| Repositório | Janela | Arquivos com diferença | Linhas (restrita − `full`) | Ramos (restrita − `full`) |
|---|---|---|---:|---:|
| ansible | 12 | `module_utils/basic.py` (`run_command`, executado em processos paralelos) | +2 de 45.479 (+0,004 pp) | +1 de 13.530 |
| guava | 12 | `ClosingFuture` (+13 linhas), `BloomFilterStrategies` (laço de `compareAndSet`), `MoreExecutors`, `AbstractFuture` | +15 de 36.442 (+0,041 pp) | +7 de 14.359 |
| guava | 9 | `ClosingFuture` (+6 linhas), `LocalCache`, `AbstractFuture` | +6 de 36.095 (+0,017 pp) | +6 de 14.231 |
| guava | 6 | `ClosingFuture` (+13 linhas), `AbstractFutureState`, `MoreExecutors`, `AbstractScheduledService` | +15 de 33.659 (+0,045 pp) | +6 de 13.322 |
| guava | 3 | `ClosingFuture` (+7 linhas), `MapMakerInternalMap`, `MoreExecutors`, `AbstractFuture`, `AbstractScheduledService` | +6 de 28.803 (+0,021 pp) | +1 de 11.428 |
| sanic | 12 | `worker/manager.py` (−4 linhas), `worker/process.py` (−2), `server/websockets/impl.py` (−1) | −7 de 8.993 (−0,078 pp) | −4 de 2.988 |
| sanic | 9 | `worker/manager.py` (−4 linhas), `worker/process.py` (−2) | −6 de 8.993 (−0,067 pp) | −3 de 2.988 |
| sanic | 6 | `worker/manager.py` (−4 linhas), `worker/process.py` (−2) | −6 de 8.993 (−0,067 pp) | −3 de 2.988 |
| django | 9 | `db/backends/base/base.py` (+3 linhas), `core/files/storage/filesystem.py` (+2) | +5 de 57.768 (+0,009 pp) | +2 de 17.816 |
| django | 3 | `core/files/storage/filesystem.py` (+2 linhas) | +2 de 44.485 (+0,004 pp) | 0 de 14.210 |
| sqlalchemy | 12 | `sql/selectable.py` (−3 linhas), `sql/base.py` (−2), `orm/loading.py`, `orm/mapper.py`, `testing/assertions.py`, `testing/assertsql.py` | −5 de 81.480 (−0,006 pp) | −2 de 24.432 |
| sqlalchemy | 9 | `sql/base.py` (−2 linhas), `orm/dependency.py` | −2 de 75.833 (−0,003 pp) | 0 de 23.204 |
| sqlalchemy | 6 | `orm/loading.py`, `orm/identity.py` | −1 de 74.654 (−0,001 pp) | 0 de 23.034 |
| commons-configuration | 12 | `ModelTransaction` | 0 de 9.833 | +1 de 3.752 |
| commons-configuration | 6 | `InMemoryNodeModel` (laço de `compareAndSet`), `ModelTransaction` | 0 de 9.529 | +2 de 3.642 |
| jackson-core | 12 | `WriterBasedJsonGenerator` (−7 linhas), `ByteQuadsCanonicalizer` | −7 de 18.277 (−0,038 pp) | 0 de 10.307 |
| jackson-core | 9 | `WriterBasedJsonGenerator` | +1 de 18.098 (+0,006 pp) | +1 de 10.273 |
| jackson-core | 6 | `ByteQuadsCanonicalizer` (+2 linhas) | +2 de 17.889 (+0,011 pp) | +4 de 10.237 |
| jackson-core | 3 | `WriterBasedJsonGenerator` (−7 linhas), `ByteQuadsCanonicalizer` (−2) | −9 de 16.483 (−0,055 pp) | −4 de 9.509 |
| commons-compress | 12 | `BlockSort` (+2 linhas), `SevenZFile`, `FileBands` | +4 de 24.896 (+0,016 pp) | +5 de 11.217 |
| commons-compress | 9 | `SevenZFile` | +1 de 24.253 (+0,004 pp) | +1 de 10.971 |
| commons-compress | 6 | `SevenZFile`, `FileBands` | +2 de 24.144 (+0,008 pp) | +2 de 10.923 |
| commons-compress | 3 | `SevenZFile` | +1 de 9.959 (+0,010 pp) | +1 de 4.704 |
| commons-lang | 12 | `LazyInitializer` | 0 de 17.026 | +1 de 10.492 |
| commons-lang | 9 | `Memoizer` | 0 de 17.026 | −1 de 10.492 |
| commons-lang | 3 | `Memoizer` | 0 de 16.582 | −1 de 10.306 |
| commons-math | 12 | `CMAESOptimizer` | −1 de 15.591 (−0,006 pp) | −1 de 7.338 |
| jackson-databind | 12 | `MapLikeType`, `ReferenceType`, `PrivateMaxEntriesMap` | 0 de 38.452 | +3 de 21.373 |
| jackson-databind | 9 | `MapLikeType`, `ReferenceType` | 0 de 37.044 | +2 de 20.793 |
| jackson-databind | 6 | `MapLikeType`, `ReferenceType` | 0 de 34.815 | +2 de 19.692 |
| maven | 9 | `InjectorImpl` | 0 de 30.352 | −1 de 14.522 |
| maven | 6 | `InjectorImpl` | 0 de 29.780 | −1 de 14.308 |
| maven | 3 | `InjectorImpl` | 0 de 27.033 | −1 de 13.018 |
| junit-framework | 12 | `WorkerThreadPoolHierarchicalTestExecutorService` (−4 linhas), `RunListenerAdapter` | −4 de 19.280 (−0,021 pp) | 0 de 5.444 |
| junit-framework | 9 | `WorkerThreadPoolHierarchicalTestExecutorService` | 0 de 9.753 | +1 de 2.912 |
| junit-framework | 6 | `PreemptiveTimeoutUtils` | 0 de 7.519 | +1 de 2.269 |
| junit-framework | 3 | `WorkerThreadPoolHierarchicalTestExecutorService` (−3 linhas) | −3 de 4.198 (−0,071 pp) | −2 de 1.117 |
| spring-framework | 12 | `MethodInvokingJobDetailFactoryBean` (−11 linhas), `AdaptableJobFactory` (−6), `ReflectivePropertyAccessor` (−2), `ReflectionUtils` (−2), `RequestMappingInfo` (−2), `SubscriberInputStream` (−2), `PartGenerator`, `ConcurrentReferenceHashMap`, `ClassUtils`, `DefaultListableBeanFactory`, `AnnotationTypeMappings`, `ScriptTemplateView` | −25 de 97.108 (−0,026 pp) | −12 de 49.322 |
| spring-framework | 9 | `ReflectivePropertyAccessor` (−2 linhas), `ReflectionUtils` (−2), `SubscriberInputStream`, `DataBufferUtils`, `ClassUtils`, `DefaultListableBeanFactory`, `PartGenerator`, `RequestMappingInfo`, `ConcurrentWebSocketSessionDecorator` | −6 de 82.537 (−0,007 pp) | −15 de 42.931 |
| spring-framework | 6 | `ReflectivePropertyAccessor` (−2 linhas), `ReflectionUtils` (−2), `SubscriberInputStream`, `CachedIntrospectionResults`, `ClassUtils`, `DefaultListableBeanFactory`, `ConcurrentWebSocketSessionDecorator` | −5 de 62.873 (−0,008 pp) | −12 de 33.481 |
| spring-framework | 3 | `TransactionAspectSupport` (−3 linhas), `ReflectivePropertyAccessor` (−2), `SubscriberInputStream` (−2), `CachedIntrospectionResults` | −7 de 46.081 (−0,015 pp) | −7 de 24.459 |
| spring-boot | 12 | `DockerComposeSkipCheck` | +1 de 80.597 (+0,001 pp) | +1 de 26.292 |
| spring-boot | 9 | `Log4J2LoggingSystem` | 0 de 80.597 | +2 de 26.292 |
| spring-boot | 6 | `DockerComposeSkipCheck`, `Log4J2LoggingSystem` | +1 de 80.597 (+0,001 pp) | +2 de 26.292 |
| spring-boot | 3 | `HikariCheckpointRestoreLifecycle` (+2 linhas), `DockerComposeSkipCheck` | +3 de 80.597 (+0,004 pp) | +3 de 26.292 |

No ansible, as janelas de 9, 6 e 3 meses passaram sem diferença. Os arquivos do guava ficam em
`guava/src/com/google/common/`, nos pacotes `util/concurrent`, `cache`, `collect` e `hash`. Na
guava, a build termina com falha no último módulo, `guava-gwt`, que fica fora do escopo de
produção. A falha é uma cópia de arquivos do Ant e acontece depois de todos os testes.

No sanic, a janela de 3 meses passou sem diferença, e os arquivos ficam em `sanic/`. As linhas de
`worker/manager.py` e `worker/process.py` são as do encerramento dos processos de worker
(`process.join()`, que só roda quando o processo ainda está vivo no desligamento). A de
`websockets/impl.py` é o fechamento de uma conexão (`raise WebsocketClosed`). Foi a `full` que
cobriu essas linhas a mais. Na primeira execução do sanic, foram as janelas restritas, nos mesmos
arquivos.

No django, as janelas de 12 e 6 meses passaram sem diferença, e os arquivos ficam em `django/`. A
suíte roda em paralelo, um processo por CPU. As linhas 128 e 129 de `filesystem.py` são o
tratamento de `FileExistsError` em `_save`, que escolhe outro nome quando um arquivo com o mesmo
nome surge entre a escolha do nome e a criação (uma corrida entre threads). As linhas 607 a 609 de
`base.py` ficam em `close_if_unusable_or_obsolete` e só rodam quando houve um erro na conexão
desde o último commit, o que depende da ordem em que os testes chegam a cada processo. Nas duas
janelas, foi a execução restrita que cobriu as linhas a mais.

No sqlalchemy, a janela de 3 meses passou sem diferença, e os arquivos ficam em `lib/sqlalchemy/`.
A suíte roda em quatro processos (pytest-xdist), como no tox do projeto, e as cinco condições
rodaram 28.168 testes, sem falhas. As linhas que diferem são de código concorrente, que depende do
coletor de lixo ou da ordem em que conjuntos de objetos são percorridos:

- `sql/selectable.py`, linhas 947 a 949: em `_setup_collections`, dentro de uma trava
  (`util.mini_gil`), o retorno de quando outra thread já montou as coleções de colunas (o
  comentário do código diz "detect another thread that raced ahead").
- `orm/mapper.py`, linha 4265: em `_configure_registries`, o `return` da segunda verificação,
  já dentro do mutex, de quando outra thread já configurou os mappers. É o mesmo *double-checked
  locking* do commons-lang e do maven.
- `orm/identity.py`, ramo da linha 289, e `orm/loading.py`, linha 1420: o mapa de identidade da
  sessão guarda os objetos por referências fracas (`_WeakInstanceDict`). O ramo de `safe_discard`
  é tomado quando a entrada já é de outro objeto na hora da remoção, e a passagem extra de
  `_populate_partial` só roda quando um objeto que já estava na sessão volta na mesma consulta. Nos
  dois casos, o resultado depende de o coletor de lixo já ter removido o objeto ou não.
- `sql/base.py`, linhas 2416 e 2417: em `corresponding_column`, a troca da coluna escolhida
  quando outra candidata tem uma interseção maior. As candidatas e as interseções são conjuntos de
  colunas, e a ordem de um conjunto de objetos depende do endereço de cada um na memória. A
  `baseline` também deixou de cobrir essas duas linhas, como as janelas de 12 e 9 meses.
- `orm/dependency.py`, ramo da linha 806: em `process_deletes`, o caso em que o objeto não tem
  mais histórico no atributo quando a unidade de trabalho chega a ele, o que depende da ordem em
  que ela processa os objetos.
- `testing/assertions.py` (linha 908) e `testing/assertsql.py` (linha 393): funções de apoio a
  testes do próprio pacote, que comparam resultados sem ordem fixa (`assert_unordered_result` e
  `EachOf`). Aqui foi a janela de 12 meses que cobriu as linhas a mais. Em `assertsql.py`, a
  `baseline` também cobriu a linha 393, que a `full` não cobriu. Em `assertions.py`, as duas
  concordam na linha 908, mas discordam em outras linhas de `assert_unordered_result` (890, 904 e
  905).

Além dessas, a `baseline` e a `full` discordam em `orm/clsregistry.py` e `testing/util.py`, fora das
linhas da tabela. Ou seja, o projeto inteiro medido duas vezes já varia, mesmo sem recorte.

A coluna `status` continua `failed`, porque é o resultado da execução, e a coluna `cross_check`
continua com as diferenças. O aceite fica na coluna `review` (`accepted`) de
`coverage-batch-repositories.csv`. Os valores de cada janela são os da execução restrita.

Nos sete repositórios Java, as janelas que não aparecem na tabela passaram sem diferença. As
linhas que diferem são estas:

- **commons-configuration:** o ramo de nova tentativa do laço de `compareAndSet` em
  `InMemoryNodeModel.untrackNode` (linha 985), que só é tomado quando outra thread alterou o
  modelo no meio da operação. Também um ramo de `ModelTransaction.concatenate` (linha 526), que a
  `baseline` cobriu e a `full` não.
- **jackson-core:** `ByteQuadsCanonicalizer` tira a semente da tabela de nomes do relógio
  (`createRoot` usa `System.currentTimeMillis()`). Por isso, os nomes que colidem e vão para a área
  de transbordo (linhas 745 a 797) mudam a cada execução, e a `baseline` e a `full` já diferem
  nessas linhas. Em `WriterBasedJsonGenerator`, as linhas 1991 a 2002 são o caminho de
  `_prependOrWriteCharacterEscape` em que o escape não cabe no início do buffer de saída. Elas
  aparecem na `full` e nas janelas de 9 e 6 meses, mas não nas de 12 e 3. Esse padrão não
  acompanha o tamanho da janela.
- **commons-compress:** caminhos que dependem do conteúdo lido. São o erro de cabeçalho ausente em
  `SevenZFile` (linhas 1260 e 1261), o erro de leitura incompleta em `FileBands` (119 e 120) e
  comparações da ordenação do bzip2 em `BlockSort` (740, 741 e 817). A `baseline` cobriu as linhas
  de `SevenZFile` e `FileBands` que a `full` não cobriu.
- **commons-lang:** `LazyInitializer.get` (linha 149) é a segunda verificação de um
  *double-checked locking*. Ela só dá falso quando outra thread inicializou o objeto entre as duas
  verificações. `Memoizer.compute` (linha 139) é o `putIfAbsent` que decide qual thread instala a
  tarefa. Os dois ficam no pacote `concurrent` e dependem de qual thread chega primeiro.
- **commons-math:** `CMAESOptimizer.repair` (linhas 933 e 934) corrige pontos sorteados fora dos
  limites. O teste usa um gerador sem semente fixa (`RandomSource.MT_64.create()`). O projeto
  repete os testes que falham por acaso (`rerunFailingTestsCount` no pom). Os 3.695 testes
  passaram em todas as condições, mas o número dos que só passaram na repetição variou de 5 a 10.
- **jackson-databind:** ramos de `equals` em `MapLikeType` (linha 268) e `ReferenceType` (245), e
  de `drainWriteBuffer` em `PrivateMaxEntriesMap` (441), o mapa concorrente com limite de entradas
  usado nos caches. A `baseline` cobriu os três ramos que a `full` não cobriu.
- **maven:** `InjectorImpl` (linha 507) é a segunda verificação de um *double-checked locking* no
  escopo de singleton, como no commons-lang. A `baseline` tomou um dos ramos e a `full`, os dois.
  Em todas as condições, a build termina com falha no último módulo, a distribuição
  (`apache-maven`), que não tem testes. Um script de shell (`test-mvn-path-conversion`) falha no
  ambiente isolado depois de todos os testes, e a medição não perde nenhum módulo.

Nos três repositórios Gradle, as quatro janelas tiveram diferença.

No **junit-framework**, as cinco condições rodaram os mesmos 6.311 testes, com 173 pulados e
nenhuma falha. Quase todas as linhas que diferem ficam em
`WorkerThreadPoolHierarchicalTestExecutorService` (`junit-platform-engine`), o executor de testes
em paralelo da plataforma, que distribui o trabalho por um pool de threads. São pontos que dependem
de qual thread chega primeiro:

- o pedido de um worker novo quando a fila já esvaziou (linha 208);
- o worker que cede a vez porque a tarefa que esperava terminou (289 a 291);
- o roubo de trabalho de outro worker (318 e 321);
- a tarefa cujo resultado já estava pronto (643 e 644);
- a tarefa recusada pelo pool em desligamento, que devolve a licença do worker (897 a 900).

As outras duas são `RunListenerAdapter` (linhas 218 e 253, `junit-vintage-engine`), que encerra
os descritores ainda abertos conforme a ordem em que chegam os eventos dos testes JUnit 4, e
`PreemptiveTimeoutUtils` (linha 105, `junit-jupiter-api`), que verifica se a thread do teste que
estourou o tempo ainda existe. A `baseline` e a `full` já discordam nas linhas 208, 318 e 321 do
executor, em `RunListenerAdapter` e em `PreemptiveTimeoutUtils`.

No **spring-framework**, as cinco condições rodaram os mesmos 31.762 testes, com 200 pulados e
nenhuma falha. A maior parte das linhas é de código assíncrono ou concorrente, e a `baseline` já
discorda da `full` nelas:

- `AdaptableJobFactory` e `MethodInvokingJobDetailFactoryBean` (`spring-context-support`, as 17
  linhas a menos da janela de 12 meses): a criação e a execução de jobs do Quartz, que o agendador
  dispara nas suas próprias threads, conforme o relógio. A `baseline` também não cobriu essas
  linhas.
- `SubscriberInputStream` (laços de `compareAndSet` nas linhas 182 e 359) e `DataBufferUtils`
  (`spring-core`), `ConcurrentWebSocketSessionDecorator` (`spring-websocket`), `RequestMappingInfo`
  (`spring-webflux`), `ReflectionUtils.rethrowRuntimeException` (linhas 147 a 150), o `putIfAbsent`
  de `CachedIntrospectionResults` (linha 167) e a linha 1431 de `DefaultListableBeanFactory`, que o
  próprio código comenta estar sujeita a modificação concorrente do mapa de definições.

Nas linhas restantes, a `baseline` e a `full` concordam:

- `AnnotationTypeMappings` (linha 312) e `ConcurrentReferenceHashMap` (394 e 395): o caso em que
  outra thread inseriu a entrada do cache primeiro, como no `Memoizer` do commons-lang.
- `PartGenerator` (507, 649 e 650): a máquina de estados da leitura de *multipart*, que depende de
  o sinal de fim chegar antes ou depois da troca de estado.
- `ScriptTemplateView` (301): a criação sob demanda do `ScriptEngineManager`, sem trava. O teste
  `nonSharedEngine` pede motores de script em quatro threads ao mesmo tempo.
- `DefaultListableBeanFactory` (1969, janelas de 9 e 6 meses): o laço sobre
  `resolvableDependencies`, um `ConcurrentHashMap` com classes como chave, para no primeiro valor
  compatível. A ordem do mapa segue o `hashCode` de identidade das classes, que muda a cada
  execução.
- `TransactionAspectSupport` (479 a 481, janela de 3 meses): `clearTransactionManagerCache`, que só
  é chamado pelo `destroy()` do aspecto de transação do AspectJ (`AbstractTransactionAspect.aj`),
  quando o contexto que o contém é fechado. A explicação provável, não confirmada, é que o
  framework de testes do Spring fecha os contextos guardados em cache num *shutdown hook* da JVM. O
  agente do JaCoCo grava o arquivo de cobertura em outro *shutdown hook*, e a JVM roda esses hooks
  ao mesmo tempo, sem ordem fixa.

Duas diferenças, porém, são sistemáticas: aparecem iguais em todas as janelas que têm o arquivo,
enquanto as duas medições do projeto inteiro (`baseline` e `full`) concordam. As duas ficam em código que
examina classes por reflexão e dependem de quais classes o agente instrumenta. São uma limitação da
medição restrita do JaCoCo, ainda que muito pequena:

- `ClassUtils.isUserLevelMethod` (`spring-core`, linha 1573, janelas de 12, 9 e 6 meses; o arquivo
  não está na de 3 meses): falta um dos seis ramos, o de um método sintético que não é *bridge*.
  O agente acrescenta a cada classe que instrumenta um método e um campo sintéticos (`$jacocoInit`
  e `$jacocoData`). Na `full`, todas as classes de produção recebem esses membros, e numa janela
  restrita só as da janela. Provavelmente algum teste examina por reflexão uma classe que fica
  fora da janela e, por isso, deixa de encontrar o método sintético.
- `ReflectivePropertyAccessor` (`spring-expression`, linhas 584 e 759 a 767, nas quatro janelas):
  faltam 2 linhas e 4 ramos, o caso em que `isKotlinProperty` devolve falso. `findMethodForProperty`
  percorre os métodos de `Class.getMethods()` e para no primeiro que serve. A ordem desses
  métodos não é especificada e, na HotSpot, pode mudar com as classes que o agente reescreve. A
  causa não foi confirmada.

No **spring-boot**, a `baseline` e as cinco condições rodaram os mesmos 19.015 testes, com 86
pulados e nenhuma falha. As quatro janelas restritas têm os mesmos 3.795 arquivos da `full`.
Em 13/10/2026, dentro da janela de 3 meses, o commit `e664baa400` ("Simplify source code
headers", gh-52202) tirou o texto da licença Apache do cabeçalho de 4.896 arquivos `.java` em
`src/main/java`, e a mineração conta como recente todo arquivo com uma linha alterada na janela. Por
isso, o agente mediu nas cinco condições as mesmas 5.408 classes, ou seja, as condições tiveram
exatamente a mesma configuração, e a diferença não pode vir do recorte. A `baseline` e a `full`
concordam em todos os arquivos. Nos três arquivos que diferem, foram as janelas restritas que
cobriram mais:

- `HikariCheckpointRestoreLifecycle` (`spring-boot-jdbc`, linhas 83 e 140 a 147, janela de 3
  meses): o laço que espera, de 50 em 50 ms, o executor do pool Hikari terminar de fechar as
  conexões em outra thread.
- `Log4J2LoggingSystem` (`spring-boot`, linhas 219 e 464, janelas de 9 e 6 meses): a limpeza do
  sistema de log. Ela percorre os handlers do logger raiz do `java.util.logging` e remove o
  ouvinte de status do Log4j, que são estado global da JVM.
- `DockerComposeSkipCheck` (`spring-boot-docker-compose`, linhas 51 e 54, janelas de 12, 6 e 3
  meses): o laço que procura no carregador de classes as classes de teste exigidas, no caso em que
  a primeira não está presente. A causa não foi identificada. Como a configuração foi a mesma nas
  cinco condições, é variação entre execuções.

Como nenhuma janela restringe o spring-boot, ele não serve para testar a hipótese das janelas: a
mudança só nos comentários de cabeçalho pôs todo o código de produção em todas as janelas. Isso
vale para a análise dos resultados.

O **spring-session não foi aceito**. A revisão mostrou que a medição deixou de fora os testes de
três módulos de produção: `spring-session-core`, `spring-session-jdbc` e
`spring-session-data-redis`. As tarefas de teste desses módulos falharam antes de rodar, porque o
plugin jacoco do próprio projeto pedia o agente `org.jacoco.agent:0.8.14`, que não estava no cache
offline. Rodaram só 19 testes, da documentação e de um exemplo. A diferença da verificação cruzada
(8 linhas de `cleanupExpiredSessions` em `RedisIndexedSessionRepository`, +0,275 pp) é a limpeza
agendada para o início de cada minuto (`0 * * * * *`). Ela só roda quando um contexto de teste
está aberto nessa hora. Com a suíte incompleta, porém, o resultado não valia. Em 15/11/2026, o
repositório foi medido de novo com o modelo Gradle atual, que desliga o jacoco do projeto e baixa
todas as configurações na construção da imagem, e com a regra nova da Seção 2.5. Rodaram 830
testes, sem falhas, e as cinco janelas passaram na verificação cruzada sem diferença: o resultado
agora é `completed`.

### 2.7. Repositórios excluídos da amostra

Em 15/11/2026, foi decidido excluir dois repositórios da amostra.

O **google/closure-compiler** foi excluído pelo build. O build do projeto é
Bazel (`MODULE.bazel` e `BUILD.bazel`), e a pasta `maven/` só tem os poms de publicação, sem a
configuração dos testes. O método cobre os builds Maven e Gradle no Java, e medir o
closure-compiler exigiria um fluxo novo, com o JaCoCo integrado ao Bazel. A execução de 26/10/2026
parou na mineração, porque não havia raiz de produção no layout esperado (`src/main/java`).

O **nvbn/thefuck** foi excluído por não ter mais atividade recente. O último commit do ramo
principal é de 25/01/2024, e o critério 3 da triagem pede commits nos últimos seis meses. As
janelas contam a partir da data da âncora, que é esse último commit. Nos seis meses que terminam
nele, nenhum commit alterou um arquivo de produção, e as janelas de 6 e 3 meses ficaram vazias.
A `full` tem 209 arquivos, e as de 12 e 9 meses, 2. O fluxo não aceita um escopo restrito vazio, e
a execução de 26/10/2026 parou na qualificação (`no-probe-target`), porque a prova restrita não
tinha nenhum arquivo da janela de 3 meses. O ambiente e a suíte estavam prontos (1.881 testes, com
22 excluídos por falharem no ambiente isolado), mas o repositório não atende mais à triagem.

As linhas dos dois repositórios continuam em `coverage-batch-repositories.csv` como registro, com
`review = excluded`, e a amostra passa de 44 para 42 repositórios: 23 Java e 19 Python.

## 3. Resumo

<!-- generated:summary:start -->
- Repositórios processados: **44 de 44** (27 concluídos, 2 bloqueados, 15 com falha, todos aceitos como válidos).
- Excluídos da amostra: **2** (thefuck, closure-compiler; ver Seção 2.7). A amostra fica com **42** repositórios.
- Resultados válidos: **42** (27 concluídos e 15 aceitos).
- Diferença de cobertura de linhas entre a janela de 3 meses e a `full` (pontos percentuais), nos 42 resultados válidos: mínimo -7,56, mediana 0,09, máximo 16,40.
<!-- generated:summary:end -->

## 4. Situação por repositório

<!-- generated:status:start -->
| # | Repositório | Linguagem | Situação | Arquivos (full / 3m) | % linhas (full) | % linhas (3m) | Testes | Tempo (min) | Parada |
|---:|---|---|---|---:|---:|---:|---:|---:|---|
| 1 | apache/commons-csv | java | concluído | 12 / 7 | 99,48 | 99,48 | 985 | 4,8 |  |
| 2 | nvbn/thefuck | python | bloqueado (excluído da amostra) | — / — | — | — | 1.881 | 0,3 | qualify: CoverageError: no-probe-target: no file of the 3-month window is cover |
| 3 | FasterXML/jackson-dataformat-xml | java | concluído | 61 / 28 | 78,17 | 77,68 | 678 | 2,8 |  |
| 4 | encode/httpx | python | concluído | 23 / 2 | 99,49 | 100,00 | 1.414 | 2,3 |  |
| 5 | spring-projects/spring-session | java | concluído | 118 / 14 | 77,48 | 69,91 | 830 | 22,3 |  |
| 6 | pallets/jinja | python | concluído | 25 / 23 | 90,73 | 90,67 | 911 | 1,8 |  |
| 7 | google/gson | java | concluído | 96 / 32 | 92,44 | 93,97 | 4.864 | 6,7 |  |
| 8 | pallets/werkzeug | python | concluído | 54 / 49 | 79,27 | 79,19 | 1.018 | 3,9 |  |
| 9 | apache/commons-codec | java | concluído | 90 / 59 | 94,17 | 94,08 | 19.818 | 5,9 |  |
| 10 | tornadoweb/tornado | python | concluído | 35 / 23 | 83,92 | 84,60 | 1.440 | 7,0 |  |
| 11 | apache/commons-text | java | concluído | 113 / 13 | 98,68 | 98,24 | 1.944 | 6,9 |  |
| 12 | aio-libs/aiohttp | python | concluído | 52 / 32 | 97,66 | 97,52 | 5.500 | 35,1 |  |
| 13 | jhy/jsoup | java | concluído | 105 / 62 | 92,06 | 93,22 | 2.631 | 5,3 |  |
| 14 | spotify/luigi | python | concluído | 102 / 3 | 70,88 | 75,96 | 1.847 | 48,9 |  |
| 15 | mockito/mockito | java | concluído | 497 / 20 | 88,06 | 95,91 | 2.673 | 36,5 |  |
| 16 | fastapi/fastapi | python | concluído | 52 / 22 | 99,63 | 99,71 | 4.753 | 24,0 |  |
| 17 | apache/commons-configuration | java | falhou (aceito) | 267 / 30 | 91,60 | 93,68 | 2.935 | 7,5 | cross-check: 6: differences: src/main/java/org/apache/commons/configuration2/tree/I |
| 18 | sanic-org/sanic | python | falhou (aceito) | 132 / 7 | 87,12 | 90,10 | 1.929 | 26,0 | cross-check: 6: differences: sanic/worker/manager.py: covered_lines is 233 and the  |
| 19 | FasterXML/jackson-core | java | falhou (aceito) | 139 / 49 | 85,61 | 86,24 | 2.225 | 13,6 | cross-check: 3: differences: src/main/java/tools/jackson/core/json/WriterBasedJsonG |
| 20 | scrapy/scrapy | python | concluído | 197 / 177 | 81,18 | 81,20 | 6.646 | 82,8 |  |
| 21 | apache/commons-collections | java | concluído | 367 / 105 | 89,54 | 88,86 | 22.257 | 41,9 |  |
| 22 | pytest-dev/pytest | python | concluído | 80 / 51 | 94,96 | 95,98 | 4.774 | 60,8 |  |
| 23 | apache/commons-compress | java | falhou (aceito) | 425 / 66 | 87,76 | 90,91 | 3.460 | 9,3 | cross-check: 3: differences: src/main/java/org/apache/commons/compress/archivers/se |
| 24 | celery/celery | python | concluído | 161 / 84 | 91,53 | 92,90 | 33.011 | 29,4 |  |
| 25 | junit-team/junit-framework | java | falhou (aceito) | 899 / 75 | 89,73 | 88,88 | 6.311 | 25,8 | cross-check: 3: differences: junit-platform-engine/src/main/java/org/junit/platform |
| 26 | pydantic/pydantic | python | concluído | 105 / 44 | 69,31 | 85,71 | 13.509 | 17,8 |  |
| 27 | apache/commons-lang | java | falhou (aceito) | 264 / 186 | 76,72 | 76,43 | 36.067 | 9,8 | cross-check: 3: differences: src/main/java/org/apache/commons/lang3/concurrent/Memo |
| 28 | explosion/spaCy | python | concluído | 519 / 8 | 77,35 | 77,11 | 4.876 | 46,6 |  |
| 29 | spring-projects/spring-batch | java | concluído | 788 / 222 | 75,80 | 75,24 | 2.761 | 30,4 |  |
| 30 | ansible/ansible | python | falhou (aceito) | 588 / 105 | 48,74 | 47,83 | 6.838 | 88,1 | cross-check: 12: differences: lib/ansible/module_utils/basic.py: covered_lines is 8 |
| 31 | apache/commons-math | java | falhou (aceito) | 658 / 18 | 90,58 | 93,53 | 3.811 | 33,4 | cross-check: 12: differences: commons-math-legacy/src/main/java/org/apache/commons/ |
| 32 | django/django | python | falhou (aceito) | 907 / 188 | 79,23 | 83,65 | 19.953 | 83,4 | cross-check: 3: differences: django/core/files/storage/filesystem.py: covered_lines |
| 33 | FasterXML/jackson-databind | java | falhou (aceito) | 577 / 113 | 83,76 | 85,17 | 7.555 | 115,4 | cross-check: 6: differences: src/main/java/tools/jackson/databind/type/MapLikeType. |
| 34 | matplotlib/matplotlib | python | concluído | 154 / 61 | 77,83 | 77,78 | 10.261 | 89,7 |  |
| 35 | jfree/jfreechart | java | concluído | 666 / 638 | 56,45 | 56,45 | 2.299 | 5,9 |  |
| 36 | keras-team/keras | python | concluído | 935 / 485 | 10,91 | 9,94 | 10 | 25,7 |  |
| 37 | apache/maven | java | falhou (aceito) | 1957 / 409 | 60,18 | 65,30 | 2.761 | 78,7 | cross-check: 3: differences: impl/maven-di/src/main/java/org/apache/maven/di/impl/I |
| 38 | sqlalchemy/sqlalchemy | python | falhou (aceito) | 258 / 115 | 84,34 | 83,91 | 28.168 | 83,2 | cross-check: 6: differences: lib/sqlalchemy/orm/identity.py: covered_branches is 35 |
| 39 | google/closure-compiler | java | bloqueado (excluído da amostra) | — / — | — | — | — | 0,3 | mining: HistoryError: empty-production: no production file matches the project |
| 40 | pandas-dev/pandas | python | concluído | 296 / 207 | 76,41 | 77,10 | 219.363 | 59,3 |  |
| 41 | spring-projects/spring-security | java | concluído | 2528 / 1037 | 87,22 | 87,22 | 13.768 | 45,7 |  |
| 42 | google/guava | java | falhou (aceito) | 611 / 218 | 91,46 | 91,71 | 1.723.117 | 121,5 | cross-check: 3: differences: guava/src/com/google/common/collect/MapMakerInternalMa |
| 43 | spring-projects/spring-boot | java | falhou (aceito) | 3795 / 3795 | 88,41 | 88,42 | 19.015 | 87,5 | cross-check: 3: differences: core/spring-boot-docker-compose/src/main/java/org/spri |
| 44 | spring-projects/spring-framework | java | falhou (aceito) | 5226 / 449 | 78,32 | 82,86 | 31.762 | 40,0 | cross-check: 3: differences: spring-beans/src/main/java/org/springframework/beans/C |
<!-- generated:status:end -->

## 5. Observações por repositório

<!-- generated:notes:start -->
### 1. apache/commons-csv

Maven, single module. First run of the generalized tooling: reproduced the numbers of the earlier manual check exactly (1349/1356 lines, 876/896 branches). The coverage is capped near 99.5% because the project enforces 99% in its own build.

### 2. nvbn/thefuck

Python, plain package. The tests/functional folder needs Docker inside the container, so it is ignored at collection. Adjustment 1: the code imports distutils, removed in Python 3.12, so the image uses python:3.11. Adjustment 2: pytest 9 rejects marks on fixtures, which the conftest uses, so pytest 8 is installed for this repository. Production roots: thefuck/rules/test.py.py is excluded because coverage.py only discovers never-imported files whose name is a valid identifier, and 'test.py' is not, so the baseline cannot analyse it (a tool limitation, handled as a root definition, not as an adjustment round). 22 tests fail in the isolated environment and are deselected. Blocked: the last commit of the default branch is from 2024-01-25, so the 3-month and 6-month windows are empty (full 209 files, 12m and 9m 2 files); the pilot does not accept an empty restricted scope, and no file of the 3-month window exists for the restricted probe. The repository no longer meets the recent-activity criterion of the screening. **Parada em `qualify`:** CoverageError: no-probe-target: no file of the 3-month window is covered **Excluído da amostra** (ver Seção 2.7). 22 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`). Rodadas de ajuste do ambiente: 2.

### 3. FasterXML/jackson-dataformat-xml

Maven, single module. Default branch 3.x (Jackson 3, 3.3.0-SNAPSHOT). The build generates PackageVersion.java from a template (target/generated-sources); classes without a tracked source file are left out of the JaCoCo report by the Maven driver (template fix), because the pilot maps every class to a file of the repository.

### 4. encode/httpx

Python, plain package. Test dependencies pinned as in the project's requirements.txt (pytest 8.4.1); the project itself is imported from the repository copy. Four tests need network (name resolution fails in the isolated environment) and are deselected in every window: test_async_proxy_close (asyncio, trio), test_sync_proxy_close and test_download. The 1414 remaining tests pass in all five windows. 4 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`).

### 5. spring-projects/spring-session

Gradle multi-module build (spring-session-core, -data-redis, -jdbc, ...). Production roots discovered from the tree of the anchor. Tests that need Docker/Redis may fail in the isolated environment and are deselected. Adjustment 1: the build compiles with a Java 25 toolchain and the offline build cannot download one, so the image base has JDK 25 installed. The sample tests that need Postgres and Redis (Testcontainers) fail in the isolated environment and are deselected by class in every window. Adjustment 2: the first run measured only 19 tests (docs and one sample). The test tasks of spring-session-core, -jdbc and -data-redis failed before running: the project's own jacoco plugin needed org.jacoco.agent 0.8.14, which was not in the offline cache, and the Gradle driver accepted the exit code 1 of that failure as if tests had failed. Its cross-check difference (8 lines of cleanupExpiredSessions in RedisIndexedSessionRepository, a cleanup scheduled at the start of every minute) was not the problem; the incomplete suite was. The repository is measured again with the current Gradle template: the image resolves every configuration of every project (the agent included), the project's jacoco extension is switched off once the task graph is ready, and the driver fails a condition when a task fails for a reason other than failing tests. The project gives the Gradle daemon a 4 GB heap (org.gradle.jvmargs=-Xmx4g in gradle.properties), which with the test JVMs in parallel does not fit in the 5 GB of the container (the first try was stopped when the machine ran low on memory): the conditions run with at most 2 workers and a 1.5 GB daemon heap, set on the command line, which changes neither the tests nor the measurement. 4 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`). Rodadas de ajuste do ambiente: 2.

### 6. pallets/jinja

Default configuration of the queue: discovered roots, default exclusions.

### 7. google/gson

Adjustment 1: the first image build failed in the prefetch: test-jpms compiles its tests against the module com.google.gson, which exists only in the packaged jar (the module descriptor of gson is compiled as a multi-release class under META-INF/versions/9), not at the test phase. The reactor leaves out the modules that the project's own CI leaves out when it builds the artifacts (--projects '!metrics,!test-graal-native-image,!test-jpms,!test-shrinker'): the benchmarks and the three modules that test the packaged jar. The roots are set to match: production gson, extras and proto (src/main/java), with their tests; the discovery had taken the main folders of test-jpms and test-shrinker for production. Rodadas de ajuste do ambiente: 1.

### 8. pallets/werkzeug

Default configuration of the queue: discovered roots, default exclusions.

### 9. apache/commons-codec

Default configuration of the queue: discovered roots, default exclusions. 1 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`).

### 10. tornadoweb/tornado

Profile reused from the tornado check: official tornado.test.runtests runner, JUnit totals written by tornado_junit.py.

### 11. apache/commons-text

Default configuration of the queue: discovered roots, default exclusions. 4 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`).

### 12. aio-libs/aiohttp

Adjustments 1 to 3 (earlier run): the project's addopts load pytest-cov; the C accelerators cannot be built from the Git tree (the generated llhttp parser and Cython sources are not tracked), so aiohttp is used in pure Python (AIOHTTP_NO_EXTENSIONS=1), one of the variants of the project's CI matrix (no-extensions: Y); the test requirements were installed after the package, but the pytest-aiohttp plugin was still missing and the baseline stopped. Adjustment 4: the test environment is the one of the CI: requirements/test.in constrained by the pip-compile pins of requirements/test.txt (with coverage 7.16.1 in place of 7.16.2, the measuring tool), pytest-cov removed, and the project installed without extensions (the suite imports it from the repository copy). The suite keeps the options of pytest.ini that change what runs (--doctest-modules, --strict-markers, -p no:aiohttp, the 120 s timeout, warnings as errors) and the markers of the CI command (not dev_mode and not autobahn), and runs serially. Without coverage it took 4.2 min in the container: 5024 passed, 462 skipped (433 of them test only the C parser), no failure. Rodadas de ajuste do ambiente: 4.

### 13. jhy/jsoup

Default configuration of the queue: discovered roots, default exclusions. Roots set by hand: src/main/java11 is a multi-release source folder (Java 11 classes under META-INF/versions/11), which the discovery does not recognise; it is production code.

### 14. spotify/luigi

Adjustment 1: the earlier run installed none of the test dependencies (59 test modules failed to import) and cleared the project's pytest options. The project tests against its uv.lock (tox uses the uv lock runner), so the image exports the test group 'common' from the lock and installs it as it is, except coverage 5.5, pytest-cov and codecov: the measuring tool stays the pinned coverage.py. The suite keeps the project's options --strict-markers, --doctest-modules and --ignore-glob='**/_*' (files starting with _ are not tests) and the environment of tox (LUIGI_CONFIG_PATH, fake AWS credentials). It runs the tests of every tox environment that needs no external service (core, contrib, apache, aws, scheduler): the markers minicluster, gcloud, mysql, postgres, unixsocket, azureblob and dropbox are left out, 36 tests. Adjustment 2: 18 tests failed in the isolated container (AWS Batch over the network, moto multipart uploads, the server tests of _ServerTest); all of them carry the project's skipOnTravisAndGithubActions mark, so the runs set GITHUB_ACTIONS=true and CI=true, as on the project's CI, and they are skipped. test/lock_test.py::LockTest::test_cleans_old_pid_entries asserts that its own pid is above 10, which a fresh container does not give; it is deselected. Without coverage, the suite took 10.3 min in the container (1790 passed). 1 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`). Rodadas de ajuste do ambiente: 2.

### 15. mockito/mockito

Gradle build (Kotlin DSL, multi-module). Production roots discovered from the tree of the anchor (mockito-core, mockito-errorprone, mockito-junit-jupiter). The mining passed under the amended tie rule. Adjustment 1: the build needs a Java 25 toolchain that the offline build cannot download; the image base has JDK 25 (the tests run on the JDK that runs Gradle, mockito.test.java=auto). Adjustment 2: the build applies the Gradle jacoco plugin from a convention plugin, after the init script has configured each Test task, so the project's own agent (JaCoCo 0.8.13) reached the test JVMs next to ours and 294 of them aborted at start (duplicate class java.lang.$JaCoCo); the baseline then ran into the 30 min limit. The Gradle template now switches the jacoco extension off once the task graph is ready, when every task has it (checked: only our agent is on the command line). Adjustment 3: the build runs Gradle in parallel with a 2 GB daemon, and with one worker per CPU the daemon, the test JVMs and the Kotlin daemon exceeded the 5 GB memory bound of the container, which killed the daemon; Gradle runs with --max-workers=2 (peak 4 GB). The Groovy and Kotlin compilers of the integration tests are resolved only when those compilations run, so the prefetch of the image also runs testClasses (new template option). Without coverage settings, under our agent, the whole suite took 5.3 min in the container: 2673 tests in 21 test tasks, no failure. Rodadas de ajuste do ambiente: 3.

### 16. fastapi/fastapi

Adjustment 1: explicit roots. The discovery took tests/ (it has an __init__.py) for production; production is fastapi and the suite is tests and scripts/tests, as scripts/test.sh runs it. The earlier run installed none of the test dependencies (25 test modules failed to import, python-multipart among them). The project's CI runs 'uv sync --no-dev --group tests --extra all' against its uv.lock; the same packages are exported from the lock and installed as they are, except coverage and pytest-cov (the measuring tool stays the pinned coverage.py). docs_src is on the path (the tutorial tests import the documentation examples) and the project's pytest options are kept (--strict-config, --strict-markers, --ignore=docs_src, warnings as errors, a 20 s timeout per test), with INLINE_SNAPSHOT_DEFAULT_FLAGS=review as in the CI workflow. Adjustment 2: one telemetry test failed because the OpenTelemetry FastAPI instrumentor looks for the installed fastapi distribution; the CI installs the project, so the image installs it too (no dependencies), while the suite still imports fastapi from the repository copy, which comes first on the path (checked: fastapi.__file__ is in the copy). Without coverage the suite took 1.9 min in the container: 4732 passed, 20 skipped, 1 xfailed, and no file of the copy was changed. Adjustment 3: the first baseline had no branch data. tests/test_fastapi_cli.py runs 'coverage run -m fastapi' in a subprocess, with the project's own coverage configuration (parallel, no branches); it inherited COVERAGE_FILE and left coverage.data.* files in the output folder, and the Python template merged them over this measurement. The template now merges parallel files only for a profile that measures in parallel (ansible) and discards them otherwise. Rodadas de ajuste do ambiente: 3.

### 17. apache/commons-configuration

Default configuration of the queue: discovered roots, default exclusions. **Parada em `cross-check`:** 6: differences: src/main/java/org/apache/commons/configuration2/tree/InMemoryNodeModel.java: covered_branches is 108 and the full result gives 107; src/main/java/org/apache/commons/configuration2/tree/InMemoryNodeModel.java: branch_coverage is 0.947368421053 and the full result gives 0.938596491228; src/main/java/org/apache/commons/configuration2/tree/ModelTransaction.java: covered_branches is 55 and the full result gives 54; 12: differences: src/main/java/org/apache/commons/configuration2/tree/ModelTransaction.java: covered_branches is 55 and the full result gives 54; src/main/java/org/apache/commons/configuration2/tree/ModelTransaction.java: branch_coverage is 0.948275862069 and the full result gives 0.931034482759 **Resultado aceito como válido** apesar da verificação cruzada (ver Seção 2.6). 2 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`).

### 18. sanic-org/sanic

Adjustment 1: explicit roots (the discovery took tests/, which has an __init__.py, for production; production is sanic) and the test dependencies of tox: the project with the extras test and http3 (the earlier run lacked aioquic for tests/http3), httpx and setuptools; pytest-cov is removed and the measuring tool stays the pinned coverage.py. The suite keeps the project's --strict-markers and runs serially, like the py310 tox environment. Adjustment 2: the project has no lock file, and the newest packages broke four tests (aioquic 1.8 passes an argument sanic does not accept; a newer uvicorn imports a websockets name that no longer exists). The dependencies are resolved as of the day after the anchor commit (uv pip install --exclude-newer 2026-06-01T00:00:00Z), which keeps them in the state the project was tested against. Adjustment 3: five tests are deselected. With the dependencies of that date, websockets 16.0 refuses a handshake without a shared subprotocol, which two parameters of test_websocket_route_with_subprotocols expect to succeed; test_cert_sni_list fails its TLS handshake in the container with either set of dependencies. These three failed every time. Two are unstable: test_server_run_with_repl forces a TTY and starts an interactive console, which hung the suite in two of three runs, and test_keep_alive_client_timeout depends on timing (it failed in one of two full runs). The project's CI retries a failing run up to three times. Without coverage the suite took 2.5 min in the container: 1912 passed. Second run: tests/test_http.py::test_chunked_trailer_smuggle_fragmented passed in the baseline and in four conditions and failed only in the 12-month one (connection reset by peer), which left that window without data; it is deselected as unstable, as UninterruptibleFutureTest in guava. **Parada em `cross-check`:** 6: differences: sanic/worker/manager.py: covered_lines is 233 and the full result gives 237; sanic/worker/manager.py: missed_lines is 42 and the full result gives 38; sanic/worker/manager.py: line_coverage is 0.847272727273 and the full result gives 0.861818181818; 9: differences: sanic/worker/manager.py: covered_lines is 233 and the full result gives 237; sanic/worker/manager.py: missed_lines is 42 and the full result gives 38; sanic/worker/manager.py: line_coverage is 0.847272727273 and the full result gives 0.861818181818; 12: differences: sanic/server/websockets/impl.py: covered_lines is 209 and the full result gives 210; sanic/server/websockets/impl.py: missed_lines is 244 and the full result gives 243; sanic/server/websockets/impl.py: line_coverage is 0.461368653422 and the full result gives 0.463576158940 **Resultado aceito como válido** apesar da verificação cruzada (ver Seção 2.6). 6 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`). Rodadas de ajuste do ambiente: 3.

### 19. FasterXML/jackson-core

Default configuration of the queue: discovered roots, default exclusions. **Parada em `cross-check`:** 3: differences: src/main/java/tools/jackson/core/json/WriterBasedJsonGenerator.java: covered_lines is 971 and the full result gives 978; src/main/java/tools/jackson/core/json/WriterBasedJsonGenerator.java: missed_lines is 221 and the full result gives 214; src/main/java/tools/jackson/core/json/WriterBasedJsonGenerator.java: line_coverage is 0.814597315436 and the full result gives 0.820469798658; 6: differences: src/main/java/tools/jackson/core/sym/ByteQuadsCanonicalizer.java: covered_lines is 474 and the full result gives 472; src/main/java/tools/jackson/core/sym/ByteQuadsCanonicalizer.java: missed_lines is 40 and the full result gives 42; src/main/java/tools/jackson/core/sym/ByteQuadsCanonicalizer.java: line_coverage is 0.922178988327 and the full result gives 0.918287937743; 9: differences: src/main/java/tools/jackson/core/json/WriterBasedJsonGenerator.java: covered_lines is 979 and the full result gives 978; src/main/java/tools/jackson/core/json/WriterBasedJsonGenerator.java: missed_lines is 213 and the full result gives 214; src/main/java/tools/jackson/core/json/WriterBasedJsonGenerator.java: line_coverage is 0.821308724832 and the full result gives 0.820469798658; 12: differences: src/main/java/tools/jackson/core/json/WriterBasedJsonGenerator.java: covered_lines is 971 and the full result gives 978; src/main/java/tools/jackson/core/json/WriterBasedJsonGenerator.java: missed_lines is 221 and the full result gives 214; src/main/java/tools/jackson/core/json/WriterBasedJsonGenerator.java: line_coverage is 0.814597315436 and the full result gives 0.820469798658 **Resultado aceito como válido** apesar da verificação cruzada (ver Seção 2.6).

### 20. scrapy/scrapy

Default configuration of the queue: discovered roots, default exclusions. Adjustment 1: test tools of scrapy installed (pytest-asyncio for the asyncio marks, pexpect, testfixtures, pytest-timeout) and the project installed. Scope decision: scrapy/templates holds the project scaffolding copied by 'scrapy startproject' (files with placeholders, not imported by the package), so the templates are out of the production scope; the tests never import them, and coverage.py cannot analyse them. Adjustment 2: the scrapy test suite pins the dependencies the project itself pins: w3lib 2.5.0 (tox.ini) instead of the latest, which turns a DeprecationWarning of w3lib into an error in 190 tests of test_http_response_text, and pytest below 9.2, which turns a PytestDeprecationWarning into an error in test_commands. With these pins, the only tests still excluded are the five of TestRealWebsite, which need the internet and cannot run in the isolated container; the 670 others of the first exclusion list run and pass. 9 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`). Rodadas de ajuste do ambiente: 2.

### 21. apache/commons-collections

Default configuration of the queue: discovered roots, default exclusions.

### 22. pytest-dev/pytest

Adjustments 1 to 3 (earlier run): _pytest/_version.py is generated by setuptools_scm and is not in the Git tree, so the image keeps the generated file and the driver copies it into the run copy; the project's addopts (-rfEX -p pytester) are kept, since its tests need the pytester plugin; the suite is testing/. Adjustment 4: the earlier run had no test dependencies (5 test modules failed to import). As tox does, the image installs the project with its dev extra (hypothesis, xmlschema, pexpect, numpy and the others); setuptools_scm gets the version it computes on the clone at the anchor (9.2.0.dev422+g41d12cdbb), and the generated version file is left out of the measurement because it is not tracked. The roots are explicit (production src/_pytest and src/pytest, tests testing/; the discovery took four folders of testing/example_scripts as test roots) and the environment of tox is set (PYTHONWARNDEFAULTENCODING=1). The suite imports pytest from the repository copy (checked: _pytest.__file__ is in the copy). testing/test_legacypath.py::test_cache_makedir is deselected: it uses the cache fixture of the cacheprovider plugin, which the driver disables in every run (-p no:cacheprovider). Without coverage the suite took 4.5 min in the container: 4702 passed, 52 skipped. 1 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`). Rodadas de ajuste do ambiente: 4.

### 23. apache/commons-compress

Default configuration of the queue: discovered roots, default exclusions. **Parada em `cross-check`:** 3: differences: src/main/java/org/apache/commons/compress/archivers/sevenz/SevenZFile.java: covered_lines is 939 and the full result gives 938; src/main/java/org/apache/commons/compress/archivers/sevenz/SevenZFile.java: missed_lines is 77 and the full result gives 78; src/main/java/org/apache/commons/compress/archivers/sevenz/SevenZFile.java: line_coverage is 0.924212598425 and the full result gives 0.923228346457; 6: differences: src/main/java/org/apache/commons/compress/archivers/sevenz/SevenZFile.java: covered_lines is 939 and the full result gives 938; src/main/java/org/apache/commons/compress/archivers/sevenz/SevenZFile.java: missed_lines is 77 and the full result gives 78; src/main/java/org/apache/commons/compress/archivers/sevenz/SevenZFile.java: line_coverage is 0.924212598425 and the full result gives 0.923228346457; 9: differences: src/main/java/org/apache/commons/compress/archivers/sevenz/SevenZFile.java: covered_lines is 939 and the full result gives 938; src/main/java/org/apache/commons/compress/archivers/sevenz/SevenZFile.java: missed_lines is 77 and the full result gives 78; src/main/java/org/apache/commons/compress/archivers/sevenz/SevenZFile.java: line_coverage is 0.924212598425 and the full result gives 0.923228346457; 12: differences: src/main/java/org/apache/commons/compress/archivers/sevenz/SevenZFile.java: covered_lines is 939 and the full result gives 938; src/main/java/org/apache/commons/compress/archivers/sevenz/SevenZFile.java: missed_lines is 77 and the full result gives 78; src/main/java/org/apache/commons/compress/archivers/sevenz/SevenZFile.java: line_coverage is 0.924212598425 and the full result gives 0.923228346457 **Resultado aceito como válido** apesar da verificação cruzada (ver Seção 2.6). 5 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`).

### 24. celery/celery

Roots set by hand: the discovery took the t/ folder (tests and benchmarks) as production; production is celery. Adjustment 1 (earlier run): t/integration and t/benchmarks were ignored, but the suite still collected t/smoke, whose 337 tests need Docker and were deselected, and the image lacked the test requirements (t/integration imports sqlalchemy). Adjustment 2: the suite is the one of the tox unit environment that the CI runs on CPython: the testpaths of pyproject.toml (t/unit) with the project's --strict-markers, the requirements test, pkgutils, test-ci-default and docs, the project itself, and the environment of tox.ini (BOTO_CONFIG, PYTHONIOENCODING, PYTHONUNBUFFERED); pytest-cov is removed and the measuring tool stays the pinned coverage.py. The 337 smoke deselections were dropped. Four tests of test_AsynPool create a pool of real worker processes of the default size, one per CPU, and never close it; on this 8-CPU machine their forks of the test process filled the 5 GB memory bound of the container (a first diagnostic without the bound froze the machine). They check the bookkeeping of the hub, not the processes, and are deselected. Adjustment 3: the Debian zone database of the image has no legacy names such as US/Eastern (they moved to tzdata-legacy), which eight time tests use, so the tzdata package is installed, the fallback the standard zoneinfo module looks for. test_App::test_uses_utc_timezone expects the local zone of the machine not to be UTC, and the runs set TZ=UTC; it is deselected. Without coverage the suite took 3 min in the container: 5314 passed, 20 skipped. 5 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`). Rodadas de ajuste do ambiente: 3.

### 25. junit-team/junit-framework

Gradle build (Kotlin DSL, multi-module). Build logic under gradle/ and the tooling tests are not production. Blocked at mining: identical package-info.java files are renamed and tie in their origin. Adjustment 1: the build needs a Java 25 toolchain, which the offline build cannot download; the image base has JDK 25. Adjustments: the Git repository of the copy, the isolated-projects flags, and the excluded Groovy test compilations (toolchain of the Groovy compiler cannot be resolved offline) and the documentation tests. Adjustment 5: the JaCoCo agent cannot start in the test JVM of junit-vintage-engine (processJavaStart failed on its own toolchain), so that module's tests are excluded in every window. Adjustment 6: the JVM option -XX:+EnableDynamicAgentLoading is not accepted by the older JVMs of the test toolchains, so the agent is passed alone to the test JVMs. Adjustment 7 (deviation): the JaCoCo agent cannot start in the test JVMs of platform-tooling-support-tests, platform-tests and jupiter-tests (processJavaStart failed in this environment), so those three test tasks are excluded in every window. The report covers the remaining test modules only: this is a reduced suite, and it must be reported as such. Adjustment 8: the test JVMs take their temporary folder (java.io.tmpdir, JNA, jansi) from the executable folder of the Gradle home instead of /tmp (noexec in the container). The three test modules are restored; only junit-vintage-engine stays excluded. Adjustment 9: the Develocity test distribution of the build (platform-tests) is switched off, since its client carries a second JaCoCo runtime that duplicates ours in the test JVMs. Adjustment 10: the test JVMs failed to start with two JaCoCo runtimes (processJavaStart failed in InjectedClassRuntime.defineClass): the project's own jacoco extension reached the test tasks, as in mockito. The Gradle template now switches that extension off once the task graph is ready, so junit-vintage-engine, excluded in adjustment 5 for the same failure, is restored. The Groovy test compilation of jupiter-tests resolves groovy-ant through a configuration created only when it runs, which tccResolve cannot see: the image compiles every test source set (testClasses) with network, as in mockito. The jar manifests of the build ask Git for the revision, and the source of the image comes without its Git folder: the image build makes a throwaway Git repository, as the conditions do. The suite is the test tasks of the test roots (jupiter-tests, platform-tests, junit-vintage-engine): documentation (the examples of the user guide) and platform-tooling-support-tests (integration tests that build sample projects with a Maven distribution, a temporary Maven repository and other JDKs) are outside the roots and their test tasks are excluded. Memory: the image build has no memory bound, and compiling the build (Gradle, the Kotlin compiler of the convention plugins, Groovy) left the machine low on memory. The Kotlin compiler runs inside the Gradle daemon (kotlin.compiler.execution.strategy=in-process) instead of a daemon of its own, the Gradle daemon has a 1.5 GB heap, and Gradle runs with 1 worker in the image build and in the conditions (with 2, the compilation in the container took about 3.7 GB and left the machine low on memory). None of these change the tests or the measurement. On 2026-11-15, with these adjustments the image builds, but the four runs on the 7.6 GB machine were stopped by the host memory guard while the container was still compiling the build (about 4 GB with one worker, before any test ran): the repository is left for a machine with more memory. For the machine with 64 GiB (AWS, container bound 48g), the three memory settings are dropped and Gradle runs with the build's own settings, in the image build and in the conditions; the excluded test tasks and the Develocity flags stay. Adjustment 11 (first run on AWS, 2026-11-15): the build ran, but the Groovy compilation of the test fixtures of junit-vintage-engine asks for a Java 17 toolchain (Groovy 2.x, used by the Spock tests, does not run on newer JDKs), which Gradle cannot download offline, so the vintage tests never ran; the image installs openjdk-17-jdk-headless, which Gradle finds under /usr/lib/jvm. Second run on AWS (2026-11-16): the whole suite ran (2.9 min); deselect round 1 left out the two test classes of the reporting listeners that failed in the isolated container, and the next baseline passed, but its report held the JRE enum of junit-jupiter-api, which the build generates from a jte template (build/generated/sources/jte) and has no tracked source file (57 lines), so the flow refused it (untraceable-class). Adjustment 12: the Gradle driver leaves generated classes out of the report, as the Maven driver already did (template fix, as for jackson-dataformat-xml). Machine: m7i.4xlarge on AWS, us-east-2c (16 vCPU, 62 GiB); its times are not comparable with those of the batch machine. Container memory bound: 48g (TCC_CONTAINER_MEMORY). **Parada em `cross-check`:** 3: differences: junit-platform-engine/src/main/java/org/junit/platform/engine/support/hierarchical/WorkerThreadPoolHierarchicalTestExecutorService.java: covered_lines is 348 and the full result gives 351; junit-platform-engine/src/main/java/org/junit/platform/engine/support/hierarchical/WorkerThreadPoolHierarchicalTestExecutorService.java: missed_lines is 38 and the full result gives 35; junit-platform-engine/src/main/java/org/junit/platform/engine/support/hierarchical/WorkerThreadPoolHierarchicalTestExecutorService.java: line_coverage is 0.901554404145 and the full result gives 0.909326424870; 6: differences: junit-jupiter-api/src/main/java/org/junit/jupiter/api/timeout/PreemptiveTimeoutUtils.java: covered_branches is 2 and the full result gives 1; junit-jupiter-api/src/main/java/org/junit/jupiter/api/timeout/PreemptiveTimeoutUtils.java: branch_coverage is 1.000000000000 and the full result gives 0.500000000000; 9: differences: junit-platform-engine/src/main/java/org/junit/platform/engine/support/hierarchical/WorkerThreadPoolHierarchicalTestExecutorService.java: covered_branches is 111 and the full result gives 110; junit-platform-engine/src/main/java/org/junit/platform/engine/support/hierarchical/WorkerThreadPoolHierarchicalTestExecutorService.java: branch_coverage is 0.816176470588 and the full result gives 0.808823529412; 12: differences: junit-platform-engine/src/main/java/org/junit/platform/engine/support/hierarchical/WorkerThreadPoolHierarchicalTestExecutorService.java: covered_lines is 347 and the full result gives 351; junit-platform-engine/src/main/java/org/junit/platform/engine/support/hierarchical/WorkerThreadPoolHierarchicalTestExecutorService.java: missed_lines is 39 and the full result gives 35; junit-platform-engine/src/main/java/org/junit/platform/engine/support/hierarchical/WorkerThreadPoolHierarchicalTestExecutorService.java: line_coverage is 0.898963730570 and the full result gives 0.909326424870 **Resultado aceito como válido** apesar da verificação cruzada (ver Seção 2.6). 2 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`). Rodadas de ajuste do ambiente: 12.

### 26. pydantic/pydantic

Adjustment 1 (earlier run): roots set by hand (production pydantic, tests tests/) and the suite limited to tests/; the baseline stopped at collection because the marker thread_unsafe, which the pytest-run-parallel plugin registers, was unknown. Adjustment 2: the test environment is the one of the CI test job, uv sync --all-packages --group testing-extra --all-extras: the packages of uv.lock are exported and installed as they are (pytest-run-parallel among them), except coverage and pytest-cov (the measuring tool stays the pinned coverage.py), and pydantic-core is built from the tree of the anchor, which has changes after its 2.50.0 release, with the profile that the CI's editable install uses (dev), with Rust stable (1.100.0) installed for the build and removed afterwards. The suite is make test: the project's pytest options (benchmarks disabled) with --parallel-threads 1, over tests/ (pydantic and pydantic_core tests). Without coverage it took 1.3 min in the container: 13056 passed, 484 skipped by the project's own conditions, 37 xfailed, no failure. Adjustment 3: tests/pydantic_core is a symbolic link to ../pydantic-core/tests, and the executor copies the repository for each run following the links, so the copy holds a plain folder. tests/pydantic_core/test_docstrings.py finds the sources of pydantic-core through Path(__file__).resolve(), which no longer leads there, and fails at collection. It is ignored (--ignore), as the CI itself does in its pydantic-core build jobs: it runs the 67 docstring examples of pydantic_core/core_schema.py, which test pydantic-core, not the production code of pydantic. On a copy with the links followed, the rest of the suite passes: 12989 passed, 37 xfailed. Rodadas de ajuste do ambiente: 3.

### 27. apache/commons-lang

Default configuration of the queue: discovered roots, default exclusions. **Parada em `cross-check`:** 3: differences: src/main/java/org/apache/commons/lang3/concurrent/Memoizer.java: covered_branches is 5 and the full result gives 6; src/main/java/org/apache/commons/lang3/concurrent/Memoizer.java: branch_coverage is 0.833333333333 and the full result gives 1.000000000000; 9: differences: src/main/java/org/apache/commons/lang3/concurrent/Memoizer.java: covered_branches is 5 and the full result gives 6; src/main/java/org/apache/commons/lang3/concurrent/Memoizer.java: branch_coverage is 0.833333333333 and the full result gives 1.000000000000; 12: differences: src/main/java/org/apache/commons/lang3/concurrent/LazyInitializer.java: covered_branches is 6 and the full result gives 5; src/main/java/org/apache/commons/lang3/concurrent/LazyInitializer.java: branch_coverage is 1.000000000000 and the full result gives 0.833333333333 **Resultado aceito como válido** apesar da verificação cruzada (ver Seção 2.6). 49 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`).

### 28. explosion/spaCy

Adjustments 1 and 2 (earlier runs): the compiled extensions (spacy.symbols and the others) and spacy/git_info.py exist only in the installed package, so the image keeps them and the driver puts them in the run copy before the measured run. Adjustment 3: the earlier install hid its errors (every step ended with || true) and the package was not built, so the copy had no git_info.py. The image now installs as the CI does: requirements.txt, then the package built from the source (Cython extensions compiled, 4 build jobs), with every step checked. The build also copies requirements.txt, setup.cfg and pyproject.toml into spacy/tests/package as test.txt, test.cfg and test.toml, which test_build_dependencies reads (the CI runs the tests of the installed package, pytest --pyargs spacy); they go to the run copy with the extensions. git_info.py is left out of the measurement because it is not tracked, and the Cython sources (.pyx) are not measured by coverage.py. Six CLI tests need the internet (the model compatibility table and project clone/assets from GitHub) and are deselected. 667 tests are skipped by the project's own --slow option (the CI does not pass it either) and 520 need optional language packages (pymorphy3, sudachipy, pyvi, natto) that the requirements do not install. Without coverage the suite took 5.1 min in the container: 3610 passed, 1229 skipped. 6 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`). Rodadas de ajuste do ambiente: 3.

### 29. spring-projects/spring-batch

Default configuration of the queue: discovered roots, default exclusions. Adjustment 1: the build uses Error Prone, which needs a JDK 25 javac option; the image uses the official Maven image on JDK 25 (maven:3.9-eclipse-temurin-25). 1 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`). Rodadas de ajuste do ambiente: 1.

### 30. ansible/ansible

Adjustment 1: explicit roots. The automatic discovery took lib/ansible/plugins/test (the Jinja test plugins, production code) for a test folder and left no production file; production is lib/ansible and the suite is the pytest unit tests of test/units (test/integration runs through ansible-test, not pytest). ansible-core requires Python 3.13, so the base image is python:3.13. Only the runtime and unit-test requirements are installed, not ansible itself, so the suite imports the repository copy (lib, plus test for the units package and test/lib for ansible_test). Adjustment 2: five tests of TestFindIniFile replace os.stat for the whole process with a function that asserts on its argument; coverage.py calls os.path.exists while it re-reads sys.path, hits that assertion and stops measuring (the first baseline ended at 17% with 'No data to report'). Those five tests are deselected in every window: they break the measuring tool, not the product. Adjustment 3: the suite runs as ansible-test runs it. Plain pytest over test/units failed 599 tests (also without coverage): ansible-test runs each test in its own fork (the ansible_forked plugin), with its default.ini and environment, and splits the unit tests into three runs (controller; modules and module_utils with a package that exposes only ansible.module_utils and ansible.modules). Reproduced in the isolated container, the three runs leave 3 failures of 6,800 tests. coverage.py follows the forks with patch = _exit, fork, subprocess and parallel data files, merged before the report; the three JUnit reports are merged into one. The 599 deselections of the earlier round were dropped; the 3 remaining failures execute files from /tmp, which the isolation mounts without exec, and are deselected. Adjustment 4: under coverage, one fork per test took the three runs to about 29.5 min, at the 30 min limit of a suite; ansible-test itself runs them with pytest-xdist (-n auto), which coverage.py follows through its a1_coverage.pth and the serialized configuration (same scope). In the isolated container the baseline took 12.2 min with no failure, and its totals matched the serial run (30,809 against 30,806 covered lines of 62,781). 29 more tests are deselected because they replace os.lstat, os.stat or os.path.exists, which coverage.py calls in the forked process (25 of test_set_mode_if_different crash, one of test_filesystem raises inside posixpath, three of TestFindIniFile see the wrong file): 37 deselected tests in all, of about 6,855. Adjustment 5: the baseline did not analyse 14 production files. Twelve are plugins of the internal collection lib/ansible/_internal/ansible_collections/ansible/_protomatter, in folders without __init__.py, which coverage.py skips when it looks for never-executed files; include_namespace_packages brings them in (checked in the container: 588 files reported). The other two are symlinks to other production files (module_utils/ansible_release.py to release.py, modules/systemd.py to systemd_service.py); coverage.py credits their execution to the target, so they are not separate code and are excluded from the production scope. **Parada em `cross-check`:** 12: differences: lib/ansible/module_utils/basic.py: covered_lines is 812 and the full result gives 810; lib/ansible/module_utils/basic.py: missed_lines is 321 and the full result gives 323; lib/ansible/module_utils/basic.py: line_coverage is 0.716681376876 and the full result gives 0.714916151809 **Resultado aceito como válido** apesar da verificação cruzada (ver Seção 2.6). 37 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`). Rodadas de ajuste do ambiente: 5.

### 31. apache/commons-math

Default configuration of the queue: discovered roots, default exclusions. **Parada em `cross-check`:** 12: differences: commons-math-legacy/src/main/java/org/apache/commons/math4/legacy/optim/nonlinear/scalar/noderiv/CMAESOptimizer.java: covered_lines is 412 and the full result gives 413; commons-math-legacy/src/main/java/org/apache/commons/math4/legacy/optim/nonlinear/scalar/noderiv/CMAESOptimizer.java: missed_lines is 57 and the full result gives 56; commons-math-legacy/src/main/java/org/apache/commons/math4/legacy/optim/nonlinear/scalar/noderiv/CMAESOptimizer.java: line_coverage is 0.878464818763 and the full result gives 0.880597014925 **Resultado aceito como válido** apesar da verificação cruzada (ver Seção 2.6).

### 32. django/django

Adjustment 1: the earlier run collected the suite with pytest, which Django does not use (300 modules failed to collect). The suite is the CI command, python -Wall tests/runtests.py -v2, on SQLite (tests/test_sqlite.py) and in parallel, one process per CPU, with tests/requirements/py3.txt and the project installed (no dependencies; the suite imports the repository copy). Django's runner writes no JUnit report, so the run uses settings that extend test_sqlite with a DiscoverRunner that also writes the totals of its result, as the tornado profile does with tornado's runner. The test processes are forks of the runner, so coverage.py measures each one in parallel and merges them before the report. The roots are explicit: production django (django/test, the testing framework of the package, is production; the discovery had taken it for tests), tests tests/. Without coverage the suite took 6.9 min in the container with 8 processes: 19953 tests, OK, 1540 skipped. Adjustment 2: the first restricted probe measured files outside its filter. tests/runtests.py sets COVERAGE_PROCESS_START to the project's tests/.coveragerc so that Django measures its own subprocesses, and the forked test processes restarted coverage with that configuration, without our scope. With patch = _exit, fork, subprocess (as in ansible), coverage.py hands its own configuration, scope included, to every child through COVERAGE_PROCESS_CONFIG, which takes precedence: the test processes and the subprocesses that Django's runner means to measure (django-admin in admin_scripts) are measured with the frozen configuration and the window's scope. **Parada em `cross-check`:** 3: differences: django/core/files/storage/filesystem.py: covered_lines is 133 and the full result gives 131; django/core/files/storage/filesystem.py: missed_lines is 4 and the full result gives 6; django/core/files/storage/filesystem.py: line_coverage is 0.970802919708 and the full result gives 0.956204379562; 9: differences: django/core/files/storage/filesystem.py: covered_lines is 133 and the full result gives 131; django/core/files/storage/filesystem.py: missed_lines is 4 and the full result gives 6; django/core/files/storage/filesystem.py: line_coverage is 0.970802919708 and the full result gives 0.956204379562 **Resultado aceito como válido** apesar da verificação cruzada (ver Seção 2.6). Rodadas de ajuste do ambiente: 2.

### 33. FasterXML/jackson-databind

Default configuration of the queue: discovered roots, default exclusions. **Parada em `cross-check`:** 6: differences: src/main/java/tools/jackson/databind/type/MapLikeType.java: covered_branches is 26 and the full result gives 25; src/main/java/tools/jackson/databind/type/MapLikeType.java: branch_coverage is 0.650000000000 and the full result gives 0.625000000000; src/main/java/tools/jackson/databind/type/ReferenceType.java: covered_branches is 20 and the full result gives 19; 9: differences: src/main/java/tools/jackson/databind/type/MapLikeType.java: covered_branches is 26 and the full result gives 25; src/main/java/tools/jackson/databind/type/MapLikeType.java: branch_coverage is 0.650000000000 and the full result gives 0.625000000000; src/main/java/tools/jackson/databind/type/ReferenceType.java: covered_branches is 20 and the full result gives 19; 12: differences: src/main/java/tools/jackson/databind/type/MapLikeType.java: covered_branches is 26 and the full result gives 25; src/main/java/tools/jackson/databind/type/MapLikeType.java: branch_coverage is 0.650000000000 and the full result gives 0.625000000000; src/main/java/tools/jackson/databind/type/ReferenceType.java: covered_branches is 20 and the full result gives 19 **Resultado aceito como válido** apesar da verificação cruzada (ver Seção 2.6). 2 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`).

### 34. matplotlib/matplotlib

Default configuration of the queue: discovered roots, default exclusions. Adjustment 1: matplotlib compiled extensions (for example _c_internal_utils) exist only in the installed package; kept at install and restored into lib/ before the measured run; the package is in lib/, so lib is on the path. 2 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`). Rodadas de ajuste do ambiente: 1.

### 35. jfree/jfreechart

Default configuration of the queue: discovered roots, default exclusions.

### 36. keras-team/keras

Default configuration of the queue: discovered roots, default exclusions. Adjustment 1: the test suite needs the project requirements (requirements.txt, with a backend), installed in the image before the package. Rodadas de ajuste do ambiente: 1.

### 37. apache/maven

Default configuration of the queue: discovered roots, default exclusions. Adjustment 2: the module that fails its tests is impl/maven-cli; it is excluded from the reactor with its path (-pl !impl/maven-cli). The module names are not reactor paths. module-info.java files are excluded: they compile to module descriptors, not to measurable classes, and the report does not cover them. **Parada em `cross-check`:** 3: differences: impl/maven-di/src/main/java/org/apache/maven/di/impl/InjectorImpl.java: covered_branches is 120 and the full result gives 121; impl/maven-di/src/main/java/org/apache/maven/di/impl/InjectorImpl.java: branch_coverage is 0.857142857143 and the full result gives 0.864285714286; 6: differences: impl/maven-di/src/main/java/org/apache/maven/di/impl/InjectorImpl.java: covered_branches is 120 and the full result gives 121; impl/maven-di/src/main/java/org/apache/maven/di/impl/InjectorImpl.java: branch_coverage is 0.857142857143 and the full result gives 0.864285714286; 9: differences: impl/maven-di/src/main/java/org/apache/maven/di/impl/InjectorImpl.java: covered_branches is 120 and the full result gives 121; impl/maven-di/src/main/java/org/apache/maven/di/impl/InjectorImpl.java: branch_coverage is 0.857142857143 and the full result gives 0.864285714286 **Resultado aceito como válido** apesar da verificação cruzada (ver Seção 2.6). 9 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`). Rodadas de ajuste do ambiente: 2.

### 38. sqlalchemy/sqlalchemy

Adjustment 1: the first run used the default configuration of the queue and was stopped at the 30 min limit of a suite with 57% of the tests run (exit code 137 at 1800 s): it ran the suite in one process, and the discovery had taken test/ for production. Production is lib/sqlalchemy (test/conftest.py puts the lib folder of the copy first on sys.path, so the suite imports the repository copy); the suite is the command of the project's tox environments: pytest -n4 --max-worker-restart=5 --db sqlite -m "not memory_intensive and not mypy", the project's addopts cleared (-v would print every test). coverage.py follows the pytest-xdist workers (patch = _exit, fork, subprocess, parallel data files merged before the report), as in ansible. The project has no lock file: the test dependencies (pytest, pytest-xdist, the asyncio extra with greenlet) are resolved as of the day after the anchor (uv pip install --exclude-newer 2026-10-27), and the Cython extensions are not built (DISABLE_SQLALCHEMY_CEXT=1), since the suite imports the pure-Python modules of the copy. **Parada em `cross-check`:** 6: differences: lib/sqlalchemy/orm/identity.py: covered_branches is 35 and the full result gives 34; lib/sqlalchemy/orm/identity.py: branch_coverage is 0.833333333333 and the full result gives 0.809523809524; lib/sqlalchemy/orm/loading.py: covered_lines is 637 and the full result gives 638; 9: differences: lib/sqlalchemy/orm/dependency.py: covered_branches is 295 and the full result gives 294; lib/sqlalchemy/orm/dependency.py: branch_coverage is 0.899390243902 and the full result gives 0.896341463415; lib/sqlalchemy/sql/base.py: covered_lines is 912 and the full result gives 914; 12: differences: lib/sqlalchemy/orm/loading.py: covered_lines is 637 and the full result gives 638; lib/sqlalchemy/orm/loading.py: missed_lines is 28 and the full result gives 27; lib/sqlalchemy/orm/loading.py: line_coverage is 0.957894736842 and the full result gives 0.959398496241 **Resultado aceito como válido** apesar da verificação cruzada (ver Seção 2.6). Rodadas de ajuste do ambiente: 1.

### 39. google/closure-compiler

Default configuration of the queue: discovered roots, default exclusions. Build system not identified by the listing; treated as Maven and may block. **Parada em `mining`:** HistoryError: empty-production: no production file matches the project profile **Excluído da amostra** (ver Seção 2.7).

### 40. pandas-dev/pandas

Default configuration of the queue: discovered roots, default exclusions. Adjustment 1: pandas compiled extensions (pandas._libs.*) exist only in the installed package; kept at install, restored into the run copy before the measured run (same approach as spaCy). Adjustment 2: pandas/_version_meson.py is generated at build time (like the compiled extensions), so it is kept with them at install. Adjustment 3 (a third round, accepted on 2026-11-15 above the limit of two): pytest-xdist and the test extra the project declares ('.[test]': pytest and pytest-xdist) are installed, and every install step now stops the image build when it fails, instead of being ignored. The suite runs as in the CI of pandas: the tests marked single_cpu in one process and the others with pytest-xdist (-n auto), under coverage.py in parallel mode (patch = _exit, fork, subprocess, as in sqlalchemy), and the two JUnit reports are merged; in a single process the suite of more than 200,000 tests would not fit the 30 min limit. The optional dependencies are not installed, so the tests that need them are skipped by the suite itself. Adjustment 4 (first run on AWS, 2026-11-15): the 16 workers ran the suite in 5.5 min, but about 4,000 tests failed on the environment and the run was stopped at the 30 min limit while pytest was still writing their report. Two causes: python-dateutil 4.0.0, released on 2026-11-01, after the anchor (about 3,000 time zone errors), so the dependencies are resolved as of the anchor date with uv (--exclude-newer 2026-10-27T00:00:00Z, as in sqlalchemy); and the test data the project marks export-ignore in .gitattributes, which the copy of the flow left out until the flow was fixed (Section 2.5). Adjustment 5 (a fifth round, 2026-11-16): the second run on AWS completed (cross-check ok in the four windows), but deselect round 1 had left out 4,017 tests, 3,406 of them parametrized with a dateutil time zone (most with dateutil/US/Pacific or dateutil/Asia/Singapore): the resolution as of the anchor date had picked python-dateutil 3.0.0 (released on 2026-10-21), with which pandas fails on every dateutil zone (AttributeError: 'NoneType' object has no attribute 'total_seconds'). The project had pinned it before the anchor (CI: temporary pin dateutil to <3, #71461, 2026-10-22; and test-requires = python-dateutil<3 in pyproject.toml), so the image installs python-dateutil<3 (2.9.0.post0); in the image, the dateutil tests of test_datetimelike.py and test_datetime64.py then pass (1,798 passed, none failed). The deselection list, made in the environment with dateutil 3.0.0, is cleared and the deselect rounds start again. That completed run stays in the history of the branch (commit 941b27f). The run with python-dateutil<3 (2026-11-16) stopped in 4 s, before any test: pandas/conftest.py builds a date range in US/Pacific, and zoneinfo found no such key. python-dateutil 3.0.0 required the tzdata package of PyPI, which carried the legacy zone names; without it, zoneinfo reads only the system database, and the tzdata of Debian 13 (the base image) moved the legacy names (US/*) to tzdata-legacy. Adjustment 6: the install adds tzdata>=2023.3, the pin of pandas' own requirements-dev.txt and environment.yml, resolved at the anchor date like the other packages; it restores the zone data the earlier completed run had. Machine: m7i.4xlarge on AWS, us-east-2c (16 vCPU, 62 GiB); its times are not comparable with those of the batch machine. Container memory bound: 48g (TCC_CONTAINER_MEMORY). 435 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`). Rodadas de ajuste do ambiente: 6.

### 41. spring-projects/spring-security

Default configuration of the queue: discovered roots, default exclusions. Adjustment 1: the web module packs a JavaScript bundle (spring-security-webauthn.js) that the spring-security-javascript module builds with npm and esbuild, through a Node.js distribution the Gradle node plugin downloads; offline, the first baseline (on AWS) stopped before any test (no cached org.nodejs:node:24.21.0). The image builds the bundle with network (npm_run_assemble), keeps javascript/build/dist, and the driver puts it back in the copy before Gradle, which skips the npm tasks (-x :spring-security-javascript:npm_run_assemble). The bundle is not Java and not measured; no test is left out. Adjustment 2: with the bundle in place, the second baseline on AWS stopped after 2.3 min on :spring-security-aspects:compileAspectj, which resolves aspectjtools through a configuration created only when it runs, which tccResolve cannot see (no cached org.aspectj:aspectjtools:1.9.25.1 offline); no test had failed. The image also compiles every test source set (testClasses) with network, as in spring-framework, junit-framework and mockito. Third run on AWS (2026-11-16, windows reused from the mining of the earlier run): the baseline passed (13,768 tests, 45 skipped) and the restricted probe failed on 4 tests of PrePostAuthorizeHintsRegistrarTests, which deselect.py added (round 1). In the run after it, every condition failed in 0.2 s with exit 126: the Gradle driver passed the classes of the window to the init script in one environment variable, which was longer than the 128 KiB the kernel accepts for one string (279 KB in full, 134 KB in 3 months), so every command of the driver failed with "Argument list too long". Not an adjustment of this repository: the Gradle template now passes those classes in a file, and the agent option reaches the test JVMs through a Java argument file (Section 2.5). Machine: m7i.4xlarge on AWS, us-east-2c (16 vCPU, 62 GiB); its times are not comparable with those of the batch machine. Container memory bound: 48g (TCC_CONTAINER_MEMORY). 1 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`). Rodadas de ajuste do ambiente: 2.

### 42. google/guava

Adjustment 1: explicit roots. The parent pom sets <sourceDirectory>src</sourceDirectory> and <testSourceDirectory>test</testSourceDirectory> for every module, so the discovery (src/main/java) found nothing. Production is the core library guava/src; the suite is guava-tests/test and guava-testlib/test. guava-testlib/src (a library of test helpers), guava-gwt and the android/ flavour (a separate Maven project) are out of the production scope. The Maven template now maps a target/classes folder to production through the module of each root, which also covers this layout. Adjustment 2: the build declares JDK toolchains (temurin 27 to compile, temurin 21 to test) through org.mvnsearch:toolchains-maven-plugin, which downloads missing JDKs into ~/.m2/jdks and registers them in ~/.m2/toolchains.xml. The prefetch (with network) installed them under /root, which the offline run (another user, another user.home) did not see, so it tried to download again and failed. Maven now runs with -Duser.home=/opt/maven-home in the prefetch and in every condition: the JDKs and the toolchains file are inside the image and readable offline. Adjustment 3 (deviation, flaky test): UninterruptibleFutureTest (11 tests) is deselected in every window. Its test testMakeUninterruptible_timeoutPreservedThroughInterruption asserts a 1-second timeout; it passed in the baseline and in four conditions and failed only in the 12-month one, which left that window without data. MoreFilesTest, by contrast, failed in the baseline (it expects a permission error that the environment does not produce). **Parada em `cross-check`:** 3: differences: guava/src/com/google/common/collect/MapMakerInternalMap.java: covered_lines is 760 and the full result gives 761; guava/src/com/google/common/collect/MapMakerInternalMap.java: missed_lines is 152 and the full result gives 151; guava/src/com/google/common/collect/MapMakerInternalMap.java: line_coverage is 0.833333333333 and the full result gives 0.834429824561; 6: differences: guava/src/com/google/common/util/concurrent/AbstractFutureState.java: covered_lines is 211 and the full result gives 209; guava/src/com/google/common/util/concurrent/AbstractFutureState.java: missed_lines is 22 and the full result gives 24; guava/src/com/google/common/util/concurrent/AbstractFutureState.java: line_coverage is 0.905579399142 and the full result gives 0.896995708155; 9: differences: guava/src/com/google/common/cache/LocalCache.java: covered_branches is 628 and the full result gives 627; guava/src/com/google/common/cache/LocalCache.java: branch_coverage is 0.904899135447 and the full result gives 0.903458213256; guava/src/com/google/common/util/concurrent/AbstractFuture.java: covered_branches is 117 and the full result gives 116; 12: differences: guava/src/com/google/common/hash/BloomFilterStrategies.java: covered_lines is 103 and the full result gives 102; guava/src/com/google/common/hash/BloomFilterStrategies.java: missed_lines is 2 and the full result gives 3; guava/src/com/google/common/hash/BloomFilterStrategies.java: line_coverage is 0.980952380952 and the full result gives 0.971428571429 **Resultado aceito como válido** apesar da verificação cruzada (ver Seção 2.6). 2 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`). Rodadas de ajuste do ambiente: 3.

### 43. spring-projects/spring-boot

Adjustment 1: production roots reduced from 375 to 144. The discovery had taken for production the sample projects that the build plugins use in their tests (src/dockerTest/projects, src/intTest/projects), the smoke-test applications, the internal test-support modules and a build-logic plugin (gradle/plugins); none of them is shipped code. The mining had stopped on an origin tie inside smoke-test under the original tie rule; the amended rule (docs/methodology/emenda-empate-de-origem-pt-br.md) applies now. First run on AWS (2026-11-15, 16 vCPU, 48g): the mining took 2 h 22 min and the image 3 min; the baseline ran only the tests of buildSrc (the build logic, not the product: 23 of its ArchitectureCheckTests failed, Gradle TestKit builds offline) and reached the 30 min limit before any test of the product. Adjustment 2: -x :buildSrc:test leaves them out, as in spring-framework, and the image compiles every test source set (testClasses) with network, so that a compiler resolved only when its task runs (Kotlin, AspectJ) does not stop the offline build, as in spring-framework, junit-framework and mockito. Second run on AWS (2026-11-16): the mining took 2 h 29 min (its windows are kept for the next runs), the image 3 min and the whole baseline 11.6 min (1,724 Gradle tasks). It stopped on three tasks that are not tests (exit 3, reported as 1 because the cleanup of the Gradle home failed under set -e; the driver now ignores that failure): generateHelpMojo of spring-boot-maven-plugin runs Maven 3.6.3 (MavenCli) inside the build, and its local repository, under user.home, was /root/.m2 in the image and an unwritable /home/ubuntu/.m2 in the conditions; the eight gRPC smoke tests could not run protoc, which the protobuf plugin marks executable in the read-only dependency cache, because in the image the build cache of the project gave the outputs of generateProto and protoc never ran; and the Ant smoke test (antRun) builds a sample with Ant and Ivy, which download from Maven Central. Adjustment 3: the Gradle template gives the MavenCli JVMs /opt/maven-home as user.home, filled by the image build and read offline (checked with Maven 3.6.3: helpmojo offline, read-only, uid 1000); the prefetch of the image runs without the build cache (--no-build-cache), so protoc runs there and becomes executable; antRun is left out (-x) and its test, SampleAntApplicationIT, is deselected (it runs the jar Ant builds in another JVM, without the agent, so no coverage is lost). The 46 test classes that failed in that baseline are deselected by hand, from the Gradle output, as deselect.py would (the JUnit reports were not kept because the driver stopped first): Gradle TestKit builds of the Gradle plugin (23 classes), tests that resolve other versions of a library from Maven Central while they run (ModifiedClassPathClassLoader: Log4J2LoggingSystemTests, Flyway110, Gson210, Liquibase423 and others), and tests that need DNS or a network service (Jetty, HttpComponents DNS resolver, MongoDB, OTLP, Ganglia, the OAuth2 client smoke tests). Third run on AWS (2026-11-16): the image took 7 min and the whole baseline 11.3 min; its 19,015 tests ran without failures (86 skipped), but the flow refused its report: it held the 18 classes of the copies of the Android JSON library that three modules (spring-boot-cli, spring-boot-configuration-metadata and spring-boot-configuration-processor) keep in src/json-shade/java and compile with their main classes, outside the production roots. Adjustment 4 (a fourth round, under the approval of 2026-11-16 to carry on with spring-boot): the Gradle driver leaves out of the report the top-level classes of the tracked sources of other source sets (src/<set>/java, except main and test) that have no file of the same path in a production root, as it does with generated classes (template fix, Section 2.5). Machine: m7i.4xlarge on AWS, us-east-2c (16 vCPU, 62 GiB); its times are not comparable with those of the batch machine. Container memory bound: 48g (TCC_CONTAINER_MEMORY). **Parada em `cross-check`:** 3: differences: core/spring-boot-docker-compose/src/main/java/org/springframework/boot/docker/compose/lifecycle/DockerComposeSkipCheck.java: covered_lines is 24 and the full result gives 23; core/spring-boot-docker-compose/src/main/java/org/springframework/boot/docker/compose/lifecycle/DockerComposeSkipCheck.java: missed_lines is 2 and the full result gives 3; core/spring-boot-docker-compose/src/main/java/org/springframework/boot/docker/compose/lifecycle/DockerComposeSkipCheck.java: line_coverage is 0.923076923077 and the full result gives 0.884615384615; 6: differences: core/spring-boot-docker-compose/src/main/java/org/springframework/boot/docker/compose/lifecycle/DockerComposeSkipCheck.java: covered_lines is 24 and the full result gives 23; core/spring-boot-docker-compose/src/main/java/org/springframework/boot/docker/compose/lifecycle/DockerComposeSkipCheck.java: missed_lines is 2 and the full result gives 3; core/spring-boot-docker-compose/src/main/java/org/springframework/boot/docker/compose/lifecycle/DockerComposeSkipCheck.java: line_coverage is 0.923076923077 and the full result gives 0.884615384615; 9: differences: core/spring-boot/src/main/java/org/springframework/boot/logging/log4j2/Log4J2LoggingSystem.java: covered_branches is 57 and the full result gives 55; core/spring-boot/src/main/java/org/springframework/boot/logging/log4j2/Log4J2LoggingSystem.java: branch_coverage is 0.606382978723 and the full result gives 0.585106382979; 12: differences: core/spring-boot-docker-compose/src/main/java/org/springframework/boot/docker/compose/lifecycle/DockerComposeSkipCheck.java: covered_lines is 24 and the full result gives 23; core/spring-boot-docker-compose/src/main/java/org/springframework/boot/docker/compose/lifecycle/DockerComposeSkipCheck.java: missed_lines is 2 and the full result gives 3; core/spring-boot-docker-compose/src/main/java/org/springframework/boot/docker/compose/lifecycle/DockerComposeSkipCheck.java: line_coverage is 0.923076923077 and the full result gives 0.884615384615 **Resultado aceito como válido** apesar da verificação cruzada (ver Seção 2.6). 47 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`). Rodadas de ajuste do ambiente: 4.

### 44. spring-projects/spring-framework

Default configuration of the queue: discovered roots, default exclusions. Rerun with the amended tie rule: the mining passed (51 min). Adjustment 1: the first baseline ran only the tests of buildSrc (the build logic, not the product) and stopped on MultiReleaseJarPluginTests in 1.5 min; -x :buildSrc:test leaves them out (checked with --dry-run: every module test task stays in the plan), and the buildSrc class is dropped from the deselection list. Open: spring-core alone ran 5,340 tests offline with the agent, 7 of them failing on the synthetic members JaCoCo adds (tests that list declared methods); the full suite, with the build's own org.gradle.parallel=true and -Xmx2048m, exhausted the 7.7 GB of memory of the machine and was stopped, so the repository is not rerun yet. First run on AWS (2026-11-15, 16 vCPU, 48g): the mining took 42 min and the whole baseline about 5 min. Adjustment 2: :spring-aspects:compileAspectj resolves aspectjtools through a configuration created only when it runs, which tccResolve cannot see, so it failed offline and the driver stopped the run (Section 2.5); the image compiles every test source set (testClasses) with network, as in junit-framework and mockito. Deselect round 2: every other test task ran in that baseline, and 9 tests of 6 classes failed, all of them on reflection that the synthetic members of JaCoCo change (getDeclaredMethods, the order of getDeclaredConstructors, the choice among setters); the JUnit reports were not kept because the driver stopped first, so the classes were taken from the Gradle output and deselected by hand, as deselect.py would, which saves a second mining of 42 min. Second run on AWS (2026-11-16, the mining reused): the image compiled the build and the whole suite ran (31,902 tests, about 5 min); the two automatic deselect rounds left out GenericTypeResolverTests and AbstractAnnotationMetadataTests (reflection on the synthetic members of JaCoCo, as the others), but declaredMethodsToString of the nested MethodTests still failed twice. Those runs came through DefaultAnnotationMetadataTests and SimpleAnnotationMetadataTests, already in the list: they declare no test of their own and inherit the @Nested classes of the abstract AbstractAnnotationMetadataTests, and the Gradle filter (excludeTestsMatching) alone did not keep those nested runs out. Adjustment 3 (template fix): the init script also leaves the class file of each listed class out of the scan, with its nested classes. Checked on AWS with the spring-core tests in the image: the failure is reproduced with the filter alone, and with the fix the build passes; the only tests no longer run are the 96 nested runs of those two listed classes (5,259 to 5,163), and the nested classes still run once, through StandardAnnotationMetadataTests, and pass. Machine: m7i.4xlarge on AWS, us-east-2c (16 vCPU, 62 GiB); its times are not comparable with those of the batch machine. Container memory bound: 48g (TCC_CONTAINER_MEMORY). **Parada em `cross-check`:** 3: differences: spring-beans/src/main/java/org/springframework/beans/CachedIntrospectionResults.java: covered_branches is 97 and the full result gives 98; spring-beans/src/main/java/org/springframework/beans/CachedIntrospectionResults.java: branch_coverage is 0.822033898305 and the full result gives 0.830508474576; spring-core/src/main/java/org/springframework/core/io/buffer/SubscriberInputStream.java: covered_lines is 141 and the full result gives 143; 6: differences: spring-beans/src/main/java/org/springframework/beans/CachedIntrospectionResults.java: covered_branches is 97 and the full result gives 98; spring-beans/src/main/java/org/springframework/beans/CachedIntrospectionResults.java: branch_coverage is 0.822033898305 and the full result gives 0.830508474576; spring-beans/src/main/java/org/springframework/beans/factory/support/DefaultListableBeanFactory.java: covered_branches is 722 and the full result gives 723; 9: differences: spring-beans/src/main/java/org/springframework/beans/factory/support/DefaultListableBeanFactory.java: covered_branches is 722 and the full result gives 723; spring-beans/src/main/java/org/springframework/beans/factory/support/DefaultListableBeanFactory.java: branch_coverage is 0.857482185273 and the full result gives 0.858669833729; spring-core/src/main/java/org/springframework/core/io/buffer/DataBufferUtils.java: covered_lines is 298 and the full result gives 299; 12: differences: spring-beans/src/main/java/org/springframework/beans/factory/support/DefaultListableBeanFactory.java: covered_branches is 722 and the full result gives 723; spring-beans/src/main/java/org/springframework/beans/factory/support/DefaultListableBeanFactory.java: branch_coverage is 0.857482185273 and the full result gives 0.858669833729; spring-context-support/src/main/java/org/springframework/scheduling/quartz/AdaptableJobFactory.java: covered_lines is 1 and the full result gives 7 **Resultado aceito como válido** apesar da verificação cruzada (ver Seção 2.6). 8 teste(s) ou classe(s) excluídos por falharem no ambiente isolado (ver `coverage-batch-deselected-tests.csv`). Rodadas de ajuste do ambiente: 3.
<!-- generated:notes:end -->

## 6. Arquivos de dados

Ficam em [`data/results/coverage/`](../../data/results/coverage/). São CSV em UTF-8, separados por
vírgula, com cabeçalho na primeira linha, datas em ISO 8601 (UTC), decimais com ponto e campo
vazio para valor ausente. Leem direto com `pandas.read_csv` ou `read.csv`. Salvar o mesmo
repositório de novo substitui as linhas dele.

### 6.1. `coverage-batch-order.csv` (uma linha por repositório)

| Coluna | Significado |
|---|---|
| `position` | Posição na fila |
| `repo_id`, `slug` | `dono/nome` no GitHub e nome curto |
| `language` | `java` ou `python` |
| `source` | Origem na triagem: `GitHub`, `Defects4J` ou `BugsInPy` |
| `production_loc` | Linhas de produção usadas para ordenar |
| `test_case_count_screening` | Testes contados na triagem |
| `measure_error` | Erro da contagem, se houve |

### 6.2. `coverage-batch-repositories.csv` (uma linha por repositório processado)

| Coluna | Significado |
|---|---|
| `position`, `repo_id`, `slug`, `language` | Como acima |
| `build_system` | `maven`, `gradle` ou `python` |
| `tool`, `tool_version` | `jacoco 0.8.15` ou `coverage.py 7.16.1` |
| `status` | `completed`, `blocked` (parou antes de medir) ou `failed` (mediu, mas a verificação cruzada reprovou) |
| `review` | Decisão tomada depois da execução: `accepted` para um resultado `failed` considerado válido (Seção 2.6), `excluded` para um repositório retirado da amostra (Seção 2.7); vazio quando não há decisão |
| `stop_stage`, `stop_reason` | Etapa em que parou (`clone`, `mining`, `build`, `qualify`, `consolidate`, `run`, `cross-check`) e o motivo |
| `anchor_sha`, `anchor_date_utc` | Commit âncora e sua data |
| `first_parent_commits` | Commits na linha principal |
| `production_loc_order` | Linhas da contagem que definiu a ordem |
| `image_digest` | Digest da imagem usada |
| `tests_total`, `tests_skipped` | Testes executados e pulados na referência |
| `tests_deselected` | Testes (ou classes) excluídos |
| `deselect_rounds`, `adjust_rounds` | Rodadas de exclusão e de ajuste do ambiente |
| `files_full` | Arquivos de produção na janela `full` |
| `total_seconds` | Duração de todo o processamento do repositório |
| `finished_at_utc` | Término |
| `notes` | Observações |

### 6.3. `coverage-batch-windows.csv` (repositório × janela)

| Coluna | Significado |
|---|---|
| `repo_id`, `language` | Como acima |
| `window` | `full`, `12`, `9`, `6` ou `3` (meses) |
| `files` | Arquivos da janela |
| `loc` | Linhas de código dos arquivos da janela |
| `eligible_lines`, `covered_lines` | Linhas executáveis e cobertas |
| `line_coverage_pct` | `covered_lines / eligible_lines × 100` |
| `eligible_branches`, `covered_branches`, `branch_coverage_pct` | O mesmo para ramos |
| `duration_seconds` | Duração do comando nativo (suíte com cobertura) |
| `cross_check` | `ok`, `differences: …` ou `n/a` (a `full` é a referência) |
| `condition_status` | Resultado da condição |

**Atenção:** as unidades diferem entre ferramentas. JaCoCo conta linhas com instruções;
coverage.py conta instruções analisadas. Compare janelas dentro de uma linguagem, não entre
linguagens.

### 6.4. `coverage-batch-files.csv` (repositório × janela × arquivo)

As linhas do contrato `coverage-results.csv` do piloto, com `repo_id`: `window`, `source_path`,
`report_status` (`reported`, `validated-zero` ou `not-applicable`), `eligible_lines`,
`covered_lines`, `missed_lines`, `line_coverage`, as três colunas de ramos (`eligible_branches`,
`covered_branches`, `missed_branches`, `branch_coverage`; vazio sem ramos), `validation_status`,
`attempt_number` e `anchor_sha`. A soma por janela confere com `coverage-batch-windows.csv`
(verificada em cada gravação).

### 6.5. `coverage-batch-deselected-tests.csv`

`repo_id`, `test_id` (classe, em Maven; identificador de nó do pytest) e `reason`.

## 7. Limitações

- **Uma execução por repositório**: suítes instáveis (como a corrida do `asyncio` no tornado) só
  aparecem se a verificação cruzada pegar a diferença.
- **Exclusão de testes**: veja a Seção 2.4.
- **Processos filhos não são medidos** pelo coverage.py nem, sem configuração, pela JaCoCo;
  arquivos testados só por subprocessos têm a cobertura subestimada.
- **A contagem de linhas para ordenar é aproximada**; as raízes de produção de cada repositório
  são escolhidas pelo layout dele e ficam em `tools/coverage-batch/profiles/<repo>/config.json`.
- **Âncoras diferentes por repositório**: cada um foi medido no topo da branch padrão no dia da
  execução.

## 8. Reprodução

```bash
# ambiente (uma vez): venv do pacote e Docker com o buildx
python3 -m venv ../temporal-analysis-venv
../temporal-analysis-venv/bin/pip install -e tools/temporal-analysis

# ordem (já gerada em data/results/coverage/coverage-batch-order.csv)
python3 tools/coverage-batch/measure-order.py

# um repositório (configuração em tools/coverage-batch/profiles/<slug>/config.json)
cd tools/coverage-batch
../../../temporal-analysis-venv/bin/python run-flow.py <slug>
python3 save-results.py <slug> --cleanup
python3 update-docs.py
```

O perfil de cada repositório (`Dockerfile`, roteiro, perfil da ferramenta, lista de exclusões e
configuração) fica em [`tools/coverage-batch/profiles/`](../../tools/coverage-batch/profiles/),
gerado a partir dos modelos em
[`tools/coverage-batch/templates/`](../../tools/coverage-batch/templates/).
