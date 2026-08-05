# Plano de Implementação do Piloto de Análise Temporal

## 1. Objetivo e regra de implementação

Este plano implementa a
[`Proposta do Piloto de Análise Temporal`](temporal-analysis-pilot-pt-br.md).
As regras metodológicas de seleção, janelas, métricas e decisão final são
definidas na proposta e não são redefinidas aqui.

A implementação segue uma única sequência:

```text
preflight -> prepare -> run -> report
```

Não serão implementadas rotas alternativas, execução concorrente, locks,
heartbeat, scheduler, banco de dados, workers, ponteiro `accepted.json`, revisões
de normalização ou execução diagnóstica automática.

---

## 2. Sequência única

| Etapa | Entrada | Ação | Saída | Condição de parada |
|---|---|---|---|---|
| 1. `preflight` | Manifesto preliminar e filas aprovadas | Qualificar candidatos, ferramentas, testes e imagens OCI | `manifest.qualified.yaml` e `repository-qualification.csv` | Nenhuma família válida ou decisão humana pendente |
| 2. `prepare` | Manifesto qualificado | Minerar histórico, criar escopos, selecionar alvos, inventariar cobertura, mapear entidades, enumerar condições e bloquear o manifesto final | `manifest.locked.yaml`, `temporal-scopes.csv`, `tool-scope-mappings.csv` e 30 condições | Escopo inválido ou mapeamento incompleto |
| 3. `run` | Manifesto final bloqueado | Executar sequencialmente cada condição e normalizar o resultado | Artefatos nativos, `pilot-runs.csv` e CSVs detalhados das três trilhas | Segunda falha técnica ou resultado inválido |
| 4. `report` | Resultados normalizados | Validar integridade, executar cross-checks e calcular agregados | `validation-results.csv` e `pilot-summary.md` | Não se aplica |

Uma etapa começa somente depois que todas as saídas obrigatórias da anterior
forem válidas. A execução não continua automaticamente quando uma decisão
humana for exigida.

### 2.1. Ordem das condições

`prepare` enumera as condições nesta ordem:

1. linguagem: `java`, depois `python`;
2. papel: `general`, depois `benchmark-defect`;
3. trilha aplicável: `coverage`, `mutation`, `sfl`;
4. janela: `full`, `3`, `6`, `9`, `12`.

Combinações não aplicáveis não são criadas. Assim, cada unidade geral recebe dez
condições e cada defeito de benchmark recebe cinco, totalizando 30.

O `condition_id` é `cnd-` seguido do SHA-256 do JSON canônico do array:

```text
[unit_id, track, tool, tool_version, window]
```

O ID não usa `manifest_sha256`, hashes de mapeamento ou hashes de filtro. Esses
valores são produzidos durante `prepare` e entram na condição depois que seu ID
já foi calculado, evitando dependência circular. A combinação é única dentro do
manifesto final; os resultados também registram `manifest_hash`.

O `attempt_id` é `att-` seguido do SHA-256 do JSON canônico
`[manifest_sha256, condition_id, attempt_number]`. Como tentativas só existem
depois do bloqueio final, esse uso do hash não cria circularidade.
`attempt_number` só pode ser `1` ou `2`.

---

## 3. Interface de comando

A CLI expõe quatro subcomandos normais:

```text
temporal-analysis pilot preflight --manifest <path> --artifacts <path>
temporal-analysis pilot prepare   --manifest <path> --artifacts <path>
temporal-analysis pilot run       --manifest <path> --artifacts <path>
temporal-analysis pilot report    --manifest <path> --artifacts <path>
```

`run` aceita uma única opção adicional:

```text
temporal-analysis pilot run --manifest <path> --artifacts <path> \
  --condition-id <id>
```

Ela só pode repetir uma condição cuja primeira tentativa terminou como
`failed-technical`. Não cria uma condição nova nem permite alterar unidade,
trilha, ferramenta, janela ou configuração.

### 3.1. Responsabilidades

- `preflight` processa as filas, pede aprovação para uma correção de ambiente,
  resolve `MutPy -> Cosmic Ray -> mutmut`, constrói as imagens OCI e grava o
  manifesto qualificado;
- `prepare` minera o histórico, cria os cinco escopos, seleciona o alvo de
  mutação, cria os inventários de cobertura, materializa mapeamentos e filtros,
  grava as 30 condições e produz o manifesto final bloqueado com
  `manifest_sha256`;
- `run` seleciona a próxima condição pendente, executa uma tentativa em OCI,
  preserva os artefatos e normaliza imediatamente o resultado;
- `report` valida os oito datasets, deriva as janelas de `full` para os
  cross-checks, calcula os agregados e gera a decisão `go` ou `no-go`.

Todos os comandos recebem caminhos explícitos. Nenhum arquivo persistido pode
depender de um caminho absoluto do desenvolvedor.

`preflight` recebe o manifesto preliminar. `prepare` recebe
`manifest.qualified.yaml`. `run` e `report` recusam qualquer arquivo diferente
de `manifest.locked.yaml` ou cujo `manifest_sha256` não seja reproduzível.

---

## 4. Estrutura mínima de artefatos

### 4.1. Raiz do piloto

```text
<artifacts>/preflight/<qualification-sha256>/
  manifest.qualified.yaml
  repository-qualification.csv
  raw/

<artifacts>/<manifest-sha256>/
  manifest.locked.yaml
  repository-qualification.csv
  temporal-scopes.csv
  tool-scope-mappings.csv
  pilot-runs.csv
  coverage-results.csv
  mutation-results.csv
  sfl-results.csv
  validation-results.csv
  pilot-summary.md
  raw/
  filters/
  inventories/
  conditions/
```

`preflight` calcula `qualification_sha256` sobre o manifesto qualificado sem o
próprio campo, usando as mesmas regras de JSON canônico do manifesto final. Os
logs e artefatos nativos da qualificação ficam em `raw/` e não são alterados.

`prepare` trabalha em uma pasta temporária, valida `qualification_sha256`, copia
o CSV e os arquivos `raw/` da qualificação sem alterá-los, cria os dois CSVs de
preparação e calcula seus hashes. Em seguida, incorpora ao manifesto final os
campos `repository_qualification_sha256`, `temporal_scopes_sha256` e
`tool_scope_mappings_sha256`, além do alvo,
os mapeamentos, os filtros e as 30 condições; calcula `manifest_sha256`; e
renomeia atomicamente a pasta para `<artifacts>/<manifest-sha256>/`.

As 30 condições ficam no manifesto final. O alvo de mutação e suas oportunidades de
operadores também ficam no manifesto final. Não são criados `execution-plan.csv`,
`mutation-targets.csv`, datasets agregados nem arquivos públicos de inventário.

### 4.2. Contrato dos manifestos

`manifest.qualified.yaml` contém:

- versão e hash das filas;
- quatro unidades selecionadas, repositórios, SHAs e datas âncora;
- revisões de benchmark e listas congeladas de testes;
- caminhos de produção e testes, comandos e resultados esperados;
- versões de runtimes, dependências e ferramentas;
- ferramenta Python de mutação aprovada e operadores suportados;
- digests OCI, usuário, rede, locale, fuso e timeouts;
- `qualification_sha256` e caminhos da evidência de qualificação.

`manifest.locked.yaml` preserva todos esses campos e acrescenta:

- `csv_contract_version`;
- hashes dos três CSVs anteriores ao bloqueio;
- alvo de mutação, operadores e oportunidades elegíveis;
- por condição, `tool_scope_mapping_sha256`, `filter_config_sha256` e, para
  cobertura, `coverage_inventory_sha256`;
- as 30 condições na ordem definida na Seção 2.1;
- `artifact_layout: manifest-sha256-root` e `manifest_sha256`.

Para calcular qualquer um dos dois hashes, remover somente o próprio campo de
hash, validar o YAML e convertê-lo para JSON canônico UTF-8: chaves dos objetos
em ordem lexicográfica, ordem dos arrays preservada, tipos JSON nativos e nenhum
espaço insignificante. Rejeitar chaves duplicadas, tags YAML personalizadas e
valores incompatíveis com JSON.

O manifesto final não pode conter campo não resolvido. Qualquer alteração após
o bloqueio exige um novo manifesto e invalida os resultados vinculados ao hash
anterior.

### 4.3. Pasta da condição

```text
conditions/<condition-id>/
  attempts/
    <attempt-id>/
      attempt.json
      result.json
      stdout.log
      stderr.log
      checksums.sha256
      raw/
```

`attempt.json` é gravado antes da execução e não muda. Ele contém IDs, número da
tentativa, hashes do manifesto, mapeamento, filtro e configuração, comando,
imagem, timeout, ambiente e caminhos esperados.

`result.json` é gravado ao final e possui um destes status:

- `completed`: a ferramenta concluiu e o resultado foi normalizado;
- `failed-technical`: infraestrutura, interrupção ou timeout impediu a
  conclusão;
- `failed-tool`: build, teste ou ferramenta terminou sem produzir um resultado
  nativo válido;
- `invalid`: artefato, mapeamento, normalização ou regra obrigatória é inválido.

Um resultado de qualidade desfavorável, mas corretamente produzido, é
`completed`; ele não autoriza repetição.

`checksums.sha256` cobre `result.json`, os dois logs e todos os arquivos de
`raw/`. O normalizador lê somente arquivos listados nesse inventário e rejeita
arquivo ausente, extra, duplicado ou com hash divergente.

Depois do comando nativo, `run` grava um inventário provisório dos arquivos de
`raw/` e dos logs. O normalizador valida e lê esse inventário. Em seguida,
`run` grava `result.json` e substitui atomicamente o inventário pelo
`checksums.sha256` final, acrescentando o resultado e confirmando que os hashes
anteriores não mudaram. O arquivo de checksums não inclui o próprio hash.

O primeiro resultado `completed` e posteriormente validado é o resultado
oficial. A tentativa 2 só é permitida após `failed-technical` na tentativa 1.
Uma segunda falha técnica bloqueia a condição. `failed-tool`, `invalid` ou uma
anomalia interrompem o fluxo e exigem decisão humana.

### 4.4. Escrita e retomada

Cada arquivo é gravado em arquivo temporário dentro da pasta de destino,
sincronizado e renomeado atomicamente. Um comando repetido:

- reutiliza uma saída completa cujo hash seja válido;
- conclui a gravação de CSVs a partir de artefatos nativos já preservados;
- nunca executa novamente uma ferramenta depois de um resultado `completed`;
- nunca sobrescreve uma tentativa ou artefato nativo.

Como há um único processo e execução sequencial, não existem locks nem
recuperação de concorrência.

---

## 5. Imagens OCI

`preflight` constrói uma imagem OCI para cada ambiente necessário. As
dependências do projeto, benchmark e ferramenta são instaladas dentro da
imagem. O digest imutável da imagem representa o ambiente congelado; não há
dependency bundle ou cache com contrato próprio.

Cada qualificação ou condição que execute código do repositório deve:

- usar a imagem pelo digest, nunca apenas por tag;
- executar como usuário sem privilégios;
- usar `UTC` e locale fixo;
- criar uma cópia descartável do repositório;
- permitir escrita apenas no workspace descartável e na pasta da tentativa;
- não montar credenciais, agente SSH nem socket do runtime OCI;
- executar com rede desabilitada depois da qualificação;
- aplicar o timeout do manifesto à duração do comando nativo;
- remover o contêiner depois da coleta dos artefatos.

A duração começa imediatamente antes do adaptador invocar o comando declarado
dentro do contêiner preparado e termina quando esse processo encerra. Ela inclui
build e testes iniciados pelo comando e exclui construção da imagem, criação do
contêiner, coleta, normalização, validação e relatório.

`preflight` pode usar rede durante a construção registrada da imagem. As 30
condições não podem usar rede. Uma divergência de digest, usuário, rede,
montagem, fuso ou locale invalida a tentativa.

---

## 6. Contratos dos adaptadores

### 6.1. Contrato comum

Cada adaptador implementa cinco operações:

1. `qualify`: comprovar que a versão fixada cumpre seu contrato;
2. `map`: traduzir cada arquivo canônico para entidades nativas e materializar o
   filtro;
3. `execute`: invocar a ferramenta com o filtro já calculado e preservar a
   saída nativa;
4. `normalize`: converter apenas artefatos cobertos por checksum para o schema
   da trilha;
5. `derive-from-full`: criar a visualização restrita usada somente no
   cross-check.

Todo adaptador deve:

- receber a condição completa do manifesto;
- rejeitar campos ou versões desconhecidos;
- usar o filtro cujo SHA-256 consta da condição;
- rejeitar entidades de produção fora do mapeamento;
- emitir ordem determinística;
- preservar token nativo e status canônico;
- manter uma linha rastreável ao artefato nativo e à tentativa.

### 6.2. Cobertura: JaCoCo e coverage.py

Durante `prepare`, o adaptador cria um inventário interno dos arquivos e
statements elegíveis. O hash do inventário entra na condição e em
`attempt.json`. Após a execução, o normalizador agrega entidades nativas por
arquivo e faz um outer join com o inventário.

Um arquivo elegível ausente do relatório recebe `report_status=validated-zero`
somente após validar conclusão, filtro, mapeamento, estrutura do relatório e o
comportamento da versão fixada. Um arquivo sem statements executáveis recebe
`not-applicable`. Uma entidade presente apenas no relatório invalida a
condição.

Branches são normalizados quando disponíveis. Contadores elegíveis iguais a
zero produzem percentual vazio e status `not-applicable`.

### 6.3. Mutação: PIT, MutPy, Cosmic Ray e mutmut

`preflight` aplica o mesmo contrato aos candidatos Python e para na primeira
aprovação completa. O adaptador selecionado é gravado no manifesto antes de
`prepare`.

O alvo determinado pela proposta e as oportunidades dos operadores são
armazenados no manifesto. O adaptador executa todos os mutantes elegíveis, sem
amostragem, e produz um fingerprint estável:

```text
mutant_fingerprint = SHA256(JSON canônico de
  [language, anchor_sha, source_path, line_number,
   operator_native, native_mutant_key])
mutant_id = "mut-" + mutant_fingerprint
```

`native_mutant_key` usa campos estruturais ou um diff canônico e exclui janela,
status, tentativa e número sequencial instável.

| Ferramenta | Status nativo | Status canônico |
|---|---|---|
| PIT | `KILLED`, `SURVIVED`, `NO_COVERAGE`, `TIMED_OUT`, `NON_VIABLE` | `killed`, `survived`, `uncovered`, `timeout`, `invalid` |
| PIT | `MEMORY_ERROR`, `RUN_ERROR` | `error` |
| MutPy | `killed`, `survived`, `timeout`, `incompetent` | `killed`, `survived`, `timeout`, `invalid` |
| Cosmic Ray | `normal/killed`, `normal/survived` | `killed`, `survived` |
| Cosmic Ray | `normal/incompetent` com timeout | `timeout` |
| Cosmic Ray | demais `normal/incompetent`, `no-test` | `invalid` |
| Cosmic Ray | `abnormal`, `exception`, `skipped` | `error`, `error`, `excluded` |
| mutmut | `killed`, `survived`, `timeout`, `suspicious`, `skipped` | `killed`, `survived`, `timeout`, `invalid`, `excluded` |

Um sobrevivente pode virar `uncovered` somente com evidência congelada de
cobertura zero na localização. Status desconhecido, identidade duplicada ou
identidade conflitante entre janelas invalida a condição.

### 6.4. SFL: Jaguar e CharmFL

O adaptador executa a lista completa e congelada de testes do benchmark e emite
por linha executável `ef`, `ep`, `nf` e `np`. A calculadora compartilhada, e não
o ranking nativo, calcula Ochiai, Tarantula, Jaccard, `competition rank`, Top-n,
EXAM e classificações para a matriz de confusão conforme a proposta.

O universo de entidades é congelado a partir do resultado `full`. Toda janela
mantém esse universo; entidades fora do escopo possuem `in_scope=false` e os
campos dependentes da execução vazios. Uma entidade observada fora do universo,
uma entidade em escopo ausente ou uma contagem incompatível com os testes
congelados invalida a condição.

---

## 7. Contrato dos oito CSVs

### 7.1. Regras comuns

Todos os arquivos usam `csv_contract_version: 1` no manifesto bloqueado. Uma
mudança em coluna, ordem, tipo, nulabilidade, enumeração, significado ou regra de
serialização incrementa essa única versão.

Regras de serialização:

- UTF-8 sem BOM, vírgula como delimitador, LF entre registros e LF final;
- um cabeçalho com a ordem exata documentada abaixo;
- quoting RFC 4180;
- booleanos `true` ou `false`;
- timestamps ISO 8601 UTC no formato `YYYY-MM-DDTHH:MM:SS[.ffffff]Z`;
- inteiros em base 10;
- decimais finitos com ponto, sem notação exponencial, até 12 casas, arredondados
  por half-even e sem zeros finais;
- nulo como campo vazio sem aspas; string vazia não é um valor distinto;
- hashes SHA-256 como 64 caracteres hexadecimais minúsculos;
- identificadores e SHAs Git como strings.

Tipos usados nas tabelas:

| Tipo | Regra |
|---|---|
| `string` | Texto UTF-8 não vazio |
| `enum` | Um dos valores listados |
| `int` | Inteiro decimal; `positive` significa maior que zero e `nonnegative`, maior ou igual a zero |
| `decimal` | Número finito serializado pela regra comum |
| `bool` | `true` ou `false` |
| `timestamp` | Timestamp UTC pela regra comum |
| `sha256` | Digest SHA-256 hexadecimal minúsculo |
| `git-sha` | SHA completo do objeto Git |
| `repo-path` | Caminho relativo à raiz do repositório congelado |
| `artifact-path` | Caminho relativo à raiz do pacote de artefatos: a pasta de `preflight` antes de `prepare` e `<artifacts>/<manifest-sha256>/` no pacote final |

Caminhos usam `/` e não podem conter caminho absoluto, prefixo de drive,
esquema URI, barra invertida, segmento vazio, `.` ou `..`. A resolução, inclusive
de links simbólicos existentes, deve permanecer na raiz indicada. URLs e
comandos não são campos de caminho.

Em todas as tabelas, `obrigatório` significa nunca nulo. Uma condição escrita na
coluna Nulabilidade é a única situação em que o campo pode ficar vazio.

Os três CSVs produzidos antes do bloqueio final — qualificação, escopos e
mapeamentos — não possuem `manifest_hash`, pois seus hashes integram o manifesto
que será calculado. Os cinco CSVs produzidos depois do bloqueio usam
`manifest_hash` igual a `manifest_sha256`.

### 7.2. `repository-qualification.csv`

Granularidade: uma linha por candidato, objeto qualificado, etapa e tentativa de
qualificação.

| # | Coluna | Tipo | Nulabilidade e valores permitidos |
|---:|---|---|---|
| 1 | `qualification_id` | string | Obrigatório; `qlf-` + SHA-256 da chave |
| 2 | `queue_sha256` | sha256 | Obrigatório |
| 3 | `language` | enum | Obrigatório: `java`, `python` |
| 4 | `candidate_rank` | int positive | Obrigatório |
| 5 | `repository_family_id` | string | Obrigatório |
| 6 | `repository_url` | string | Obrigatório; URL, não caminho |
| 7 | `benchmark` | enum | Obrigatório: `defects4j`, `bugsinpy` |
| 8 | `qualification_subject` | string | Obrigatório; `general`, ferramenta ou ID do defeito |
| 9 | `benchmark_bug_id` | string | Vazio fora da qualificação de defeito |
| 10 | `stage` | enum | Obrigatório: `screening-recheck`, `build`, `tests`, `coverage`, `mutation-capability`, `python-mutation-tool`, `benchmark-reproduce`, `sfl-spectrum`, `queue-disposition` |
| 11 | `attempt_number` | int nonnegative | Obrigatório; `0` para disposition, `1` ou `2` para etapa executada |
| 12 | `status` | enum | Obrigatório: `passed`, `failed`, `selected`, `not-reached`, `blocked` |
| 13 | `failure_code` | string | Obrigatório quando `failed` ou `blocked`; vazio nos demais |
| 14 | `message` | string | Obrigatório |
| 15 | `evidence_path` | artifact-path | Vazio apenas quando nenhuma etapa foi executada |
| 16 | `evidence_sha256` | sha256 | Obrigatório exatamente quando `evidence_path` existir |
| 17 | `image_digest` | string | Vazio antes da construção da imagem; digest OCI imutável nos demais casos |
| 18 | `checked_at_utc` | timestamp | Obrigatório |

Chave: `(queue_sha256, language, candidate_rank, qualification_subject, stage,
attempt_number)`. Ordem: linguagem, rank, sujeito, ordem declarada dos estágios
e tentativa. `qualification_id` é o hash canônico dessa chave.

### 7.3. `temporal-scopes.csv`

Granularidade: uma linha por unidade, janela e arquivo de produção no escopo.

| # | Coluna | Tipo | Nulabilidade e valores permitidos |
|---:|---|---|---|
| 1 | `unit_id` | string | Obrigatório |
| 2 | `window` | enum | Obrigatório: `full`, `3`, `6`, `9`, `12` |
| 3 | `source_path` | repo-path | Obrigatório; arquivo de produção |
| 4 | `anchor_sha` | git-sha | Obrigatório |
| 5 | `cutoff_utc` | timestamp | Vazio somente para `full` |
| 6 | `evidence_commit_sha` | git-sha | Obrigatório |
| 7 | `evidence_committer_date_utc` | timestamp | Obrigatório |
| 8 | `evidence_first_parent_distance` | int nonnegative | Obrigatório |
| 9 | `source_loc` | int nonnegative | Obrigatório; linhas físicas no snapshot |

Chave: `(unit_id, window, source_path)`. Ordem: unidade, janela
na ordem `full,3,6,9,12`, caminho. Não existe coluna `author_date`.

### 7.4. `tool-scope-mappings.csv`

Granularidade: uma linha por arquivo canônico e entidade nativa de uma condição.

| # | Coluna | Tipo | Nulabilidade e valores permitidos |
|---:|---|---|---|
| 1 | `mapping_id` | string | Obrigatório; `map-` + SHA-256 da chave |
| 2 | `condition_id` | string | Obrigatório |
| 3 | `unit_id` | string | Obrigatório |
| 4 | `language` | enum | Obrigatório: `java`, `python` |
| 5 | `track` | enum | Obrigatório: `coverage`, `mutation`, `sfl` |
| 6 | `tool` | enum | Obrigatório: `jacoco`, `coverage.py`, `pit`, `mutpy`, `cosmic-ray`, `mutmut`, `jaguar`, `charmfl` |
| 7 | `tool_version` | string | Obrigatório |
| 8 | `window` | enum | Obrigatório: `full`, `3`, `6`, `9`, `12` |
| 9 | `source_path` | repo-path | Obrigatório |
| 10 | `track_scope_status` | enum | Obrigatório: `applicable`, `not-applicable` |
| 11 | `native_entity_type` | string | Vazio somente para `not-applicable` |
| 12 | `native_entity` | string | Vazio somente para `not-applicable` |
| 13 | `mapping_relationship` | enum | `direct` ou `derived`; vazio somente para `not-applicable` |
| 14 | `mapping_status` | enum | Obrigatório: `mapped`, `not-applicable`, `failed` |
| 15 | `mapping_reason` | string | Vazio somente quando `mapping_status=mapped` |
| 16 | `provenance` | string | Obrigatório para `derived`; vazio nos demais |
| 17 | `filter_config_path` | artifact-path | Obrigatório para `mapped`; vazio para `not-applicable` ou `failed` |
| 18 | `filter_config_sha256` | sha256 | Obrigatório exatamente quando `filter_config_path` existir |

Chave: `(condition_id, source_path, native_entity_type, native_entity)`; para
`not-applicable`, existe uma única linha por `condition_id, source_path`. Ordem:
condição, caminho, tipo e entidade. `mapping_id` é o hash canônico da chave.

### 7.5. `pilot-runs.csv`

Granularidade: uma linha por tentativa executada.

| # | Coluna | Tipo | Nulabilidade e valores permitidos |
|---:|---|---|---|
| 1 | `condition_id` | string | Obrigatório |
| 2 | `attempt_id` | string | Obrigatório |
| 3 | `manifest_hash` | sha256 | Obrigatório |
| 4 | `unit_id` | string | Obrigatório |
| 5 | `language` | enum | Obrigatório: `java`, `python` |
| 6 | `track` | enum | Obrigatório: `coverage`, `mutation`, `sfl` |
| 7 | `tool` | enum | Mesmos valores de `tool-scope-mappings.csv` |
| 8 | `tool_version` | string | Obrigatório |
| 9 | `window` | enum | Obrigatório: `full`, `3`, `6`, `9`, `12` |
| 10 | `attempt_number` | int positive | Obrigatório: `1` ou `2` |
| 11 | `result_status` | enum | Obrigatório: `completed`, `failed-technical`, `failed-tool`, `invalid` |
| 12 | `retry_reason` | string | Obrigatório na tentativa 2; vazio na tentativa 1 |
| 13 | `started_at_utc` | timestamp | Obrigatório |
| 14 | `completed_at_utc` | timestamp | Vazio somente se o processo foi interrompido sem timestamp recuperável |
| 15 | `execution_duration_seconds` | decimal | Vazio exatamente quando `completed_at_utc` estiver vazio; não negativo |
| 16 | `native_exit_code` | int | Vazio se nenhum processo nativo iniciou |
| 17 | `is_official` | bool | Obrigatório; `true` somente para o primeiro `completed` validado |
| 18 | `result_path` | artifact-path | Obrigatório; aponta para `result.json` |
| 19 | `result_sha256` | sha256 | Obrigatório |

Chave: `(condition_id, attempt_id)`. Ordem: ordem das condições e número da
tentativa. No máximo uma linha por condição pode ter `is_official=true`.

### 7.6. `coverage-results.csv`

Granularidade: uma linha por arquivo do inventário interno e condição de
cobertura.

| # | Coluna | Tipo | Nulabilidade e valores permitidos |
|---:|---|---|---|
| 1 | `condition_id` | string | Obrigatório |
| 2 | `attempt_id` | string | Obrigatório; tentativa oficial |
| 3 | `manifest_hash` | sha256 | Obrigatório |
| 4 | `unit_id` | string | Obrigatório |
| 5 | `language` | enum | Obrigatório: `java`, `python` |
| 6 | `tool` | enum | Obrigatório: `jacoco`, `coverage.py` |
| 7 | `tool_version` | string | Obrigatório |
| 8 | `anchor_sha` | git-sha | Obrigatório |
| 9 | `window` | enum | Obrigatório: `full`, `3`, `6`, `9`, `12` |
| 10 | `source_path` | repo-path | Obrigatório |
| 11 | `inventory_sha256` | sha256 | Obrigatório |
| 12 | `report_status` | enum | Obrigatório: `reported`, `validated-zero`, `not-applicable` |
| 13 | `eligible_statements` | int nonnegative | Obrigatório |
| 14 | `covered_statements` | int nonnegative | Obrigatório |
| 15 | `missed_statements` | int nonnegative | Obrigatório |
| 16 | `statement_coverage` | decimal | Vazio somente quando `eligible_statements=0`; intervalo `[0,1]` |
| 17 | `eligible_branches` | int nonnegative | Vazio quando a ferramenta não fornecer branches |
| 18 | `covered_branches` | int nonnegative | Mesma nulabilidade de `eligible_branches` |
| 19 | `missed_branches` | int nonnegative | Mesma nulabilidade de `eligible_branches` |
| 20 | `branch_coverage` | decimal | Vazio quando branches não forem fornecidos ou o denominador for zero; intervalo `[0,1]` |
| 21 | `validation_status` | enum | Obrigatório: `valid`, `invalid` |
| 22 | `raw_artifact_path` | artifact-path | Obrigatório |
| 23 | `raw_artifact_sha256` | sha256 | Obrigatório |

Chave: `(condition_id, source_path)`. Ordem: condição e caminho.
`covered + missed = eligible` para statements e, quando aplicável, branches.

### 7.7. `mutation-results.csv`

Granularidade: uma linha por mutante e condição real.

| # | Coluna | Tipo | Nulabilidade e valores permitidos |
|---:|---|---|---|
| 1 | `condition_id` | string | Obrigatório |
| 2 | `attempt_id` | string | Obrigatório; tentativa oficial |
| 3 | `manifest_hash` | sha256 | Obrigatório |
| 4 | `unit_id` | string | Obrigatório |
| 5 | `language` | enum | Obrigatório: `java`, `python` |
| 6 | `tool` | enum | Obrigatório: `pit`, `mutpy`, `cosmic-ray`, `mutmut` |
| 7 | `tool_version` | string | Obrigatório |
| 8 | `anchor_sha` | git-sha | Obrigatório |
| 9 | `window` | enum | Obrigatório: `full`, `3`, `6`, `9`, `12` |
| 10 | `mutant_id` | string | Obrigatório; `mut-` + fingerprint |
| 11 | `mutant_fingerprint` | sha256 | Obrigatório |
| 12 | `native_mutant_key` | string | Obrigatório |
| 13 | `source_path` | repo-path | Obrigatório |
| 14 | `line_number` | int positive | Obrigatório |
| 15 | `operator_family` | string | Obrigatório; família declarada no manifesto |
| 16 | `operator_native` | string | Obrigatório |
| 17 | `native_status` | string | Vazio somente para status criado pelo adaptador |
| 18 | `canonical_status` | enum | Obrigatório: `killed`, `survived`, `uncovered`, `timeout`, `invalid`, `error`, `excluded` |
| 19 | `status_source` | enum | Obrigatório: `native`, `coverage-derived`, `adapter` |
| 20 | `status_detail` | string | Obrigatório |
| 21 | `raw_artifact_path` | artifact-path | Obrigatório |
| 22 | `raw_artifact_sha256` | sha256 | Obrigatório |

Chave: `(condition_id, mutant_fingerprint)`. Ordem: condição, caminho, linha,
operador nativo e fingerprint. Fingerprints repetidos entre janelas representam
o mesmo mutante estrutural.

### 7.8. `sfl-results.csv`

Granularidade: uma linha por fórmula, entidade do universo `full` e condição de
SFL.

| # | Coluna | Tipo | Nulabilidade e valores permitidos |
|---:|---|---|---|
| 1 | `condition_id` | string | Obrigatório |
| 2 | `attempt_id` | string | Obrigatório; tentativa oficial |
| 3 | `manifest_hash` | sha256 | Obrigatório |
| 4 | `unit_id` | string | Obrigatório |
| 5 | `bug_id` | string | Obrigatório |
| 6 | `language` | enum | Obrigatório: `java`, `python` |
| 7 | `collector_tool` | enum | Obrigatório: `jaguar`, `charmfl` |
| 8 | `collector_tool_version` | string | Obrigatório |
| 9 | `formula` | enum | Obrigatório: `ochiai`, `tarantula`, `jaccard` |
| 10 | `window` | enum | Obrigatório: `full`, `3`, `6`, `9`, `12` |
| 11 | `entity_id` | string | Obrigatório; ID estável de linha executável |
| 12 | `source_path` | repo-path | Obrigatório |
| 13 | `line_number` | int positive | Obrigatório |
| 14 | `in_scope` | bool | Obrigatório |
| 15 | `instrumented` | bool | Obrigatório; `false` fora do escopo |
| 16 | `ranked` | bool | Obrigatório; `false` fora do escopo |
| 17 | `ef` | int nonnegative | Vazio fora do escopo; obrigatório nos demais |
| 18 | `ep` | int nonnegative | Mesma nulabilidade de `ef` |
| 19 | `nf` | int nonnegative | Mesma nulabilidade de `ef` |
| 20 | `np` | int nonnegative | Mesma nulabilidade de `ef` |
| 21 | `suspiciousness` | decimal | Vazio fora do escopo; intervalo `[0,1]` |
| 22 | `window_rank` | int positive | Vazio quando `ranked=false` |
| 23 | `tie_size` | int positive | Vazio quando `ranked=false` |
| 24 | `is_ground_truth` | bool | Obrigatório |
| 25 | `is_in_top_5` | bool | Obrigatório; `false` quando `ranked=false` |
| 26 | `is_in_top_10` | bool | Obrigatório; `false` quando `ranked=false` |
| 27 | `is_in_top_20` | bool | Obrigatório; `false` quando `ranked=false` |
| 28 | `is_in_top_30` | bool | Obrigatório; `false` quando `ranked=false` |
| 29 | `exam_numerator` | int positive | `window_rank` desta entidade de ground truth; vazio nas linhas que não são ground truth ou estão fora do escopo |
| 30 | `exam_denominator` | int positive | Quantidade ranqueável em `full`; vazio quando `exam_numerator` estiver vazio |
| 31 | `exam` | decimal | Razão dos dois campos anteriores; vazio nas mesmas condições |
| 32 | `raw_artifact_path` | artifact-path | Obrigatório |
| 33 | `raw_artifact_sha256` | sha256 | Obrigatório |

Chave: `(condition_id, formula, entity_id)`. Ordem: condição, fórmula na ordem
Ochiai, Tarantula e Jaccard, caminho e linha. TP, FP, TN, FN, precisão, recall e
F1 são calculados no resumo a partir de `is_ground_truth` e de cada campo Top-n.

### 7.9. `validation-results.csv`

Granularidade: uma linha por regra validada e objeto de validação.

| # | Coluna | Tipo | Nulabilidade e valores permitidos |
|---:|---|---|---|
| 1 | `validation_id` | string | Obrigatório; `val-` + SHA-256 da chave |
| 2 | `manifest_hash` | sha256 | Obrigatório |
| 3 | `validation_scope` | enum | Obrigatório: `manifest`, `dataset`, `condition`, `track`, `pilot` |
| 4 | `condition_id` | string | Obrigatório somente para escopo `condition` |
| 5 | `attempt_id` | string | Obrigatório quando a regra validar uma tentativa |
| 6 | `unit_id` | string | Obrigatório para escopos `condition` e `track`; vazio nos demais quando não aplicável |
| 7 | `language` | enum | `java` ou `python`; mesma aplicabilidade de `unit_id` |
| 8 | `track` | enum | `coverage`, `mutation`, `sfl`; obrigatório para escopos `condition` e `track` |
| 9 | `window` | enum | `full`, `3`, `6`, `9`, `12`; obrigatório para escopo `condition` |
| 10 | `artifact` | string | Obrigatório; nome do dataset, manifesto, resumo ou artefato |
| 11 | `rule` | string | Obrigatório; identificador estável da regra |
| 12 | `observed_value` | string | Vazio apenas quando a regra não produz valor escalar |
| 13 | `expected_value` | string | Vazio apenas quando a regra não compara valor escalar |
| 14 | `status` | enum | Obrigatório: `valid`, `invalid`, `blocked`, `not-applicable` |
| 15 | `message` | string | Obrigatório |
| 16 | `evidence_path` | artifact-path | Vazio apenas quando a evidência está integralmente no CSV indicado por `artifact` |
| 17 | `evidence_sha256` | sha256 | Obrigatório exatamente quando `evidence_path` existir |
| 18 | `checked_at_utc` | timestamp | Obrigatório |

Chave: `(manifest_hash, validation_scope, condition_id, attempt_id, artifact,
rule)`, tratando campos nulos como ausentes no JSON canônico. Ordem: escopo,
condição, tentativa, artefato e regra. `validation_id` é o hash canônico da
chave.

As seis linhas de regra `track-status` usam `observed_value=validated`,
`blocked` ou `invalid`. A linha única `main-study-readiness` usa `go` ou `no-go`.
Um `go` só é válido com seis trilhas `validated` e todas as condições válidas.

---

## 8. Validação e relatório

`report` executa, nesta ordem:

1. validar manifesto, digests, schemas, chaves, enums, nulabilidade e ordenação;
2. validar as 30 condições e a existência de uma tentativa oficial por condição;
3. recalcular cobertura, score bruto de mutação e métricas de SFL a partir dos
   contadores detalhados;
4. derivar cada janela restrita de `full` e aplicar os cross-checks exatos da
   proposta;
5. registrar uma linha por regra em `validation-results.csv`;
6. calcular os status das seis trilhas;
7. gerar `pilot-summary.md` com unidades, ferramentas, condições, métricas,
   falhas, limitações e decisão final.

Os agregados não são persistidos em CSV separado. O resumo deve informar, por
janela e trilha:

- cobertura: somas de statements e percentual agregado;
- mutação: contagens por status, numerador, denominador e score bruto;
- SFL: melhor posição do ground truth, Top-n, EXAM e TP, FP, TN, FN, precisão,
  recall e F1;
- custo: duração descritiva e proxy determinístico da trilha.

O resumo lê apenas linhas de tentativas oficiais e válidas. Uma regra `invalid`
ou `blocked` em condição obrigatória produz `no-go`.

---

## 9. Estratégia mínima de testes

Manter dois repositórios fixture locais pequenos, um Java e um Python, com
histórico Git determinístico, arquivos de produção e testes e uma falha
conhecida.

### 9.1. Testes unitários e de contrato

Cobrir obrigatoriamente:

- validação e hash canônico do manifesto;
- rejeição de `author_date`;
- first-parent, commit raiz, merge, rename, cópia e histórico shallow;
- cutoffs de meses, limites inclusivos, datas não monotônicas e nesting;
- mapeamento arquivo-entidade e rejeição de expansão indevida;
- hash e reutilização exata do filtro;
- serialização, tipos, nulos, enums, chaves e ordem dos oito CSVs;
- outer join e zero validado da cobertura;
- fórmulas e denominadores de cobertura e mutação;
- status nativos de PIT, MutPy, Cosmic Ray e mutmut;
- fingerprint estável e duplicidade de mutantes;
- Ochiai, Tarantula, Jaccard e denominadores zero;
- `competition rank`, empates que cruzam Top-n e EXAM;
- TP, FP, TN e FN no universo `full`;
- igualdade e divergência nos três cross-checks;
- uma repetição após falha técnica e bloqueio na segunda falha;
- `go` com seis trilhas válidas e `no-go` com uma trilha bloqueada ou inválida.

### 9.2. Fixtures e saídas nativas

Cada fixture deve atravessar as cinco janelas e executar o fluxo completo
`preflight -> prepare -> run -> report`.

Depois que uma versão de ferramenta for fixada, armazenar um pequeno artefato
nativo de exemplo dessa versão com nome da ferramenta, versão, hash da
configuração, origem e SHA-256. Os normalizadores usam esses arquivos offline.
Uma saída de exemplo só muda quando a versão da ferramenta ou o contrato nativo
mudar.

### 9.3. Integração OCI

Executar ao menos um teste OCI que comprove:

- usuário sem privilégios;
- rede desabilitada;
- `UTC` e locale fixo;
- somente as montagens graváveis permitidas;
- uso da imagem pelo digest;
- preservação de logs, saída nativa e checksums;
- remoção do contêiner.

Não implementar testes de concorrência, locks, heartbeat, múltiplas revisões,
substituição de aceitação ou recuperação distribuída.

---

## 10. Marcos de implementação

| Marco | Entrega | Critério de conclusão |
|---|---|---|
| M1. Contratos | Manifesto, quatro comandos, estrutura de artefatos e schemas dos oito CSVs | Fixtures validam hash, serialização e modelo de tentativa |
| M2. `preflight` | Filas, qualificação, imagens OCI, seleção da mutação Python e manifesto qualificado | Uma família por linguagem e um defeito por família são selecionados ou o fluxo para com falha documentada |
| M3. `prepare` | Mineração, cinco escopos, alvo de mutação, inventários de cobertura, mapeamentos, filtros, 30 condições e manifesto final bloqueado | Nesting, oportunidades, proveniência, hashes e `manifest_sha256` são válidos |
| M4. `run` | Adaptadores, execuções sequenciais, artefatos nativos e três CSVs de resultados | Cada condição possui resultado oficial válido ou estado terminal que interrompe o piloto |
| M5. `report` | Cross-checks, `validation-results.csv` e `pilot-summary.md` | As seis trilhas e a decisão `go` ou `no-go` são reproduzíveis a partir dos artefatos |

Cada marco deve passar pelos testes correspondentes antes do seguinte. A
implementação termina em M5; execução em lote, estatística, dashboard e
infraestrutura distribuída permanecem fora deste plano.
