# Plano de Implementação do Piloto de Análise Temporal

## 1. Objetivo

Este plano implementa o piloto definido em
[`temporal-analysis-pilot.md`](temporal-analysis-pilot.md).

A implementação deve comprovar o caminho completo:

```text
família de repositório candidata
    -> manifesto preliminar
    -> ambiente qualificado
    -> manifesto bloqueado
    -> histórico minerado
    -> escopos temporais
    -> mapeamentos controlados do código-fonte para entidades nativas
    -> 30 condições específicas de janela
    -> uma execução aceita por condição
    -> normalização específica da ferramenta
    -> verificações cruzadas derivadas de full
    -> conjuntos de dados CSV finais
    -> validação de integridade
    -> avaliação das margens provisórias e da carga de trabalho
    -> resumo do piloto
```

A implementação do piloto é intencionalmente limitada a duas famílias de repositórios
e quatro unidades experimentais derivadas. Ela não exige repetições
estatísticas, workers distribuídos, análise longitudinal nem previsão da janela
ideal.

---

## 2. Fatias verticais selecionadas

| Fatia | Papel da unidade | Caminho da ferramenta | Saída primária |
|---|---|---|---|
| Cobertura Java | Snapshot geral do repositório Java selecionado | JaCoCo | `coverage-results.csv` |
| Cobertura Python | Snapshot geral do repositório Python selecionado | coverage.py | `coverage-results.csv` |
| Mutação Java | Snapshot geral do repositório Java selecionado | PIT | `mutation-results.csv`, `mutation-metrics.csv` |
| Mutação Python | Snapshot geral do repositório Python selecionado | MutPy ou uma alternativa aceita | `mutation-results.csv`, `mutation-metrics.csv` |
| SFL Java | Revisão do Defects4J do mesmo repositório Java | Jaguar mais calculadora compartilhada de métricas | `sfl-results.csv`, `sfl-metrics.csv` |
| SFL Python | Revisão do BugsInPy do mesmo repositório Python | CharmFL mais calculadora compartilhada de métricas | `sfl-results.csv`, `sfl-metrics.csv` |

Este plano congela as filas ordenadas de candidatos, e não uma família final de repositório.
As famílias, SHAs, revisões de benchmark e versões instaladas exatas selecionadas são
bloqueadas após a qualificação de compatibilidade e antes das execuções aceitas das janelas.

---

## 3. Abordagem de implementação

Duas sequências de implementação são viáveis.

### 3.1. Fatias verticais

Implementar um caminho completo de cada vez:

1. manifestos e artefatos compartilhados;
2. cobertura Java e Python;
3. experimento rápido de compatibilidade da mutação Python;
4. mutação Java e Python;
5. SFL Java e Python;
6. validação consolidada dos CSVs e resumo do piloto.

Essa sequência expõe problemas de ambiente e normalização assim que a primeira ferramenta é executada e é a sequência recomendada para o piloto.

### 3.2. Camadas compartilhadas primeiro

Implementar todos os manifestos, abstrações de adaptadores, executores, normalizadores e validadores antes de integrar repositórios reais.

Isso pode reduzir a refatoração posterior, mas atrasa o primeiro resultado de ponta a ponta e cria mais infraestrutura do que o piloto precisa.

A implementação deve permanecer compatível com qualquer uma das sequências, mas nenhuma abstração genérica deve ser criada até que pelo menos dois adaptadores reais precisem dela.

---

## 4. Arquitetura mínima

```text
CLI
 |
 +-- carregador de manifestos
 +-- controlador de execução OCI
 |     +-- resolvedor de imagens imutáveis
 |     +-- gerenciador de espaço de trabalho descartável e pacote de dependências
 |     +-- validador de políticas de montagem, rede, recursos e ambiente
 |
 +-- comandos de preflight
 +-- minerador de histórico PyDriller
 +-- construtor de escopos temporais
 +-- mapeador do código-fonte para entidades nativas
 +-- construtor da matriz de execução
 +-- adaptadores leves das ferramentas
 |     +-- JaCoCo
 |     +-- coverage.py
 |     +-- PIT
 |     +-- MutPy / Cosmic Ray / mutmut
 |     +-- Jaguar
 |     +-- CharmFL
 |
 +-- coletor de artefatos brutos
 +-- máquina de estados das tentativas e gerenciador de bloqueios das condições
 +-- normalizadores CSV
 +-- validadores de CSV e integridade
 +-- avaliador de margens provisórias
 +-- resumo do piloto
```

O estado do fluxo de trabalho é representado por manifestos imutáveis, metadados por tentativa, artefatos brutos e linhas de validação CSV. SQLite não é necessário para este piloto. A CLI orquestra condições e contêineres; ela não é um serviço de longa duração.

Validação de manifestos, mineração Git somente para leitura, construção de escopos, mapeamento,
normalização, validação e geração de resumos podem ser executadas como código controlado no host.
Instalação de dependências, build, testes, cobertura, testes de mutação,
comandos de benchmark e coleta de SFL devem ser executados pelo controlador OCI.

Todo comando deve aceitar caminhos explícitos de manifesto e artefatos. Nenhum comando pode depender de um caminho absoluto específico do desenvolvedor.

A CLI recebe em runtime a raiz do repositório e a raiz de artefatos, mas os
conjuntos de dados normalizados armazenam somente caminhos relativos. Caminhos
de código-fonte, testes e configurações pertencentes ao repositório são
resolvidos contra a raiz do repositório congelado. Caminhos de artefatos brutos,
normalizados, de validação, logs, relatórios e outros artefatos gerados são
resolvidos contra a raiz de artefatos. Serializar separadores `/` e rejeitar
caminhos absolutos, prefixos de drive, esquemas URI, barras invertidas,
segmentos vazios, segmentos `.`, segmentos `..` e qualquer destino resolvido ou
resolvido por link simbólico fora de sua raiz declarada. URLs de repositório e
strings de comando não são campos de caminho.

---

## 5. Estrutura proposta do repositório

```text
tools/
  temporal-analysis/
    pyproject.toml
    commands/
      temporal-analysis.py
    temporal_analysis/
      cli.py
      manifests.py
      artifacts.py
      state.py
      locking.py
      containers.py
      failures.py
      mining.py
      scopes.py
      mappings.py
      operators.py
      margins.py
      adapters/
        coverage/
        mutation/
        sfl/
      normalization/
      validation/
    tests/
      fixtures/
      unit/
      integration/

containers/
  temporal-analysis/
    java/
    python/
    defects4j/
    bugsinpy/
```

Somente os diretórios exigidos por uma fatia implementada devem ser criados. Espaços de trabalho gerados, relatórios brutos das ferramentas, caches e CSVs de resultados permanecem fora do controle de versão por padrão.

---

## 6. Interface de comandos

Usar um ponto de entrada com um pequeno conjunto de subcomandos:

```text
temporal-analysis pilot preflight --manifest <path> --artifacts <path>
temporal-analysis pilot mine --manifest <path> --artifacts <path>
temporal-analysis pilot build-scopes --manifest <path> --artifacts <path>
temporal-analysis pilot plan --manifest <path> --artifacts <path>
temporal-analysis pilot run --manifest <path> --artifacts <path> --condition-id <id> --attempt-kind <kind>
temporal-analysis pilot normalize --manifest <path> --artifacts <path> --attempt-id <id> [--supersedes-normalization <id>]
temporal-analysis pilot validate-attempt --manifest <path> --artifacts <path> --attempt-id <id> --normalization-id <id>
temporal-analysis pilot accept --manifest <path> --artifacts <path> --attempt-id <id> --validation-id <id>
temporal-analysis pilot validate --manifest <path> --artifacts <path>
temporal-analysis pilot summarize --manifest <path> --artifacts <path>
```

`plan` grava as 30 condições esperadas sem invocar uma ferramenta. `run` invoca
uma ferramenta uma vez para a condição planejada exata. Unidade, trilha, janela, ferramenta e
configuração são carregadas dessa condição e não podem ser sobrescritas pela
linha de comando. Ele não deve criar repetições estatísticas.

Cada janela é aplicada por seu adaptador de ferramenta antes da execução. `normalize` lê
o artefato bruto correspondente e específico da janela. Depois que as cinco execuções reais
de uma unidade e trilha forem validadas, o normalizador pode derivar visualizações restritas do
artefato `full` somente para produzir evidências de verificação cruzada.

`preflight` encaminha cada comando controlado pelo repositório pelo controlador
OCI. `run` deve recusar a execução direta no host. Ele cria um contêiner novo
para uma tentativa, aplica a política bloqueada, captura o registro da execução,
remove o contêiner após a coleta dos artefatos e para em
`tool-completed`. `normalize`, `validate-attempt`, `accept`, `validate` e
`summarize` nunca invocam comandos do repositório.

O adaptador recebe caminhos canônicos do código-fonte, nunca um atalho não validado de pacote ou
namespace. Antes de invocar uma ferramenta, ele materializa e calcula o hash do
mapeamento entre o código-fonte e as entidades nativas e da configuração exata do filtro nativo.

---

## 7. Fase 0: elaborar e bloquear entradas de execução

Criar um manifesto preliminar contendo as duas filas ordenadas por linguagem e os modelos
de unidade. A qualificação seleciona uma família por linguagem e materializa as
quatro unidades derivadas. As execuções aceitas exigem uma versão bloqueada do manifesto com
exatamente quatro unidades e nenhum campo de execução não resolvido.

O manifesto bloqueado contém `manifest_sha256`. Para calculá-lo, remover somente
esse campo do manifesto validado completo, converter o valor YAML restante,
compatível com JSON, em JSON canônico UTF-8, ordenar lexicograficamente as chaves
dos objetos, preservar a ordem dos arrays e os tipos escalares nativos do JSON,
remover whitespace insignificante e aplicar SHA-256. Rejeitar chaves duplicadas,
tags YAML personalizadas e valores incompatíveis com JSON. Comentários,
indentação e estilo de aspas do YAML não afetam o hash. Todo campo
`manifest_hash` dos CSVs armazena esse mesmo valor hexadecimal em minúsculas.

A fila faz parte do protocolo:

```yaml
candidate-queue-version: pilot-v1
candidate-queue-sha256: <computed-from-candidate-queues>
candidate-queues:
  java:
    - { rank: 1, family-id: Csv, repository: apache/commons-csv, benchmark: Defects4J }
    - { rank: 2, family-id: Jsoup, repository: jhy/jsoup, benchmark: Defects4J }
    - { rank: 3, family-id: Codec, repository: apache/commons-codec, benchmark: Defects4J }
  python:
    - { rank: 1, family-id: tornado, repository: tornadoweb/tornado, benchmark: BugsInPy }
    - { rank: 2, family-id: luigi, repository: spotify/luigi, benchmark: BugsInPy }
    - { rank: 3, family-id: scrapy, repository: scrapy/scrapy, benchmark: BugsInPy }
```

Calcular `candidate-queue-sha256` a partir da representação JSON canônica em UTF-8
de `candidate-queues`, usando chaves de objetos ordenadas e sem espaços em branco insignificantes.
Reordenar, remover ou adicionar um candidato exige uma alteração do protocolo aprovada por uma
pessoa. Resolver um candidato como `failed` ou `selected` não altera o
hash da fila.

A raiz do manifesto congela o contrato CSV global:

```yaml
csv_contract_version: 1
csv_contract_specification: docs/methodology/temporal-analysis-pilot-pt-br.md#12-conjuntos-de-dados-csv-finais
```

Essa única versão cobre todos os schemas dos conjuntos de dados finais e as
regras compartilhadas de serialização. Incrementá-la quando nome, ordem, tipo ou
significado de coluna, regra de valor nulo, regra numérica ou regra de
serialização mudar. Não criar versões independentes de schema por dataset no
piloto.

A raiz do manifesto também deve conter as regras provisórias de decisão:

```yaml
quality-margins-sha256: <computed-when-the-manifest-is-locked>
quality-margins:
  version: pilot-v1
  specification: docs/methodology/temporal-analysis-pilot.md#14-provisional-quality-margins-and-workload-benefit
  coverage:
    maximum-absolute-loss-pp: 5
    minimum-relative-retention: 0.90
  mutation:
    maximum-absolute-loss-pp: 5
    minimum-relative-retention: 0.90
    operator-family-minimum-mutants: 20
    operator-family-maximum-absolute-loss-pp: 10
    operator-family-minimum-relative-retention: 0.80
  sfl:
    require-all-ground-truth-entities: true
    preserve-top-10-when-full-is-top-10: true
    maximum-best-rank-loss: 5
    maximum-exam-increase-pp: 5
  minimum-workload-reduction: 0.20
```

Calcular `quality-margins-sha256` a partir da representação JSON canônica em UTF-8
do valor de `quality-margins`, usando chaves de objetos ordenadas lexicograficamente e
sem espaços em branco insignificantes. Os agentes devem verificar o hash e ler os valores
do manifesto; literais dos limiares não devem ser repetidos dentro de adaptadores,
normalizadores ou validadores.

A política da ferramenta Python de mutação também é congelada na raiz do manifesto:

```yaml
python-mutation-tool-policy-sha256: <computed-when-the-manifest-is-locked>
python-mutation-tool-policy:
  version: pilot-v1
  gate: binary
  candidates:
    - mutpy
    - cosmic-ray
    - mutmut
  require-all-adapter-contract-items: true
  accept-first-complete-pass: true
```

Calcular seu valor SHA-256 a partir da representação JSON canônica, usando as mesmas
regras do bloco de margens de qualidade. A ordem dos candidatos é normativa. Os agentes
não devem reordenar candidatos nem escolher uma ferramenta com base no tempo de execução, escore de mutação ou
outra evidência dependente dos resultados.

Congelar no mesmo manifesto a política exploratória de revisão de mutantes equivalentes:

```yaml
equivalent-mutant-review-policy-sha256: <computed-when-the-manifest-is-locked>
equivalent-mutant-review-policy:
  version: pilot-v1
  sampling-frame: unique-full-survivors
  base-sample-size-per-language: 30
  strata:
    - operator-family
    - earliest-containing-scope
  within-stratum-order: sha256
  independent-reviewers: 2
  reviewer-categories:
    - equivalent
    - non-equivalent
    - uncertain
  adjudicated-categories:
    - equivalent
    - non-equivalent
    - unresolved
  affects-pilot-quality-gate: false
  calculate-pilot-adjusted-score: false
```

Calcular o hash do valor JSON canônico usando as mesmas regras do manifesto. O quadro de amostragem,
limite, estratos, método de alocação e chave de seleção são fixados antes que qualquer resultado
aceito de mutação seja inspecionado.

Congelar a política do ambiente de execução na raiz do manifesto:

```yaml
execution-environment-policy-sha256: <computed-when-the-manifest-is-locked>
execution-environment-policy:
  version: pilot-v1
  orchestration-state: file-based
  repository-command-runtime: oci-container
  immutable-image-digest-required: true
  container-user: non-root
  privileged: false
  mount-runtime-socket: false
  expose-host-credentials: false
  workspace: disposable-per-attempt
  writable-mounts:
    - disposable-workspace
    - current-attempt-staging
  dependency-preparation-network: enabled-recorded
  accepted-execution-network: none
  accepted-execution-cache: isolated-copy-from-verified-bundle
  timezone: UTC
  locale: C.UTF-8
  accepted-attempt-concurrency-per-machine: 1
  tool-build-test-parallelism: 1
  random-seed-when-supported: 0
  unsupported-seed-value: not-applicable
  machine-fingerprint-fields:
    - operating-system
    - kernel
    - cpu-model
    - logical-processor-count
    - total-memory-bytes
  fresh-container-per-attempt: true
  resource-limits-required: true
  condition-lock-stale-after-seconds: 300
  automatic-stale-lock-recovery: same-host-dead-owner-only
```

Calcular o hash do valor JSON canônico usando as mesmas regras do manifesto. Os digests das imagens,
hashes dos pacotes de dependências e limites numéricos de CPU, memória, processos e
timeout por ambiente são resolvidos durante a qualificação e são obrigatórios no manifesto
bloqueado. Tags sem digests são apenas descritivas e não podem identificar um
ambiente de execução aceito.

A impressão digital da máquina é evidência descritiva, não um critério de
elegibilidade do hardware. Registrar seu JSON canônico e SHA-256 em
`container-execution.json`. Executar somente uma tentativa aceita por vez em uma
máquina. Todo adaptador deve solicitar paralelismo `1` aos comandos da
ferramenta, build e testes. Usar seed `0` quando a ferramenta ou o executor de
testes oferecer uma opção de seed suportada; caso contrário, registrar
`not-applicable` em JSON e um valor vazio nos campos CSV regidos pela regra
global de nulos.

A única duração descritiva da execução é o intervalo de relógio desde
imediatamente antes de o adaptador invocar o comando declarado do repositório
dentro do contêiner preparado até o encerramento desse processo nativo. Ela
inclui builds e testes iniciados pelo comando e exclui preparação de
dependências, criação do contêiner, coleta de artefatos, normalização, validação
e geração de resumo. O timeout declarado cobre o mesmo intervalo.

Campos mínimos da unidade:

```yaml
id: general-java-pilot
repository-family-id: java-pilot-repository
role: general
sibling-unit-id: benchmark-java-defect
kind: general
language: java
repository-url: <candidate-repository-url>
anchor-sha: <resolve-at-start-of-preflight>
committer-date-utc: <resolve-at-start-of-preflight>
runtime-version: <freeze-after-preflight>
build-command: <freeze-after-preflight>
test-command: <freeze-after-preflight>
container:
  environment-family: <freeze-after-preflight>
  image-digest: <freeze-after-preflight>
  dependency-bundle-sha256: <freeze-after-preflight>
  cpu-limit: <freeze-after-preflight>
  memory-limit: <freeze-after-preflight>
  process-limit: <freeze-after-preflight>
  timeout-seconds: <freeze-after-preflight>
source-paths: []
test-paths: []
tracks:
  - coverage
  - mutation
```

As unidades de benchmark usam o mesmo `repository-family-id`, apontam de volta para a unidade geral
irmã e substituem `anchor-sha` pelo ID do benchmark mais as revisões defeituosa e
corrigida.

Rejeitar manifestos com:

- posição de candidato ausente, duplicada ou não contígua;
- uma fila de candidatos diferente da versão declarada da fila;
- identificador de repositório ou benchmark ausente;
- uma data sem fuso horário;
- `author_date`;
- IDs de unidade duplicados;
- uma família de repositório sem exatamente uma unidade geral e uma de defeito de benchmark;
- unidades irmãs com linguagens ou identidades de repositório diferentes;
- combinações não suportadas de linguagem e adaptador;
- campos de código-fonte, teste, build ou ferramenta ausentes e exigidos por uma trilha habilitada;
- versão de margens provisórias ausente, desconhecida ou sem hash;
- valores das margens provisórias diferentes do bloco `pilot-v1` declarado;
- política da ferramenta Python de mutação ausente, sem hash, reordenada ou modificada;
- política de revisão de mutantes equivalentes ausente, sem hash ou modificada;
- política do ambiente de execução ausente, sem hash ou modificada;
- imagem de contêiner identificada somente por tag, hash ausente do pacote de dependências
  ou limite de recursos não resolvido em um manifesto bloqueado.

### Critérios de conclusão

- ambas as filas de candidatos e os modelos de unidade são analisados com sucesso;
- o manifesto tem um hash de conteúdo;
- cada campo preliminar não resolvido está explícito;
- a qualificação pode ser executada a partir do manifesto preliminar;
- o bloco de margens provisórias tem a versão `pilot-v1` e um hash de conteúdo
  verificado;
- a política da ferramenta Python de mutação tem a versão `pilot-v1`, a ordem declarada
  e um hash de conteúdo verificado;
- a política de revisão de mutantes equivalentes tem a versão `pilot-v1` e um hash de
  conteúdo verificado;
- a política do ambiente de execução tem a versão `pilot-v1` e um hash de
  conteúdo verificado;
- nenhuma execução aceita de janela pode começar antes que exista um manifesto bloqueado com exatamente
  quatro unidades selecionadas e nenhum campo obrigatório não resolvido.

---
## 8. Fase 1: contrato de artefatos e tentativas

Cada condição tem um diretório e zero ou mais diretórios de tentativas:

```text
<artifacts>/<manifest-hash>/<unit-id>/<track>/<window>/
  condition.json
  accepted.json
  attempts/
    <attempt-id>/
      attempt.json
      current-state.json
      transitions/
      container-execution.json
      stdout.log
      stderr.log
      checksums.sha256
      raw/
      normalized/<normalization-id>/
      validation/<validation-id>/
```

`accepted.json` não existe até a aceitação. Ele é um ponteiro imutável para o
`attempt_id` aceito, o hash da validação e o timestamp da aceitação. Criá-lo
com uma operação atômica exclusiva; nunca selecionar uma tentativa por data de modificação,
ordem do diretório ou aparente qualidade da métrica.

`attempt.json` é imutável após a criação e contém `condition_id`,
`attempt_id`, tipo e motivo da tentativa, hashes do manifesto e da configuração, comando,
janela, hash do mapeamento controlado, hash do filtro nativo e o hash do
inventário de cobertura quando aplicável. Ele também congela um array
`artifacts` antes da execução. Cada entrada possui exatamente `role`, `path`
relativo à raiz de artefatos, `producer_stage`, `media_type` e o booleano
`required`. Os caminhos são únicos e os papéis aplicáveis são escolhidos no
contrato do adaptador, incluindo evidência do contêiner, saída e erro padrão,
relatórios ou sessões nativas, resultados de testes, cobertura, mutação,
espectros, patches de benchmark e configuração executada. Um papel não
aplicável pode ser omitido, mas nenhum estágio posterior pode consumir um
artefato não declarado.

Os códigos de saída da ferramenta nativa e dos estágios da CLI são campos
distintos. Em `tool-completed`, `checksums.sha256` torna-se o manifesto imutável
de checksums para todo artefato declarado que estiver presente. Ele usa SHA-256
em minúsculas, dois espaços ASCII e o caminho relativo à raiz de artefatos, com
entradas ordenadas por caminho; ele não inclui a si próprio. Cada artefato
obrigatório deve existir exatamente uma vez e possuir exatamente um checksum
correspondente. Um artefato opcional ausente não possui checksum. Artefato
obrigatório ausente, caminho duplicado, entrada extra de checksum, checksum
ausente para um artefato presente ou hash divergente bloqueia a transição.
Arquivos não declarados podem ser preservados para diagnóstico, mas não podem
sustentar normalização, validação ou aceitação. Não é criado um
`artifacts.csv` nem um `artifacts.json` separado.

`container-execution.json`, logs, relatórios brutos, arquivos normalizados e
arquivos de validação permanecem sob a mesma tentativa. Uma revisão de
normalização registra os papéis, caminhos e hashes exatos dos artefatos
declarados que consumiu e `source_artifact_set_sha256`, calculado a partir do
array JSON canônico dessas entradas ordenadas por caminho, com chaves dos
objetos ordenadas e sem whitespace insignificante. As saídas criadas após
`tool-completed` mantêm seus próprios hashes nos metadados imutáveis de
normalização, validação ou transição; elas nunca são adicionadas retroativamente
ao `attempt.json` nem ao `checksums.sha256` da raiz.

Os identificadores usam namespaces distintos. `condition_id` é `cnd-` acrescido do SHA-256
completo do JSON canônico que contém o hash do manifesto, unidade, trilha, janela,
ferramenta e hash da configuração. IDs de tentativa, normalização e validação usam
`att-`, `norm-` e `val-` acrescidos de UUIDv4, respectivamente. Um ID nunca é reutilizado,
mesmo quando seu estágio falha.

Progressão de estados bem-sucedida permitida:

```text
started -> tool-completed -> normalized -> validated -> accepted
```

Os estados terminais de falha permitidos são:

```text
failed-environment
failed-infrastructure
failed-tool
invalid-result
blocked
```

As pré-condições de transição são:

| Transição | Evidência exigida |
|---|---|
| `started -> tool-completed` | O contêiner e o comando nativo terminaram conforme esperado; o inventário declarado e o conjunto exato de checksums reconciliam, todos os artefatos obrigatórios existem e o hash de cada artefato presente corresponde |
| `tool-completed -> normalized` | A revisão explícita de normalização foi concluída somente a partir de artefatos brutos declarados e verificados por checksum e registrou seu conjunto-fonte canônico exato |
| `normalized -> validated` | A revisão exata de normalização passou por todos os validadores obrigatórios no nível da tentativa |
| `validated -> accepted` | O hash da validação ainda corresponde, o bloqueio da condição está mantido e não existe ponteiro aceito |

Uma falha de ferramenta, ambiente ou infraestrutura entra em seu estado terminal
correspondente. `invalid-result` é usado somente quando a evidência bruta preservada é
semanticamente inválida e não pode ser corrigida pela normalização. Um defeito na implementação
do normalizador ou no esquema preserva uma revisão de validação que falhou sem
encerrar a tentativa bruta, permitindo a substituição explícita da normalização antes da
aceitação.

Cada transição bem-sucedida grava um registro JSON imutável e numerado sequencialmente
em `transitions/` e, em seguida, substitui atomicamente `current-state.json`.
Uma falha de estágio preserva seus logs e a saída temporária, mas deixa a tentativa
em seu último estado confirmado com sucesso, a menos que alcance um estado terminal de
falha declarado. As saídas do estágio são gravadas em um diretório temporário irmão e
renomeadas atomicamente somente depois que seus hashes estiverem completos.

Os tipos de tentativa são `primary`, `technical-retry` e `diagnostic`. `primary` é
a primeira execução de uma condição. `technical-retry` exige uma falha técnica terminal
anterior e é limitada a uma por condição. `diagnostic` exige uma instrução
humana atual explícita e um motivo em `attempt.json`; nenhum artefato ou metadado
de aprovação é armazenado. Cada repetição recebe um novo ID de tentativa e nunca
sobrescreve a tentativa anterior. Uma segunda falha técnica bloqueia a condição.

Quando o comando declarado do repositório exceder seu timeout de relógio,
encerrá-lo, preservar a evidência disponível e entrar em `failed-tool`. Se o
controlador não conseguir aplicar ou registrar o timeout, entrar em
`failed-infrastructure`. Cada caso permite no máximo uma `technical-retry` com o
mesmo manifesto bloqueado, configuração, comando, limites, seed e paralelismo.
A repetição recebe um novo ID de tentativa.

`run` adquire um bloqueio exclusivo da condição antes de criar uma tentativa e
recusa iniciar quando existe outra tentativa não terminal. Ele libera o bloqueio
após confirmar `tool-completed` ou uma falha terminal. `accept` readquire o
mesmo bloqueio, exige `validated`, verifica que não existe `accepted.json` e
cria o ponteiro atomicamente. A primeira tentativa primária validada ou de repetição técnica
pode ser aceita sem uma decisão humana separada. É proibido substituir um
ponteiro aceito existente; uma decisão humana por escrito deve criar um
novo manifesto ou fluxo declarado de alteração, em vez de sobrescrevê-lo.

Os agentes usam esta única matriz de parada. Ela define as pausas sem criar
metadados separados de aprovação nem histórico de decisões passadas.

| Evento | Ação automática | Parar para decisão humana? |
|---|---|---|
| Um estágio de candidato falha após sua única correção de ambiente permitida | Preservar a evidência e continuar com o próximo candidato ou defeito declarado | Não |
| A fila de candidatos se esgota ou uma trilha obrigatória se torna `blocked` ou `invalid` | Interromper o trabalho aceito no escopo afetado e emitir `no-go` | Sim, somente para alterar ou encerrar o protocolo |
| Um bloqueio obsoleto no mesmo host possui proprietário comprovadamente encerrado | Recuperá-lo segundo a regra declarada de bloqueio | Não |
| O proprietário do bloqueio está em outro host ou não pode ser verificado | Preservar o bloqueio e retornar o código de saída `7` | Sim |
| Uma tentativa primária ou repetição técnica é validada e não existe ponteiro aceito | Aceitar pelo fluxo atômico normal | Não |
| Um resultado aceito seria substituído ou uma tentativa diagnóstica diverge | Preservar todas as tentativas e bloquear a condição | Sim |
| A ordem de candidatos ou ferramentas, o escopo, os testes, uma margem ou uma regra obrigatória mudaria | Manter o manifesto ativo inalterado | Sim, por meio de novo manifesto ou alteração |
| O status final da execução e das seis trilhas está disponível | Gerar a proposta determinística de prontidão | Sim, para a decisão final de `go` ou `no-go` |

O registro do bloqueio contém ID da condição, operação, ID do processo, hostname,
momento da aquisição e heartbeat. A recuperação automática é permitida somente após 300
segundos sem heartbeat, quando o proprietário está no mesmo host e seu processo
não existe mais. Um bloqueio de outro host ou que não possa ser verificado exige uma decisão humana
e o código de saída `7`. A raiz dos artefatos deve estar em um sistema de arquivos que passe em uma
sondagem de preflight para criação exclusiva e renomeação atômica; caso contrário, a execução fica
bloqueada.

`normalize` exige um `attempt_id` explícito e cria um
`normalization_id` imutável. `validate-attempt` exige os IDs da tentativa e da
normalização exata e cria um `validation_id` imutável. Repetir um
estágio bem-sucedido com hashes idênticos de entrada e implementação é uma operação sem efeito. Se
a validação expuser um defeito corrigível do normalizador antes da aceitação, uma nova
revisão de normalização deve nomear explicitamente a normalização substituída; a
saída antiga e a validação que falhou permanecem preservadas. Nenhuma revisão de processamento é
permitida após a aceitação. `accept` vincula os IDs da tentativa, normalização e
validação em `accepted.json`. O `validate` consolidado não substitui
`validate-attempt`, e `summarize` lê somente ponteiros aceitos válidos.

Os códigos de saída estáveis da CLI são:

| Código | Significado |
|---:|---|
| `0` | O estágio solicitado foi concluído ou um estágio idêntico já concluído foi uma operação idempotente sem efeito |
| `2` | Uso da CLI, manifesto, identificador ou caminho de artefato inválido |
| `3` | Conflito de pré-condição de estado, bloqueio, duplicidade ou hash |
| `4` | Falha de ambiente ou infraestrutura |
| `5` | Falha da ferramenta do repositório ou do comando de teste |
| `6` | Resultado bruto, normalizado, de mapeamento, esquema ou validação inválido |
| `7` | Condição bloqueada ou decisão humana exigida |

Normalizar todas as tentativas em `pilot-runs.csv`, com uma linha por tentativa:

```text
condition_id
attempt_id
attempt_kind
manifest_hash
configuration_hash
current_status
created_at_utc
machine_fingerprint_sha256
parallelism
random_seed
tool_started_at_utc
tool_completed_at_utc
execution_duration_seconds
native_exit_code
last_cli_exit_code
normalization_id
validation_id
is_accepted
accepted_at_utc
attempt_artifact_path
attempt_artifact_sha256
```

A linha é derivada de registros imutáveis da tentativa e das transições. IDs de
processamento vazios significam que o estágio não foi concluído; eles não são inferidos
a partir dos timestamps dos diretórios. `parallelism` é `1`. `random_seed` é `0`
quando a ferramenta suporta uma seed e vazio nos demais casos.
`execution_duration_seconds` é a duração exata do relógio monotônico para a
fronteira declarada do comando e deve reconciliar com os timestamps registrados
de início e conclusão dentro da resolução do relógio.

### Critérios de conclusão

- os artefatos e as transições imutáveis sobrevivem a sucesso, falha e interrupção;
- cada tentativa controlada pelo repositório tem um registro de container-execution
  em conformidade e nenhuma montagem, acesso à rede ou exposição de credencial do host não declarados;
- as transições de estado rejeitam saltos, reversões e alterações após a aceitação;
- a criação ou aceitação simultânea para uma condição é impedida por um
  bloqueio exclusivo e operações atômicas do sistema de arquivos;
- uma condição aceita duplicada é rejeitada;
- cada linha de resultado final referencia seu `condition_id` e `attempt_id` aceito;
- estágios interrompidos são retomados a partir do último estado confirmado, sem executar novamente uma
  execução já concluída da ferramenta;
- cada janela temporal real tem sua própria condição planejada, em vez de ser
  tratada como uma repetição.

### 8.1. Contrato do plano de execução

`plan` grava `execution-plan.csv` com exatamente 30 linhas:

```text
condition_id
manifest_hash
repository_family_id
unit_id
unit_role
language
track
tool
window
tool_scope_mapping_sha256
filter_config_sha256
coverage_inventory_sha256
configuration_hash
status
```

`configuration_hash` abrange o manifesto bloqueado, a configuração do adaptador,
o hash do mapeamento controlado, o hash do filtro nativo e, para condições de
cobertura, o hash do inventário de cobertura. `coverage_inventory_sha256` fica
vazio para condições que não sejam de cobertura. `run` deve rejeitar uma
condição quando qualquer hash aplicável fornecido diferir do valor planejado.

O identificador da condição é determinístico para o manifesto bloqueado. O plano
deve rejeitar um par papel/trilha inválido, condição duplicada, janela ausente ou
qualquer dimensão de `repetition`. Tentativas de diagnóstico e de repetição técnica referenciam
o mesmo ID de condição e diferem apenas pelo ID e tipo da tentativa.

O status da condição é distinto do estado da tentativa e é limitado a `planned`,
`active`, `accepted` ou `blocked`. Ele é derivado dos bloqueios, tentativas terminais
e `accepted.json`; não deve ser atualizado a partir do horário de modificação do diretório.

---

## 9. Fase 2: preflight do ambiente

Implementar scripts leves de preflight para as famílias de repositórios candidatas:

- Maven ou Gradle mais o framework de testes Java na unidade geral candidata;
- Python mais pytest na unidade geral candidata;
- o defeito candidato do Defects4J do mesmo repositório Java;
- o defeito candidato do BugsInPy do mesmo repositório Python;
- geração de relatórios do JaCoCo e coverage.py;
- descoberta de alvos do PIT;
- alvo de compatibilidade do MutPy;
- compatibilidade das entradas do Jaguar e CharmFL.

Antes de iniciar um comando do repositório, o controlador OCI deve verificar o runtime,
digest da imagem, usuário sem acesso root, lista permitida de montagens, modo de rede, limites de recursos e
ausência de credenciais do host e montagens de socket do runtime. Uma violação da política é uma
falha de ambiente, e não um resultado do repositório.

Processar as filas na ordem das posições e executar estes estágios:

| Estágio | Evidência exigida | Consequência da falha final |
|---|---|---|
| `screening-recheck` | Idade, atividade, linguagem, evidência de testes, participação no benchmark e arquivos de build atuais | Rejeitar a família |
| `snapshot-lock` | Branch padrão, SHA completo do topo e `committer_date` em UTC | Rejeitar a família |
| `oci-environment` | Versão do runtime, digest imutável da imagem, identidade sem acesso root, montagens permitidas, modos de rede e limites de recursos aplicados | Bloquear o ambiente afetado |
| `dependency-preparation` | Comandos de resolução registrados, versões completas das dependências e pacote endereçado por conteúdo | Rejeitar a família se as dependências não puderem ser congeladas |
| `general-baseline` | Materialização offline das dependências a partir do pacote verificado, build, testes originais e cobertura legível por máquina | Rejeitar a família |
| `mutation-contract` | Alvo limitado, oportunidades de operadores, invocação da ferramenta e resultado nativo analisável | Rejeitar a família |
| `defect-enumeration` | Defeitos ativos ordenados e metadados de patch/acionamento do benchmark fixado | Rejeitar a família se nenhum for elegível |
| `benchmark-reproduction` | Falha do teste acionador na versão defeituosa, testes exigidos que passam e comportamento corrigido | Tentar o próximo defeito ordenado |
| `sfl-contract` | Espectro analisável, mapeamento do ground truth e capacidade de filtragem temporal | Tentar o próximo defeito ordenado |
| `family-lock` | Unidades geral e de benchmark aprovadas sob uma identidade de repositório | Selecionar a família |

Somente `benchmark-reproduction` e `sfl-contract` avançam para o próximo defeito.
Uma falha em um estágio anterior no nível da família rejeita a família. Para um estágio que falhou,
permitir no máximo uma tentativa de correção somente quando ela alterar a configuração do ambiente
sem alterar o comportamento do código-fonte nem a suíte de testes original.
Após uma falha final da família, continuar com a próxima posição. Se todas as posições falharem,
emitir um resultado de seleção bloqueada e interromper as execuções aceitas dessa linguagem.

Para uma unidade geral, o preflight executa o baseline completo por meio do
adaptador de cobertura e preserva o relatório como evidência de qualificação. Para uma
unidade de defeito de benchmark, o preflight executa o teste acionador e os testes exigidos que devem passar
por meio do adaptador de SFL correspondente e preserva seu espectro como
evidência de qualificação. Esses artefatos não contam como resultados aceitos das janelas.

A preparação das dependências é executada em um contêiner descartável com acesso à rede
registrado e produz um pacote verificado. Cada comando posterior de preflight e cada
execução aceita começa com a rede desabilitada e uma cópia gravável isolada
inicializada a partir desse pacote. Uma dependência ausente deve causar falha, em vez de disparar
um download não declarado. Nenhum espaço de trabalho ou cache gravável é reutilizado entre
tentativas aceitas.

Capturar:

- linguagem, posição do candidato, ID da família e hash da fila;
- estágio de preflight e número da tentativa;
- status do estágio (`pending`, `passed`, `failed`, `not-reached` ou `blocked`);
- código normalizado da falha e decisão final da família;
- caminhos de código-fonte e testes;
- comandos de build e teste;
- versão do runtime OCI, digest da imagem, usuário efetivo, modo de rede, montagens,
  limites de recursos, hash do pacote de dependências e status da limpeza;
- versões do runtime e das dependências;
- versões das ferramentas;
- status esperado do baseline;
- evidências do teste acionador e do patch do benchmark;
- relatório de cobertura ou espectro do benchmark usados na qualificação;
- categoria e logs da falha.

Normalizar essas evidências em `repository-qualification.csv` com estas colunas:

```text
qualification_id
queue_version
queue_sha256
language
candidate_rank
repository_family_id
repository_url
benchmark
benchmark_project_id
benchmark_bug_id
stage
attempt
status
failure_code
message
evidence_path
evidence_sha256
oci_runtime
image_digest
dependency_bundle_sha256
container_execution_path
container_execution_sha256
checked_at_utc
```

As linhas são ordenadas por linguagem, posição do candidato, ordem do estágio, ID do bug de benchmark e
tentativa. Campos ainda não aplicáveis, como `benchmark_bug_id` durante
`screening-recheck`, permanecem vazios. Depois que uma família for selecionada, emitir uma linha
`stage=queue-disposition`, `attempt=0`, `status=not-reached` para cada
candidato de posição posterior; não criar linhas artificiais de estágio/tentativa para trabalhos
que não foram executados.

### Critérios de conclusão

- ambas as unidades gerais passam em seus testes originais;
- ambas as unidades de defeito de benchmark reproduzem o comportamento declarado do acionamento;
- cada ferramenta consegue analisar sua entrada exigida ou produzir uma incompatibilidade classificada;
- a família selecionada é a primeira família na ordem que passou por todos os estágios exigidos
  da família;
- cada estágio e correção tentados têm evidências imutáveis e uma linha
  de qualificação;
- os candidatos de posições posteriores ficam como `not-reached` depois que uma família é selecionada;
- ambas as unidades de cada família de repositório satisfazem o contrato de qualificação;
- famílias de repositórios incompatíveis são substituídas como um par completo da linguagem;
- cada comando de preflight controlado pelo repositório foi executado sob a política OCI congelada
  e seu registro de execução do contêiner é validado;
- cada unidade selecionada tem um pacote de dependências verificado e digest imutável
  da imagem;
- identidades, SHAs, revisões e versões exatos são congelados em um manifesto
  bloqueado antes das execuções aceitas.

---

## 10. Fase 3: mineração histórica

Implementar um serviço PyDriller que grave um CSV determinístico do histórico relevante.

Colunas mínimas:

```text
unit_id
commit_sha
first_parent_sha
parent_shas
parent_count
first_parent_distance
committer_date_utc
is_merge
change_type
old_path
new_path
file_category
rename_similarity
lines_added
lines_deleted
```

Adicionar campos de linhas e métodos modificados somente quando forem confiáveis para o repositório selecionado.

`parent_shas` é um array JSON canônico compacto na ordem dos pais armazenada
pelo Git. Para um commit raiz, usar `first_parent_sha` vazio,
`parent_shas=[]`, `parent_count=0` e `first_parent_distance` igual à sua
distância até a âncora. Definir `is_merge=true` exatamente quando
`parent_count > 1`.

Comportamentos exigidos:

- começar na âncora congelada e seguir somente o primeiro pai até a raiz;
- comparar commits comuns com seu primeiro e único pai;
- comparar merge commits apenas com seu primeiro pai;
- comparar o commit raiz com a árvore Git vazia;
- preservar todos os SHAs dos pais, embora apenas o primeiro pai controle o
  percurso e a geração dos diffs;
- atribuir `first_parent_distance=0` à âncora e incrementá-la em um para cada
  aresta first-parent percorrida;
- rejeitar um histórico shallow ou um objeto first-parent ausente, em vez de
  aceitar uma cadeia incompleta;
- percorrer toda a cadeia first-parent necessária antes de aplicar filtros
  temporais, sem interromper em uma `committer_date` não monotônica;
- normalizar caminhos;
- detectar renomeações com limiar de similaridade fixo em 50% e preservar toda
  a proveniência dos caminhos anteriores até o caminho da âncora;
- tratar um arquivo copiado como uma nova linhagem no commit da cópia, sem
  herdar o histórico temporal anterior do arquivo de origem;
- excluir arquivos removidos do escopo âncora;
- rejeitar `author_date`;
- ordenar de forma determinística.

A implementação pode usar o PyDriller para extrair commits e modificações e os
comandos de baixo nível do Git para enumerar o first-parent ou verificar diffs.
Independentemente da API interna, o histórico emitido deve corresponder à
semântica Git definida acima. A integração por fast-forward não possui timestamp
de integração registrado separadamente e, portanto, preserva os commits
individuais e seus próprios valores de `committer_date`.

### Critérios de conclusão

- a mesma entrada congelada produz um CSV normalizado idêntico byte a byte;
- a sequência de commits emitida corresponde exatamente à sequência
  first-parent do Git a partir da âncora congelada;
- a cadeia alcança a raiz sem um limite shallow ou pai ausente;
- os diffs de commits comuns, merges e raiz correspondem às árvores de
  comparação declaradas;
- a lista canônica de pais e `first_parent_sha` correspondem ao objeto de commit
  do Git;
- cada caminho selecionado é rastreável até pelo menos um commit;
- os fixtures de data não monotônica, renomeação, cópia, merge, raiz e
  fast-forward são aprovados;
- `author_date` está ausente.

---

## 11. Fase 4: escopos temporais e alvo de mutação

Gerar os escopos `full`, de 3, 6, 9 e 12 meses para as quatro unidades.

Gravar `temporal-scopes.csv` com:

```text
unit_id
window_months
source_path
anchor_sha
cutoff_utc
evidence_commit_sha
evidence_committer_date_utc
evidence_first_parent_distance
source_loc
```

Usar um token explícito, como `full`, para o escopo completo, em vez de sobrecarregar um valor numérico de meses.

Para cada janela restrita, subtrair meses do calendário da `committer_date` da
âncora em UTC e ajustar um dia inválido para o último dia válido do mês de
destino, preservando o horário UTC. Aplicar o predicado inclusivo
`cutoff_utc <= committer_date_utc <= anchor_committer_date_utc` de forma
independente a cada modificação na linhagem first-parent minerada. Não usar a
ordem de percurso como se fosse uma ordem de timestamps.

Quando várias modificações tornam um caminho-fonte da âncora elegível, escolher
sua linha de evidência pela maior `committer_date_utc`, depois pela menor
`first_parent_distance` e, por fim, pelo menor SHA completo do commit em ordem
lexicográfica. A proveniência de renomeações participa da mesma linhagem; uma
cópia não possui histórico anterior ao seu próprio commit de cópia.

Para `full`, deixar `cutoff_utc` vazio, incluir todos os arquivos de produção
elegíveis da âncora e aplicar a mesma ordenação de evidência sobre toda a
linhagem first-parent.

Validar o aninhamento dos escopos antes da execução da ferramenta. A qualificação também deve confirmar
que os escopos restritos não são vazios e exercitam materialmente o filtro temporal,
em vez de produzir cinco condições indistinguíveis.

### 11.1. Mapeamento controlado do código-fonte para entidades nativas

Para cada unidade, trilha, ferramenta e janela, primeiro fazer a interseção do escopo temporal canônico
com o domínio congelado da trilha. Gravar `tool-scope-mappings.csv` com:

```text
mapping_id
unit_id
track
tool
tool_version
window
source_path
track_scope_status
native_entity_type
native_entity
mapping_relationship
mapping_status
mapping_reason
provenance
filter_config_path
filter_config_sha256
```

Usar `mapping_relationship=direct` quando a entidade nativa for o caminho selecionado
ou sua representação canônica de módulo/classe. Usar `derived` somente para entidades
como classes internas, anônimas ou sintéticas cuja proveniência identifica o
arquivo-fonte selecionado. `track_scope_status` é `applicable` ou
`not-applicable`; uma linha não aplicável não tem entidade nativa inventada e deve
informar o motivo do domínio congelado da trilha. `mapping_status` é `mapped`,
`not-applicable` ou `failed`, e `mapping_reason` é obrigatório para todo valor
diferente de `mapped`. Os caminhos de código-fonte e configuração são normalizados e
relativos à raiz do repositório ou dos artefatos, em vez de caminhos absolutos específicos do
desenvolvedor.

Construir `mapping_id` como o digest SHA-256 hexadecimal em letras minúsculas da
tupla em UTF-8 delimitada por caracteres nulos:

```text
unit_id, track, tool, tool_version, window, source_path,
native_entity_type, native_entity
```

O mapeador deve:

- produzir identificadores e uma ordem de linhas determinísticos;
- produzir pelo menos uma entidade nativa mapeada para cada arquivo-fonte aplicável;
- rejeitar uma entidade nativa que seja resolvida para um arquivo de produção não selecionado;
- rejeitar proveniência ambígua;
- materializar a configuração exata de inclusão, instrumentação ou alvo;
- calcular o hash dessa configuração antes de `run`;
- fazer o adaptador invocar a configuração com hash sem regenerá-la;
- inventariar as entidades do relatório nativo após a execução e compará-las com o
  mapeamento esperado.

Para cada unidade, trilha, ferramenta e janela, calcular
`tool_scope_mapping_sha256` a partir do array JSON canônico em UTF-8 das linhas de mapeamento,
usando a ordem declarada de linhas, chaves de objetos ordenadas e sem espaços em branco
insignificantes. Calcular `filter_config_sha256` a partir dos bytes exatos passados para a
ferramenta. Armazenar ambos os hashes em `execution-plan.csv` e `attempt.json`.

Os mapeamentos do JaCoCo e PIT normalmente têm como alvo classes compiladas; coverage.py normalmente
usa caminhos ou módulos; a ferramenta Python de mutação aceita usa seu alvo explícito
de módulo ou caminho; Jaguar e CharmFL usam suas entidades de instrumentação
suportadas. Esses exemplos não autorizam expansão para todo o pacote. Se uma ferramenta puder
incluir somente um arquivo de produção não selecionado, marcar o mapeamento como `failed` e a
condição como inválida.

### 11.2. Alvo limitado de mutação

A mutação do repositório completo pode dominar o piloto sem acrescentar evidências de integração. Duas estratégias de alvo são suportadas:

- **escopo completo de código-fonte elegível:** cobertura de ponta a ponta mais forte, com custo de execução maior;
- **fatia limitada de produção:** um pequeno conjunto de pacotes ou módulos coberto por testes e que contém oportunidades para cada família de operadores selecionada.

A fatia limitada de produção é recomendada para o piloto. Ela deve ser selecionada e congelada antes da execução da mutação, usando estas regras:

- somente código de produção;
- coberto pelos testes qualificados;
- nenhuma modificação no código-fonte;
- uma interseção não vazia do alvo em cada janela temporal restrita;
- pelo menos duas associações distintas do alvo específicas das janelas;
- todas as famílias de operadores selecionadas representadas quando a linguagem permitir;
- todos os mutantes elegíveis dos operadores selecionados são executados dentro da fatia.

Gravar `mutation-targets.csv` com este schema ordenado exato:

```text
manifest_hash
unit_id
language
source_path
operator_family
operator_native
eligible_location_count
selection_rationale
```

A chave é `(manifest_hash, unit_id, source_path, operator_native)`. Todos os
campos são obrigatórios. `source_path` é relativo à raiz do repositório,
`eligible_location_count` é um inteiro positivo em base 10 e
`selection_rationale` não é vazio. Ordenar as linhas por unidade, caminho do
código-fonte, família de operadores e operador nativo. O limite se aplica aos
alvos de código-fonte, e não a uma quantidade solicitada ou percentual aleatório
de mutantes.

### Critérios de conclusão

- todos os cinco escopos existem;
- o aninhamento é aprovado;
- o ajuste de meses do calendário em UTC, os limites inclusivos, as datas não
  monotônicas e o desempate determinístico do commit de evidência são aprovados;
- cada linha de evidência do escopo temporal resolve para uma linha do histórico
  first-parent minerado e para a linhagem declarada do caminho da âncora;
- cada caminho canônico aplicável do código-fonte tem um mapeamento nativo válido;
- cada entidade nativa é mapeada de volta para um caminho selecionado do código-fonte âncora;
- nenhuma entidade esperada ou observada da ferramenta introduz um arquivo de produção não relacionado;
- cada filtro nativo executado corresponde ao seu hash SHA-256 anterior à execução;
- o alvo de mutação e as oportunidades de operadores estão congelados;
- arquivos-fonte não são excluídos nem reescritos para expressar um escopo.

---

## 12. Fase 5: fatias de cobertura

Depois que os mapeamentos controlados existirem e antes de `plan`, os adaptadores
de cobertura materializam cada inventário de janela no ambiente fixado. Java
analisa os arquivos de classe mapeados exatos e agrega classes internas,
anônimas e sintéticas ao seu arquivo-fonte não ambíguo no snapshot âncora.
Python analisa cada caminho-fonte mapeado exato com o parser fixado do
coverage.py sem expandir um pacote ou diretório além do escopo canônico.

### Java

Para cada janela:

1. iniciar a unidade geral Java selecionada a partir do mesmo snapshot congelado;
2. verificar o inventário exato das classes mapeadas e seu hash planejado;
3. carregar o mapeamento de classes e o filtro do JaCoCo com hash para a janela;
4. executar a suíte de testes congelada completa;
5. verificar e coletar o relatório XML específico da janela;
6. normalizar os contadores nativos para uma linha por arquivo-fonte do
   inventário.

### Python

Para cada janela:

1. iniciar a unidade geral Python selecionada a partir do mesmo snapshot congelado;
2. verificar o inventário exato dos códigos-fonte mapeados e seu hash planejado;
3. carregar o mapeamento de caminhos ou módulos e o filtro do coverage.py com hash para a janela;
4. executar a suíte de testes congelada completa;
5. verificar e coletar JSON ou XML específico da janela em um formato fixado;
6. normalizar os contadores nativos para uma linha por arquivo-fonte do
   inventário.

### 12.1. Inventário canônico de cobertura e outer join

Depois do mapeamento controlado e antes de `plan`, gravar
`coverage-inventory.csv` com uma linha por condição de cobertura e arquivo-fonte
elegível no snapshot âncora:

```text
inventory_id
manifest_hash
unit_id
language
tool
tool_version
anchor_sha
window
source_path
native_entity_count
inventory_status
inventory_reason
eligible_statements
eligible_branches
tool_scope_mapping_sha256
filter_config_sha256
coverage_inventory_sha256
inventory_source_artifact_path
inventory_source_artifact_sha256
```

`inventory_status` é `eligible` ou `not-applicable`. Usar `not-applicable`
somente quando o arquivo-fonte mapeado legitimamente não possuir instruções
executáveis e registrar o motivo. Esse arquivo permanece no inventário. Os
contadores do inventário usam o domínio exato de contadores emitido pelo
adaptador fixado e não devem ser inferidos a partir dos testes que foram
executados. `eligible` exige `eligible_statements > 0`; `not-applicable` exige
`eligible_statements = 0`.

Para cada grupo `(manifest_hash, unit_id, tool, window)`, calcular
`coverage_inventory_sha256` a partir do array JSON canônico UTF-8 de suas linhas
do inventário, excluindo `inventory_id` e a própria coluna de hash, usando ordem
determinística das linhas, chaves dos objetos ordenadas e nenhum whitespace
insignificante. Definir `inventory_id` como `covinv-` acrescido desse hash
completo. Armazenar o ID e o hash em cada linha do grupo. `plan` registra então
o hash para a condição correspondente e `attempt.json` o repete. `run` rejeita
um inventário ausente, inválido ou com hash divergente.

O normalizador primeiro agrega as entidades mapeadas do relatório nativo em uma
linha por arquivo-fonte canônico e depois realiza um full outer join com o
inventário:

- uma linha associada possui `report_status=reported`;
- uma linha `not-applicable` presente somente no inventário possui
  `report_status=not-applicable` e mantém contagens zero e percentuais vazios;
- uma linha `eligible` presente somente no inventário possui
  `report_status=validated-zero` apenas após a conclusão bem-sucedida da
  ferramenta, validação do hash do filtro, validação do mapeamento, validação
  estrutural do relatório e confirmação de que a ferramenta fixada pode omitir
  uma entidade nunca executada;
- para `validated-zero`, definir os contadores cobertos como zero e os contadores
  não cobertos como os contadores elegíveis congelados;
- uma entidade presente somente no relatório, mapeamento ambíguo, linha somente
  no inventário sem explicação ou divergência nos contadores elegíveis é inválida
  e bloqueia a aceitação da tentativa;
- todo resultado aceito contém exatamente uma linha para cada linha do
  inventário e nenhuma entidade adicional do relatório.

Gravar `coverage-results.csv` com:

```text
condition_id
attempt_id
unit_id
language
tool
tool_version
anchor_sha
window
source_path
coverage_inventory_sha256
inventory_status
report_status
eligible_statements
covered_statements
missed_statements
statement_coverage
statement_metric_status
eligible_branches
covered_branches
missed_branches
branch_coverage
branch_metric_status
mapping_status
validation_status
raw_artifact_path
raw_artifact_sha256
```

`report_status` é `reported`, `validated-zero` ou `not-applicable`.
`statement_metric_status` e `branch_metric_status` são `measured` ou
`not-applicable` em um resultado aceito. Quando um contador elegível é positivo,
calcular a cobertura como `covered / eligible` e exigir
`covered + missed = eligible`. Quando for zero, manter as contagens absolutas
zero, deixar o percentual vazio e usar `not-applicable`. Um denominador agregado
zero de instruções invalida a condição; um denominador agregado zero de branches
é `not-applicable`.

Depois que os resultados reais aceitos forem validados, derivar cada
visualização restrita do relatório `full` usando as mesmas regras de inventário
e outer join. Registrar cada comparação em `validation-results.csv`; a filtragem
pós-execução nunca substitui o resultado restrito real.

### Critérios de conclusão

- existe um inventário de cobertura completo e com hash para cada condição de
  cobertura antes da execução;
- existem cinco relatórios brutos aceitos por unidade geral;
- cada janela normalizada corresponde ao seu próprio relatório bruto;
- cada resultado de cobertura aceito possui exatamente o conjunto de linhas do
  inventário, incluindo arquivos validados com execução zero e arquivos sem
  instruções;
- cada linha `validated-zero` satisfaz todas as precondições de entidade ausente;
- entidades presentes somente no relatório, divergências de contadores e linhas
  ausentes sem explicação são rejeitadas;
- cada visualização restrita derivada de full é comparada com seu relatório restrito
  real;
- cada percentual preserva as contagens absolutas;
- cada entidade coberta esperada e observada é reconciliada com o mapeamento controlado
  do código-fonte para entidades nativas;
- a suíte de testes congelada completa é executada uma vez em cada condição real de janela;
- nenhuma condição tem mais de uma execução aceita.

---

## 13. Fase 6: experimento rápido de compatibilidade da mutação Python

Testar o MutPy na unidade geral Python candidata e no alvo congelado de compatibilidade
com as famílias de operadores selecionadas. Esse experimento rápido é apenas evidência de qualificação.
Mesmo quando ele satisfaz o contrato completo do adaptador, a ferramenta aceita deve
executar posteriormente cada uma das cinco condições reais de janela.

O contrato do adaptador exige:

- sucesso da instalação;
- análise sintática do código-fonte;
- execução do pytest;
- seleção explícita de operadores;
- seleção limitada do alvo;
- mapeamento controlado do código-fonte para entidades nativas sem arquivos de produção não relacionados;
- execução completa;
- relatório analisável por mutante;
- caminho e linha no código-fonte;
- operador nativo;
- status;
- extração determinística dos resultados.

Se o MutPy falhar em um item obrigatório:

1. preservar sua tentativa e as evidências da falha;
2. testar o Cosmic Ray no mesmo alvo e com o mesmo contrato normalizado;
3. testar o mutmut somente se o Cosmic Ray falhar ou criar uma limitação material de integração;
4. aceitar no máximo uma ferramenta Python de mutação;
5. marcar a trilha como bloqueada se nenhum candidato satisfizer o contrato.

Cosmic Ray é a primeira alternativa porque seus filtros de operadores e registros de sessão se alinham à análise orientada a operadores. mutmut é a segunda alternativa e exige validação explícita de que a identidade do operador nativo e os resultados podem ser extraídos sem inferência heurística.

O critério é binário: um candidato é aprovado somente quando cada item do contrato do adaptador é
satisfeito no alvo congelado. Não calcular nem aplicar uma taxa de compatibilidade de 80%.
A sequência é pré-aprovada, portanto nenhuma decisão humana é exigida entre
os três candidatos. Parar na primeira aprovação completa. Uma alteração do
protocolo aprovada por uma pessoa é necessária para reordenar ou pular um candidato avaliável, adicionar uma
ferramenta, enfraquecer um item obrigatório ou selecionar com base no tempo de execução ou nos resultados da mutação.

### Critérios de conclusão

- uma ferramenta Python de mutação é nomeada no manifesto congelado ou a trilha está bloqueada;
- cada tentativa de candidato tem um resultado classificado;
- os candidatos foram avaliados na ordem congelada e a avaliação parou na
  primeira aprovação completa;
- nenhum resultado de ferramentas diferentes é combinado;
- o adaptador selecionado emite os campos compartilhados por mutante.

---

## 14. Fase 7: fatias de mutação

### Java

- fazer a interseção do alvo congelado de mutação com cada escopo temporal;
- carregar a configuração correspondente e com hash das classes-alvo do PIT;
- executar o PIT uma vez para cada uma das cinco janelas;
- usar somente os mutadores nativos congelados e a suíte de testes congelada completa;
- preservar cada relatório XML e os logs específicos da janela;
- normalizar cada mutante com sua janela.

### Python

- fazer a interseção do alvo congelado de mutação com cada escopo temporal;
- carregar a configuração correspondente e com hash de módulos ou caminhos-alvo Python;
- executar a ferramenta Python de mutação aceita uma vez para cada uma das cinco janelas;
- usar somente os operadores nativos congelados;
- usar a suíte de testes congelada completa;
- preservar cada relatório, sessão e log nativo específico da janela;
- normalizar cada mutante com sua janela.

Mapear operadores nativos para famílias compartilhadas sem apagar o nome do operador nativo.

Aplicar o mapeamento congelado de status nativos para canônicos:

| Ferramenta | Resultado nativo | Status canônico |
|---|---|---|
| PIT | `KILLED`, `SURVIVED`, `NO_COVERAGE`, `TIMED_OUT`, `NON_VIABLE` | `killed`, `survived`, `uncovered`, `timeout`, `invalid`, respectivamente |
| PIT | `MEMORY_ERROR`, `RUN_ERROR` | `error` |
| MutPy | `killed`, `survived`, `timeout`, `incompetent` | `killed`, `survived`, `timeout`, `invalid`, respectivamente |
| Cosmic Ray | `normal/killed`, `normal/survived` | `killed`, `survived` |
| Cosmic Ray | `normal/incompetent` com evidência de timeout | `timeout` |
| Cosmic Ray | demais `normal/incompetent`, `no-test` | `invalid` |
| Cosmic Ray | `abnormal`, `exception`, `skipped` | `error`, `error`, `excluded`, respectivamente |
| mutmut | `killed`, `survived`, `timeout`, `suspicious`, `skipped` | `killed`, `survived`, `timeout`, `invalid`, `excluded`, respectivamente |

Para uma ferramenta Python sem resultado nativo de não cobertura, converter um
sobrevivente nativo para `uncovered` somente quando a evidência congelada de
cobertura comprovar cobertura zero pelos testes selecionados na localização do
mutante. Falhas de execução ou de relatório detectadas pelo adaptador são
mapeadas para `error`. Um candidato enumerado explicitamente, mas removido pelo
alvo ou filtro de operadores congelado, é mapeado para `excluded`; não inventar
linhas excluídas para localizações não enumeradas. Rejeitar todo valor nativo
desconhecido.

Gravar `mutation-results.csv` em formato longo com exatamente uma linha por
mutante e condição real de janela e estes campos:

```text
condition_id
attempt_id
unit_id
language
tool
tool_version
anchor_sha
window
mutant_id
mutant_fingerprint
native_mutant_key
source_path
line_number
operator_family
operator_native
native_status
canonical_status
status_source
status_detail
raw_artifact_path
raw_artifact_sha256
```

`status_source` é `native`, `coverage-derived` ou `adapter`. Preservar o token
nativo exato ou o motivo do adaptador em `status_detail`; `native_status` pode
ficar vazio somente para uma exclusão enumerada pelo adaptador ou um erro
detectado pelo adaptador.

O adaptador constrói `native_mutant_key` a partir de campos estruturais estáveis
da mutação ou de um diff canônico da mutação. Deve excluir janela, status, ID da
tentativa e números sequenciais instáveis de exibição. Calcular:

```text
mutant_fingerprint = SHA256(JSON canônico de
  [language, anchor_sha, source_path, line_number,
   operator_native, native_mutant_key])
mutant_id = "mut-" + mutant_fingerprint
```

Rejeitar identidades duplicadas dentro de uma condição e identidades
conflitantes entre janelas. Cada linha pertence a uma execução real de janela. Depois que os conjuntos de dados reais forem validados,
derivar conjuntos restritos de mutantes do conjunto de dados `full` e compará-los com as
execuções reais correspondentes, usando impressões digitais canônicas dos mutantes.

Depois que o conjunto detalhado for validado, gravar `mutation-metrics.csv` com:

```text
condition_id
attempt_id
unit_id
language
tool
tool_version
anchor_sha
window
aggregation_level
operator_family
operator_native
generated_count
killed_count
survived_count
uncovered_count
timeout_count
invalid_count
error_count
excluded_count
score_numerator
score_denominator
mutation_score
mutation_score_status
source_results_sha256
```

Emitir uma linha `overall` por janela, uma linha `operator_family` por família
representada e uma linha `operator_native` por operador nativo representado.
Deixar vazias as colunas de operador não aplicáveis. Calcular:

```text
generated_count = killed + survived + uncovered + timeout + invalid + error
score_numerator = killed
score_denominator = killed + survived + uncovered
mutation_score = score_numerator / score_denominator
```

`excluded` é separado de `generated_count`. `timeout`, `invalid`, `error` e
`excluded` ficam fora do denominador do escore, mas suas contagens são
obrigatórias. Quando `score_denominator=0`, deixar o escore vazio e definir
`mutation_score_status=invalid`; caso contrário, defini-lo como `measured`. Não
calcular test strength nem escore ajustado por equivalência.

### 14.1. Revisão exploratória de mutantes equivalentes

Depois que o resultado aceito de mutação `full` de uma linguagem for validado, remover duplicidades de seus
mutantes sobreviventes por `mutant_fingerprint` e materializar
`equivalent-mutant-review-sample.csv` com:

```text
sample_id
manifest_hash
unit_id
language
tool
source_condition_id
source_attempt_id
mutant_fingerprint
source_path
line_number
operator_family
operator_native
earliest_containing_scope
stratum_size
selection_hash
selection_order
original_source_artifact
mutated_source_artifact
reproduction_artifact
```

Selecionar todos os sobreviventes quando houver no máximo 30 para a linguagem. Caso contrário,
selecionar um mutante por ordem de hash para cada estrato não vazio de família de operadores e
primeiro escopo que o contém; em seguida, alocar as vagas restantes proporcionalmente
pelo método dos maiores restos e continuar na ordem dos hashes. Aumentar o limite somente quando a
quantidade de estratos não vazios exceder 30. O hash de seleção é o SHA-256 do
hash do manifesto bloqueado, linguagem e impressão digital canônica do mutante.

Gravar `equivalent-mutant-review-results.csv` com uma linha por julgamento:

```text
sample_id
review_role
reviewer_id
classification
rationale
evidence_artifact
reviewed_at_utc
```

`review_role` é `independent` para os dois julgamentos iniciais e `adjudicated`
para o resultado final registrado. As classificações independentes são `equivalent`,
`non-equivalent` ou `uncertain`; as classificações adjudicadas são `equivalent`,
`non-equivalent` ou `unresolved`. Os IDs dos revisores são pseudonimizados. Não expor
as classificações de qualidade das janelas aos revisores e não usar esses julgamentos para
recalcular as margens do piloto nem os escores de mutação. Resumir contagens, esforço de revisão,
concordância bruta e kappa de Cohen quando puderem ser calculados. Uma trilha de mutação bloqueada ou
um quadro vazio de sobreviventes produz uma linha explícita de validação como não aplicável.

### Critérios de conclusão

- todos os mutantes elegíveis em cada alvo específico de janela têm um status;
- os totais de status são reconciliados com o relatório bruto específico da janela correspondente;
- cada mutante é mapeado para um arquivo-fonte e operador;
- o código-fonte de cada mutante está presente no mapeamento controlado de sua janela real;
- os conjuntos de mutantes derivados e reais das janelas são reconciliados ou produzem uma falha
  explícita de validação;
- nenhuma quantidade fixa de mutantes nem amostragem percentual é usada para gerar ou executar
  condições de testes de mutação;
- a amostra de mutantes equivalentes é reproduzível a partir da política congelada e do conjunto de dados
  completo de sobreviventes;
- cada mutante amostrado tem dois julgamentos independentes e um resultado
  adjudicado, ou a revisão está explicitamente como não aplicável;
- nenhum julgamento de equivalência altera um escore de mutação ou critério de qualidade do piloto.

---

## 15. Fase 8: fatias de SFL

Durante o preflight, normalizar cada linha executável distinta do patch como
`entity_id=<source_path>:<line_number>`. Deduplicar linhas repetidas do patch. Um
defeito sem entidade executável de ground truth falha na qualificação de SFL e a
ordem declarada de seleção de defeitos continua.

### Defeito selecionado do Defects4J

- para cada janela, fazer checkout da mesma revisão defeituosa congelada;
- carregar o mapeamento com hash da instrumentação do espectro para a janela;
- executar os mesmos testes acionadores e os testes exigidos que devem passar;
- preservar o espectro específico da janela e a saída do Jaguar, quando disponível;
- tratar o Jaguar como coletor de espectro ou referência do ranking nativo;
- calcular os escores oficiais de Ochiai, Tarantula e Jaccard pelo módulo
  canônico compartilhado de métricas;
- mapear o patch do benchmark para o ground truth.

### Defeito selecionado do BugsInPy

- para cada janela, fazer checkout da mesma revisão defeituosa congelada;
- carregar o mapeamento com hash da instrumentação do espectro para a janela;
- executar os mesmos testes acionadores e os testes exigidos que devem passar;
- preservar o espectro específico da janela e a saída do CharmFL, quando disponível;
- tratar o CharmFL como coletor de espectro ou referência do ranking nativo;
- calcular as mesmas fórmulas oficiais pelo módulo canônico compartilhado de
  métricas;
- mapear o patch do benchmark para o ground truth.

Depois que o espectro `full` aceito for validado, congelar suas linhas
executáveis classificáveis como o universo SFL. Para cada fórmula e cada janela,
`sfl-results.csv` contém esse universo completo. Entidades de janelas restritas
fora do escopo canônico permanecem presentes com indicadores falsos de escopo,
instrumentação e classificação e com campos de espectro, escore, posição, Top-n
e EXAM vazios.

Gravar `sfl-results.csv` com:

```text
condition_id
attempt_id
unit_id
bug_id
language
collector_tool
collector_tool_version
formula
window
entity_id
source_path
line_number
in_scope
instrumented
ranked
failed_covered
passed_covered
failed_not_covered
passed_not_covered
suspiciousness
full_rank
window_rank
tie_group
tie_size
is_ground_truth
is_in_top_5
is_in_top_10
is_in_top_20
is_in_top_30
exam_numerator
exam_denominator
exam
full_rankable_entity_count
raw_artifact_path
raw_artifact_sha256
```

Para cada entidade no escopo, exigir que os totais do espectro correspondam aos
conjuntos congelados de testes que falham e passam e calcular as três fórmulas
exatamente como declarado na metodologia. Uma entidade não coberta recebe
escore canônico zero. Qualquer outro denominador zero, entidade no escopo
ausente, divergência no espectro ou entidade fora do universo `full` congelado é
inválida.

Atribuir competition ranks a partir dos escores canônicos. A igualdade exata do
escore canônico define um empate; nenhum epsilon é usado. A ordenação
determinística por caminho e linha controla apenas a serialização. Definir um
campo Top-n a partir de `window_rank <= n` e incluir cada entidade empatada que
cruze a fronteira. Usar `full_rankable_entity_count` como `exam_denominator` em
todas as janelas.

Gravar `sfl-metrics.csv` com uma linha por fórmula, janela e cutoff em
`5, 10, 20, 30`:

```text
condition_id
attempt_id
unit_id
bug_id
language
formula
window
top_n_nominal
top_n_effective_size
full_rankable_entity_count
ranked_entity_count
ground_truth_count
ground_truth_in_scope_count
tp
fp
tn
fn
precision
precision_status
recall
recall_status
f1
f1_status
best_ground_truth_rank
exam_numerator
exam_denominator
exam
exam_status
source_results_sha256
```

Construir TP, FP, TN e FN sobre o universo full fixo. O ground truth define os
positivos reais; `in_scope=true` com `window_rank <= top_n_nominal` define os
positivos previstos. Registrar `top_n_effective_size` após incluir grupos de
empate completos. Os status das razões são `measured` ou `not-applicable`; uma
razão indefinida fica vazia, nunca recebe um zero arbitrário. `exam_status` é
`not-applicable` quando nenhuma entidade de ground truth está no escopo.

Cada classificação da janela é construída a partir de seu espectro real específico. Depois que os
resultados reais forem validados, filtrar as entidades pontuadas de `full` por cada
escopo restrito, reconstruir uma classificação competition derivada com a mesma
calculadora canônica e compará-la com a classificação real correspondente.

### Critérios de conclusão

- cada unidade de defeito de benchmark tem cinco espectros e classificações aceitos;
- cada par fórmula/janela contém exatamente o conjunto de entidades do universo
  full fixo;
- cada entidade no escopo possui quatro contagens de espectro reconciliadas e um
  escore canônico oficial;
- cada entidade fora do escopo possui indicadores falsos de escopo,
  instrumentação e classificação e campos não aplicáveis vazios;
- cada entidade classificada observada é rastreável pelo mapeamento controlado até um
  arquivo-fonte de produção selecionado;
- competition ranks, empates completos na fronteira e serialização
  determinística são aprovados;
- cada entidade de ground truth é rastreável até uma linha executável distinta do
  patch corrigido;
- `sfl-metrics.csv` é reconciliado exatamente com as linhas detalhadas do
  universo full para os quatro cutoffs;
- cada classificação derivada de full tem uma comparação registrada com a classificação
  real da janela;
- os cálculos de Top-n, EXAM e métricas binárias passam nos testes de fixture.

---

## 16. Fase 9: normalização e validação finais

Publicar:

- `repository-qualification.csv`;
- `pilot-runs.csv`;
- `execution-plan.csv`;
- `temporal-scopes.csv`;
- `tool-scope-mappings.csv`;
- `mutation-targets.csv`;
- `coverage-inventory.csv`;
- `coverage-results.csv`;
- `mutation-results.csv`;
- `mutation-metrics.csv`;
- `equivalent-mutant-review-sample.csv`;
- `equivalent-mutant-review-results.csv`;
- `sfl-results.csv`;
- `sfl-metrics.csv`;
- `validation-results.csv`;
- `pilot-status.csv`.

Usar esquemas dedicados. Células genéricas `quality_metric` e `cost_metric` são proibidas porque misturam unidades e deixam ambíguo o significado das linhas.

Cada normalizador deve:

- ler artefatos nativos imutáveis;
- verificar `csv_contract_version=1` no manifesto bloqueado;
- gravar CSV UTF-8 sem BOM, delimitado por vírgulas, com separadores de registro
  LF e um LF final;
- gravar exatamente um cabeçalho na ordem documentada e aplicar quoting segundo
  RFC 4180;
- preservar identificadores como strings;
- serializar booleanos somente como `true` ou `false` em letras minúsculas;
- serializar valores nulos ou não aplicáveis como campos vazios sem aspas;
- serializar inteiros exatamente em base 10 e métricas decimais finitas com
  ponto, sem agrupamento nem notação exponencial e com no máximo 12 casas
  decimais usando arredondamento half-even e removendo zeros decimais finais;
- calcular decisões a partir dos contadores exatos ou valores não arredondados;
- normalizar cada campo de caminho contra a raiz do repositório ou de artefatos
  declarada por seu schema e serializá-lo com separadores `/`;
- rejeitar caminhos absolutos, com prefixo de drive, URI, barra invertida,
  segmento vazio, segmento de ponto, segmento pai ou que escapem da raiz;
- ordenar as linhas de forma determinística;
- incluir referências e hashes dos artefatos brutos;
- rejeitar status desconhecidos das ferramentas;
- evitar `author_date`;
- poder ser executado novamente com segurança sem invocar uma ferramenta.

Cada linha derivada de uma execução aceita de ferramenta nos conjuntos de dados de cobertura, mutação ou SFL
deve conter seu `condition_id` e `attempt_id` aceito. `run_id` não é
um alias permitido. Linhas agregadas devem manter o conjunto ou hash dos identificadores das
condições e tentativas contribuintes.

Cada CSV final deve rejeitar versão do contrato ausente ou divergente, BOM,
delimitador ou fim de linha incorreto, cabeçalho ausente ou reordenado, quoting,
booleano ou representação numérica inválidos e qualquer sentinela não vazia
usada no lugar de valor nulo.
Também deve rejeitar um caminho com tipo de raiz incorreto ou um destino
resolvido fora da raiz declarada.

Cada tentativa aceita deve validar adicionalmente que:

- as entradas imutáveis de `attempt.json.artifacts` possuem o schema exato,
  papéis permitidos, caminhos únicos e caminhos válidos relativos à raiz de
  artefatos;
- os artefatos declarados presentes e as entradas de `checksums.sha256` formam o
  mesmo conjunto, todo artefato obrigatório está presente e cada hash
  corresponde;
- nenhum arquivo não declarado ou sem checksum foi usado como evidência de
  normalização, validação ou aceitação;
- a revisão de normalização lista os papéis, caminhos e hashes exatos consumidos
  e seu `source_artifact_set_sha256` é reproduzido a partir do array JSON
  canônico dessas entradas ordenado por caminho;
- os hashes das saídas de processamento permanecem nos metadados de suas
  próprias revisões imutáveis e não alteram o inventário congelado da tentativa
  nem o manifesto de checksums da raiz.

Cada condição de cobertura aceita deve validar adicionalmente que:

- seu hash de inventário corresponde a `execution-plan.csv`, `attempt.json` e a
  cada linha normalizada de cobertura;
- o conjunto de linhas do inventário é igual ao conjunto de linhas do resultado
  normalizado por `source_path`;
- cada linha `reported` reconcilia os contadores nativos por meio do mapeamento
  controlado;
- cada linha `validated-zero` satisfaz todas as precondições de omissão e possui
  contadores cobertos iguais a zero;
- nenhuma entidade presente somente no relatório, linha ausente do inventário
  sem explicação ou divergência de contador permanece;
- denominadores zero e percentuais vazios seguem o contrato de cobertura.

Cada condição de mutação aceita deve validar adicionalmente que:

- cada linha detalhada possui um status canônico mapeado e uma origem permitida
  para o status, sem valor nativo desconhecido;
- `mutant_id` e `mutant_fingerprint` são reproduzidos a partir da identidade
  canônica declarada, permanecem estáveis entre janelas e são únicos em cada
  condição;
- as contagens detalhadas de status reconciliam exatamente com o artefato nativo
  imutável;
- cada agregado geral, por família de operadores e por operador nativo reconcilia
  com as linhas detalhadas identificadas pelo hash;
- `generated_count`, numerador, denominador, escore e status de denominador zero
  seguem a fórmula congelada;
- as contagens de timeout, inválidos, erros e excluídos permanecem fora do
  denominador;
- nenhum julgamento de equivalência altera um escore ou denominador.

Cada condição de SFL aceita deve validar adicionalmente que:

- cada par fórmula/janela contém exatamente o universo de entidades `full`
  congelado;
- cada entidade no escopo possui quatro contagens de espectro consistentes com
  os totais congelados de testes que falham e passam e com o resultado da fórmula
  canônica;
- cada entidade fora do escopo possui indicadores falsos de escopo,
  instrumentação e classificação e campos não aplicáveis vazios;
- cada entidade de ground truth é mapeada para uma linha executável distinta do
  patch;
- competition ranks, grupos de empate exatos, participação inclusiva no Top-n e
  `top_n_effective_size` são internamente consistentes;
- todo valor de EXAM usa `full_rankable_entity_count` como denominador;
- cada linha de `sfl-metrics.csv` é reconciliada exatamente com
  `sfl-results.csv`, incluindo TP, FP, TN e FN no universo full e os status de
  razões indefinidas.

Cada tentativa controlada pelo repositório deve passar por estas validações OCI:

- `manifest_sha256` é reproduzido a partir do manifesto bloqueado canonicalizado;
- o runtime e o digest imutável da imagem são iguais aos valores do manifesto bloqueado;
- o usuário efetivo do contêiner não tem acesso root e o modo privilegiado está desabilitado;
- o socket do runtime, as credenciais do host e as variáveis de ambiente não declaradas
  estão ausentes;
- as montagens graváveis estão limitadas ao espaço de trabalho descartável e ao diretório de preparação
  da tentativa atual;
- as execuções aceitas usam a rede desabilitada e o hash verificado do pacote de
  dependências;
- os limites de CPU, memória, processos e timeout são iguais aos valores bloqueados;
- a impressão digital da máquina contém exatamente os campos obrigatórios e seu
  hash corresponde ao registro da execução;
- nenhuma outra tentativa aceita se sobrepôs na mesma máquina, o paralelismo é
  `1` e a seed é `0` ou explicitamente não aplicável;
- o contêiner foi criado para uma tentativa e a limpeza terminou após a coleta dos
  artefatos.

Cada condição real aceita também deve passar por estas validações de mapeamento:

- cada código-fonte canônico aplicável tem pelo menos uma entidade nativa esperada;
- cada entidade nativa esperada tem proveniência inequívoca do código-fonte selecionado;
- o hash do filtro executado é igual ao hash congelado do filtro anterior à execução;
- cada entidade de produção observada pertence ao mapeamento esperado;
- nenhuma entidade de produção observada é resolvida para um arquivo-fonte não selecionado;
- a filtragem após a execução não foi usada como restrição primária.

Cada validador deve emitir uma linha de `validation-results.csv` contendo:

```text
validation_id
condition_id
attempt_id
unit_id
track
window
artifact
rule
margin_version
observed_value
expected_relation
expected_value
status
message
checked_at_utc
```

Para validações não relacionadas a uma margem numérica, deixar os três campos de comparação
vazios, em vez de inventar um valor. Uma linha de classificação da janela
usa `rule=window-classification`, armazena a classificação em
`observed_value` e deixa `expected_relation` e `expected_value` vazios.

### 16.1. Avaliação das margens provisórias

O validador avalia cada janela restrita em relação à condição aceita `full`
da mesma unidade e trilha. Ele não deve comparar diferentes repositórios,
ferramentas, operadores, defeitos, manifestos ou tentativas.

Para cada regra aplicável, emitir uma linha de validação cujo `rule` identifique o
limiar exato e cujo `status` seja `pass`, `fail`, `not-applicable`,
`warning`, `invalid` ou `blocked`. Avaliar, no mínimo:

| Trilha | Regra obrigatória |
|---|---|
| Cobertura | Perda de instruções <= 5 pontos percentuais |
| Cobertura | Preservação relativa de instruções >= 0,90 |
| Cobertura | Perda de branches <= 5 pontos percentuais quando ambos os denominadores forem diferentes de zero |
| Cobertura | Preservação relativa de branches >= 0,90 quando ambos os denominadores forem diferentes de zero |
| Mutação | Perda geral do escore bruto normalizado <= 5 pontos percentuais |
| Mutação | Preservação relativa geral >= 0,90 |
| Mutação | Para cada família com pelo menos 20 mutantes elegíveis em ambas as condições, perda da família <= 10 pontos percentuais |
| Mutação | Para cada família com pelo menos 20 mutantes elegíveis em ambas as condições, preservação da família >= 0,80 |
| SFL | Todas as entidades do ground truth do benchmark permanecem no escopo |
| SFL | Uma entidade do ground truth no Top-10 de full permanece no Top-10 restrito |
| SFL | Perda da melhor posição do ground truth <= 5 posições |
| SFL | Aumento do EXAM <= 5 pontos percentuais sob o denominador congelado |
| Todas as trilhas | Redução determinística primária da carga de trabalho >= 0,20 |
| Todas as trilhas | Os resultados restritos reais e os derivados de full são reconciliados |

Calcular métricas percentuais na escala `[0, 1]` e converter as diferenças para
pontos percentuais somente na saída. Uma perda negativa é aprovada por uma regra de limite superior da perda.
Quando a métrica de qualidade completa for igual a zero, a preservação relativa é
`not-applicable`, o validador emite um aviso e somente a regra absoluta é
avaliada. Um denominador primário zero é `invalid`. As regras de branches são
`not-applicable` quando qualquer denominador de branches for zero. As regras por família de mutação
são descritivas e `not-applicable` abaixo de 20 mutantes elegíveis em qualquer
condição.

Para a carga de trabalho `W`, calcular `1 - (W_window / W_full)` usando o proxy específico da trilha
declarado na metodologia. `W_full = 0` é inválido. O tempo de execução nunca
substitui esse proxy e nunca determina a classificação.

Depois que todas as linhas existirem, atribuir exatamente uma classificação a cada condição
restrita:

- `provisionally-promising`: todas as regras obrigatórias de qualidade são aprovadas, a redução da
  carga de trabalho é de pelo menos 20%, a verificação cruzada é reconciliada e nenhuma regra exigida está
  inválida ou bloqueada;
- `not-provisionally-promising`: todas as avaliações exigidas são válidas, mas pelo menos
  uma regra de qualidade, carga de trabalho ou verificação cruzada falha;
- `not-evaluable`: pelo menos uma regra exigida está inválida ou bloqueada.

A regra de preservação relativa `not-applicable` causada somente por `Q_full = 0` não
reprova a classificação quando sua regra absoluta é válida e aprovada. Essa é
uma exceção explícita, e não uma regra geral para ignorar métricas ausentes.

### Critérios de conclusão

- os CSVs finais passam por seus esquemas;
- a normalização repetida é idêntica byte a byte;
- cada agregado é reconciliado com as linhas detalhadas;
- cada linha derivada da execução é resolvida por `condition_id` e `attempt_id`
  até um ponteiro `accepted.json` válido e um hash de validação correspondente;
- cada condição restrita tem todas as linhas de validação `pilot-v1` aplicáveis e
  exatamente uma classificação;
- os valores de fronteira exatamente em 5, 10, 20, 80% e 90% são aprovados de acordo com suas
  respectivas regras;
- resultados inválidos são excluídos do resumo;
- cada tentativa controlada pelo repositório tem um `container-execution.json` válido,
  cujos hashes da imagem, pacote, política e configuração são verificados;
- `pilot-status.csv` tem exatamente oito linhas válidas, e seu valor de prontidão
  satisfaz as invariantes de execução e das seis trilhas;
- todos os hashes dos artefatos brutos são verificados.

---

## 17. Fase 10: resumo do piloto

Primeiro, gerar `pilot-status.csv` com exatamente oito linhas: uma linha de execução,
seis linhas das trilhas exigidas e uma linha de prontidão para o experimento principal.

```text
status_scope
language
track
status
reason
evidence_path
evidence_sha256
amendment_id
```

Enums condicionais são obrigatórios:

- `status_scope=execution`: `incomplete` ou `complete`;
- `status_scope=track`: `validated`, `validated-with-amendment`, `blocked` ou
  `invalid`;
- `status_scope=readiness`: `go` ou `no-go`.

As linhas de execução e prontidão têm os campos `language` e `track` vazios. As
seis linhas de trilhas contêm exatamente o produto cartesiano de `java|python` e
`coverage|mutation|sfl`, sem duplicidades. `reason`, `evidence_path`,
e `evidence_sha256` são obrigatórios em todas as linhas. `amendment_id` é
obrigatório somente para `validated-with-amendment` e fica vazio nos demais
casos. Não se registra responsável, timestamp nem artefato separado de aprovação.

A execução se torna `complete` quando cada item planejado tiver sido concluído com sucesso ou alcançado um
estado terminal documentado. A prontidão se torna `go` somente quando a execução estiver
`complete`, todas as seis linhas de trilhas forem `validated` ou resultados
`validated-with-amendment` devidamente aprovados e executados novamente, e uma
pessoa tomar a decisão final de prontidão.
Qualquer trilha exigida ausente, bloqueada ou inválida exige deterministicamente
`no-go` para o protocolo original.

Gerar um resumo conciso a partir dos CSVs validados:

- versões das unidades selecionadas e aceitas;
- resultados do preflight;
- trilhas concluídas, com falha e bloqueadas;
- conclusão da execução, todos os seis status de trilha e prontidão para o experimento principal;
- tentativas aceitas e de diagnóstico por janela;
- runtime OCI, imagens imutáveis, pacotes de dependências, política de isolamento aplicada
  e quaisquer violações da política de contêineres;
- tamanhos e aninhamento dos escopos;
- preservação da cobertura por janela;
- resultados de mutação por janela e operador;
- tamanho da amostra exploratória de mutantes equivalentes, contagens por categoria, esforço de revisão,
  concordância dos revisores e julgamentos não resolvidos, explicitamente sem um escore
  ajustado de mutação do piloto;
- resultado da compatibilidade da ferramenta Python de mutação;
- preservação do ground truth da SFL e métricas de classificação;
- cobertura e falhas do mapeamento controlado e reconciliação das entidades
  esperadas com as observadas;
- duração de execução única, uso de recursos e contagens de carga de trabalho específicas da janela;
- perda absoluta, preservação relativa e redução da carga de trabalho para cada
  condição restrita;
- resultado de cada regra `pilot-v1` e a classificação resultante como
  `provisionally-promising`, `not-provisionally-promising` ou `not-evaluable`;
- falhas de validação;
- limitações, alterações exigidas e a decisão humana de manter ou alterar
  as margens antes do experimento principal.

O resumo registra a decisão de status e pode recomendar repetir um estágio afetado
ou preparar uma alteração do protocolo. Ele nunca deve converter uma trilha exigida
bloqueada ou inválida em `go`, e interromper uma trilha altera o escopo da pesquisa,
em vez de validar o protocolo original.

Ele não deve inferir estabilidade estatística, variabilidade do tempo de execução, janelas ideais
nem efetividade no nível do corpus. A falha de todas as janelas restritas não é, por
si só, evidência de que uma margem provisória deve ser relaxada.

---

## 18. Estratégia de testes

### Testes unitários

- validação do manifesto;
- cálculo canônico do hash do manifesto entre mudanças de formatação YAML,
  preservação da ordem dos arrays, ordenação das chaves dos objetos e rejeição de
  chaves duplicadas, tags, valores incompatíveis com JSON ou
  `manifest_sha256` divergente;
- cardinalidade, unicidade e compatibilidade entre papel e trilha no plano de execução;
- transições permitidas dos estados das tentativas, pré-condições dos estágios, revisões imutáveis de
  processamento, códigos de saída estáveis e rejeição de `run_id`;
- schemas imutáveis das entradas de artefatos da tentativa, papéis permitidos,
  unicidade dos caminhos, presença obrigatória ou opcional e rejeição de entradas
  não declaradas do normalizador;
- reconciliação exata dos artefatos declarados presentes com as entradas
  ordenadas de `checksums.sha256`, incluindo casos de hash ausente, extra,
  duplicado ou corrompido;
- canonicalização determinística de `source_artifact_set_sha256` e separação
  entre hashes da execução bruta e hashes das saídas posteriores de
  processamento;
- repetição idempotente de estágio, criação atômica do ponteiro aceito, contenção do bloqueio da condição,
  recuperação de bloqueio obsoleto e rejeição da substituição da aceitação;
- aritmética da fronteira da duração, aplicação serial das tentativas aceitas,
  paralelismo `1`, seed `0` e serialização nula quando a seed não for suportada;
- classificação de timeout, preservação da evidência, uma repetição técnica
  elegível com novo ID de tentativa e bloqueio após o segundo timeout;
- cálculo de hash da política do ambiente de execução e rejeição da execução direta no host,
  tags de imagem mutáveis, contêineres root/privilegiados, montagens adicionais, sockets do runtime,
  credenciais do host, rede em execuções aceitas e limites de recursos ausentes;
- enumeração first-parent, distâncias first-parent e semântica dos diffs de
  commits comuns, merges e raiz;
- rejeição de históricos first-parent shallow ou incompletos;
- serialização canônica da lista ordenada de pais e detecção de merge pela
  quantidade de pais;
- limites de meses do calendário em UTC, ajuste de fim de mês e limites
  inclusivos;
- percurso com `committer_date` não monotônica e desempate determinístico do
  commit de evidência;
- rejeição de `author_date`;
- versionamento do contrato CSV global e rejeição de versões independentes por
  dataset;
- serialização golden de CSV para delimitador, LF e newline final, UTF-8 sem BOM,
  quoting RFC 4180, nulos vazios, booleanos em letras minúsculas, timestamps UTC,
  inteiros exatos e formatação decimal half-even;
- rejeição de cabeçalhos incorretos, CRLF, delimitadores ponto e vírgula, BOM,
  notação exponencial, precisão excedente, texto sentinela para nulos e decisões
  calculadas a partir dos valores serializados arredondados;
- aninhamento dos escopos;
- normalização de caminhos, detecção de renomeação em 50%, linhagem de
  renomeações e tratamento de cópia como nova linhagem;
- classificação de caminhos relativos à raiz do repositório ou de artefatos,
  serialização portável com `/` e rejeição de caminhos absolutos, prefixos de
  drive, esquemas URI, barras invertidas, segmentos vazios ou de ponto, `..` e
  escapes por links simbólicos;
- mapeamentos diretos e derivados um-para-muitos determinísticos do código-fonte;
- proveniência de classes Java internas, anônimas e sintéticas;
- rejeição de entidades ambíguas e da expansão de pacotes para arquivos não selecionados;
- serialização estável dos filtros e verificação SHA-256;
- reconciliação das entidades nativas esperadas com as observadas;
- mapeamento das famílias de operadores;
- unicidade da chave, campos obrigatórios, contagens positivas de locais
  elegíveis, justificativa não vazia e ordem determinística das linhas de
  `mutation-targets.csv`;
- canonicalização do inventário de cobertura e verificação de hash;
- outer joins de cobertura com casos associados, somente no inventário, somente
  no relatório, duplicados, ambíguos e com divergência de contadores;
- arquivos validados com execução zero, arquivos sem instruções, arquivos sem
  branches e tratamento de denominador agregado zero;
- aritmética de cobertura;
- mapeamento de status nativos para canônicos do PIT, MutPy, Cosmic Ray e mutmut,
  incluindo não coberto, timeout, inválido, erro, excluído e status desconhecidos;
- impressões digitais e IDs determinísticos dos mutantes, detecção de duplicatas
  e estabilidade da identidade entre janelas;
- linhas de mutação em formato longo e reconciliação exata dos agregados gerais,
  por família de operadores e por operador nativo;
- numerador e denominador do escore de mutação, tratamento de status excluídos e
  invalidade do denominador zero;
- estratificação determinística de mutantes equivalentes, seleção por hash, alocação pelos
  maiores restos, enums dos revisores e não interferência nos critérios de qualidade;
- política binária da ferramenta Python de mutação, ordem congelada de fallback e seleção da primeira aprovação;
- aritmética e classificação das margens provisórias;
- casos exatos de fronteira para perdas de 5 e 10 pontos, preservação de 80% e 90% e redução de 20%
  da carga de trabalho;
- casos de reprovação imediatamente além de cada fronteira;
- tratamento de métrica completa igual a zero sem divisão, denominadores primários zero e
  não aplicabilidade dos branches;
- limiares das famílias de mutação com 19 e 20 mutantes elegíveis;
- preservação condicional do Top-10 da SFL e perda de cinco posições na classificação;
- mapeamento do ground truth para linhas executáveis, deduplicação de patches
  multilinha e rejeição quando um patch não é mapeado para uma linha executável;
- reconciliação das quatro contagens de espectro, escores zero para entidades não
  cobertas, fórmulas canônicas de Ochiai, Tarantula e Jaccard e denominadores zero
  inválidos;
- preservação do universo full fixo e semântica falso/vazio fora do escopo;
- competition ranks como `1, 1, 3`, grupos de empate exatos, fronteiras Top-n
  inclusivas e tamanhos efetivos do Top-n;
- EXAM com o denominador congelado do universo full;
- valores da matriz de confusão no universo full, status indefinidos de
  precisão/recall/F1 e reconciliação exata de `sfl-metrics.csv`;
- enums condicionais, campos obrigatórios, cardinalidade exata de oito linhas em
  `pilot-status.csv` e as seis chaves exigidas de linguagem/trilha;
- aceitação da conclusão administrativa com uma trilha bloqueada somente quando a
  prontidão for `no-go`;
- rejeição de `go` quando a execução estiver incompleta ou uma trilha exigida estiver
  ausente, bloqueada, inválida, duplicada ou removida;
- ordenação e serialização dos CSVs.

### Testes de fixture

Manter exatamente dois repositórios locais de ponta a ponta em
`tests/fixtures/repositories/`: um Java e um Python. Cada um contém um histórico
Git determinístico curto que atravessa todos os limites temporais, arquivos de
produção e testes e uma revisão com falha conhecida. Adaptadores leves de
fixture executam o fluxo completo
`manifest -> scopes -> plan -> run -> normalize -> validate -> accept` sem
serviços externos.

Depois que o preflight fixar uma versão real de ferramenta, armazenar uma saída
nativa mínima em `tests/fixtures/golden/<tool>/<version>/`, com um arquivo de
metadados contendo nome e versão da ferramenta, hash da configuração do
adaptador, ID do fixture ou benchmark de origem e SHA-256 do artefato. Os testes
dos normalizadores consomem esses arquivos offline. Substituir um golden somente
quando mudar a versão correspondente da ferramenta ou seu contrato de saída
nativa.

- um pequeno histórico Git first-parent com alterações dentro e fora de cada
  janela, timestamps iguais e valores de `committer_date` não monotônicos;
- casos de commit comum, merge, raiz, fast-forward, renomeação, cópia e
  exclusão;
- um limite de histórico shallow e um caso de pai ausente, ambos rejeitados;
- cutoffs de fim de mês em anos bissextos e não bissextos, além de modificações
  exatamente nos dois limites inclusivos da janela;
- relatórios sintéticos do JaCoCo e coverage.py contendo arquivos reportados,
  arquivos com execução zero omitidos, entidades inesperadas e contadores
  divergentes;
- inventários de cobertura contendo arquivos executáveis, arquivos sem
  instruções e mapeamentos nativos um-para-muitos;
- resultados sintéticos do PIT, MutPy, Cosmic Ray e mutmut contendo cada status
  nativo mapeado, sobreviventes não cobertos derivados da cobertura e status
  desconhecidos;
- mutantes repetidos entre janelas, identidades duplicadas, chaves estáveis
  conflitantes e divergências nas contagens agregadas;
- quadros de mutantes sobreviventes com menos de, exatamente e mais de 30 mutantes únicos,
  estratos vazios, discordâncias e adjudicação não resolvida;
- espectros sintéticos do Jaguar e CharmFL com entidades não cobertas, empates
  exatos cruzando fronteiras Top-n e entidades de ground truth fora de escopos
  restritos;
- patches multilinha de benchmark com linhas repetidas e patches sem linha
  executável de ground truth;
- mapeamentos do código-fonte para classes, do código-fonte para módulos e de expansão inválida de pacote;
- registros sintéticos válidos e inválidos de `container-execution.json`;
- inventários de tentativa com artefato obrigatório ausente, artefato opcional
  ausente, checksum extra ou duplicado, artefato bruto corrompido e arquivo não
  declarado oferecido ao normalizador;
- tentativas interrompidas em cada estado não terminal, tentativas concorrentes para uma
  condição, aceitação duplicada e substituição explícita da normalização;
- fixtures de execução completa com seis trilhas validadas (`go`) e com uma
  trilha bloqueada (`no-go`);
- status de ferramentas desconhecidos e malformados.

### Testes de integração

- uma execução completa de cada repositório fixture local Java e Python, do
  manifesto bloqueado até a aceitação atômica;
- dois processos concorrentes tentando criar ou aceitar tentativas para a mesma
  condição de fixture, com exatamente um vencedor do bloqueio e nenhum ponteiro parcial;
- recuperação de uma interrupção do processo após a preservação do artefato bruto, sem
  executar novamente a ferramenta, seguida de normalização, validação e aceitação;
- rejeição após a alteração de um artefato bruto declarado entre
  `tool-completed` e a normalização e reutilização bem-sucedida do conjunto de
  artefatos inalterado e verificado por checksum sem executar novamente a
  ferramenta;
- uma execução rápida OCI que verifica identidade sem acesso root, `UTC`, `C.UTF-8`,
  limites declarados, montagens permitidas, isolamento de rede, hash do pacote de dependências,
  preservação dos artefatos e limpeza;
- rejeição de uma execução aceita que tenta acessar a rede ou uma montagem não declarada;
- uma execução mínima completa e restrita de cobertura Java cujo inventário
  inclua um arquivo válido com execução zero ausente do relatório nativo;
- uma execução mínima completa e restrita de cobertura Python cujo inventário
  inclua um arquivo válido com execução zero ausente do relatório nativo;
- uma execução rápida de mutação completa e restrita com operadores selecionados por ferramenta aceita da
  linguagem;
- teste acionador, extração das linhas executáveis do patch, ranking em universo
  fixo e reconciliação das métricas agregadas do Defects4J selecionado;
- teste acionador, extração das linhas executáveis do patch, ranking em universo
  fixo e reconciliação das métricas agregadas do BugsInPy selecionado;
- rastreabilidade do artefato bruto até o CSV final;
- rastreabilidade do mapeamento controlado ao filtro nativo e ao relatório bruto.

Testes rotineiros de reprodutibilidade executam novamente normalizadores e construtores de escopos em artefatos
fixos. As execuções das ferramentas não são repetidas estatisticamente. Uma nova execução de diagnóstico
autorizada por uma pessoa é usada somente para investigar uma anomalia e
deve reconciliar as saídas determinísticas.

---

## 19. Marcos

| Marco | Saída | Depende de |
|---|---|---|
| M1 | Filas versionadas de candidatos, manifestos preliminares, contrato de artefatos e política de execução OCI | Evidências de triagem e catálogos dos benchmarks |
| M2 | Duas famílias de repositórios qualificadas, quatro unidades bloqueadas, imagens imutáveis e pacotes de dependências verificados | M1 |
| M3 | Mineração histórica e escopos canônicos aninhados de arquivos | M1, M2 |
| M4 | Mapeamentos controlados de cobertura, inventários com hash, cinco janelas reais Java e Python, outer joins e verificações cruzadas | M2, M3 |
| M5 | Ferramenta Python de mutação aceita, operadores congelados e mapeamento controlado de mutação | M2, M3 |
| M6 | Cinco janelas reais de mutação Java e Python, resultados canônicos em formato longo, métricas agregadas, verificações cruzadas e revisão exploratória de mutantes equivalentes | M3, M5 |
| M7 | Mapeamentos controlados de SFL, universos fixos, rankings canônicos, métricas agregadas, cinco janelas reais Java e Python e verificações cruzadas | M2, M3 |
| M8 | CSV consolidado de validação e resumo do piloto | M4, M6, M7 |

Cada marco deve produzir um artefato revisável antes do início da próxima fatia dependente.

---

## 20. Principais riscos e controles

| Risco | Impacto no piloto | Controle |
|---|---|---|
| Incompatibilidade histórica de dependências | A unidade não consegue compilar ou testar | Fixar um ambiente isolado, classificar a falha e usar a regra declarada de substituição. |
| Código de build ou teste do repositório acessa o host | Violação de segurança ou ambiente contaminado | Executar comandos controlados pelo repositório somente em contêineres OCI descartáveis e sem acesso root, sem credenciais, modo privilegiado ou montagens de socket do runtime. |
| Execução aceita baixa ou altera dependências | Resultado não reproduzível | Preparar e calcular o hash das dependências durante o preflight registrado, desabilitar a rede nas execuções aceitas e usar uma cópia descartável do cache inicializada a partir do pacote verificado. |
| A política do contêiner é declarada, mas não aplicada | Falsa alegação de reprodutibilidade e isolamento | Validar evidências do runtime para cada tentativa e rejeitar registros `container-execution.json` ausentes ou divergentes. |
| Um agente seleciona a tentativa mais recente ou aceita antes da validação | O resultado errado se torna oficial | Exigir IDs explícitos de tentativa, normalização e validação; aceitar somente a partir de `validated`, sob um bloqueio exclusivo da condição. |
| Agentes concorrentes criam ou aceitam trabalho duplicado | Resultados oficiais conflitantes | Permitir uma tentativa não terminal por condição, usar operações atômicas de bloqueio e ponteiro e testar contenção e recuperação de bloqueio obsoleto. |
| Uma correção de processamento sobrescreve evidências normalizadas anteriores | Perda de auditabilidade | Criar revisões imutáveis de normalização e validação, com substituição explícita antes da aceitação. |
| A seleção de candidatos se desvia para o resultado observado mais fácil | Seleção enviesada da família | Usar a fila congelada, ordem dos estágios, limite de uma correção e regra da primeira aprovação completa. |
| Incompatibilidade do MutPy | Mutação Python bloqueada ou seleção da ferramenta dependente dos resultados | Aplicar o contrato binário do adaptador, avaliar Cosmic Ray e mutmut na ordem congelada e aceitar a primeira aprovação completa sem comparar tempo de execução nem resultados da mutação. |
| A execução de mutação é grande demais | O piloto fica paralisado | Congelar uma fatia de produção coberta, preservando nela o conjunto completo de operadores selecionados. |
| Os operadores nativos não são comparáveis | Interpretação inválida entre linguagens | Manter os nomes nativos, mapear somente para famílias amplas e analisar as linguagens separadamente. |
| Relatórios de cobertura omitem arquivos nunca executados | Percentuais inflados e denominadores incompletos | Realizar outer join de cada relatório com o inventário canônico que recebeu hash; sintetizar zero somente depois que todas as precondições de omissão forem validadas. |
| A revisão de mutantes equivalentes é selecionada ou resolvida subjetivamente | Evidência exploratória enviesada | Congelar a estratificação determinística e a ordem dos hashes, exigir julgamentos independentes, preservar discordâncias e nunca usar a revisão para alterar um critério de qualidade do piloto. |
| Jaguar ou CharmFL não conseguem executar em modo batch | Fatia de SFL bloqueada | Realizar o experimento rápido de entrada/saída durante o preflight e preservar os espectros para uma calculadora compartilhada de métricas. |
| Uma entidade de ground truth fica fora de um escopo restrito ou desaparece da saída nativa | Falso sucesso da SFL ou métricas incompletas | Manter o universo full fixo em cada janela, representar o escopo explicitamente e contar uma entidade de ground truth fora do escopo como falso negativo. |
| O mapeamento entre escopo e entidade falha | Os resultados das janelas são inválidos | Validar cada caminho e entidade da ferramenta antes da normalização. |
| Um filtro nativo de pacote ou namespace inclui arquivos-fonte não relacionados | A execução real não representa a janela canônica | Rejeitar o mapeamento; não corrigi-lo por filtragem após a execução. |
| Uma ferramenta não consegue impor um escopo temporal | O fluxo do experimento principal não é validado | Reprovar a trilha afetada; um resultado derivado não pode substituir uma execução restrita real. |
| Uma nova execução de diagnóstico discorda de um resultado válido | O determinismo não foi estabelecido | Preservar ambas as tentativas, bloquear a condição e exigir análise da causa-raiz e uma decisão de aceitação por escrito. |
| O tempo de uma única execução é afetado pelo ruído do ambiente | Alegação enganosa de custo | Tratar o tempo como descritivo e usar contagens determinísticas da carga de trabalho como evidência do piloto. |
| Margens provisórias são confundidas com limiares estimados estatisticamente | Extrapolação indevida a partir de dois repositórios | Rotulá-las como `pilot-v1`, relatar resultados no nível das regras e exigir uma decisão humana documentada antes de congelar as margens finais do experimento principal. |
| Resultados do piloto são usados para relaxar uma margem que falhou | Viés de decisão dependente dos resultados | Permitir alteração somente para métrica, denominador, status, regra de empate ou proxy de carga de trabalho operacionalmente inválido ou enganoso; registrar a justificativa antes do experimento principal. |
| A conclusão da execução é interpretada como validação do estudo | Início prematuro do experimento principal apesar de uma trilha bloqueada ou inválida | Publicar linhas independentes de execução, das seis trilhas e de prontidão; exigir `no-go` para toda trilha exigida ausente, bloqueada ou inválida. |
| O cache da ferramenta reutiliza resultados obsoletos | Saída incompleta ou contaminada | Iniciar execuções aceitas em diretórios novos de resultados e registrar a política de cache e os hashes da configuração. |
| Um esquema genérico oculta a semântica da ferramenta | CSV ambíguo | Usar esquemas CSV detalhados e dedicados e agregados validados. |
| O piloto cresce e se torna uma plataforma completa | Atraso na validação do método | Adiar agendamento distribuído, bancos de dados, dashboards e módulos estatísticos. |

---

## 21. Detalhes de execução ainda a congelar

A implementação pode começar pelos esquemas, fixtures e normalizadores. As execuções aceitas das ferramentas exigem estas saídas do preflight:

1. famílias exatas dos repositórios Java e Python selecionadas pelas filas congeladas;
2. SHAs âncora exatos dos snapshots gerais;
3. revisões defeituosas e corrigidas exatas dos benchmarks;
4. versão do runtime de contêineres, digests imutáveis das imagens e hashes verificados dos
   pacotes de dependências;
5. versões de runtime, dependências e ferramentas;
6. caminhos de código-fonte, testes e alvo limitado de mutação;
7. conjunto final de operadores nativos e mapeamento das famílias;
8. mapeamentos gerados do código-fonte para entidades nativas, mais os filtros exatos e com hash de instrumentação,
   alvo e inclusão;
9. limites numéricos de timeout, CPU, memória e processos, mais os caminhos de preparação das dependências
   e do cache isolado, em conformidade com a política congelada do ambiente;
10. ferramenta Python de mutação aceita;
11. raiz dos artefatos gerados;
12. impressão digital capturada da máquina para cada ambiente de execução.

Os valores das margens `pilot-v1` já estão congelados para o piloto e não fazem parte
desta lista aberta. Antes do experimento principal, revisores humanos devem mantê-los
ou aprovar uma alteração operacional documentada; a versão final resultante
e seu hash devem então ser congelados.

A política de isolamento OCI `pilot-v1` também já está congelada. Rede nas execuções
aceitas, privilégio do contêiner, montagens graváveis permitidas, fuso horário, localidade e
semântica de contêiner novo não são escolhas do preflight.

O cálculo canônico do hash do manifesto, uma tentativa aceita por máquina,
paralelismo `1`, seed `0` ou não aplicável, a única fronteira de duração do
comando, exatamente dois repositórios fixture locais, uma saída golden mínima
por versão fixada de ferramenta e a matriz de parada dos agentes também são
regras fixas do protocolo, e não escolhas de execução em aberto.

Esses detalhes devem ser registrados antes de sua primeira execução aceita e não devem ser inferidos a partir dos resultados.
