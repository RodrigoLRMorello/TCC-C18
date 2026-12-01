# Projeto scrapy: SFL com janelas temporais (Python)

Documento do projeto, escrito em 2026-11-07 a partir da execução oficial de 2026-11-06 e 2026-11-07. Registra como o projeto foi configurado, o que deu errado, como reproduzir e o que resultou. As regras citadas (A, B, C, P) estão em `sfl-experiment-rules-pt-br.md` e `sfl-experiment-rules-python-pt-br.md`.

## 1. Resumo

| | |
|---|---|
| Bugs no BugsInPy | 40 |
| Com gabarito (candidatos) | 34 |
| Elegíveis (gabarito na janela de 3 meses) | 21 |
| **Analisados** | **17** (bugs 15, 16, 17, 21, 24, 25, 26, 27, 29, 31, 32, 34, 35, 36, 37, 39 e 40) |
| Fora depois da triagem | scrapy-11 e scrapy-33 (excluídos na execução), scrapy-13 e scrapy-22 (não ranqueados, C2) |
| Testes coletados por bug | 285 a 2.032 |
| Testes excluídos por bug | 0,54% a 20,7% |
| Tempo de preparação por bug | cerca de 15 minutos (3 bugs em paralelo) |

**Na janela de 3 meses (Ochiai, posição média), 5 dos 17 bugs sobem e o ranking mantém 59,2% das linhas.** O maior ganho é o do scrapy-31, de 57 para 35. Nenhum bug piora, porque a janela só remove concorrentes.

## 2. Configuração

| Item | Valor | Por quê |
|---|---|---|
| Python | 3.8.20 (imagem `python:3.8`) | `python_version="3.8.3"` no BugsInPy (P5) |
| Pacote medido | `scrapy` | P10 |
| Pasta de testes | `tests` | Fora do pacote medido, como no luigi |
| Executor no BugsInPy | `python -m unittest`, um teste por bug | Nós rodamos a suíte inteira com pytest (P2) |
| Executor real do projeto | pytest (`tox.ini`), com o `pytest.ini` do próprio projeto | Por isso não há `SFL_PYTEST_OPTS` |
| Dependências | `requirements.txt` do BugsInPy (pytest 5.4.2) | Removidos (P3): `Scrapy==2.1.0` (segunda cópia do projeto) e `pywin32` (só Windows) |
| `requirements_add` | `pytest-twisted==1.12` | Dependência de teste do projeto que o BugsInPy não lista (seção 3) |
| `ignore_list` | `tests/py3-ignores.txt` | Lista do projeto de arquivos de teste que não rodam em Python 3. Fica valendo, menos o arquivo do teste do benchmark (seção 3) |
| `excluded_bugs` | scrapy-11 e scrapy-33 | Seção 3 |

Tudo isso está no `tool/projects.json`.

**Validação do executor (P2), nos bugs 37, 40 e 13.** O executor real já é o pytest, com o `pytest.ini` do projeto (`python_files=test_*.py __init__.py`, `--doctest-modules`, `twisted = 1`). Diferença em relação ao `tox.ini`: o tox roda `docs scrapy tests` e nós rodamos só `tests`, então os doctests ficam de fora (seção 8). Três bugs em paralelo deram as mesmas contagens que um sozinho.

## 3. Problemas encontrados

| # | Sintoma | Causa | Solução | Efeito |
|---|---|---|---|---|
| 1 | Bugs 27, 32 e 35: `exit 2` na preparação | O arquivo do teste do benchmark está no `tests/py3-ignores.txt` daquela versão, e o teste nunca roda | O script tira da lista só o arquivo do benchmark (`forced_test_files`). O resto da lista continua valendo | Os 3 bugs passam a terminar |
| 2 | Bugs 26 e 36: `exit 2` na preparação | O teste fica num `__init__.py` (`tests/test_settings/__init__.py`), e o pytest 5.4 não seleciona teste dentro de `__init__.py` pelo identificador | Seleção pela pasta, com `-k "Classe and teste"` (`selection()`) | Os 2 bugs passam a terminar |
| 3 | scrapy-24: `exit 2` na preparação | O pytest-json-report marca o teste como `error`, porque a finalização também falha, mas a execução do teste falhou | Um teste cuja execução falhou conta como falhando (`outcome_of`, no espectro e na consolidação) | scrapy-24 com F = 2 |
| 4 | scrapy-36: `ValueError: no option named '--reactor'` em todos os testes, nas duas versões | Na versão de 2020, o `conftest.py` lê a opção `--reactor`, que vem do plugin `pytest-twisted`. O `tests/requirements-py3.txt` do projeto pede o plugin em 16 dos 20 bugs (todos menos 31, 32, 34 e 35), mas o BugsInPy não o instala | `requirements_add: pytest-twisted==1.12`, a versão da época do bug. O venv é refeito quando a lista de requisitos muda | Ver a verificação abaixo |
| 5 | scrapy-33: coleta para (`exit 4`) | O arquivo de teste da correção importa `failure_to_exc_info`, que não existe na versão com bug. Dois dos três testes do benchmark não chegam a rodar | Bug excluído, com o motivo registrado (`excluido (execucao)`). Continua elegível na H1 | Sai da H2 |
| 6 | scrapy-11: o teste do benchmark falha com `FileNotFoundError` sem executar código do scrapy (0 linhas no ranking) | A correção adicionou um arquivo de dados (`tests/sample_data/compressed/unexpected-eof.gz`). O BugsInPy só copia o arquivo de teste para a versão com bug; conferido no `bugsinpy-checkout`. **Com o arquivo no lugar, o teste passa nas duas versões** | Bug excluído, com o motivo registrado | Sai da H2 |
| 7 | Cerca de 21 a 25 falhas `ee key too small` nos bugs de 2016 | Certificados de teste fracos, recusados pelo OpenSSL 3 | O `OPENSSL_CONF` que resolveu o tornado não funciona aqui: o pyOpenSSL continua recusando. Testes ficam na exclusão (P6) | Limitação (seção 8) |

**Verificação do pytest-twisted.** O plugin entrou para todos os bugs. Para saber se ele mudava os 14 bugs já preparados sem ele, preparei o scrapy-37 de novo com o plugin, numa cópia descartável:
- os mesmos 1.810 testes coletados e 0,66% de exclusão;
- o mesmo resultado nos 1.798 testes;
- os três arquivos de resultado idênticos byte a byte;
- na cobertura, só 2 de 9.056 linhas mudaram (`reactor.py:37` e `engine.py:116`), as duas executadas pelos testes de tempo limite do `test_closespider.py`.

Por isso os 14 bugs preparados sem o plugin ficaram como oficiais. Os bugs 24, 26, 27, 32, 35 e 36 rodaram com o plugin.

**Ponto para a metodologia:** os requisitos do BugsInPy não são o ambiente de teste do projeto. Faltavam o plugin `pytest-twisted` (seção 3) e as dependências opcionais do `tox.ini` (seção 8). O que o próprio projeto declara (`tox.ini`, `tests/requirements-py3.txt`, `tests/py3-ignores.txt`) precisa ser conferido junto.

## 4. Como reproduzir

Pré-requisitos: Docker aberto, volume `sfl-py-work`, clone em `experiments/sfl/repos/scrapy`, inventário e triagem prontos. Comandos no Git Bash.

**Inventário e triagem** (etapas 1 e 2), na pasta `inventory`:

```bash
python build-bug-inventory-python.py --project scrapy --repo ../repos/scrapy
```

```bash
python collect-file-history.py --project scrapy --repo ../repos/scrapy
```

```bash
python triage-eligibility.py --project scrapy
```

**Preparação e coleta** (etapas 4 e 5), 3 bugs em paralelo. Os bugs 11 e 33 ficam fora do lote:

```bash
printf '%s\n' 13 15 16 17 21 22 24 25 26 27 29 31 32 34 35 36 37 39 40 | xargs -P 3 -I{} bash -c 'MSYS_NO_PATHCONV=1 docker run --rm -v sfl-py-work:/work -v "C:/Users/rodmo/Documents/TCC/experiments/sfl:/lab" python:3.8 python /lab/tool/prepare-bug.py --project scrapy --bug {} > "/c/Users/rodmo/Documents/TCC/experiments/sfl/logs/scrapy-{}.txt" 2>&1; echo "scrapy-{}: exit $?"'
```

Esperado: `exit 0` em todos.

**Ranking e janelas** (etapa 6):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && for b in 13 15 16 17 21 22 24 25 26 27 29 31 32 34 35 36 37 39 40; do d=../bugs/scrapy-$b; python run-bug.py --project scrapy --bug $b --coverage $d/pb-coverage.json --outcomes $d/pb-outcomes.json --repo ../repos/scrapy --sensitivity $d/p6-coverage.json > /dev/null 2>&1; echo "scrapy-$b: exit $?"; done
```

Esperado: `exit 0` em todos, menos o scrapy-13 e o scrapy-22, com `exit 2` (C2).

**Consolidação** (etapa 7):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && python consolidate-results.py
```

## 5. Os 40 bugs

Idade: dias entre a última modificação real do arquivo do gabarito e o commit com bug. F: testes que falham na coleta. Os testes extras que revelam o bug são os que também falham de forma constante na versão com bug, além dos do benchmark. Caminhos sem o prefixo `scrapy/`.

| Bug | Commit com bug | Arquivo do gabarito | Idade (dias) | F | Coletados | Excluídos | Situação |
|---|---|---|---|---|---|---|---|
| 1 | 2020-03-04 | `spidermiddlewares/offsite.py` | 554,2 | | | | Fora da janela de 3 meses (só na completa) |
| 2 | 2019-10-31 | `utils/datatypes.py` | 106,1 | | | | Fora da janela de 3 meses (cabe na de 6) |
| 3 | 2019-10-29 | `downloadermiddlewares/redirect.py` | 125,6 | | | | Fora da janela de 3 meses (cabe na de 6) |
| 4 | 2018-08-07 | `contracts/__init__.py` | 1435,3 | | | | Fora da janela de 3 meses (só na completa) |
| 5 | 2018-02-16 | | | | | | Só linhas adicionadas (B2) |
| 6 | 2017-05-18 | | | | | | Só linhas adicionadas (B2) |
| 7 | 2017-02-14 | `http/request/form.py` | 384,3 | | | | Fora da janela de 3 meses (só na completa) |
| 8 | 2017-02-07 | | | | | | Só linhas adicionadas (B2) |
| 9 | 2016-12-07 | | | | | | Só linhas adicionadas (B2) |
| 10 | 2016-10-18 | `downloadermiddlewares/redirect.py` | 400,4 | | | | Fora da janela de 3 meses (só na completa) |
| 11 | 2016-08-16 | `utils/gz.py` | 36,2 | | | | Excluído na execução |
| 12 | 2016-07-29 | | | | | | Só linhas adicionadas (B2) |
| 13 | 2016-08-06 | `pipelines/images.py` | 10,6 | 2 | 1.388 | 7,28% | Não ranqueado (C2) |
| 14 | 2016-07-08 | `utils/gz.py` | 169,4 | | | | Fora da janela de 3 meses (cabe na de 6) |
| 15 | 2016-06-06 | `utils/url.py` | 40,8 | 1 | 1.351 | 6,14% | Analisado |
| 16 | 2016-04-20 | `utils/url.py` | 81,9 | 7 (1 extra) | 1.348 | 6,23% | Analisado |
| 17 | 2016-03-07 | `utils/response.py` | 39,6 | 1 | 1.296 | 9,1% | Analisado |
| 18 | 2016-02-11 | `responsetypes.py` | 195,0 | | | | Fora da janela de 3 meses (cabe na de 9) |
| 19 | 2016-02-05 | `http/cookies.py` | 186,1 | | | | Fora da janela de 3 meses (cabe na de 9) |
| 20 | 2016-02-05 | `spiders/sitemap.py` | 158,3 | | | | Fora da janela de 3 meses (cabe na de 6) |
| 21 | 2016-02-03 | `downloadermiddlewares/robotstxt.py` | 7,1 | 1 | 1.276 | 8,78% | Analisado |
| 22 | 2016-01-29 | `exporters.py` | 1,8 | 1 | 1.275 | 8,71% | Não ranqueado (C2) |
| 23 | 2016-01-21 | `downloadermiddlewares/httpproxy.py` | 204,6 | | | | Fora da janela de 3 meses (cabe na de 9) |
| 24 | 2016-01-18 | `core/downloader/handlers/http11.py` | 3,8 | 2 (1 extra) | 1.074 | 8,29% | Analisado |
| 25 | 2015-10-30 | `http/request/form.py` | 58,5 | 1 | 943 | 5,62% | Analisado |
| 26 | 2015-10-27 | `settings/__init__.py` | 0,0 | 1 | 938 | 5,65% | Analisado |
| 27 | 2015-08-16 | `downloadermiddlewares/redirect.py` | 13,1 | 1 | 721 | 16,5% | Analisado |
| 28 | 2015-08-11 | | | | | | Só linhas adicionadas (B2) |
| 29 | 2015-08-10 | `utils/request.py` | 9,7 | 1 | 666 | 13,66% | Analisado |
| 30 | 2015-08-07 | `cmdline.py`; `utils/testproc.py` | 108,2 | | | | Fora da janela de 3 meses (cabe na de 6) |
| 31 | 2015-08-03 | `http/cookies.py` | 0,0 | 1 | 597 | 15,08% | Analisado |
| 32 | 2015-05-27 | `crawler.py` | 0,1 | 1 | 301 | 20,27% | Analisado |
| 33 | 2015-05-15 | 8 arquivos | 15,4 | | | | Excluído na execução |
| 34 | 2015-05-09 | `item.py` | 17,0 | 4 (1 extra) | 285 | 20,7% | Analisado |
| 35 | 2015-04-21 | `crawler.py` | 0,0 | 1 | 295 | 20,68% | Analisado |
| 36 | 2020-05-11 | `utils/misc.py` | 83,1 | 1 | 2.032 | 0,54% | Analisado |
| 37 | 2019-10-22 | `http/request/__init__.py` | 75,2 | 4 (3 extras) | 1.810 | 0,66% | Analisado |
| 38 | 2018-03-14 | `http/request/form.py` | 302,1 | | | | Fora da janela de 3 meses (cabe na de 12) |
| 39 | 2017-02-15 | `spiders/__init__.py` | 0,0 | 1 | 1.411 | 6,31% | Analisado |
| 40 | 2016-01-27 | `exporters.py` | 1,4 | 1 | 1.245 | 8,84% | Analisado |

- **scrapy-13 (C2):** o gabarito é um atributo de classe (linha 45 de `pipelines/images.py`), executado só na importação, fora de qualquer teste. É o mesmo caso do luigi-22 e do tornado-6.
- **scrapy-22 (C2):** o gabarito é a linha 147 de `exporters.py`, um `else:` que a correção trocou por `elif`. O `else:` não é comando para o coverage.py, e a regra P8 o junta ao comando anterior (linha 146), que fica no bloco de cima e não é executado pelo teste que falha. O teste falha na linha 148, o bloco do `else:`. **Decisão (2026-11-07): manter a P8 como está.** A mesma situação aparece no luigi-30 e nos scrapy-26 e 40, sem efeito na posição, porque outra linha do gabarito fica à frente.
- **Testes excluídos.** As causas mudam com a idade do bug:

| Causa | Bugs | Testes por bug |
|---|---|---|
| `cgi.parse_qs`, removido no Python 3.8 | 2015–2016 (ex.: 21, 27, 31, 40) | 28 a 35 |
| `StopIteration` dentro de gerador (PEP 479, Python 3.7) | 2016 (ex.: 15, 21, 40) | 31 |
| `ee key too small` (pyOpenSSL) | 2016 (ex.: 15, 21, 40) | 21 a 25 |
| Testes de fila em disco sem o atributo `path` | 27 a 35 (2015) | 27 |
| `botocore` e `jmespath` ausentes | 15 a 29 e 36 a 40 | 1 a 11 (11 nos bugs 36 e 37) |

- **Testes excluídos que executam o gabarito:** 32 no scrapy-25, 13 no 39, 10 no 16, 9 no 15, 7 no 27, 2 no 36, 1 no 35 e nenhum nos demais.

## 6. Resultados

### Posição do bug por janela (Ochiai, posição média)

| Bug | Completa | 12 m | 9 m | 6 m | 3 m | Linhas, completa → 3 m | EXAM, completa → 3 m |
|---|---|---|---|---|---|---|---|
| 15 | 4 | 4 | 4 | 4 | 4 | 10 → 10 | 40,0% → 40,0% |
| 16 | 1 | 1 | 1 | 1 | 1 | 17 → 17 | 5,9% → 5,9% |
| 17 | 1 | 1 | 1 | 1 | 1 | 9 → 1 | 11,1% → 11,1% |
| 21 | 3 | 3 | 3 | 3 | 3 | 109 → 72 | 2,8% → 2,8% |
| 24 | 12 | 12 | 12 | 12 | 12 | 201 → 141 | 6,0% → 6,0% |
| 25 | 5 | 5 | 5 | 5 | 5 | 97 → 45 | 5,2% → 5,2% |
| 26 | 2,5 | 2,5 | 2,5 | 2,5 | 2,5 | 48 → 48 | 5,2% → 5,2% |
| 27 | 10,5 | 10,5 | 10,5 | 10,5 | **7,5** | 268 → 121 | 3,9% → 2,8% |
| 29 | 3 | 3 | 3 | 3 | 3 | 48 → 38 | 6,3% → 6,3% |
| 31 | 57 | **56** | 56 | 56 | **35** | 141 → 88 | 40,4% → 24,8% |
| 32 | 15,5 | **13** | 13 | 13 | 13 | 88 → 48 | 17,6% → 14,8% |
| 34 | 10,5 | 10,5 | 10,5 | 10,5 | 10,5 | 28 → 25 | 37,5% → 37,5% |
| 35 | 15 | 15 | 15 | **12** | 12 | 57 → 16 | 26,3% → 21,1% |
| 36 | 2 | 2 | 2 | 2 | 2 | 9 → 9 | 22,2% → 22,2% |
| 37 | 34 | **27** | 27 | **25** | 25 | 66 → 36 | 51,5% → 37,9% |
| 39 | 4 | 4 | 4 | 4 | 4 | 39 → 11 | 10,3% → 10,3% |
| 40 | 3 | 3 | 3 | 3 | 3 | 40 → 29 | 7,5% → 7,5% |

O EXAM usa sempre o tamanho do ranking completo (C6). Por isso o scrapy-17 continua com 11,1% mesmo com o ranking de 3 meses reduzido a 1 linha.

### Efeito por janela (soma dos 17 bugs)

| Janela | Linhas mantidas | Bugs que sobem (média e pessimista) | Bugs que sobem (otimista) |
|---|---|---|---|
| 12 meses | 89,2% | 3 | 2 |
| 9 meses | 84,2% | 3 | 2 |
| 6 meses | 74,7% | 4 | 3 |
| 3 meses | 59,2% | 5 | 3 |

Os bugs que sobem são os mesmos nas três fórmulas: 31, 32 e 37 desde a janela de 12 meses, o 35 a partir da de 6 e o 27 só na de 3. Na janela de 3 meses, a fração de linhas mantidas por bug vai de 11,1% (scrapy-17) a 100% (mediana de 66,1%).

### Execução completa × 3 meses (Ochiai, posição média)

| | Completa | 3 meses |
|---|---|---|
| Posição mediana | 4 | 4 |
| Top-1 | 2 | 2 |
| Top-5 | 10 | 10 |
| Top-10 | 10 | 11 |
| Top-20 | 15 | 15 |
| Top-30 | 15 | 16 |

EXAM da execução completa: mediana de 10,26% e média de 17,62%.

### Fórmulas

As fórmulas só diferem em 2 bugs, os dois com F ≥ 2:

| Bug | Ochiai | Tarantula | Jaccard |
|---|---|---|---|
| 34 | 10,5 | 11,5 | 10,5 |
| 37 | 34 → 25 | 39 → 25 | 39 → 25 |

O Ochiai não perde em nenhum bug, como no luigi. No scrapy-37 a janela de 3 meses iguala as três fórmulas.

### Sensibilidade à exclusão (P6, opção C)

Três bugs mudam com os testes excluídos contados como aprovados. A mudança é a mesma nas três fórmulas:

| Bug | Janela | Principal (otimista / média / pessimista) | Sensibilidade |
|---|---|---|---|
| 25 | todas | 1 / 5 / 9 | 4 / **8,5** / 13 |
| 27 | completa a 6 m | 5 / 10,5 / 16 | 5 / **5** / 5 |
| 27 | 3 m | 5 / 7,5 / 10 | 5 / **5** / 5 |
| 35 | completa a 9 m | 9 / 15 / 21 | 17 / **19** / 21 |
| 35 | 6 e 3 m | 8 / 12 / 16 | 13 / **14,5** / 16 |

- **scrapy-25:** piora 3,5 posições. É o bug com mais testes excluídos executando o gabarito (32).
- **scrapy-27:** melhora para 5 e **o ganho da janela desaparece** (5 → 5), como no tornado-12: os testes excluídos desfazem os empates à frente do bug.
- **scrapy-35:** piora, mas o ganho da janela continua (19 → 14,5).

## 7. Leitura

| | luigi (23 bugs) | tornado (8 bugs) | scrapy (17 bugs) |
|---|---|---|---|
| Sobem em 3 meses (Ochiai, média) | 6 (26%) | 4 (50%) | 5 (29%) |
| Linhas mantidas em 3 meses | 93,6% | 84,6% | 59,2% |
| Maior ganho de posição (Ochiai) | 2 | 51 | 22 |

**O scrapy é o projeto em que a janela mais remove linhas, mas a proporção de bugs que sobem é parecida com a do luigi.**

**O que explica o ganho:** módulos centrais que passam meses sem mudança e são executados por quase todo teste.

| Bug | O que sai na janela de 3 meses |
|---|---|
| scrapy-27 | `settings/__init__.py` (35 comandos), `middleware.py` (20), `http/headers.py` (12), `spiders/__init__.py` (12) |
| scrapy-31 | `downloadermiddlewares/cookies.py` (21), `http/headers.py` (17), `utils/datatypes.py` (9) |
| scrapy-32 | `settings/__init__.py` (35), `utils/ossignal.py` (5) |
| scrapy-35 | `settings/__init__.py` (34), `utils/misc.py` (7) |
| scrapy-37 | `http/headers.py` (10), `http/request/rpc.py` (7), `http/request/form.py` (4) |

**O que limita o ganho:**
- em 10 dos 17 bugs, o defeito já está entre as 5 primeiras posições do ranking completo. A janela remove muitas linhas, mas abaixo do bug: no scrapy-17, 8 das 9 linhas saem e o bug já era o primeiro; no scrapy-39, 28 de 39 saem com o bug em 4; no scrapy-25, 52 de 97 saem com o bug em 5;
- nos bugs 15, 16, 26 e 36, tudo o que é executado foi modificado nos últimos 3 meses, e a janela não remove nenhuma linha.

Ainda são 17 bugs de um projeto: isso é observação, não conclusão.

## 8. Limitações específicas

- **Suítes menores nos bugs de 2015:** o `tests/py3-ignores.txt` dos bugs 27 a 35 lista de 61 a 107 arquivos de teste, contra 38 a 44 nos bugs 24 a 26 e no máximo 16 nos demais. Por isso os bugs 27 a 35 têm de 285 a 721 testes. A lista é do projeto e foi mantida (P2), menos o arquivo do benchmark.
- **Exclusão alta:** até 20,7% (bugs 32, 34 e 35). Quase toda vem de código de 2015–2016 rodando em Python 3.8 (seção 5).
- **Dependências opcionais do `tox.ini` ausentes:** `botocore` e `jmespath` não estão nos requisitos do BugsInPy, e os testes que precisam delas ficam na exclusão (até 11 por bug). Diferente do `pytest-twisted`, nada quebra sem elas, então ficaram de fora.
- **`pytest-twisted` nos bugs de 2015:** os bugs 31 a 35 são de antes de o projeto pedir o plugin. Ele foi instalado em todos. A verificação no scrapy-37 mostrou resultados idênticos com e sem o plugin.
- **Doctests fora da coleta:** o `tox.ini` também roda `docs` e `scrapy`. Nós rodamos só `tests`.
- **`else:` no gabarito (P8):** scrapy-22 fica como não ranqueado por causa do mapeamento (seção 5).
- **Benchmark com defeito:** scrapy-11 (arquivo de dados ausente na versão com bug) e scrapy-33 (arquivo de teste que não importa na versão com bug). Os dois vêm do próprio BugsInPy, que copia só o arquivo de teste para a versão com bug.
- **Idade baixa do gabarito:** os bugs 26, 31, 35 e 39 têm idade 0,0 e o 32, 0,1 dia (5 dos 17 analisados). É o mesmo ponto do luigi e do tornado: a escolha do commit com bug pelo BugsInPy pode favorecer a H1.

## 9. Arquivos

| O quê | Onde (em `experiments/sfl/`) |
|---|---|
| Configuração | `tool/projects.json` |
| Inventário, histórico e triagem | `inventory/scrapy-inventory.csv`, `scrapy-file-history.csv`, `scrapy-triage.csv` |
| Coleta e preparação por bug | `bugs/scrapy-<n>/` (`prepare.log`, `prepare-summary.json`, `exclude-args.txt`, `pb-coverage.json`, `pb-outcomes.json`, `p6-coverage.json`, `suite-buggy.txt`, `suite-fixed.txt`) |
| Log do lote | `logs/scrapy-<n>.txt` |
| Resultado por bug | `results/scrapy-<n>-results.csv`, `-ranking.csv`, `-results-sensibilidade.csv`, `-status.json` |
| Tabelas consolidadas | `results/python-bugs.csv`, `python-results.csv`, `python-results-sensibilidade.csv` |
