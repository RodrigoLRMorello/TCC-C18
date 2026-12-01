# Regras do experimento: SFL com janelas temporais (Python, versão 1)

Etapa 0 do plano da frente de SFL, lado Python. Escrito em 2026-10-25 a partir das regras do Java (`sfl-experiment-rules-pt-br.md`) e das validações do thefuck-1 e do luigi-3. Este documento é a referência para as etapas seguintes (inventário, triagem, ferramenta, piloto, execução).

## 1. O que vale igual ao Java

Valem **sem mudança** as regras do documento do Java:
- **Bloco A (tempo):** A1 (âncora), A2 (janelas de calendário), A3 (`--first-parent`) e A4 ("modificação real" de um arquivo);
- **Bloco B (o bug):** B1 a B5, com a granularidade **por arquivo** validada pelo grupo;
- **Bloco C (ranking e métricas):** C1, C2 e C4 a C7;
- **o formato das duas tabelas** de resultado (seção 6 do documento do Java).

As tabelas de inventário e de triagem do Python têm **as mesmas colunas** das do Java. A exceção é o inventário, em que a coluna `tem_pom` (só faz sentido no Maven) dá lugar a três colunas próprias do Python (seção 5).

O fluxo por bug também é o mesmo:
1. ranking completo com a suíte inteira;
2. janelas para trás a partir do commit com bug;
3. em cada janela, manter só as linhas dos arquivos modificados nela;
4. registrar a nova posição do bug.

## 2. Escopo (Python)

| Item | Decisão |
|---|---|
| Benchmark | BugsInPy (clone de `soarsmu/BugsInPy`, branch `master`, commit `11c5f1e`) |
| Projetos (P1) | **luigi** (33 bugs), **tornado** (16), **scrapy** (40), **fastapi** (16) e **sanic** (5), decididos por Rodrigo em 2026-11-01. Todos aprovados na triagem de repositórios do grupo (≥ 500 testes, commit nos últimos 6 meses). Um projeto que não reproduzir sai da análise, com o motivo registrado |
| Fora da análise final | **thefuck**: aprovado em número de testes, mas sem commits há 28 meses (critério de atividade recente). Fica como bug de validação do procedimento (thefuck-1) |
| Ferramenta de SFL | Ferramenta própria (plano B): cobertura por caso de teste com pytest-cov e coverage.py, contagens e fórmulas calculadas por nós. O CharmFL foi avaliado e descartado (descarta testes parametrizados e herdados, arredonda e não exporta as contagens) |
| Ambiente | Docker `python:<maior.menor>` e volume `sfl-py-work` |

## 3. Bloco P: regras próprias do Python

| # | Regra | Decisão | Por quê |
|---|---|---|---|
| P1 | Projetos | luigi, tornado, scrapy, fastapi e sanic (seção 2) | Dos 11 projetos do BugsInPy aprovados na triagem do grupo, o thefuck sai pelo critério de atividade (último commit há 28 meses). Ficam fora, pelo custo de ambiente (registrado como limitação): pandas (169 bugs, extensões em Cython compiladas por bug e suíte com dezenas de milhares de testes), keras (TensorFlow antigo, suíte lenta), matplotlib (extensões em C e testes de comparação de imagem sensíveis ao ambiente), spacy (Cython) e ansible (repositório muito grande, Python 3.6 e pytest não fixado). O httpie e outros 5 projetos ficam fora por terem menos de 500 testes |
| P2 | Executor dos testes | **pytest em todos os bugs**, inclusive nos projetos cujo `run_test.sh` usa `python -m unittest` (tornado, scrapy). Validação por projeto: na versão com bug, o teste do benchmark falha pelo pytest; na corrigida, passa. **Além disso, o pytest deve rodar os mesmos testes do executor do projeto.** No tornado (conferido no tornado-1), o pytest sozinho coletava classes auxiliares `Test*` que não são `TestCase` (57 falhas falsas) e deixava o registro de log em WARNING, o que derruba os testes que esperam mensagens de nível INFO (41 falhas falsas). As opções `-o python_classes`, `-o python_functions` e `--log-level=INFO`, por projeto no `projects.json`, resolvem: os 1.134 casos coletados são exatamente os do `tornado.test.runtests`, que tem só 13 doctests a mais, e a exclusão cai de 8,65% para 0,26%. Os certificados de teste de 1.024 bits das versões antigas (bugs 5 a 15) são recusados pelo OpenSSL 3 da imagem Docker: cerca de 120 falhas por bug, que somem com o nível de segurança 1 (`tool/openssl-seclevel1.cnf`, só no tornado). **No scrapy** o executor real já é o pytest, com o `pytest.ini` do projeto; três ajustes foram necessários (`scrapy-project-pt-br.md`, seção 3): o arquivo do teste do benchmark sai da lista `tests/py3-ignores.txt` do projeto (o resto da lista vale); um teste dentro de `__init__.py` é selecionado pela pasta com `-k`, porque o pytest 5.4 não o seleciona pelo identificador; e um teste cuja execução falhou conta como falhando mesmo quando a finalização também falha (resultado `error` no pytest-json-report). **No fastapi** o executor real é o `scripts/test.sh`, que põe os exemplos do tutorial no `PYTHONPATH` antes do pytest; o mesmo `PYTHONPATH` vai no `projects.json`. Arquivos que os testes deixam na pasta e que mudam a execução seguinte (`./test.db`) são apagados antes de cada execução (`SFL_CLEAN_FILES`) | A coleta por caso depende do pytest-cov. Um executor só, para que os bugs sejam comparáveis (como a regra do Java de usar uma via só) |
| P3 | Versões | As do `requirements.txt` do bug no BugsInPy. Só ajustes inevitáveis, **registrados por bug**: converter a codificação (UTF-16), remover a linha que instala uma segunda cópia do projeto (`-e git+...`), remover pacotes exclusivos do Windows e pacotes que **não instalam** (não compilam ou não existem mais no PyPI, como o `mysql-connector-python==8.0.20` dos bugs 22 a 33 do luigi) e não são necessários para o código do bug; os testes que dependem deles caem na exclusão por ambiente. Dependências de teste que o próprio projeto declara e o BugsInPy omite, quando sem elas a suíte não roda, são **acrescentadas** e registradas (`requirements_adicionados`): `pytest-twisted==1.12` no scrapy, verificado sem efeito nos resultados do scrapy-37. Quando o BugsInPy fixa uma versão fora do intervalo que o próprio projeto declara naquele commit, vale a versão do projeto, **registrada por bug** (`requirements_fixados`): fastapi 9 e 11, `pydantic 0.30` e `starlette 0.12.7` no lugar de `0.32.2` e `0.12.8` (decisão de 2026-11-07; 98 testes quebrados deixam de quebrar). Projeto que não instala em modo editável (fastapi: formato antigo do flit, sem `setup.py`) entra no caminho do venv por um arquivo `.pth`. Quando o pip atual recusa um conflito de versões que a lista do BugsInPy (um `pip freeze` completo) já tinha, a lista é instalada exatamente como está, com `--no-deps` (sanic). Uma versão retirada do PyPI pode vir da tag oficial do repositório dos autores, com a mesma versão (sanic 4 e 5: `requests-async` 0.5.0; decisão de 2026-11-07). Instrumentos de medição acrescentados: pytest-cov, coverage e pytest-json-report, em versões compatíveis com o pytest fixado | Reproduzir o ambiente do benchmark; os ajustes do luigi-3 foram estes |
| P4 | pytest fixado antigo | Bug **excluído** se o pytest fixado for anterior a **3.8** | A coleta precisa do pytest-json-report (exige pytest ≥ 3.8) e do pytest-cov com contexto por teste (≥ 3.6). Atualizar o pytest seria um desvio do benchmark (caso do httpie-1) |
| P5 | Versão do Python | A versão maior.menor do `bug.info`, na imagem Docker mais recente dela (3.7 → 3.7.17; 3.8 → 3.8.20) | A imagem exata da versão de correção nem sempre existe; diferenças de correção não mudaram resultados nos dois bugs validados. **Exceção por bug** (`python_override`): quando a versão do BugsInPy é posterior ao bug e o projeto ainda não a suportava, vale a versão mais nova que o projeto suportava naquela data. Caso único: sanic-5 (novembro de 2018, CI em 3.5–3.7) em Python 3.7; em 3.8, 283 dos 380 testes quebram (decisão de 2026-11-07) |
| P6 | Exclusão de testes | Sai das duas versões o teste que: (a) falha também na versão corrigida, ou (b) tem resultado intermitente em execuções repetidas, ou (c) impede a suíte de terminar. Não pode ser um teste do benchmark (`run_test.sh`). Uma falha extra na versão com bug que se **repete** em execuções seguidas não é excluída: é tratada como outro teste que revela o bug. A fração excluída é **registrada por bug**. **Testes excluídos que executam linhas do gabarito (opção C, decidida por Rodrigo em 2026-10-25):** são excluídos mesmo assim; a lista é registrada por bug e um **cálculo de sensibilidade** refaz o ranking contando-os como aprovados | No luigi-3, a condição "não executa o arquivo do bug" do thefuck-1 era impossível. No luigi-7, testes quebrados por ambiente (servidor, Datadog) executam a linha do bug no `scheduler.py`: a regra estrita (opção A) descartaria boa parte dos 11 bugs do scheduler. A exclusão tira passagens aprovadas da linha do bug e a torna mais suspeita (viés a favor do SFL); a sensibilidade mede esse viés |
| P7 | Montagem do espectro | Contexto por caso de teste (`--cov-context=test`); juntar as fases de cada caso (preparação, execução, finalização); ignorar o contexto vazio (código executado fora de testes); somar as linhas de continuação ao comando; medir só o pacote de produção (`--cov=<pacote>`); configuração própria do coverage (só deixa de fora as pastas de teste, P10), para ignorar as dos projetos e a do CharmFL | Decisões das validações do thefuck-1 e do luigi-3 |
| P8 | Unidade do ranking | **Comando** ("statement"), identificado pela sua primeira linha. As linhas do gabarito são convertidas para a primeira linha do comando que as contém | O coverage.py mede comandos; um comando de várias linhas não pode aparecer duas vezes no ranking. **Decisão de 2026-11-07:** uma linha `else:` ou `finally:` do gabarito, que não é comando, também vai para o comando anterior, mesmo que ele fique no bloco de cima (limitação na seção 7) |
| P9 | Contagens e denominador do EXAM | As quatro contagens (ef, nf, ep, np) por comando, como as do Jaguar2. **EXAM ÷ comandos com ef > 0 no ranking completo**, o mesmo em todas as janelas | Equivale à C6 do Java (linhas com nota > 0) |
| P10 | Arquivos de produção (gabarito e ranking) | Arquivos `.py` dentro do pacote do projeto (`luigi/`, `tornado/`, `scrapy/`, `fastapi/`, `sanic/`), fora de pastas `test`/`tests` (como `tornado/test/`). `setup.py`, documentação e testes ficam fora, também do ranking. Módulos públicos de apoio a testes, como `tornado/testing.py`, são código de produção e ficam | O gabarito é código de produção (B1) |
| P11 | Linhas do gabarito | Linhas `-` do `bug_patch.txt` (o patch do BugsInPy vai da versão com bug para a corrigida; no Defects4J é o contrário), com a numeração da versão com bug. Linhas **em branco ou só de comentário** não entram | Não podem ser ranqueadas: o httpie-2 só tinha um comentário removido |
| P12 | Bug sem linha de gabarito | **Excluído**: "só linhas adicionadas (B2)" ou "só comentários ou linhas em branco" | Extensão da B2 |

## 4. Diferenças em relação ao Java que não viram regra

| Tema | Java (Defects4J) | Python (BugsInPy) |
|---|---|---|
| Âncora | `revision.id.buggy`; a versão executada é isolada (não é um commit) | `buggy_commit_id`. A versão executada **é** esse commit (mais o arquivo de teste da correção), então âncora e código coincidem |
| Numeração do gabarito | O lado buggy do patch do Defects4J pode ter linhas que nunca existiram no histórico | Não existe esse problema: o patch é a diferença real entre dois commits do histórico |
| Testes quebrados por ambiente | O Defects4J já remove | Responsabilidade nossa (P6) |
| Histórico | O commons-csv de 2012 é linear | luigi, tornado e scrapy têm merges de PR; o próprio commit com bug pode ser um merge (luigi-3). A regra A3 (`--first-parent`) faz diferença |
| Dados do inventário | `defects4j query` | `bug.info`, `run_test.sh`, `bug_patch.txt` e `requirements.txt` do BugsInPy, mais a data do commit no clone do projeto |

## 5. Inventário e triagem: formato das tabelas

**Inventário** (`<projeto>-inventory.csv`), uma linha por bug:

| Coluna | Conteúdo |
|---|---|
| projeto, bug | `luigi`, `3` |
| commit_buggy | `buggy_commit_id` |
| data_ancora_utc | Data do commit com bug (committer date), em UTC |
| n_testes_falhando, testes_falhando | Testes do `run_test.sh`, na forma em que o BugsInPy os escreve |
| arquivos_gabarito, linhas_gabarito, n_linhas_gabarito | Como no Java (P10, P11) |
| so_adicao | sim / nao |
| python_version | Do `bug.info` (ex.: `3.8.3`) |
| pytest_fixado | Versão fixada no `requirements.txt` (vazio se não fixada) |
| executor | `pytest` ou `unittest`, conforme o `run_test.sh` |
| status, motivo | `candidato` ou `excluido`, com o motivo |

**Histórico dos arquivos** (`<projeto>-file-history.csv`) e **triagem** (`<projeto>-triage.csv`): **idênticos** aos do Java. O script de triagem do Java (`triage-eligibility.py`) é usado sem alteração.

**Scripts** (pasta `experiments/sfl/inventory/`):

| Etapa | Script | Saída |
|---|---|---|
| 1 | `build-bug-inventory-python.py --project <p> --repo <clone>` | `<p>-inventory.csv`. Confere cada linha do gabarito contra o arquivo real no commit com bug |
| 2a | `collect-file-history.py --project <p> --repo <clone>` | `<p>-file-history.csv`. Usa `--diff-merges=first-parent`, porque os merges de PR entram na linha principal |
| 2b | `triage-eligibility.py --project <p>` (o mesmo do Java) | `<p>-triage.csv` |

## 6. Exemplo: luigi-3

**Inventário.** Âncora `a0f1db01` (17/01/2019 08:23:49 UTC, um commit de merge). Gabarito: `luigi/parameter.py`, linhas 1117 (`except ValueError:`) e 1118 (`return literal_eval(x)`). Teste do benchmark: `test/parameter_test.py::TestSerializeTupleParameter::testSerialize`. pytest fixado 5.4.3.

**Elegibilidade.** Corte da janela de 3 meses: 17/10/2018 08:23:49 UTC. Última modificação real de `parameter.py` na linha principal: 21/11/2018 (56,5 dias antes da âncora) → **elegível**.

**Ranking completo** (coleta do plano B e CharmFL, 2026-10-18): a linha 1117 tem ef = 1 e ep = 5 e fica em 1º pelo Ochiai; a 1118 não é executada pelo teste que falha. As posições por janela serão calculadas no piloto.

## 7. Limitações registradas (além das do Java)

- **Executor diferente do benchmark** nos projetos `unittest` (P2): o pytest pode coletar ou preparar testes de outra forma. A validação por projeto reduz, mas não elimina, o risco.
- **Defeito que some sob cobertura:** um bug cujo teste só falha sem a medição não pode ser localizado e é excluído com o motivo (`excluded_bugs` no `projects.json`). Caso do tornado-3: o teste roda em subprocesso, falha sem cobertura e passa com ela.
- **Commits de documentação em massa (A4):** como comentários contam como modificação real, um commit que só muda cabeçalhos de licença ou docstrings faz todos os arquivos parecerem recentes. No luigi, os bugs 28, 29, 30, 31 e 33 têm rankings que não mudam em nenhuma janela, e a janela de 3 meses deles cobre vários desses commits, de janeiro a março de 2015 (`luigi-project-pt-br.md`, seção 7). A escolher com o orientador se isso é só limitação registrada.
- **Doctests** de módulos de produção ficam fora da coleta (13 no tornado-1): o pytest só roda casos de teste das pastas de teste.
- **Ajustes nas dependências** (P3): pequenos desvios em relação ao ambiente original do benchmark.
- **Testes excluídos** (P6): o espectro perde a informação desses testes. A fração é registrada por bug (0,06% no thefuck-1; cerca de 3% no luigi-3).
- **Sensibilidade da P6 é aproximada:** os testes excluídos são contados como aprovados com as linhas que executaram **até falhar**; num ambiente completo, executariam mais. Arquivos de teste que nem carregam não entram.
- **Docstrings** não são detectadas como comentário (P11). Uma linha de docstring no gabarito vai aparecer como "não ranqueado" (C2), porque é executada na importação, fora de qualquer teste.
- **`else:` e `finally:` no gabarito** (P8): vão para o comando anterior, que pode ficar em outro bloco. O scrapy-22 fica como não ranqueado (C2) por isso: o teste que falha executa o bloco do `else:`, mas não o comando anterior a ele. No luigi-30 e nos scrapy-26 e 40 não há efeito, porque outra linha do gabarito fica à frente.
- **Benchmark com arquivos faltando na versão com bug:** o BugsInPy copia para a versão com bug só o arquivo de teste listado. Um arquivo de dados novo (scrapy-11) ou uma função nova importada pelo teste (scrapy-33) faz o teste falhar sem relação com o defeito. Os dois bugs foram excluídos com o motivo.
- **Listas de testes ignorados do projeto:** o `tests/py3-ignores.txt` do scrapy deixa os bugs de 2015 com suítes de 285 a 721 testes (P2).
- **Dependências opcionais do projeto** (`botocore` e `jmespath` no scrapy) não são acrescentadas: os testes que precisam delas caem na exclusão.
- **Código executado na definição** (P7): o contexto vazio é descartado, então o código que roda quando o módulo de teste é importado fica fora do espectro. Num framework declarativo isso pesa: no fastapi, 7 dos 13 bugs elegíveis ficam não ranqueados (C2), porque declarar rotas e modelos no nível do módulo já executa o código do defeito. Atribuir esse código aos testes do módulo exigiria coletar a cobertura arquivo por arquivo (a discutir com o orientador).
- **Python posterior ao bug** (P5): os bugs de 2015–2016 do luigi e do scrapy rodam em 3.8 (lançado em 2019), o que explica parte da exclusão deles. Só o sanic-5, com 74% da suíte quebrada, teve o Python trocado.
- **Código executado em outros processos** não entra na cobertura sem configuração específica.

## 8. Pendências

- Etapas 1 e 2: rodar os scripts no laboratório (clones em `experiments/sfl/repos/`). Os resultados do ensaio de 2026-10-25 estão na seção 9.
- ~~Etapa 3a: construir e validar a ferramenta (plano B), com o filtro de janelas por arquivo.~~ Feita em 2026-10-25: `experiments/sfl/tool/` (ver o README dela, com as validações).
- Etapa 3: piloto do luigi-3 no laboratório (gerar os resultados oficiais em `experiments/sfl/results/`) e roteiro por bug para os demais.
- Confirmar com o orientador a regra principal de empate (C5), como no Java.

## 9. Resultados do ensaio das etapas 1 e 2 (2026-10-25)

Ensaio feito em clones de 2026-10-25, para validar os scripts. Os números oficiais são os do laboratório.

| Projeto | Bugs | Excluídos no inventário | Candidatos | Elegíveis (3 meses) | Fora da janela de 3 meses (menor janela) |
|---|---|---|---|---|---|
| luigi | 33 | 2 (só adição) | 31 | **24** | 7 (6 m: 5; 9 m: 1; 12 m: 1) |
| tornado | 16 | 4 (só adição) | 12 | **10** | 2 (6 m: 2) |
| scrapy | 40 | 6 (só adição) | 34 | **21** | 13 (6 m: 5; 9 m: 3; 12 m: 1; completa: 4) |
| **Total** | **89** | **12** | **77** | **55 (71%)** | **22** |

Verificações feitas:
- todas as linhas de gabarito dos 77 candidatos conferem, palavra por palavra, com o arquivo no commit com bug;
- em todos os bugs, o commit corrigido é filho direto (primeiro pai) do commit com bug;
- todos os commits do BugsInPy existem nos clones;
- nenhum bug foi excluído pela regra P4 (pytest: 5.4.3 no luigi, 5.4.2 no scrapy, não fixado no tornado);
- o scrapy-4 e o luigi-3 foram conferidos à mão no histórico.

Ponto de atenção, o mesmo do Java: com janelas **por arquivo**, arquivos muito ativos ficam em quase todas as janelas. Exemplo: `luigi/scheduler.py` aparece no patch de 11 bugs do luigi. Nesses casos, o filtro pode remover poucas linhas do ranking, e o efeito na posição do bug tende a ser pequeno.
