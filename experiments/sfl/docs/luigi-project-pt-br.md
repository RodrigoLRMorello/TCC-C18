# Projeto luigi: SFL com janelas temporais (Python)

Documento do projeto, escrito em 2026-11-06 a partir das tabelas consolidadas (`results/python-*.csv`), mesmo formato de `tornado-project-pt-br.md`. Registra como o projeto foi configurado, o que deu errado, como reproduzir e o que resultou. O passo a passo manual do piloto está em `luigi-3-runbook-pt-br.md`. As regras citadas (A, B, C, P) estão em `sfl-experiment-rules-pt-br.md` e `sfl-experiment-rules-python-pt-br.md`.

## 1. Resumo

| | |
|---|---|
| Bugs no BugsInPy | 33 |
| Com gabarito (candidatos) | 31 |
| Elegíveis (gabarito na janela de 3 meses) | 24 |
| **Analisados** | **23** |
| Fora depois da triagem | luigi-22 (não ranqueado, C2) |
| Testes coletados por bug | 549 a 1.531 |
| Testes excluídos por bug | 2,19% a 18,76% |
| Tempo de preparação por bug | Cerca de 5 a 11 minutos |

**Na janela de 3 meses (Ochiai, posição média), 6 dos 23 bugs sobem e o ranking mantém 93,6% das linhas.** O efeito é pequeno: o maior ganho no Ochiai é de 2 posições. Nenhum bug piora, porque a janela só remove concorrentes.

## 2. Configuração

| Item | Valor | Por quê |
|---|---|---|
| Python | 3.8.20 (imagem `python:3.8`) | `python_version="3.8.3"` no BugsInPy, em todos os bugs (P5) |
| Pacote medido | `luigi` | P10 |
| Pasta de testes | `test` | Fica fora do pacote medido |
| Executor no BugsInPy | `pytest`, um teste por bug | O mesmo executor que usamos na suíte inteira (P2), sem as opções extras do tornado |
| Variável de ambiente | `LUIGI_CONFIG_PATH=test/testconfig/luigi.cfg` | Configuração de testes do próprio projeto |
| Dependências removidas (P3) | `-e git+...luigi`, `pywin32`, `pypiwin32`, `requests-async`, `mysql-connector-python` | Segunda cópia do projeto; pacotes só de Windows; não compila em 3.8; removido do PyPI |
| Exclusão fixa | `test/server_test.py::UNIXServerTest` | Deixa um servidor de socket vivo, e o processo nunca termina |

Tudo isso está no `tool/projects.json`. O `requirements.txt` do luigi vem em UTF-16 (o script converte) e fixa o pytest 5.4.3.

## 3. Problemas encontrados

| # | Sintoma | Causa | Solução | Efeito |
|---|---|---|---|---|
| 1 | Os 10 bugs de 22 a 33 não instalam | `mysql-connector-python==8.0.20` foi removido do PyPI | Linha removida (P3). Os testes que dependem dele caem na exclusão | Os 10 bugs passam a instalar |
| 2 | 11 exclusões falsas no `cmdline_test` | A suíte rodava sem o ambiente virtual ativado, e esses testes chamam o comando `luigi` | Execução com `PATH` e `VIRTUAL_ENV` do ambiente | 11 testes recuperados |
| 3 | luigi-30 e 33 param com erro | Linhas de log capturadas (`ERROR luigi-interface:worker.py:212 ...`) eram lidas como nomes de teste | O script lê só o resumo final do pytest | Os 2 bugs passam a terminar. Conferido: nenhum nome falso nas listas dos outros bugs |
| 4 | Ambientes virtuais incompletos após falha | A instalação parava no meio e o script reaproveitava a pasta | Arquivo `.prepared`, gravado só no fim | Reexecução confiável |
| 5 | `.coveragerc` do CharmFL anula a marcação por teste (luigi-3) | O arquivo muda a forma de marcar os contextos | Configuração própria do coverage, sempre passada de forma explícita (P7) | Coleta correta |
| 6 | Testes quebrados pelo ambiente executam a linha do bug (luigi-7) | Testes de servidor e do Datadog, que falham por ambiente, passam por `scheduler.py` | **Opção C** da P6: exclui, registra e mede com a sensibilidade | Sem isso, boa parte dos 11 bugs do `scheduler.py` seria descartada |

### Por que tantos testes excluídos

Conferi a mensagem de erro dos testes excluídos em todos os bugs, como foi feito no tornado. **A maior parte é de causa real do ambiente**, e a exclusão cresce nas versões antigas porque os testes dependiam mais de serviços externos. A exceção são as classes base da última linha, um caso menor do mesmo tipo do tornado.

| Causa | Exemplo | Onde pesa |
|---|---|---|
| Hadoop ausente | `KeyError: 'HADOOP_HOME'`: 66 ou 67 testes por bug, 48 no luigi-33 | Bugs 22 a 33 |
| Credenciais da AWS | `InvalidAccessKeyId`: 30 a 32 testes por bug | Bugs 20 a 31 |
| Módulos opcionais não instalados | `datadog`, `mysql`, `psycopg2`, `sqlalchemy`, `moto`, `elasticsearch` | Todos: vários arquivos de teste nem carregam |
| Rede | `socket.timeout`: 14 testes | luigi-33 |
| Incompatibilidade com Python 3 | `a bytes-like object is required`: 21 testes | luigi-33 |
| Variável ausente no contêiner | `KeyError: 'USER'`: 3 testes | Bugs 1 a 17 |
| Classes base coletadas como teste | `_ServerTest` e `_INETServerTest`, classes abstratas que dão `TypeError`: 11 falhas por bug. Não são testes de verdade, então a exclusão está certa, mas infla a porcentagem | Bugs 1 a 19 |

A faixa de exclusão acompanha a idade do código:

| Bugs | Commit com bug | Testes excluídos |
|---|---|---|
| 1 a 19 | 2015-10 a 2019-05 | 2,19% a 3,66% |
| 20 | 2015-08 | 6,11% |
| 22 a 31 | 2015-03 a 2015-06 | 14,90% a 15,71% |
| 33 | 2015-02 | 18,76% |

Não tentei recuperar esses testes. A decisão sobre um limite aceitável de exclusão segue pendente com o grupo.

## 4. Como reproduzir

Pré-requisitos: Docker aberto, volume `sfl-py-work`, clone em `experiments/sfl/repos/luigi`. Comandos no Git Bash.

**Inventário e triagem** (etapas 1 e 2), na pasta `inventory`:

```bash
python build-bug-inventory-python.py --project luigi --repo ../repos/luigi
```

```bash
python collect-file-history.py --project luigi --repo ../repos/luigi
```

```bash
python triage-eligibility.py --project luigi
```

**Preparação e coleta** (etapas 4 e 5). O luigi-3 fica fora do laço porque foi preparado à mão (seção 8):

```bash
for b in 1 2 4 7 10 11 14 15 16 17 18 19 20 22 23 24 26 27 28 29 30 31 33; do MSYS_NO_PATHCONV=1 docker run --rm -v sfl-py-work:/work -v "C:/Users/rodmo/Documents/TCC/experiments/sfl:/lab" python:3.8 python /lab/tool/prepare-bug.py --project luigi --bug $b > "/c/Users/rodmo/Documents/TCC/experiments/sfl/logs/prepare-luigi-$b.txt" 2>&1; echo "luigi-$b: exit $?"; done
```

Esperado: `exit 0` em todos.

**Ranking e janelas** (etapa 6):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && for b in 1 2 3 4 7 10 11 14 15 16 17 18 19 20 22 23 24 26 27 28 29 30 31 33; do d=../bugs/luigi-$b; sens=""; [ -f $d/p6-coverage.json ] && sens="--sensitivity $d/p6-coverage.json"; python run-bug.py --project luigi --bug $b --coverage $d/pb-coverage.json --outcomes $d/pb-outcomes.json --repo ../repos/luigi $sens > /dev/null 2>&1; echo "luigi-$b: exit $?"; done
```

Esperado: `exit 0` em todos, menos o luigi-22, com `exit 2` (C2).

**Consolidação** (etapa 7):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && python consolidate-results.py
```

## 5. Os 33 bugs

Idade: dias entre a última modificação real do arquivo do gabarito e o commit com bug. F: testes que falham na coleta; "extra" é um teste que também falha de forma constante na versão com bug, além dos do benchmark. Os caminhos estão sem o prefixo `luigi/`.

| Bug | Commit com bug | Arquivo do gabarito | Idade (dias) | F | Coletados | Excluídos | Situação |
|---|---|---|---|---|---|---|---|
| 1 | 2019-05-09 | `server.py` | 0,2 | 1 | 1.531 | 3,33% | Analisado |
| 2 | 2019-05-09 | `contrib/beam_dataflow.py` | 23,8 | 1 | 1.531 | 3,33% | Analisado |
| 3 | 2019-01-17 | `parameter.py` | 56,5 | 1 | 1.491 | 3,09% | Analisado (piloto) |
| 4 | 2018-02-16 | `contrib/redshift.py` | 0,0 | 1 | 1.369 | 2,19% | Analisado |
| 5 | 2017-12-13 | `util.py` | 355,7 | | | | Fora da janela de 3 meses (cabe na de 12) |
| 6 | 2017-09-12 | `parameter.py` | 114,0 | | | | Fora da janela de 3 meses (cabe na de 6) |
| 7 | 2017-07-31 | `scheduler.py` | 31,2 | 2 (1 extra) | 1.320 | 2,27% | Analisado |
| 8 | 2017-06-16 | `contrib/redshift.py` | 127,7 | | | | Fora da janela de 3 meses (cabe na de 6) |
| 9 | 2017-01-05 | `execution_summary.py` | 168,7 | | | | Fora da janela de 3 meses (cabe na de 6) |
| 10 | 2016-09-12 | `scheduler.py` | 0,0 | 1 | 1.080 | 3,15% | Analisado |
| 11 | 2016-09-07 | `scheduler.py` | 26,1 | 2 (1 extra) | 1.075 | 3,16% | Analisado |
| 12 | 2016-06-30 | `contrib/hdfs/clients.py` | 205,9 | | | | Fora da janela de 3 meses (cabe na de 9) |
| 13 | 2016-04-11 | `file.py` | 93,4 | | | | Fora da janela de 3 meses (cabe na de 6) |
| 14 | 2016-04-07 | `scheduler.py` | 0,1 | 2 (1 extra) | 904 | 3,32% | Analisado |
| 15 | 2016-03-22 | `scheduler.py` | 0,0 | 2 (1 extra) | 887 | 3,38% | Analisado |
| 16 | 2016-01-11 | `scheduler.py` | 25,4 | 2 (1 extra) | 806 | 3,60% | Analisado |
| 17 | 2016-01-11 | `interface.py` | 42,4 | 1 | 804 | 3,61% | Analisado |
| 18 | 2015-10-26 | `scheduler.py` | 0,0 | 2 (1 extra) | 741 | 3,64% | Analisado |
| 19 | 2015-10-26 | `scheduler.py` | 0,0 | 2 (1 extra) | 737 | 3,66% | Analisado |
| 20 | 2015-08-01 | `task.py` | 12,2 | 1 | 655 | 6,11% | Analisado |
| 21 | 2015-07-11 | | | | | | Só linhas adicionadas (B2) |
| 22 | 2015-06-18 | `scheduler.py` | 3,5 | 1 | 748 | 15,24% | Não ranqueado (C2) |
| 23 | 2015-06-29 | `interface.py`, `scheduler.py` | 86,1 | 2 (1 extra) | 750 | 15,20% | Analisado |
| 24 | 2015-06-14 | `contrib/spark.py` | 23,3 | 2 | 747 | 15,26% | Analisado |
| 25 | 2015-06-08 | `contrib/redshift.py` | 103,3 | | | | Fora da janela de 3 meses (cabe na de 6) |
| 26 | 2015-05-22 | `contrib/hadoop_jar.py` | 0,0 | 1 | 745 | 14,90% | Analisado |
| 27 | 2015-05-19 | `parameter.py` | 57,0 | 2 | 741 | 14,98% | Analisado |
| 28 | 2015-04-20 | `contrib/hive.py` | 62,0 | 2 | 721 | 15,40% | Analisado |
| 29 | 2015-04-06 | `task_register.py` | 13,9 | 1 | 719 | 15,30% | Analisado |
| 30 | 2015-03-26 | `worker.py` | 0,0 | 2 | 705 | 15,60% | Analisado |
| 31 | 2015-03-18 | `scheduler.py` | 5,5 | 2 (1 extra) | 700 | 15,71% | Analisado |
| 32 | 2015-03-16 | | | | | | Só linhas adicionadas (B2) |
| 33 | 2015-02-23 | `task.py` | 6,7 | 5 (1 extra) | 549 | 18,76% | Analisado |

- **luigi-22 (C2):** o gabarito é a linha `def __init__(...)` de `scheduler.py`, executada só na importação, fora de qualquer teste.
- **Testes extras:** quase todos são de `test/rpc_test.py`, que repete testes do agendador por outra interface. Por isso, bugs no `scheduler.py` costumam ter F = 2.
- **Testes excluídos que executam o gabarito:** nenhum em 8 bugs, de 1 a 4 em 12 bugs, 24 no luigi-23 e 20 no luigi-33. O luigi-3 não tem esse registro.

## 6. Resultados

### Posição do bug por janela (Ochiai, posição média)

| Bug | Completa | 12 m | 9 m | 6 m | 3 m | Linhas, completa → 3 m | EXAM, completa → 3 m |
|---|---|---|---|---|---|---|---|
| 1 | 1,5 | 1,5 | 1,5 | 1,5 | 1,5 | 5 → 5 | 30,0% → 30,0% |
| 2 | 1,5 | 1,5 | 1,5 | 1,5 | 1,5 | 5 → 3 | 30,0% → 30,0% |
| 3 | 1 | 1 | 1 | 1 | 1 | 33 → 24 | 3,0% → 3,0% |
| 4 | 6,5 | 6,5 | 6,5 | 6,5 | 6,5 | 146 → 120 | 4,5% → 4,5% |
| 7 | 201,5 | **199,5** | 199,5 | 199,5 | 199,5 | 403 → 350 | 50,0% → 49,5% |
| 10 | 9 | 9 | **8** | 8 | 8 | 207 → 177 | 4,3% → 3,9% |
| 11 | 87,5 | 87,5 | **86,5** | 86,5 | 86,5 | 356 → 323 | 24,6% → 24,3% |
| 14 | 9 | 9 | 9 | 9 | 9 | 342 → 306 | 2,6% → 2,6% |
| 15 | 10 | 10 | 10 | 10 | 10 | 397 → 357 | 2,5% → 2,5% |
| 16 | 51 | 51 | 51 | 51 | 51 | 285 → 261 | 17,9% → 17,9% |
| 17 | 14 | 14 | **12** | 12 | 12 | 123 → 106 | 11,4% → 9,8% |
| 18 | 12 | 12 | 12 | 12 | 12 | 299 → 285 | 4,0% → 4,0% |
| 19 | 151,5 | 151,5 | 151,5 | **150,5** | 150,5 | 320 → 304 | 47,3% → 47,0% |
| 20 | 45,5 | 45,5 | 45,5 | 45,5 | 45,5 | 106 → 105 | 42,9% → 42,9% |
| 23 | 46,5 | 46,5 | 46,5 | 46,5 | **45,5** | 49 → 48 | 94,9% → 92,9% |
| 24 | 3,5 | 3,5 | 3,5 | 3,5 | 3,5 | 161 → 148 | 2,2% → 2,2% |
| 26 | 4 | 4 | 4 | 4 | 4 | 90 → 89 | 4,4% → 4,4% |
| 27 | 2 | 2 | 2 | 2 | 2 | 452 → 445 | 0,44% → 0,44% |
| 28 | 2 | 2 | 2 | 2 | 2 | 22 → 22 | 9,1% → 9,1% |
| 29 | 13 | 13 | 13 | 13 | 13 | 20 → 20 | 65,0% → 65,0% |
| 30 | 68 | 68 | 68 | 68 | 68 | 507 → 507 | 13,4% → 13,4% |
| 31 | 40 | 40 | 40 | 40 | 40 | 251 → 251 | 15,9% → 15,9% |
| 33 | 50 | 50 | 50 | 50 | 50 | 458 → 458 | 10,9% → 10,9% |

### Efeito por janela (soma dos 23 bugs)

| Janela | Linhas mantidas | Bugs que sobem (Ochiai) | Bugs que sobem (Tarantula e Jaccard) |
|---|---|---|---|
| 12 meses | 98,3% | 1 | 1 |
| 9 meses | 97,5% | 4 | 4 |
| 6 meses | 96,8% | 5 | 5 |
| 3 meses | 93,6% | 6 | 7 |

O número de bugs que sobem é o mesmo nas três regras de empate. Na janela de 3 meses, a fração de linhas mantidas por bug vai de 60% (luigi-2, 5 → 3) a 100% (mediana de 95%).

### Execução completa × 3 meses (Ochiai, posição média)

| | Completa | 3 meses |
|---|---|---|
| Posição mediana | 12 | 12 |
| Top-1 | 1 | 1 |
| Top-5 | 7 | 7 |
| Top-10 | 11 | 11 |
| Top-20 e Top-30 | 14 | 14 |
| EXAM mediano | 11,4% | 10,9% |
| EXAM médio | 21,4% | 21,1% |

Nenhum bug muda de faixa de Top-n: os ganhos acontecem em posições já baixas ou são pequenos demais para atravessar o limite.

### Fórmulas

As fórmulas só diferem nos 8 bugs abaixo, todos com F ≥ 2. Nesses bugs, o Ochiai fica igual ou melhor que as outras duas.

| Bug | Ochiai | Tarantula | Jaccard |
|---|---|---|---|
| 7 | 201,5 → 199,5 | 241,5 → **218,5** | 241,5 → **218,5** |
| 11 | 87,5 → 86,5 | 121,5 → 119,5 | 121,5 → 119,5 |
| 16 | 51 → 51 | 58 → **52** | 58 → **52** |
| 19 | 151,5 → 150,5 | 171,5 → 170,5 | 170,5 → 169,5 |
| 24 | 3,5 | 5 | 3,5 |
| 27 | 2 | 10 | 6 |
| 31 | 40 | 54 | 54 |
| 33 | 50 | 144 | 139 |

(Completa → 3 meses; um só valor quando a janela não muda a posição.)

### Sensibilidade à exclusão (P6, opção C)

Feita em 22 bugs (o luigi-3 não tem). Com os testes excluídos contados como aprovados, a posição muda em 6 bugs (10, 11, 16, 19, 29 e 33), **em no máximo 4 posições**, considerando todas as fórmulas, janelas e regras de empate. Em todos, o bug desce.

No Ochiai, posição média, execução completa, só 3 bugs mudam: luigi-10 (+1), luigi-11 (+0,5) e luigi-29 (+1). Os bugs 16 e 19 só mudam no Tarantula, e o 33 só no Tarantula e no Jaccard.

**O efeito é pequeno**, mesmo nos bugs com 15% da suíte excluída e 20 ou mais testes que executam o gabarito (bugs 23 e 33).

## 7. Leitura

**Por que o efeito é pequeno:** a janela é por arquivo, e os arquivos que concentram o ranking são modificados com frequência.

- O `scheduler.py` está no gabarito de 11 bugs e, nos bugs em que é o gabarito, responde pela maior parte do ranking: 284 dos 350 comandos mantidos no luigi-7, 248 dos 323 no luigi-11.
- O que sai na janela de 3 meses são arquivos pequenos, como `configuration.py`, `task_register.py` e `six.py`.

| Bug | O que sai na janela de 3 meses | Comandos |
|---|---|---|
| luigi-7 | `rpc.py` (19), `configuration.py` (17), `task_register.py` (12) | 53 de 403 |
| luigi-10 | `configuration.py` (13), `task_register.py` (12) | 30 de 207 |
| luigi-17 | `task_register.py` (14), `six.py` (3) | 17 de 123 |

**Bugs de 2015: commits de documentação em massa.** Os rankings dos bugs 28, 29, 30, 31 e 33 não mudam em nenhuma janela. A causa provável é a regra A4, em que comentários contam como modificação real. Entre janeiro e março de 2015, a linha principal do luigi recebeu vários commits que tocam dezenas de arquivos sem mudar o comportamento:

| Data | Commit | Arquivos em `luigi/` |
|---|---|---|
| 2015-01-25 | `9d55b15b`, formatação pep8 e autopep8 | 40 |
| 2015-02-03 | `0f386c86`, padronização de docstrings | 44 |
| 2015-02-05 | `84ccf78d`, cabeçalho de licença | 49 |
| 2015-02-06 | `85d2ffed`, avisos de análise estática | 19 |
| 2015-02-23 | `33b0fafa` e `5f04ef15`, documentação de módulos | 24 cada |

A janela de 3 meses desses 5 bugs cobre esses commits, então praticamente todos os arquivos parecem recentes. Já no luigi-24, cuja janela começa em março de 2015, o ranking encolhe de 161 para 148. **Só olhei os títulos e o tamanho desses commits, sem conferir o conteúdo de cada um.** Isso pode afetar também a H1: o bug elegível talvez esteja na janela só por causa de um commit de documentação.

**Comparação com o tornado:** ali a janela remove arquivos grandes parados há meses, como o `iostream.py` no tornado-11. Por isso o efeito é maior (`tornado-project-pt-br.md`, seção 7).

Isso é observação sobre um projeto: a comparação entre projetos fica para quando os cinco tiverem rodado.

## 8. Limitações específicas

- **luigi-3 preparado à mão:** é o piloto. Não tem `prepare-summary.json`, nem análise de sensibilidade, nem registro de testes excluídos que executam o gabarito. Falta prepará-lo de novo com o script, para ficar igual aos outros. Antes disso, convém guardar os arquivos do piloto, que estão na mesma pasta.
- **Comentários contam como modificação real (A4):** seção 7. A regra foi escolhida por simplicidade, mas aqui ela pode esconder o efeito da janela nos bugs de 2015 e favorecer a H1.
- **Exclusão alta nas versões antigas:** de 15% a 19% nos bugs 22 a 33. A sensibilidade aproxima o efeito, mas os testes excluídos só contam com o que executaram até falhar, e arquivos de teste que nem carregam não entram.
- **Módulos opcionais fora do ambiente:** eles não estão no `requirements.txt` do BugsInPy, então seguimos o benchmark e não os instalamos.
- **Idade baixa do gabarito:** 9 dos 23 bugs analisados têm idade abaixo de 1 dia, 7 deles com 0,0. A escolha do commit com bug pelo BugsInPy (o pai direto da correção) pode favorecer a H1. A discutir com o orientador.
- **Um teste falhando:** em 9 bugs, F = 1, e as três fórmulas dão a mesma ordem.

## 9. Arquivos

| O quê | Onde (em `experiments/sfl/`) |
|---|---|
| Configuração | `tool/projects.json` |
| Inventário, histórico e triagem | `inventory/luigi-inventory.csv`, `luigi-file-history.csv`, `luigi-triage.csv` |
| Coleta e preparação por bug | `bugs/luigi-<n>/` (`prepare.log`, `prepare-summary.json`, `exclude-args.txt`, `pb-coverage.json`, `pb-outcomes.json`, `p6-coverage.json`) |
| Piloto manual | `bugs/luigi-3/`, `docs/luigi-3-runbook-pt-br.md`, `docs/luigi-3-methodology-pt-br.md` |
| Log do lote | `logs/prepare-luigi-<n>.txt` |
| Resultado por bug | `results/luigi-<n>-results.csv`, `-ranking.csv`, `-results-sensibilidade.csv`, `-status.json` |
| Tabelas consolidadas | `results/python-bugs.csv`, `python-results.csv`, `python-results-sensibilidade.csv` |
| Página visual dos resultados | https://claude.ai/artifact/PF1irNU6u7SDKNvCQfAmpf |
