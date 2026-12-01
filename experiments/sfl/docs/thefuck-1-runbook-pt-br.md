# Guia técnico: reprodução do thefuck-1 e teste do CharmFL

Sessão de 2026-10-03. Frente de SFL (Rodrigo). Laboratório: `C:\Users\rodmo\Documents\TCC\experiments\sfl\`.

## 1. Resumo

- **Objetivo:** rodar um bug Python real de ponta a ponta, do benchmark até o ranking de SFL, e decidir se usamos uma ferramenta pronta (CharmFL) ou cobertura por teste com código nosso.
- **Bug escolhido:** thefuck, bug 1 do BugsInPy. A regra `pip_unknown_command` usa a regex `([a-z]+)`, que não aceita comandos com `+`, `-` ou números.
- **Reprodução:** o teste do bug falha na versão com bug e passa na versão corrigida. ✅
- **CharmFL v1.9.3:** rodou sem erro, mas deu **score zero para todas as 1.880 linhas**, porque descarta testes parametrizados. ❌
- **Branch experimental do CharmFL:** põe o bug no topo, mas com contagem aproximada (testado só no meu ensaio).
- **Conclusão proposta:** plano B, ou seja, cobertura por caso de teste mais as nossas fórmulas. Um teste de viabilidade confirmou que a coleta por caso funciona (seção 12).

## 2. Glossário rápido

| Termo | Significado |
|---|---|
| `buggy` / `fixed` | Versão com bug / versão corrigida do projeto |
| Ground truth (gabarito) | As linhas que são o bug, tiradas do patch da correção (linhas com `-`) |
| `ef` / `ep` | Quantos testes que **falham** / que **passam** executam a linha |
| `F` / `P` | Total de testes que falham / que passam |
| Teste parametrizado | Uma função de teste executada várias vezes com dados diferentes (`@pytest.mark.parametrize`). Cada execução é um "caso" com nome próprio, com colchetes no final |
| Imagem Docker | O "molde" de um sistema (aqui, Linux com Python 3.7) |
| Contêiner | Uma cópia em execução da imagem, descartável |
| Pasta montada (`-v`) | Pasta do Windows que aparece dentro do contêiner |
| venv | Ambiente Python isolado, com as bibliotecas de um bug |

## 3. Estrutura do laboratório

```
experiments\sfl\
├── BugsInPy\                 catálogo de bugs (clone, só para ler os metadados)
├── CharmFL\                  ferramenta de SFL (clone; usamos só src/main/python/main.py)
├── docs\                     esta documentação
└── bugs\
    └── thefuck-1\
        ├── requirements.txt  requirements do BugsInPy SEM a linha "-e git+...thefuck"
        ├── charmfl-stdout.txt  saída da execução do CharmFL v1.9.3
        ├── buggy\            commit 2ced7a7 + arquivo de teste do commit corrigido
        └── fixed\            commit 444908c
```

Regras dessa estrutura:
- cada bug ganha a sua pasta `bugs/<projeto>-<id>/`;
- nenhuma pasta pode se chamar `test` ou `tests`, porque o CharmFL descarta arquivos com esses nomes no caminho;
- o laboratório não é versionado. O repositório do TCC só recebe código e documentos nossos.

## 4. Fase 1: montar as versões do bug com git (Git Bash)

O BugsInPy tem o script `bugsinpy-checkout`, mas fizemos à mão por quatro motivos:
- o passo principal (trazer o teste da correção) fica visível;
- o "fixed" do script não é um commit;
- o `git clone` do script usaria `autocrlf=true`, que é a configuração da sua máquina;
- a estrutura de pastas fica do nosso jeito.

**Por que `-c core.autocrlf=false` em todo clone:** o Git da sua máquina converte fins de linha para o padrão do Windows (CRLF). Dentro do Linux, isso quebra scripts (`$'\r': command not found`) e pode fazer falhar testes que comparam arquivos. A opção vale só para aquele clone.

```bash
cd ~/Documents/TCC/experiments/sfl
git clone -c core.autocrlf=false https://github.com/soarsmu/BugsInPy.git
cat BugsInPy/projects/thefuck/bugs/1/bug.info        # versão do Python, commits, arquivo de teste
cat BugsInPy/projects/thefuck/bugs/1/bug_patch.txt   # a correção -> ground truth
mkdir -p bugs/thefuck-1
```

**Ficha do bug (`bug.info`):**

| Campo | Valor |
|---|---|
| `python_version` | 3.7.0 |
| `buggy_commit_id` | `2ced7a7f33ae0bec3ffc7a43ce95330bdf6cfcb9` (2020-01-13) |
| `fixed_commit_id` | `444908ce1c17767ef4aaf9e0b4950497914f7f63` (2020-03-01) |
| `test_file` | `tests/rules/test_pip_unknown_command.py` |

**Ground truth:** `thefuck/rules/pip_unknown_command.py`, **linhas 15 e 17**. Para chegar a esses números:
- conte a partir do número do `@@ -12,8`;
- conte as linhas de contexto (espaço) e as de `-`, e pule as de `+`;
- confira se 12 + 8 linhas fecha em 19.

A linha 16 é a continuação do comando da 15 e não entra no gabarito.

**Versão com bug:**
```bash
git clone -c core.autocrlf=false https://github.com/nvbn/thefuck.git bugs/thefuck-1/buggy
cd bugs/thefuck-1/buggy
git checkout 2ced7a7f33ae0bec3ffc7a43ce95330bdf6cfcb9
git checkout 444908ce1c17767ef4aaf9e0b4950497914f7f63 -- tests/rules/test_pip_unknown_command.py
git status          # esperado: HEAD detached at 2ced7a7 + o arquivo de teste modificado
cd ../../..
```

O último `git checkout` (com `--`) é o coração da reprodução. Ele traz **só o arquivo de teste** do commit corrigido. Esse teste novo tem o caso `pip un+install thefuck`, que expõe o bug. O teste antigo só testava `pip instatl` e passava mesmo com o bug.

**Versão corrigida:**
```bash
git clone -c core.autocrlf=false https://github.com/nvbn/thefuck.git bugs/thefuck-1/fixed
cd bugs/thefuck-1/fixed
git checkout 444908ce1c17767ef4aaf9e0b4950497914f7f63
cd ../../..
```

**Verificações feitas:**
- o commit com bug é **pai direto** do corrigido, então fazer o checkout do corrigido equivale ao que o BugsInPy faz;
- comparando `buggy` com `fixed` arquivo por arquivo (sem `.git`), **a única diferença é `pip_unknown_command.py`**.

## 5. Fase 2: ambiente Docker com Python 3.7

**Por que Docker:**
- cada versão de Python vira uma imagem pronta (`python:3.7`, `python:3.8`...), sem instalar nada no Windows;
- é Linux, então não há testes falhando por causa do Windows;
- o mesmo comando serve para todos os bugs.

O Docker Desktop precisa estar aberto ("Engine running").

```bash
docker run --rm python:3.7 python --version     # baixa a imagem (~1 GB, uma vez); esperado: Python 3.7.17
```

**Abrir um contêiner numa versão do bug:**
```bash
MSYS_NO_PATHCONV=1 docker run --rm -it -v "C:/Users/rodmo/Documents/TCC/experiments/sfl:/lab" -w /lab/bugs/thefuck-1/buggy python:3.7 bash
```

| Peça | Função |
|---|---|
| `MSYS_NO_PATHCONV=1` | Impede o Git Bash de trocar `/lab` por `C:/Program Files/Git/lab` |
| `--rm` | Apaga o contêiner ao sair (os arquivos da pasta montada ficam) |
| `-it` | Terminal interativo |
| `-v "C:/...sfl:/lab"` | A pasta `sfl` aparece como `/lab` no Linux |
| `-w ...` | Pasta inicial (troque `buggy` por `fixed` quando for o caso) |

Se aparecer `the input device is not a TTY`, rode o mesmo comando com `winpty` depois do `MSYS_NO_PATHCONV=1`.

**Dentro do contêiner (repita para `buggy` e para `fixed`):**
```bash
ls                                    # tem que listar os arquivos do thefuck (pasta vazia = montagem errada)
python -m venv venv                   # 1–2 min na pasta montada; espere o prompt voltar
source venv/bin/activate              # o prompt ganha (venv); refaça a cada contêiner novo
pip install -r /lab/bugs/thefuck-1/requirements.txt
pip install -e . --no-deps
python -c "import thefuck; print(thefuck.__file__)"   # tem que apontar para a pasta atual
```

**O `requirements.txt` sem a linha do thefuck** foi criado uma vez, dentro do contêiner:
```bash
grep -v '^-e ' /lab/BugsInPy/projects/thefuck/bugs/1/requirements.txt > /lab/bugs/thefuck-1/requirements.txt
```

O original tem a linha `-e git+https://github.com/nvbn/thefuck@2ced7a7...`. Ela baixaria **outra cópia** do thefuck para dentro de `venv/src/`, sempre no commit com bug. Os testes da `fixed` poderiam importar essa cópia com bug, e o CharmFL descartaria tudo por estar dentro de `venv/`. O `pip install -e .` registra a **própria pasta** como o pacote `thefuck`.

**Cuidados:**
- **não rode `git` dentro do contêiner**: o arquivo pertence ao seu usuário do Windows, e lá dentro você é root ("dubious ownership"). Git é sempre no Git Bash;
- o venv é de Linux (`venv/bin/`): não serve para o Windows nem para o VS Code;
- **não atualize o pip** quando ele sugerir. Ignore também os avisos `DEPRECATION`.

## 6. Fase 3: reproduzir o bug

```bash
bash /lab/BugsInPy/projects/thefuck/bugs/1/run_test.sh    # = pytest tests/rules/test_pip_unknown_command.py::test_get_new_command
pytest tests -q                                           # suíte inteira (~7 min na pasta montada)
```

| Execução | `buggy` | `fixed` |
|---|---|---|
| Teste do bug (2 casos) | `1 failed, 1 passed` | `2 passed` |
| Suíte inteira | `2 failed, 1652 passed, 62 skipped` | `1 failed, 1653 passed, 62 skipped` |

**Lendo a falha:**
- o caso `un+install` quebra com `IndexError: list index out of range`;
- o traceback aponta a **linha 16**, porque o `[0]` está na continuação do comando;
- o gabarito continua sendo 15 e 17: o traceback não define o ground truth.

## 7. Fase 4: testes quebrados por ambiente

A segunda falha da `buggy` é `tests/rules/test_go_unknown_command.py::test_get_new_command`, com `FileNotFoundError: 'go'`. A regra do `go` executa o programa `go`, que não existe no contêiner. Como ele **também falha na `fixed`**, a falha não é do bug.

**Por que importa:** para o SFL, todo teste que falha é pista do bug.
- Com esse teste na conta, F passa de 1 para 2, e o Ochiai da linha 15 cai de 0,71 para 0,50.
- As linhas da regra do `go` ganham `ef` sem ter relação com o bug.

**Regra proposta (a confirmar com o grupo):**
1. Teste que falha na `fixed` = quebrado por ambiente.
2. Pode ser excluído das duas versões se:
   - não for o teste do bug;
   - não executar o arquivo do bug;
   - os excluídos forem poucos (limite a definir).
3. Caso contrário, instalar a dependência ou descartar o bug.
4. Registrar sempre o que saiu e por quê.

**Como excluir sem mexer em código:** a variável `PYTEST_ADDOPTS` vale para qualquer pytest rodado naquele terminal, inclusive o que o CharmFL dispara por dentro.
```bash
PYTEST_ADDOPTS="--deselect tests/rules/test_go_unknown_command.py::test_get_new_command" pytest tests/rules/test_go_unknown_command.py -q
# esperado: 2 passed, 1 deselected
```

## 8. Fase 5: CharmFL v1.9.3

**O que é:**
- um plugin do PyCharm (repositório `InteractiveFaultLocalization/CharmFL`, antigo `sed-szeged/CharmFL`);
- o plugin chama o script `src/main/python/main.py`, que usamos direto pela linha de comando;
- o clone no `main` é o commit `8b56a56`, o mesmo da tag v1.9.3.

**Exigências fixas no código do CharmFL:**
- um venv chamado exatamente `venv` na raiz do projeto;
- um `.coveragerc` com `dynamic_context = test_function`;
- testes em `tests/` ou `test/` na raiz;
- `pytest-json-report` instalado no venv.

**No contêiner da `buggy`:**
```bash
source venv/bin/activate
pip install coverage==7.2.7 pytest-json-report==1.5.0 pytest-metadata==1.11.0 pyan3==1.1.1 networkx plotly IPython pandas numpy configparser
pip list | grep -E "^(pytest|coverage|pytest-json-report|pytest-metadata) "   # pytest TEM que continuar 5.4.2
printf '[run]\ndynamic_context = test_function\n' > .coveragerc
export PYTEST_ADDOPTS="--deselect tests/rules/test_go_unknown_command.py::test_get_new_command"
python /lab/CharmFL/src/main/python/main.py -d /lab/bugs/thefuck-1/buggy -fl > /lab/bugs/thefuck-1/charmfl-stdout.txt 2>&1
grep "passed" /lab/bugs/thefuck-1/charmfl-stdout.txt
grep -E "pip_unknown_command.py::(9|15|17) " /lab/bugs/thefuck-1/charmfl-stdout.txt
```

**Cuidados nessa fase:**
- **Fixe as versões** `pytest-json-report==1.5.0` e `pytest-metadata==1.11.0`. Sem isso, o pip troca o pytest 5.4.2 pelo 7.4.4 sem avisar.
- A instalação demora vários minutos na pasta montada, porque o plotly tem uns 15 mil arquivos.
- Arquivos que a execução cria na `buggy`: `.coverage`, `.report.json` e `CharmFL/results.json`.

**Resultado (você rodou, e bateu com o ensaio):**

| Linha | Resultado |
|---|---|
| Testes | `1 failed, 1652 passed, 62 skipped, 1 deselected` |
| 9 (função `match`) | `och 0.0, tar 0.0, wong2 -1.0` → um teste que passa foi contado |
| 15 e 17 (o bug) | `och 0.0, tar 0.0, wong2 0.0` → nenhum teste foi contado |
| Projeto inteiro | 0 de 1.880 linhas com Ochiai > 0 |

**Por que deu zero** (arquivo `faultloc/Spectra.py`, linha 25 do CharmFL):
1. O coverage.py anota a cobertura pelo **nome da função**: `tests.rules.test_pip_unknown_command.test_get_new_command`.
2. O relatório do pytest chama cada **caso** com colchetes: `...test_get_new_command[pip un+install thefuck-...]`.
3. O CharmFL procura no relatório um nome que **termine** com o nome da função. Com colchetes, nunca termina. O teste é descartado e o código só imprime `AAAA...`.
4. O único teste que falha é parametrizado, então toda linha fica com `ef = 0`, e toda fórmula dá 0.

**Números:** 1.442 dos 1.653 casos executados no thefuck (87%) são parametrizados.

**Problema mais fundo:** mesmo com os nomes casando, o `test_function` junta os casos de uma função num só nome, e não dá para saber qual caso executou qual linha.

## 9. Fase 6: branch experimental do CharmFL (só no meu ensaio)

Os autores têm a branch `new_algorithm_for_experiment`, commit `5cf565e` (22/04/2024): "fix: parameterized tests are counted to spectra". Ela não está no `main` nem na tag v1.9.3. Também exige `scipy`.

Para rodar, se um dia quiser:
```bash
git -C ~/Documents/TCC/experiments/sfl/CharmFL checkout new_algorithm_for_experiment   # Git Bash
pip install scipy                                                                       # contêiner
```

**Resultado do ensaio (ambiente descartável, mesmas condições):**
- 10 de 1.880 linhas com Ochiai > 0;
- no topo, as linhas 15, 16, 17 e 19, empatadas com Ochiai 0,71 (o valor que calculamos à mão) e Tarantula 1,0 (arredondado de 0,9994);
- posição do bug: 1 no melhor caso, 2,5 na média (o `tar_rank` do CharmFL) e 4 no pior caso.

**A aproximação:** a branch conta todos os casos da função para toda linha que a função executou.
- O caso que falha (`un+install`) para na linha 15–16.
- Mesmo assim, as linhas 17 e 19 recebem `ef = 1`.
- A linha 19 (`return`) não tem bug e empata com ele: é um falso positivo.
- Com cobertura por caso, o esperado é empate só entre a 15 e a 16 (pior posição: 2). É uma previsão, a confirmar no plano B.

**Correção de entendimento:** nos dados brutos de cobertura do Python 3.7, a linha 16 aparece separada da 15. Os relatórios do coverage agrupam pela primeira linha do comando, mas os dados brutos não. No plano B, vamos agrupar por comando.

### Empates: que posição dar a linhas com o mesmo score

O ranking é a **ordem em que o desenvolvedor inspeciona as linhas**. Quando várias linhas têm exatamente o mesmo score, a ordem entre elas é arbitrária. A **regra de desempate** decide que posição cada uma recebe. O exemplo do esporte ajuda: dois atletas empatados em 2º numa corrida.

| Regra | Posições dos 4 primeiros | Ideia | Em SFL, supõe que o desenvolvedor... |
|---|---|---|---|
| **Competição ("1224")** | 1, **2, 2**, 4 | Os empatados ficam com a **melhor** posição do grupo; a seguinte pula um número | ...olha a linha do bug **primeiro** dentro do empate (otimista) |
| **Pior caso ("1334")** | 1, **3, 3**, 4 | Os empatados ficam com a **pior** posição do grupo | ...olha a linha do bug **por último** (pessimista) |
| **Média** | 1, **2,5, 2,5**, 4 | Os empatados ficam com a **média** das posições que ocupam | ...olha numa ordem aleatória (valor esperado) |

"1224" é só o apelido da regra de competição, por causa da sequência que ela gera.

**No resultado da branch experimental:** as linhas 15, 16, 17 e 19 empatam no topo (Ochiai 0,71) e ocupam as posições 1 a 4. As linhas do bug, 15 e 17, estão no grupo:

| Regra | Posição do bug | EXAM (de 1.880 linhas) |
|---|---|---|
| Competição ("1224") | 1 | 0,05% |
| Média (o `tar_rank` do CharmFL) | 2,5 | 0,13% |
| Pior caso | 4 | 0,21% |

**Por que importa:** com um empate de 50 linhas no topo, a regra de competição põe o bug em 1º (dentro do Top-5) e o pior caso põe em 50º (fora até do Top-30). O mesmo ranking vira "acerto" ou "erro" só pela regra escolhida.

**Por que importa para o TCC:** a janela temporal tira linhas do ranking, e algumas podem estar empatadas com o bug.
- Pelo pior caso: se a janela tira 30 das 50 linhas empatadas, o bug sobe de 50º para 20º, e a melhoria aparece.
- Pela regra de competição: o bug já estava em 1º, então a mesma melhoria fica invisível.

A regra pode esconder ou exagerar o efeito que o TCC quer medir.

**Proposta:** calcular as três posições para cada bug e escolher com o grupo e o Prof. Higor qual é a principal na monografia. A regra de competição foi a sugerida antes desta sessão. Antes de afirmar no texto qual regra a literatura costuma usar, conferir na revisão bibliográfica.

## 10. Armadilhas encontradas

| Armadilha | Sintoma | Solução |
|---|---|---|
| `core.autocrlf=true` no Git da máquina | `$'\r': command not found`, testes falhando à toa | Clonar com `-c core.autocrlf=false` |
| Git Bash converte caminhos | `-w /lab` vira `C:/Program Files/Git/lab` | `MSYS_NO_PATHCONV=1` antes do `docker run` |
| Docker Desktop fechado | `failed to connect to the docker API` | Abrir o Docker Desktop |
| Montagem com caminho errado | Prompt certo, mas `ls` vazio | Conferir o caminho do `-v` |
| Criar o venv na pasta montada | Parece travado | Esperar 1–2 min |
| Linha `-e git+...` no requirements | Testes importam outra cópia; CharmFL ignora `venv/` | Remover a linha e usar `pip install -e . --no-deps` |
| `git` dentro do contêiner | "dubious ownership" | Git só no Git Bash do Windows |
| Teste que depende de programa externo | Falha nas duas versões | Regra de exclusão + `PYTEST_ADDOPTS` |
| Dependências do CharmFL sem versão fixa | pytest 5.4.2 vira 7.4.4 | Fixar `pytest-json-report==1.5.0` e `pytest-metadata==1.11.0` |
| Pasta montada do Windows | Suíte em ~7 min (16 s dentro do contêiner) | Otimizar depois (copiar para dentro do contêiner) |
| Número da linha no traceback | Aponta 16, o gabarito diz 15 | Gabarito usa a numeração da ferramenta de SFL |

## 11. Como repetir com outro bug do BugsInPy

O procedimento é o mesmo. Só mudam estas variáveis, todas lidas do BugsInPy:

| Variável | De onde vem | thefuck-1 |
|---|---|---|
| Projeto e id | sua escolha | `thefuck`, `1` |
| URL do repositório | `projects/<p>/project.info` | `https://github.com/nvbn/thefuck` |
| Versão do Python → imagem Docker | `bug.info` | 3.7.0 → `python:3.7` |
| Commit com bug / corrigido | `bug.info` | `2ced7a7…` / `444908c…` |
| Arquivo(s) de teste | `bug.info` (`test_file`, separados por `;`) | `tests/rules/test_pip_unknown_command.py` |
| Comando do teste | `run_test.sh` | `pytest tests/...::test_get_new_command` |
| Executor | `run_test.sh` | pytest |
| Ground truth | `bug_patch.txt` (linhas `-` em código de produção) | `pip_unknown_command.py` {15, 17} |
| Testes quebrados por ambiente | suíte inteira na `fixed` | `test_go_unknown_command.py::test_get_new_command` |

Ordem: ficha → patch e gabarito → clones e checkouts → verificar pai/filho e diferença entre `buggy` e `fixed` → venv nas duas → teste do bug nas duas → suíte inteira nas duas → regra de exclusão → SFL.

## 12. Plano B: teste de viabilidade e decisões em aberto

A visão geral completa do plano B (o que faz, o diagrama, os módulos, o que é reaproveitado e a estimativa de horas) está no documento "SFL — Plano B: visão geral". Esta seção guarda o teste de viabilidade e as decisões de projeto, para consulta.

### 12.1 Teste de viabilidade (só no meu ensaio, a refazer no laboratório)

**Objetivo:** confirmar que dá para medir a cobertura **por caso de teste**, cada caso parametrizado separado, com as versões do bug (Python 3.7, pytest 5.4.2).

No contêiner da `buggy`, com o venv ativado e o `PYTEST_ADDOPTS` do passo 41:
```bash
pip install pytest-cov==4.1.0 coverage==7.2.7 pytest-json-report==1.5.0 pytest-metadata==1.11.0
pytest tests -q --cov=thefuck --cov-context=test --cov-report= --json-report --json-report-file=outcomes.json -p no:cacheprovider
coverage json --show-contexts -o coverage.json
```

| Peça | O que faz |
|---|---|
| `--cov=thefuck` | Mede a cobertura só do pacote de produção `thefuck` |
| `--cov-context=test` | Marca cada linha com o **caso** que a executou: `<arquivo>::<teste>[<parâmetros>]\|<fase>` |
| `--cov-report=` | Não imprime relatório na tela; só grava o arquivo `.coverage` |
| `--json-report ...` | Grava o resultado (passou ou falhou) de cada caso em `outcomes.json` |
| `coverage json --show-contexts` | Exporta a cobertura para `coverage.json`, com as marcas de cada linha |

O `pytest-cov 4.1.0` é a última versão que aceita Python 3.7. Ele exige pytest ≥ 4.6 e coverage ≥ 5.2.1, então combina com o pytest 5.4.2 do bug.

**Resultado do ensaio:**

| Linha de `pip_unknown_command.py` | Casos marcados | ef / ep |
|---|---|---|
| 15 (bug) | `un+install` (falha) e `instatl` (passa) | 1 / 1 |
| 17 (bug) | só `instatl` | 0 / 1 |
| 19 (`return`) | só `instatl` | 0 / 1 |

O que isso mostra:
- a linha 19, que a branch experimental do CharmFL empatava com o bug, deixa de concorrer, como previsto;
- a suíte inteira com cobertura por caso levou **9 segundos** dentro do contêiner;
- os nomes das marcas batem exatamente com os nomes do `outcomes.json` (o mesmo nome, mais `|fase` no final).

Números do projeto: 194 arquivos, 3.272 comandos, 2.802 executados, dos quais 1.485 foram executados por pelo menos um caso de teste.

### 12.2 Decisões de projeto em aberto

O ensaio mostrou seis pontos em que o código do plano B precisa de uma regra. Cada regra muda quais linhas entram no ranking ou quanto cada teste conta.

**1. Fases de cada caso de teste**
- **Pergunta:** o pytest-cov divide cada caso em três fases: `setup` (preparação, como as *fixtures*), `run` (o teste em si) e `teardown` (limpeza). Uma linha executada só na preparação de um caso conta como executada por ele?
- **No thefuck-1:** a preparação do caso que falha executa a linha 15 de `thefuck/conf.py`. Outras 19 linhas de produção só rodam em preparações. No total, foram 34.057 marcas de `run` e 1.737 de `setup`.
- **Opções:** contar só o `run`, ou juntar as três fases.
- **Proposta:** juntar. Tudo foi executado por causa daquele caso. Se o bug estivesse no código usado na preparação, contar só o `run` o esconderia.

**2. Código executado fora de qualquer teste**
- **Pergunta:** para encontrar os testes, o pytest importa os módulos. Linhas como `import re` e `def get_new_command(command):` rodam nesse momento, sem teste ativo, e recebem uma marca vazia. O que fazer com ela?
- **No thefuck-1:** em `pip_unknown_command.py`, as linhas 1, 2, 3, 6, 7 e 14 só têm a marca vazia. No projeto, 1.317 dos 2.802 comandos executados estão assim (1.426 marcas vazias no total).
- **Opções:** atribuir a marca a todos os testes, o que daria score positivo a toda linha de importação sem relação com o bug; ou ignorar a marca.
- **Proposta:** ignorar. Essas linhas ficam com ef = 0 e ep = 0.

**3. Linhas de continuação**
- **Pergunta:** um comando que ocupa várias linhas aparece no ranking uma vez, ou uma vez por linha?
- **No thefuck-1:** o comando com bug ocupa as linhas 15 e 16. A lista `executed_lines` do coverage.py já traz só a 15, mas as marcas (`contexts`) também trazem a 16, com os mesmos dois casos. São 531 linhas de continuação com marcas no projeto.
- **Opções:** ranquear cada linha física, ou somar as marcas da continuação ao comando.
- **Proposta:** somar ao comando, identificado pela primeira linha. O mesmo comando não aparece duas vezes num empate, e o gabarito {15, 17} usa a mesma numeração do ranking.

**4. Quais linhas entram no ranking e no denominador do EXAM**
- **Pergunta:** o EXAM é a posição do bug dividida pelo número de linhas do ranking. Que linhas contam?
- **No thefuck-1:**

  | Conjunto de linhas | Linhas | EXAM com o bug em 2º |
  |---|---|---|
  | Todos os comandos dos arquivos medidos | 3.272 | 0,06% |
  | Comandos executados, incluindo os só importados | 2.802 | 0,07% |
  | Comandos executados por pelo menos um caso de teste | 1.485 | 0,13% |

- **Proposta:** os executados por pelo menos um caso de teste. As outras linhas têm ef = ep = 0, ficam todas empatadas no fim e só aumentariam o denominador, fazendo o EXAM parecer quase duas vezes melhor do que é. O denominador é sempre o da execução completa (full), também nas janelas (decisão anterior).

**5. Regra de desempate**
- **Pergunta:** que posição dar a linhas com o mesmo score? Ver "Empates" na seção 9.
- **No thefuck-1:** com a branch experimental, o bug fica em 1º, 2,5º ou 4º, conforme a regra.
- **Proposta:** calcular as três posições (competição, média e pior caso) e escolher a principal com o orientador.

**6. Projetos com `unittest`**
- **Pergunta:** tornado, scrapy e black rodam os testes com `python -m unittest`. Usamos o pytest também neles?
- **Por que importa:** a coleta por caso depende do pytest-cov. O pytest roda testes de `unittest`, mas alguns projetos preparam o ambiente no próprio executor, e trocar de executor pode mudar o resultado dos testes.
- **Opções:** pytest em todos os projetos, ou o executor nativo com outro adaptador.
- **Proposta:** pytest em todos. Para cada projeto, conferir se a `buggy` e a `fixed` dão o mesmo resultado que o comando oficial do BugsInPy. Se não derem, escrever o adaptador nativo.

### 12.3 Java: testar o Jaguar primeiro

O Jaguar **ainda não foi testado**. No Java, a ordem é a mesma do Python:
1. testar o Jaguar no Csv-1 (Defects4J), verificando se o ranking acha o bug e se descarta ou aproxima casos de teste, como aconteceu com o CharmFL;
2. se funcionar, o adaptador Java só converte a saída dele para o formato comum;
3. a cobertura por teste (GZoltar, ou JaCoCo teste a teste) só entra se ele falhar.

## 13. Pendências

- Decisões do grupo e do Prof. Higor:
  - plano B;
  - limite de exclusão de testes;
  - pipeline único pelo pytest;
  - regra de desempate (competição, média ou pior caso; ver seção 9);
  - agrupamento de linhas por comando;
  - fases de cada caso, marca vazia e denominador do EXAM (seção 12.2).
- Refazer no laboratório o teste de viabilidade do plano B (seção 12.1) e anotar no roteiro.
- Código das contagens, das fórmulas, do ranking e das métricas, validado no exemplo de brinquedo.
- Testar o Jaguar no Csv-1 antes de decidir o lado Java.
- Documentos para o grupo: "SFL — achados do thefuck-1" e "SFL — Plano B: visão geral".
