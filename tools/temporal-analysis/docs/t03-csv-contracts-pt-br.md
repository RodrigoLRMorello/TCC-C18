# T03: Contratos dos Oito CSVs — Guia de Revisão

> **Task:** T03 do [plano de implementação](../../../docs/methodology/temporal-analysis-implementation-plan-pt-br.md)
> (Seções 7 e 10).
>
> **Situação:** implementada em 15/09/2026. Algumas escolhas cobrem lacunas do
> plano e precisam ser confirmadas com o Nicholas (Seção 10.2).
>
> **Registro metodológico:** Seção 4 de
> [Metodologia e Progresso da Implementação do Piloto](../../../docs/methodology/temporal-analysis-implementation-progress-pt-br.md).

---

## 1. O que a task pede

Os resultados do piloto são publicados em oito arquivos CSV: qualificação,
escopos temporais, mapeamentos, execuções, cobertura, mutação, SFL e validação.
Eles são a evidência que vai para a monografia, e a Seção 7 do plano define cada
coluna, tipo, nulo, chave e ordem, além de regras de serialização.

A T03 transforma essa seção em código: um contrato por arquivo e um único motor
que serializa, lê e valida qualquer um deles. Sem isso, cada adaptador
escreveria o CSV do seu jeito, e um relatório aceitaria dados inconsistentes.

| Critério de aceite do plano | Como foi atendido |
|---|---|
| Cabeçalhos, tipos, nulos, enums, chaves e ordem seguem as tabelas | Cada contrato declara as colunas na ordem da tabela, com tipo e obrigatoriedade; a leitura confere cabeçalho, células, chave e ordem |
| Seis `track-status` sem unidade não colidem | A chave normaliza nulos para campo vazio e inclui linguagem e trilha; um teste grava as seis linhas sem unidade |
| Falha de mapeamento sem entidade é representável | `mapping_status=failed` aceita tipo e entidade vazios; a fixture tem essa linha |
| Arquivo sem registros contém cabeçalho válido | `serialize_csv(contract, [])` escreve só o cabeçalho, e a leitura devolve zero registros |
| Nenhum campo de cobertura usa statements | Um teste confere que nenhuma coluna tem "statement" no nome |
| Round-trip com Unicode, aspas, vírgulas, nulos, decimais e ordenação | Teste de ida e volta com esses valores, mais a releitura das oito fixtures |
| Rejeição de chave duplicada e nulabilidade inválida | Chave repetida aponta o registro original; cada regra de nulo condicional tem caso de teste |

---

## 2. Arquivos

| Arquivo | Papel |
|---|---|
| `temporal_analysis/csv_documents.py` | Motor: tipos de coluna, serialização, leitura, chaves e ordem |
| `temporal_analysis/csv_contracts.py` | Os oito contratos e suas regras de linha |
| `temporal_analysis/json_documents.py` (alterado) | Expõe `schema_contents`, para o CSV reusar os padrões do JSON |
| `temporal_analysis/document_rules.py` (alterado) | Expõe `condition_id_for`, usado pelos manifestos e pelos CSVs |
| `tests/fixtures/csv/*.csv` | Um exemplo fictício e canônico por contrato |
| `tests/test_csv_documents.py` | Testes do motor |
| `tests/test_csv_contracts.py` | Testes dos oito contratos |
| `docs/t03-csv-contracts-pt-br.md` | Este guia |

---

## 3. Como um CSV é descrito

Um contrato é uma tabela declarativa. Ele não tem código de leitura ou escrita:
diz apenas o que cada coluna aceita.

```python
TEMPORAL_SCOPES = CsvContract(
    name="temporal-scopes",
    columns=(
        _enum("unit_id", UNIT_IDS),
        _enum("window", WINDOWS),
        _kind("source_path", "repo-path"),
        _kind("anchor_sha", "git-sha"),
        _kind("cutoff_utc", "timestamp", required=False),
        ...
    ),
    key=("unit_id", "window", "source_path"),
    order=("unit_id", "window", "source_path"),
    rules=(_scope_rule,),
)
```

| Parte | O que significa |
|---|---|
| `columns` | As colunas **na ordem exata** do cabeçalho, com tipo, obrigatoriedade e valores aceitos |
| `key` | As colunas que identificam um registro; duas linhas com a mesma chave são recusadas |
| `order` | A ordem dos registros no arquivo |
| `rules` | Regras que dependem de mais de uma coluna da mesma linha |

`Column` guarda nome, tipo (`kind`), se aceita vazio (`required`), os valores de
um enum e os limites numéricos (`minimum` e `maximum`).

---

## 4. As regras de serialização da Seção 7.1

| Regra do plano | Onde ela é garantida |
|---|---|
| UTF-8 sem BOM | `read_csv` recusa o BOM e exige UTF-8 válido |
| Vírgula como delimitador | Dialeto padrão do módulo `csv` |
| LF entre registros e LF final | A escrita usa `lineterminator="\n"`; a leitura recusa CR fora de campo com aspas e exige a quebra final |
| Um cabeçalho com a ordem exata | A primeira linha precisa ser igual a `contract.header` |
| Quoting RFC 4180 | A escrita usa aspas mínimas e duplica aspas internas; a leitura recusa aspas dentro de campo sem aspas |
| Booleanos `true` ou `false` | Tipo `bool`; `True` é recusado |
| Timestamps ISO 8601 UTC | Tipo `timestamp`; a fração de segundo só é escrita quando não é zero |
| Inteiros em base 10 | Sem zeros à esquerda, sem sinal de mais |
| Decimais finitos com ponto, até 12 casas, half-even, sem zeros finais e sem notação exponencial | `format_decimal` na escrita e a expressão regular na leitura |
| Nulo como campo vazio sem aspas; string vazia não é um valor distinto | `None` corresponde ao campo vazio nos dois sentidos |
| Identificadores e SHAs como strings | Tipos `slug`, `git-sha`, `image-digest` e afins |

**Decimais, na prática.** `format_decimal` arredonda para 12 casas por half-even,
num contexto de 40 dígitos, e remove zeros finais: `1.50` vira `1.5`, `100` fica
`100`, `0.0000000000005` vira `0` e `0.666666666666500` vira `0.666666666666`,
porque o dígito anterior é par. A leitura recusa `0.50`, `1e-3`, `-0` e 13 casas.

---

## 5. Os tipos de coluna

| Tipo | Regra | Origem |
|---|---|---|
| `string` | Ao menos um caractere que não seja espaço | "Texto UTF-8 não vazio" (Seção 7.1) |
| `enum` | Um dos valores declarados, na ordem da tabela | Tabelas da Seção 7 |
| `int` | Inteiro base 10, com mínimo e máximo opcionais | Seção 7.1 |
| `decimal` | Decimal canônico, com mínimo e máximo opcionais | Seção 7.1 |
| `bool` | `true` ou `false` | Seção 7.1 |
| `timestamp` | UTC no formato do plano, com data e hora reais | Seção 7.1 |
| `git-sha`, `image-digest`, `slug`, `url`, `repo-path`, `artifact-path`, `condition-id` | Os mesmos padrões dos documentos JSON | `common.schema.json` da T02 |

Os padrões vêm de `schema_contents("common")`, o schema comum da T02. Assim, a
regra de caminho relativo, o formato do SHA e o do digest existem em um lugar só,
e uma mudança vale para JSON e CSV ao mesmo tempo. As mensagens de erro também
são as mesmas.

As enumerações de linguagem, trilha, ferramenta, janela, status de mutação e
estágios de qualificação também são lidas desse schema, em vez de copiadas.

---

## 6. O caminho de uma validação

```text
escrita:  serialize_csv(contrato, linhas)
   ├── converte cada valor Python em texto canônico  (format_cell)
   ├── relê cada texto para validar tipo e limites   (parse_cell)
   ├── aplica as regras de linha do contrato
   ├── confere a chave
   └── ordena os registros e escreve com aspas mínimas

leitura:  read_csv(caminho, contrato) → parse_csv(contrato, texto, origem)
   ├── recusa BOM, UTF-8 inválido, CR e falta de LF final
   ├── confere o cabeçalho e o número de campos de cada registro
   ├── converte cada campo no valor Python                 (parse_cell)
   ├── aplica as regras de linha e confere a chave
   └── confere a ordem dos registros
```

Os problemas usam a mesma notação dos documentos JSON: `$[0]` é o primeiro
registro depois do cabeçalho, e `$[0].coluna` é uma célula. Exemplo real, com a
fixture de cobertura alterada em três linhas:

```text
coverage-results.csv is invalid:
  $[0].line_coverage: must be empty when eligible_lines is 0
  $[0].report_status: must be 'not-applicable' exactly when eligible_lines is 0
  $[1].missed_lines: covered_lines + missed_lines must equal eligible_lines
  $[2].line_coverage: '0.50' must be a finite decimal with a dot, at most 12 places, no exponent and no trailing zeros
```

As regras de linha só rodam quando todas as células daquela linha são válidas.
Por isso a linha `$[2]`, que tem um decimal fora do formato, mostra só esse
problema: corrigido o formato, uma nova execução mostra o que mais houver.

---

## 7. Os oito contratos

| Contrato | Colunas | Chave | Ordem |
|---|---:|---|---|
| `repository-qualification` | 15 | linguagem, rank, sujeito, etapa, tentativa | A mesma, com as etapas na ordem declarada |
| `temporal-scopes` | 9 | unidade, janela, caminho | Unidade, janela (`full`, 3, 6, 9, 12), caminho |
| `tool-scope-mappings` | 16 | condição, caminho, tipo e entidade nativos | A mesma, com as condições na ordem da Seção 2.1 |
| `pilot-runs` | 15 | condição, tentativa | A mesma |
| `coverage-results` | 20 | condição, caminho | A mesma |
| `mutation-results` | 18 | condição, caminho, linha, operador nativo, chave nativa | A mesma |
| `sfl-results` | 30 | condição, fórmula, caminho, linha | A mesma, com as fórmulas na ordem Ochiai, Tarantula, Jaccard |
| `validation-results` | 15 | escopo, linguagem, trilha, unidade, condição, tentativa, artefato, regra | A mesma |

São 138 colunas, o mesmo total das tabelas do plano. Na ordenação, campos vazios
vêm primeiro, enums seguem a ordem declarada e as condições seguem a ordem da
Seção 2.1, e não a alfabética: `java-general-coverage-jacoco-full` vem antes de
`...-3m`, porque a janela `full` é a primeira.

---

## 8. As regras de linha

| Contrato | Regras |
|---|---|
| `repository-qualification` | `queue-disposition` usa tentativa 0 e as demais etapas usam 1 ou 2; `failure_code` existe exatamente quando o status é `failed`, `blocked` ou `pending-decision`; etapa executada exige evidência; `benchmark_bug_id` é igual ao sujeito e vazio no sujeito `general`; o benchmark é o da linguagem |
| `temporal-scopes` | `cutoff_utc` é vazio na janela `full` e obrigatório nas demais |
| `tool-scope-mappings` | Tipo e entidade nativos aparecem juntos; `mapped` exige entidade, relação, filtro e `track_scope_status=applicable`, e proíbe motivo; `not-applicable` exige os dois status `not-applicable`, sem entidade e com motivo; `failed` é aplicável, com motivo e sem filtro; `provenance` só existe em relação `derived` |
| `pilot-runs` | `retry_reason` só na tentativa 2; duração existe exatamente quando início e fim são conhecidos; `completed` exige início, fim e código de saída; o fim não é anterior ao início; `result_path` aponta para um `result.json` |
| `coverage-results` | `covered + missed = eligible` para linhas e para branches; `not-applicable` corresponde exatamente a zero linhas elegíveis; `validated-zero` exige zero linhas cobertas; os três contadores de branch existem juntos; `branch_coverage` existe apenas com branches e denominador positivo |
| `mutation-results` | `native_status` é vazio somente quando o status vem do adaptador; `coverage-derived` exige status canônico `uncovered` |
| `sfl-results` | Fora do escopo não há contagens, score, posição nem instrumentação; em escopo a linha é ranqueada; `window_rank` e `tie_size` seguem `ranked`; cada Top-n corresponde a `window_rank ≤ n`; o EXAM existe apenas em linha de ground truth em escopo, com numerador igual à posição e valor igual à razão dos dois campos |
| `validation-results` | `condition_id` e `window` existem apenas no escopo `condition`; o escopo `track` exige linguagem e trilha; a unidade combina com a linguagem; a condição combina com unidade, trilha e janela; `track-status` só existe no escopo `track`, com valor `validated`, `blocked` ou `invalid`; `main-study-readiness` só no escopo `pilot`, com `go` ou `no-go` |

Cinco contratos citam uma condição. Nesses, uma regra comum confere que a unidade
pertence à linguagem, que a trilha vale para o papel da unidade, que a ferramenta
é daquela linguagem e trilha e que o `condition_id` é exatamente o que a Seção 2.1
manda montar. É a mesma função usada pelo manifesto bloqueado na T02.

---

## 9. Testes

| Arquivo e teste | Casos | Cobre |
|---|---:|---|
| `TestSerialization` (6 testes) | — | Round-trip com aspas, vírgula, quebra de linha e acento; texto canônico; ordenação na escrita; arquivo só com cabeçalho; arredondamento de decimais; chave repetida |
| `TestSerialization.test_python_values_of_the_wrong_type_are_rejected` | 9 | Texto em coluna inteira, booleano em coluna inteira, `float` em decimal, inteiro em booleano, data sem fuso, texto em timestamp, valor obrigatório ausente, coluna desconhecida, valor fora do intervalo |
| `TestParsing` (6 testes) | 20 | Decimais fora do formato; inteiro com zero à esquerda; booleano capitalizado; data impossível e com fuso; janela desconhecida; caminho absoluto; texto em branco; contador negativo; cabeçalho ausente ou fora de ordem; número de campos; falta de LF final; CR; aspas soltas; registro fora de ordem e repetido; BOM e UTF-8 inválido |
| `TestContracts` (3 testes) | 24 | As oito fixtures são válidas e canônicas; as colunas batem com as tabelas do plano; cada contrato aceita um arquivo só com cabeçalho |
| `TestRepositoryQualification` | 11 | As regras da Seção 8, mais URL, digest e chave repetida |
| `TestTemporalScopes` | 4 | Cutoff e janela, unidade desconhecida, distância negativa |
| `TestToolScopeMappings` (2 testes) | 11 | Cada combinação de `mapping_status`, mais condição e ferramenta |
| `TestPilotRuns` | 7 | Retentativa, duração, `completed`, ordem dos tempos, caminho do resultado, tentativa 3 |
| `TestCoverageResults` | 7 | Contadores, status, cobertura vazia e branches |
| `TestMutationResults` | 4 | Status nativo, status derivado de cobertura, linha 0 |
| `TestSflResults` | 9 | Escopo, ranqueamento, Top-n e EXAM |
| `TestValidationResults` (2 testes) | 8 | Escopos, regras especiais e as seis linhas `track-status` sem unidade |

As fixtures foram escritas à mão, e não geradas pelo código. Por isso o teste que
lê cada uma e a reescreve serve de prova independente: se a serialização mudar de
comportamento, o texto deixa de bater byte a byte.

---

## 10. Decisões tomadas

### 10.1. Do plano e da implementação

| Decisão | Escolha | Base | Motivo |
|---|---|---|---|
| Forma dos contratos | Tabela declarativa por arquivo, com um motor único | Implementação | Uma só implementação de serialização, chave e ordem para os oito CSVs |
| Tipos e enumerações | Lidos do `common.schema.json` da T02 | Implementação | Mesma regra e mesma mensagem em JSON e CSV |
| Ordenação na escrita | `serialize_csv` ordena os registros | Implementação | Saída determinística, independentemente de quem produz as linhas |
| Nulos na chave | Normalizados para campo vazio | Plano (Seção 7.9) | Regra explícita da tabela |
| `unit_id` e `condition_id` | Enum das quatro unidades e padrão da Seção 2.1 | Plano (Seção 4.2.1) | O plano define `unit_id=<language>-<role>` e o formato do ID da condição |
| Correlação entre linguagem, trilha, ferramenta e condição | Conferida em toda linha que cita uma condição | Plano (Seções 2.1 e 6) | Uma linha inconsistente invalidaria a rastreabilidade |
| Timestamps | `datetime` com fuso UTC; fração só quando não é zero | Implementação | Regra de código do projeto e formato canônico |
| Decimais | `Decimal` ou `int`; `float` é recusado | Implementação | Evita o erro binário do `float` em evidência persistida |
| Regras de linha | Só rodam quando as células da linha são válidas | Implementação | Evita mensagens em cascata a partir de um erro de formato |
| `attempt_number` | 1 ou 2, e 0 apenas em `queue-disposition` | Plano (Seções 2.1 e 7.2) | Valores normativos |

### 10.2. Interpretações a confirmar com o Nicholas

| Ponto | Interpretação |
|---|---|
| "`benchmark_bug_id` vazio fora da qualificação de defeito" | O campo é igual ao `qualification_subject` quando existe, e vazio quando o sujeito é `general` |
| "`evidence_path` vazio apenas quando nenhuma etapa foi executada" | Obrigatório quando `attempt_number` é 1 ou 2; pode faltar na disposição da fila, que usa 0 |
| `condition_id` e `window` fora do escopo `condition` | Devem ficar vazios |
| `main-study-readiness` | Pertence ao escopo `pilot` |
| Ordem por "unidade" na validação | Segue a ordem das unidades da Seção 2.1 |
| `native_exit_code` | Inteiro de 0 a 255, como no `result.json` da T02 |
| `failure_code`, `rule` e `qualification_subject` | Tratados como slugs, porque entram em caminhos e comparações |

---

## 11. Como verificar

Os comandos são para o PowerShell, a partir da raiz do repositório.

### 11.1. Testes automáticos

```powershell
..\temporal-analysis-venv\Scripts\python -m unittest discover tools/temporal-analysis/tests -v
```

Resultado esperado: `Ran 100 tests` e `OK`, sendo 7 da T01, 67 da T02 e 26 da T03.

### 11.2. Ler e reescrever uma fixture

```powershell
..\temporal-analysis-venv\Scripts\python -c "from pathlib import Path; from temporal_analysis.csv_contracts import CONTRACTS_BY_NAME; from temporal_analysis.csv_documents import read_csv, serialize_csv; c = CONTRACTS_BY_NAME['sfl-results']; p = Path('tools/temporal-analysis/tests/fixtures/csv/sfl-results.csv'); print(serialize_csv(c, read_csv(p, c)) == p.read_text(encoding='utf-8'))"
```

Resultado esperado: `True`, ou seja, a reescrita é idêntica ao arquivo.

### 11.3. Ver uma recusa

```powershell
..\temporal-analysis-venv\Scripts\python -c "from temporal_analysis.csv_contracts import CONTRACTS_BY_NAME; from temporal_analysis.csv_documents import parse_csv; c = CONTRACTS_BY_NAME['temporal-scopes']; parse_csv(c, ','.join(c.header) + chr(10) + 'java-general,full,src/A.java,1111111111111111111111111111111111111111,2025-10-31T12:00:00Z,aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa,2026-01-20T10:30:00Z,2,80' + chr(10), 'teste')"
```

Resultado esperado: um *traceback* terminando em
`$[0].cutoff_utc: must be empty for the full window`.

### 11.4. Prova de que os testes protegem o comportamento (opcional)

| Mutante | Alteração | Resultado esperado |
|---|---|---|
| A | Em `csv_documents.py`, trocar `rounded = round_decimal(Decimal(value))` por `rounded = Decimal(value)` | `FAILED (failures=4, errors=1)` |
| B | Em `csv_documents.py`, na leitura, trocar `if key in first_index_by_key:` por `if False:` | `FAILED (failures=3)` |
| C | Em `csv_contracts.py`, trocar a soma de cobertura `if row["covered_lines"] + ...` por `if False:` | `FAILED (failures=1)`: caso `counters that do not add up` |

Durante a implementação, 15 mutantes foram rodados numa cópia do pacote contra a
suíte de 100 testes, e todos foram detectados:

| Mutante | Falhas |
|---|---:|
| Decimais não arredondados | 4 falhas e 1 erro |
| Timestamp sempre com fração | 4 |
| Zeros finais aceitos em decimais | 1 |
| Célula vazia aceita em coluna obrigatória | 1 |
| Cabeçalho não conferido | 1 |
| Chave duplicada aceita | 3 |
| Ordem dos registros não conferida | 1 |
| Quebra de linha CR aceita | 1 |
| Aspas soltas aceitas | 1 |
| Soma de cobertura não conferida | 1 |
| Top-n não conferido contra a posição | 1 |
| `condition_id` não recalculado | 1 |
| Tentativas da qualificação não conferidas | 1 |
| Campos obrigatórios por escopo ignorados | 1 |
| Razão do EXAM não recalculada | 1 |

### 11.5. Checklist de revisão

- [ ] As colunas, os tipos e a nulabilidade de cada contrato batem com as tabelas das Seções 7.2 a 7.9.
- [ ] As chaves e as ordens batem com as tabelas.
- [ ] As regras de serialização da Seção 7.1 estão todas cobertas.
- [ ] As interpretações da Seção 10.2 foram confirmadas com o Nicholas.
- [ ] As fixtures não podem ser confundidas com dados reais.
- [ ] Cada regra de linha tem caso de teste negativo.

---

## 12. Limitações e próximos passos

- **Escrita em disco:** a T03 entrega serialização e leitura. A gravação atômica,
  a separação entre fontes imutáveis e projeções e a reconstrução dos CSVs são da
  T04.
- **Recalcular métricas:** os contratos conferem as identidades escritas nas
  tabelas, como `covered + missed = eligible` e a razão do EXAM, mas não
  recalculam cobertura, score de mutação nem os scores de SFL a partir dos
  contadores. Isso pertence às trilhas (T20) e ao relatório (T24).
- **Consistência entre linhas:** não é conferido, por exemplo, se `ef + nf` é o
  mesmo em todas as linhas de uma condição de SFL, nem se os arquivos citados
  existem. Essas verificações dependem do inventário congelado e do relatório.
- **Consistência entre arquivos:** o `condition_id` é validado contra a própria
  linha, e não contra o manifesto bloqueado. Essa ligação é feita pelo `prepare` e
  pelo `report` (T22 e T24).
- **Interpretações pendentes:** a lista da Seção 10.2.
- A execução foi testada somente no Python 3.12.
