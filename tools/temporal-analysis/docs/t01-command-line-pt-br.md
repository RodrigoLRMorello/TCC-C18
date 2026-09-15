# T01: Pacote e Linha de Comando — Guia de Revisão

> **Task:** T01 do [plano de implementação](../../../docs/methodology/temporal-analysis-implementation-plan-pt-br.md)
> (Seção 10).
>
> **Situação:** implementada e validada em 14/09/2026, inclusive com instalação
> em um ambiente Python limpo. Nenhum estágio do piloto está implementado ainda.
>
> **Registro metodológico:** Seção 2 de
> [Metodologia e Progresso da Implementação do Piloto](../../../docs/methodology/temporal-analysis-implementation-progress-pt-br.md).

Este guia explica o que a T01 entrega, como cada arquivo funciona, quais
decisões foram tomadas e como verificar o resultado.

---

## 1. O que a task pede

A T01 cria a "casca" do programa do piloto: o pacote Python
`tools/temporal-analysis/` e o comando `temporal-analysis`, com os quatro
subcomandos do plano. Nenhum subcomando executa o piloto ainda; eles apenas
mostram a ajuda, conferem os argumentos e avisam que não estão implementados.
As tasks seguintes vão preencher cada subcomando.

| Critério de aceite do plano | Como foi atendido |
|---|---|
| A instalação local disponibiliza `temporal-analysis` | `pyproject.toml` declara o comando; verificado em ambiente limpo |
| `--help` lista os argumentos documentados sem Docker ou rede | A ajuda é montada só com `argparse`, sem abrir arquivos nem acessar rede |
| Argumentos inválidos retornam `2` | Comportamento padrão do `argparse`, coberto por testes |
| Comandos não implementados informam isso e não emitem sucesso | Cada estágio avisa qual task o implementará e retorna `2` |
| README com instalação e requisitos do host | `tools/temporal-analysis/README.md` |
| Teste de CLI para ajuda e erro de argumento | `tests/test_cli.py`, com 7 testes |

---

## 2. Arquivos

| Arquivo | Papel |
|---|---|
| `pyproject.toml` | Descreve o pacote e cria o comando `temporal-analysis` na instalação |
| `temporal_analysis/__init__.py` | Marca a pasta como pacote Python; fica vazio, como na triagem |
| `temporal_analysis/cli.py` | Linha de comando: subcomandos, argumentos e códigos de saída |
| `tests/test_cli.py` | Testes automáticos da linha de comando |
| `README.md` | Instalação, requisitos, uso e testes |
| `docs/t01-command-line-pt-br.md` | Este guia |
| `.gitignore`, na raiz do repositório | Recebeu a linha `*.egg-info/` |

---

## 3. O caminho de uma execução

```text
Terminal:  temporal-analysis pilot run --manifest m.json --artifacts a
   │
   │  o comando foi criado pela instalação e aponta para main()
   ▼
temporal_analysis.cli.main()
   │
   ├── build_parser()      monta as regras da linha de comando
   ├── parse_args()        confere o que foi digitado
   │     ├── --help            → imprime a ajuda e encerra com código 0
   │     └── argumento errado  → imprime o erro e encerra com código 2
   │
   └── estágio válido      → avisa "not implemented (task T23)" e retorna 2
```

---

## 4. `pyproject.toml`

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"
```

Indica que o pacote é construído com o `setuptools`, a mesma escolha da
ferramenta de triagem.

```toml
[project]
name = "tcc-temporal-analysis"
version = "0.1.0"
requires-python = ">=3.10"
```

Nome, versão e versão mínima do Python. O mínimo de 3.10 segue a triagem e evita
exigir atualização nas máquinas do grupo.

```toml
[project.scripts]
temporal-analysis = "temporal_analysis.cli:main"
```

É esta linha que cria o comando. Na instalação, o pip gera um executável chamado
`temporal-analysis` que chama a função `main` do módulo `temporal_analysis.cli`.

```toml
[tool.setuptools]
packages = ["temporal_analysis"]
```

Informa qual pasta contém o código a ser instalado.

---

## 5. `temporal_analysis/cli.py`, bloco a bloco

### 5.1. `ExitCode`

```python
class ExitCode(IntEnum):
    SUCCESS = 0
    INVALID_INPUT_OR_TERMINAL_FAILURE = 2
    HUMAN_DECISION_PENDING = 3
    RETRYABLE_TECHNICAL_FAILURE = 4
```

São os quatro códigos de saída da Seção 3 do plano, com nomes. `IntEnum` faz
cada nome funcionar também como número, então `ExitCode.SUCCESS` vale `0` quando o
processo termina. Assim o código fala em `HUMAN_DECISION_PENDING`, e não em um
`3` solto que alguém precisaria decorar.

### 5.2. `EXIT_CODE_DESCRIPTIONS`

Um dicionário com a descrição de cada código. Ele alimenta a lista "exit codes"
que aparece no fim de toda ajuda. Como a lista é gerada a partir do mesmo
`ExitCode`, código e ajuda não ficam dessincronizados.

### 5.3. `PilotCommand` e `PILOT_COMMANDS`

```python
@dataclass(frozen=True)
class PilotCommand:
    name: str
    summary: str
    manifest_help: str
    planned_task: str
```

Uma "ficha" para cada estágio do piloto. `frozen=True` torna a ficha imutável:
depois de criada, não pode ser alterada por engano. `PILOT_COMMANDS` guarda as
quatro fichas:

| `name` | `summary` (ajuda) | Manifesto que recebe | `planned_task` |
|---|---|---|---|
| `preflight` | Qualifica candidatos, ferramentas e ambientes | Preliminar | T21 |
| `prepare` | Consolida a qualificação e trava as 30 condições | `manifest.qualified.json` | T22 |
| `run` | Executa as condições pendentes em sequência | `manifest.locked.json` | T23 |
| `report` | Valida as evidências e decide go ou no-go | Qualquer um dos três | T08 e T24 |

Os manifestos e as tasks seguem as Seções 3.1 e 10 do plano. Tudo o que depende
dos estágios lê essas fichas: a montagem do parser, a ajuda e a mensagem de "não
implementado". Mudar um estágio exige alterar um único lugar.

### 5.4. `build_parser()`

Monta a linha de comando com o módulo `argparse`, da biblioteca padrão do Python,
em três níveis:

```text
temporal-analysis            programa
└── pilot                    grupo (obrigatório)
    ├── preflight            estágio (obrigatório escolher um)
    ├── prepare
    ├── run
    └── report
```

- `required=True` nos dois níveis de subcomando: digitar só `temporal-analysis`
  ou só `temporal-analysis pilot` é um erro.
- `--manifest` e `--artifacts` são obrigatórios em todos os estágios, porque o
  plano exige caminhos explícitos.
- `type=Path` transforma o texto em caminho, mas o arquivo **não é aberto**.
  Validar manifestos é escopo da T02; por isso `--help` funciona em qualquer
  máquina.
- `--condition-id` existe só no `run`, como define a Seção 3 do plano. Nos outros
  estágios, ele é recusado como argumento desconhecido.
- `set_defaults(pilot_command=command)` guarda a ficha do estágio escolhido no
  resultado da leitura dos argumentos, para `main()` saber qual foi, sem comparar
  textos.
- `RawDescriptionHelpFormatter` mantém a lista de códigos de saída com uma linha
  por código.

### 5.5. `main()`

```python
def main(argv: Sequence[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    command: PilotCommand = arguments.pilot_command
    print(f"temporal-analysis: 'pilot {command.name}' is not implemented yet "
          f"(planned in task {command.planned_task}).", file=sys.stderr)
    return ExitCode.INVALID_INPUT_OR_TERMINAL_FAILURE
```

- `argv` permite que os testes passem argumentos diretamente. Quando é `None`,
  o `argparse` usa o que foi digitado no terminal.
- Para `--help` e para argumentos inválidos, o próprio `argparse` encerra o
  programa, com código `0` e `2` respectivamente. O código `2` do `argparse`
  coincide com o do plano para entrada inválida.
- Para um estágio válido, a mensagem vai para a saída de erro (`stderr`), e a
  saída padrão fica livre para resultados reais no futuro.
- **Por que retornar `2`:** no plano, `0` significa sucesso, `3` decisão humana
  pendente e `4` nova tentativa permitida. Nenhum desses descreve "ainda não
  existe". O `2` (entrada inválida ou falha terminal) é o único adequado.

### 5.6. `_exit_codes_epilog()` e o bloco final

`_exit_codes_epilog()` monta o texto da lista de códigos. O sublinhado inicial
indica uso interno do módulo.

```python
if __name__ == "__main__":
    sys.exit(main())
```

Permite rodar `python -m temporal_analysis.cli` sem instalar o pacote, útil para
testes rápidos.

---

## 6. Testes: `tests/test_cli.py`

### 6.1. Como o `unittest` funciona

- `unittest` é o framework de testes que vem com o Python, sem instalação.
- Cada classe que herda de `unittest.TestCase` agrupa testes relacionados, e cada
  método que começa com `test_` é um teste.
- Métodos como `assertEqual` e `assertIn` fazem as verificações; se uma falhar, o
  teste falha e mostra o valor esperado e o obtido.
- `self.subTest(...)` repete a mesma verificação para vários casos e informa cada
  caso separadamente.
- `python -m unittest discover <pasta>` encontra e roda todos os arquivos
  `test_*.py` da pasta.

### 6.2. Peças auxiliares

- `sys.path.insert(...)` permite importar o pacote sem instalá-lo, como nos testes
  da triagem.
- `PATH_ARGUMENTS` usa caminhos que **não existem**. Isso prova que a T01 não abre
  manifestos nem artefatos.
- `run_cli(argv)` executa `main()` no mesmo processo, captura o que seria impresso
  na saída padrão e na saída de erro, e converte o encerramento feito pelo
  `argparse` (`SystemExit`) em código de saída.

### 6.3. O que cada teste verifica

| Teste | Verifica | Critério |
|---|---|---|
| `test_top_level_help_documents_the_exit_codes` | `--help` termina com `0` e lista os quatro códigos | Ajuda sem Docker ou rede |
| `test_pilot_exposes_the_four_planned_stages` | Existem exatamente `preflight`, `prepare`, `run` e `report`, nessa ordem | Quatro subcomandos |
| `test_stage_help_documents_the_required_paths` | A ajuda de cada estágio mostra `--manifest PATH` e `--artifacts PATH`; `--condition-id ID` só aparece no `run` | Argumentos documentados |
| `test_invalid_command_lines_exit_with_code_2` | Oito linhas inválidas terminam com `2`, mostram `usage:` na saída de erro e nada na saída padrão | Argumentos inválidos retornam `2` |
| `test_stages_report_that_they_are_not_implemented_without_success` | Cada estágio termina com `2` (nunca `0`) e cita "not implemented" e sua task | Não emitir sucesso |
| `test_run_accepts_a_condition_id` | O `run` aceita `--condition-id` | Seção 3 do plano |
| `test_exit_codes_match_the_implementation_plan` | Os valores são `0`, `2`, `3` e `4` | Seção 3 do plano |

As oito linhas inválidas testadas são: nenhum argumento; grupo sem estágio;
grupo desconhecido; estágio desconhecido; falta de `--manifest`; falta de
`--artifacts`; opção desconhecida; e `--condition-id` fora do `run`.

### 6.4. Ajuste feito durante a implementação

Na primeira versão, `test_stage_help_documents_the_required_paths` procurava o
texto `--condition-id` na ajuda e falhou para `preflight`, `prepare` e `report`.
A causa estava no teste: a lista de códigos de saída de todas as ajudas menciona
`run --condition-id`. O teste passou a procurar `--condition-id ID`, que é como a
opção aparece na lista de opções. O comando não mudou.

---

## 7. Decisões tomadas

| Decisão | Escolha | Motivo |
|---|---|---|
| Framework de testes | `unittest` | Mesmo da triagem e sem dependências; decidido por Rodrigo |
| Python mínimo | 3.10 | Igual à triagem e compatível com as máquinas do grupo; decidido por Rodrigo |
| Código de saída de estágio não implementado | `2` | Único código do plano que não significa sucesso, decisão pendente ou nova tentativa |
| Pasta `commands/` | Não criada | O plano pede o comando instalado; evita estrutura sem uso |
| `*.egg-info/` no `.gitignore` | Adicionado | A instalação em modo editável cria essa pasta dentro do pacote |
| Validação dos manifestos | Não feita | Escopo da T02 |

---

## 8. Como verificar

Todos os comandos abaixo são para o PowerShell, a partir da raiz do repositório.

### 8.1. Testes automáticos

```powershell
python -m unittest discover tools/temporal-analysis/tests -v
```

Resultado esperado: `Ran 7 tests` e `OK`.

> **Nota a partir da T02:** o pacote passou a depender do `jsonschema`, então os
> testes devem rodar com o Python do ambiente virtual da Seção 8.2
> (`..\temporal-analysis-venv\Scripts\python -m unittest discover tools/temporal-analysis/tests -v`),
> e o total de testes aumenta. A instalação também passa a baixar essas
> dependências. Ver a Seção 11 do
> [guia da T02](t02-json-schemas-pt-br.md).

### 8.2. Instalação e uso

Crie um ambiente virtual fora do repositório e instale o pacote. A instalação
baixa o `setuptools` do PyPI.

```powershell
python -m venv ..\temporal-analysis-venv
..\temporal-analysis-venv\Scripts\python -m pip install -e tools\temporal-analysis
```

Depois rode cada linha e confira o código de saída com `$LASTEXITCODE`:

| Comando | Resultado esperado | `$LASTEXITCODE` |
|---|---|---|
| `..\temporal-analysis-venv\Scripts\temporal-analysis --help` | Ajuda com a lista de códigos | `0` |
| `..\temporal-analysis-venv\Scripts\temporal-analysis pilot run --help` | Ajuda com `--manifest`, `--artifacts` e `--condition-id` | `0` |
| `..\temporal-analysis-venv\Scripts\temporal-analysis pilot preflight --manifest m.json --artifacts a` | `'pilot preflight' is not implemented yet (planned in task T21)` | `2` |
| `..\temporal-analysis-venv\Scripts\temporal-analysis pilot report --manifest m.json` | Erro: falta `--artifacts` | `2` |
| `..\temporal-analysis-venv\Scripts\temporal-analysis pilot report --manifest m.json --artifacts a --condition-id x` | Erro: argumento desconhecido | `2` |

Os arquivos `m.json` e `a` não precisam existir. A instalação cria a pasta
`tools/temporal-analysis/tcc_temporal_analysis.egg-info/`, ignorada pelo Git. Para
remover o ambiente, apague a pasta `..\temporal-analysis-venv`.

### 8.3. Prova de que os testes protegem o comportamento (opcional)

1. Em `temporal_analysis/cli.py`, na função `main()`, troque
   `return ExitCode.INVALID_INPUT_OR_TERMINAL_FAILURE` por
   `return ExitCode.SUCCESS`.
2. Rode os testes da Seção 8.1. Resultado esperado: `FAILED (failures=5)`, com
   falhas nos quatro estágios de
   `test_stages_report_that_they_are_not_implemented_without_success` e em
   `test_run_accepts_a_condition_id`.
3. Desfaça a troca à mão e rode os testes de novo. Resultado esperado: `OK`.

Essa alteração proposital é um mutante, na mesma ideia do teste de mutação
estudado no trabalho: os testes "matam" o mutante.

### 8.4. Checklist de revisão

- [ ] Os subcomandos e argumentos batem com a Seção 3 do plano.
- [ ] Os códigos de saída batem com a Seção 3 do plano.
- [ ] As tasks citadas nas mensagens batem com a Seção 10 do plano.
- [ ] Os testes cobrem todos os critérios de aceite da T01.
- [ ] O README explica instalação e requisitos.

---

## 9. Limitações e próximos passos

- Nenhum estágio executa o piloto; isso começa nas tasks seguintes.
- Os caminhos de `--manifest` e `--artifacts` não são validados; isso é escopo da
  T02.
- A compatibilidade com Python 3.10 foi conferida apenas na sintaxe; a execução
  foi testada no Python 3.12.
- As instruções de instalação para Linux e macOS não foram testadas.
