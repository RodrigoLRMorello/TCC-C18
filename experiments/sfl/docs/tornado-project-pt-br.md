# Projeto tornado: SFL com janelas temporais (Python)

Documento do projeto, escrito em 2026-11-06 a partir da execução oficial do mesmo dia. Registra como o projeto foi configurado, o que deu errado, como reproduzir e o que resultou. As regras citadas (A, B, C, P) estão em `sfl-experiment-rules-pt-br.md` e `sfl-experiment-rules-python-pt-br.md`.

## 1. Resumo

| | |
|---|---|
| Bugs no BugsInPy | 16 |
| Com gabarito (candidatos) | 12 |
| Elegíveis (gabarito na janela de 3 meses) | 10 |
| **Analisados** | **8** (bugs 1, 2, 4, 5, 7, 11, 12 e 15) |
| Fora depois da triagem | tornado-3 (o defeito some sob cobertura) e tornado-6 (não ranqueado, C2) |
| Testes coletados por bug | 1.109 a 1.517 |
| Testes excluídos por bug | 0,26% a 3,17% |
| Tempo de preparação por bug | 1 a 2 minutos |

**Na janela de 3 meses (Ochiai, posição média), 4 dos 8 bugs sobem e o ranking mantém 84,6% das linhas.** O maior ganho é o do tornado-11, de 146,5 para 95,5. Nenhum bug piora, porque a janela só remove concorrentes.

## 2. Configuração

| Item | Valor | Por quê |
|---|---|---|
| Python | 3.7.17 (imagem `python:3.7`) | `python_version="3.7.0"` no BugsInPy (P5) |
| Pacote medido | `tornado` | P10 |
| Pasta de testes | `tornado/test` | **Fica dentro do pacote medido**, ao contrário do luigi |
| Executor no BugsInPy | `python -m unittest`, um teste por bug | Nós rodamos a suíte inteira com pytest (P2) |
| Dependências | Nenhuma além dos instrumentos | O `requirements.txt` tem só `tornado==6.0.4`, segunda cópia do projeto (removida, P3), ou está vazio. O pytest fica no padrão do script (5.4.3) |
| `SFL_PYTEST_OPTS` | `-o python_classes=__unittest_only__ -o python_functions=__unittest_only__ --log-level=INFO` | Faz o pytest rodar o que o executor do projeto roda (seção 3) |
| `OPENSSL_CONF` | `/lab/tool/openssl-seclevel1.cnf` | Aceita os certificados de teste de 1.024 bits (seção 3) |
| `excluded_bugs` | tornado-3 | Seção 3 |

Tudo isso está no `tool/projects.json`.

**Validação do executor (P2), no tornado-1.** Comparei a lista de testes do pytest com a do executor oficial, `tornado.test.runtests`: os 1.134 casos do pytest são todos do executor oficial, que só tem 13 doctests a mais (de `tornado.httputil` e `tornado.util`).

## 3. Problemas encontrados

Nenhum dos três primeiros gerava erro óbvio: os testes falhavam nas duas versões, então a regra P6 os classificava como quebrados pelo ambiente, e a suíte só ficava menor. Eles apareceram ao olhar a mensagem de erro de cada teste excluído.

| # | Sintoma | Causa | Solução | Efeito |
|---|---|---|---|---|
| 1 | 57 falhas `object has no attribute 'io_loop'` | O pytest coleta classes auxiliares `Test*Mixin`, que não são `TestCase` | `python_classes` e `python_functions` com um nome que não existe: só `TestCase` é coletado, como no `unittest` | tornado-1: de 1.191 para 1.134 testes coletados |
| 2 | 41 falhas `did not get expected log message` | O pytest deixa o log em WARNING, e esses testes esperam mensagens INFO. O `runtests.py` do projeto configura esse nível | `--log-level=INFO` | Junto com o item 1, a exclusão do tornado-1 cai de 8,65% (103 testes) para 0,26% (3) |
| 3 | Cerca de 120 falhas `EE_KEY_TOO_SMALL` nos bugs 5 a 15 | Certificados de teste de 1.024 bits, recusados pelo OpenSSL 3.0.9 da imagem | Nível de segurança 1 do OpenSSL, só no tornado | tornado-5: exclusão de 8,5% para 0,33% |
| 4 | `coverage json` para com `Couldn't parse asyncio_test.py` (bugs 7, 11, 12 e 15) | O arquivo de teste usa `asyncio.async`, que não compila em Python 3.7 | Pastas de teste fora da medição (`omit`). O arquivo entra na exclusão (`--ignore`) | Os 4 bugs passam a terminar |
| 5 | Testes entrariam no ranking | `--cov=tornado` mede `tornado/test/`. A linha de um teste executado só pelo teste que falha teria nota máxima | A montagem do espectro ignora pastas de teste (P10) | Resultados do luigi idênticos byte a byte |
| 6 | tornado-3: `no benchmark test failed in the collection` | O teste roda em subprocesso. Conferido: **falha sem cobertura e passa com cobertura** | Bug excluído, com o motivo registrado (`excluido (execucao)`). Continua elegível na H1 | Sai da H2 |

**Ponto para a metodologia:** só validar que o teste do benchmark falha e passa não basta. O executor também precisa rodar os mesmos testes, e os testes excluídos precisam ser olhados pela causa. Sem isso, o tornado teria perdido 41 testes válidos em silêncio, e cerca de 120 nos bugs antigos.

## 4. Como reproduzir

Pré-requisitos: Docker aberto, volume `sfl-py-work`, clone em `experiments/sfl/repos/tornado`, inventário e triagem prontos. Comandos no Git Bash.

**Inventário e triagem** (etapas 1 e 2), na pasta `inventory`:

```bash
python build-bug-inventory-python.py --project tornado --repo ../repos/tornado
```

```bash
python collect-file-history.py --project tornado --repo ../repos/tornado
```

```bash
python triage-eligibility.py --project tornado
```

**Preparação e coleta** (etapas 4 e 5). O tornado-3 fica fora do laço:

```bash
for b in 1 2 4 5 6 7 11 12 15; do MSYS_NO_PATHCONV=1 docker run --rm -v sfl-py-work:/work -v "C:/Users/rodmo/Documents/TCC/experiments/sfl:/lab" python:3.7 python /lab/tool/prepare-bug.py --project tornado --bug $b > "/c/Users/rodmo/Documents/TCC/experiments/sfl/logs/tornado-$b.txt" 2>&1; echo "tornado-$b: exit $?"; done
```

Esperado: `exit 0` em todos.

**Ranking e janelas** (etapa 6):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && for b in 1 2 4 5 6 7 11 12 15; do d=../bugs/tornado-$b; python run-bug.py --project tornado --bug $b --coverage $d/pb-coverage.json --outcomes $d/pb-outcomes.json --repo ../repos/tornado --sensitivity $d/p6-coverage.json > /dev/null 2>&1; echo "tornado-$b: exit $?"; done
```

Esperado: `exit 0` em todos, menos o tornado-6, com `exit 2` (C2).

**Consolidação** (etapa 7):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && python consolidate-results.py
```

## 5. Os 16 bugs

Idade: dias entre a última modificação real do arquivo do gabarito e o commit com bug. F: testes que falham na coleta. Os testes extras que revelam o bug são os que também falham de forma constante na versão com bug, além dos do benchmark.

| Bug | Commit com bug | Arquivo do gabarito | Idade (dias) | F | Coletados | Excluídos | Situação |
|---|---|---|---|---|---|---|---|
| 1 | 2019-03-03 | `websocket.py` | 1,8 | 1 | 1.134 | 0,26% | Analisado |
| 2 | 2019-01-01 | `http1connection.py` | 3,6 | 2 (1 extra) | 1.128 | 0,27% | Analisado |
| 3 | 2018-11-21 | `httpclient.py` | 18,8 | | | | Excluído na execução |
| 4 | 2018-11-02 | `web.py` | 12,6 | 2 | 1.109 | 0,27% | Analisado |
| 5 | 2018-03-31 | `ioloop.py` | 0,0 | 1 | 1.517 | 0,33% | Analisado |
| 6 | 2018-03-23 | `ioloop.py` | 12,2 | 2 | 1.513 | 0,33% | Não ranqueado (C2) |
| 7 | 2017-10-22 | `ioloop.py` | 0,8 | 1 | 1.410 | 0,35% | Analisado |
| 8 | 2017-09-04 | | | | | | Só linhas adicionadas (B2) |
| 9 | 2017-04-16 | | | | | | Só linhas adicionadas (B2) |
| 10 | 2017-04-15 | | | | | | Só linhas adicionadas (B2) |
| 11 | 2016-07-15 | `http1connection.py` | 13,9 | 1 | 1.331 | 2,78% | Analisado |
| 12 | 2015-09-28 | `auth.py` | 85,5 | 1 | 1.278 | 2,90% | Analisado |
| 13 | 2016-02-14 | `http1connection.py` | 99,8 | | | | Fora da janela de 3 meses (cabe na de 6) |
| 14 | 2015-07-30 | `ioloop.py` | 102,4 | | | | Fora da janela de 3 meses (cabe na de 6) |
| 15 | 2015-05-27 | `web.py` | 17,0 | 3 (2 extras) | 1.231 | 3,17% | Analisado |
| 16 | 2015-04-18 | | | | | | Só linhas adicionadas (B2) |

- **tornado-6 (C2):** o gabarito é um `import` e um atributo de classe, executados só na importação, fora de qualquer teste. É o mesmo caso do luigi-22.
- **Testes excluídos:**
  - nos bugs 1 a 7, de 2 a 4 falhas de SSL que continuam com o nível de segurança 1 (`unexpected eof`), o `test_source_port_fail`, instável, e, no tornado-7, o arquivo `asyncio_test.py`;
  - nos bugs 11, 12 e 15, de 37 a 39 testes: 18 com `'TestCaseFunction' object has no attribute 'failures'`, 5 com `concurrent.futures has no attribute thread`, cerca de 10 de SSL e alguns isolados, além do `asyncio_test.py`.
- **Testes excluídos que executam o gabarito:** 1 no tornado-2, 2 no tornado-11, nenhum nos demais.

## 6. Resultados

### Posição do bug por janela (Ochiai, posição média)

| Bug | Completa | 12 m | 9 m | 6 m | 3 m | Linhas, completa → 3 m | EXAM, completa → 3 m |
|---|---|---|---|---|---|---|---|
| 1 | 1 | 1 | 1 | 1 | 1 | 1.642 → 1.428 | 0,06% → 0,06% |
| 2 | 364,5 | 364,5 | 364,5 | 364,5 | 364,5 | 1.571 → 1.569 | 23,2% → 23,2% |
| 4 | 8 | 8 | 8 | 8 | 8 | 1.634 → 1.634 | 0,49% → 0,49% |
| 5 | 4,5 | 4,5 | 4,5 | 4,5 | 4,5 | 8 → 8 | 56,3% → 56,3% |
| 7 | 10,5 | 10,5 | 10,5 | 10,5 | **7,5** | 299 → 175 | 3,5% → 2,5% |
| 11 | 146,5 | 146,5 | **140,5** | 140,5 | **95,5** | 1.347 → 864 | 10,9% → 7,1% |
| 12 | 15,5 | **12,5** | 12,5 | 12,5 | 12,5 | 1.873 → 1.464 | 0,83% → 0,67% |
| 15 | 12 | 12 | 12 | 12 | **11** | 1.838 → 1.499 | 0,65% → 0,60% |

### Efeito por janela (soma dos 8 bugs)

| Janela | Linhas mantidas | Bugs que sobem (média e pessimista) | Bugs que sobem (otimista) |
|---|---|---|---|
| 12 meses | 97,9% | 1 | 0 |
| 9 meses | 97,5% | 2 | 1 |
| 6 meses | 93,9% | 2 | 1 |
| 3 meses | 84,6% | 4 | 3 |

Os bugs que sobem são os mesmos nas três fórmulas. Na janela de 3 meses, a fração de linhas mantidas por bug vai de 58,5% (tornado-7) a 100% (mediana de 84,3%).

### Execução completa × 3 meses (Ochiai, posição média)

| | Completa | 3 meses |
|---|---|---|
| Posição mediana | 11,25 | 9,5 |
| Top-1 | 1 | 1 |
| Top-5 | 2 | 2 |
| Top-10 | 3 | 4 |
| Top-20 e Top-30 | 6 | 6 |

EXAM da execução completa: mediana de 2,17% e média de 11,98%.

### Fórmulas

As fórmulas só diferem nos bugs com F ≥ 2. Tarantula e Jaccard dão a mesma posição nos 8 bugs.

| Bug | Ochiai | Tarantula e Jaccard |
|---|---|---|
| 2 | 364,5 | 366,5 |
| 4 | 8 | **2** |
| 15 | 12 → 11 | 15 → 14 |

No tornado-4, Tarantula e Jaccard são melhores que o Ochiai. No luigi, o Ochiai não perdeu em nenhum bug.

### Sensibilidade à exclusão (P6, opção C)

Só o **tornado-12** muda, com os testes excluídos contados como aprovados (Ochiai):

| Janela | Principal (otimista / média / pessimista) | Sensibilidade |
|---|---|---|
| Completa | 1 / 15,5 / 30 | 1 / **9** / 17 |
| 3 meses | 1 / 12,5 / 24 | 1 / **9** / 17 |

São 6,5 posições na média e 13 na pessimista, mais que o máximo do luigi (4). **Na sensibilidade, o ganho da janela nesse bug desaparece** (9 → 9): os 37 testes excluídos desfazem empates dos concorrentes, e a janela deixa de ter o que remover à frente do bug. Nenhum desses testes executa o gabarito.

## 7. Leitura

O efeito é maior que no luigi:

| | luigi (23 bugs) | tornado (8 bugs) |
|---|---|---|
| Sobem em 3 meses (Ochiai, média) | 6 (26%) | 4 (50%) |
| Linhas mantidas em 3 meses | 93,6% | 84,6% |
| Maior ganho de posição (Ochiai) | 2 | 51 |

**O que explica o ganho:** o tornado tem arquivos grandes que passam meses sem mudança e competem com o defeito.

| Bug | O que sai na janela de 3 meses |
|---|---|
| tornado-7 | `stack_context.py` (48 comandos), `testing.py` (30), `concurrent.py` (28) |
| tornado-11 | `iostream.py` (274), `stack_context.py` (59), `concurrent.py` (42), `httpserver.py` (41) |
| tornado-12 | `http1connection.py` (212), `stack_context.py` (73), `tcpclient.py` (55) |

**O que limita o ganho:**
- nos bugs mais recentes (1, 2 e 4), quase todo o código executado foi modificado nos últimos 3 meses, e a janela quase não remove nada;
- num ranking pequeno (tornado-5, 8 comandos, todos empatados), não há o que remover.

Ainda são 8 bugs de um projeto: isso é observação, não conclusão.

## 8. Limitações específicas

- **Doctests fora da coleta:** 13 no tornado-1 (P2).
- **Ambiente mais novo que o código:** Python 3.7.17 e OpenSSL 3 rodando código de 2015 a 2019. O nível de segurança 1 é um desvio deliberado, e os bugs de 2015–2016 ainda perdem cerca de 3% da suíte.
- **Defeito que some sob cobertura:** tornado-3.
- **Variação entre execuções:** o tornado-7 teve 301 comandos numa execução de teste e 299 na oficial, provavelmente pelo tempo dos testes assíncronos. A posição do bug não mudou. A coleta oficial é a do dia 2026-11-06.
- **`tornado/testing.py` fica no ranking:** é um módulo público de apoio a testes, fora de pasta de teste, então conta como produção (P10). Tem 60 comandos no ranking do tornado-1.
- **Idade baixa do gabarito:** o tornado-5 tem idade 0,0 e o tornado-7, 0,8 dia. É o mesmo ponto do luigi: a escolha do commit com bug pelo BugsInPy pode favorecer a H1.

## 9. Arquivos

| O quê | Onde (em `experiments/sfl/`) |
|---|---|
| Configuração | `tool/projects.json`, `tool/openssl-seclevel1.cnf` |
| Inventário, histórico e triagem | `inventory/tornado-inventory.csv`, `tornado-file-history.csv`, `tornado-triage.csv` |
| Coleta e preparação por bug | `bugs/tornado-<n>/` (`prepare.log`, `prepare-summary.json`, `exclude-args.txt`, `pb-coverage.json`, `pb-outcomes.json`, `p6-coverage.json`) |
| Log do lote | `logs/tornado-<n>.txt` |
| Resultado por bug | `results/tornado-<n>-results.csv`, `-ranking.csv`, `-results-sensibilidade.csv`, `-status.json` |
| Tabelas consolidadas | `results/python-bugs.csv`, `python-results.csv`, `python-results-sensibilidade.csv` |
