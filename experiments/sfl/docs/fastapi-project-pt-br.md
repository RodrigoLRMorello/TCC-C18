# Projeto fastapi: SFL com janelas temporais (Python)

Documento do projeto, escrito em 2026-11-07 a partir da execução oficial do mesmo dia. Registra como o projeto foi configurado, o que deu errado, como reproduzir e o que resultou. As regras citadas (A, B, C, P) estão em `sfl-experiment-rules-pt-br.md` e `sfl-experiment-rules-python-pt-br.md`.

## 1. Resumo

| | |
|---|---|
| Bugs no BugsInPy | 16 |
| Com gabarito (candidatos) | 14 |
| Elegíveis (gabarito na janela de 3 meses) | 13 |
| **Analisados** | **6** (bugs 1, 3, 4, 6, 12 e 16) |
| Fora depois da triagem | 7 não ranqueados (C2): bugs 2, 5, 8, 9, 11, 13 e 14 |
| Testes coletados por bug | 286 a 784 |
| Testes excluídos por bug | 0% a 0,35% |
| Tempo de preparação por bug | 3 a 5 minutos, quase todo na instalação dos pacotes |

**Nenhum bug muda de posição em nenhuma janela.** A janela de 3 meses mantém 94,6% das linhas, e as de 6, 9 e 12 meses mantêm todas.

**Mais da metade dos bugs elegíveis fica sem ranking (7 de 13).** O código do defeito roda quando o app de teste é montado, na importação do módulo de teste, e não quando o teste que falha roda (seção 5).

## 2. Configuração

| Item | Valor | Por quê |
|---|---|---|
| Python | 3.8.20 (imagem `python:3.8`) | `python_version="3.8.3"` no BugsInPy (P5) |
| Pacote medido | `fastapi` | P10 |
| Pasta de testes | `tests` | Fora do pacote medido |
| Executor no BugsInPy | `pytest`, um teste por bug | Nós rodamos a suíte inteira (P2) |
| Executor real do projeto | `scripts/test.sh`: `PYTHONPATH` com os exemplos do tutorial, depois pytest | Não há `pytest.ini`, `setup.cfg` nem `tox.ini` |
| `env` | `PYTHONPATH="docs_src:docs/src"`, `SFL_CLEAN_FILES="test.db"` | Seção 3 |
| Dependências | `requirements.txt` do BugsInPy (pytest 5.4.3) | Removido (P3): `fastapi==0.55.1`, segunda cópia do projeto |
| `install` | `pth` | O `pip install -e` não funciona (seção 3) |
| `requirements_pin` | bugs 9 e 11: `pydantic==0.30`, `starlette==0.12.7` | Seção 3. Decisão de 2026-11-07 |

Tudo isso está no `tool/projects.json`.

**Validação do executor (P2).** O `scripts/test.sh` põe os exemplos do tutorial no `PYTHONPATH` (`./docs_src` nos bugs 1 a 3, `./docs/src` nos bugs 4 a 16), porque os testes de tutorial (`tests/test_tutorial/`) importam esses exemplos. Os dois nomes vão no `PYTHONPATH`, e o que não existe é ignorado. Diferença que fica: nos bugs 4 a 15 o projeto chama `pytest` sem pasta e roda também 2 arquivos de exemplo em `docs/src/app_testing/`; nós rodamos só `tests`, como nos bugs 1 a 3.

## 3. Problemas encontrados

| # | Sintoma | Causa | Solução | Efeito |
|---|---|---|---|---|
| 1 | `pip install -e` falha: `The [tool.flit.metadata] table is no longer supported` | O `pyproject.toml` daquela época usa o formato antigo do flit, que o `flit_core` atual recusa, e não existe `setup.py` | `install: "pth"`: um arquivo `.pth` põe a pasta da versão no caminho do venv, que é o que a instalação editável faz por baixo. O script confere que o `fastapi` é importado dessa pasta | Todos os bugs |
| 2 | Bugs 8, 9 e 11: `the fixed version still fails with the exclusions` | O exemplo `sql_app` do tutorial grava `./test.db` na pasta da versão e não apaga. Na execução seguinte, `test_create_user` falha (usuário já cadastrado) | `SFL_CLEAN_FILES="test.db"`: o arquivo é apagado antes de cada execução do pytest e da coleta, como num checkout limpo do CI | Bugs 8, 9 e 11 passam a terminar. Os bugs 12, 13 e 14, que tinham terminado com o banco já preenchido, foram preparados de novo |
| 3 | Bugs 9 e 11: 98 testes (16%) quebram nas duas versões com `TypeError: __init__() missing ... 'model'` | O BugsInPy instala `pydantic 0.32.2` e `starlette 0.12.8`, mas naqueles commits o projeto exige `pydantic>=0.30,<=0.30.0` e `starlette<=0.12.7` | `requirements_pin` por bug, com as versões que o projeto declara. A troca fica registrada em `requirements_fixados` | Exclusão de 16% para 0%. **Não muda o resultado**: os dois bugs são não ranqueados (C2) com qualquer das versões |
| 4 | `run-bug.py --sensitivity` para com `No such file: p6-coverage.json` | Sem testes excluídos, o `prepare-bug.py` não grava esse arquivo. Isso não tinha acontecido nos outros projetos | Sem o arquivo, a sensibilidade é igual ao resultado principal | Todos os bugs com 0% de exclusão |
| 5 | Consolidação sem o fastapi | A lista de projetos era fixa no código (`luigi tornado scrapy`) | Sem `--projects`, a consolidação usa todos os projetos do `projects.json` | — |

**Ponto para a metodologia:** de novo, os requisitos do BugsInPy não bastam como ambiente. Aqui o problema foi uma versão fora do intervalo que o próprio projeto declara, além de estado que os testes deixam entre uma execução e outra.

## 4. Como reproduzir

Pré-requisitos: Docker aberto, volume `sfl-py-work`, clone em `experiments/sfl/repos/fastapi` (`https://github.com/fastapi/fastapi.git`; o BugsInPy registra o endereço antigo, `tiangolo/fastapi`, que redireciona). Comandos no Git Bash.

**Inventário e triagem** (etapas 1 e 2), na pasta `inventory`:

```bash
python build-bug-inventory-python.py --project fastapi --repo ../repos/fastapi
```

```bash
python collect-file-history.py --project fastapi --repo ../repos/fastapi
```

```bash
python triage-eligibility.py --project fastapi
```

**Preparação e coleta** (etapas 4 e 5), 3 bugs em paralelo:

```bash
printf '%s\n' 1 2 3 4 5 6 8 9 11 12 13 14 16 | xargs -P 3 -I{} bash -c 'MSYS_NO_PATHCONV=1 docker run --rm -v sfl-py-work:/work -v "C:/Users/rodmo/Documents/TCC/experiments/sfl:/lab" python:3.8 python /lab/tool/prepare-bug.py --project fastapi --bug {} > "/c/Users/rodmo/Documents/TCC/experiments/sfl/logs/fastapi-{}.txt" 2>&1; echo "fastapi-{}: exit $?"'
```

Esperado: `exit 0` em todos.

**Ranking e janelas** (etapa 6):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && for b in 1 2 3 4 5 6 8 9 11 12 13 14 16; do d=../bugs/fastapi-$b; python run-bug.py --project fastapi --bug $b --coverage $d/pb-coverage.json --outcomes $d/pb-outcomes.json --repo ../repos/fastapi --sensitivity $d/p6-coverage.json > /dev/null 2>&1; echo "fastapi-$b: exit $?"; done
```

Esperado: `exit 0` nos bugs 1, 3, 4, 6, 12 e 16 e `exit 2` (C2) nos bugs 2, 5, 8, 9, 11, 13 e 14.

**Consolidação** (etapa 7):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && python consolidate-results.py
```

## 5. Os 16 bugs

Idade: dias entre a última modificação real do arquivo do gabarito e o commit com bug. F: testes que falham na coleta. Caminhos sem o prefixo `fastapi/`.

| Bug | Commit com bug | Arquivo do gabarito | Idade (dias) | F | Coletados | Excluídos | Situação |
|---|---|---|---|---|---|---|---|
| 1 | 2020-04-05 | `encoders.py`; `openapi/utils.py`; `routing.py` | 48,7 | 1 | 784 | 0% | Analisado |
| 2 | 2020-03-30 | `routing.py` | 3,1 | 1 | 776 | 0% | Não ranqueado (C2) |
| 3 | 2020-03-27 | `routing.py` | 25,7 | 8 | 775 | 0% | Analisado |
| 4 | 2020-02-28 | `openapi/utils.py` | 79,0 | 1 | 747 | 0% | Analisado |
| 5 | 2020-01-18 | `utils.py` | 38,0 | 1 | 739 | 0% | Não ranqueado (C2) |
| 6 | 2020-01-17 | `dependencies/utils.py` | 50,7 | 3 | 737 | 0% | Analisado |
| 7 | 2019-11-27 | `exception_handlers.py` | 182,4 | | | | Fora da janela de 3 meses (cabe na de 6) |
| 8 | 2019-10-04 | `routing.py` | 0,0 | 1 | 665 | 0% | Não ranqueado (C2) |
| 9 | 2019-08-30 | `dependencies/utils.py` | 5,8 | 1 | 608 | 0% | Não ranqueado (C2) |
| 10 | 2019-08-25 | | | | | | Só linhas adicionadas (B2) |
| 11 | 2019-08-06 | `dependencies/utils.py` | 39,7 | 6 | 598 | 0% | Não ranqueado (C2) |
| 12 | 2019-05-30 | `security/http.py` | 38,9 | 1 | 510 | 0% | Analisado |
| 13 | 2019-04-05 | `routing.py` | 0,1 | 1 | 385 | 0,26% | Não ranqueado (C2) |
| 14 | 2019-03-25 | `openapi/models.py` | 85,1 | 1 | 322 | 0,31% | Não ranqueado (C2) |
| 15 | 2019-03-24 | | | | | | Só linhas adicionadas (B2) |
| 16 | 2019-02-08 | `encoders.py` | 0,0 | 1 | 286 | 0,35% | Analisado |

**Os 7 não ranqueados têm a mesma causa.** No fastapi, declarar uma rota (`@app.get`, `include_router`, `add_api_websocket_route`) ou um modelo do pydantic já executa código do framework (`add_api_route`, `get_body_field`, campos de `openapi/models.py`). Os arquivos de teste montam o app no nível do módulo, ou seja, na importação, antes de qualquer teste. A regra P7 descarta o código executado fora de testes, e o teste que falha nunca aparece executando a linha do defeito:

| Bug | Linha do gabarito | Quem a executa |
|---|---|---|
| 2 | `routing.py:501`, `route = APIWebSocketRoute(...)` | só a importação |
| 9 | `dependencies/utils.py:577`, dentro de `field = Field(...)` (linha 569) | só a importação |
| 13 | `routing.py:290`–`302`, `include_router` | só a importação |
| 14 | `openapi/models.py:102`, `123`, `223`: campos de modelo | só a importação |
| 5 | `utils.py:100` | a importação e 4 outros testes, que montam o app dentro da função de teste |
| 8 | `routing.py:352`, `route = self.route_class(...)` | a importação e 13 outros testes |
| 11 | `dependencies/utils.py:134` | a importação e 41 outros testes |

No fastapi-8, o ranking completo fica vazio: o teste que falha só lê atributos das rotas já montadas e não executa nenhum comando de produção.

- **Testes excluídos:** só `test_body/test_tutorial001.py::test_post_broken_body`, nos bugs 13, 14 e 16. Ele falha apenas durante a coleta com cobertura, e a regra de testes instáveis o tira.

## 6. Resultados

### Posição do bug por janela (Ochiai)

As posições são as mesmas em todas as janelas.

| Bug | Posição (otimista / média / pessimista) | Linhas: completa, 12, 9, 6 → 3 m | EXAM (média) |
|---|---|---|---|
| 1 | 1 / 3 / 5 | 21 → 21 | 14,3% |
| 3 | 5 / 5,5 / 6 | 54 → 54 | 10,2% |
| 4 | 9 / 12 / 15 | 175 → 157 | 6,9% |
| 6 | 8 / 8 / 8 | 86 → 86 | 9,3% |
| 12 | 1 / 1 / 1 | 48 → 45 | 2,1% |
| 16 | 1 / 1 / 1 | 2 → 2 | 50,0% |

Na soma dos 6 bugs, as janelas de 12, 9 e 6 meses mantêm 100% das linhas e a de 3 meses, 94,6%. A posição mediana é 4,25. Ficam no Top-1 2 bugs, no Top-5 3 e no Top-10 5. O EXAM tem mediana de 9,74% e média de 15,45%; o fastapi-16 pesa na média, com um ranking de 2 linhas.

### Fórmulas

As fórmulas só diferem no fastapi-3, que tem F = 8: Ochiai 5,5, **Tarantula 2** e Jaccard 4,5. É o segundo bug, depois do tornado-4, em que o Tarantula é melhor que o Ochiai.

### Sensibilidade à exclusão (P6, opção C)

Igual ao resultado principal nos 6 bugs: quase não há testes excluídos.

## 7. Leitura

| | luigi (23) | tornado (8) | scrapy (17) | fastapi (6) |
|---|---|---|---|---|
| Sobem em 3 meses (Ochiai, média) | 6 (26%) | 4 (50%) | 5 (29%) | 0 |
| Linhas mantidas em 3 meses | 93,6% | 84,6% | 59,2% | 94,6% |
| Não ranqueados (C2) / elegíveis | 1 / 24 | 1 / 10 | 2 / 21 | 7 / 13 |

**Por que a janela não muda nada no fastapi:** o projeto começou em dezembro de 2018, e no período dos bugs (2019–2020) quase todo arquivo executado pelos testes era modificado a cada poucos meses. Não há código antigo para a janela remover. É o caso oposto ao do scrapy.

**Por que tantos não ranqueados:** num framework declarativo, boa parte do código roda na definição (rotas, dependências, modelos), e os testes definem o app fora das funções de teste. A medição por caso de teste não vê esse código.

**Ponto para o orientador:** a regra P7 tira do experimento os defeitos em código executado na definição. Daria para atribuir o código executado na importação de um módulo de teste aos testes desse módulo, mas isso exige coletar a cobertura arquivo por arquivo, ou seja, mudar a P7 e o pipeline. Por ora, isso está registrado como limitação.

Ainda são 6 bugs de um projeto: isso é observação, não conclusão.

## 8. Limitações específicas

- **Código executado na importação fora do espectro (P7):** 7 dos 13 bugs elegíveis ficam não ranqueados por isso.
- **Versões trocadas nos bugs 9 e 11:** desvio deliberado da P3, com o intervalo que o próprio projeto declara. Não muda o resultado desses bugs (C2).
- **Instalação sem build (`.pth`):** o pacote não tem metadados instalados. O fastapi daquela época não lê os próprios metadados, e o script confere de onde o pacote é importado.
- **Exemplos de `docs/src/app_testing/` fora da coleta** nos bugs 4 a 15 (2 arquivos).
- **Projeto jovem:** a falta de efeito da janela vem da idade do projeto, não da técnica. Isso limita o que o fastapi diz sobre a H2.
- **Idade baixa do gabarito:** bugs 8 e 16 com 0,0 dia e 13 com 0,1. Dos analisados, só o 16. É o mesmo ponto dos outros projetos.

## 9. Arquivos

| O quê | Onde (em `experiments/sfl/`) |
|---|---|
| Configuração | `tool/projects.json` |
| Inventário, histórico e triagem | `inventory/fastapi-inventory.csv`, `fastapi-file-history.csv`, `fastapi-triage.csv` |
| Coleta e preparação por bug | `bugs/fastapi-<n>/` (`prepare.log`, `prepare-summary.json`, `exclude-args.txt`, `pb-coverage.json`, `pb-outcomes.json`; `p6-coverage.json` só nos bugs com testes excluídos) |
| Log do lote | `logs/fastapi-<n>.txt` |
| Resultado por bug | `results/fastapi-<n>-results.csv`, `-ranking.csv`, `-results-sensibilidade.csv`, `-status.json` |
| Tabelas consolidadas | `results/python-bugs.csv`, `python-results.csv`, `python-results-sensibilidade.csv` |
