# Plano de Implementação do Piloto de Análise Temporal

## 1. Objetivo e regra de implementação

Este plano implementa a
[`Proposta do Piloto de Análise Temporal`](temporal-analysis-pilot-pt-br.md).
As regras metodológicas de seleção, janelas, métricas e decisão final são
definidas na proposta e não são redefinidas aqui.

Este documento especifica trabalho futuro. A ordem de desenvolvimento está nas
[tasks da Seção 10](#10-tasks-de-implementação); ela é diferente da ordem dos
quatro comandos. Uma entrega intermediária comprova uma parte do fluxo, mas o
aceite final mantém as 30 condições e as seis combinações obrigatórias.

A implementação segue uma única sequência:

```text
preflight -> prepare -> run -> report
```

Não serão implementadas rotas alternativas, execução concorrente, locks,
heartbeat, scheduler, banco de dados, workers, ponteiro `accepted.json`, revisões
de normalização ou execução diagnóstica automática.

### 1.1. Localização da implementação

O piloto será implementado como um pacote Python independente em
`tools/temporal-analysis/`, com `pyproject.toml`, código-fonte, testes e fixtures
próprios. O ponto de entrada de linha de comando desse pacote será
`temporal-analysis`.

O pacote não será incorporado a `tools/repository-screening/`. Essa ferramenta
permanece responsável somente pela triagem auxiliar de repositórios, enquanto
`tools/temporal-analysis/` será responsável pelo fluxo experimental
`preflight -> prepare -> run -> report` definido neste plano.

### 1.2. Regra de simplificação

Os manifestos usam JSON, e o piloto não calcula hashes para seus próprios
manifestos, CSVs, filtros, inventários, mapeamentos ou resultados. Também não
calcula IDs criptográficos. Condições usam IDs legíveis, tentativas usam somente
os números `1` e `2`, e as demais relações usam chaves compostas explícitas.

Permanecem o SHA Git de cada commit e o digest OCI de cada imagem, pois esses
valores são fornecidos pelos sistemas externos e identificam o snapshot e o
ambiente executados. A integridade interna é verificada por schemas, caminhos,
chaves, referências cruzadas e pela regra de não sobrescrever as fontes de
evidência. CSVs e resumo são projeções reconstruíveis conforme a Seção 4.4.

---

## 2. Sequência única

| Etapa | Entrada | Ação | Saída | Condição de parada |
|---|---|---|---|---|
| 1. `preflight` | Manifesto preliminar, perfis e filas aprovadas | Qualificar ferramentas, imagens e candidatos; calcular cinco escopos, inventários, alvo e filtros por candidato | `manifest.qualified.json`, `repository-qualification.csv` e evidências internas da seleção | Nenhuma família válida ou decisão humana pendente |
| 2. `prepare` | Manifesto qualificado e evidências internas | Validar e consolidar escopos, alvo, inventários e mapeamentos já qualificados; enumerar condições e bloquear o manifesto final | `manifest.locked.json`, `temporal-scopes.csv`, `tool-scope-mappings.csv` e 30 condições | Evidência ausente ou divergente; não substitui a família |
| 3. `run` | Manifesto final bloqueado | Executar sequencialmente cada condição e normalizar o resultado | Artefatos nativos, `pilot-runs.csv` e CSVs detalhados das três trilhas | Segunda falha técnica ou resultado inválido |
| 4. `report` | Último manifesto disponível e artefatos, mesmo incompletos | Validar evidências disponíveis, calcular agregados válidos e explicar bloqueios | `validation-results.csv` e `pilot-summary.md` | Sempre conclui o diagnóstico se a raiz puder ser lida e escrita |

`prepare` e `run` começam somente depois de validar as saídas obrigatórias da
etapa anterior. `report` é a exceção: pode executar após qualquer parada, sem
promover resultados incompletos a válidos. A execução não continua automaticamente
quando uma decisão humana for exigida.

### 2.1. Ordem das condições

`prepare` enumera as condições nesta ordem:

1. linguagem: `java`, depois `python`;
2. papel: `general`, depois `benchmark-defect`;
3. trilha aplicável: `coverage`, `mutation`, `sfl`;
4. janela: `full`, `3`, `6`, `9`, `12`.

Combinações não aplicáveis não são criadas. Assim, cada unidade geral recebe dez
condições e cada defeito de benchmark recebe cinco, totalizando 30.

Cada condição recebe um `condition_id` legível no formato:

```text
<language>-<role>-<track>-<tool>-<window>
```

`role` é `general` ou `benchmark-defect`; a janela usa `full`, `3m`, `6m`, `9m`
ou `12m`; e pontos no nome da ferramenta são convertidos em hífen. Exemplos:

```text
java-general-coverage-jacoco-full
python-general-coverage-coverage-py-3m
java-benchmark-defect-sfl-jaguar-12m
```

A combinação `(unit_id, track, tool, tool_version, window)` deve ser única no
manifesto final. `tool_version` permanece como campo da condição, mesmo sem fazer
parte do ID legível. Cada execução é identificada por `condition_id` e
`attempt_number`; não existe `attempt_id`. `attempt_number` só pode ser `1` ou
`2`.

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

Sem `--condition-id`, `run` executa em sequência todas as condições pendentes
até concluir a matriz ou encontrar uma falha. A primeira falha técnica também
para o comando: o operador solicita a tentativa 2 com a opção acima. Depois de
uma tentativa 2 válida, o comando sem seletor continua a matriz. Não há retry
automático nem paralelismo.

Códigos de saída: `0` para sucesso da etapa (em `report`, somente `go`), `2`
para entrada inválida ou falha terminal, `3` para decisão humana pendente e `4`
para primeira falha técnica com retry permitido. `report` retorna `2` quando o
resumo é `no-go` por falha, incompletude ou bloqueio, e `3` quando apenas a
confirmação humana impede o `go`. Sempre imprimir o caminho da evidência e a
próxima ação permitida. `--help` não depende de Docker, rede ou manifestos.

### 3.1. Responsabilidades

- `preflight` processa as filas, pede aprovação para uma correção de ambiente,
  resolve `MutPy -> Cosmic Ray -> mutmut`, constrói as imagens OCI e grava o
  manifesto qualificado;
- `prepare` consolida as saídas da qualificação usando os mesmos contratos,
  grava os dois CSVs públicos de escopo/mapeamento, enumera as 30 condições e
  produz o manifesto final bloqueado; não executa testes nem mutação;
- `run` seleciona a próxima condição pendente, executa uma tentativa em OCI,
  preserva os artefatos e normaliza imediatamente o resultado;
- `report` valida os oito datasets, deriva as janelas de `full` para os
  cross-checks, calcula os agregados e gera a decisão `go` ou `no-go`.

Todos os comandos recebem caminhos explícitos. Nenhum arquivo persistido pode
depender de um caminho absoluto do desenvolvedor.

`preflight` recebe o manifesto preliminar em JSON. `prepare` recebe
`manifest.qualified.json`. `run` exige `manifest.locked.json`, válido e com
referências consistentes. `report` aceita o preliminar, qualificado ou bloqueado;
um manifesto malformado produz diagnóstico e `no-go`, nunca execução nativa.

Exemplo de operação após criar os perfis e o manifesto preliminar:

```text
temporal-analysis pilot preflight --manifest pilot-input.json --artifacts artifacts/pilot
temporal-analysis pilot prepare --manifest artifacts/pilot/manifest.qualified.json --artifacts artifacts/pilot
temporal-analysis pilot run --manifest artifacts/pilot/manifest.locked.json --artifacts artifacts/pilot
temporal-analysis pilot report --manifest artifacts/pilot/manifest.locked.json --artifacts artifacts/pilot
```

Se `preflight` parar antes de gerar o qualificado, usar `report --manifest
pilot-input.json --artifacts artifacts/pilot`. Não criar manualmente um manifesto
bloqueado para contornar a falha.

---

## 4. Estrutura mínima de artefatos

### 4.1. Raiz do piloto

```text
<artifacts>/
  manifest.input.json
  manifest.qualified.json
  repository-qualification.csv
  manifest.locked.json
  temporal-scopes.csv
  tool-scope-mappings.csv
  pilot-runs.csv
  coverage-results.csv
  mutation-results.csv
  sfl-results.csv
  validation-results.csv
  pilot-summary.md
  decisions.json
  raw/
    preflight/
  filters/
  inventories/
  conditions/
```

`preflight` grava `manifest.qualified.json` e `repository-qualification.csv` na
raiz informada por `--artifacts`. Seus logs e artefatos nativos ficam em
`raw/preflight/` e não são alterados.

Antes de executar qualquer processo nativo, copiar o preliminar e seus perfis
para `manifest.input.json` e `raw/preflight/input/`. `decisions.json` é um
registro humano opcional; os comandos nunca aprovam decisões por conta própria.
Qualificações usam `raw/preflight/<language>/<candidate-rank>/<subject>/<stage>/attempt-<n>/`,
com `attempt.json`, `result.json`, logs e saídas nativas. `subject` tem um slug
explícito no perfil; nunca interpolar um ID nativo não validado em um caminho.

`prepare` valida o conteúdo e as referências do manifesto qualificado, preserva
o CSV e os arquivos `raw/` da qualificação, cria os dois CSVs de preparação e
incorpora ao manifesto final o alvo, os caminhos dos mapeamentos, os filtros e as
30 condições. Cada arquivo é gravado atomicamente na mesma raiz de artefatos.

Inventários e filtros aprovados permanecem nos caminhos preservados da
qualificação, ou são copiados byte a byte para `inventories/` e `filters/` antes
do bloqueio. Comparar conteúdo e referências na consolidação; não regenerar o
filtro a partir de novos parâmetros. As provas de qualificação não são promovidas
a tentativas oficiais: existem 30 condições reais adicionais, com baseline e
provas de capacidade discriminados no resumo.

As 30 condições e os caminhos do alvo de mutação ficam no manifesto final, com
referências aos inventários de operadores e oportunidades. Não são criados `execution-plan.csv`,
`mutation-targets.csv`, datasets agregados nem arquivos públicos de inventário.

### 4.2. Contrato dos manifestos

`manifest.qualified.json` contém:

- versão das filas;
- quatro unidades selecionadas, repositórios, SHAs e datas âncora;
- revisões de benchmark e listas congeladas de testes;
- caminhos de produção e testes, comandos e resultados esperados;
- versões de runtimes, dependências e ferramentas;
- ferramenta Python de mutação aprovada e operadores suportados;
- resultados internos de mineração, inventários de linhas, catálogo de todos
  os operadores nativos, alvo, oportunidades e cinco filtros por trilha;
- digests OCI, usuário, rede, locale, fuso e timeouts;
- caminhos da evidência de qualificação.

`manifest.locked.json` preserva todos esses campos, atualiza somente `stage`
de `qualified` para `locked` e acrescenta:

- `csv_contract_version`;
- por condição, os caminhos do mapeamento, do filtro e, para cobertura, do
  inventário;
- as 30 condições na ordem definida na Seção 2.1;
- `artifact_layout: single-artifacts-root`.

#### 4.2.1. Entrada inicial e contratos JSON

A task T02 entrega JSON Schemas e um exemplo para cada documento. Nesta seção,
os nomes entre crases são os nomes normativos dos campos. Todos são obrigatórios,
salvo indicação contrária; objetos rejeitam propriedades desconhecidas. Schemas
usam `manifest_schema_version=1`; o contrato CSV desta revisão é `2`.

| Documento | Campos e tipos |
|---|---|
| Preliminar | `manifest_schema_version`: inteiro `1`; `stage`: `preliminary`; `queue_version`: `1`; `project_profiles`: array de seis caminhos relativos ao diretório do preliminar, na ordem Java Csv/Jsoup/Codec e Python tornado/luigi/scrapy; `screening`: objeto abaixo |
| `screening` | `minimum_age_months`: `24` (idade estritamente maior); `maximum_inactivity_months`: `6`; `minimum_collected_tests`: `100`. A linguagem principal e licença aberta são verificadas com evidências da triagem auxiliar e do checkout; cada perfil informa as raízes de produção e testes |
| Qualificado | `manifest_schema_version`, `stage=qualified`, `queue_version`, `screening`, `input_path`: artifact-path; `units`: quatro objetos Unit; `tool_profiles`: perfis resolvidos; `qualification_path`: artifact-path; `prepared_units`: quatro objetos PreparedUnit |
| Bloqueado | Todos os campos do qualificado, com `stage=locked`; `csv_contract_version=2`, `artifact_layout=single-artifacts-root`, `conditions`: 30 objetos Condition |
| Unit | `unit_id`, `language`, `role`, `repository_family_id`, `repository_url`, `anchor_sha`, `anchor_committer_date_utc`, `production_roots`, `test_roots`, `excluded_paths`, `test_inventory_path`, `environment_id`; no papel benchmark, também `benchmark`, `benchmark_revision`, `bug_id`, `fixed_sha`, `checkout_provenance_path`, `ground_truth_path`; esses últimos campos são proibidos no papel geral |
| PreparedUnit | `unit_id`, `scopes_path`, `mapping_path`, `evidence_path`; no papel geral, `coverage_inventory_path`, `operator_catalog_path`, `mutation_opportunities_path`, `mutation_target_paths`; no benchmark, `entity_inventory_path` e `ground_truth_path` |
| Condition | `condition_id`, `unit_id`, `language`, `role`, `track`, `tool`, `tool_version`, `window`, `environment_id`, `tool_profile_id`, `mapping_path`, `filter_config_path`, `command`: objeto Command; `inventory_path`: obrigatório para cobertura/SFL e ausente para mutação |
| Command | `argv`: array não vazio de strings, sem shell implícito; `cwd`: repo-path ou valor reservado `repo-root`; `env`: mapa de strings com nomes explicitamente permitidos no perfil; `timeout_seconds`: inteiro positivo; `expected_exit_codes`: array de inteiros; `expected_artifacts`: array de caminhos relativos à pasta de saída da tentativa |

Enums, SHAs, datas e caminhos seguem os tipos da Seção 7. IDs são strings
legíveis e únicas na raiz. Definir `unit_id=<language>-<role>` e
`environment_id`/`tool_profile_id` como slugs declarados no perfil. Os arrays
de arquivos são conjuntos sem duplicatas, ordenados lexicograficamente.
Campos de caminho internos são artifact-path; raízes de produção/testes e
`mutation_target_paths` são repo-path. Os objetos não armazenam o conteúdo de
um arquivo como caminho nem dependem de caminhos absolutos do host.

Exemplo estrutural de preliminar; os seis perfis referenciados são entregues
pelas tasks de integração, com versões e comandos realmente verificados:

```json
{
  "manifest_schema_version": 1,
  "stage": "preliminary",
  "queue_version": 1,
  "screening": {
    "minimum_age_months": 24,
    "maximum_inactivity_months": 6,
    "minimum_collected_tests": 100
  },
  "project_profiles": [
    "profiles/java-csv.json",
    "profiles/java-jsoup.json",
    "profiles/java-codec.json",
    "profiles/python-tornado.json",
    "profiles/python-luigi.json",
    "profiles/python-scrapy.json"
  ]
}
```

O exemplo não afirma que esses perfis ou ferramentas já foram implementados.
O pacote entregue deve incluir o preliminar e perfis utilizáveis, sem `latest`,
intervalos de versão ou placeholders. Os candidatos não alcançados podem ter
receitas declaradas sem evidência de qualificação; não inventar sua aprovação.
Se um perfil não puder ser resolvido, registrar falha e seguir a fila, conforme
as regras de correção, em vez de omiti-lo do preliminar.

No qualificado e bloqueado, `environments` é também obrigatório: array dos
objetos `environment` resolvidos, com digests, referenciados pelas unidades e
condições. `tool_profiles` incorpora os perfis de ferramenta resolvidos abaixo.
As regras de correlação entre linguagem, papel, trilha e ferramenta fazem parte
do schema semântico, além da validação estrutural JSON.

#### 4.2.2. Perfis de projeto e ferramenta

O perfil de projeto contém `profile_id`, `language`, `repository_family_id`,
`repository_url`, `benchmark`, `production_roots`, `test_roots`, `excluded_paths`,
`environment`, `tools` e `benchmark_commands`. `environment` contém
`environment_id`, `runtime=docker`, `image_recipe_path`, `runtime_versions`
(mapa nome/versão), `dependencies_path`, `user`, `locale=C.UTF-8`,
`timezone=UTC`, `network=none` e, quando exigido pela suíte nativa, `sysctls`.
O único ajuste permitido no piloto é
`net.ipv4.ip_unprivileged_port_start=1024`, registrado no perfil e aplicado
pelo executor; após a construção, acrescentar `image_digest`.
Receitas e declarações de dependência fazem parte do pacote. A execução OCI usa
Linux; o README explica o requisito de Docker com contêineres Linux no host.

Cada item de `tools` contém `tool_profile_id`, `tool`, `tool_version`,
`track`, `install_command`, `baseline_command`, `restricted_probe_command`,
`run_command`, `native_format`, `native_schema_path`, `filter_contract`,
`status_mapping`, `evidence_paths`. Os comandos seguem Command; caminhos de
receitas e schemas são relativos ao perfil e são copiados para a raiz na
qualificação. `filter_contract` contém `native_entity_type`, `application_stage`
(`instrumentation`, `collection` ou `mutation-generation`), `serialization`,
`argument_binding` e `observability_check`, todos com significado documentado
por ferramenta. `status_mapping` é um mapa de token nativo para status canônico;
fora de mutação é vazio. `evidence_paths` é vazio até a prova real.

Em mutação, acrescentar `enumerate_command`, `operator_catalog_path` e
`mutant_timeout_seconds`. O catálogo enumera todas as famílias e operadores
nativos da versão, inclusive os sem oportunidade. Não restringir a operadores
padrão ou a uma taxonomia comum entre linguagens. `benchmark_commands` contém
os comandos de listagem de defeitos, checkout defeituoso/corrigido, extração do
patch e coleta/execução dos testes, e é resolvido pelo adaptador do benchmark.

Versões, runtimes e timeouts não são escolhidos dinamicamente por `run`.
As tasks de integração registram uma combinação compatível e uma prova pequena
antes de entregar o perfil. Uma correção posterior precisa da decisão da
Seção 4.2.3 e produz nova evidência. Descobrir que uma ferramenta não cumpre o
contrato é resultado de viabilidade; o agente não pode substituí-la por outro
coletor, alterar a suíte ou enfraquecer a restrição para concluir a task.

`argv` pode usar somente os tokens literais `{repo}`, `{output}` e `{filter}`,
substituídos por caminhos dentro do contêiner, sem avaliação de shell. O filtro
e outros insumos são montados somente para leitura. O perfil declara como
vincular o arquivo materializado à opção nativa; se a ferramenta aceitar apenas
uma lista em argumento, o executor lê o arquivo e passa exatamente seu conteúdo,
sem recalcular entidades. Guardar a linha de comando efetiva no recibo.

#### 4.2.3. Decisões humanas

Ao precisar de uma correção, preservar a tentativa e emitir uma solicitação
JSON com `decision_id`, `kind=environment-correction`, objeto afetado, motivo,
comandos propostos e caminho do perfil corrigido. Retornar código `3`, sem
esperar indefinidamente por entrada no terminal. A pessoa registra em
`decisions.json` um array de objetos com `decision_id`, `decision` (`approve`
ou `reject`), `approved_by`, `decided_at_utc` e `request_path`. Na retomada,
validar a correspondência exata à solicitação e copiar a decisão para a evidência
imutável antes de aplicar a única correção permitida. Uma rejeição encerra a
etapa do candidato e continua a fila aplicável. Sem resposta, continuar parado.

`report` emite solicitação `kind=pilot-go` somente após todas as regras técnicas
passarem. Sua aprovação é registrada no mesmo formato. Cada `decision_id` é um
slug legível único na raiz. O JSON de solicitação possui schema próprio e inclui
`manifest_path` e `evidence_paths`; a solicitação de `go` não contém comandos.
Uma aprovação nunca transforma evidência incompleta ou inválida em `go`.
Rejeição de `pilot-go` mantém `no-go` com motivo `human-confirmation-rejected`
e código `2`; não criar outra solicitação idêntica em cada chamada de `report`.
Solicitações e decisões existentes são reutilizadas enquanto suas entradas
permanecerem as mesmas.

Os manifestos são JSON UTF-8. A leitura rejeita JSON malformado, chaves
duplicadas, tipos incompatíveis e campos desconhecidos. A ordem dos arrays é
preservada; a ordem das chaves dos objetos não possui significado.

O manifesto final não pode conter campo não resolvido. Qualquer alteração após
o início de `run` invalida os resultados já produzidos. O piloto não calcula um
hash para detectar essa alteração; a preservação depende da política de não
editar nem sobrescrever o manifesto bloqueado.

Ao retomar, comparar o preliminar/perfis recebidos com as cópias preservadas.
Uma alteração não aprovada é recusada. Provas anteriores só podem ser reutilizadas
quando SHA, versões, imagem, suíte, operadores e configuração efetiva coincidirem.
Uma correção de ambiente invalida a reutilização das provas que dependam do
ambiente anterior; requalificá-las com nova evidência dentro do limite de duas
tentativas por etapa, ou reprovar o candidato quando esse limite se esgotar.
Alteração do manifesto bloqueado exige uma nova raiz e qualificação, conforme a
proposta; não editar resultados oficiais para aproveitar a execução antiga.

### 4.3. Pasta da condição

```text
conditions/<condition-id>/
  attempts/
    attempt-1/
      attempt.json
      result.json
      stdout.log
      stderr.log
      raw/
    attempt-2/
      ...
```

`attempt.json` é gravado antes da execução e não muda. Ele contém
`condition_id`, número da tentativa, caminhos do manifesto, mapeamento, filtro e
configuração, comando, imagem, timeout, ambiente e caminhos esperados.

Campos normativos: `condition_id`, `attempt_number`, `manifest_path`,
`mapping_path`, `filter_config_path`, `tool_profile_id`, `command` (Command),
`image_digest`, `container_name`, `recorded_at_utc`. O nome do contêiner é
legível e único na raiz. O perfil e o comando resolvidos identificam ambiente,
timeout e saídas; não existe outro arquivo genérico de configuração obrigatório.

`result.json` contém `condition_id`, `attempt_number`, `result_status`,
`reason_code`, `message`, `started_at_utc`, `completed_at_utc`,
`execution_duration_seconds`, `native_exit_code`, `raw_artifact_paths` e
`retry_reason`. Os campos temporais e de saída nativa são nulos se não houver
evidência recuperável; `retry_reason` é não nulo somente na tentativa 2.
`raw_artifact_paths` pode ser vazio em falha anterior ao processo nativo.

Provas de qualificação usam o mesmo envelope de execução com `qualification_key`
no lugar de `condition_id`; a chave contém linguagem, rank, sujeito e etapa.
Os schemas distinguem esses dois casos e não geram uma condição oficial para
uma prova.

`result.json` é gravado ao final e possui um destes status:

- `completed`: a ferramenta concluiu e o resultado foi normalizado;
- `failed-technical`: infraestrutura, interrupção ou timeout impediu a
  conclusão;
- `failed-tool`: build, teste ou ferramenta terminou sem produzir um resultado
  nativo válido;
- `invalid`: artefato, mapeamento, normalização ou regra obrigatória é inválido.

Um resultado de qualidade desfavorável, mas corretamente produzido, é
`completed`; ele não autoriza repetição.

O normalizador lê somente os caminhos de saída esperados registrados em
`attempt.json`. Arquivo obrigatório ausente, formato nativo inválido ou caminho
fora da pasta da tentativa invalida o resultado. O piloto preserva os arquivos,
mas não calcula checksums.

Exceção de proveniência para SFL: linhas fora da janela referenciam o artefato
da tentativa oficial `full` que define o universo. Esse caminho deve ser uma
referência validada à condição `full` da mesma unidade, nunca uma busca livre
por arquivos ou uma saída de outro experimento.

O primeiro resultado `completed` e posteriormente validado é o resultado
oficial. A tentativa 2 só é permitida após `failed-technical` na tentativa 1.
Uma segunda falha técnica bloqueia a condição. `failed-tool`, `invalid` ou uma
anomalia interrompem o fluxo e exigem decisão humana.

### 4.4. Escrita e retomada

Cada arquivo é gravado em arquivo temporário dentro da pasta de destino,
sincronizado e renomeado atomicamente. Um comando repetido:

- reutiliza uma saída completa cuja estrutura e referências sejam válidas;
- conclui a gravação de CSVs a partir de artefatos nativos já preservados;
- nunca executa novamente uma ferramenta depois de um resultado `completed`;
- nunca sobrescreve uma tentativa ou artefato nativo.

São imutáveis os manifestos preservados, perfis copiados, inventários, filtros,
solicitações/decisões copiadas, `attempt.json`, `result.json` e saídas nativas.
Os oito CSVs consolidados e `pilot-summary.md` são projeções reconstruíveis:
podem ser substituídos atomicamente a partir dessas fontes, sem append parcial
nem edição manual. Uma reconstrução preserva os timestamps das evidências;
`checked_at_utc` pode mudar a cada validação, sem mudar a decisão para a mesma
evidência e registro humano. `decisions.json` é entrada humana, não uma projeção.

O executor preserva um recibo `native-exit.json` com comando, início, fim,
código de saída e caminhos de saída, gravado ao encerrar o processo nativo.
O recibo não substitui o resultado normalizado. Retomada de uma tentativa:

| Evidência encontrada | Ação permitida |
|---|---|
| `result.json` completo | Reconstruir CSVs se necessário; nunca reexecutar |
| Sem `result.json`, com recibo completo e saídas esperadas | Normalizar as saídas preservadas e gravar o resultado uma vez |
| Sem resultado e contêiner ainda ativo | Parar com diagnóstico e código `3`; não iniciar outro processo ou consumir tentativa 2 |
| Sem resultado, contêiner encerrado/ausente e sem recibo recuperável | Preservar saídas parciais e selar `failed-technical`; permitir tentativa 2 somente se era a primeira |
| Recibo ou saídas com estrutura inválida | Selar `invalid` e interromper, sem reexecutar a ferramenta |

O executor finaliza e remove seu contêiner ao concluir ou atingir timeout.
Após interrupção do controlador, a retomada identifica o contêiner pelo nome
registrado; não infere conclusão pela mera existência de um relatório. Testar
interrupção antes/depois do recibo e entre `result.json` e consolidação CSV.
Essa recuperação local não implementa locks, monitoramento ou coordenação
distribuída. O operador deve usar um único processo por raiz de artefatos.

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
4. `normalize`: converter os artefatos nativos esperados para o schema da
   trilha;
5. `derive-from-full`: criar a visualização restrita usada somente no
   cross-check.

Contratos de entrada e saída, sem impor hierarquia de classes:

| Operação | Entrada | Saída e efeito |
|---|---|---|
| `qualify` | Unidade candidata, perfil resolvido, pasta de evidência | Resultado de capacidade, IDs/classificação dos testes e caminhos de artefatos; pode executar provas nativas |
| `map` | Inventário da unidade, arquivos da janela, catálogo/alvo quando mutação | Linhas de mapeamento e arquivo de filtro materializado; não executa a suíte |
| `execute` | Condition, `attempt.json` e pasta da tentativa | Logs, artefatos e recibo nativo; não decide `go` |
| `normalize` | Perfil fixado, inventários, mapeamento e caminhos esperados da tentativa | Registros detalhados tipados; não invoca ferramenta nem consulta a rede |
| `derive-from-full` | Resultado oficial `full`, escopo e inventários congelados | Registros esperados da janela, em memória, para comparação; nunca cria uma tentativa real |

`qualify` recebe uma configuração de prova, ainda sem Condition oficial.
As demais operações usam objetos já resolvidos; leitura de CLI e escrita dos
CSVs ficam no coordenador. Funções puras de inventário, mineração, métricas e
seleção do alvo são compartilhadas, sem duplicação entre qualificação e execução.

Todo adaptador deve:

- receber a condição completa do manifesto em execução oficial, ou a
  configuração de prova na qualificação;
- rejeitar campos ou versões desconhecidos;
- usar diretamente o arquivo de filtro registrado na condição, sem regenerá-lo;
- rejeitar entidades de produção fora do mapeamento;
- emitir ordem determinística;
- preservar token nativo e status canônico;
- manter uma linha rastreável ao artefato nativo e à tentativa.

### 6.2. Cobertura: JaCoCo e coverage.py

Durante `preflight`, o adaptador cria um inventário interno dos arquivos e
linhas executáveis elegíveis. O caminho do inventário entra na condição
referenciada por `attempt.json`. Após a execução, o normalizador agrega entidades nativas por
arquivo e faz um outer join com o inventário.

Na qualificação Python, uma pré-análise `analysis-only` do coverage.py fixado
precede a construção final dos escopos do candidato. Ela recebe todos os `.py`
alcançados pelas raízes e exclusões então vigentes e pode acrescentar ao perfil
somente caminhos cuja união nativa `executed_lines ∪ missing_lines` seja vazia.
O relatório nativo, a lista candidata e a lista final de exclusões ficam como
evidência. Em seguida T06 é reaplicada ao perfil final. O componente genérico de
T06 continua independente de coverage.py; essa ordenação pertence à
qualificação concreta e não usa os resultados cobertos de T10.

Um arquivo elegível ausente do relatório recebe `report_status=validated-zero`
somente após validar conclusão, filtro, mapeamento, estrutura do relatório e o
comportamento da versão fixada. Um arquivo sem linhas executáveis recebe
`not-applicable`. Uma entidade presente apenas no relatório invalida a
condição.

O inventário JSON contém `unit_id`, `anchor_sha`, `tool`, `tool_version`,
`raw_artifact_path` e `files`, array ordenado de objetos com `source_path`,
`eligible_line_numbers`, `covered_line_numbers` e `excluded_line_numbers`.
Os conjuntos de linhas são inteiros positivos ordenados sem duplicatas. A análise
nativa fornece o denominador; não introduzir um parser próprio de statements.
No JaCoCo, reconciliar por arquivo-fonte e tratar uma linha parcialmente coberta
como coberta; em coverage.py, usar a análise nativa com exclusões congeladas.
Uma linha coberta deve pertencer ao conjunto elegível.

Branches são normalizados quando disponíveis. `eligible_lines=0` produz
percentual de linhas vazio e `report_status=not-applicable`. Um denominador de
branches igual a zero esvazia somente `branch_coverage`, sem mudar o status do
arquivo quando existem linhas elegíveis.

### 6.3. Mutação: PIT, MutPy, Cosmic Ray e mutmut

`preflight` aplica o mesmo contrato aos candidatos Python e para na primeira
aprovação completa. O adaptador selecionado é gravado no manifesto antes de
`prepare`.

O catálogo contém `tool`, `tool_version`, `families` (cada uma com `native_name`
e lista completa `operators`) e `evidence_path`. O inventário de oportunidades
contém, por transformação, `source_path`, `line_number`, `operator_family`,
`operator_native`, `native_mutant_key`, `covered_by_baseline` e `evidence_path`.
Famílias sem oportunidade coberta ficam registradas com `status=not-applicable`
e `reason` no catálogo, sem desaparecer da configuração. A enumeração e a seleção
seguem a proposta, incluindo o grupo apenas `full` e a interseção alvo/janela.

O alvo determinado pela proposta fica no manifesto e as oportunidades dos
operadores são referenciadas por seus inventários. O adaptador executa todos os mutantes elegíveis, sem
amostragem. O mesmo mutante é identificado entre janelas pela chave composta:

```text
(language, anchor_sha, source_path, line_number,
 operator_native, native_mutant_key)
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

A tabela é o contrato de normalização a verificar contra a versão fixada, não
evidência de que qualquer versão está suportada. As tasks dos adaptadores devem
preservar exemplos nativos e confirmar todos os tokens. Uma versão com outros
tokens exige um mapeamento documentado no perfil e revisão deste contrato antes
do congelamento. Não classificar token desconhecido por aproximação textual.
Preservar componentes estruturais ou o diff canônico da chave, com normalização
LF, caminhos relativos e sem cabeçalhos voláteis; demonstrar estabilidade usando
o mesmo mutante na enumeração do alvo completo e em uma prova restrita.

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

Os inventários JSON internos de SFL contêm: testes (`test_id`, `outcome`,
`raw_artifact_path`), entidades (`source_path`, `line_number`) e ground truth
(`source_path`, `line_number`, `patch_path`, `buggy_sha`, `fixed_sha`). A origem
dos números de linha é sempre a revisão defeituosa. O baseline da qualificação
comprova que o coletor pode enumerar inclusive entidades não cobertas; o `full`
oficial congela o universo definitivo e deve coincidir com esse inventário.
Um coletor que exporte apenas ranking, sem contagens por entidade e evidência
dos testes, não satisfaz o contrato. Não usar outra ferramenta para substituir
Jaguar ou CharmFL silenciosamente.

### 6.5. Provas mínimas da qualificação

Para cada candidato alcançado, executar apenas as provas necessárias:

| Trilha | Baseline | Prova de restrição |
|---|---|---|
| Cobertura | Suíte original completa com relatório `full` e inventário de linhas | Suíte completa com filtro do menor arquivo coberto presente em 3 meses; observar que outros arquivos de produção não foram coletados |
| Mutação | Enumerar catálogo e oportunidades no snapshot e construir o alvo | Executar todos os operadores nativos sobre o menor arquivo selecionado de 3 meses; exigir saída completa e filtro real; comparar identidades com a enumeração do alvo completo |
| SFL | Suíte completa defeituosa, confirmação na corrigida e espectro `full` defeituoso | Na defeituosa, repetir a suíte congelada com filtro do menor arquivo com entidade executável em 3 meses, preservando os mesmos resultados de testes |

Provas usam snapshots e imagens que serão congelados, não alterações no código.
O perfil documenta como comprovar a aplicação do filtro pela configuração
efetiva e pela evidência nativa; ausência em relatório filtrado, isoladamente,
não é prova. Além disso, materializar e validar estaticamente os filtros das
cinco janelas e a diferenciação em relação a `full` antes de selecionar a família.
As provas não validam o piloto inteiro nem dispensam seus cross-checks oficiais.

---

## 7. Contrato dos oito CSVs

### 7.1. Regras comuns

Todos os arquivos usam `csv_contract_version: 2` no manifesto bloqueado. Uma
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
| `git-sha` | SHA completo do objeto Git |
| `repo-path` | Caminho relativo à raiz do repositório congelado |
| `artifact-path` | Caminho relativo à raiz informada por `--artifacts` |

Caminhos usam `/` e não podem conter caminho absoluto, prefixo de drive,
esquema URI, barra invertida, segmento vazio, `.` ou `..`. A resolução, inclusive
de links simbólicos existentes, deve permanecer na raiz indicada. URLs e
comandos não são campos de caminho.

Em todas as tabelas, `obrigatório` significa nunca nulo. Uma condição escrita na
coluna Nulabilidade é a única situação em que o campo pode ficar vazio.

Os CSVs não armazenam hash do manifesto. Todos pertencem à única raiz informada
por `--artifacts`. Resultados oficiais referenciam `manifest.locked.json`;
qualificação e diagnóstico antecipado usam o manifesto disponível e as evidências
do estágio, sem exigir um bloqueado inexistente. CSVs ainda sem registros podem
ser gerados apenas com o cabeçalho. Ausência de registros oficiais impede `go`.

### 7.2. `repository-qualification.csv`

Granularidade: uma linha por candidato, objeto qualificado, etapa e tentativa de
qualificação.

| # | Coluna | Tipo | Nulabilidade e valores permitidos |
|---:|---|---|---|
| 1 | `language` | enum | Obrigatório: `java`, `python` |
| 2 | `candidate_rank` | int positive | Obrigatório |
| 3 | `repository_family_id` | string | Obrigatório |
| 4 | `repository_url` | string | Obrigatório; URL, não caminho |
| 5 | `benchmark` | enum | Obrigatório: `defects4j`, `bugsinpy` |
| 6 | `qualification_subject` | string | Obrigatório; `general`, ferramenta ou ID do defeito |
| 7 | `benchmark_bug_id` | string | Vazio fora da qualificação de defeito |
| 8 | `stage` | enum | Obrigatório: `screening-recheck`, `build`, `history-scopes`, `tests`, `coverage`, `mutation-capability`, `python-mutation-tool`, `benchmark-reproduce`, `sfl-spectrum`, `scope-mapping`, `queue-disposition` |
| 9 | `attempt_number` | int nonnegative | Obrigatório; `0` para disposition, `1` ou `2` para etapa executada |
| 10 | `status` | enum | Obrigatório: `passed`, `failed`, `selected`, `not-reached`, `blocked`, `pending-decision` |
| 11 | `failure_code` | string | Obrigatório quando `failed`, `blocked` ou `pending-decision`; vazio nos demais |
| 12 | `message` | string | Obrigatório |
| 13 | `evidence_path` | artifact-path | Vazio apenas quando nenhuma etapa foi executada |
| 14 | `image_digest` | string | Vazio antes da construção da imagem; digest OCI imutável nos demais casos |
| 15 | `checked_at_utc` | timestamp | Obrigatório |

Chave: `(language, candidate_rank, qualification_subject, stage,
attempt_number)`. Ordem: linguagem, rank, sujeito, ordem declarada dos estágios
e tentativa.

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
| 1 | `condition_id` | string | Obrigatório; ID legível definido na Seção 2.1 |
| 2 | `unit_id` | string | Obrigatório |
| 3 | `language` | enum | Obrigatório: `java`, `python` |
| 4 | `track` | enum | Obrigatório: `coverage`, `mutation`, `sfl` |
| 5 | `tool` | enum | Obrigatório: `jacoco`, `coverage.py`, `pit`, `mutpy`, `cosmic-ray`, `mutmut`, `jaguar`, `charmfl` |
| 6 | `tool_version` | string | Obrigatório |
| 7 | `window` | enum | Obrigatório: `full`, `3`, `6`, `9`, `12` |
| 8 | `source_path` | repo-path | Obrigatório |
| 9 | `track_scope_status` | enum | Obrigatório: `applicable`, `not-applicable` |
| 10 | `native_entity_type` | string | Obrigatório para `mapped`; vazio em `not-applicable`; em `failed`, vazio se nenhuma entidade pôde ser identificada |
| 11 | `native_entity` | string | Mesma nulabilidade de `native_entity_type` |
| 12 | `mapping_relationship` | enum | `direct` ou `derived` para `mapped`; vazio nos demais |
| 13 | `mapping_status` | enum | Obrigatório: `mapped`, `not-applicable`, `failed` |
| 14 | `mapping_reason` | string | Vazio somente quando `mapping_status=mapped` |
| 15 | `provenance` | string | Obrigatório para `mapped` com relação `derived`; vazio nos demais |
| 16 | `filter_config_path` | artifact-path | Obrigatório para `mapped`; vazio para `not-applicable` ou `failed` |

Chave: `(condition_id, source_path, native_entity_type, native_entity)`; para
`not-applicable` ou falha sem entidade, existe uma única linha por condição e
caminho. Tipo e entidade ficam ambos preenchidos ou ambos vazios. `mapped` e
`failed` exigem `track_scope_status=applicable`; `not-applicable` exige ambos os
status iguais a `not-applicable`. Ordem: condição, caminho, tipo e entidade.

### 7.5. `pilot-runs.csv`

Granularidade: uma linha por tentativa executada.

| # | Coluna | Tipo | Nulabilidade e valores permitidos |
|---:|---|---|---|
| 1 | `condition_id` | string | Obrigatório |
| 2 | `unit_id` | string | Obrigatório |
| 3 | `language` | enum | Obrigatório: `java`, `python` |
| 4 | `track` | enum | Obrigatório: `coverage`, `mutation`, `sfl` |
| 5 | `tool` | enum | Mesmos valores de `tool-scope-mappings.csv` |
| 6 | `tool_version` | string | Obrigatório |
| 7 | `window` | enum | Obrigatório: `full`, `3`, `6`, `9`, `12` |
| 8 | `attempt_number` | int positive | Obrigatório: `1` ou `2` |
| 9 | `result_status` | enum | Obrigatório: `completed`, `failed-technical`, `failed-tool`, `invalid` |
| 10 | `retry_reason` | string | Obrigatório na tentativa 2; vazio na tentativa 1 |
| 11 | `started_at_utc` | timestamp | Vazio se o processo nativo não iniciou ou seu início não puder ser recuperado |
| 12 | `completed_at_utc` | timestamp | Vazio se o processo nativo não iniciou ou seu fim não puder ser recuperado |
| 13 | `execution_duration_seconds` | decimal | Vazio quando início ou fim nativo não forem recuperáveis; não negativo nos demais casos |
| 14 | `native_exit_code` | int | Vazio se nenhum processo nativo iniciou |
| 15 | `result_path` | artifact-path | Obrigatório; aponta para `result.json` |

Chave: `(condition_id, attempt_number)`. Ordem: ordem das condições e número da
tentativa. O resultado usado pelo relatório é a primeira tentativa `completed`
que passe pelas validações obrigatórias.

`completed` exige início, fim, duração, código de saída e artefatos válidos.
Os timestamps medem o comando nativo, não a gravação do resultado pelo host.

### 7.6. `coverage-results.csv`

Granularidade: uma linha por arquivo do inventário interno e condição de
cobertura.

| # | Coluna | Tipo | Nulabilidade e valores permitidos |
|---:|---|---|---|
| 1 | `condition_id` | string | Obrigatório |
| 2 | `attempt_number` | int positive | Obrigatório; tentativa usada neste resultado |
| 3 | `unit_id` | string | Obrigatório |
| 4 | `language` | enum | Obrigatório: `java`, `python` |
| 5 | `tool` | enum | Obrigatório: `jacoco`, `coverage.py` |
| 6 | `tool_version` | string | Obrigatório |
| 7 | `anchor_sha` | git-sha | Obrigatório |
| 8 | `window` | enum | Obrigatório: `full`, `3`, `6`, `9`, `12` |
| 9 | `source_path` | repo-path | Obrigatório |
| 10 | `report_status` | enum | Obrigatório: `reported`, `validated-zero`, `not-applicable` |
| 11 | `eligible_lines` | int nonnegative | Obrigatório |
| 12 | `covered_lines` | int nonnegative | Obrigatório |
| 13 | `missed_lines` | int nonnegative | Obrigatório |
| 14 | `line_coverage` | decimal | Vazio somente quando `eligible_lines=0`; intervalo `[0,1]` |
| 15 | `eligible_branches` | int nonnegative | Vazio quando a ferramenta não fornecer branches |
| 16 | `covered_branches` | int nonnegative | Mesma nulabilidade de `eligible_branches` |
| 17 | `missed_branches` | int nonnegative | Mesma nulabilidade de `eligible_branches` |
| 18 | `branch_coverage` | decimal | Vazio quando branches não forem fornecidos ou o denominador for zero; intervalo `[0,1]` |
| 19 | `validation_status` | enum | Obrigatório: `valid`, `invalid` |
| 20 | `raw_artifact_path` | artifact-path | Obrigatório |

Chave: `(condition_id, source_path)`. Ordem: condição e caminho.
`covered + missed = eligible` para linhas executáveis e, quando aplicável, branches.

### 7.7. `mutation-results.csv`

Granularidade: uma linha por mutante e condição real.

| # | Coluna | Tipo | Nulabilidade e valores permitidos |
|---:|---|---|---|
| 1 | `condition_id` | string | Obrigatório |
| 2 | `attempt_number` | int positive | Obrigatório; tentativa usada neste resultado |
| 3 | `unit_id` | string | Obrigatório |
| 4 | `language` | enum | Obrigatório: `java`, `python` |
| 5 | `tool` | enum | Obrigatório: `pit`, `mutpy`, `cosmic-ray`, `mutmut` |
| 6 | `tool_version` | string | Obrigatório |
| 7 | `anchor_sha` | git-sha | Obrigatório |
| 8 | `window` | enum | Obrigatório: `full`, `3`, `6`, `9`, `12` |
| 9 | `native_mutant_key` | string | Obrigatório; chave estrutural estável fornecida ou construída pelo adaptador |
| 10 | `source_path` | repo-path | Obrigatório |
| 11 | `line_number` | int positive | Obrigatório |
| 12 | `operator_family` | string | Obrigatório; família declarada no manifesto |
| 13 | `operator_native` | string | Obrigatório |
| 14 | `native_status` | string | Vazio somente para status criado pelo adaptador |
| 15 | `canonical_status` | enum | Obrigatório: `killed`, `survived`, `uncovered`, `timeout`, `invalid`, `error`, `excluded` |
| 16 | `status_source` | enum | Obrigatório: `native`, `coverage-derived`, `adapter` |
| 17 | `status_detail` | string | Obrigatório |
| 18 | `raw_artifact_path` | artifact-path | Obrigatório |

Chave: `(condition_id, source_path, line_number, operator_native,
native_mutant_key)`. Ordem: condição, caminho, linha, operador nativo e chave
nativa. A identidade estrutural usada para comparar janelas é `(language,
anchor_sha, source_path, line_number, operator_native, native_mutant_key)`.

### 7.8. `sfl-results.csv`

Granularidade: uma linha por fórmula, entidade do universo `full` e condição de
SFL.

| # | Coluna | Tipo | Nulabilidade e valores permitidos |
|---:|---|---|---|
| 1 | `condition_id` | string | Obrigatório |
| 2 | `attempt_number` | int positive | Obrigatório; tentativa usada neste resultado |
| 3 | `unit_id` | string | Obrigatório |
| 4 | `bug_id` | string | Obrigatório |
| 5 | `language` | enum | Obrigatório: `java`, `python` |
| 6 | `collector_tool` | enum | Obrigatório: `jaguar`, `charmfl` |
| 7 | `collector_tool_version` | string | Obrigatório |
| 8 | `formula` | enum | Obrigatório: `ochiai`, `tarantula`, `jaccard` |
| 9 | `window` | enum | Obrigatório: `full`, `3`, `6`, `9`, `12` |
| 10 | `source_path` | repo-path | Obrigatório |
| 11 | `line_number` | int positive | Obrigatório |
| 12 | `in_scope` | bool | Obrigatório |
| 13 | `instrumented` | bool | Obrigatório; `false` fora do escopo |
| 14 | `ranked` | bool | Obrigatório; `false` fora do escopo |
| 15 | `ef` | int nonnegative | Vazio fora do escopo; obrigatório nos demais |
| 16 | `ep` | int nonnegative | Mesma nulabilidade de `ef` |
| 17 | `nf` | int nonnegative | Mesma nulabilidade de `ef` |
| 18 | `np` | int nonnegative | Mesma nulabilidade de `ef` |
| 19 | `suspiciousness` | decimal | Vazio fora do escopo; intervalo `[0,1]` |
| 20 | `window_rank` | int positive | Vazio quando `ranked=false` |
| 21 | `tie_size` | int positive | Vazio quando `ranked=false` |
| 22 | `is_ground_truth` | bool | Obrigatório |
| 23 | `is_in_top_5` | bool | Obrigatório; `false` quando `ranked=false` |
| 24 | `is_in_top_10` | bool | Obrigatório; `false` quando `ranked=false` |
| 25 | `is_in_top_20` | bool | Obrigatório; `false` quando `ranked=false` |
| 26 | `is_in_top_30` | bool | Obrigatório; `false` quando `ranked=false` |
| 27 | `exam_numerator` | int positive | `window_rank` desta entidade de ground truth; vazio nas linhas que não são ground truth ou estão fora do escopo |
| 28 | `exam_denominator` | int positive | Quantidade ranqueável em `full`; vazio quando `exam_numerator` estiver vazio |
| 29 | `exam` | decimal | Razão dos dois campos anteriores; vazio nas mesmas condições |
| 30 | `raw_artifact_path` | artifact-path | Obrigatório; fora do escopo, referencia o artefato oficial `full` que define a entidade |

Chave: `(condition_id, formula, source_path, line_number)`. Ordem: condição,
fórmula na ordem Ochiai, Tarantula e Jaccard, caminho e linha. TP, FP, TN, FN,
precisão, recall e F1 são calculados no resumo a partir de `is_ground_truth` e
de cada campo Top-n.

### 7.9. `validation-results.csv`

Granularidade: uma linha por regra validada e objeto de validação.

| # | Coluna | Tipo | Nulabilidade e valores permitidos |
|---:|---|---|---|
| 1 | `validation_scope` | enum | Obrigatório: `manifest`, `dataset`, `condition`, `track`, `pilot` |
| 2 | `condition_id` | string | Obrigatório somente para escopo `condition` |
| 3 | `attempt_number` | int positive | Obrigatório quando a regra validar uma tentativa |
| 4 | `unit_id` | string | Obrigatório em `condition`; em `track`, vazio somente se a unidade ainda não foi selecionada; nos demais, vazio quando não aplicável |
| 5 | `language` | enum | `java` ou `python`; obrigatório em `condition` e `track`; vazio nos demais quando não aplicável |
| 6 | `track` | enum | `coverage`, `mutation`, `sfl`; obrigatório para escopos `condition` e `track` |
| 7 | `window` | enum | `full`, `3`, `6`, `9`, `12`; obrigatório para escopo `condition` |
| 8 | `artifact` | string | Obrigatório; nome do dataset, manifesto, resumo ou artefato |
| 9 | `rule` | string | Obrigatório; identificador estável da regra |
| 10 | `observed_value` | string | Vazio apenas quando a regra não produz valor escalar |
| 11 | `expected_value` | string | Vazio apenas quando a regra não compara valor escalar |
| 12 | `status` | enum | Obrigatório: `valid`, `invalid`, `blocked`, `not-applicable` |
| 13 | `message` | string | Obrigatório |
| 14 | `evidence_path` | artifact-path | Vazio apenas quando a evidência está integralmente no CSV indicado por `artifact` |
| 15 | `checked_at_utc` | timestamp | Obrigatório |

Chave: `(validation_scope, language, track, unit_id, condition_id,
attempt_number, artifact, rule)`, com nulos normalizados para campo vazio na
comparação de chaves. Ordem: escopo, linguagem, trilha, unidade, condição,
tentativa, artefato e regra. As seis linhas `track-status` são distintas mesmo
quando ainda não há unidades selecionadas.

As seis linhas de regra `track-status` usam `observed_value=validated`,
`blocked` ou `invalid`. A linha única `main-study-readiness` usa `go` ou `no-go`.
Um `go` só é válido com seis trilhas `validated` e todas as condições válidas.

O catálogo mínimo de regras é: `manifest-schema`, `artifact-reference`,
`dataset-schema`, `dataset-key`, `scope-nesting`, `scope-distinct`,
`mapping-completeness`, `filter-use`, `native-outcome`, `coverage-counts`,
`mutation-identity`, `mutation-status`, `sfl-tests`, `sfl-ground-truth`,
`sfl-counts`, `cross-check-coverage`, `cross-check-mutation`, `cross-check-sfl`,
`condition-completeness`, `track-status`, `technical-readiness`,
`human-confirmation` e `main-study-readiness`. Cada regra tem teste positivo e
negativo; regras adicionais devem identificar uma verificação concreta.

---

## 8. Validação e relatório

`report` executa, nesta ordem:

1. identificar o estágio disponível e validar manifesto, digests registrados,
   schemas, referências, chaves, enums, nulabilidade e ordenação;
2. listar as 30 condições esperadas quando houver manifesto bloqueado, ou
   informar que ainda não foram materializadas; verificar a existência de um
   resultado `completed` e válido por condição, registrando ausências;
3. recalcular cobertura, score bruto de mutação e métricas de SFL a partir dos
   contadores detalhados;
4. para cada par disponível e válido (`full`, janela), derivar o esperado e
   aplicar os cross-checks exatos da proposta; falta de entrada bloqueia a regra,
   sem inventar registros ou impedir o restante do diagnóstico;
5. registrar uma linha por regra em `validation-results.csv`;
6. calcular os status das seis trilhas;
7. verificar confirmação humana quando houver prontidão técnica e gerar
   `pilot-summary.md` no formato fixo abaixo.

Os agregados não são persistidos em CSV separado. O resumo deve informar, por
janela e trilha:

- cobertura: somas de linhas executáveis e percentual agregado;
- mutação: contagens por status, numerador, denominador e score bruto;
- SFL: melhor posição do ground truth, Top-n, EXAM e TP, FP, TN, FN, precisão,
  recall e F1;
- custo: duração descritiva e proxy determinístico da trilha.

O resumo lê apenas resultados `completed` que passaram pelas regras de
validação. Uma regra `invalid` ou `blocked` em condição obrigatória produz
`no-go`.

Formato obrigatório do resumo, nesta ordem:

1. **Decisão:** `go`/`no-go`, prontidão técnica, confirmação humana e etapa
   alcançada; motivo objetivo e próxima ação permitida.
2. **Matriz das seis combinações:** linguagem, trilha, unidade (ou não
   selecionada), ferramenta, condições válidas/5 e status. Uma combinação
   ainda não executada é `blocked`, com motivo `not-executed`, não `invalid`.
3. **Condições:** 30 linhas quando enumeradas, com janela, tentativa utilizada,
   status, duração e link relativo à evidência. Tentativas mal sucedidas
   permanecem acessíveis, mas não entram nos agregados experimentais.
4. **Resultados por janela:** uma tabela de cobertura, uma de mutação e uma
   por fórmula de SFL, separadas por linguagem; numeradores e denominadores
   acompanham os percentuais. Mostrar `N/A` e motivo quando não calculável.
5. **Validações e falhas:** regra, esperado, observado e link para o artefato;
   resumir divergências sem despejar todos os registros no Markdown.
6. **Qualificação e limites:** candidatos alcançados, provas adicionais,
   versões, semântica de cobertura por linhas, catálogo de operadores,
   limitações da fatia, do EXAM fixo e da amostra.

Para SFL, Top-n do resumo significa existência de pelo menos uma entidade de
ground truth nesse conjunto. Precisão é `TP/(TP+FP)`, recall é `TP/(TP+FN)` e
F1 é `2*TP/(2*TP+FP+FN)`; denominador zero gera `N/A`. O numerador de EXAM do
resumo é a menor posição entre entidades de ground truth em escopo.

Proxies de carga: cobertura = número de linhas executáveis distintas no escopo;
mutação = contagens por status, com executados identificados separadamente de
gerados/sem cobertura/excluídos conforme evidência nativa; SFL = número de
entidades ranqueadas, contado uma vez, sem multiplicar pelas três fórmulas.
Quando o formato nativo não comprovar o total efetivamente executado de mutantes,
informar `N/A` com motivo e usar gerados como proxy explícito; não inferir execução
a partir de todo status. Duração é descritiva e não sustenta conclusão de ganho.

O relatório é offline: não reexecuta ferramentas, não exige rede nem que a imagem
continue instalada. Valida identidade do ambiente contra os recibos preservados.
Resultados que falham em cross-check são mostrados como diagnóstico, excluídos
dos agregados válidos; as regras não alteram os `result.json` imutáveis.

---

## 9. Estratégia mínima de testes

Manter dois repositórios fixture locais pequenos, um Java e um Python, com
histórico Git determinístico, arquivos de produção e testes e uma falha
conhecida. Usar essas fixtures para contratos, mineração e integração pequena
dos adaptadores; elas não entram nas filas reais de candidatos.

### 9.1. Testes unitários e de contrato

Cobrir obrigatoriamente:

- validação estrutural dos manifestos JSON;
- rejeição de `author_date`;
- first-parent, commit raiz, merge, rename, cópia e histórico shallow;
- cutoffs de meses, limites inclusivos, datas não monotônicas e nesting;
- mapeamento arquivo-entidade e rejeição de expansão indevida;
- registro e reutilização exata do arquivo de filtro;
- serialização, tipos, nulos, enums, chaves e ordem dos oito CSVs;
- outer join e zero validado da cobertura;
- fórmulas e denominadores de cobertura e mutação;
- status nativos de PIT e dos adaptadores Python efetivamente implementados;
- identidade estrutural e duplicidade de mutantes;
- Ochiai, Tarantula, Jaccard e denominadores zero;
- `competition rank`, empates que cruzam Top-n e EXAM;
- TP, FP, TN e FN no universo `full`;
- igualdade e divergência nos três cross-checks;
- retry explícito após falha técnica, bloqueio na segunda falha e recuperação
  de tentativa sem resultado, sem reexecutar processo concluído;
- seis chaves distintas de `track-status`, inclusive sem unidades selecionadas;
- relatório antes de `prepare`, após falha de execução e sem confirmação humana;
- `go` com seis trilhas válidas e `no-go` com uma trilha bloqueada ou inválida.

### 9.2. Fixtures e saídas nativas

Os testes do coordenador atravessam `preflight -> prepare -> run -> report`
com provedores de fila, benchmark e executor substituídos somente no processo
de teste. Exercitam seleção, fallback, cinco janelas, 30 condições e falhas.
A CLI de produção não oferece `--fixture`, fila alternativa ou `go` de teste.

Os testes reais pequenos usam os adaptadores sobre as fixtures diretamente,
sem exigir que elas satisfaçam idade, atividade ou participação em benchmark.
Resultados sintéticos nunca são usados para qualificar ferramentas reais.
A integração final usa as filas, benchmarks e imagens reais, sem substitutos.

Depois que uma versão de ferramenta for fixada, armazenar um pequeno artefato
nativo de exemplo dessa versão com nome da ferramenta, versão, configuração e
origem. Os normalizadores usam esses arquivos offline.
Uma saída de exemplo só muda quando a versão da ferramenta ou o contrato nativo
mudar.

### 9.3. Integração OCI

Executar ao menos um teste OCI que comprove:

- usuário sem privilégios;
- rede desabilitada;
- `UTC` e locale fixo;
- somente as montagens graváveis permitidas;
- uso da imagem pelo digest;
- preservação de logs e saída nativa;
- remoção do contêiner.

Não implementar testes de concorrência, locks, heartbeat, múltiplas revisões,
substituição de aceitação ou recuperação distribuída.

---

## 10. Tasks de implementação

### 10.1. Como executar uma task

Todas as tasks abaixo estão propostas, não executadas. Antes de desenvolver,
ler este plano, a seção indicada da proposta e as entregas das dependências.
O agente trabalha somente na task autorizada e em suas dependências já incluídas
no escopo da solicitação; não altera o protocolo para fazer um teste passar.
Escolhas internas de organização não exigem novos componentes de infraestrutura.
Se faltar uma decisão metodológica, registrar o ponto e consultar o responsável.

Cada entrega deve informar arquivos alterados, comando de verificação executado,
resultado, caminho das evidências e pendências que afetem a próxima task.
Não declarar um adaptador suportado apenas porque um parser passou com dados
fabricados. Não fazer commits sem solicitação explícita.

Tasks de capacidade podem terminar com diagnóstico comprovado de incompatibilidade
para uma ferramenta/candidato. Isso permite o fallback prescrito, mas não equivale
a uma integração aprovada. Uma task posterior só usa capacidades aprovadas; uma
capacidade obrigatória indisponível mantém a validação real bloqueada e `no-go`.
T14 e T15 só são necessárias quando o fallback anterior falhar em um candidato
alcançado; registrar `not-needed` quando a família final já tiver ferramenta
anterior aprovada. Não desenvolver integrações opcionais por antecipação.

### 10.2. Ordem de entrega

| Entrega | Tasks | Evidência de conclusão |
|---|---|---|
| E1. Base verificável | T01–T06 | Contratos, persistência local, executor OCI e mineração testados |
| E2. Primeiro fluxo completo pequeno | T07–T09 | Cobertura Java real em fixture, normalização e relatório parcial reproduzível |
| E3. Capacidades restantes | T10–T20, com fallbacks condicionais | Perfis e provas das ferramentas/benchmarks alcançados, ou incompatibilidade explícita |
| E4. Fluxo público integrado | T21–T24 | Quatro comandos, seleção completa, 30 condições e relatório final |
| E5. Aceite do piloto | T25 | Execução real auditada, seis combinações e decisão humana documentada |

As dependências listadas em cada task são normativas. E2 usa os serviços que
serão conectados à CLI em E4; não introduz um segundo pipeline de produção.
Essa ordem antecipa incompatibilidades antes de investir na execução completa.

### T01 — Criar o pacote e a interface de comando

- **Contexto:** Seções 1 e 3; a ferramenta deve ser instalável separadamente da triagem.
- **Dependências:** nenhuma.
- **Entrega:** `tools/temporal-analysis/`, `pyproject.toml`, entry point, quatro subcomandos e README com instalação e requisitos do host.
- **Critérios de aceite:** instalação local disponibiliza `temporal-analysis`; `--help` lista os argumentos documentados sem Docker/rede; argumentos inválidos retornam `2`; comandos ainda não implementados informam isso e não emitem sucesso.
- **Verificação:** instalação em ambiente Python limpo e teste de CLI para ajuda e erro de argumento. Não instalar ferramentas científicas nesta task.

### T02 — Definir schemas JSON e exemplos de entrada

- **Contexto:** Seções 4.2 e 4.3; o agente não deve inventar campos durante a integração.
- **Dependências:** T01.
- **Entrega:** schemas dos três manifestos, perfis, inventários, catálogo/oportunidades, solicitações/decisões, tentativa, recibo e resultado; exemplos mínimos em `examples/` e fixtures em `tests/`.
- **Critérios de aceite:** exemplo preliminar segue as seis posições fixas; cada documento válido passa no schema; chaves duplicadas, campo desconhecido, referência inválida, placeholder não resolvido e tipo incorreto falham com campo e motivo; qualificado/bloqueado preservam proveniência.
- **Verificação:** casos válidos e inválidos por schema, incluindo decisão pendente e tentativa sem início nativo. Exemplos científicos fictícios ficam identificados como fixtures, nunca como perfis qualificados.

### T03 — Implementar os oito contratos CSV

- **Contexto:** Seção 7; todos os adaptadores devem produzir o mesmo formato de sua trilha.
- **Dependências:** T02.
- **Entrega:** serializadores, leitores e validadores compartilhados para os oito CSVs, contrato versão `2`.
- **Critérios de aceite:** cabeçalhos, tipos, nulos, enums, chaves e ordem seguem as tabelas; seis `track-status` sem unidade não colidem; falha de mapeamento sem entidade é representável; arquivo sem registros contém cabeçalho válido; nenhum campo de cobertura usa statements.
- **Verificação:** round-trip com Unicode, aspas, vírgulas, nulos, decimais e ordenação; rejeição de chave duplicada e nulabilidade inválida.

### T04 — Preservar artefatos e recuperar tentativas locais

- **Contexto:** Seções 4.1, 4.3 e 4.4; uma interrupção não pode provocar repetição de ferramenta concluída.
- **Dependências:** T02, T03.
- **Entrega:** escrita atômica, classificação entre fontes imutáveis e projeções, leitura do recibo e máquina de estados da tentativa.
- **Critérios de aceite:** recusa sobrescrever fontes; reconstrói CSV sem reexecutar; recupera recibo válido; classifica tentativa interrompida sem recibo como técnica apenas após confirmar que o contêiner não está ativo; nunca cria tentativa 3.
- **Verificação:** injetar interrupção nos limites da Seção 4.4 com executor substituto; comprovar ausência de nova chamada nativa nos casos de recuperação.

### T05 — Executar um comando em OCI e preservar seu recibo

- **Contexto:** Seção 5; um único executor atende Java e Python.
- **Dependências:** T04.
- **Entrega:** construção registrada de imagem, execução por digest, montagem do checkout descartável, logs, timeout, recibo e remoção do contêiner.
- **Critérios de aceite:** processo sem privilégios, `UTC`, locale fixo e rede desabilitada na execução; somente workspace/saída graváveis; comando usa argv sem shell implícito; duração exclui preparação e coleta; timeout do comando encerra a tentativa como falha técnica.
- **Verificação:** integração OCI pequena com sucesso, saída não zero e timeout; inspecionar usuário, rede, montagens e ausência do contêiner ao terminar.

### T06 — Minerar histórico e construir os cinco escopos

- **Contexto:** proposta, Seção 4; seleção temporal precisa independer das ferramentas científicas.
- **Dependências:** T02, T03.
- **Entrega:** inventário de produção, leitura Git/PyDriller e funções para `full`, 3, 6, 9 e 12 meses, com evidência por arquivo.
- **Critérios de aceite:** first-parent completo, comparação de raiz/merge, datas UTC, cutoff inclusivo, política de rename/cópia e evidência de menor distância; rejeição de shallow e ambiguidade; nesting e diferenciação; nenhum `author_date` nos dados próprios do piloto.
- **Verificação:** fixtures Git determinísticas com fim de mês, datas não monotônicas, rename, cópia, remoção, merge e apenas mudança de permissão; comparar conjuntos e SHAs esperados sem rede.

### T07 — Integrar JaCoCo em uma fixture Java pequena

- **Contexto:** proposta 4.3/5.1 e plano 6.1/6.2/6.5; esta é a primeira prova real de adaptação.
- **Dependências:** T05, T06.
- **Entrega:** perfil JaCoCo com versão/receita, mapeamento fonte/classes, filtro de instrumentação, relatório e normalizador por linhas.
- **Critérios de aceite:** baseline passa; prova restrita coleta somente o arquivo selecionado; classes internas não duplicam linhas; linha parcial conta como coberta; arquivo omitido só recebe zero nas condições documentadas; artefatos reais ficam preservados.
- **Verificação:** execução OCI sobre fixture, exemplo nativo offline e casos de expansão indevida e denominador divergente. Falha de capacidade é documentada antes de ampliar o fluxo.

### T08 — Gerar diagnóstico e resumo parcial offline

- **Contexto:** Seção 8; mesmo um piloto interrompido precisa de saída legível.
- **Dependências:** T02, T03, T04.
- **Entrega:** núcleo do `report` com matriz das seis combinações, resultados disponíveis, falhas, links e decisão conservadora.
- **Critérios de aceite:** funciona só com preliminar ou qualificação interrompida; distingue ausente de zero; não usa rede/Docker; informa `no-go` e motivo; as seis combinações aparecem mesmo sem unidades; não aplica cross-check sem suas entradas.
- **Verificação:** relatório sem manifesto bloqueado, manifesto malformado, CSV vazio e uma condição inválida, todos com resultado esperado e links locais existentes.

### T09 — Validar o primeiro fluxo completo com cobertura Java

- **Contexto:** caminho A; detectar problemas de integração antes de completar os outros adaptadores.
- **Dependências:** T07, T08.
- **Entrega:** teste de integração que usa os serviços de qualificação, consolidação, execução, normalização e relatório sobre a fixture Java.
- **Critérios de aceite:** cinco filtros, cinco execuções reais de cobertura e registros rastreáveis; resultado derivado de `full` coincide com cada restrição; resumo parcial mostra a cobertura disponível e as demais combinações não executadas, com `no-go`; retomada não chama novamente JaCoCo.
- **Verificação:** fluxo local reproduzível sem registrar a fixture na fila real. A prova usa os serviços futuros da CLI; não criar comando experimental alternativo nem declarar o piloto validado.

### T10 — Integrar coverage.py em uma fixture Python pequena

- **Contexto:** mesmos contratos de T07, com a semântica de linhas Python.
- **Dependências:** T05, T06, T08.
- **Entrega:** perfil coverage.py, seleção nativa de fontes, inventário de linhas, normalizador e exemplo nativo.
- **Critérios de aceite:** suíte completa preservada; exclusões congeladas; filtro afeta coleta; arquivos sem execução são reconciliados com inventário; resultados agregados seguem o mesmo schema de cobertura e documentam a semântica Python.
- **Verificação:** baseline e prova restrita reais, parser offline, linha excluída e arquivo sem linhas executáveis; nenhuma inferência de statement a partir do nome de contador.

### T11 — Implementar catálogo, oportunidades e seleção do alvo de mutação

- **Contexto:** proposta 5.2 e plano 6.3; todas as famílias nativas permanecem declaradas.
- **Dependências:** T02, T03, T06.
- **Entrega:** contratos internos e algoritmo puro de seleção do alvo a partir de enumeração nativa e cobertura congelada.
- **Critérios de aceite:** contempla todas as famílias com oportunidade coberta; registra famílias sem oportunidade; escolhe arquivos deterministicamente; trata grupo somente `full`; calcula `alvo ∩ janela`; não inclui status na identidade nem amostra mutantes.
- **Verificação:** oportunidades de exemplo com famílias sobrepostas, empate lexical, grupo antigo, ausência de arquivo recente/antigo e identidade duplicada. A prova real de enumeração pertence às próximas tasks.

### T12 — Integrar PIT

- **Contexto:** proposta 5.2, plano 6.3/6.5 e catálogo de T11.
- **Dependências:** T05, T07, T11.
- **Entrega:** perfil PIT, enumeração real de todos os operadores, extração de oportunidades, filtro de alvo e normalizador dos status da versão fixada.
- **Critérios de aceite:** enumeração sem executar testes de cada mutante; prova pequena termina com todos os operadores habilitados; identidade estável em enumeração completa/restrita; timeout por mutante difere do timeout do comando; token desconhecido invalida.
- **Verificação:** exemplo nativo versionado, execução restrita real e cálculos de score por status. Se a API nativa não cumprir enumeração/filtro, registrar incompatibilidade, sem substituir por análise textual aproximada.

### T13 — Qualificar MutPy e implementar o adaptador se viável

- **Contexto:** MutPy é sempre o primeiro candidato de mutação Python em cada família alcançada.
- **Dependências:** T05, T10, T11.
- **Entrega:** perfil e prova de instalação, sintaxe, pytest, enumeração, catálogo completo, filtragem e formato por mutante; adaptador completo somente se a capacidade passar.
- **Critérios de aceite:** cada requisito tem comando, versão, resultado e evidência; aprovação inclui a prova pequena real e normalização; falha identifica requisito e permite T14, sem apresentar um parser isolado como ferramenta aprovada.
- **Verificação:** baseline e prova da Seção 6.5 no candidato alcançado; testes offline dos status e identidade se o adaptador for implementado.

### T14 — Qualificar Cosmic Ray quando MutPy falhar

- **Contexto:** segundo candidato Python; mesmo contrato, sem ampliar ou reduzir o alvo metodológico.
- **Dependências:** T13 com falha documentada no candidato, além de T05, T10 e T11.
- **Entrega:** perfil, prova de capacidades e, quando aprovada, integração/normalização de Cosmic Ray.
- **Critérios de aceite:** fallback referencia a falha de MutPy; catálogo inclui todas as famílias; status compostos e timeout são preservados; prova real completa aprova a ferramenta ou documenta a falha que habilita T15.
- **Verificação:** saída nativa versionada, filtro real e identidade estável; se MutPy já qualificou a família final, registrar task não necessária.

### T15 — Qualificar mutmut quando Cosmic Ray falhar

- **Contexto:** último candidato Python; falha não autoriza remover a trilha do piloto.
- **Dependências:** T14 com falha documentada no candidato, além de T05, T10 e T11.
- **Entrega:** perfil, prova de capacidades e, quando aprovada, integração/normalização de mutmut.
- **Critérios de aceite:** comprova todos os requisitos, inclusive seleção explícita de operadores e enumeração; falha das três ferramentas reprova a família e permite avançar a fila; não retorna `validated` para trilha bloqueada.
- **Verificação:** prova pequena real e saídas de status da versão; task não necessária se ferramenta anterior qualificou a família final.

### T16 — Reproduzir e mapear um defeito Defects4J

- **Contexto:** proposta 3.2/3.3/5.3; benchmark deve pertencer à família Java candidata.
- **Dependências:** T05, T06.
- **Entrega:** listagem/ordenação de defeitos, checkout defeituoso/corrigido, inventário de testes, patch e proveniência upstream para as famílias da fila; conjunto preliminar das linhas removidas/substituídas do lado defeituoso.
- **Critérios de aceite:** SHAs e produção correspondem à âncora; suíte completa reproduz falhas esperadas e passa na corrigida; IDs parametrizados/skips são estáveis; patch não inclui linhas de contexto ou testes; adição pura sem linha do lado defeituoso é rejeitada.
- **Verificação:** reprodução real do primeiro defeito elegível alcançado e fixtures offline de diff, ordenação e mapeamento. T18 intersecta essas linhas com as executáveis para concluir o ground truth; T16 não depende do coletor para produzir seu conjunto preliminar.

### T17 — Reproduzir e mapear um defeito BugsInPy

- **Contexto:** mesmo contrato de T16 para a família Python candidata.
- **Dependências:** T05, T06.
- **Entrega:** adaptador de benchmark, inventário de testes, reprodução defeituosa/corrigida e relação com histórico upstream.
- **Critérios de aceite:** não usa checkout sintetizado como histórico sem provar correspondência; preserva adaptações oficiais de build/testes; rejeita produção divergente, erro de coleta/preparação e patch sem linhas mapeáveis do lado defeituoso.
- **Verificação:** reprodução real do primeiro defeito elegível alcançado e casos offline de adição pura, skip e ID parametrizado. O conjunto preliminar do patch é intersectado com as linhas executáveis em T19, sem dependência circular entre benchmark e coletor.

### T18 — Coletar espectro Java com Jaguar

- **Contexto:** proposta 5.3 e plano 6.4/6.5; Jaguar é obrigatório.
- **Dependências:** T05, T16.
- **Entrega:** perfil e adaptador Jaguar com filtro real, inventário de entidades e contagens por linha, associados aos testes.
- **Critérios de aceite:** baseline exporta universo incluindo linhas não cobertas; interseção com o patch de T16 produz ground truth não vazio; prova restrita preserva classificação de testes e limita coleta; `ef+nf` e `ep+np` coincidem com totais congelados; ranking nativo isolado não é suficiente.
- **Verificação:** prova real no defeito alcançado e exemplo nativo offline. Documentar incapacidade do coletor, se houver, sem trocá-lo por outra ferramenta.

### T19 — Coletar espectro Python com CharmFL

- **Contexto:** mesmo contrato de T18, com CharmFL obrigatório.
- **Dependências:** T05, T17.
- **Entrega:** perfil e adaptador CharmFL, filtro por fontes, inventário de linhas e contagens rastreáveis aos testes.
- **Critérios de aceite:** execução automatizada sem depender de operação manual de interface; universo completo e conjunto de testes congelado; interseção com o patch de T17 produz ground truth não vazio; prova restrita real; ausência de contagens necessárias reprova a capacidade.
- **Verificação:** prova real e artefato versionado; casos offline de entidade ausente, entidade externa e contagem incompatível.

### T20 — Calcular métricas canônicas de SFL

- **Contexto:** proposta 5.3 e schema 7.8; métricas são calculadas fora dos coletores.
- **Dependências:** T02, T03.
- **Entrega:** calculadora pura de fórmulas, ranking, Top-n, EXAM e matriz de confusão.
- **Critérios de aceite:** precisão/arredondamento canônicos; `competition rank`; empates cruzando Top-n; score zero ranqueável; universo `full` fixo; ground truth fora da janela gera FN e posição/EXAM `N/A` quando não restar positivo em escopo.
- **Verificação:** pequenas matrizes com resultados calculados manualmente, denominadores zero e múltiplas linhas de ground truth; independência de ordem de entrada.

### T21 — Integrar a seleção e o comando `preflight`

- **Contexto:** proposta 3 e plano 2/4.2/6.5; selecionar somente após comprovar viabilidade das duas unidades.
- **Dependências:** T06, T07, T10–T13, T16–T19; T14/T15 quando alcançadas; T04/T05 para execução e persistência.
- **Entrega:** processamento das filas, perfis resolvidos dos candidatos, provas, inventários/escopos/alvo/filtros internos, decisões e manifesto qualificado.
- **Critérios de aceite:** ordem de famílias, ferramentas e defeitos preservada; prova aprovada não se repete em retomada; falha de defeito tenta próximo defeito, falha geral/esgotamento tenta próxima família; uma correção por etapa exige registro humano; nenhuma família é selecionada com escopo/alvo inviável.
- **Verificação:** coordenador com substitutos somente em testes para seleção, fallback, rejeição e fila esgotada; integração real reutiliza as provas preservadas das tasks de capacidade somente quando unidade, perfil e configuração coincidirem integralmente.

### T22 — Consolidar a preparação e bloquear as 30 condições

- **Contexto:** Seções 2, 4.1 e 4.2; `prepare` não faz nova qualificação.
- **Dependências:** T21, T03.
- **Entrega:** dois CSVs de preparação, referências aos inventários/filtros e `manifest.locked.json` completo.
- **Critérios de aceite:** quatro unidades, 30 IDs únicos na ordem definida e cinco janelas por combinação; alvo/filtros idênticos aos qualificados; nenhum campo pendente; divergência interrompe sem trocar família; repetir comando reutiliza saída válida e não executa suíte.
- **Verificação:** contagens esperadas, ordem, caminho externo, filtro divergente, referência ausente e mudança de alvo rejeitados.

### T23 — Integrar execução sequencial e retry explícito

- **Contexto:** Seções 3, 4.3 e 4.4; usar o executor já provado em T05/T09.
- **Dependências:** T22, T04, T05 e adaptadores aprovados nas tasks de capacidade.
- **Entrega:** comando `run` com execução das condições pendentes, normalização imediata e projeções CSV.
- **Critérios de aceite:** `full` antecede restrições; uma tentativa por condição; primeira falha para o comando; seletor aceita somente retry técnico; resultado completo nunca reexecuta; anomalia/segunda falha interrompem; todos os timestamps vêm da evidência nativa.
- **Verificação:** matriz com executor substituto cobrindo sucesso e cada estado terminal; teste real pequeno de retomada após sucesso, sem duplicar execução científica.

### T24 — Concluir cross-checks e relatório final

- **Contexto:** proposta 7 e plano 7.9/8; relatório deve explicar aprovação e falha.
- **Dependências:** T08, T20, T23.
- **Entrega:** três derivações de `full`, catálogo de regras, agregados, resumo fixo e solicitação de confirmação humana.
- **Critérios de aceite:** igualdade exata dos campos definidos na proposta; seis status de trilha sem colisão; resultados inválidos fora dos agregados; ausência de condição produz `no-go`; prontidão técnica sem confirmação continua `no-go`; confirmação não supera falha; relatório reproduzível offline.
- **Verificação:** alterar uma contagem, identidade/status de mutante e espectro em fixtures e exigir invalidação; testar `go` com evidências completas e confirmação, e `no-go` para cada pré-requisito ausente.

### T25 — Executar a matriz real e entregar evidências do piloto

- **Contexto:** aceite final da proposta; testes sintéticos não substituem ferramentas reais.
- **Dependências:** T09 e T21–T24, com todas as capacidades obrigatórias aprovadas para as famílias selecionadas.
- **Entrega:** execução dos quatro comandos nas filas reais, oito CSVs, fontes nativas, manifestos, resumo e instruções de reprodução/retomada no README.
- **Critérios de aceite:** 30 condições válidas e seis combinações `validated`, cross-checks aprovados e confirmação humana para declarar o piloto validado; nenhuma repetição para melhorar resultado; qualificação adicional separada da matriz oficial.
- **Verificação:** validar todos os schemas/referências, abrir o resumo e seguir seus links, recalcular offline os resultados e conferir contagem de chamadas nativas em retomada. Se houver bloqueio, entregar o diagnóstico `no-go` e manter o aceite do piloto pendente; não remover trilha nem declarar sucesso parcial como validação completa.

A conclusão do código e dos testes de contrato deve ser relatada separadamente
da validação real em T25. Execução em lote, inferência estatística, dashboard e
infraestrutura distribuída continuam fora destas tasks.
