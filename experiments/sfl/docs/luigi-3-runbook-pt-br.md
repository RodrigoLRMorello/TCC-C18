# Guia técnico: reprodução do luigi-3, CharmFL e coleta do plano B

Sessão de 2026-10-18. Frente de SFL (Rodrigo). Segundo projeto Python, pedido na reunião com o Prof. Higor (semana de 2026-10-06). Laboratório: `C:\Users\rodmo\Documents\TCC\experiments\sfl\` e volume Docker `sfl-py-work`.

## 1. Resumo

- **Objetivo:** repetir o procedimento do thefuck-1 num segundo projeto Python, conferir o CharmFL quando o teste do bug **não** é parametrizado e coletar o espectro exato do plano B. Também levantar evidências para a ideia do bloco do professor.
- **Bug:** luigi (Spotify), bug 3 do BugsInPy. `TupleParameter.parse` captura só `ValueError`, mas o texto `"[1, 2, 3]"` gera `TypeError` (`tuple(1)`).
- **Reprodução:** o teste do bug falha na `buggy` e passa na `fixed`. ✅
- **Suíte inteira:** 45 testes e 10 arquivos quebrados por ambiente (~3%), 1 teste instável e 1 classe que trava o fim da suíte, todos tratados com exclusão. No fim, só o teste do bug falha na `buggy`. ✅
- **CharmFL v1.9.3:** **funciona** neste bug: a linha 1117 fica em 1º pelo Ochiai. Mesmo assim, descarta testes herdados e arredonda os scores, o que cria empates.
- **Plano B:** espectro por caso coletado. Bate com o CharmFL nas linhas do bug.

## 2. Por que o luigi-3 (triagem)

O professor pediu outro projeto. O primeiro candidato foi o httpie, mas nenhum bug dele serviu:

| Bug do httpie | Motivo da rejeição |
|---|---|
| 1 | Fixa o pytest 3.2.1, antigo demais para o `pytest-cov` com cobertura por caso e para o `pytest-json-report`; teste parametrizado |
| 2 | A correção só adiciona código; a única linha removida é um comentário. Sem gabarito |
| 3 | Só adiciona código. Sem gabarito |
| 4 | O teste acessa o httpbin.org de verdade (depende de internet) |
| 5 | Commit de abril de 2012, com o projeto tendo **7 semanas** de vida: a janela de 3 meses já contém o histórico inteiro, então as janelas não filtram nada |

No luigi, a triagem procurou bugs do núcleo (sem integrações externas), com gabarito pequeno e projeto com mais de 2 anos:

| Bug | Data | Gabarito | Teste |
|---|---|---|---|
| **3 (escolhido)** | 17/01/2019 | `parameter.py` {1117, 1118} | `parameter_test.py` (unitário) |
| 7 | 31/07/2017 | 1 linha de `scheduler.py` | `scheduler_api_test.py` |
| 13 | 11/04/2016 | 1 linha de `file.py` | `file_test.py` |
| 20 | 01/08/2015 | 2 linhas de `task.py` | `task_test.py` (o commit corrigido é um merge) |

O luigi-3 foi escolhido por ser o mais recente (7 anos e 2 meses de histórico até o bug), ter um teste unitário não parametrizado e um gabarito de duas linhas vizinhas.

A pasta `bugs/httpie-5/` ficou com um clone do httpie que não é usado. Pode ser apagada.

## 3. Estrutura

```
experiments\sfl\bugs\luigi-3\          (Windows, aparece no VS Code)
├── buggy\  fixed\                     clones originais (com venvs de /lab, lentos)
├── requirements-utf8.txt              requirements do BugsInPy convertido de UTF-16
├── requirements.txt                   lista limpa (155 pacotes)
├── suite-buggy.txt  suite-fixed.txt   suíte inteira antes da exclusão
├── broken-buggy.txt broken-fixed.txt  testes quebrados em cada versão
├── exclude-args.txt                   argumentos de exclusão (ver seção 13)
├── charmfl-stdout.txt  charmfl-results.json
└── pb-coverage.json  pb-outcomes.json coleta do plano B

volume sfl-py-work → /work/luigi-3\    (dentro do Docker, rápido)
├── buggy\  fixed\                     cópias sem venv + venvs novos
└── os mesmos arquivos de resultado
```

## 4. Fase 1: ficha, patch e gabarito

```bash
cd ~/Documents/TCC/experiments/sfl
cat BugsInPy/projects/luigi/bugs/3/bug.info
cat BugsInPy/projects/luigi/bugs/3/bug_patch.txt
mkdir -p bugs/luigi-3
```

| Campo | Valor |
|---|---|
| `python_version` | 3.8.3 → imagem `python:3.8` (3.8.20) |
| `buggy_commit_id` | `a0f1db01ddab5b4b2bda3fbe58bad09a6d94a7b4` (2019-01-17, merge commit) |
| `fixed_commit_id` | `3a0bfbff69addfb3be1107adab3d4914bcae3e4b` (2019-01-17), filho direto do commit com bug |
| `test_file` | `test/parameter_test.py` (pasta `test/`, no singular) |
| `run_test.sh` | `pytest test/parameter_test.py::TestSerializeTupleParameter::testSerialize` |

**Gabarito:** `luigi/parameter.py`, linhas **{1117, 1118}**. O `@@ -1114,8` diz que o trecho começa na linha 1114 e tem 8 linhas; a última é 1114 + 8 − 1 = 1121.

| Linha | Código | Papel |
|---|---|---|
| 1114 | `try:` | contexto |
| 1116 | `return tuple(tuple(x) for x in json.loads(...))` | onde o `TypeError` acontece |
| **1117** | `except ValueError:` | **bug**: não captura `TypeError` |
| **1118** | `return literal_eval(x)` | **bug**: o caminho alternativo não devolve um tuple |

**Previsão (confirmada depois):** o caso que falha quebra na 1116, passa pela verificação do `except` na 1117 e nunca chega à 1118. Só a 1117 pode ser encontrada pelo SFL.

## 5. Fase 2: clones e checkouts (Git Bash)

```bash
git clone -c core.autocrlf=false https://github.com/spotify/luigi.git bugs/luigi-3/buggy
cd bugs/luigi-3/buggy
git checkout a0f1db01ddab5b4b2bda3fbe58bad09a6d94a7b4
git checkout 3a0bfbff69addfb3be1107adab3d4914bcae3e4b -- test/parameter_test.py
cd ../../..
git clone -c core.autocrlf=false https://github.com/spotify/luigi.git bugs/luigi-3/fixed
cd bugs/luigi-3/fixed
git checkout 3a0bfbff69addfb3be1107adab3d4914bcae3e4b
cd ../../..
```

**Verificações feitas:**
- o commit corrigido é filho direto do commit com bug;
- a correção muda `luigi/parameter.py` (2 linhas) e adiciona 7 linhas a `test/parameter_test.py`. A classe `TestSerializeTupleParameter` não existe no commit com bug, por isso trazer o teste da correção é obrigatório;
- comparando `buggy` com `fixed` arquivo por arquivo (sem `.git`), a única diferença é `luigi/parameter.py`;
- o histórico começa em 17/11/2011 (2.003 commits na linha principal até o bug).

## 6. Fase 3: o `requirements.txt` do luigi

O arquivo do BugsInPy tem quatro problemas:

| Problema | Solução |
|---|---|
| Está em **UTF-16** (o `grep` mostra `a i o f i l e s`, com espaços entre as letras) | Converter com `iconv` |
| Linha `-e git+https://github.com/spotify/luigi.git@a0f1db01...` | Remover; o projeto é instalado da própria pasta |
| `pywin32==227`: pacote só de Windows | Remover |
| `requests-async==0.5.0`: não compila no Python 3.8; vem de outros projetos do BugsInPy, não é usado pelo luigi | Remover |

```bash
iconv -f UTF-16 -t UTF-8 BugsInPy/projects/luigi/bugs/3/requirements.txt | tr -d '\r' > bugs/luigi-3/requirements-utf8.txt
grep -vE '^-e |^pywin32==|^requests-async==' bugs/luigi-3/requirements-utf8.txt > bugs/luigi-3/requirements.txt
wc -l < bugs/luigi-3/requirements.txt      # 155
```

A lista parece ser o ambiente inteiro de quem montou o BugsInPy: inclui sanic, cookiecutter, black e selenium. Mas fixa versões úteis para nós: **pytest 5.4.3, pytest-cov 2.9.0, coverage 5.1**, tornado 5.0 e mock 4.0.2. Inclui também o **pytest-sugar**, que muda o formato da saída (use `-p no:sugar`).

## 7. Fase 4: reprodução (pasta montada)

```bash
docker run --rm python:3.8 python --version      # Python 3.8.20
MSYS_NO_PATHCONV=1 docker run --rm -it -v "C:/Users/rodmo/Documents/TCC/experiments/sfl:/lab" -w /lab/bugs/luigi-3/buggy python:3.8 bash
```

Dentro do contêiner (repetido para a `fixed`):
```bash
python -m venv venv && source venv/bin/activate
pip install -r /lab/bugs/luigi-3/requirements.txt     # 10–20 min na pasta montada
pip install -e . --no-deps
python -c "import luigi; print(luigi.__file__)"
bash /lab/BugsInPy/projects/luigi/bugs/3/run_test.sh
```

| Versão | Resultado do teste do bug |
|---|---|
| `buggy` | `1 failed` (`TypeError: 'int' object is not iterable`, linha 1116) |
| `fixed` | `1 passed` |

## 8. Fase 5: volume do Docker

**Por quê:** na pasta montada do Windows, cada execução da suíte do luigi seria muito lenta. Dentro do Linux do Docker, leva ~2 minutos. Um volume é uma pasta que fica dentro do Docker e persiste entre contêineres (o mesmo recurso do `sfl-d4j-work` do Java).

```bash
docker volume create sfl-py-work
MSYS_NO_PATHCONV=1 docker run --rm -it -v sfl-py-work:/work -v "C:/Users/rodmo/Documents/TCC/experiments/sfl:/lab" -w /work python:3.8 bash
```

Dentro do contêiner:
```bash
mkdir -p /work/luigi-3
cd /lab/bugs/luigi-3
tar --exclude=venv --exclude=luigi.egg-info -cf - buggy fixed requirements.txt | tar -xf - -C /work/luigi-3
ls -d /work/luigi-3/*/venv          # erro esperado: nenhum venv antigo veio junto
```

Os venvs antigos guardam caminhos de `/lab/...` e não funcionam no volume, então são recriados:

```bash
cd /work/luigi-3/buggy && python -m venv venv && source venv/bin/activate && pip install -r /work/luigi-3/requirements.txt && pip install -e . --no-deps && python -c "import luigi; print(luigi.__file__)" && deactivate
```

O mesmo para a `fixed`. A instalação leva 2–3 minutos.

**Dica:** colar um bloco de comandos funciona (as linhas rodam em ordem), mas um erro no meio não interrompe as seguintes. Com `&&`, a cadeia para no primeiro erro.

## 9. Fase 6: suíte inteira e testes quebrados por ambiente

**Três problemas encontrados**, iguais nas duas versões:

| # | Sintoma | Causa | Tratamento |
|---|---|---|---|
| 1 | `Interrupted: 10 errors during collection` | 10 arquivos de teste importam bibliotecas ausentes: `azure`, `boto3`, `moto` (2), `sqlalchemy` (2), `elasticsearch`, `hypothesis`, `mysql`, `requests_kerberos` | `--continue-on-collection-errors` |
| 2 | ~45 testes falham nas duas versões | Precisam de servidores e serviços externos (Postgres, MySQL, WebHDFS, Datadog, servidor do scheduler) | Exclusão |
| 3 | O pytest imprime o resumo e o processo não sai | `test/server_test.py::UNIXServerTest` deixa um servidor por socket UNIX vivo | `--deselect` da classe |

O luigi de 2019 rodava os testes com o `nose` e uma seleção "core" (ver `tox.ini`), com `LUIGI_CONFIG_PATH=test/testconfig/luigi.cfg`. Usamos essa configuração com o pytest.

```bash
export LUIGI_CONFIG_PATH=test/testconfig/luigi.cfg
cd /work/luigi-3/buggy && source venv/bin/activate
pytest test -q -p no:sugar -p no:cacheprovider --continue-on-collection-errors --deselect test/server_test.py::UNIXServerTest -rfE > /work/luigi-3/suite-buggy.txt 2>&1
deactivate
```
(o mesmo para a `fixed`, gravando `suite-fixed.txt`)

| | `buggy` | `fixed` |
|---|---|---|
| Resultado | 41 failed, 1433 passed, 25 skipped, 5 deselected, 10 errors | 40 failed, 1434 passed, 25 skipped, 5 deselected, 10 errors |
| Tempo | ~2 min | ~2 min |

**Comparação teste a teste:**
```bash
cd /work/luigi-3
grep -E "^(FAILED|ERROR) " suite-buggy.txt | sed 's/ - .*//' | sort > broken-buggy.txt
grep -E "^(FAILED|ERROR) " suite-fixed.txt | sed 's/ - .*//' | sort > broken-fixed.txt
comm -3 broken-buggy.txt broken-fixed.txt      # só o teste do bug
wc -l broken-fixed.txt                         # 50
```

| Grupo quebrado por ambiente | Itens |
|---|---|
| Arquivos que não carregam | 10 |
| `server_test.py` (`_ServerTest`, `_INETServerTest`) | 11 |
| `server_test.py::UNIXServerTest` (já excluída) | 5 |
| Datadog (`datadog_metric_test`, `metrics_test`, `scheduler_test`) | 11 |
| Postgres, MySQL, WebHDFS, SGE | 11 |
| `range_test` (3), `notifications_test` (2), `customized_run_test` (1), `parameter_test::TestParamWithDefaultFromConfig::testWithNamespaceCli` (1) | 7 |

**Lista de exclusão:**
```bash
awk '/^FAILED /{print "--deselect " $2} /^ERROR /{print "--ignore=" $2}' broken-fixed.txt > exclude-args.txt
echo "--deselect test/server_test.py::UNIXServerTest" >> exclude-args.txt
export PYTEST_ADDOPTS="$(tr '\n' ' ' < exclude-args.txt)"
```

Conferência: `buggy` → `1 failed, 1433 passed, 25 skipped, 45 deselected`; `fixed` → `1434 passed, 25 skipped, 45 deselected`.

## 10. Fase 7: teste instável

Com cobertura ligada, a suíte fica ~60% mais lenta, e `test/worker_test.py::WorkerEmailTest::test_connection_error` às vezes falha (`AssertionError: 4 != 2`):

| Execução | `buggy` | `fixed` |
|---|---|---|
| Com cobertura (3 vezes) | falhou 2 vezes | passou nas 2 vezes rodadas |
| Sem cobertura | passou | passou |
| Sozinho, ou só com o `worker_test.py` | passou sempre | passou sempre |

É um teste **instável**, dependente de tempo. A regra atual (excluir o que falha na `fixed`) não o pega. Foi acrescentado à exclusão:

```bash
echo "--deselect test/worker_test.py::WorkerEmailTest::test_connection_error" >> /work/luigi-3/exclude-args.txt
export PYTEST_ADDOPTS="$(tr '\n' ' ' < /work/luigi-3/exclude-args.txt)"
```

## 11. Fase 8: CharmFL v1.9.3

**Duas armadilhas novas:**

| Sintoma | Causa | Solução |
|---|---|---|
| `ImportError: cannot import name 'TypeAlias' from 'typing_extensions'` | O IPython mais novo exige um `typing_extensions` mais novo que o fixado (3.7.4.2) | `IPython==7.34.0` |
| `FileNotFoundError: /tmp/TestPySparkTask.../spark_test.py` no fim | Sem restrição, o coverage mede arquivos temporários que um teste cria e apaga, e o CharmFL tenta abri-los | `source = luigi` no `.coveragerc` |

```bash
cd /work/luigi-3/buggy && source venv/bin/activate
pip install pytest-json-report==1.5.0 pytest-metadata==1.11.0 pyan3==1.1.1 networkx plotly "IPython==7.34.0" "pandas==1.1.5" configparser
pip list | grep -iE "^(pytest|coverage|numpy|ipython) "   # pytest 5.4.3, coverage 5.1, numpy 1.18.4, ipython 7.34.0
printf '[run]\nsource = luigi\ndynamic_context = test_function\n' > .coveragerc
python /lab/CharmFL/src/main/python/main.py -d /work/luigi-3/buggy -fl > /work/luigi-3/charmfl-stdout.txt 2>&1
```

O `pandas==1.1.5` evita que o `numpy` do benchmark (1.18.4) seja atualizado. A execução leva cerca de 3,5 minutos.

**Resultado:**

| Linha | Wong2 (= ef − ep) | ef / ep | Ochiai | Tarantula |
|---|---|---|---|---|
| 1114 | −5 | 1 / 6 | 0,38 | 1,0 |
| 1116 | −5 | 1 / 6 | 0,38 | 1,0 |
| **1117** | −4 | **1 / 5** | **0,41** | 1,0 |
| **1118** | −5 | **0 / 5** | 0,00 | 0,0 |

As quatro perguntas:
1. **O teste que falha foi contado?** Sim. O `testSerialize` não é parametrizado, então o nome casou. É o contraste com o thefuck-1.
2. **A 1118 ficou com zero?** Sim, como previsto: o teste que falha não chega nela.
3. **Ainda há descartes?** Sim, 2.482 descartes, de 23 testes diferentes. São **testes herdados** (por exemplo `FileSystemTargetTestMixin.test_gzip`): o coverage anota a classe onde o método foi escrito, o relatório anota a subclasse que rodou, e os nomes não casam.
4. **Posição do bug:**
   - Ochiai: a 1117 fica em **1º**, sozinha, entre 4.760 linhas (17 com Ochiai > 0);
   - Tarantula: empate com a 1114 e a 1116 (1º, 2º ou 3º). O empate é artificial: com os valores exatos, 0,99652 para a 1117 e 0,99583 para a 1116, mas o CharmFL arredonda os dois para 1,0.

## 12. Fase 9: coleta do plano B

⚠️ **Armadilha:** o `.coveragerc` do CharmFL (`dynamic_context = test_function`) passa por cima do `--cov-context=test`, e a coleta sai com marcas por função. Renomeie esse arquivo antes:

```bash
cd /work/luigi-3/buggy && source venv/bin/activate
mv .coveragerc .coveragerc-charmfl
pytest test -q -p no:sugar -p no:cacheprovider --cov=luigi --cov-context=test --cov-report= --json-report --json-report-file=/work/luigi-3/pb-outcomes.json
coverage json --show-contexts -o /work/luigi-3/pb-coverage.json
```

Resultado: `1 failed, 1432 passed, 25 skipped, 46 deselected` (~2,5 min). O `pb-outcomes.json` conta 12 pulados, e não 25, porque conta os pulos de outra forma; os números de testes que falharam e passaram batem.

**Espectro das linhas do bug** (marcas por caso, sem fase):

| Linha | Testes | Quem são |
|---|---|---|
| 1114, 1116 | 7 | `testSerialize` (falha), `ParameterTest::test_tuple_serialize_parse`, `TestParametersHashability::test_tuple`, `test_tuple_dict`, `test_tuple_nested`, `TestParamWithDefaultFromConfig::testTupleConfig`, `testTupleWithNamespaceCli` |
| 1117 | 6 | os mesmos, **sem** o `test_tuple_serialize_parse` |
| 1118 | 5 | os mesmos, **sem** o `testSerialize` |

- O `test_tuple_serialize_parse` "inocenta" a 1116: o JSON dele vira tuple sem erro, e a função retorna antes do `except`.
- As contagens batem com as do CharmFL: os testes herdados descartados não afetaram as linhas do bug.

**Números do projeto:** 96 arquivos, 13.081 comandos, 8.461 executados, **4.352 executados por pelo menos um teste** (o denominador proposto para o EXAM) e 4.109 executados só na importação.

## 13. Evidências para a ideia do bloco

- **1114 e 1116** (o corpo do `try`) têm exatamente o mesmo espectro: formam um bloco, e o SFL não consegue diferenciá-las.
- **1117 e 1118** são vizinhas e do mesmo trecho, mas têm espectros diferentes: a exceção separa as duas.
- **1116 e 1117** também diferem, por causa de 1 teste que retorna antes do `except`.

O padrão é o mesmo do thefuck-1: um bloco "visual" de código não é necessariamente um bloco do ponto de vista dos testes. Definir blocos pelo espectro (linhas vizinhas com os mesmos testes) respeita isso.

## 14. Armadilhas encontradas

| Armadilha | Sintoma | Solução |
|---|---|---|
| Endereço antigo no `project.info` (httpie) | Redireciona | Usar o atual (`httpie/cli`) |
| Projeto muito novo na data do bug (httpie-5) | Janelas iguais ao full | Conferir a idade do projeto na triagem |
| Correção só com adição ou comentário (httpie-2/3) | Sem gabarito | Contar só linhas executáveis removidas |
| `requirements.txt` em UTF-16 | `grep` com letras espaçadas | `iconv -f UTF-16 -t UTF-8` |
| Pacotes de Windows ou que não compilam | Instalação falha | Remover e registrar |
| pytest-sugar na lista | Formato de saída diferente | `-p no:sugar` |
| Arquivos de teste que não importam | Suíte aborta na coleta | `--continue-on-collection-errors`, depois `--ignore=` |
| Classe que deixa servidor vivo | Processo não sai | `--deselect` da classe |
| Teste instável | Falha às vezes, com cobertura | Repetir, classificar e excluir |
| IPython novo × `typing_extensions` antigo | `ImportError: TypeAlias` | `IPython==7.34.0` |
| Coverage mede arquivos temporários | CharmFL quebra com `FileNotFoundError` | `source = luigi` |
| `.coveragerc` do CharmFL na coleta do plano B | Marcas por função em vez de por caso | Renomear antes da coleta |
| Pasta montada do Windows | Lentidão | Volume do Docker |

## 15. thefuck-1 × luigi-3

| | thefuck-1 | luigi-3 |
|---|---|---|
| Teste do bug | parametrizado | não parametrizado |
| Excluídos por ambiente | 1 (0,06%) | 45 + 10 arquivos (~3%) + 1 instável |
| CharmFL v1.9.3 | tudo zero | bug em 1º (Ochiai) |
| Defeito do CharmFL observado | descarta parametrizados | descarta herdados; arredondamento empata o Tarantula |
| Linha do gabarito inalcançável | 17 | 1118 |
| Histórico até o bug | 4 anos e 9 meses | 7 anos e 2 meses |

## 16. Pendências

- **Atualizar a cópia do `exclude-args.txt` no laboratório:** a cópia em `sfl\bugs\luigi-3\` tem 51 linhas, porque foi feita antes do teste instável; a do volume tem 52. No contêiner: `cp /work/luigi-3/exclude-args.txt /lab/bugs/luigi-3/`.
- Decisões para o grupo e o professor:
  - condição 2 da regra de exclusão ("não executa as **linhas** do bug");
  - limite de exclusão (reportar a % por bug);
  - regra de testes instáveis.
- Janelas do luigi-3 com `git blame -w` no commit com bug (a explicação detalhada fica para a próxima sessão).
- Código das contagens, fórmulas, ranking e métricas a partir do `pb-coverage.json`.
- Ideia do bloco: definir blocos pelo espectro e comparar linha × bloco.
