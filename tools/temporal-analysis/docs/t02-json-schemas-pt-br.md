# T02: Schemas JSON e Exemplos — Guia de Revisão

> **Task:** T02 do [plano de implementação](../../../docs/methodology/temporal-analysis-implementation-plan-pt-br.md)
> (Seções 4.2, 4.3, 7 e 10).
>
> **Situação:** implementada em 15/09/2026, nas cinco sessões da Seção 2. Algumas
> escolhas cobrem lacunas do plano e precisam ser confirmadas com o Nicholas
> (Seção 10.6).
>
> **Registro metodológico:** Seção 3 de
> [Metodologia e Progresso da Implementação do Piloto](../../../docs/methodology/temporal-analysis-implementation-progress-pt-br.md).

Este guia explica o que a T02 entrega, como cada arquivo funciona, quais
decisões foram tomadas e como verificar o resultado. Ele é atualizado a cada
sessão da task.

---

## 1. O que a task pede

Os estágios do piloto conversam por arquivos JSON: o `preflight` lê o manifesto
preliminar e os perfis e escreve o qualificado, o `prepare` lê o qualificado e
escreve o bloqueado, e assim por diante. Se um desses arquivos tiver um campo
errado, o piloto precisa parar **antes** de gastar horas executando ferramentas,
e dizer exatamente qual campo está errado e por quê.

A T02 cria essa proteção. Para cada documento JSON do piloto, ela escreve um
**JSON Schema**: um arquivo que descreve, de um jeito que um programa consegue
conferir, quais campos existem, quais são obrigatórios e quais valores cada um
aceita. Uma comparação útil é um formulário oficial: o schema é o modelo do
formulário, e o validador é o atendente que confere cada campo e devolve a lista
com **todos** os problemas de uma vez, e não um por vez.

A T02 não executa nenhum estágio. Ela entrega os contratos e o código que os
confere; os estágios passam a usá-los nas tasks T21 a T24.

| Critério de aceite do plano | Como foi atendido |
|---|---|
| O exemplo preliminar segue as seis posições fixas | `check_preliminary_profiles` exige Java Csv/Jsoup/Codec e Python tornado/luigi/scrapy, nessa ordem, e `load_preliminary_with_profiles` aplica a regra aos arquivos (Seção 8.12) |
| Cada documento válido passa no schema | Um exemplo válido por documento: o preliminar em `examples/` e os demais, fictícios, em `tests/fixtures/` (Seção 9.5) |
| Chave duplicada falha com campo e motivo | Sim (Seção 8.5) |
| Campo desconhecido falha com campo e motivo | Sim, em todos os objetos |
| Tipo incorreto falha com campo e motivo | Sim, com a ressalva de `1.0` e `30.0` (Seção 12) |
| Referência inválida falha com campo e motivo | Unidade → ambiente; condição → unidade, ambiente, perfil de ferramenta, mapeamento e inventário; oportunidade → catálogo; decisão → solicitação (Seção 8.12) |
| Placeholder não resolvido falha com campo e motivo | Tipos estritos (versões, IDs, SHAs, digests, datas, tokens de comando) e busca de `TODO`, `TBD`, `FIXME`, `CHANGEME`, `PLACEHOLDER` e `${` nos documentos de configuração |
| Qualificado e bloqueado preservam a proveniência | O bloqueado reutiliza as definições do qualificado, e `check_locked_preserves_qualified` exige os mesmos valores em todos os campos, exceto `stage` |
| Casos válidos e inválidos por schema, incluindo decisão pendente e tentativa sem início nativo | 18 documentos válidos, 18 variações válidas e 248 variações inválidas; a decisão pendente é `decision-request-environment-correction.json`, e a tentativa sem início nativo é `result-without-native-start.json` |

---

## 2. Sessões da task

| Sessão | Conteúdo | Situação |
|---|---|---|
| 1 | Leitura e validação de JSON, tipos comuns e manifesto preliminar | Concluída em 14/09/2026 |
| 2 | Perfis de projeto e de ferramenta | Concluída em 15/09/2026 |
| 3 | Manifestos qualificado e bloqueado | Concluída em 15/09/2026 |
| 4 | Inventários, catálogo e oportunidades, solicitações e decisões, tentativa, recibo e resultado | Concluída em 15/09/2026 |
| 5 | Regras semânticas (correlações, ordem dos perfis, referências e placeholders), testes finais e documentação completa | Concluída em 15/09/2026 |

---

## 3. Arquivos

### 3.1. Sessão 1

| Arquivo | Papel |
|---|---|
| `pyproject.toml` (alterado) | Declara as dependências `jsonschema` e `referencing` e inclui os schemas no pacote |
| `temporal_analysis/json_documents.py` | Lê arquivos JSON e os valida contra um schema |
| `temporal_analysis/schemas/common.schema.json` | Tipos comuns a vários documentos; na sessão 1, o caminho relativo |
| `temporal_analysis/schemas/manifest-preliminary.schema.json` | Contrato do manifesto preliminar |
| `examples/pilot-input.json` | Exemplo estrutural do manifesto preliminar, igual ao da Seção 4.2.1 do plano |
| `tests/test_json_documents.py` | Testes automáticos da leitura e do manifesto preliminar |
| `docs/t02-json-schemas-pt-br.md` | Este guia |
| `README.md` (alterado) | Dependências, estrutura e comando de testes |
| `docs/t01-command-line-pt-br.md` (alterado) | Nota na Seção 8.1: os testes passam a usar o Python do ambiente virtual |

O exemplo cita seis perfis em `profiles/` que **ainda não existem**. Como diz o
plano, ele mostra a estrutura do preliminar e não afirma que os perfis ou as
ferramentas já foram implementados.

### 3.2. Sessão 2

| Arquivo | Papel |
|---|---|
| `temporal_analysis/schemas/common.schema.json` (ampliado) | Novos tipos comuns: slug, versão exata, usuário do contêiner, enumerações e o objeto Command |
| `temporal_analysis/schemas/tool-profile.schema.json` | Contrato do perfil de ferramenta |
| `temporal_analysis/schemas/project-profile.schema.json` | Contrato do perfil de projeto |
| `temporal_analysis/json_documents.py` (alterado) | Tradução legível dos erros de `not` |
| `tests/document_cases.py` | Funções auxiliares compartilhadas pelos testes de schema |
| `tests/test_json_documents.py` (alterado) | Passa a usar `document_cases.py`, com os mesmos casos |
| `tests/test_profiles.py` | Testes dos perfis e do objeto Command |
| `tests/fixtures/profiles/java-project-profile.json` | Perfil de projeto **fictício**, usado só nos testes |
| `tests/fixtures/README.md` | Identifica os arquivos de `tests/fixtures/` como fictícios |

Nenhum perfil real foi criado. Os perfis reais, com versões, comandos e
evidências verificados, são entregues pelas tasks de integração (T07, T10 e T12
a T19).

### 3.3. Sessão 3

| Arquivo | Papel |
|---|---|
| `temporal_analysis/schemas/common.schema.json` (ampliado) | `artifact-path`, SHA Git, timestamp, digest OCI, papel, janela, IDs de unidade e de condição |
| `temporal_analysis/schemas/manifest-preliminary.schema.json` (alterado) | `screening` passou para `$defs`, para ser reutilizado |
| `temporal_analysis/schemas/manifest-qualified.schema.json` | Contrato do manifesto qualificado, com Unit, PreparedUnit e ambiente resolvido |
| `temporal_analysis/schemas/manifest-locked.schema.json` | Contrato do manifesto bloqueado, com as 30 condições |
| `tests/manifest_fixtures.py` | Constrói os manifestos fictícios a partir da fixture de perfil e grava os exemplos |
| `tests/fixtures/manifests/manifest-qualified.json` e `manifest-locked.json` | Exemplos gerados pelo construtor |
| `tests/test_manifests.py` | Testes dos dois manifestos |

### 3.4. Sessão 4

| Arquivo | Papel |
|---|---|
| `temporal_analysis/schemas/common.schema.json` (ampliado) | Chave de qualificação, número da tentativa, números de linha e versões anuláveis dos tipos |
| `temporal_analysis/schemas/attempt.schema.json`, `native-exit.schema.json` e `result.schema.json` | Tentativa, recibo e resultado (Seções 4.3 e 4.4 do plano) |
| `temporal_analysis/schemas/coverage-inventory.schema.json`, `test-inventory.schema.json`, `entity-inventory.schema.json` e `ground-truth.schema.json` | Inventários de cobertura e de SFL (Seções 6.2 e 6.4) |
| `temporal_analysis/schemas/operator-catalog.schema.json` e `mutation-opportunities.schema.json` | Catálogo de operadores e oportunidades de mutação (Seção 6.3) |
| `temporal_analysis/schemas/decision-request.schema.json` e `decisions.schema.json` | Solicitação e registro de decisões humanas (Seção 4.2.3) |
| `temporal_analysis/json_documents.py` (alterado) | Tradução de `oneOf` e ordenação natural dos problemas |
| `tests/fixtures/records/` e `tests/fixtures/inventories/` | 14 documentos fictícios válidos |
| `tests/test_records.py` e `tests/test_inventories.py` | Testes desses documentos |

### 3.5. Sessão 5

| Arquivo | Papel |
|---|---|
| `temporal_analysis/document_rules.py` | Regras semânticas e verificações entre documentos |
| `tests/test_document_rules.py` | Testes das regras |
| `tests/document_cases.py` (alterado) | `assert_invalid_cases` passou a aceitar a função de validação |
| `tests/fixtures/README.md`, `README.md` e este guia (alterados) | Documentação final da task |

> **Depois da T02:** a T06 acrescentou um 18º schema, `history-evidence`, com
> a versão e as opções do Git usadas na mineração, e sua regra semântica em
> `document_rules.py`. Ele está descrito no
> [guia da T06](t06-history-mining-pt-br.md#9-o-que-é-gravado).

---

## 4. JSON Schema em poucos minutos

Um schema é, ele mesmo, um arquivo JSON. Cada chave dele é uma palavra-chave com
uma regra. As usadas até aqui:

| Palavra-chave | O que exige | Exemplo |
|---|---|---|
| `$schema` | Qual versão do padrão JSON Schema o arquivo segue | Draft 2020-12 |
| `$id` | Nome único do schema, usado para um schema citar outro | `urn:tcc-c18:temporal-analysis:manifest-preliminary` |
| `type` | Tipo do valor: `object`, `array`, `string`, `integer` etc. | A raiz de todo documento é `object` |
| `required` | Campos que precisam existir | Os cinco campos da raiz do preliminar |
| `properties` | A regra de cada campo | Uma regra por campo |
| `additionalProperties: false` | Nenhum campo além dos listados em `properties` | Todos os objetos dos contratos |
| `const` | Um único valor aceito | `network` só aceita `"none"` |
| `enum` | Um valor de uma lista | `language` aceita `"java"` ou `"python"` |
| `minimum` e `maximum` | Menor e maior número aceitos | Códigos de saída de 0 a 255 |
| `minItems` e `maxItems` | Tamanho mínimo e máximo de um array | Exatamente 6 perfis no preliminar |
| `minProperties` e `maxProperties` | Quantidade mínima e máxima de campos de um objeto | `status_mapping` vazio fora de mutação |
| `uniqueItems` | Nenhum item repetido | Perfis distintos |
| `items` | A regra de cada item de um array | Cada perfil é um caminho relativo |
| `propertyNames` | A regra dos **nomes** dos campos de um objeto | Nomes de variáveis de ambiente em `env` |
| `pattern` | Uma expressão regular que o texto precisa satisfazer | Regra do caminho relativo |
| `$defs` e `$ref` | Definir uma regra uma vez e reutilizá-la em outro lugar | Todos os comandos reutilizam `command` |
| `if`, `then` e `else` | Regras que dependem de outro campo do mesmo objeto | Campos de mutação exigidos só quando `track` é `mutation` |
| `not` | Inverte uma regra; `"not": {}` nunca é satisfeito | Proíbe `image_digest` no perfil de projeto |
| `oneOf` | Exatamente uma das regras listadas | Tentativa com `condition_id` **ou** `qualification_key` |
| `description` | Texto explicativo, sem efeito na validação | Também usado nas mensagens de `pattern` e `not` |

Exemplo, lido em voz alta: "o campo `stage` é obrigatório (`required`) e só aceita
o texto `preliminary` (`const`)".

---

## 5. O caminho de uma validação

```text
arquivo JSON no disco
   │
   │  read_json_document()     lê o arquivo como UTF-8
   │  parse_json_document()    converte o texto em dicionário Python; recusa
   │                           chave duplicada, NaN/Infinity e JSON malformado
   ▼
documento (dict)
   │
   │  validate_document(documento, "project-profile", origem)
   │     ├── _validator()      busca o schema pelo nome, no registro de schemas
   │     ├── iter_errors()     o jsonschema lista TODOS os erros
   │     └── _problems_from()  traduz cada erro em (campo, motivo)
   ▼
nenhum problema → retorna      algum problema → InvalidDocumentError
```

`load_document()` junta as duas metades: lê o arquivo e valida.

Depois da estrutura vem a camada semântica (Seção 8.11), que só roda em documento
estruturalmente válido:

```text
check_document(documento, "manifest-locked", origem)
   ├── validate_document()     estrutura (acima)
   └── semantic_problems()     datas reais, placeholders e regras do documento
load_checked_document(caminho, schema)   o mesmo, lendo o arquivo
```

Exemplo real de saída, com um preliminar que tem seis erros:

```text
manifest.json is invalid:
  $.notes: unknown field
  $.project_profiles[0]: 'C:/profiles/java-csv.json' must be a relative path that uses '/', without an absolute path, drive letter, URI scheme, backslash, empty segment, '.' or '..'
  $.project_profiles[1]: 'profiles\\java-jsoup.json' must be a relative path that uses '/', without an absolute path, drive letter, URI scheme, backslash, empty segment, '.' or '..'
  $.queue_version: 1 was expected
  $.screening.minimum_age_months: 24 was expected
  $.stage: required field is missing
```

E com a fixture de perfil depois de seis alterações (usuário `root`, digest antes
da construção, versão `latest`, `{bug_id}` num comando de ferramenta, campo de
mutação no SFL e mutação sem `enumerate_command`):

```text
broken-profile.json is invalid:
  $.environment.image_digest: recorded only after the image is built, so it is not allowed in a project profile
  $.environment.user: 'root' must be a container user other than root: a name or uid, optionally followed by ':' and a group name or gid, where no part is root or 0
  $.tools[0].run_command.argv[1]: '{bug_id}' must be a non-empty argument whose only '{...}' tokens are {repo}, {output} and {filter}
  $.tools[0].tool_version: 'latest' must be an exact version: letters, digits, '.', '_', '+' or '-', starting with a letter or digit, with at least one digit, and without 'latest', 'SNAPSHOT' or an 'x' wildcard segment
  $.tools[1].enumerate_command: required field is missing
  $.tools[2].mutant_timeout_seconds: only allowed when track is 'mutation'
```

O campo usa a notação do JSONPath: `$` é a raiz, `.nome` entra em um campo e
`[0]` entra no primeiro item de um array. A barra invertida aparece duplicada
porque o valor é mostrado como seria escrito em JSON.

---

## 6. `pyproject.toml`

```toml
dependencies = [
    "jsonschema==4.26.0",
    "referencing==0.37.0",
]
```

São as duas bibliotecas usadas na validação, com versões fixas (`==`). O
`jsonschema` confere documentos contra schemas; o `referencing` resolve as
citações entre schemas (`$ref`). Fixar a versão garante que todos do grupo
validem com as mesmas regras e recebam as mesmas mensagens.

A instalação também traz as dependências dessas bibliotecas: `attrs`,
`jsonschema-specifications`, `rpds-py` e, em Python anterior ao 3.13,
`typing_extensions`. Essas não estão fixadas (Seção 12).

```toml
[tool.setuptools.package-data]
temporal_analysis = ["schemas/*.json"]
```

Por padrão, o `setuptools` instala só arquivos `.py`. Esta seção manda incluir os
schemas, que o programa lê em tempo de execução. O padrão `schemas/*.json` cobre
todos os schemas novos: o pacote construído (`.whl`) contém os 17.

---

## 7. Os schemas

### 7.1. `common.schema.json`: o caminho relativo

A Seção 7 do plano define a regra de todos os caminhos do piloto: usam `/` e não
podem conter caminho absoluto, prefixo de drive, esquema URI, barra invertida,
segmento vazio, `.` ou `..`. Essa regra virou a definição `relative-path`, que
os outros schemas reutilizam com `$ref`. `repo-path` (sessão 2) e `artifact-path`
(sessão 3) a reutilizam; a diferença entre eles é só a raiz a que o caminho se
refere.

A regra é uma expressão regular. No arquivo JSON, cada `\` aparece duplicado
(`\\`), porque o JSON também usa `\` como escape. Sem a duplicação, a expressão
é:

```text
^(?![A-Za-z][A-Za-z0-9+.-]*:)(?!\.\.?(?:/|$))[^/\\\x00]+(?:/(?!\.\.?(?:/|$))[^/\\\x00]+)*$
```

| Trecho | Significado | Exemplo recusado |
|---|---|---|
| `^` e `$` | A regra vale para o texto inteiro, do início ao fim | — |
| `(?![A-Za-z][A-Za-z0-9+.-]*:)` | O texto não pode começar com letras seguidas de `:` | `C:/profiles/x.json` (drive), `https://example.org/x.json` (URI) |
| `[^/\\\x00]+` | Um segmento: um ou mais caracteres que não sejam `/`, `\` ou o caractere nulo | `/profiles/x.json` (começa com `/`, então é absoluto), `profiles\x.json` |
| `(?:/ … )*` | Zero ou mais repetições de "`/` seguido de um segmento" | `profiles//x.json` (segmento vazio), `profiles/` (termina em `/`) |
| `(?!\.\.?(?:/\|$))` | Aparece no início e depois de cada `/`: o segmento não pode ser exatamente `.` ou `..` | `../x.json`, `profiles/./x.json` |

`(?!...)` é um *lookahead* negativo: a expressão olha o que vem adiante, sem
consumir texto, e falha se aquele trecho aparecer.

O `description` da definição não muda a validação. Ele aparece na mensagem de
erro no lugar da expressão regular, que seria ilegível (Seção 8.9).

A outra metade da regra da Seção 7, "a resolução, inclusive de links
simbólicos existentes, deve permanecer na raiz indicada", não pode ser conferida
por schema, porque exige consultar o disco. Ela fica para o código que lê os
arquivos (T04 e T21).

### 7.2. `manifest-preliminary.schema.json`

| Campo | Regra no schema | Origem no plano (Seção 4.2.1) |
|---|---|---|
| raiz | Objeto; os cinco campos abaixo são obrigatórios; nenhum outro é aceito | "Todos são obrigatórios [...]; objetos rejeitam propriedades desconhecidas" |
| `manifest_schema_version` | `const: 1` | Inteiro `1` |
| `stage` | `const: "preliminary"` | `preliminary` |
| `queue_version` | `const: 1` | `1` |
| `screening` | Objeto com exatamente os três campos abaixo | Objeto `screening` |
| `screening.minimum_age_months` | `const: 24` | `24` (idade estritamente maior) |
| `screening.maximum_inactivity_months` | `const: 6` | `6` |
| `screening.minimum_collected_tests` | `const: 100` | `100` |
| `project_profiles` | Array com exatamente 6 itens distintos, cada um `relative-path` | Seis caminhos relativos ao diretório do preliminar, em ordem fixa |

**Por que `const` nos limiares, e não `minimum`:** o plano fixa os valores da
triagem. Com `const`, um preliminar não consegue usar outro limiar sem que o
schema mude, e todos os candidatos são triados com a mesma régua.

A descrição de `maximum_inactivity_months` ("meses desde o último commit") segue
o significado da opção `--max-last-commit-months` da ferramenta de triagem.

### 7.3. `common.schema.json`: tipos da sessão 2

Os perfis precisam de tipos que também vão aparecer nos manifestos e nos
registros de execução. Por isso eles ficam no schema comum:

| Tipo | Regra | Aceita | Recusa |
|---|---|---|---|
| `repo-path` | A regra de `relative-path`, relativa à raiz do repositório congelado | `src/main/java` | `/src/main/java` |
| `slug` | Letras minúsculas e dígitos, em grupos separados por um único hífen | `fixture-java` | `Fixture_Java`, `fixture--java`, `fixture-java` com quebra de linha no fim |
| `identifier` | Letras, dígitos, `.`, `_` ou `-`, começando por letra ou dígito | `Csv`, `tornado` | `Fixture Java` |
| `text` | Ao menos um caractere que não seja espaço | `Fixture: one native entity per line.` | texto vazio ou só com espaços |
| `exact-version` | Explicada abaixo | `0.8.12`, `17.0.12+7`, `v1.2.3`, `4.0.0-rc-2` | `latest`, `0.8-latest`, `0.8.x`, `0.8.13-SNAPSHOT`, `>=0.8`, `^0.8.12`, `0.8.*`, `stable`, `<version>` |
| `https-url` | `https://`, um host e nenhum espaço | `https://github.com/apache/commons-csv` | `git@github.com:apache/commons-csv.git`, `http://...` |
| `container-user` | Nome ou uid, com `:grupo` opcional; nenhuma parte é `root` ou `0` | `1000:1000`, `pilot`, `rootless` | `root`, `0`, `0:1000`, `1000:0`, `pilot:root` |
| `language` | `java` ou `python` | — | `kotlin` |
| `track` | `coverage`, `mutation` ou `sfl` | — | `tests` |
| `tool` | As oito ferramentas da Seção 7.4 do plano | `coverage.py` | `jacoco2` |
| `benchmark` | `defects4j` ou `bugsinpy` | — | `bugs-dot-jar` |
| `canonical-mutation-status` | Os sete status canônicos da Seção 7.7 do plano | `killed` | `dead` |
| `environment-variable-name` | Letras, dígitos ou `_`, sem começar por dígito | `FIXTURE_MODE` | `1BAD` |
| `argv-argument` | Não vazio; `{...}` só nos tokens `{repo}`, `{output}` e `{filter}` | `--output={output}` | texto vazio, `{workspace}`, `${HOME}`, `{bug_id}` |
| `benchmark-argv-argument` | O mesmo, aceitando também `{bug_id}` | `{bug_id}b` | `{revision}` |

**Versão exata.** O plano pede perfis "sem `latest`, intervalos de versão ou
placeholders". A regra traduz isso em sintaxe:

```text
^(?=[^0-9]*[0-9])(?![\s\S]*[Ll][Aa][Tt][Ee][Ss][Tt])(?![\s\S]*[Ss][Nn][Aa][Pp][Ss][Hh][Oo][Tt])(?![\s\S]*(?:^|[._+-])[xX](?:[._+-]|$))[A-Za-z0-9][A-Za-z0-9._+-]*(?![\s\S])
```

| Trecho | Significado |
|---|---|
| `(?=[^0-9]*[0-9])` | Tem ao menos um dígito; recusa `latest`, `stable`, `TODO` |
| `(?![\s\S]*[Ll][Aa][Tt][Ee][Ss][Tt])` | Não contém `latest`, em maiúsculas ou minúsculas |
| `(?![\s\S]*[Ss][Nn][Aa][Pp][Ss][Hh][Oo][Tt])` | Não contém `SNAPSHOT`, a versão móvel do Maven |
| `(?![\s\S]*(?:^\|[._+-])[xX](?:[._+-]\|$))` | Nenhum segmento é só `x`, como em `0.8.x` |
| `[A-Za-z0-9][A-Za-z0-9._+-]*` | Só caracteres de versão; sem espaço, `>`, `^`, `~`, `*`, `<` ou `,` |
| `(?![\s\S])` | Fim do texto |

As letras aparecem como `[Ll][Aa]...` porque o `pattern` do JSON Schema não tem
opção para ignorar maiúsculas.

**Por que `(?![\s\S])` e não `$`.** No Python, `$` também aceita uma quebra de
linha no fim: `re.search("^[a-z]+$", "abc\n")` encontra resultado. `(?![\s\S])`
significa "não existe mais nenhum caractere", ou seja, o fim real do texto. Isso
importa porque slugs entram em caminhos de evidência (Seção 4.1 do plano). A
regra de caminho da sessão 1 não precisa da troca, porque seus segmentos já
aceitam quebra de linha e a consomem.

**Usuário do contêiner.** A Seção 5 exige "usuário sem privilégios". A expressão
recusa `root` e `0` (inclusive `00`) no usuário e no grupo:

```text
^(?!(?:root|0+)(?::|(?![\s\S])))(?![^:]*:(?:root|0+)(?![\s\S]))[A-Za-z0-9_][A-Za-z0-9_.-]*(?::[A-Za-z0-9_][A-Za-z0-9_.-]*)?(?![\s\S])
```

O primeiro *lookahead* recusa usuário `root` ou `0`; o segundo recusa grupo
`root` ou `0`. `rootless` passa, porque a palavra `root` precisa terminar ali. É
uma checagem estática: a T05 ainda precisa inspecionar o usuário real do
processo.

### 7.4. `common.schema.json`: o objeto Command

Todo comando do piloto segue o objeto Command da Seção 4.2.1 do plano:

| Campo | Regra | Origem no plano |
|---|---|---|
| `argv` | Array não vazio de `argv-argument` | "array não vazio de strings, sem shell implícito"; tokens da Seção 4.2.2 |
| `cwd` | `repo-path`; `repo-root` é o valor reservado para a raiz | "repo-path ou valor reservado `repo-root`" |
| `env` | Objeto nome → texto; nomes no formato de variável de ambiente | "mapa de strings com nomes explicitamente permitidos no perfil" (interpretação na Seção 10) |
| `timeout_seconds` | Inteiro maior ou igual a 1 | "inteiro positivo" |
| `expected_exit_codes` | Array não vazio, sem repetição, de inteiros de 0 a 255 | "array de inteiros"; 0 a 255 é a faixa de códigos de saída no Linux |
| `expected_artifacts` | Array sem repetição de caminhos relativos à pasta de saída da tentativa | "array de caminhos relativos à pasta de saída da tentativa" |

`{` e `}` só podem aparecer como tokens. Assim, `${HOME}` ou `{version}` são
recusados: não existe avaliação de shell, e um texto entre chaves que não seja
token é tratado como placeholder não resolvido. A consequência é que um argumento
não pode conter chaves literais; se uma ferramenta precisar delas, o valor deve
ir para um arquivo.

**Por que existem `command` e `benchmark-command`.** A única diferença é o
`{bug_id}`, aceito só nos comandos do benchmark (Seção 10). Em JSON Schema, uma
composição (`$ref`, `allOf`) só soma regras e nunca afrouxa uma regra herdada.
Por isso não dá para partir de `command` e liberar `{bug_id}`. As duas variantes
são objetos completos, com `additionalProperties: false`, e compartilham as
definições dos outros cinco campos (`command-cwd`, `command-env`,
`command-timeout-seconds`, `command-expected-exit-codes` e
`command-expected-artifacts`). Uma alteração nesses campos vale para as duas.

### 7.5. `tool-profile.schema.json`

O perfil de ferramenta segue a Seção 4.2.2 do plano. Os caminhos são relativos
ao perfil de projeto.

| Campo | Regra |
|---|---|
| `tool_profile_id` | `slug`, seguro para uso em caminhos de evidência |
| `tool` | Uma das oito ferramentas |
| `tool_version` | `exact-version` |
| `track` | `coverage`, `mutation` ou `sfl` |
| `install_command`, `baseline_command`, `restricted_probe_command`, `run_command` | Command |
| `native_format` | `text` |
| `native_schema_path` | `relative-path` |
| `filter_contract` | Objeto com `native_entity_type`, `serialization`, `argument_binding` e `observability_check` (`text`) e `application_stage` (`instrumentation`, `collection` ou `mutation-generation`) |
| `status_mapping` | Objeto token nativo → status canônico |
| `evidence_paths` | Array sem repetição de `relative-path`; vazio até a prova real |
| `enumerate_command` | Command; só em mutação |
| `operator_catalog_path` | `relative-path`; só em mutação |
| `mutant_timeout_seconds` | Inteiro maior ou igual a 1; só em mutação |

A regra da mutação usa `if`, `then` e `else`:

```text
se track = "mutation":
    enumerate_command, operator_catalog_path e mutant_timeout_seconds são obrigatórios
    status_mapping precisa ter ao menos um item
senão:
    esses três campos são proibidos
    status_mapping precisa estar vazio
```

A proibição usa a definição interna `mutation-only`, que é
`{"description": "only allowed when track is 'mutation'", "not": {}}`. O schema
vazio `{}` aceita qualquer valor, então `not: {}` recusa qualquer valor. A
`description` vira a mensagem de erro (Seção 8.9).

### 7.6. `project-profile.schema.json`

| Campo | Regra | Origem no plano |
|---|---|---|
| `profile_id` | `slug` | Seção 4.2.2 |
| `language` | `java` ou `python` | Seções 2.1 e 7.2 |
| `repository_family_id` | `identifier`, como `Csv` ou `tornado` | Nomes das filas da proposta (Seção 3.2) |
| `repository_url` | `https-url` | Seção 7.2: "URL, não caminho" |
| `benchmark` | `defects4j` ou `bugsinpy` | Seção 7.2 |
| `production_roots` e `test_roots` | Arrays não vazios, sem repetição, de `repo-path` | Seção 4.2.2 |
| `excluded_paths` | Array sem repetição de `repo-path`; pode ser vazio | Seção 4.2.2 |
| `environment` | Objeto da tabela abaixo | Seção 4.2.2 |
| `tools` | Array não vazio de perfis de ferramenta | Seção 4.2.2 |
| `benchmark_commands` | Objeto com os seis comandos abaixo | Seção 4.2.2 e decisão da Seção 10 |

| Campo de `environment` | Regra |
|---|---|
| `environment_id` | `slug` |
| `runtime` | `const: "docker"` |
| `image_recipe_path` e `dependencies_path` | `relative-path` |
| `runtime_versions` | Objeto nome → `exact-version`, com ao menos um item |
| `user` | `container-user` |
| `locale` | `const: "C.UTF-8"` |
| `timezone` | `const: "UTC"` |
| `network` | `const: "none"` |
| `image_digest` | Proibido: o plano manda acrescentá-lo **após** a construção da imagem |

| Comando de `benchmark_commands` | Finalidade citada na Seção 4.2.2 |
|---|---|
| `list_defects_command` | Listagem de defeitos |
| `checkout_buggy_command` | Checkout da versão defeituosa |
| `checkout_fixed_command` | Checkout da versão corrigida |
| `extract_patch_command` | Extração do patch |
| `collect_tests_command` | Coleta dos testes |
| `run_tests_command` | Execução dos testes |

### 7.7. `common.schema.json`: tipos das sessões 3 e 4

| Tipo | Regra | Origem no plano |
|---|---|---|
| `artifact-path` | A regra de `relative-path`, relativa à raiz de `--artifacts` | Seção 7.1 |
| `git-sha` | 40 ou 64 caracteres hexadecimais minúsculos | "SHA completo do objeto Git" |
| `timestamp` | `YYYY-MM-DDTHH:MM:SS[.ffffff]Z`, com mês, dia e hora em faixas válidas | Seção 7.1 |
| `image-digest` | `sha256:` e 64 caracteres hexadecimais | "digest OCI imutável" |
| `role`, `window`, `unit-id` | `general`/`benchmark-defect`; `full`, `3`, `6`, `9`, `12`; os quatro IDs `<language>-<role>` | Seções 2.1 e 4.2.1 |
| `condition-id` | `<language>-<role>-<track>-<tool>-<janela>`, com `.` virando `-` e janela `full`, `3m`...`12m` | Seção 2.1 |
| `attempt-number` | `1` ou `2` | Seção 2.1 |
| `qualification-key` | `language`, `candidate_rank`, `qualification_subject` (slug) e `stage` | Seções 4.1, 4.3 e 7.2 |
| `line-numbers` | Array sem repetição de inteiros positivos | Seção 6.2 |
| `nullable-timestamp`, `nullable-text`, `nullable-slug`, `nullable-artifact-path` | O tipo base ou `null` | Seção 4.3 |

O padrão de data não sabe que fevereiro não tem dia 30. Essa checagem fica na
camada semântica, que converte cada campo `*_utc` com `datetime.strptime`.

**Tipos anuláveis.** Cada um usa `if`/`then`/`else`: se o valor é texto, aplica o
tipo base; senão, exige `null`. Assim, a mensagem de um texto inválido continua
sendo a do tipo base, e não um "não é válido em nenhuma das opções" genérico.

### 7.8. `manifest-qualified.schema.json`

Segue a tabela da Seção 4.2.1 do plano.

| Campo | Regra |
|---|---|
| `manifest_schema_version`, `stage`, `queue_version` | `1`, `qualified`, `1` |
| `screening` | Reutiliza a definição do preliminar |
| `input_path`, `qualification_path` | `artifact-path` |
| `units` | Exatamente 4 objetos Unit |
| `environments` | Ao menos um ambiente resolvido: os campos do perfil **mais** `image_digest` obrigatório |
| `tool_profiles` | Ao menos um perfil de ferramenta (schema da Seção 7.5) |
| `prepared_units` | Exatamente 4 objetos PreparedUnit |

**Unit.** Os 12 campos comuns são obrigatórios. `benchmark`, `benchmark_revision`,
`bug_id`, `fixed_sha`, `checkout_provenance_path` e `ground_truth_path` são
obrigatórios quando `role` é `benchmark-defect` e proibidos no papel `general`,
como diz o plano ("esses últimos campos são proibidos no papel geral").

**PreparedUnit.** O objeto não tem campo `role`, então o schema decide pelo
`unit_id`. Para `java-general` e `python-general`, exige inventário de cobertura,
catálogo, oportunidades e `mutation_target_paths`, e proíbe os campos de SFL. Para
as unidades de benchmark, faz o contrário. `mutation_target_paths` tem ao menos 2
arquivos, porque a proposta exige um arquivo presente em 3 meses e outro ausente.

### 7.9. `manifest-locked.schema.json`

O bloqueado lista os mesmos campos do qualificado, apontando para as **mesmas**
definições (`manifest-qualified#/$defs/unit` etc.). Por isso uma regra de Unit não
pode divergir entre os dois. Ele muda `stage` para `locked` e acrescenta
`csv_contract_version` (`2`), `artifact_layout` (`single-artifacts-root`) e
`conditions`, com exatamente 30 Conditions.

**Condition.** Os 13 campos da Seção 4.2.1 são obrigatórios, com `command` no
formato Command. `inventory_path` é obrigatório em cobertura e SFL e proibido em
mutação.

A igualdade de valores entre qualificado e bloqueado, a ordem das condições e as
referências internas ficam na camada semântica (Seção 8.12).

### 7.10. Registros de execução: tentativa, recibo e resultado

| Documento | Campos | Regras condicionais |
|---|---|---|
| `attempt.json` | Os 10 campos normativos da Seção 4.3 | Exatamente um de `condition_id` e `qualification_key`; em condição oficial, `mapping_path` e `filter_config_path` não podem ser `null` |
| `native-exit.json` | `command`, `started_at_utc`, `completed_at_utc`, `native_exit_code` (0–255), `output_paths` | — |
| `result.json` | Os 11 campos da Seção 4.3 | Veja abaixo |

Regras de `result.json`:

- exatamente um de `condition_id` e `qualification_key`;
- `retry_reason` preenchido na tentativa 2 e `null` na tentativa 1;
- em `completed`: início, fim, duração e código de saída não nulos e ao menos um
  artefato nativo (Seção 7.5 do plano: "`completed` exige início, fim, duração,
  código de saída e artefatos válidos");
- fora de `completed`: `reason_code` não nulo;
- sem evidência nativa, os campos de tempo e de saída podem ser `null`, e
  `raw_artifact_paths` pode ser vazio. É o caso da "tentativa sem início nativo".

### 7.11. Inventários e catálogo

| Documento | Raiz | Itens |
|---|---|---|
| `coverage-inventory` | Objeto com `unit_id`, `anchor_sha`, `tool` (`jacoco` ou `coverage.py`), `tool_version`, `raw_artifact_path`, `files` | `source_path` e as três listas de linhas |
| `test-inventory` | Array não vazio | `test_id`, `outcome` (`passed`, `failed`, `skipped`), `raw_artifact_path` |
| `entity-inventory` | Array não vazio | `source_path`, `line_number` |
| `ground-truth` | Array não vazio | `source_path`, `line_number`, `patch_path`, `buggy_sha`, `fixed_sha` |
| `operator-catalog` | Objeto com `tool` (ferramenta de mutação), `tool_version`, `families`, `evidence_path` | `native_name`, `operators`, `status` e, só quando `not-applicable`, `reason` |
| `mutation-opportunities` | Array não vazio | Os 7 campos da Seção 6.3 |

Os resultados de teste `passed`, `failed` e `skipped` vêm da Seção 5.3 da
proposta. Os inventários de oportunidades e de SFL têm um array na raiz porque o
plano só lista os campos de cada item; um objeto na raiz exigiria inventar campos.

### 7.12. Decisões humanas

| Documento | Campos |
|---|---|
| `decision-request` | `decision_id` (slug), `kind`, `reason`, `manifest_path`, `evidence_paths`; em `environment-correction`, também `affected_object`, `proposed_commands` e `corrected_profile_path`, que são proibidos em `pilot-go` ("a solicitação de `go` não contém comandos") |
| `decisions` | Array, que pode ser vazio, de `decision_id`, `decision` (`approve` ou `reject`), `approved_by`, `decided_at_utc` e `request_path` |

Uma solicitação sem decisão correspondente em `decisions.json` é uma decisão
pendente, que o `preflight` sinaliza com o código `3`.

### 7.13. O que não cabe em schema

Algumas regras precisam comparar valores de campos diferentes, olhar mais de um
documento ou consultar o disco. Elas estão em `document_rules.py`, descrito na
Seção 8.11: correlações, unicidade, ordenações, referências, ordem dos perfis e
das condições, preservação do qualificado, datas reais e placeholders.

---

## 8. `json_documents.py` e `document_rules.py`, bloco a bloco

As Seções 8.1 a 8.10 tratam de `temporal_analysis/json_documents.py`, que lê e
valida a estrutura. As Seções 8.11 a 8.14 tratam de
`temporal_analysis/document_rules.py`, que aplica as regras semânticas.

### 8.1. Constantes

```python
SCHEMA_ID_PREFIX = "urn:tcc-c18:temporal-analysis:"
SCHEMA_FILE_SUFFIX = ".schema.json"
ROOT_FIELD = "$"
```

O `$id` de cada schema é o prefixo seguido do nome do arquivo sem o sufixo:
`manifest-preliminary.schema.json` tem o `$id`
`urn:tcc-c18:temporal-analysis:manifest-preliminary`. `ROOT_FIELD` é o campo
usado quando o problema é o documento inteiro.

### 8.2. `DocumentProblem`

```python
@dataclass(frozen=True)
class DocumentProblem:
    field: str
    reason: str
```

Um problema é o par (campo, motivo). `frozen=True` o torna imutável, o que
permite colocá-lo em um conjunto (`set`) para remover repetições.

### 8.3. `InvalidDocumentError`

É a exceção levantada quando um documento não pode ser lido ou não segue o
schema. Ela guarda:

- `source`: de onde veio o documento, que é o caminho do arquivo ou um nome como
  `inline`;
- `problems`: todos os problemas, **ordenados e sem repetição**.

A ordenação segue as regras de código do projeto: a mesma entrada precisa gerar
sempre a mesma saída. O jsonschema não garante a ordem em que encontra os erros,
então duas execuções poderiam listar os mesmos problemas em ordens diferentes. A
mensagem da exceção é a lista mostrada na Seção 5.

A ordem é natural: `_problem_order` separa os números do texto do campo e os
compara como números. Assim, `$.conditions[2]` vem antes de `$.conditions[10]`,
o que importa nas 30 condições do manifesto bloqueado. Em ordem alfabética pura,
`[10]` viria antes de `[2]`. Em caso de empate no campo, desempata o motivo.

### 8.4. `read_json_document(path)`

Lê o arquivo como UTF-8. Se os bytes não forem UTF-8 válido, o Python levanta
`UnicodeDecodeError`, que vira o problema
`$: file is not valid UTF-8: invalid start byte`. Em seguida, entrega o texto
para `parse_json_document`.

### 8.5. `parse_json_document(text, source)`

Converte o texto com `json.loads`, acrescentando duas proteções que o Python não
tem por padrão:

| Situação | Comportamento padrão do Python | Comportamento aqui |
|---|---|---|
| Chave repetida: `{"stage": "preliminary", "stage": "locked"}` | Aceita e fica com o **último** valor, sem aviso | `$..stage: key appears more than once in the same object` |
| `NaN`, `Infinity` ou `-Infinity` | Aceita, embora não sejam JSON válido (RFC 8259) | `$: non-standard JSON value NaN is not allowed` |
| JSON malformado: `{"stage": }` | Levanta `JSONDecodeError` | `$: malformed JSON at line 1, column 11: Expecting value` |

A chave repetida é o caso mais perigoso: um manifesto com dois `stage` seria lido
com um deles descartado em silêncio. O plano exige que ela falhe.

Como as proteções funcionam:

- `object_pairs_hook=_reject_duplicate_keys`: para cada objeto, o `json` entrega
  a lista de pares (chave, valor) a essa função, que monta o dicionário e levanta
  `_DuplicateKeyError` se uma chave reaparecer.
- `parse_constant=_reject_non_standard_value`: o `json` chama essa função ao
  encontrar `NaN`, `Infinity` ou `-Infinity`, e ela sempre levanta
  `_NonStandardValueError`.
- `raise InvalidDocumentError(...) from error`: troca o erro interno pelo erro
  público e mantém o original encadeado, o que ajuda na depuração.

Um arquivo com BOM (três bytes invisíveis que alguns editores do Windows gravam no
início) também é recusado, com
`$: malformed JSON at line 1, column 1: Unexpected UTF-8 BOM (decode using utf-8-sig)`.
Isso mantém a mesma regra dos CSVs do plano: UTF-8 sem BOM.

### 8.6. `validate_document(document, schema_name, source)`

Busca o validador do schema, pede **todos** os erros com `iter_errors` (e não só
o primeiro) e traduz cada um. Se houver algum problema, levanta
`InvalidDocumentError`; se não houver, apenas retorna.

### 8.7. `load_document(path, schema_name)`

Chama `read_json_document` e depois `validate_document`, usando o caminho do
arquivo como origem. É a função que os estágios vão chamar.

### 8.8. `_registry()` e `_validator(schema_name)`

`_registry()` carrega todos os arquivos `*.schema.json` da pasta `schemas` do
pacote, em ordem alfabética, confere se cada `$id` corresponde ao nome do arquivo
e os registra em um `Registry` do `referencing`. É esse registro que permite a um
schema citar outro, como o perfil de projeto citando
`urn:tcc-c18:temporal-analysis:tool-profile`: a citação é resolvida localmente,
sem acesso à rede. Um schema novo na pasta entra no registro sem alterar o
código.

`_validator(schema_name)` pega o schema no registro e cria um
`Draft202012Validator`. Um nome desconhecido levanta `ValueError`, porque é um
erro de programação (o código pediu um schema que não existe), e não um erro no
documento.

`@lru_cache` guarda o resultado da primeira chamada, então os schemas são lidos
do disco uma única vez por execução.

`importlib.resources.files("temporal_analysis")` localiza a pasta do pacote
instalado, onde quer que ela esteja. Por isso os schemas ficam dentro do pacote
(Seção 6).

### 8.9. `_problems_from(error)`

Traduz um erro do jsonschema em problemas que apontam o campo exato:

| Palavra-chave que falhou | Mensagem original do jsonschema e onde ela aponta | Problema gerado |
|---|---|---|
| `required` | `'stage' is a required property`, no objeto `$` | `$.stage: required field is missing` |
| `additionalProperties` | `Additional properties are not allowed ('notes' was unexpected)`, no objeto `$` | `$.notes: unknown field` |
| `pattern`, quando a regra tem `description` | `'C:/x.json' does not match '^(?![A-Za-z]...'`, no item | `$.project_profiles[0]: 'C:/x.json' must be a relative path [...]` |
| `not`, quando a regra tem `description` | `30 should not be valid under {}`, no campo | `$.tools[2].mutant_timeout_seconds: only allowed when track is 'mutation'` |
| `oneOf`, quando a regra tem `description` | `{...} is valid under each of {...}`, no objeto | `$: must have exactly one of condition_id and qualification_key` |
| Qualquer outra | Mantida | Por exemplo, `$.stage: 'preliminary' was expected` |

Nos dois primeiros casos, o jsonschema aponta para o objeto que contém o campo; a
tradução aponta para o próprio campo, que é o que o plano pede ("campo e
motivo"). Um único erro de `required` pode citar vários campos ausentes, e cada
um vira um problema.

No caso de `pattern` em `propertyNames`, o jsonschema aponta para o objeto, e o
valor mostrado é o nome recusado: `$.tools[0].run_command.env: '1BAD' must be an
environment variable name [...]`.

### 8.10. `_field_path(path)`

Monta o texto do campo a partir da posição do erro: nomes viram `.nome` e números
viram `[n]`. Por exemplo, `("screening", "minimum_age_months")` vira
`$.screening.minimum_age_months`, e `("tools", 0, "run_command")` vira
`$.tools[0].run_command`.

### 8.11. `document_rules.py`: visão geral

Um JSON Schema enxerga um valor de cada vez. Ele não consegue dizer que o
`environment_id` de uma unidade precisa existir na lista de ambientes, nem que o
bloqueado precisa repetir os valores do qualificado. Essas regras estão em
`document_rules.py`, escrito como funções puras que recebem documentos já
estruturalmente válidos e devolvem problemas no mesmo formato (campo, motivo).

| Função pública | O que faz |
|---|---|
| `check_document(document, schema_name, source)` | Valida a estrutura e depois as regras semânticas; levanta `InvalidDocumentError` |
| `load_checked_document(path, schema_name)` | O mesmo, lendo o arquivo |
| `semantic_problems(document, schema_name)` | Devolve só os problemas semânticos, sem levantar exceção |
| `load_preliminary_with_profiles(path)` | Lê o preliminar e os seis perfis e confere a ordem (Seção 8.13) |
| `check_preliminary_profiles(profiles, source)` | Confere as seis posições da fila |
| `check_locked_preserves_qualified(qualified, locked, source)` | Exige que o bloqueado preserve o qualificado |
| `check_opportunities_against_catalog(opportunities, catalog, source)` | Exige família e operador existentes no catálogo |
| `check_decision_matches_request(decision, request, request_path, source)` | Exige que a decisão responda exatamente à solicitação |

`semantic_problems` junta três fontes:

```text
problemas semânticos =
    datas reais em todos os campos *_utc          (todos os documentos)
  + placeholders                                  (só documentos de configuração)
  + SINGLE_DOCUMENT_RULES[schema](documento)     (regras próprias do documento)
```

As tabelas do plano e da proposta viraram constantes no início do módulo:

| Constante | Conteúdo | Origem |
|---|---|---|
| `PROFILE_QUEUE` | As seis posições: Java Csv, Jsoup, Codec; Python tornado, luigi, scrapy | Proposta, Seção 3.2 |
| `TOOL_LANGUAGE_AND_TRACK` | Linguagem e trilha de cada uma das oito ferramentas | Plano, Seções 6.2 a 6.4 e 7.4 |
| `PYTHON_MUTATION_CHAIN` | `mutpy`, `cosmic-ray`, `mutmut` | Proposta, Seção 3.4 |
| `BENCHMARK_BY_LANGUAGE` | `java` → `defects4j`; `python` → `bugsinpy` | Proposta, Seção 3.1 |
| `FILTER_STAGES_BY_TRACK` | Cobertura e SFL: `instrumentation` ou `collection`; mutação: `mutation-generation` | Proposta, Seção 4.3 |
| `UNIT_IDS`, `TRACKS_BY_ROLE`, `WINDOWS` | Ordem das unidades, trilhas por papel e janelas | Plano, Seção 2.1 |

### 8.12. Regras de cada documento

| Documento | Regras |
|---|---|
| Perfil de projeto | Benchmark da linguagem; raízes e exclusões em ordem crescente; em cada ferramenta, trilha e linguagem da ferramenta, estágio do filtro compatível com a trilha e evidências em ordem; `tool_profile_id` único; exatamente uma ferramenta de cobertura e uma de SFL; em Java, uma de mutação; em Python, as de mutação seguem a cadeia `mutpy` → `cosmic-ray` → `mutmut` sem pular etapa |
| Perfil de ferramenta isolado | Trilha, estágio do filtro e ordem das evidências |
| Manifesto qualificado | Cada uma das 4 unidades aparece uma vez em `units` e em `prepared_units`; `environment_id` único; linguagem e papel da unidade batem com o `unit_id`; o ambiente citado existe; o defeito usa o benchmark da linguagem e o mesmo `repository_url` da unidade geral; raízes e alvo de mutação em ordem; regras dos perfis de ferramenta; exatamente um perfil de ferramenta por linguagem e trilha (6) |
| Manifesto bloqueado | Tudo do qualificado; as 30 condições na ordem da Seção 2.1, com a primeira diferença indicada; `condition_id` e a chave (unidade, trilha, ferramenta, versão, janela) únicos; em cada condição, linguagem, papel e ambiente da unidade, trilha permitida para o papel, ferramenta, versão e trilha do perfil citado, `condition_id` recalculado, mapeamento da unidade preparada e inventário de cobertura (cobertura) ou de entidades (SFL) |
| Inventário de cobertura | Arquivos em ordem e sem repetição; listas de linhas em ordem; linhas cobertas contidas nas elegíveis (Seção 6.2 do plano) |
| Inventário de testes | `test_id` único |
| Inventário de entidades | Em ordem de caminho e linha, sem repetição |
| Ground truth | Linhas sem repetição, todas do mesmo par `buggy_sha`/`fixed_sha` |
| Catálogo | `native_name` único |
| Oportunidades | Identidade (caminho, linha, operador nativo, chave nativa) única (Seção 6.3 do plano) |
| Recibo e resultado | Fim não anterior ao início; artefatos em ordem |
| Solicitação de decisão | Evidências em ordem |
| Registro de decisões | `decision_id` único |

"Em ordem" significa ordem crescente: lexicográfica para caminhos e numérica para
linhas. A regra vem da Seção 4.2.1 do plano: "os arrays de arquivos são conjuntos
sem duplicatas, ordenados lexicograficamente".

### 8.13. Verificações entre documentos

- **Ordem dos perfis.** `load_preliminary_with_profiles` lê o preliminar e resolve
  cada caminho de perfil a partir da pasta do manifesto com `Path.resolve()`, que
  segue links. Se o caminho resolvido sair da pasta (`is_relative_to`), o
  problema é `resolves outside the folder of the manifest`, aplicando a regra da
  Seção 7 do plano sobre links simbólicos. Depois valida cada perfil e chama
  `check_preliminary_profiles`, que compara `(language, repository_family_id)`
  com `PROFILE_QUEUE`, por exemplo:
  `$.project_profiles[1]: position 2 must be the java family 'Jsoup', found the java family 'Codec'`.
- **Proveniência.** `check_locked_preserves_qualified` compara cada campo do
  qualificado, exceto `stage`, com o bloqueado. O schema do bloqueado já impede
  campos além dos três acrescentados.
- **Catálogo.** `check_opportunities_against_catalog` exige que cada oportunidade
  use uma família do catálogo e um operador dessa família.
- **Decisão.** `check_decision_matches_request` exige o mesmo `decision_id` e um
  `request_path` que aponte para a solicitação, conforme a Seção 4.2.3 do plano:
  "validar a correspondência exata à solicitação".

### 8.14. Datas e placeholders

`_timestamp_problems` percorre todos os textos do documento com `_strings`, que
devolve pares (campo, valor), e converte os campos terminados em `_utc` com
`datetime.strptime`. Uma data como `2026-02-30T12:00:00Z` passa no padrão, mas
falha aqui com `is not a valid date and time`.

`_placeholder_problems` procura, nos documentos de configuração (preliminar,
perfis, manifestos e solicitações), as palavras `TODO`, `TBD`, `FIXME`,
`CHANGEME` e `PLACEHOLDER` em maiúsculas e como palavra inteira, além de `${`.
Registros e inventários não passam por essa busca, porque guardam dados nativos:
o nome de um teste pode conter essas palavras legitimamente.

---

## 9. Testes

### 9.1. Peças auxiliares: `tests/document_cases.py`

A estratégia de todos os testes de schema é a mesma: partir de um documento
**válido** e mudar um único ponto por caso. Quando o documento falha, a causa só
pode ser a mudança feita. Na sessão 2, as funções dessa estratégia saíram de
`test_json_documents.py` e foram para um módulo compartilhado:

| Função | O que faz |
|---|---|
| `set_field(path, value)` | Cria uma "mudança" que troca o valor em `path`, por exemplo `("environment", "user")` |
| `remove_field(path)` | Cria uma mudança que apaga o valor em `path` |
| `assert_valid_cases(test, base, schema, cases)` | Para cada caso, aplica a mudança numa cópia de `base` e exige que continue válida |
| `assert_invalid_cases(test, base, schema, cases)` | Para cada caso, aplica a mudança numa cópia e exige um problema no campo esperado, com o trecho esperado no motivo |

`copy.deepcopy` garante que um caso não contamine o seguinte, e `subTest` faz
cada caso aparecer com o próprio nome quando falha. Na sessão 5,
`assert_invalid_cases` ganhou o parâmetro `validate`: por padrão é
`validate_document` (estrutura), e os testes de regras passam `check_document`
(estrutura mais semântica). Os casos da sessão 1 não
mudaram; só `remove_field("stage")` passou a ser escrito `remove_field(("stage",))`.

### 9.2. `tests/test_json_documents.py`

| Teste | Verifica |
|---|---|
| `test_parses_a_valid_object` | JSON válido vira dicionário |
| `test_rejects_duplicate_keys` | Chave repetida gera exatamente o problema `$..stage` |
| `test_rejects_malformed_json_with_its_position` | JSON malformado informa linha e coluna |
| `test_rejects_non_standard_numbers` | `NaN`, `Infinity` e `-Infinity` são recusados |
| `test_rejects_files_that_are_not_plain_utf8_json` | Arquivo que não é UTF-8 e arquivo com BOM são recusados |
| `test_every_schema_is_valid_and_declares_its_id` | Todo schema do pacote, inclusive os da sessão 2, é um schema Draft 2020-12 válido e tem o `$id` correspondente ao nome do arquivo |
| `test_unknown_schema_name_is_rejected` | Pedir um schema inexistente levanta `ValueError` |
| `test_example_is_valid` | `examples/pilot-input.json` passa no schema e tem seis perfis |
| `test_nested_relative_paths_are_accepted` | `profiles/java/csv.profile.json` é aceito, ou seja, a regra de caminho não recusa demais |
| `test_invalid_documents_report_field_and_reason` | Os 20 casos inválidos abaixo |
| `test_every_problem_is_reported_in_a_stable_order` | Três erros no mesmo documento geram três problemas, ordenados por campo |

| Caso | Alteração | Campo esperado | Trecho do motivo |
|---|---|---|---|
| `missing stage` | Remove `stage` | `$.stage` | `required field is missing` |
| `missing screening` | Remove `screening` | `$.screening` | `required field is missing` |
| `other stage` | `stage` = `"locked"` | `$.stage` | `'preliminary' was expected` |
| `schema version 2` | `manifest_schema_version` = `2` | `$.manifest_schema_version` | `1 was expected` |
| `queue version as text` | `queue_version` = `"1"` | `$.queue_version` | `1 was expected` |
| `unknown root field` | Acrescenta `notes` | `$.notes` | `unknown field` |
| `unknown screening field` | Acrescenta `screening.minimum_stars` | `$.screening.minimum_stars` | `unknown field` |
| `other inactivity threshold` | `maximum_inactivity_months` = `12` | `$.screening.maximum_inactivity_months` | `6 was expected` |
| `five profiles` | Remove o último perfil | `$.project_profiles` | `is too short` |
| `seven profiles` | Acrescenta `profiles/extra.json` | `$.project_profiles` | `is too long` |
| `repeated profile` | Sexto perfil igual ao primeiro | `$.project_profiles` | `non-unique elements` |
| `path is not text` | Primeiro perfil = `7` | `$.project_profiles[0]` | `is not of type 'string'` |
| `absolute path` | `/profiles/java-csv.json` | `$.project_profiles[0]` | `must be a relative path` |
| `drive letter` | `C:/profiles/java-csv.json` | `$.project_profiles[0]` | `must be a relative path` |
| `URI` | `https://example.org/java-csv.json` | `$.project_profiles[0]` | `must be a relative path` |
| `backslash` | `profiles\java-csv.json` | `$.project_profiles[0]` | `must be a relative path` |
| `parent segment` | `../profiles/java-csv.json` | `$.project_profiles[0]` | `must be a relative path` |
| `dot segment` | `profiles/./java-csv.json` | `$.project_profiles[0]` | `must be a relative path` |
| `empty segment` | `profiles//java-csv.json` | `$.project_profiles[0]` | `must be a relative path` |
| `trailing slash` | `profiles/` | `$.project_profiles[0]` | `must be a relative path` |

### 9.3. A fixture de perfil

`tests/fixtures/profiles/java-project-profile.json` é um perfil de projeto Java
com três ferramentas, uma por trilha (`jacoco`, `pit` e `jaguar`), e os seis
comandos do benchmark. Tudo nele é inventado, e isso fica visível no próprio
arquivo:

- `profile_id` começa com `fixture-`;
- a URL usa `example.invalid`, um domínio reservado que não existe;
- as versões são `0.0.0-fixture`;
- os comandos chamam `fixture-command` e `fixture-benchmark`;
- os tokens de status são `FIXTURE_KILLED` e `FIXTURE_SURVIVED`;
- `evidence_paths` está vazio.

Esse cuidado segue a regra da T02: "exemplos científicos fictícios ficam
identificados como fixtures, nunca como perfis qualificados". O
`tests/fixtures/README.md` repete o aviso, e um teste confere essas marcas.

### 9.4. `tests/test_profiles.py`

Peças auxiliares do arquivo:

- `ProfileTestCase.setUp` lê a fixture antes de cada teste;
- `COVERAGE`, `MUTATION` e `SFL` são as posições das ferramentas na fixture (0, 1
  e 2);
- `environment(...)`, `benchmark_command(...)`, `tool(posição, ...)` e
  `run_command(...)` montam caminhos como `("tools", 0, "run_command", "argv", 1)`;
- `a_command()` devolve um Command válido para os casos que acrescentam comandos;
- as constantes `*_RULE` guardam o trecho esperado das mensagens de regra.

| Teste | Casos | Cobre |
|---|---:|---|
| `TestProfileFixture.test_fixture_is_a_valid_project_profile` | 1 | A fixture passa no schema e tem as três trilhas |
| `TestProfileFixture.test_fixture_is_identified_as_fictitious` | 1 | As marcas de fixture da Seção 9.3 |
| `TestProjectProfile.test_valid_variations_are_accepted` | 6 | Família Python, usuários `pilot` e `rootless`, versões `17.0.12+7` e `4.0.0-rc-2`, `excluded_paths` vazio |
| `TestProjectProfile.test_invalid_profiles_report_field_and_reason` | 12 | Campo obrigatório e desconhecido, slug (inclusive com quebra de linha), enumerações, identificador, URL `ssh` e `http`, raízes vazias, repetidas e absolutas |
| `TestProjectProfile.test_invalid_environments_report_field_and_reason` | 14 | Slug, runtime, locale, fuso, rede, digest antes da construção, receita absoluta, versões ausentes ou `latest`, usuário e grupo `root` ou `0` |
| `TestProjectProfile.test_invalid_benchmark_commands_report_field_and_reason` | 3 | Comando ausente, comando desconhecido, token desconhecido |
| `TestProjectProfile.test_bug_id_is_accepted_inside_a_benchmark_argument` | 1 | `{bug_id}b` |
| `TestToolProfile.test_valid_variations_are_accepted` | 4 | Versões `1.2.3+build.5`, `v1.2.3` e `1.0-linux-x64`; evidência depois da prova |
| `TestToolProfile.test_invalid_tools_report_field_and_reason` | 12 | Lista vazia, ferramenta e trilha desconhecidas, slug, comando ausente, campo desconhecido, textos em branco, caminhos inválidos, estágio do filtro |
| `TestToolProfile.test_versions_that_are_not_exact_are_rejected` | 13 | `latest`, `LATEST`, `0.8-latest`, `0.8.x`, `SNAPSHOT`, `>=0.8`, `^0.8.12`, `0.8.*`, `stable`, espaço, vazio, `<version>`, quebra de linha |
| `TestToolProfile.test_mutation_fields_depend_on_the_track` | 10 | Os três campos exigidos em mutação, `status_mapping` vazio ou preenchido conforme a trilha, status desconhecido, timeout zero, campos de mutação em cobertura e SFL |
| `TestCommand.test_valid_variations_are_accepted` | 5 | Token dentro de argumento, argumento com espaço, `cwd` em subpasta, códigos `[0, 1, 255]`, `env` vazio |
| `TestCommand.test_invalid_commands_report_field_and_reason` | 18 | `argv` vazio, argumento vazio, `{workspace}`, `${HOME}`, `{bug_id}` fora do benchmark, campo desconhecido, timeout ausente, zero ou fracionário, `cwd` absoluto, códigos vazios, repetidos, negativos ou acima de 255, nome e valor de variável, artefatos repetidos ou fora da pasta |

Os rótulos dos casos, em inglês, estão no próprio arquivo e descrevem cada
alteração.

### 9.5. Fixtures das sessões 3 e 4

Todas são fictícias e seguem as marcas da Seção 9.3.

| Pasta ou arquivo | Documentos |
|---|---|
| `tests/manifest_fixtures.py` | `qualified_manifest()` e `locked_manifest()` montam os manifestos a partir da fixture de perfil Java. As ferramentas Python espelham as Java trilha a trilha (`coverage.py`, `mutpy`, `charmfl`), e as 30 condições saem na ordem da Seção 2.1 |
| `tests/fixtures/manifests/` | Os dois manifestos gravados pelo construtor, como exemplos para leitura |
| `tests/fixtures/records/` | Tentativa de condição e de qualificação, recibo, resultado `completed`, resultado sem início nativo, solicitação de correção (decisão pendente), solicitação de `go` e registro de decisões |
| `tests/fixtures/inventories/` | Inventários de cobertura, testes, entidades e ground truth, catálogo de operadores e oportunidades |

O manifesto bloqueado tem 30 condições, e escrevê-lo à mão seria longo e sujeito a
erro. Por isso o construtor é a fonte, e os arquivos em `fixtures/manifests/` são
gerados por ele. O teste `test_fixture_files_match_their_builders` falha se os
arquivos e o construtor divergirem; nesse caso, rode
`python tools/temporal-analysis/tests/manifest_fixtures.py` para regravar.

### 9.6. `tests/test_manifests.py`

| Teste | Casos | Cobre |
|---|---:|---|
| `TestManifestFixtures` (3 testes) | — | Exemplos válidos, iguais ao construtor e com as marcas de fixture |
| `TestQualifiedManifest.test_invalid_roots_report_field_and_reason` | 7 | Campo desconhecido, `stage`, `input_path`, caminho absoluto, 3 unidades, ambientes vazios, perfil com `latest` |
| `TestQualifiedManifest.test_invalid_environments_report_field_and_reason` | 3 | Digest ausente, tag no lugar do digest, rede ligada |
| `TestQualifiedManifest.test_invalid_units_report_field_and_reason` | 10 | SHA curto ou maiúsculo, datas sem `Z`, com fuso ou com mês 13, `unit_id` e `role` desconhecidos, campo de benchmark em unidade geral, unidade de benchmark sem `fixed_sha` ou sem proveniência |
| `TestQualifiedManifest.test_invalid_prepared_units_report_field_and_reason` | 5 | Alvo ausente ou com um arquivo, campos trocados entre papéis, ground truth ausente |
| `TestLockedManifest.test_invalid_roots_report_field_and_reason` | 6 | `stage`, versão do contrato CSV, layout ausente ou diferente, 29 condições, regras do qualificado mantidas |
| `TestLockedManifest.test_invalid_conditions_report_field_and_reason` | 7 | IDs mal formados, janela numérica, inventário ausente em cobertura ou presente em mutação, comando ausente, token `{bug_id}` |

### 9.7. `tests/test_records.py` e `tests/test_inventories.py`

| Teste | Casos | Cobre |
|---|---:|---|
| `TestRecordFixtures`, `TestInventoryFixtures` | — | As 14 fixtures são válidas |
| `TestAttempt` (2 testes) | 10 | Condição e chave juntas ou nenhuma, tentativa 3, filtro nulo em condição, tag de imagem, nome de contêiner, data ausente; estágio, rank e sujeito da chave de qualificação |
| `TestNativeExitReceipt` | 4 | Código acima de 255, saídas ausentes, data sem segundos, caminho absoluto |
| `TestResult` (3 testes) | 2 válidos e 13 inválidos | Tentativa 2 com motivo e falha de ferramenta com evidência (válidos); `completed` sem início, fim, duração, código ou artefatos; falha sem `reason_code`; `retry_reason` fora da regra; duração negativa ou textual; status desconhecido; campo ausente; código com espaço |
| `TestDecisionRequest` (2 testes) | 8 | Correção sem comandos, com lista vazia ou sem perfil corrigido; tipo desconhecido; ID; evidência vazia; `go` com comandos ou sem manifesto |
| `TestDecisions` (3 testes) | 3 | Registro vazio válido; decisão desconhecida, pessoa ausente, data sem `Z`; objeto no lugar de array |
| `TestCoverageInventory` | 7 | Ferramenta de mutação, unidade desconhecida, sem arquivos, linha 0, linha repetida, lista ausente, linha textual |
| `TestTestInventory` | 3 | Resultado `error`, `test_id` em branco, inventário vazio |
| `TestSflInventories` (2 testes) | 6 | Linha 0, caminho absoluto, inventário vazio; SHA curto, patch ausente, ground truth vazio |
| `TestMutationInventories` (2 testes) | 10 | Ferramenta de cobertura, `reason` ausente ou indevido, família sem operadores, operador repetido, status desconhecido; flag textual, linha 0, chave ausente, operador em branco |

### 9.8. `tests/test_document_rules.py`

| Teste | Cobre |
|---|---|
| `TestFixturesFollowTheRules` | Todas as fixtures e os dois manifestos passam nas regras |
| `TestProjectProfileRules` (3 testes) | Cadeia Python interrompida em Cosmic Ray é válida; 10 violações (benchmark, ferramenta de outra linguagem ou trilha, estágio do filtro, ID repetido, duas ferramentas de cobertura, ordem, `TODO` e `${`); cadeia que pula Cosmic Ray |
| `TestPreliminaryProfiles` (3 testes) | Seis perfis gravados em pasta temporária na ordem da fila; Jsoup e Codec trocados; perfil que sai da pasta por link |
| `TestManifestRules` (3 testes) | 10 violações do qualificado, 9 do bloqueado e a preservação do qualificado |
| `TestInventoryRules` (2 testes) | 10 violações de ordem, repetição, linha não elegível e defeito misturado; oportunidades fora do catálogo |
| `TestRecordRules` (2 testes) | Fim antes do início, saídas e evidências fora de ordem, `FIXME`, decisão repetida; decisão que não responde à solicitação |

O teste do link tenta criar um link simbólico e, se o Windows não der o
privilégio, cria uma *junction* de pasta, que não exige privilégio. Só é pulado
se nenhum dos dois for possível.

---

## 10. Decisões tomadas

### 10.1. Sessão 1

| Decisão | Escolha | Motivo |
|---|---|---|
| Como validar | Biblioteca `jsonschema` | Implementa o padrão JSON Schema e lista todos os erros de uma vez; decidido por Rodrigo |
| Versão do padrão | Draft 2020-12 | Versão mais recente suportada pelo `jsonschema` |
| Versões das bibliotecas | Fixas com `==` | Mesmas regras e mensagens em todas as máquinas do grupo |
| Identificador dos schemas | URN `urn:tcc-c18:temporal-analysis:<nome>` | O `$id` precisa ser um URI absoluto; um URN identifica o schema sem sugerir um endereço de internet nem um caminho de disco, que mudaria com o local de instalação |
| Onde ficam os schemas | Dentro do pacote (`temporal_analysis/schemas/`) | O programa instalado precisa lê-los em tempo de execução |
| Onde ficam os exemplos | `examples/`, fora do pacote | Local pedido pelo plano; os exemplos servem a pessoas e testes, não ao programa |
| Limiares da triagem | `const` | O plano fixa os valores (Seção 7.2 deste guia) |
| Problemas reportados | Todos de uma vez, ordenados | Permite corrigir tudo em uma rodada e mantém a saída determinística |
| Chave duplicada, `NaN` e BOM | Recusados | O plano exige falha para chave duplicada; `NaN` não é JSON válido; BOM segue a regra dos CSVs |
| Idioma das mensagens | Inglês | Mesmo padrão das mensagens da linha de comando da T01 |

### 10.2. Sessão 2

A coluna "Base" indica de onde a escolha vem: do plano, de uma decisão do
Rodrigo ou de uma interpretação de um trecho ambíguo do plano.

| Decisão | Escolha | Base | Motivo |
|---|---|---|---|
| Nomes dos comandos do benchmark | Seis nomes fixos (Seção 7.6) | Decisão do Rodrigo (14/09/2026) | A Seção 4.2.2 lista as finalidades dos comandos, mas não os nomes dos campos |
| ID do defeito nos comandos do benchmark | Token `{bug_id}`, aceito só em `benchmark_commands` | Decisão do Rodrigo (14/09/2026) | O ID só é conhecido durante o `preflight`, e o comando completo continua declarado no perfil |
| Variáveis "permitidas no perfil" | O próprio `env` de cada comando é a declaração explícita; nada é herdado do ambiente do host | Interpretação | Evita criar um campo que o plano não lista |
| Caminhos de `evidence_paths` | Relativos ao perfil | Interpretação | Mesma base das receitas e dos schemas (Seção 4.2.2) |
| `image_digest` no perfil de projeto | Proibido, com mensagem própria | Plano | "Após a construção, acrescentar `image_digest`" |
| Campos de mutação | Obrigatórios em mutação e proibidos nas outras trilhas; `status_mapping` vazio fora de mutação | Plano | Seção 4.2.2 |
| Correlações, unicidade e ordenação | Camada semântica, na sessão 5 | Plano | A Seção 4.2.1 põe as correlações no schema semântico |
| Versão exata | Regra sintática conservadora (Seção 7.3) | Plano | "Sem `latest`, intervalos de versão ou placeholders" |
| Usuário do contêiner | Nenhuma parte `root` ou `0` | Plano | Seção 5: "usuário sem privilégios" |
| URL do repositório | Só `https://` | Plano | Seção 7.2: "URL, não caminho"; as filas usam repositórios do GitHub |
| Chaves em argumentos | Só como tokens | Plano | Seção 4.2.2: somente tokens literais, sem avaliação de shell |
| Fim das expressões novas | `(?![\s\S])` | Implementação | O `$` do Python aceita quebra de linha final, e slugs entram em caminhos |
| Duas variantes de Command | Objetos completos que compartilham as definições dos campos | Implementação | Composição de schema não afrouxa regra, e `additionalProperties: false` continua produzindo "unknown field" |
| Perfis fictícios | Só em `tests/fixtures/`, com marcas visíveis | Plano | Regra de verificação da T02 |
| Tradução de `not` | Usa a `description` da regra | Implementação | A mensagem original só mostra o schema vazio |

As três primeiras linhas tratam de lacunas do plano e precisam ser confirmadas com
o Nicholas (Seção 10.6).

### 10.3. Sessão 3

| Decisão | Escolha | Base | Motivo |
|---|---|---|---|
| Janela em JSON | Texto: `"full"`, `"3"`, `"6"`, `"9"`, `"12"` | Plano | Mesmos valores do enum dos CSVs (Seção 7) |
| SHA Git | 40 ou 64 caracteres hexadecimais minúsculos | Plano | "SHA completo"; 64 cobre repositórios SHA-256 |
| Frações de segundo | Opcionais, com exatamente 6 dígitos | Plano | Formato `[.ffffff]` da Seção 7.1 |
| Regras do bloqueado | Referência às definições do qualificado | Implementação | Uma regra de Unit, PreparedUnit ou ambiente não pode divergir entre os dois manifestos |
| Campos por papel na PreparedUnit | Decididos pelo `unit_id` | Interpretação | O objeto não tem `role`, e o plano define `unit_id=<language>-<role>` |
| Tamanho mínimo do alvo de mutação | 2 arquivos | Plano | A proposta exige um arquivo presente e outro ausente em 3 meses |
| Inventário de cada condição | Cobertura usa o inventário de cobertura; SFL, o de entidades | Interpretação | O plano exige `inventory_path` sem dizer qual inventário |
| Manifestos de exemplo | Gerados por `tests/manifest_fixtures.py` | Implementação | 30 condições à mão seriam longas e sujeitas a erro |

### 10.4. Sessão 4

| Decisão | Escolha | Base | Motivo |
|---|---|---|---|
| Nomes dos campos do recibo | `command`, `started_at_utc`, `completed_at_utc`, `native_exit_code`, `output_paths` | Interpretação | A Seção 4.4 lista o conteúdo, não os nomes; os nomes seguem `result.json` e os CSVs |
| Nomes dos campos da solicitação | `reason`, `affected_object`, `proposed_commands`, `corrected_profile_path` | Interpretação | A Seção 4.2.3 lista o conteúdo ("objeto afetado, motivo, comandos propostos e caminho do perfil corrigido") |
| Campos comuns às duas solicitações | `manifest_path` e `evidence_paths` em ambas | Interpretação | "O JSON de solicitação possui schema próprio e inclui `manifest_path` e `evidence_paths`" |
| Chave de qualificação | Objeto com os nomes das colunas da Seção 7.2 | Interpretação | "A chave contém linguagem, rank, sujeito e etapa" |
| Mapeamento e filtro em provas de qualificação | Podem ser `null` | Interpretação | Um baseline não tem filtro; em condição oficial, continuam obrigatórios |
| `reason_code` | Slug, obrigatório fora de `completed` | Interpretação | O plano não define o formato; slug mantém o código estável |
| Inventário de testes da unidade geral | Mesmo formato do inventário de testes de SFL | Interpretação | O plano define um único formato de testes (Seção 6.4) |
| Status das famílias do catálogo | `applicable` ou `not-applicable` | Interpretação | O plano cita `not-applicable`; `applicable` é o par usado na Seção 7.4 |
| Inventários com array na raiz | Oportunidades, testes, entidades e ground truth | Interpretação | O plano lista só os campos dos itens |
| Códigos de saída | Inteiros de 0 a 255 | Implementação | Faixa de códigos de saída de processo no Linux |

### 10.5. Sessão 5

| Decisão | Escolha | Base | Motivo |
|---|---|---|---|
| Onde ficam as regras semânticas | Módulo `document_rules.py`, com funções puras | Implementação | Separa o que o schema expressa do que exige comparar campos, documentos ou o disco |
| Ordem dos perfis de ferramenta Python | Prefixo de `mutpy` → `cosmic-ray` → `mutmut` | Plano | A cadeia não pode ser pulada (Seção 3.4 da proposta; T13 a T15) |
| Ferramentas no qualificado | Exatamente uma por linguagem e trilha | Plano | O qualificado registra a ferramenta Python aprovada |
| Repositório do defeito | Igual ao da unidade geral da linguagem | Plano | O defeito pertence ao mesmo repositório (proposta, Seção 3.1) |
| Ordem das unidades | Conjunto; ordem livre | Implementação | O plano fixa a ordem das condições, não a das unidades |
| Placeholders | `TODO`, `TBD`, `FIXME`, `CHANGEME`, `PLACEHOLDER` e `${`, só em documentos de configuração | Implementação | Busca conservadora, sem falso positivo em dados nativos |
| Ordenação dos problemas | Natural, com números comparados como números | Implementação | Leitura das 30 condições; resolve a pendência da sessão 1 |
| Perfis fora da pasta do manifesto | Recusados ao resolver links | Plano | Seção 7: a resolução deve permanecer na raiz indicada |

### 10.6. Pontos a confirmar com o Nicholas

1. Os seis nomes de `benchmark_commands` e o token `{bug_id}` (decisões do Rodrigo).
2. A interpretação de `env` como lista explícita, sem herança do host.
3. Os nomes dos campos do recibo `native-exit.json` e da solicitação de decisão.
4. A chave de qualificação como objeto e a permissão de `null` para mapeamento e
   filtro em provas de qualificação.
5. Qual inventário `inventory_path` indica em cobertura e em SFL.
6. O uso do formato de inventário de testes também na unidade geral.

---

## 11. Como verificar

Todos os comandos abaixo são para o PowerShell, a partir da raiz do repositório.

### 11.1. Instalar as dependências

A partir desta task, o pacote tem dependências. Reinstale-o no ambiente virtual
criado na T01; a instalação baixa as bibliotecas do PyPI:

```powershell
..\temporal-analysis-venv\Scripts\python -m pip install -e tools\temporal-analysis
```

### 11.2. Testes automáticos

```powershell
..\temporal-analysis-venv\Scripts\python -m unittest discover tools/temporal-analysis/tests -v
```

Resultado esperado: `Ran 74 tests` e `OK`, sendo 7 testes da T01 e 67 da T02:
12 em `test_json_documents.py`, 13 em `test_profiles.py`, 9 em
`test_manifests.py`, 12 em `test_records.py`, 7 em `test_inventories.py` e 14 em
`test_document_rules.py`.

Use o Python do ambiente virtual, que tem as versões fixadas. O `python` do
sistema pode não ter o `jsonschema` (os testes da T02 falhariam com
`ModuleNotFoundError`) ou ter outra versão. Na máquina usada na implementação, o
Python do sistema tinha o `jsonschema` 4.24.0, instalado por outra ferramenta;
os testes da sessão 1 também passaram com ele, mas essa não é a versão de
referência.

### 11.3. Validar documentos manualmente

O manifesto preliminar de exemplo:

```powershell
..\temporal-analysis-venv\Scripts\python -c "from pathlib import Path; from temporal_analysis.json_documents import load_document; print(load_document(Path('tools/temporal-analysis/examples/pilot-input.json'), 'manifest-preliminary')['stage'])"
```

Resultado esperado: `preliminary`, com `$LASTEXITCODE` igual a `0`.

A fixture de perfil:

```powershell
..\temporal-analysis-venv\Scripts\python -c "from pathlib import Path; from temporal_analysis.json_documents import load_document; print(load_document(Path('tools/temporal-analysis/tests/fixtures/profiles/java-project-profile.json'), 'project-profile')['profile_id'])"
```

Resultado esperado: `fixture-java`, com `$LASTEXITCODE` igual a `0`.

Agora, um documento com erros:

```powershell
..\temporal-analysis-venv\Scripts\python -c "from temporal_analysis.json_documents import validate_document; validate_document({'stage': 'locked', 'notes': 1}, 'manifest-preliminary', 'teste')"
```

Resultado esperado: um *traceback* que termina em

```text
temporal_analysis.json_documents.InvalidDocumentError: teste is invalid:
  $.manifest_schema_version: required field is missing
  $.notes: unknown field
  $.project_profiles: required field is missing
  $.queue_version: required field is missing
  $.screening: required field is missing
  $.stage: 'preliminary' was expected
```

O *traceback* aparece porque ninguém trata a exceção neste teste manual, e o
`$LASTEXITCODE` fica `1`. Quando os estágios forem implementados, a linha de
comando vai tratar a exceção e terminar com o código `2`.

Para ver os erros de um perfil, copie a fixture para fora do repositório, altere
um campo (por exemplo, `"network": "bridge"`) e rode o comando da fixture
apontando para a cópia.

As regras semânticas no manifesto bloqueado de exemplo:

```powershell
..\temporal-analysis-venv\Scripts\python -c "from pathlib import Path; from temporal_analysis.document_rules import load_checked_document; print(len(load_checked_document(Path('tools/temporal-analysis/tests/fixtures/manifests/manifest-locked.json'), 'manifest-locked')['conditions']))"
```

Resultado esperado: `30`, com `$LASTEXITCODE` igual a `0`.

E o mesmo manifesto com a segunda e a terceira condições trocadas, em memória:

```powershell
..\temporal-analysis-venv\Scripts\python -c "import json; from pathlib import Path; from temporal_analysis.document_rules import check_document; m = json.loads(Path('tools/temporal-analysis/tests/fixtures/manifests/manifest-locked.json').read_text(encoding='utf-8')); m['conditions'][1], m['conditions'][2] = m['conditions'][2], m['conditions'][1]; check_document(m, 'manifest-locked', 'teste')"
```

Resultado esperado: um *traceback* que termina em

```text
temporal_analysis.json_documents.InvalidDocumentError: teste is invalid:
  $.conditions: must follow the order of Section 2.1: position 1 should be ('java-general', 'coverage', '3'), found ('java-general', 'coverage', '6')
```

### 11.4. Prova de que os testes protegem o comportamento (opcional)

A ideia é a mesma da Seção 8.3 do guia da T01: estragar o código de propósito e
ver os testes falharem. Faça uma alteração por vez, rode os testes da Seção 11.2
e desfaça a alteração em seguida.

| Mutante | Alteração | Resultado esperado |
|---|---|---|
| A | Em `manifest-preliminary.schema.json`, trocar o primeiro `"additionalProperties": false` (o da raiz) por `true` | `FAILED (failures=2)`: caso `unknown root field` e `test_every_problem_is_reported_in_a_stable_order` |
| B | Em `json_documents.py`, apagar a linha `object_pairs_hook=_reject_duplicate_keys,` | `FAILED (failures=1)`: `test_rejects_duplicate_keys` |
| C | Em `project-profile.schema.json`, apagar a linha `"const": "none"` de `network` | `FAILED (failures=1)`: caso `network enabled` |
| D | Em `common.schema.json`, no `pattern` de `argv-argument`, trocar `(?:repo\|output\|filter)` por `(?:repo\|output\|filter\|bug_id)` | `FAILED (failures=2)`: casos `bug id outside benchmark commands` e `command with unknown token` |
| E | Em `json_documents.py`, trocar `if error.validator in ("not", "oneOf") and "description" in error.schema:` por `if False:` | `FAILED (failures=20)`: todas as regras de contexto perdem a mensagem legível |
| F | Em `document_rules.py`, trocar `if expected_item != found_item:` por `if False:` | `FAILED (failures=1)`: caso `windows out of order` |

Durante a implementação, outros 21 mutantes foram rodados numa cópia do pacote
contra a suíte de 74 testes, e todos foram detectados:

| Mutante | Falhas |
|---|---:|
| Regra de caminho aceita barra invertida | 1 |
| Tradução de `required` desligada | 31 |
| Sem o `else` do perfil de ferramenta | 4 |
| Versão sem a proteção contra `latest` | 1 (`0.8-latest`) |
| Usuário sem a checagem do grupo | 2 |
| Slug terminando em `$` | 1 (quebra de linha) |
| Perfil sem a regra de `image_digest` | 1 |
| Códigos de saída sem o máximo 255 | 1 |
| Unidade geral aceita campos de benchmark | 1 |
| Bloqueado aceita 29 condições | 1 |
| Timestamp sem `Z` | 2 |
| Resultado `completed` sem código de saída | 1 |
| Tentativa sem a regra "exatamente uma chave" | 2 |
| Solicitação de `go` aceita comandos | 1 |
| Família `not-applicable` sem motivo | 1 |
| Fila com Codec antes de Jsoup | 2 |
| Bloqueado pode mudar campos do qualificado | 1 |
| `TODO` deixa de ser placeholder | 1 |
| Datas impossíveis aceitas | 1 |
| Perfil pode sair da pasta do manifesto | 1 |
| Operador fora da família aceito | 1 |

O mutante da proteção contra `latest` mostrou uma lacuna: `latest` puro já era
recusado pela regra "precisa ter dígito", então nenhum caso exercitava a proteção
específica. O caso `latest with digits` (`0.8-latest`) foi acrescentado por isso.

### 11.5. Verificações feitas durante a implementação

- O pacote construído (`.whl`) contém os 17 schemas e os módulos
  `json_documents.py` e `document_rules.py`.
- Todos os arquivos `.py` do pacote e dos testes são sintaxe válida de Python 3.10
  (`ast.parse` com `feature_version=(3, 10)`).
- Todos os arquivos JSON são válidos, e nenhum arquivo novo tem espaço em branco
  no fim da linha, tabulação, BOM ou CR.
- Os manifestos regravados pelo construtor ficaram idênticos aos arquivos.

### 11.6. Checklist de revisão

- [ ] Os campos e valores do schema preliminar batem com a Seção 4.2.1 do plano.
- [ ] A regra de caminho bate com a Seção 7 do plano.
- [ ] O exemplo é igual ao exemplo estrutural do plano.
- [ ] Os campos dos perfis de projeto e de ferramenta batem com a Seção 4.2.2 do plano.
- [ ] Os campos do objeto Command batem com a Seção 4.2.1 do plano.
- [ ] As enumerações batem com as Seções 7.2, 7.4 e 7.7 do plano.
- [ ] Unit, PreparedUnit e Condition batem com a tabela da Seção 4.2.1 do plano.
- [ ] `attempt.json` e `result.json` batem com a Seção 4.3 do plano.
- [ ] Os inventários e o catálogo batem com as Seções 6.2 a 6.4 do plano.
- [ ] As regras semânticas da Seção 8.12 correspondem ao plano e à proposta.
- [ ] Os pontos da Seção 10.6 foram confirmados com o Nicholas.
- [ ] As fixtures não podem ser confundidas com documentos reais.
- [ ] Cada critério de aceite da Seção 1 tem teste.
- [ ] As mensagens de erro indicam campo e motivo de forma compreensível.

---

## 12. Limitações e próximos passos

- **Quem chama as regras:** os estágios ainda não existem. A partir da T21,
  `preflight`, `prepare`, `run` e `report` devem usar `load_checked_document` e
  as verificações entre documentos, e converter `InvalidDocumentError` no código
  de saída `2`.
- **Caminhos equivalentes:** dois textos diferentes para o mesmo arquivo, como
  `Profiles/x.json` e `profiles/x.json` no Windows, não são detectados como
  repetição.
- **Arquivos citados:** fora os perfis do preliminar, nenhuma regra confere se
  receitas, schemas nativos, catálogos, inventários e evidências existem ou ficam
  dentro da raiz de artefatos. Isso depende de consultar o disco e fica para T04 e
  T21.
- **Conteúdo entre documentos:** as regras não comparam, por exemplo, as linhas do
  ground truth com o inventário de entidades nem os testes congelados entre
  janelas. Essas comparações pertencem aos adaptadores e ao relatório (T16 a T19
  e T24).
- **Substituição de `{bug_id}`:** o schema só permite o token. Validar o ID do
  defeito antes de substituí-lo, como exige a Seção 4.1 ("nunca interpolar um ID
  nativo não validado em um caminho"), fica para os adaptadores de benchmark (T16
  e T17).
- **Versão exata é sintática:** `17` passa, embora possa representar uma linha
  inteira de versões. A fixação real depende das evidências das tasks de
  integração.
- **Usuário do contêiner:** a checagem é estática. Uma imagem mal construída
  poderia associar um nome como `pilot` ao uid 0; a T05 precisa inspecionar o
  processo.
- **Decisões a confirmar:** a lista da Seção 10.6.
- **Placeholders:** a busca procura marcas conhecidas. Um texto inventado sem essas
  marcas, como `ver depois`, não é detectado.
- **Local da chave duplicada:** o `json` do Python não informa em qual objeto a
  chave se repete, então o campo sai como `$..stage`, que no JSONPath significa
  "`stage` em algum nível do documento".
- **Números com parte decimal zero:** o padrão JSON Schema considera `1.0` igual a
  `1` e trata `30.0` como inteiro. Por isso `manifest_schema_version: 1.0` e
  `timeout_seconds: 30.0` passam; `1.5`, `true` e `"1"` são recusados. Recusar
  esses valores exige uma regra própria e fica para decisão do grupo.
- **Mensagens longas:** erros de tamanho de array repetem o array inteiro.
- **Dependências indiretas não fixadas:** a `rpds-py` 2026.6.3, instalada na
  verificação, exige Python 3.11 ou mais novo. No Python 3.10, o pip escolheria
  uma versão mais antiga que ainda atende ao `jsonschema` fixado, mas essa
  combinação não foi testada. A execução foi testada no Python 3.12.10.
