# Projeto sanic: SFL com janelas temporais (Python)

Documento do projeto, escrito em 2026-11-07 a partir da execução oficial do mesmo dia. Registra como o projeto foi configurado, o que deu errado, como reproduzir e o que resultou. As regras citadas (A, B, C, P) estão em `sfl-experiment-rules-pt-br.md` e `sfl-experiment-rules-python-pt-br.md`.

## 1. Resumo

| | |
|---|---|
| Bugs no BugsInPy | 5 |
| Com gabarito (candidatos) | 4 |
| Elegíveis (gabarito na janela de 3 meses) | 4 |
| **Analisados** | **2** (bugs 1 e 4) |
| Fora depois da triagem | sanic-3 e sanic-5 (não ranqueados, C2) |
| Testes coletados por bug | 380 a 643 |
| Testes excluídos por bug | 0% a 0,53% |
| Tempo de preparação por bug | 3 a 5 minutos |

**Nenhum dos 2 bugs analisados muda de posição: os dois já estão no topo do ranking completo** (posição média 3,5 e 1). A janela de 3 meses tira 18 linhas do sanic-1 e 93 do sanic-4, todas abaixo do bug.

O sanic foi o projeto que mais exigiu ajustes de ambiente para 4 bugs. Três deles foram decisões do Rodrigo: a origem de um pacote, a versão do Python de um bug e a instalação exata da lista do BugsInPy (seção 3).

## 2. Configuração

| Item | Valor | Por quê |
|---|---|---|
| Python | 3.8.20 (imagem `python:3.8`); **3.7.17 (`python:3.7`) no sanic-5** | `python_version="3.8.3"` no BugsInPy (P5), menos no sanic-5 (seção 3) |
| Pacote medido | `sanic` | P10 |
| Pasta de testes | `tests` | Fora do pacote medido |
| Executor no BugsInPy | `pytest`, um teste por bug | Nós rodamos a suíte inteira (P2) |
| Executor real do projeto | `tox.ini`: `pytest tests` | Nenhuma opção extra |
| Dependências | `requirements.txt` do BugsInPy, instalado com `--no-deps` (`pip_no_deps`) | Removidos (P3): `-e git+...sanic` (segunda cópia do projeto) e `pywin32` (só Windows) |
| `requirements_pin` | bugs 4 e 5: `requests-async` 0.5.0 a partir da tag oficial no GitHub | Seção 3. Decisão de 2026-11-07 |
| `python_override` | bug 5: Python 3.7 | Seção 3. Decisão de 2026-11-07 |
| `requirements_add_bug` | bug 5: `importlib-metadata==1.6.1`, `zipp==3.1.0` | Pacotes de compatibilidade que o 3.7 precisa e a lista gerada no 3.8 não tem |

Tudo isso está no `tool/projects.json`.

## 3. Problemas encontrados

| # | Sintoma | Causa | Solução | Efeito |
|---|---|---|---|---|
| 1 | `pywin32==227` não instala | Pacote só para Windows | Removido (P3), como no luigi e no scrapy | Todos os bugs |
| 2 | sanic-1: `ResolutionImpossible` em torno de `h11==0.9.0` | A lista do BugsInPy é um `pip freeze` gerado quando o pip ainda aceitava conflitos de versão. O pip atual recusa a combinação | `pip_no_deps`: a lista é instalada exatamente como está, sem o pip resolver dependências de novo | Os 4 bugs. Efeito colateral: os 3 testes do gunicorn que caíam na exclusão do sanic-3 no primeiro ensaio passaram a rodar |
| 3 | sanic-4 e sanic-5: `requests-async==0.5.0` não existe | A versão foi retirada do PyPI, que só tem até a 0.2.4. O `sanic/testing.py` do bug 4 importa o pacote, e sem ele nenhum teste roda | **Mesma versão, outra origem:** `requests-async @ git+https://github.com/encode/requests-async@0.5.0`, o repositório arquivado dos autores (opção A do Rodrigo) | sanic-4: 639 testes, 0% de exclusão |
| 4 | sanic-5: 283 dos 380 testes falham nas duas versões com `ServerDisconnectedError` | O bug é de novembro de 2018, e o `tox.ini` e o CI testavam Python 3.5 a 3.7. O BugsInPy registra 3.8.3, que só saiu em outubro de 2019, e o servidor de teste do sanic daquela época cai no 3.8. Testado sem efeito: `aiohttp 3.2.1` (limite do `tox.ini`) e `httptools 0.0.13`. No 3.7, com os mesmos pacotes, os testes passam | `python_override` para 3.7, mais `importlib-metadata` e `zipp` (opção A do Rodrigo) | Exclusão de 74% para 0,53%. Cada execução da suíte passou de 15 minutos para 40 segundos |

**Ponto para a metodologia:** até a versão do Python do BugsInPy pode estar errada. O sanic-5 só foi recuperado porque a exclusão de 74% chamou atenção. O mesmo descompasso existe nos bugs de 2015–2016 do luigi e do scrapy, que também rodam em 3.8, e explica parte da exclusão deles (no scrapy, `cgi.parse_qs` e `StopIteration` em geradores). Lá, porém, a suíte rodou com até 20,7% de exclusão, e a regra P5 foi mantida.

## 4. Como reproduzir

Pré-requisitos: Docker aberto, volume `sfl-py-work`, clone em `experiments/sfl/repos/sanic` (`https://github.com/sanic-org/sanic.git`; o BugsInPy registra o endereço antigo, `huge-success/sanic`). Comandos no Git Bash.

**Inventário e triagem** (etapas 1 e 2), na pasta `inventory`:

```bash
python build-bug-inventory-python.py --project sanic --repo ../repos/sanic
```

```bash
python collect-file-history.py --project sanic --repo ../repos/sanic
```

```bash
python triage-eligibility.py --project sanic
```

**Preparação e coleta** (etapas 4 e 5). Os bugs 1, 3 e 4 rodam na imagem `python:3.8`:

```bash
printf '%s\n' 1 3 4 | xargs -P 3 -I{} bash -c 'MSYS_NO_PATHCONV=1 docker run --rm -v sfl-py-work:/work -v "C:/Users/rodmo/Documents/TCC/experiments/sfl:/lab" python:3.8 python /lab/tool/prepare-bug.py --project sanic --bug {} > "/c/Users/rodmo/Documents/TCC/experiments/sfl/logs/sanic-{}.txt" 2>&1; echo "sanic-{}: exit $?"'
```

O sanic-5 roda na imagem `python:3.7`:

```bash
MSYS_NO_PATHCONV=1 docker run --rm -v sfl-py-work:/work -v "C:/Users/rodmo/Documents/TCC/experiments/sfl:/lab" python:3.7 python /lab/tool/prepare-bug.py --project sanic --bug 5 > "/c/Users/rodmo/Documents/TCC/experiments/sfl/logs/sanic-5.txt" 2>&1; echo "sanic-5: exit $?"
```

Esperado: `exit 0` em todos.

**Ranking e janelas** (etapa 6):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && for b in 1 3 4 5; do d=../bugs/sanic-$b; python run-bug.py --project sanic --bug $b --coverage $d/pb-coverage.json --outcomes $d/pb-outcomes.json --repo ../repos/sanic --sensitivity $d/p6-coverage.json > /dev/null 2>&1; echo "sanic-$b: exit $?"; done
```

Esperado: `exit 0` nos bugs 1 e 4 e `exit 2` (C2) nos bugs 3 e 5.

**Consolidação** (etapa 7):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && python consolidate-results.py
```

## 5. Os 5 bugs

Idade: dias entre a última modificação real do arquivo do gabarito e o commit com bug. F: testes que falham na coleta. Caminhos sem o prefixo `sanic/`.

| Bug | Commit com bug | Arquivo do gabarito | Idade (dias) | F | Coletados | Excluídos | Situação |
|---|---|---|---|---|---|---|---|
| 1 | 2020-05-12 | `app.py` | 33,8 | 1 | 638 | 0% | Analisado |
| 2 | 2020-01-20 | | | | | | Só linhas adicionadas (B2) |
| 3 | 2020-02-17 | `app.py` | 37,4 | 1 | 643 | 0% | Não ranqueado (C2) |
| 4 | 2019-10-23 | `request.py` | 26,8 | 1 | 639 | 0% | Analisado |
| 5 | 2018-11-05 | `log.py` | 21,9 | 1 | 380 | 0,53% | Não ranqueado (C2) |

- **sanic-3 (C2):** o gabarito é a linha 865 de `app.py` (`netloc = self.config.get("SERVER_NAME", "")`), que só roda quando `url_for` recebe `_external=True`. O teste que falha, `test_routes_with_host`, quebra antes, numa asserção sem `_external`. A correção também acrescenta código, e as linhas acrescentadas não entram no gabarito (B1). Não é artefato de ambiente.
- **sanic-5 (C2):** o gabarito é a linha 9 de `log.py`, dentro do dicionário `LOGGING_CONFIG_DEFAULTS`, que começa na linha 5. O dicionário é montado na importação do módulo, fora de qualquer teste (P7). O ranking completo fica vazio. É o mesmo tipo do luigi-22, do tornado-6, do scrapy-13 e dos 7 do fastapi.
- **Testes excluídos no sanic-5:** `test_response.py::test_response_header`, que falha nas duas versões, e `test_request_timeout.py::test_default_server_error_request_timeout`, que é instável (teste de tempo limite).

## 6. Resultados

### Posição do bug por janela

As três fórmulas dão a mesma posição, e a análise de sensibilidade é igual ao resultado principal.

| Bug | Posição (otimista / média / pessimista) | Linhas: completa, 12, 9, 6, 3 m | EXAM (média) |
|---|---|---|---|
| 1 | 2 / 3,5 / 5, em todas as janelas | 559, 559, 559, 558, 541 | 0,63% |
| 4 | 1 / 1 / 1, em todas as janelas | 508, 508, 481, 481, 415 | 0,20% |

| Bug | O que sai na janela de 3 meses |
|---|---|
| sanic-1 | `headers.py` (13 comandos), `handlers.py` (4), `helpers.py` (1) |
| sanic-4 | `router.py` (60), `handlers.py` (27), `exceptions.py` (6) |

## 7. Leitura

| | luigi (23) | tornado (8) | scrapy (17) | fastapi (6) | sanic (2) |
|---|---|---|---|---|---|
| Sobem em 3 meses (Ochiai, média) | 6 | 4 | 5 | 0 | 0 |
| Linhas mantidas em 3 meses | 93,6% | 84,6% | 59,2% | 94,6% | 89,6% |
| Não ranqueados (C2) / elegíveis | 1 / 24 | 1 / 10 | 2 / 21 | 7 / 13 | 2 / 4 |

Com 2 bugs, o sanic não permite leitura própria. Os dois ilustram o limite já visto no scrapy: quando o defeito já está no topo do ranking completo (EXAM abaixo de 1%), a janela remove linhas, mas não tem como melhorar a posição.

## 8. Limitações específicas

- **Python trocado no sanic-5** (desvio deliberado da P5): 3.7 no lugar do 3.8.3 do BugsInPy, com dois pacotes de compatibilidade. Não muda o resultado desse bug (C2).
- **Pacote de um repositório arquivado:** `requests-async` 0.5.0 vem do GitHub dos autores, não do PyPI. A reprodução depende de esse repositório continuar no ar.
- **Instalação sem resolver dependências (`--no-deps`):** reproduz a lista do BugsInPy exatamente, inclusive com os conflitos de versão que o pip antigo aceitava.
- **Poucos bugs:** 2 analisados. O sanic entra nas tabelas consolidadas, mas não sustenta conclusão própria.

## 9. Arquivos

| O quê | Onde (em `experiments/sfl/`) |
|---|---|
| Configuração | `tool/projects.json` |
| Inventário, histórico e triagem | `inventory/sanic-inventory.csv`, `sanic-file-history.csv`, `sanic-triage.csv` |
| Coleta e preparação por bug | `bugs/sanic-<n>/` (`prepare.log`, `prepare-summary.json`, `exclude-args.txt`, `pb-coverage.json`, `pb-outcomes.json`; `p6-coverage.json` só no sanic-5) |
| Log do lote | `logs/sanic-<n>.txt` |
| Resultado por bug | `results/sanic-<n>-results.csv`, `-ranking.csv`, `-results-sensibilidade.csv`, `-status.json` |
| Tabelas consolidadas | `results/python-bugs.csv`, `python-results.csv`, `python-results-sensibilidade.csv` |
