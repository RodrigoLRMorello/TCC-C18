# Experimentos Exploratórios da Extração Temporal

> **Situação:** experimentos 1 a 6 concluídos em 13/09/2026. As decisões
> pendentes estão na Seção 10.
>
> **Natureza:** exploratória. Estes experimentos não fazem parte do pipeline do
> piloto (`tools/temporal-analysis/`) e não substituem as tasks do
> [plano de implementação](temporal-analysis-implementation-plan-pt-br.md).

## 1. Objetivo

Antes de implementar a extração temporal (task T06 do plano de implementação),
estes experimentos verificam, em um repositório real, como o histórico Git se
comporta e se o PyDriller, ferramenta de mineração de repositórios citada na
[especificação](../research/full-specification.md) (Seção 3.3), atende às regras
de construção das janelas definidas na Seção 4.1 da
[proposta do piloto](temporal-analysis-pilot-pt-br.md):

- uso exclusivo da data do committer em UTC;
- percurso da linha principal pelo primeiro pai;
- comparação de commits de merge com o primeiro pai;
- detecção de renomeação e cópia;
- caminhos persistidos com `/`.

O último experimento aplica uma janela temporal à trilha de cobertura, como
primeiro contato com o uso das janelas pelas ferramentas.

---

## 2. Ambiente

| Item | Valor |
|---|---|
| Repositório analisado | [`tornadoweb/tornado`](https://github.com/tornadoweb/tornado), primeira família Python da fila do piloto |
| Commit âncora | `7ed81566532c75a4fb346ed83a94180b4c9d8d23` ("Merge pull request #3716"), `committer_date` `2026-09-13T02:21:04Z` |
| Histórico | Clone completo (não shallow): 5.069 commits, 1.119 merges e um commit raiz (`11de50a8`, de 09/09/2009) |
| Código de produção considerado | Arquivos `.py` em `tornado/`, exceto `tornado/test/` |
| Python | 3.12.10 |
| PyDriller | 2.9 |
| GitPython | 3.1.46 |
| Git | 2.43.0.windows.1 |
| coverage.py | 7.16.1, em ambiente virtual (experimento 6) |
| Sistema operacional | Windows 11 |

Todas as datas deste documento estão em UTC.

---

## 3. Experimento 1: data do autor e data do committer

**Pergunta.** Com que frequência e com que magnitude a data do autor difere da
data do committer?

**Contexto.** Todo commit registra a data em que a mudança foi escrita
(`author_date`) e a data em que o commit foi gravado no histórico na forma atual
(`committer_date`). As duas se separam quando um commit é reaplicado, por
exemplo em rebase, cherry-pick, `--amend` ou aplicação de patch enviado por
outra pessoa.

**Método.** Percorrer todos os commits com o PyDriller e contar aqueles com
`author_date` diferente de `committer_date`. A magnitude das diferenças foi
medida com `git log --format="%at %ct"`.

**Resultados.** 1.036 de 5.069 commits (20,4%) têm datas diferentes:

| Diferença entre as datas | Commits | % dos 1.036 |
|---|---:|---:|
| Menos de 1 hora | 509 | 49% |
| De 1 hora a 1 dia | 206 | 20% |
| De 1 a 30 dias | 234 | 23% |
| De 30 a 90 dias | 41 | 4% |
| Mais de 90 dias | 46 | 4% |

- A maior diferença é de 979 dias, no commit `ec96a68d` ("Move LOCALE_NAMES
  data into a separate file."), escrito em 02/12/2012 e gravado em 08/08/2015.
- Em nenhum commit a data do committer é anterior à data do autor.

**Interpretação.** Metade das diferenças é inferior a uma hora e não afeta
janelas mensais. Porém, 87 commits (1,7% do histórico) têm diferença superior a
30 dias, o suficiente para mover um arquivo entre janelas. Usar a data do autor
classificaria como antigo um código que acabou de entrar no projeto.

**Implicação.** Os dados sustentam a decisão da proposta de usar exclusivamente
a `committer_date` em UTC.

---

## 4. Experimento 2: arquivos modificados por commit

**Pergunta.** Como o PyDriller representa criação, remoção e renomeação de
arquivos, e em que formato devolve os caminhos?

**Método.** Listar `modified_files` dos cinco commits comuns (não merge) mais
recentes e buscar, do commit mais novo para o mais antigo, a criação (`ADD`), a
remoção (`DELETE`) e a renomeação (`RENAME`) mais recentes.

**Resultados.**

| Tipo | Commit | Data | `old_path` | `new_path` |
|---|---|---|---|---|
| `ADD` | `6ee2663a` | 07/08/2026 | `None` | `docs\releases\v6.5.8.rst` |
| `DELETE` | `2d79f51c` | 09/12/2025 | `demos\s3server\s3server.py` | `None` |
| `RENAME` | `69ae0165` | 13/05/2018 | `demos\benchmark\benchmark.py` | `maint\benchmark\benchmark.py` |

- Nos cinco commits comuns mais recentes houve 17 alterações de arquivos, das
  quais apenas 2 em código de produção (`tornado/locale.py` e
  `tornado/web.py`); as demais foram em testes (7), CI e configuração (7) e
  documentação (1).
- O histórico completo tem 26 commits comuns com renomeação; a mais recente é
  de 2018.
- A busca percorreu 1.291 commits em 29,3 segundos, cerca de 44 commits por
  segundo.
- No Windows, o PyDriller devolve os caminhos com `\`.

**Interpretação e implicações.**

1. **Arquivos removidos:** `s3server.py` foi removido dentro da janela de 12
   meses, mas não existe na âncora. Conforme a proposta, não entra em nenhuma
   janela.
2. **Renomeações:** o histórico de um arquivo renomeado fica dividido entre dois
   caminhos, e a extração precisa seguir a linhagem até o nome atual.
3. **Caminhos:** o mesmo arquivo teria nomes diferentes conforme o sistema
   operacional de quem executa, o que impede comparar resultados entre
   máquinas. A extração deve normalizar os caminhos para `/`, como exige a
   Seção 7.1 do plano de implementação.
4. **Classificação de produção:** a extensão `.py` não basta, pois testes e
   arquivos de build também a usam. As raízes de produção precisam ser
   declaradas por projeto (Seção 4.2.2 do plano).
5. **Desempenho:** mantida essa taxa, os 582.796 commits dos 44 repositórios
   aprovados na triagem seriam percorridos em cerca de 3,7 horas. É uma
   estimativa grosseira, baseada apenas no tornado.

---

## 5. Experimento 3: commits de merge

**Pergunta.** O PyDriller informa os arquivos alterados por um commit de merge?
Qual seria o impacto disso nas janelas temporais?

**Contexto.** No tornado, muitas mudanças entram na linha principal por pull
requests. Na linha principal, cada pull request aparece como um commit de merge
com dois pais: o pai 1 é o estado da linha principal antes do merge e o pai 2 é
o último commit da branch do pull request. O que o pull request trouxe para a
linha principal é a diferença entre o pai 1 e o merge.

**Método.**

- **Parte A:** no merge `7ed81566` (PR #3716), comparar o número de arquivos
  informado pelo PyDriller com a saída de `git diff --name-status` entre o merge
  e cada um de seus pais.
- **Parte B:** percorrer a linha principal (`git log --first-parent`) nos 12
  meses anteriores à âncora (corte em 13/09/2025) e montar dois conjuntos de
  arquivos de produção presentes na âncora: (i) comparando cada commit,
  inclusive os merges, com o seu pai 1; (ii) considerando apenas os commits
  comuns, o que equivale a confiar no PyDriller. O PyDriller foi executado sobre
  todos os merges do período para confirmar que não informa arquivos neles.

**Resultados da parte A.**

| Fonte | Arquivos informados |
|---|---:|
| PyDriller (`modified_files`) | 0 |
| Git: pai 1 × merge | 1 (`tornado/test/curl_httpclient_test.py`) |
| Git: pai 2 × merge | 0 |

A comparação com o pai 2 é vazia porque a branch do pull request partiu do pai 1
e a linha principal não mudou até o merge. Assim, o resultado do merge é
idêntico ao último commit do pull request.

**Resultados da parte B.**

| Medida | Valor |
|---|---:|
| Merges na linha principal no período | 55 |
| Merges sem arquivos no PyDriller | 55 |
| Arquivos de produção na janela, comparando merges com o pai 1 | 32 |
| Arquivos de produção na janela, confiando no PyDriller | 9 |
| Arquivos perdidos | 23 (71,9%) |

Exemplo: no período, `tornado/auth.py` foi alterado na linha principal apenas
por merges, o mais recente em 07/08/2026 (`5d4aa8cf`, PR #3706). Confiando no
PyDriller, ele pareceria sem alterações nos últimos 12 meses.

**Interpretação.** O PyDriller 2.9 devolve deliberadamente uma lista vazia de
arquivos para commits de merge, comportamento documentado em seu código-fonte.
Em um percurso pela linha principal, isso torna invisíveis as mudanças trazidas
por pull requests: no tornado, 71,9% dos arquivos de produção da janela de 12
meses seriam perdidos. O erro seria silencioso, sem falha nem aviso, e
produziria janelas artificialmente pequenas, superestimando a redução de custo e
gerando falsos negativos na localização de defeitos.

**Implicação.** Em commits de merge, os arquivos alterados devem ser obtidos
diretamente do Git, comparando o merge com o primeiro pai.

---

## 6. Experimento 4: linha principal e commits de pull requests

**Pergunta.** Percorrer todos os commits, cada um com a sua própria data, produz
as mesmas janelas que percorrer apenas a linha principal com a data em que as
mudanças entraram nela?

**Contexto.** Um commit feito dentro da branch de um pull request carrega a data
em que foi criado na branch, e não a data em que entrou na linha principal. Se o
pull request demorar a ser integrado, um percurso por todos os commits pode
classificar como antiga uma mudança que acabou de entrar no projeto. O percurso
padrão do PyDriller visita todos os commits dessa forma.

**Método.**

- **Parte A:** comparar o total de commits com o número de commits da linha
  principal (`git log --first-parent`).
- **Parte B:** para cada merge da linha principal, listar os commits trazidos
  pelo pull request (`git log pai1..pai2`) e medir a espera entre a data de cada
  commit e a data do merge.
- **Parte C:** para as janelas de 3 e 12 meses, comparar os arquivos de produção
  obtidos (i) pela linha principal, com a data de entrada e o diff contra o pai
  1, e (ii) por todos os commits comuns, cada um com a sua data. Listar os
  commits de pull request criados antes do corte e integrados depois dele.

**Resultados da parte A.** Dos 5.069 commits, 2.829 estão na linha principal e
2.240 (44,2%) existem apenas em branches de pull requests.

**Resultados da parte B.**

| Espera até entrar na linha principal | Commits | % dos 2.240 |
|---|---:|---:|
| Menos de 1 dia | 1.119 | 50% |
| De 1 a 7 dias | 460 | 21% |
| De 7 a 30 dias | 389 | 17% |
| De 30 a 90 dias | 191 | 9% |
| Mais de 90 dias | 81 | 4% |

A maior espera foi de 1.761 dias, quase cinco anos: o commit `e04f1ad1`, criado
em 07/08/2013, entrou na linha principal apenas em 03/06/2018, pelo merge
`25955862` (PR #2411).

**Resultados da parte C.**

| Janela | Corte | Commits de PR que cruzam o corte | Arquivos pela linha principal | Arquivos por todos os commits | Diferença |
|---|---|---:|---:|---:|---:|
| 3 meses | 13/06/2026 | 1 | 9 | 9 | 0 |
| 12 meses | 13/09/2025 | 0 | 32 | 32 | 0 |

O único commit que cruzou o corte de 3 meses, `aac84855`, foi criado em
13/05/2026 e integrado em 22/06/2026 pelo merge `18e15a5e`. Ele alterou
`tornado/locks.py` e `tornado/queues.py`. Pelo percurso por todos os commits,
esses arquivos ficariam fora da janela, mas entraram mesmo assim porque o commit
`fbaeb23c`, de 22/06/2026, também os alterou dentro da janela. Uma análise
complementar mostrou que os 83 commits de pull request integrados nos 12 meses
anteriores à âncora esperaram, em mediana, 0 dias, com máximo de 44 dias.

**Interpretação.** O risco é real: 12,1% dos commits de pull request (272)
esperaram mais de 30 dias para entrar na linha principal, tempo suficiente para
cruzar o corte de uma janela mensal. No tornado, porém, a escolha do percurso não
alterou as janelas na âncora analisada, porque os pull requests recentes foram
integrados rapidamente e o único caso que cruzou o corte foi mascarado por outro
commit. Esse resultado depende do fluxo de trabalho do projeto e não pode ser
generalizado para repositórios com revisões mais longas.

**Implicação.** Manter o percurso pela linha principal com a data de entrada,
como define a proposta. Ele representa corretamente quando o código entrou no
projeto em qualquer fluxo de trabalho e ainda reduz o número de diffs
calculados: 2.828 contra 3.949 no percurso por todos os commits comuns do
tornado. Recomenda-se repetir esta medição em um repositório com revisões mais
longas.

---

## 7. Experimento 5: protótipo das janelas temporais

**Pergunta.** Que fração dos arquivos e das linhas de código de produção cai em
cada janela (3, 6, 9 e 12 meses e `full`)?

**Contexto.** A hipótese do trabalho depende de as janelas deixarem de fora uma
parte relevante do código. Este experimento reúne as decisões dos experimentos
1 a 4 em um protótipo da extração temporal.

**Método.**

- Um único comando
  `git log --first-parent --diff-merges=first-parent --raw --no-abbrev -M50% -C50% --find-copies-harder`,
  executado a partir da âncora, fornece o diff de cada commit da linha principal
  contra o primeiro pai, inclusive nos merges.
- O histórico é percorrido do commit mais novo para o mais antigo, seguindo a
  linhagem de renomeações até o nome do arquivo na âncora. Mudanças apenas de
  permissão são ignoradas; criações e cópias encerram a linhagem.
- Para cada janela, um arquivo de produção entra se tiver modificação elegível
  com `committer_date` entre o corte e a âncora. A evidência é a modificação de
  menor distância pelo primeiro pai. O corte subtrai meses de calendário da data
  da âncora.
- O resultado foi gravado no formato de `temporal-scopes.csv` (Seção 7.3 do
  plano de implementação).

**Resultados.** O protótipo percorreu 2.829 commits em cerca de 1,3 segundo. A
âncora tem 35 arquivos de produção, com 24.886 linhas.

| Janela | Corte | Arquivos | % dos arquivos | Linhas | % das linhas |
|---|---|---:|---:|---:|---:|
| `full` | — | 35 | 100,0% | 24.886 | 100,0% |
| 3 meses | 13/06/2026 02:21:04 | 9 | 25,7% | 10.037 | 40,3% |
| 6 meses | 13/03/2026 02:21:04 | 32 | 91,4% | 24.739 | 99,4% |
| 9 meses | 13/12/2025 02:21:04 | 32 | 91,4% | 24.739 | 99,4% |
| 12 meses | 13/09/2025 02:21:04 | 32 | 91,4% | 24.739 | 99,4% |

- As validações de aninhamento, de janelas não vazias e de diferenciação em
  relação a `full` passaram. As contagens das janelas de 3 e 12 meses coincidem
  com as do experimento 4.
- As 32 evidências da janela de 12 meses são commits de merge.
- Os arquivos da janela de 3 meses têm, em média, 1.115 linhas, contra 711 no
  conjunto de produção. O maior deles é `tornado/web.py`, com 3.807 linhas.
- Um único merge, `31b3d09d` (PR #3599, 20/03/2026), aplicou a ferramenta
  isort, que apenas reordena as linhas de `import`, a 32 arquivos de produção,
  com 203 linhas adicionadas e 266 removidas. Sozinho, ele colocou 19 dos 23
  arquivos que passam a integrar a janela de 6 meses.
- Na janela de 3 meses, `tornado/locale.py` entrou apenas por uma modernização
  automática de sintaxe (pyupgrade, trazida pelo PR #3707), que substituiu 3
  linhas.
- Ficaram fora da janela de 12 meses `tornado/__init__.py` (última alteração em
  16/05/2025), `tornado/_locale_data.py` (28/11/2022) e
  `tornado/platform/__init__.py` (05/07/2011, arquivo vazio).
- O tornado não mantém um arquivo `.git-blame-ignore-revs`, e ignorar espaços
  em branco (`git diff -w`) não altera o diff do isort.

**Interpretação.** No tornado, na âncora analisada, apenas a janela de 3 meses
reduz de forma relevante o código analisado. Ela mantém cerca de um quarto dos
arquivos, mas 40% das linhas, porque os arquivos alterados recentemente estão
entre os maiores. As janelas de 6 a 12 meses praticamente equivalem a `full` por
causa de uma única mudança cosmética em massa.

Commits desse tipo, como formatadores, ordenação de imports e modernização
automática de sintaxe, fazem arquivos sem mudança de comportamento parecerem
recentes e reduzem o poder de redução das janelas. O efeito também depende da
data da âncora: com uma âncora anterior a março de 2026, ou posterior a março de
2027, o resultado seria outro.

**Implicação.** É necessária uma decisão metodológica sobre o tratamento de
commits em massa (Seção 10, recomendação 6). Quanto ao desempenho, a leitura
direta com o Git percorreu 2.829 commits em cerca de 1,3 segundo, enquanto o
PyDriller levou 29,3 segundos para 1.291 commits no experimento 2. As cargas não
são idênticas, mas a diferença de ordem de grandeza reforça a recomendação 5.

---

## 8. Experimento 6: cobertura restrita à janela de 3 meses

**Pergunta.** Na trilha de cobertura: (i) restringir a coleta aos arquivos da
janela reduz o tempo de execução? (ii) a cobertura derivada da execução completa
coincide com a da execução restrita? (iii) o código recente está mais ou menos
coberto que o restante?

**Contexto.** O plano de implementação exige execuções restritas reais e sua
conferência com o resultado derivado da execução completa (task T09). Na
cobertura, a suíte de testes roda inteira em qualquer caso; a restrição define
apenas quais arquivos são instrumentados e coletados.

**Método.**

- Foi usado o coverage.py 7.16.1, com configuração própria: sem medição de
  branches e com caminhos relativos. A configuração do próprio tornado foi
  ignorada, pois ela omite `tornado/platform/` e mede branches.
- A suíte completa (`python -m tornado.test.runtests`) foi executada três vezes
  por rodada: sem cobertura; com cobertura dos 35 arquivos de produção
  (`--source=tornado --omit=tornado/test/*`); e com cobertura restrita aos 9
  arquivos da janela de 3 meses do experimento 5, omitindo os outros 26.
- Para cada arquivo da janela, as linhas executadas e ausentes da execução
  restrita foram comparadas com as da execução completa.
- Foram feitas quatro rodadas completas, na mesma máquina.

**Resultados de tempo.**

| Execução da suíte completa | Rodada 1 | Rodada 2 | Rodada 3 | Rodada 4 |
|---|---:|---:|---:|---:|
| Sem cobertura | 48,2 s | 46,7 s | 54,2 s | 50,4 s |
| Cobertura dos 35 arquivos | 51,1 s | 51,9 s | 59,5 s | 51,9 s |
| Cobertura dos 9 arquivos da janela | 51,0 s | 51,0 s | 58,5 s | 55,2 s |

- Em todas as execuções, os 1.245 testes passaram e 112 foram pulados.
- No Windows, o executor de testes do tornado termina com código de saída 1
  mesmo com todos os testes aprovados, porque registra avisos no log. O
  resultado foi lido do resumo dos testes.
- A cobertura acrescentou de 3% a 11% ao tempo da suíte.
- A diferença entre a execução restrita e a completa variou de cerca de 1
  segundo a menos até 3,3 segundos a mais: na rodada 4, a execução restrita foi
  mais lenta. Essa diferença é menor que a variação entre rodadas; sem
  cobertura, a mesma suíte levou de 46,7 a 54,2 segundos.

**Resultados da comparação entre derivado e restrito.** Os valores foram iguais
nas quatro rodadas:

| Arquivo | Linhas executáveis | Cobertas (derivado) | Cobertas (restrito) |
|---|---:|---:|---:|
| `tornado/auth.py` | 370 | 335 | 335 |
| `tornado/curl_httpclient.py` | 292 | 0 | 0 |
| `tornado/escape.py` | 126 | 113 | 113 |
| `tornado/httputil.py` | 507 | 468 | 468 |
| `tornado/ioloop.py` | 281 | 222 | 222 |
| `tornado/locale.py` | 221 | 183 | 183 |
| `tornado/locks.py` | 152 | 150 | 150 |
| `tornado/queues.py` | 145 | 145 | 145 |
| `tornado/web.py` | 1.460 | 1.318 | 1.318 |
| **Total** | **3.554** | **2.934 (82,6%)** | **2.934 (82,6%)** |

- Os conjuntos de linhas executadas e ausentes coincidiram nos 9 arquivos.
- A leitura dos dados brutos do coverage confirmou que a execução restrita
  rastreou apenas os 9 arquivos da janela. Ou seja, o filtro atuou na coleta, e
  não só no relatório.
- Entre as rodadas, a linha 688 de `tornado/iostream.py`, fora da janela, foi
  executada em uma rodada e não nas outras. É um caminho do laço de eventos que
  depende de temporização.

**Resultados da cobertura do código recente.**

| Conjunto | Com todos os arquivos | Sem os arquivos com 0% |
|---|---:|---:|
| Arquivos da janela de 3 meses | 82,6% | 89,9% |
| Demais arquivos de produção | 83,6% | 86,9% |
| Repositório inteiro | 83,2% | — |

| Arquivo com 0% de cobertura | Linhas executáveis | Na janela? | Motivo |
|---|---:|---|---|
| `tornado/curl_httpclient.py` | 292 | Sim | Módulo opcional `pycurl` não instalado; testes pulados |
| `tornado/platform/caresresolver.py` | 53 | Não | Módulo opcional `pycares` não instalado; testes pulados |
| `tornado/platform/twisted.py` | 21 | Não | Módulo opcional `twisted` não instalado; testes pulados |
| `tornado/autoreload.py` | 145 | Não | Os testes executam o código em subprocessos, que o coverage não mede por padrão |

**Interpretação.**

1. **Tempo:** na cobertura, restringir a janela não reduz o tempo, porque o custo
   está na execução dos testes, que rodam inteiros em qualquer caso. Se houver
   economia de custo com as janelas, ela deve aparecer na trilha de mutação, em
   que a janela reduz o número de mutantes gerados e executados.
2. **Derivado × restrito:** o resultado derivado coincide com o executado, como
   esperado, pois a cobertura de cada arquivo é medida de forma independente.
3. **Código recente:** a comparação muda de sinal conforme o ambiente. Com os
   arquivos zerados, o código recente parece menos coberto; sem eles, parece mais
   coberto. Os zeros vêm de dependências opcionais ausentes e de código executado
   em subprocessos, e não da qualidade dos testes.
4. **Determinismo:** a cobertura não é perfeitamente determinística. Uma linha
   dependente de temporização variou entre rodadas, e uma conferência exata entre
   execuções separadas pode falhar por instabilidade, e não pela restrição.
5. **Duração:** medições únicas não sustentam conclusões sobre diferenças
   pequenas, o que confirma a decisão do plano de tratar a duração como
   informação descritiva.

**Implicações.** Recomendações 7, 8 e 9 da Seção 10.

---

## 9. Limitações do PyDriller 2.9 para as regras do piloto

Além dos experimentos, a inspeção do código-fonte instalado (PyDriller 2.9 e
GitPython 3.1.46) confirmou:

| Regra da proposta (Seção 4.1) | Comportamento do PyDriller 2.9 | Evidência |
|---|---|---|
| Comparar merges com o primeiro pai | `modified_files` vazio em merges | Experimento 3 e código-fonte |
| Percorrer a linha principal pelo primeiro pai | A classe `Repository` não oferece essa opção; o percurso padrão visita todos os commits | Assinatura da classe e experimento 4 |
| Detectar cópias com similaridade de 50%, incluindo fontes não modificadas | Detecta renomeações (`-M`), mas não cópias | Código-fonte do GitPython (`Diffable.diff`) |
| Persistir caminhos com `/` | Caminhos convertidos com `Path`, gerando `\` no Windows | Experimento 2 e código-fonte |

---

## 10. Decisões e recomendações

| # | Recomendação | Base | Situação |
|---|---|---|---|
| 1 | Usar exclusivamente a `committer_date` em UTC | Experimento 1 | Confirma a proposta |
| 2 | Percorrer a linha principal com `git log --first-parent` e, em merges, obter os arquivos por diff contra o primeiro pai | Experimentos 3, 4 e 5 | Confirma a proposta; exige acesso direto ao Git |
| 3 | Normalizar caminhos para `/` | Experimento 2 | Confirma o plano (Seção 7.1) |
| 4 | Declarar raízes de produção por projeto, sem classificar pela extensão | Experimento 2 | Confirma o plano (Seção 4.2.2) |
| 5 | Ler o histórico diretamente com o Git (via `subprocess` ou GitPython) e usar o PyDriller apenas em exploração | Seção 9 e experimento 5 | **Pendente de decisão do grupo**, pois a especificação cita o PyDriller |
| 6 | Definir o tratamento de commits de alteração em massa. Proposta: manter a regra da proposta como medida principal e acrescentar uma análise de sensibilidade que exclui commits que alteram ao menos 50% dos arquivos de produção | Experimento 5 | **Pendente de decisão do grupo e do orientador** |
| 7 | Tratar a trilha de cobertura como medida da cobertura do código recente, e não como fonte de redução de tempo | Experimento 6 | **Pendente de decisão do grupo e do orientador** |
| 8 | Fixar no ambiente as dependências opcionais usadas pelos testes (por exemplo, `pycurl`, `pycares` e `twisted`) e registrar as ausentes, pois elas alteram os resultados de cobertura | Experimento 6 | Complementa o plano (Seções 4.2.2 e 5) |
| 9 | Medir a variação da cobertura entre duas execuções completas antes de invalidar uma condição por diferenças pequenas na conferência exata | Experimento 6 | **Pendente de decisão do grupo**, pois o plano hoje invalida qualquer diferença |

---

## 11. Próximos experimentos

| # | Pergunta | Situação |
|---|---|---|
| 4 | Por que percorrer só a linha principal, e não também os commits das branches dos pull requests? | Concluído (Seção 6) |
| 5 | Que fração dos arquivos de produção cai em cada janela (3, 6, 9 e 12 meses e `full`)? | Concluído (Seção 7) |
| 6 | Na cobertura, a execução restrita reduz o tempo e coincide com o valor derivado? | Concluído (Seção 8) |
| — | O experimento 4 muda de resultado em um repositório com revisões mais longas? | Recomendado |
| — | Como as janelas do experimento 5 variam com outras âncoras ou outros repositórios? | Recomendado |
| — | O experimento 6 muda em Linux, com as dependências opcionais instaladas? | Recomendado |

---

## 12. Uso previsto na monografia

- **Metodologia, mineração do histórico:** justificativa do uso da
  `committer_date` (experimento 1), do tratamento de merges (experimento 3), do
  percurso pela linha principal (experimento 4) e do algoritmo de construção das
  janelas (experimento 5).
- **Resultados preliminares:** proporção de arquivos e de linhas em cada janela
  (experimento 5) e comportamento da cobertura restrita (experimento 6).
- **Ameaças à validade:** limitações das ferramentas de mineração (Seção 9);
  dependência da definição de código de produção; resultado do experimento 4
  restrito a um único repositório; efeito de commits de alteração em massa e
  dependência da data da âncora (experimento 5); dependência do ambiente de
  execução, instabilidade de linhas e variação de tempo (experimento 6).
- **Implementação:** decisões da Seção 10.

---

## 13. Reprodução

Os scripts que produziram os resultados estão em
[`temporal-extraction-experiments/`](temporal-extraction-experiments/), e o
`README.md` dessa pasta traz as instruções de instalação e execução. Eles devem
ser executados sobre um clone completo do tornado, feito fora deste repositório
e posicionado no commit âncora:

```text
git clone https://github.com/tornadoweb/tornado.git
git -C tornado checkout 7ed81566532c75a4fb346ed83a94180b4c9d8d23
```

O experimento 5 gera um CSV no formato de `temporal-scopes.csv`, usado pelo
experimento 6, que guarda logs, dados brutos e relatórios JSON na pasta de
saída indicada. As durações variam entre máquinas e execuções; os demais
resultados devem coincidir com os deste documento.
