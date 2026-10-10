# Plano de implementação da frente de testes de mutação

Este é o guia de trabalho do agente codificador para construir uma ferramenta
independente de testes de mutação em Java e Python. Para cada repositório, ela
executará o mesmo projeto e a mesma suíte de testes no escopo completo
(`full`) e nos arquivos de produção modificados nos últimos 3, 6, 9 e 12
meses. O resultado mostrará o custo de cada condição, os mutantes observados,
seus status e o que cada janela deixa de observar. A
[proposta de protocolo](protocol-proposal-pt-br.md) é a autoridade
metodológica; este documento fixa a arquitetura, os arquivos, os contratos e
as provas de implementação.

O plano do piloto integrado está inativo. Esta ferramenta não chama nem espera
as frentes de cobertura e SFL. Os perfis iniciais já foram **escolhidos**, mas
PIT 1.24.0 e Cosmic Ray 8.7.0 ainda precisam de qualificação nativa neste
protocolo. Uma fixture, um parser ou um catálogo histórico não bastam para
declarar uma ferramenta pronta.

## Estado de execução do plano

Verificado em 6 de outubro de 2026: M01–M15 têm implementação e provas registradas no guia; M16 permanece parcial e bloqueada. A tentativa real Werkzeug passou baseline e escopos, mas a qualificação com timeout de 600 segundos parou após 38 sessões completas por falha Docker na sessão 39. Os checkboxes abaixo são critérios de aceite do plano, não uma lista atualizada automaticamente de tarefas concluídas. Consulte o [estado consolidado](status-pt-br.md) para resultados, evidências e pendências.

## Regras de execução para o agente

- Leia `AGENTS.md`, a proposta e esta página antes da primeira task. Siga as
  tasks na ordem das dependências. Não mude a metodologia, os perfis, o
  significado dos status ou o corpus por conta própria. Se uma prova nativa
  contrariar o contrato, preserve a evidência, marque a task como bloqueada
  e peça uma decisão ao responsável; não crie um fallback.
- Faça mudanças pequenas no novo pacote. Use nomes de código em inglês,
  módulos Python em `snake_case`, arquivos de documentação e diretórios de
  projeto em `kebab-case`. Use biblioteca padrão sempre que ela for
  suficiente, tipos e erros explícitos, funções pequenas, ordenação
  determinística e testes que verifiquem comportamento.
- Execute os comandos dos repositórios analisados apenas no Docker Linux
  preparado para eles. Nunca altere a árvore original para restringir uma
  janela. Não use comandos via `shell=True`.
- **Não faça commits.** Ao terminar cada task, informe arquivos alterados,
  comando de verificação, resultado e caminho das evidências. Separe testes
  locais, prova OCI da ferramenta e medição científica.

## Referências concretas ao piloto preservado

O código legado está na branch `feat/pilot-workflow`, commit
`11e57b5b80256bf3ddb7e33dca575591fcb9e604`. Consulte-o sem trocar a
branch atual nem importar o pacote inteiro. Por exemplo:

```powershell
git show feat/pilot-workflow:tools/temporal-analysis/temporal_analysis/oci_executor.py
git show feat/pilot-workflow:tools/temporal-analysis/temporal_analysis/history_scopes.py
git show feat/pilot-workflow:tools/temporal-analysis/tests/test_oci_executor.py
```

| Legado | Instrução de reaproveitamento |
|---|---|
| `temporal_analysis/history_scopes.py` e `tests/test_history_scopes.py` | Portar a travessia Git pelo primeiro ancestral, a árvore do SHA, a linhagem de renomeações, o corte por meses de calendário e os casos de teste. Remover projeções e nomes próprios do piloto; manter a regra temporal. |
| `temporal_analysis/oci_executor.py` e `tests/test_oci_executor.py` | Portar a execução Docker por `argv`, imagem por digest, usuário não privilegiado, rede desligada, cópia descartável, montagens, `stdout`/`stderr`, `inspect` e limpeza do contêiner. Retirar a dependência do manifesto e do `ArtifactStore` do piloto. Trocar a duração calculada com relógio civil por `time.perf_counter_ns()`. |
| `temporal_analysis/path_validation.py` | Portar a validação de caminhos relativos POSIX para arquivos de origem e artefatos. |
| `temporal_analysis/artifacts.py` e `tests/test_artifacts.py` | Portar apenas a escrita atômica sem sobrescrita e a contenção de caminhos. Não copiar a máquina de duas tentativas, os oito CSVs nem o `go/no-go`. |
| `temporal_analysis/pit.py`, `tests/test_pit.py` e `tests/fixtures/jacoco-java/` | Usar o parser de XML, a identidade estrutural e a fixture Java como referência. **Não copiar** `pitest.mutators=ALL`, o filtro antigo nem a seleção dependente de cobertura. O novo perfil tem três mutadores. O XML de amostra é fixture de parser, não prova nativa. |
| `tests/fixtures/cosmic-ray-python/` | Consultar a configuração TOML, o catálogo, o `dump` e os recibos da tentativa real. Eles demonstram formato e limitações históricas, não qualificam o novo perfil. |
| `temporal_analysis/cosmic_ray.py` e `temporal_analysis/mutation.py` | Não portar como adaptadores: o primeiro codifica o antigo fallback MutPy; o segundo exige todas as famílias e um alvo coberto do piloto. |

As APIs nativas a conferir durante M08/M10 estão nas documentações do
[PIT Maven](https://pitest.org/quickstart/maven/),
[plugin PIT para Gradle](https://github.com/szpak/gradle-pitest-plugin),
[configuração do Cosmic Ray](https://cosmic-ray.readthedocs.io/en/latest/concepts.html)
e [Docker](https://docs.docker.com/reference/cli/docker/container/create/).
Essas páginas ajudam a implementar o adaptador, mas não substituem a prova
com as versões e projetos fixados.

## Estrutura e contratos fixos

Criar **somente** o pacote `tools/mutation-analysis/` para esta frente:

```text
tools/mutation-analysis/
  pyproject.toml
  README.md
  examples/project-config.example.json
  mutation_analysis/
    __init__.py
    __main__.py
    cli.py
    config.py
    profiles.py
    paths.py
    artifacts.py
    history_scopes.py
    oci_executor.py
    baseline.py
    java_mapping.py
    pit.py
    python_mapping.py
    cosmic_ray.py
    results.py
    runner.py
    corpus.py
    report.py
    profiles/pit-1.24.0-v1.json
    profiles/cosmic-ray-8.7.0-v1.json
  tests/
    test_config.py
    test_artifacts.py
    test_history_scopes.py
    test_oci_executor.py
    test_baseline.py
    test_java_mapping.py
    test_pit.py
    test_python_mapping.py
    test_cosmic_ray.py
    test_results.py
    test_runner.py
    test_corpus.py
    test_report.py
    fixtures/java-maven/
    fixtures/java-gradle/
    fixtures/python-project/
```

`mutation_analysis` é o nome do pacote Python; `mutation-analysis` é o nome do
diretório e do comando. Não criar um novo framework genérico para as três
frentes. As fixtures são pequenas e independentes; não copiar projetos reais
para o repositório.

O arquivo de entrada por projeto é JSON UTF-8, fornecido ao comando por
`--config`. `examples/project-config.example.json` demonstra **todos** estes
campos obrigatórios: `project_id`, `language` (`java` ou `python`),
`repository_path`, `anchor_sha` completo, `production_roots`,
`excluded_paths`, `dockerfile`, `build_context`, `container_user`,
`baseline_argv`, `baseline_timeout_seconds` e
`mutation_timeout_seconds`. Java acrescenta `build_system`
(`maven` ou `gradle`), `build_argv`, `class_output_paths` e
`pit_argv`; Python acrescenta
`mutant_timeout_seconds`. Esta versão não oferece ajustes `sysctl` do
contêiner. Reconsiderar esse suporte somente diante de necessidade comprovada
em execução real de um projeto e após decisão explícita do responsável. Comandos
são listas de argumentos, não strings de shell. O pesquisador fornece os
caminhos, comandos e candidatos; o agente
implementa a leitura e a validação, sem escolher repositórios ou descartar
testes. `pit_argv` deve conter o marcador `{filter}` uma vez; o agente o
substitui por `/input/filter`. Para Maven, o marcador segue `--settings`;
para Gradle, segue `--init-script`. O filtro nativo fixa `/output/raw` como
diretório de relatório. Esse
contrato aceita Maven e Gradle sem inferir comandos de um `pom.xml` ou
`build.gradle`; cada candidato só é aceito após prova de que seu comando
consumiu o filtro. `baseline_argv` representa a suíte completa disponível
no SHA âncora. Para Python, o mesmo comando é serializado na configuração
`test-command` do Cosmic Ray; o agente não define outra lista de testes.
Para PIT, fixar e registrar `timeoutFactor=1.25` e
`timeoutConstant=4000` milissegundos, que são parâmetros nativos distintos
de `mutation_timeout_seconds` do comando inteiro.
`production_roots` e `excluded_paths` usam caminhos relativos POSIX sem
globs: cada entrada seleciona um arquivo ou diretório e seus descendentes;
`.` em `production_roots` significa a raiz inteira. Excluir testes, código
gerado ou vendorizado exige entradas explícitas; não adivinhar pelo nome.
Todos os timeouts são inteiros positivos em segundos. Um exemplo
ilustrativo de configuração Python (os caminhos e o SHA devem ser trocados
pelos dados do projeto) é:

```json
{
  "project_id": "example-python",
  "language": "python",
  "repository_path": "/path/to/checkout",
  "anchor_sha": "0000000000000000000000000000000000000000",
  "production_roots": ["src"],
  "excluded_paths": ["src/tests"],
  "dockerfile": "/path/to/Dockerfile",
  "build_context": "/path/to/build-context",
  "container_user": "65532:65532",
  "baseline_argv": ["python", "-m", "pytest"],
  "baseline_timeout_seconds": 1800,
  "mutation_timeout_seconds": 10800,
  "mutant_timeout_seconds": 30
}
```

Para Java, trocar `language` por `java` e acrescentar
`build_system`, `build_argv`, `class_output_paths` e `pit_argv`; o exemplo
do pacote deve trazer
também esse segundo caso. A configuração define os comandos; o agente não
deve derivar um conjunto reduzido de testes da triagem existente.
Os dois formatos de `pit_argv` são, respectivamente,
`["mvn", "--offline", "--settings", "{filter}", "test-compile",
"org.pitest:pitest-maven:1.24.0:mutationCoverage"]` e
`["./gradlew", "--offline", "--init-script", "{filter}", "pitest"]`.
São exemplos de forma, sujeitos à prova nativa no candidato; o agente não
troca os comandos fornecidos para fazê-los passar.

**Extensão autorizada durante M16 (3 de outubro de 2026):** `PROJECT.json`
também aceita `screening_reference` e `research_approval`, referências locais
opcionais para arquivos, resolvidas ao lado da configuração. O responsável
escolheu ampliar a configuração em vez de criar outro arquivo de entrada por
projeto. Ausência ou `null` permite desenvolvimento, mas não aceite em M13 nem
início de coleta oficial. Configure os caminhos antes de congelar a baseline;
os arquivos podem ser fornecidos após as provas nativas. O contrato de aprovação
no [README](../../../tools/mutation-analysis/README.md#responsible-screening-and-research-approval)
fixa responsável, data com fuso, projeto/SHA/imagem/configuração/perfil/suíte,
registro individual existente de triagem e digests da evidência revisada.
O agente não escreve aprovações de pesquisa. Aceite exige aprovação explícita
e auditoria nativa completa; fixtures continuam sem valor de qualificação.
As decisões nativas e o lock permanecem imutáveis; a aprovação fica separada
e acompanha os inputs oficiais. A lista `PROJECT-LIST.json` continua contendo
somente caminhos de configurações.

Os comandos do pacote são:

```text
mutation-analysis validate --config PROJECT.json
mutation-analysis scopes --config PROJECT.json --output OUTPUT
mutation-analysis baseline --config PROJECT.json --output OUTPUT
mutation-analysis qualify --config PROJECT.json --output OUTPUT
mutation-analysis run --config PROJECT.json --output OUTPUT --mode development|official
mutation-analysis report --config PROJECT.json --output OUTPUT --mode development|official
mutation-analysis corpus --configs PROJECT-LIST.json --output OUTPUT
```

**Revisão de 6 de outubro de 2026:** para novos artefatos `mutation-flow-v2`,
seguir o [fluxo otimizado](optimized-flow-pt-br.md). `qualify` executa uma amostra
técnica após enumeração completa; `official` exige autorização externa de coleta,
e o aceite final exige auditoria das três repetições completas de cada conjunto
distinto. Desenvolvimento completo é opcional. Condições idênticas usam
`reference.json`; `timing.json` separa tempo decorrido e soma nativa. As descrições
e evidências datadas de M08/M10/M12/M13/M16 abaixo preservam o fluxo anterior.

Os seis comandos por projeto recebem os mesmos dados; `baseline` cria o
registro congelado do ambiente, `qualify` exige esse registro,
`run --mode development` exige checks nativos completos e `run --mode official`
exige qualificação, conforme a decisão registrada em M12.
`report` somente lê resultados válidos. `corpus` recebe um
JSON com lista de caminhos de configurações fornecida pelo responsável e
apenas consolida decisões já comprovadas. Código de saída diferente de zero significa
erro ou bloqueio e imprime uma mensagem objetiva. Não iniciar trabalho
dependente se um pré-requisito estiver ausente.

Layout por projeto em `OUTPUT/<project_id>/`:

```text
project.lock.json
scopes.json
image-build/{receipt.json,stdout.log,stderr.log}
baseline/{receipt.json,stdout.log,stderr.log}
qualification/{profile.json,native/,decision.json}
runs/<full|3|6|9|12>/<development|official>/rep-<1|2|3>/
  input.json
  native/
  mutants.jsonl
  result.json
report.json
report.md
```

`project.lock.json` guarda entrada normalizada, SHA, digest da imagem,
versões, suíte e perfil; `scopes.json` guarda inventário e evidência histórica
por janela. Cada `input.json` fixa condição e repetição antes da execução;
`native/` preserva configuração, recibos, logs e saída original de PIT ou
sessões SQLite/`dump` do Cosmic Ray. `mutants.jsonl` contém um objeto por
mutante, ordenado por identidade. `result.json` contém contagens, duração,
estado da condição e caminhos das evidências. Artefatos de entrada e
execução são escritos uma única vez; relatório é projeção reconstruível.
Cada linha de `mutants.jsonl` inclui `project_id`, `anchor_sha`, `window`,
`repetition`, `source_path`, `line_number`, `operator_native`,
`native_mutant_key`, `native_status`, `canonical_status` e
`native_evidence_path`. `result.json` inclui `state`, `tool_version`,
`counts`, `raw_score`, `equivalent_mutants`, `duration_seconds` e os
caminhos de `input.json`/`mutants.jsonl`. Campos nulos são JSON `null`;
um resultado incompleto preserva motivo e recibos, sem inventar escore.
Uma janela vazia recebe `result.json` com `state=empty-scope`, duração
indefinida e escore indefinido, sem chamar a ferramenta.

Os estados aceitos são `complete`, `empty-scope`, `incomplete`,
`unstable` e `blocked`. Somente `complete` nas três repetições fornece
medidas comparáveis oficialmente. `empty-scope` aparece como janela vazia
no relatório, sem escore nem economia de tempo calculada. O escore bruto é
`killed / (killed + survived + uncovered)` quando o denominador é positivo;
`equivalent_mutants` é sempre `null`. Java e Python são relatados
separadamente.

## Tasks

Executar M01–M16 em sequência. Uma task só está concluída depois de seus
checkboxes e evidências; se uma prova OCI falhar, não iniciar as tasks que
dependem da ferramenta bloqueada. Implementações puras, como relatório ou
seleção Git, podem continuar com fixtures identificadas como tal.

### M01 — Fixar os perfis selecionados

**Objetivo:** representar literalmente os dois perfis da proposta, sem ativar
os padrões das ferramentas.

**Arquivos:** criar `pyproject.toml`, um `README.md` inicial,
`mutation_analysis/__init__.py`,
`mutation_analysis/profiles.py`, os dois JSON em `mutation_analysis/profiles/` e
`tests/test_config.py`.

**Implementação:** criar primeiro o pacote instalável com Python >=3.11 e
incluir os dois JSON como dados do pacote. O JSON PIT contém `tool=pit`,
`version=1.24.0` e, nesta ordem,
`CONDITIONALS_BOUNDARY`, `NEGATE_CONDITIONALS`, `MATH`. O JSON Cosmic Ray
contém `tool=cosmic-ray`, `version=8.7.0` e os dez IDs completos da
[seção 2 da proposta](protocol-proposal-pt-br.md#2-perfis-nativos-por-linguagem),
sem IDs adicionais. `load_profile(language)` carrega o arquivo empacotado,
exige unicidade e ordem fixa e rejeita qualquer substituição por configuração
de projeto. Os exemplos e limites de cada operador ficam no `README.md` em
M15. Seleção não é qualificação.

**Critérios de aceite:**

- [ ] Os arquivos declaram exatamente 3 e 10 IDs; teste compara as listas
  inteiras com a proposta, não apenas suas quantidades.
- [ ] O pacote instala e `load_profile` lê os JSON empacotados sem depender
  do diretório de execução.
- [ ] Perfil desconhecido, versão diferente, ID duplicado ou ID extra falha
  antes da execução nativa.
- [ ] A decisão preserva `MATH` inteiro; não o reduz silenciosamente a `+/-`.

### M02 — Criar pacote, configuração e CLI

**Objetivo:** disponibilizar uma entrada única com dados explícitos e erros
claros, sem lógica das ferramentas nesta camada.

**Arquivos:** completar `pyproject.toml` e criar
`mutation_analysis/__main__.py`, `cli.py`, `config.py`,
`examples/project-config.example.json` e completar `tests/test_config.py`.

**Implementação:** usar `argparse` e `dataclass(frozen=True)`. Definir
`ProjectConfig` com os campos da seção anterior; `load_config(path)` rejeita
chaves desconhecidas, listas vazias de raízes/comandos, SHA que não seja
commit completo, caminhos relativos inseguros e versões/perfis divergentes.
`repository_path`, `dockerfile` e `build_context` podem ser caminhos
absolutos locais de entrada, mas devem existir. Passar estruturas tipadas às
outras camadas. Exemplo de fronteira:

```python
def load_config(path: Path) -> ProjectConfig:
    data = json.loads(path.read_text(encoding="utf-8"))
    require_exact_keys(data, allowed_keys_for(data["language"]))
    return ProjectConfig.from_mapping(data)
```

**Critérios de aceite:**

- [ ] `python -m mutation_analysis --help` e `mutation-analysis --help`
  mostram os sete comandos e retornam zero.
- [ ] `validate` aceita o exemplo somente após preenchimento de entradas
  locais válidas; erros apontam o campo exato.
- [ ] Testes cobrem campos ausentes/extras, SHA, paths, comandos, linguagem e
  perfil inválidos, `class_output_paths` Java vazios e rejeição do campo
  removido `container_sysctls`, inclusive vazio; a CLI não executa Docker ao validar.

### M03 — Preservar artefatos sem sobrescrita

**Objetivo:** impedir que uma execução apague evidência anterior.

**Arquivos:** criar `mutation_analysis/paths.py`,
`artifacts.py` e `tests/test_artifacts.py`.

**Implementação:** portar a validação de caminhos do legado e a escrita
atômica `write_immutable_bytes` com criação exclusiva. Implementar
`write_json_once`, `write_file_once` e `write_report_projection`; estas
funções aceitam somente caminhos dentro da raiz de saída, rejeitam
`..`/symlinks e serializam JSON UTF-8 com chaves ordenadas. `report.json` e
`report.md` podem ser reconstruídos; os demais artefatos não. Não copiar
`attempt-1/attempt-2` nem os contratos CSV do piloto.

**Critérios de aceite:**

- [ ] Segundo write no mesmo artefato falha sem alterar bytes.
- [ ] Path traversal, caminho absoluto e symlink para fora da raiz falham.
- [ ] Relatório é reconstruível a partir de artefatos preservados, sem
  modificar entradas ou logs.

### M04 — Portar inventário e janelas Git

**Objetivo:** produzir `scopes.json` sem consultar data de arquivo ou
relatório de ferramenta.

**Arquivos:** criar `mutation_analysis/history_scopes.py` e
`tests/test_history_scopes.py`.

**Implementação:** portar do legado `build_temporal_scopes`,
`subtract_calendar_months` e a camada Git que lê árvore e histórico.
Restringir a extensão `.java` ou `.py` conforme `language` e às
`production_roots`, removendo `excluded_paths`. Adaptar o validador do
legado para aceitar `.` somente como raiz de produção explícita. Percorrer
até a raiz por
`first-parent`, usar `committer_date` UTC, corte inclusivo, renomeação com
limiar Git de 50%, cópia como nova linhagem e evento mais próximo por
distância entre os que caem na janela. O SHA âncora deve ser `HEAD` do
checkout fornecido, com árvore limpa; a ferramenta não muda de branch.

**Esclarecimento autorizado em 3 de outubro de 2026:** o responsável aprovou
o reaproveitamento seletivo do T06 da branch `feat/temporal-extractor`
(`a9c8e86d1a711a78735d3a7bd967d66faae85c83`), com os testes e a documentação
que tragam ganho. Usar `--no-rename-empty`: arquivos vazios não formam pares
de renomeação/cópia e uma adição vazia inicia sua própria linhagem. Empate
entre origens de cópia não bloqueia quando ambas iniciam a linhagem no mesmo
evento de destino, sem herdar o histórico de nenhuma origem. Empate com a
mesma porcentagem Git que envolva renomeação continua bloqueando, inclusive
entre renomeação e cópia; conferir a alternativa repetindo o diff sem a
origem escolhida. A regra vale para todos os candidatos, sem excluir arquivos
de produção. Ler os diffs juntos, com `-l0`, mantendo as verificações atuais
de checkout, objetos, timeout e os contratos JSON. Essa autorização não
constitui aprovação de pesquisa do candidato nem qualificação do perfil.

```python
scopes = build_temporal_scopes(
    repository_path=config.repository_path,
    anchor_revision=config.anchor_sha,
    production_roots=config.production_roots,
    excluded_paths=config.excluded_paths,
)
assert set(scopes.source_paths("3")) <= set(scopes.source_paths("6"))
```

**Critérios de aceite:**

- [ ] `full` contém todos os arquivos elegíveis presentes na árvore âncora;
  nenhum arquivo apagado antes dela entra.
- [ ] Testes Git reais cobrem renomeação, cópia, data fora de ordem, mudança
  só de permissão, limite exato e janela vazia; demonstram
  `3 ⊆ 6 ⊆ 9 ⊆ 12 ⊆ full`.
- [ ] Cada arquivo de janela registra SHA, data UTC e distância do evento;
  histórico raso, linhagem ambígua ou checkout divergente bloqueia.

### M05 — Portar o executor Docker

**Objetivo:** executar comandos nativos em cópia descartável e guardar
recibos completos, independente dos contratos do piloto.

**Arquivos:** criar `mutation_analysis/oci_executor.py` e
`tests/test_oci_executor.py`.

**Implementação:** portar `DockerOciExecutor.build_image` e a sequência
`create → start --attach → inspect → rm` do legado. Adaptar a API para
`execute(image_digest, checkout_path, argv, cwd, env, timeout, input_files,
capture_paths, output_dir)`,
sem receber `ArtifactStore` do piloto. Montar checkout descartável em
`/workspace/repo`, arquivos de configuração em `/input` e saída em
`/output`; usar digest, usuário não privilegiado,
`--network none`, `--read-only`, `TZ=UTC` e `LANG/LC_ALL=C.UTF-8`. Preservar
stdout, stderr, exit code, inspeção e arquivos nativos. Medir a duração do
comando com relógio monotônico:

```python
start_ns = time.perf_counter_ns()
try:
    completed = subprocess.run(argv, shell=False, timeout=timeout_seconds)
finally:
    duration_seconds = (time.perf_counter_ns() - start_ns) / 1_000_000_000
```

O trecho ilustra o relógio; o código real deve manter o controle e a limpeza
de contêiner do legado mesmo em timeout. Não invocar `docker build` durante
as condições oficiais: a imagem é preparada em M06 e fixada por digest.
`input_files` é um mapa de nomes POSIX seguros para arquivos regulares
montados somente para leitura; `filter` vira `/input/filter` e
`config.toml` vira `/input/config.toml`. Verificar bytes LF e permissão de
execução necessários ao projeto após a cópia, inclusive em host Windows;
se não forem preservados, bloquear em vez de alterar o projeto original.
`capture_paths` lista arquivos/diretórios relativos da cópia descartável que
devem ser preservados em `native/workspace/` antes de apagá-la; M07 usa
`class_output_paths` para obter classes compiladas. Rejeitar symlinks que
saiam da cópia e qualquer path não configurado.

**Critérios de aceite:**

- [ ] Teste com Docker Linux disponível prova rede desligada, UID não root,
  cópia descartável e logs preservados; indisponibilidade do Docker é
  relatada como prova OCI não executada, não como sucesso.
- [ ] Timeout e saída diferente de zero geram recibos distintos; contêiner é
  removido sem perder evidência.
- [ ] Nenhum comando do projeto roda no host ou com `shell=True`.

### M06 — Preparar imagem e provar a suíte original

**Objetivo:** congelar o ambiente e comprovar que a suíte inteira executa
limpa antes de qualquer mutação.

**Arquivos:** criar `mutation_analysis/baseline.py` e
`tests/test_baseline.py`.

**Implementação:** `baseline` valida o checkout, constrói a imagem com
`dockerfile`/`build_context`, guarda `--iidfile`, logs e digest; depois
executa `baseline_argv` no executor M05 com rede desligada. Registrar em
`project.lock.json` o digest, SHA, comandos, perfil e limites de tempo; a
versão efetiva da ferramenta é acrescentada à decisão de qualificação. A
preparação de dependências ocorre
na construção da imagem; executar a suíte em modo offline. Não aplicar ajustes
`sysctl`. Se uma execução real demonstrar necessidade desse suporte, preservar
a falha e submeter sua reconsideração ao responsável antes de implementá-lo.

**Critérios de aceite:**

- [ ] `project.lock.json` e recibos indicam mesma imagem e SHA usados pelo
  baseline, com saída nativa da suíte completa.
- [ ] Falha, timeout ou execução parcial marca candidato
  `blocked` e impede `qualify/run`.
- [ ] O checkout original permanece sem alterações, inclusive após falha.

### M07 — Mapear arquivos Java para classes PIT

**Objetivo:** traduzir os arquivos da janela para classes compiladas, sem
incluir outra produção por coincidência de prefixo.

**Arquivos:** criar `mutation_analysis/java_mapping.py` e
`tests/test_java_mapping.py`.

**Implementação:** executar `build_argv` no Docker M05 e preservar os
diretórios `class_output_paths` em `native/workspace/`. Ler no host os
metadados de cada `.class` com um parser pequeno do formato de classe
(constant pool, `this_class` e atributo `SourceFile`), sem executar
bytecode no host. Vincular a classe binária e seu `SourceFile`/pacote ao
arquivo canônico no SHA;
registrar classes internas no mesmo arquivo. Não inferir apenas do basename
nem usar o glob amplo `Foo*` se ele alcançar `Foobar`. Emitir um mapa
`source_path -> [binary_class_name]` e um filtro com classes exatas. PIT pode
receber globs apenas se a prova nativa demonstrar que não incluem outra
classe; o relatório é sempre auditado contra o mapa.

**Critérios de aceite:**

- [ ] Fixture com classe interna, classe homônima em outro pacote e
  `Foo/Foobar` mostra mapeamento sem colisões.
- [ ] Testes do parser cobrem atributos `SourceFile`, classes internas,
  entradas desconhecidas do constant pool e arquivos truncados; formato
  desconhecido bloqueia com erro explícito.
- [ ] Classe sem fonte verificável ou arquivo com duas fontes possíveis
  bloqueia o candidato; não é descartado silenciosamente.
- [ ] Escopo vazio não gera filtro amplo nem inicia PIT.

### M08 — Configurar e qualificar PIT

**Objetivo:** executar apenas os três mutadores selecionados nas classes de
M07, com enumeração e resultado nativos rastreáveis.

**Arquivos:** criar `mutation_analysis/pit.py`,
`tests/test_pit.py` e completar `tests/fixtures/java-maven/` e
`tests/fixtures/java-gradle/`.

**Implementação:** usar `pit_argv` fornecido para o projeto (Maven ou Gradle)
com `{filter}` resolvido. Gerar a configuração nativa a partir dos três IDs,
classes M07, formato XML, diretório `/output/raw`, uma thread,
`timeoutFactor=1.25`, `timeoutConstant=4000` e versão 1.24.0. Para
Maven, tomar `materialize_pit_filter` do legado como referência
de XML, substituindo `ALL` pela lista fixa. Para Gradle, gerar um init script
Groovy que, após a avaliação dos projetos, configura a extensão
`info.solidsoft.pitest` com `pitestVersion=1.24.0`,
`targetClasses=<classes exatas>`, `mutators=<três IDs>`,
`outputFormats=['XML']`, `timestampedReports=false` e
`reportDir=/output/raw`; não editar `build.gradle` do candidato. A versão do
plugin Gradle do candidato é registrada, mas não altera a versão do PIT.
Exigir prova de que o comando Maven **ou Gradle** realmente consumiu essas
opções; um arquivo gerado e ignorado não serve. Não configurar `targetTests`
ou exclusões para reduzir a suíte. Guardar configuração, comando, versão e XML.
Em Maven, usar `pit.dryRun=true` na qualificação para enumerar oportunidades
antes da execução real. Em Gradle, se o plugin do candidato não expuser esse
modo, usar o XML **completo** da execução nativa para inventariar
oportunidades e resultados, registrando que não houve enumeração separada;
não inventar uma API do plugin. Verificar classe e mutador de cada registro
contra o perfil e o mapa. Não filtrar um relatório amplo depois para fingir
execução restrita.

```xml
<pitest.mutators>CONDITIONALS_BOUNDARY,NEGATE_CONDITIONALS,MATH</pitest.mutators>
```

O trecho é uma propriedade do perfil Maven, não um arquivo completo. Para
Gradle, emitir os mesmos valores na extensão `pitest` do init script, usando
`SetProperty.set` para listas e versão; escapar nomes de classes validados
antes de gerar texto Groovy. Se a versão do plugin do candidato não respeitar
o init script, bloquear esse candidato e registrar a saída nativa.

**Critérios de aceite:**

- [ ] As fixtures Maven e Gradle têm oportunidade de comparação, condição e
  aritmética; a enumeração e a execução são nativas e preservadas.
- [ ] O XML real contém somente classes selecionadas e mutadores do perfil;
  classes/IDs inesperados ou relatório parcial bloqueiam a qualificação.
- [ ] Ao menos um mutante tem resultado executado; parser de XML e fixture
  antiga isolados não satisfazem este critério.
- [ ] `MATH` é contabilizado em todo o seu alcance nativo, sem seleção por
  operador aritmético de origem.

### M09 — Mapear arquivos Python para Cosmic Ray

**Objetivo:** selecionar exatamente os arquivos `.py` de cada escopo sem
retirar testes ou dependências do projeto.

**Arquivos:** criar `mutation_analysis/python_mapping.py` e
`tests/test_python_mapping.py`.

**Implementação:** um arquivo selecionado gera **uma sessão Cosmic Ray** com
`module-path` igual ao seu caminho relativo; a suíte completa continua em
`test-command`. Essa opção simples evita um filtro de pacote amplo e permite
auditar cada arquivo. Ordenar os arquivos por caminho; registrar cada sessão
e seu arquivo. Não remover/renomear módulos. Se o Cosmic Ray não aceitar um
arquivo ou incluir outros, bloquear esse candidato.

**Critérios de aceite:**

- [x] Fixture com arquivo selecionado e não selecionado prova que o `dump`
  nativo só enumera o selecionado.
- [x] Imports e testes continuam disponíveis na cópia descartável.
- [x] Janela vazia não cria sessão Cosmic Ray.

### M10 — Configurar e qualificar Cosmic Ray

**Objetivo:** enumerar e executar o perfil Python fixo, preservando a
sessão e todos os resultados nativos.

**Arquivos:** criar `mutation_analysis/cosmic_ray.py`,
`tests/test_cosmic_ray.py` e completar `tests/fixtures/python-project/`.

**Implementação:** gerar um TOML por arquivo M09 com `module-path`,
`timeout`, `test-command` obtido de `baseline_argv` por `shlex.join` e
distribuidor `local`. Por decisão explícita do responsável em 3 de outubro
de 2026, usar um adaptador que restringe o registro de provedores **antes**
de chamar `init`, preservando as classes nativas dos dez operadores.
Registrar os dez IDs na tabela `[mutation-analysis]`, campo
`selected-operators`, do TOML. Deixar `[cosmic-ray.operators]` vazia:
a API 8.7.0 rejeita parametrizações `[{}]` para operadores sem argumentos
e inclui automaticamente todos os operadores instalados sem argumentos.
O adaptador valida versão, lista fixa e ausência de argumentos externos;
não modifica a instalação nem filtra uma sessão já gerada.
Executar `cosmic-ray operators`, `init`, `dump`, `exec` e novo `dump`;
preservar TOML, SQLite, saída e tempos de `init` e `exec`. Não executar
`init --force` sobre uma sessão existente. A duração da condição soma
`init + exec` de todos os arquivos; geração/filtragem entra no custo.
`dump` e normalização têm tempos registrados à parte.

Por decisão posterior do responsável em 3 de outubro de 2026, durante `exec`
o adaptador também instala o observador de `mutation_analysis/cosmic_timeout.py`.
Ele conserva `run_tests` e o distribuidor nativos e observa `TimeoutExpired`
em `communicate`. Grava `test-events.jsonl`, com cabeçalho de versão/digest,
comando e limite congelados, mais uma linha por `job_id` contendo mutação,
resultado nativo, timeout observado e código de saída. Esse artefato deve
coincidir com cada job e resultado do dump/SQLite antes da normalização.

```toml
[cosmic-ray.operators]

[mutation-analysis]
selected-operators = [
  # O arquivo emitido contém os dez IDs completos, na ordem do perfil.
]
```

O trecho ilustra a estrutura; o código deve emitir os dez IDs. Não usar
`cr-filter-operators` depois de inicializar um catálogo amplo como
restrição principal.

**Critérios de aceite:**

- [x] O catálogo da instalação contém os dez IDs pedidos; o catálogo do
  adaptador contém exatamente esses dez. TOML e `dump` inicial não contêm
  IDs ou arquivos externos ao perfil/escopo.
- [x] Fixture oferece oportunidade para cada um dos dez operadores; ausência
  de oportunidade num projeto real é registrada, não fabricada.
- [x] Ao menos um resultado executado é preservado em SQLite e `dump`. Se
  um ID exigir parâmetro externo ou a sessão não for rastreável, bloquear sem
  inventar argumentos nem trocar de ferramenta.
- [x] Depois de `exec`, cada mutante enumerado tem resultado nativo
  verificável; item pendente, duplicado ou ausente torna a sessão incompleta.

**Evidência M09–M10 (3 de outubro de 2026):** comandos, resultados e relação
de cada checkbox no [README do pacote](../../../tools/mutation-analysis/README.md#m09m10-implementation-evidence--3-october-2026).
Provas com fixtures em Docker Linux comprovam implementação, não qualificam
perfil de pesquisa nem candidato real. M11 e a validação científica permanecem
pendentes.

### M11 — Normalizar mutantes, status e escore

**Objetivo:** produzir `mutants.jsonl` com a mesma identidade estrutural em
`full` e em qualquer janela que contenha o mutante.

**Arquivos:** criar `mutation_analysis/results.py` e
`tests/test_results.py`.

**Implementação:** a chave não contém janela, repetição nem status. Para PIT,
usar `source_path`, classe, método, assinatura, linha, mutador, índices e
blocos do XML. Para Cosmic Ray, usar caminho, operador, ocorrência, início,
fim e argumentos do `dump`; `job_id` fica apenas como evidência nativa.
Serializar a tupla de forma canônica, ordenar e rejeitar colisões. Preservar
`native_status` e mapear somente valores comprovados: PIT `KILLED`,
`SURVIVED`, `NO_COVERAGE`, `TIMED_OUT`, `NON_VIABLE`,
`MEMORY_ERROR` e `RUN_ERROR`; Cosmic Ray `killed` e `survived`
com `worker_outcome=normal`. Outros pares Cosmic Ray ficam sem
normalização até prova de seu significado. Não presumir que `incompetent`
é timeout, nem que um `killed` representa sempre uma falha de teste: a
documentação nativa permite que timeout mate um mutante. Se a versão
fixada não permite separar o timeout exigido pela proposta, bloquear o
relatório oficial e pedir decisão metodológica.

O bloqueio inicial foi substituído pela autorização explícita do responsável
para estender o adaptador 8.7.0 com evidência estruturada de timeout.
`normal/killed` continua preservado como status nativo; a normalização distingue
`killed` e `timeout` usando o recibo do observador, vinculado ao mesmo job.
Não classificar `output="timeout"` por texto: uma falha pode produzir esse
mesmo stdout. Evidência ausente, parcial, duplicada, de contrato divergente
ou incompatível com o dump bloqueia qualquer normalização Python, inclusive
desenvolvimento. Sessões históricas não recebem classificação presumida.

```python
denominator = killed + survived + uncovered
raw_score = None if denominator == 0 else killed / denominator
equivalent_mutants = None
```

Timeout do comando invalida a condição inteira; timeout de mutante,
inválido, erro e excluído ficam fora desse denominador e em contagens
separadas. `uncovered` exige sinal nativo, nunca inferência pela falta de
cobertura externa.

**Critérios de aceite:**

- [x] Testes de XML e `dump` reais/fixtures verificam chave igual entre
  condições e erro para duplicata, registro parcial e status desconhecido.
- [x] Zero no denominador produz escore indefinido; `EM` não vira zero nem
  gera escore ajustado.
- [x] Limitação de timeout/status Cosmic Ray é resolvida por evidência nativa
  ou permanece explicitamente bloqueada; nenhuma classificação presumida
  aparece em relatório oficial.

### M12 — Executar cinco condições e repetições

**Objetivo:** aplicar o mesmo ambiente/perfil/suíte a todos os escopos,
variando apenas os arquivos selecionados.

**Arquivos:** criar `mutation_analysis/runner.py` e
`tests/test_runner.py`.

**Implementação:** `run` compara `project.lock.json`, `scopes.json` e
`qualification/decision.json` antes de executar. Por decisão explícita do
responsável em 3 de outubro de 2026, `development` aceita checks nativos
completos com `profile.qualified=false`; `official` exige perfil qualificado
e a evidência estruturada de M11. Não inferir qualificação de fixtures.
Processar
`full, 3, 6, 9, 12`, nessa ordem. `development` cria
`development/rep-1`; `official` exige
`official/rep-1, rep-2, rep-3` independentes, cada uma com
checkout descartável e saída exclusiva. Dentro da condição, executar
arquivos Cosmic Ray em ordem. Escrever `input.json` antes de iniciar e
`result.json` só após fechar recibos e normalização. Uma interrupção deixa
`incomplete`; não sobrescrever nem reaproveitar sessão parcialmente
executada. Comparar conjuntos de identidades e status das três repetições;
diferença marca `unstable` e exige investigação antes de `report` oficial.
Para janela vazia, criar um único marcador `empty-scope`, sem três processos
fictícios. O tempo PIT mede o comando de mutação completo; o tempo Cosmic
Ray soma `init + exec` de todos os arquivos. Preparo da imagem, baseline,
`dump` e geração do relatório ficam em durações separadas.

**Critérios de aceite:**

- [x] Testes comprovam que só o filtro de arquivos muda entre condições,
  e que `official` produz três diretórios independentes.
- [x] Janela vazia, timeout, falha nativa e interrupção preservam evidências
  e não recebem estado `complete`.
- [x] Identidade ausente ou status divergente entre repetições marca
  `unstable`; nenhum dado instável entra no agregado oficial.

**Evidência inicial M11–M12 (3 de outubro de 2026, anterior ao observador):** comandos, resultados e prova de
cada checkbox no [README do pacote](../../../tools/mutation-analysis/README.md#m11m12-implementation-evidence--3-october-2026).
Suíte final: 126 testes, 11 opcionais nativos ignorados, saída 0; esses skips
não são provas. M11 teve dez testes sem skips, incluindo uma prova OCI da
colisão de timeout/stdout. M12 teve duas provas Docker sem skips, com cinco
condições de desenvolvimento em cada fixture Java/Python. Repetições oficiais
e instabilidade foram verificadas em testes locais identificados como fixtures;
nenhuma medição oficial foi executada. O bloqueio oficial Python foi mantido
por decisão explícita, e ambos os perfis continuam não qualificados.

**Extensão posterior autorizada:** comandos e resultados no
[README do observador](../../../tools/mutation-analysis/README.md#structured-cosmic-ray-timeout-observation--3-october-2026).
A prova nativa distingue timeout e falha com stdout idêntico e inclui um
sobrevivente: cinco condições `development`, cada uma com três mutantes,
`killed=1`, `timeout=1`, `survived=1`, escore `0.5` e `EM=null`.
Outra prova nativa mantém os dez operadores, arquivos, imports, suíte e
SQLite/dumps da fixture M10. Suíte local final: 133 testes, 12 opcionais
nativos ignorados, saída 0. O bloqueio de status é resolvido para sessões
novas com recibo estruturado válido; sessões históricas continuam bloqueadas.
Ambos os perfis permanecem não qualificados; nenhuma coleta oficial foi feita.

### M13 — Registrar o corpus sem escolha automática

**Objetivo:** documentar quais candidatos têm condições reais para a frente
de mutação.

**Arquivos:** criar `mutation_analysis/corpus.py`,
`tests/test_corpus.py` e o artefato gerado
`OUTPUT/corpus/mutation-corpus.json`.

**Implementação:** ler a lista de projetos fornecida pelo responsável e
anexar, para cada um, referência à triagem geral, SHA, idioma, build, suíte
original, histórico completo e decisão de qualificação. Os CSVs existentes
em `data/input/` e `data/processed/` são apenas triagem: contagem de testes
não prova execução limpa. Marcar `accepted` apenas após M06, M08/M10 e
uma execução `development`; caso contrário `rejected` ou `blocked`,
com motivo e evidência. Não selecionar um único arquivo conveniente no
lugar do `full`.
`PROJECT-LIST.json` é uma lista JSON de caminhos de `PROJECT.json`, sem
metadados extras; `corpus` percorre a lista na ordem dada e escreve um único
`OUTPUT/corpus/mutation-corpus.json`.

**Critérios de aceite:**

- [ ] Cada candidato tem decisão e caminhos de evidência verificáveis.
- [ ] A ausência de projetos indicados pelo responsável é um bloqueio
  explícito; o agente não inventa corpus nem considera triagem como aceite.
- [ ] Antes de lote oficial, há ao menos um candidato Java e um Python
  qualificados ou um relatório claro do que impede cada linguagem.

### M14 — Gerar comparação temporal

**Objetivo:** produzir `report.json` e `report.md` por projeto sem alterar
resultados nativos.

**Arquivos:** criar `mutation_analysis/report.py` e
`tests/test_report.py`.

**Implementação:** para cada condição completa, mostrar total gerado,
contagens por status e escore bruto; para três repetições estáveis, mostrar
as três durações, mediana, mínimo, máximo e amplitude. Intersectar por
identidade os mutantes mortos/sobreviventes de `full` com cada janela;
separar presentes, ausentes, não mapeáveis e mudanças de status.
Relatar economia de tempo ao lado da perda de mutantes/resultados, sem
limiar universal. `report --mode development` gera relatório marcado
`não oficial`; `report --mode official` recusa condição `blocked`,
`incomplete` ou
`unstable`. Não somar escores Java e Python.
`report.json`/`report.md` incluem o campo/modo visível e são reconstruídos
somente dos diretórios daquele modo; gerar um modo pode substituir a
projeção do outro, nunca seus artefatos de execução.

**Critérios de aceite:**

- [ ] Fixture com identidades conhecidas comprova interseções e contagens,
  inclusive mutante ausente e escore indefinido.
- [ ] Mediana, mínimo, máximo e amplitude conferem com as três durações
  brutas; relatório identifica origem de cada dado.
- [ ] Saída reproduzível em segunda geração, sem mudar evidência imutável.

### M15 — Documentar operação e limites

**Objetivo:** permitir que outro membro do grupo reproduza a ferramenta
sem consultar o plano do piloto.

**Arquivos:** completar `tools/mutation-analysis/README.md` e ajustar
somente os trechos pertinentes de
`docs/research/full-specification.md`.

**Implementação:** explicar configuração, comandos, estrutura de saída,
perfis e exemplos antes/depois, execução Docker, filtro por janela, escore
bruto, equivalência desconhecida, estados bloqueados e diferença entre
desenvolvimento e medição oficial. Alinhar as passagens da especificação
geral que ainda orientam MutPy, `go` integrado ou ajuste futuro por EM.
Não reescrever as partes de cobertura/SFL nem reativar o piloto.

**Critérios de aceite:**

- [ ] Os comandos do guia correspondem à CLI e são testados em fixture.
- [ ] Exemplos distinguem valores ilustrativos de saídas nativas reais.
- [ ] A busca por instruções incompatíveis nos trechos de mutação da
  especificação geral não encontra regra antiga ativa.

### M16 — Fazer a prova real ponta a ponta

**Objetivo:** demonstrar que o caminho completo funciona em pelo menos um
projeto Java e um Python indicados pelo responsável.

**Arquivos:** não criar código novo por padrão; preservar os artefatos em
`OUTPUT/<project_id>/` e registrar no `README.md` os comandos executados,
versões, resultados e limitações observadas.

**Implementação:** com candidatos aceitos, executar
`validate → scopes → baseline → qualify → run --mode development → report --mode development`
nos cinco escopos de cada linguagem. Conferir manualmente amostras dos
filtros e dos registros nativos contra `mutants.jsonl`. A prova usa uma
repetição por condição e **não** constitui medição oficial. Esta task termina
com a prova de desenvolvimento e a ferramenta pronta. A coleta oficial por
`run --mode official` exige uma tarefa posterior explícita e três repetições
por condição; não iniciá-la por inferência.

**Critérios de aceite:**

- [ ] Há evidência real para SHA, suíte, imagem, perfil, cinco escopos,
  filtros nativos, execuções, identidades e relatório em Java e Python.
- [ ] Falhas de ferramenta, ausência de candidato ou limitação de status
  aparecem como bloqueio, com logs preservados; não são mascaradas por
  fixtures ou pela branch antiga.
- [ ] O agente informa o que está implementado, testado localmente,
  qualificado em OCI e ainda não validado cientificamente, sem fazer commit.

## Condição para encerrar a implementação

A ferramenta só está pronta para medições oficiais se os perfis forem
qualificados nas versões fixadas, houver candidatos com suíte completa
limpa, os filtros operarem **antes** da execução dos mutantes, a identidade e
os status forem rastreáveis e a prova M16 produzir resultados válidos nas
duas linguagens. Se uma dessas condições falhar, conservar os artefatos e
interromper apenas as tasks dependentes. Passar em testes unitários não
comprova a hipótese científica do projeto.
