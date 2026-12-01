# Handover para a escrita: frente de SFL, lado Python

Documento de passagem para apoiar a escrita da monografia. Resume a frente de SFL em Python até 2026-11-07: decisões, implementação, validações, os resultados dos **5 projetos** (luigi, tornado, scrapy, fastapi e sanic) e as pendências. É autocontido: quem for ajudar na escrita não tem acesso aos arquivos do laboratório.

---

## 0. Instruções para o assistente de escrita

- **Quem escreve:** Rodrigo Leal Reis Morello, responsável pela frente de SFL. O texto é dele: ajude a estruturar, revisar e redigir, sem inventar resultados.
- **Língua e registro:** português do Brasil, registro de monografia de graduação (Projeto de Formatura, Engenharia de Computação, Escola Politécnica da USP, PCS). Frases diretas e termos técnicos definidos na primeira vez em que aparecem.
- **O texto atual** tem Introdução e Aspectos Conceituais. A frente de SFL entra a partir da metodologia.
- **Números:** use só os deste documento. O lado Python está **completo** (5 projetos, 56 bugs analisados). O lado Java está em outra frente de trabalho e ainda não tem resultados aqui. Não generalize para "o trabalho" o que vale só para o Python.
- **Não afirme** que a hipótese foi confirmada ou refutada. Com 56 bugs de 5 projetos, e com as ressalvas da seção 7, o texto descreve o que foi observado. A conclusão depende também do lado Java e da conversa com o orientador (seção 8).
- **Termos:**
  - "commit com bug" para buggy commit;
  - "gabarito" para as linhas reais do defeito (ground truth);
  - "ranking" para a lista ordenada por suspeição;
  - "janela" para a janela temporal;
  - "execução completa" para o ranking sem filtro;
  - "comando" para statement;
  - "não ranqueado" para o bug cujo gabarito não recebe nota (regra C2).

---

## 1. Contexto do trabalho

- **Título:** Avaliação temporal de repositórios de software para tarefas automatizadas de teste e depuração.
- **Grupo C18:** Nicholas Sasaki Ogata, Rodrigo Leal Reis Morello, Vitor Thompson Borges. Orientador: Prof. Dr. Higor Amario de Souza (PCS, Poli-USP), 2026.
- **Problema:** em projetos grandes, ferramentas automáticas de teste e depuração processam muito código. Isso tem custo computacional e de inspeção, e o volume de código favorece falsos positivos.
- **Hipótese geral:** restringir a análise ao código modificado em janelas temporais recentes (3, 6, 9 e 12 meses) reduz o volume analisado sem perda relevante de qualidade.
- **Três frentes**, uma por integrante: localização de defeitos baseada em espectro (SFL), cobertura de testes e teste de mutação. Cada uma é aplicada em Java e em Python. Este documento cobre **SFL em Python**.

### 1.1 A pergunta da frente de SFL

> Se o ranking de SFL for restrito às partes do código modificadas recentemente, o defeito aparece mais acima na lista?

Dois desdobramentos, chamados de H1 e H2 nos documentos do grupo:

| | Pergunta | Medida |
|---|---|---|
| **H1** | O código com defeito costuma ser recente? | Fração dos bugs cujos arquivos do gabarito foram modificados nos 3 meses anteriores ao commit com bug |
| **H2** | Nos bugs em que o defeito é recente, a janela melhora a posição do defeito no ranking? | Posição do defeito e tamanho do ranking, execução completa × cada janela |

### 1.2 O fluxo, combinado com o orientador

Esta é a orientação do Prof. Higor, numa reunião de outubro de 2026:

1. Rodar o SFL **uma vez, com a suíte inteira**, na versão com bug. O commit com bug é o ponto mais recente da história.
2. Com o ranking gerado, aplicar o filtro de cada janela: ficam as partes modificadas na janela e saem as não modificadas.
3. Ver a nova posição do defeito.

Consequência importante para o texto: as notas de suspeição **não mudam** entre janelas. A janela só remove linhas que competem com o defeito. Por isso:
- o defeito só pode subir ou ficar igual;
- o ganho medido é de **esforço de inspeção** (quantas linhas ler até o defeito), e não de tempo de execução do SFL, que roda inteiro de qualquer forma.

**Regra de elegibilidade do orientador:** um bug só entra na comparação se o trecho com defeito estiver presente em **todas** as janelas. Como as janelas são aninhadas (3 ⊂ 6 ⊂ 9 ⊂ 12 meses), isso equivale a estar na janela de 3 meses.

---

## 2. Conceitos usados (para conferir com os Aspectos Conceituais)

- **SFL (spectrum-based fault localization):** usa o resultado de cada caso de teste (passa ou falha) e o que cada um executou (o espectro) para dar uma nota de suspeição a cada elemento do código.
- **Contagens por elemento:**
  - ef: testes que falham e executam o elemento;
  - ep: testes que passam e executam;
  - nf: testes que falham e não executam;
  - np: testes que passam e não executam.
  - F = total de testes que falham; P = total de testes que passam.
- **Fórmulas usadas:**
  ```
  Ochiai    = ef / sqrt(F × (ef + ep))
  Tarantula = (ef / F) / ((ef / F) + (ep / P))
  Jaccard   = ef / (F + ep)
  ```
  Denominador zero dá nota 0. As notas são arredondadas em 12 casas antes de comparar, para não criar empates ou desempates por erro de ponto flutuante.
- **Fórmulas com um só teste falhando:** toda linha suspeita tem ef = 1 e nf = 0, e as três fórmulas dão **a mesma ordem**. Comparar fórmulas só é informativo com 2 ou mais testes falhando.
- **Posição e empates:** elementos com a mesma nota empatam. Cada bug recebe três posições:
  - otimista: o defeito no início do grupo empatado;
  - pessimista: no fim do grupo;
  - média: o meio do grupo.
  A regra principal ainda será escolhida com o orientador. Os resultados abaixo usam a **posição média** quando não dizem outra coisa.
- **EXAM:** posição do defeito ÷ tamanho do ranking. Aqui o denominador é o **ranking completo** (comandos com ef > 0), o mesmo em todas as janelas.
- **Top-n:** se o defeito está entre as n primeiras posições (n = 1, 5, 10, 20, 30).
- **Benchmarks:**
  - Defects4J (Java) e **BugsInPy** (Python) trazem bugs reais reproduzíveis;
  - cada bug tem o commit com bug, o commit corrigido, os testes que revelam o defeito e o patch da correção, de onde sai o gabarito;
  - o BugsInPy tem 17 projetos e 501 bugs.

---

## 3. Metodologia (decisões e justificativas)

As regras foram fechadas em 2026-10-25, primeiro para o Java e depois adaptadas ao Python. As do Java valem nos dois lados; as do Python são extensões. Cada regra tem um identificador (A1, B5, P6…) usado nos documentos do laboratório.

### 3.1 Bloco A: tempo (comum a Java e Python)

| # | Regra | Decisão | Justificativa |
|---|---|---|---|
| A1 | Âncora | **Data do commit com bug** (committer date, não author date), em UTC | É quando a mudança entrou no repositório. A data do autor pode ser meses anterior: no tornado, 20% dos commits têm as duas datas diferentes, 87 deles por mais de 30 dias |
| A2 | Janelas | 3, 6, 9 e 12 **meses de calendário** para trás da âncora, mais a completa. Limites incluídos. Dia inexistente no mês de destino vira o último dia do mês (31/05 − 3 meses = 28 ou 29/02) | "3 meses" no texto significa meses de verdade, não 90 dias |
| A3 | Histórico | `git log --first-parent`, seguindo renomeações | O que vale é a data em que o código entrou na linha principal, e não a do commit dentro de um branch. No tornado, um commit de PR de 13/05 só entrou na linha principal em 22/06 |
| A4 | Modificação real de um arquivo | Conta qualquer mudança de conteúdo, inclusive comentários. Não contam: só permissão, só espaços ou indentação, e arquivo movido ou renomeado sem edição | Separar comentário de código exigiria analisar a linguagem (limitação registrada). Movimentos não contam: um commit que só reorganiza pastas faria todos os arquivos parecerem modificados |

**Granularidade por arquivo** (decisão do grupo, validada em 2026-10-25): fica na janela toda linha do ranking cujo **arquivo** teve modificação real dentro da janela.

A alternativa estudada foi por linha, com `git blame`: a idade de cada linha seria a do último commit que a alterou. Foi descartada porque:
- é mais cara;
- no Defects4J esbarra em linhas que nunca existiram no histórico, porque a versão com bug é sintética.

O preço: um arquivo modificado mantém **todas** as suas linhas, inclusive as antigas, então o filtro é mais grosso.

### 3.2 Bloco B: o bug (comum)

| # | Regra | Decisão |
|---|---|---|
| B1 | Gabarito | Por linha: linhas de produção removidas ou alteradas pela correção, na numeração da versão com bug. Os arquivos do gabarito são os arquivos dessas linhas. Linhas que a correção só **acrescenta** não entram |
| B2 | Bug só com linhas adicionadas | Excluído com motivo registrado: o defeito é uma ausência, e não há linha para ranquear |
| B3 | Data do bug | A modificação real do arquivo do gabarito é procurada no histórico até o commit com bug (a correção, posterior, não conta) |
| B4 | Bug em vários arquivos | Elegível só se **todos** os arquivos do gabarito estiverem na janela de 3 meses |
| B5 | Elegibilidade | Arquivos do gabarito com modificação real na janela de 3 meses (regra do orientador) |

Bugs não elegíveis não são apagados: ficam na tabela de bugs com o motivo. A proporção de elegíveis é o resultado da H1.

### 3.3 Bloco C: ranking e métricas (comum)

| # | Regra | Decisão |
|---|---|---|
| C1 | Posição do bug | A da linha do gabarito mais bem colocada (o desenvolvedor lê de cima para baixo e acha o defeito na primeira linha defeituosa) |
| C2 | Gabarito sem nota | Se nenhuma linha do gabarito tem nota > 0 (o teste que falha não a executa), o bug é registrado como "não ranqueado" e sai da H2: é falha da técnica de SFL, não da janela |
| C4 | Fórmulas | Ochiai, Tarantula e Jaccard, recalculadas pelas contagens, com arredondamento em 12 casas |
| C5 | Empates | Três posições: otimista, média e pessimista |
| C6 | EXAM | Denominador = ranking completo, o mesmo em todas as janelas. Logo, o EXAM só muda se a posição mudar. Não é comparável com artigos que dividem pelo programa inteiro (limitação) |
| C7 | Top-n | 5, 10, 20 e 30, para as três posições |

### 3.4 Bloco P: regras próprias do Python

| # | Regra | Decisão e justificativa |
|---|---|---|
| P1 | Projetos | **luigi** (33 bugs), **tornado** (16), **scrapy** (40), **fastapi** (16) e **sanic** (5) do BugsInPy (decisão de 2026-11-01), aprovados na triagem de repositórios do grupo (≥ 500 testes, commit nos últimos 6 meses). Dos 11 aprovados, o thefuck ficou fora (sem commits há 28 meses) e serviu só para validar o procedimento. Pandas, keras, matplotlib, spacy e ansible ficaram fora pelo custo de ambiente: extensões compiladas, suítes enormes ou dependências antigas. Como a regra roda a suíte inteira várias vezes por bug, com cobertura por teste, o custo seria inviável no prazo (limitação registrada). O httpie foi descartado: projeto jovem demais no bug 5, gabarito só de comentário nos bugs 2 e 3, pytest antigo no 1, exigência de internet no 4. **Os 5 projetos reproduziram** |
| P2 | Executor | **pytest em todos os bugs**, inclusive onde o BugsInPy usa `unittest` (tornado, scrapy). A coleta por caso de teste depende do pytest. Validação por projeto: o teste do benchmark falha na versão com bug e passa na corrigida, e o pytest roda **os mesmos testes do executor real do projeto** (tabela abaixo) |
| P3 | Versões | As do `requirements.txt` do bug, com ajustes **registrados por bug** (tabela abaixo) |
| P4 | pytest antigo | Bug excluído se o pytest fixado for anterior ao 3.8. Nenhum bug caiu nessa regra |
| P5 | Versão do Python | A versão maior.menor do bug, na imagem Docker oficial mais recente dela (3.7 → 3.7.17; 3.8 → 3.8.20). **Exceção única:** sanic-5 em 3.7 (seção 3.4.1) |
| P6 | Exclusão de testes | Detalhada abaixo |
| P7 | Montagem do espectro | Cobertura por caso de teste (`--cov-context=test`) e regras de montagem, detalhadas abaixo |
| P8 | Unidade do ranking | **Comando** (statement), identificado pela primeira linha. As linhas do gabarito são convertidas para o comando que as contém. Uma linha que não é comando vai para o comando anterior. **Decisão de 2026-11-07:** isso vale também para `else:` e `finally:`, mesmo quando o comando anterior está no bloco de cima (custa o scrapy-22, que fica não ranqueado) |
| P9 | Denominador do EXAM | Comandos com ef > 0 na execução completa (equivale à C6) |
| P10 | Produção | Arquivos `.py` do pacote do projeto, fora das pastas de teste |
| P11 | Linhas do gabarito | Linhas "−" do patch do BugsInPy, sem linhas em branco ou só de comentário. No BugsInPy o patch vai da versão com bug para a corrigida; no Defects4J é o contrário |
| P12 | Bug sem linha de gabarito | Excluído (extensão da B2) |

**Executor real de cada projeto (P2):**

| Projeto | Executor real | Ajuste para o pytest rodar o mesmo |
|---|---|---|
| luigi | pytest | variável `LUIGI_CONFIG_PATH`; um teste que trava o processo fica de fora |
| tornado | `tornado.test.runtests` (unittest) | coletar só `TestCase` e log em nível INFO: no tornado-1, os 1.134 casos do pytest são todos do executor real, que só tem 13 doctests a mais |
| scrapy | pytest, pelo `tox.ini`, com o `pytest.ini` do projeto | a lista do projeto de testes a não rodar em Python 3 (`tests/py3-ignores.txt`) vale, menos o arquivo do teste do benchmark |
| fastapi | `scripts/test.sh` | o mesmo `PYTHONPATH` com os exemplos do tutorial; o banco `test.db` que os testes deixam é apagado antes de cada execução |
| sanic | pytest, pelo `tox.ini` | nenhum |

**Ajustes de ambiente (P3), todos registrados por bug.** Princípio geral: quando o BugsInPy contradiz o que o próprio projeto declara naquele commit, vale o projeto.

| Ajuste | Onde | Por quê |
|---|---|---|
| Tirar a linha que instala outra cópia do projeto | todos | É o próprio projeto, que já é instalado a partir da versão exportada |
| Tirar pacotes só de Windows (`pywin32`) | luigi, scrapy, sanic | Não instalam em Linux |
| Tirar pacotes que não existem mais e não são necessários | luigi (`mysql-connector-python==8.0.20`) | Removido do PyPI; os testes que dependem dele caem na exclusão |
| **Acrescentar** dependência de teste que o projeto declara e o BugsInPy omite | scrapy (`pytest-twisted`) | Sem ele, o scrapy-36 não roda nenhum teste. Verificado sem efeito nos bugs já preparados (scrapy-37 idêntico byte a byte) |
| **Trocar versão** fora do intervalo que o projeto declara | fastapi 9 e 11 (`pydantic 0.30`, `starlette 0.12.7`) | Com as versões do BugsInPy, 98 testes (16%) quebram. Decisão de 2026-11-07 |
| Mesma versão, de outra origem | sanic 4 e 5 (`requests-async` 0.5.0 da tag oficial no GitHub) | A versão foi retirada do PyPI. Decisão de 2026-11-07 |
| Instalar a lista exatamente como está (`--no-deps`) | sanic | A lista é um `pip freeze`; o pip atual recusa um conflito que o antigo aceitava |
| Instalar sem build (arquivo `.pth`) | fastapi | O formato antigo do flit não é mais aceito, e não há `setup.py` |

Acrescentados também os instrumentos de medição: pytest-cov, coverage e pytest-json-report.

#### 3.4.1 A exceção da P5: sanic-5

O sanic-5 é de novembro de 2018, quando o sanic testava Python 3.5 a 3.7. O BugsInPy registra 3.8.3 (lançado em outubro de 2019). Em 3.8, o servidor de teste do sanic daquela época cai, e 283 dos 380 testes quebram nas duas versões. Trocar `aiohttp` e `httptools` por versões da época não resolveu; em Python 3.7, com os mesmos pacotes, os testes passam. Decisão (2026-11-07): rodar esse bug em 3.7, a versão mais nova que o projeto suportava naquela data. A exclusão caiu de 74% para 0,53%.

**Regra P6 (exclusão de testes).** Sai da suíte, nas duas versões, o teste que:
- falha também na versão corrigida; ou
- tem resultado intermitente; ou
- impede a suíte de terminar.

Nunca é excluído um teste do benchmark. Uma falha extra na versão com bug que **se repete** em execuções seguidas é mantida como outro teste que revela o bug. A fração excluída é registrada por bug.

Um caso específico precisou de decisão: testes excluídos que executam linhas do gabarito. Foi escolhida a **opção C** (Rodrigo, 2026-10-25):
- esses testes são excluídos mesmo assim;
- a lista deles é registrada por bug;
- um **cálculo de sensibilidade** refaz o ranking contando-os como aprovados.

O motivo: no luigi-7, testes quebrados pelo ambiente (servidor, Datadog) executam a linha do defeito. Uma regra estrita descartaria boa parte dos 11 bugs do arquivo `scheduler.py`. A exclusão tira passagens aprovadas da linha do defeito e a torna mais suspeita, um viés a favor do SFL; a sensibilidade mede esse viés.

**Regra P7 (montagem do espectro):**
- juntar as fases de cada caso de teste (preparação, execução, finalização);
- ignorar o contexto vazio (código executado fora de testes, como na importação). **Essa escolha tem um custo grande, visto na seção 6.1:** é a causa de 11 dos 13 bugs não ranqueados;
- somar as linhas de continuação ao comando;
- medir só o pacote de produção (`--cov=<pacote>`);
- usar sempre uma configuração do coverage **própria**, que só deixa de fora as pastas de teste, porque os projetos e o CharmFL têm configurações que alteram ou anulam a marcação por teste.

### 3.5 Por que não usar o CharmFL (ferramenta de SFL para Python)

O plano original usava o CharmFL. Ele foi avaliado no thefuck-1 e no luigi-3 e **descartado**. Os defeitos encontrados:

| Defeito | Efeito no experimento |
|---|---|
| Junta resultados por nome de teste e descarta testes parametrizados | Casos de teste somem do espectro sem aviso |
| Descarta testes herdados (definidos numa classe base) | No luigi-3, 5 testes aprovados a menos em 13 linhas |
| Atribui ao teste anterior o código de `setUp`/`tearDown` | No luigi-3, 15 linhas com ef = 0 no CharmFL |
| Arredonda as notas em 2 casas | Cria empates falsos, que mudam a posição |
| Não calcula Jaccard e não exporta as contagens | Não permite recalcular nem auditar |
| Seu arquivo `.coveragerc` anula a marcação por teste | Com ele presente, a coleta perde a informação por caso |
| Conflitos de dependência e falhas com arquivos temporários | Exigiu ajustes manuais para rodar |

Por isso foi construída uma ferramenta própria (chamada de plano B nos documentos), que usa pytest-cov com contexto por caso de teste e calcula as contagens e as fórmulas. Ela foi validada contra o CharmFL e contra o Jaguar2 (seção 5).

### 3.6 Etapas do pipeline (iguais às do plano Java)

| Etapa | O que faz | Saída |
|---|---|---|
| 0 | Fixar as regras antes de qualquer resultado | Documento de regras |
| 1 | **Inventário:** para cada bug do BugsInPy, lê os metadados, os testes do benchmark, o patch e as dependências; extrai o gabarito e confere cada linha contra o arquivo real no commit com bug | Uma linha por bug, com motivo de exclusão |
| 2 | **Triagem de elegibilidade** (barata, antes de rodar qualquer teste): histórico dos arquivos do gabarito pela linha principal e menor janela que contém a última modificação real | Elegível ou não, com idade em dias |
| 3 | **Ferramenta e piloto** num bug (luigi-3) | Ranking e posição por janela |
| 4–5 | **Preparação e coleta por bug, em lote** (Docker, 3 bugs em paralelo): exporta as duas versões, monta os ambientes, confere que o teste do benchmark falha na versão com bug e passa na corrigida, roda a suíte nas duas, aplica a P6, coleta a cobertura por caso de teste | Cobertura, resultados dos testes, lista de exclusão |
| 6 | **Ranking e janelas por bug:** espectro, contagens, três fórmulas, três regras de empate, última modificação real de cada arquivo do ranking, filtro de cada janela, posição e EXAM | Resultados por janela × fórmula, mais tabela de auditoria do ranking |
| 7 | **Consolidação** de todos os bugs nas duas tabelas do grupo: bugs (H1) e resultados (H2), mais a de sensibilidade | Três CSV |
| 8 | Replicar para os demais projetos e analisar | Feito para os 5 projetos |

Antes de cada projeto, um ou mais bugs eram rodados numa **cópia descartável**, sem tocar nos arquivos oficiais, para achar problemas de ambiente antes do lote.

---

## 4. Implementação

### 4.1 Ambiente

- **Docker** com as imagens oficiais `python:3.7` (tornado e sanic-5) e `python:3.8` (os demais).
- Volume `sfl-py-work` para os ambientes virtuais e as cópias de cada bug.
- O host é Windows. Docker foi escolhido para ter Linux igual ao do benchmark e ambientes descartáveis por bug.
- O projeto é exportado dos clones locais com `git archive`, sem clonar de novo.
- A versão com bug recebe os arquivos de teste da versão corrigida, como faz o BugsInPy.

### 4.2 Componentes (só biblioteca padrão do Python mais `git`)

| Módulo | Função | Regras |
|---|---|---|
| `build-bug-inventory-python.py` | Inventário (etapa 1) | P3, P4, P10–P12, B1, B2 |
| `collect-file-history.py` | Histórico dos arquivos do gabarito pela linha principal | A1–A4 |
| `triage-eligibility.py` | Triagem (o mesmo script do Java) | B3–B5 |
| `prepare-bug.py` + `projects.json` | Preparação e coleta por bug (etapas 4–5), configuração por projeto e por bug | P2, P3, P5–P7 |
| `collect-coverage.sh` | Execução do pytest com cobertura por caso e exportação para JSON | P7 |
| `sfltool/spectrum.py` | Monta o espectro a partir da cobertura e dos resultados | P7, P8, P10 |
| `sfltool/formulas.py` | Contagens e fórmulas | C4 |
| `sfltool/ranking.py` | Posições otimista, média e pessimista | C5 |
| `sfltool/metrics.py` | Gabarito em comandos, posição do bug, EXAM | C1, C2, C6 |
| `sfltool/windows.py` | Última modificação real por arquivo e janelas de calendário | A1–A4 |
| `run-bug.py` | Junta tudo para um bug (etapa 6), inclusive a sensibilidade | §6 |
| `consolidate-results.py` | Consolidação (etapa 7) | §6 |

O `projects.json` concentra o que muda por projeto ou por bug: pacote, pasta de testes, variáveis de ambiente, opções do pytest, pacotes a remover, acrescentar ou trocar, versão do Python por bug, modo de instalação e bugs excluídos da execução com o motivo. O código da ferramenta é o mesmo para os 5 projetos.

Verificações automáticas a cada execução:
- ef ≤ F e ep ≤ P;
- janelas aninhadas;
- nenhum teste da cobertura fora do relatório de resultados;
- nenhum resultado "erro" no relatório;
- o pacote é importado da versão exportada, e não de outra cópia;
- na sensibilidade, o conjunto de comandos ranqueados não muda.

### 4.3 Problemas encontrados e como foram resolvidos (material para a discussão)

O padrão mais importante: **quase nenhum desses problemas gerava erro.** Na maioria, testes falhavam nas duas versões, a regra P6 os classificava como quebrados pelo ambiente, e a suíte só ficava menor. Eles apareceram ao olhar a causa de cada exclusão, bug por bug.

**Executor e coleta**
- **pytest numa suíte escrita para unittest** (tornado-1): o pytest coletava classes auxiliares `Test*` (57 falhas falsas) e deixava o log em WARNING (41 falhas falsas). Com opções por projeto, a exclusão caiu de 8,65% para 0,26%.
- **Testes dentro do pacote medido** (`tornado/test/`) entrariam no ranking. Corrigido na montagem do espectro (P10); os resultados do luigi saíram idênticos byte a byte.
- **Configurações de cobertura dos projetos** alteram a marcação por teste. Resolvido com configuração própria.
- **Ambiente virtual não ativado** nos testes de linha de comando do luigi: 11 exclusões falsas.
- **Linhas de log capturadas** lidas como nomes de teste (luigi-30 e 33). Corrigido lendo só o resumo final do pytest.
- **Teste do benchmark na lista de testes ignorados do próprio projeto** (scrapy 27, 32 e 35): o teste nunca rodava. O arquivo do benchmark agora sai da lista.
- **Teste dentro de `__init__.py`** (scrapy 26 e 36): o pytest 5.4 não o seleciona pelo identificador. Selecionado pela pasta, com filtro por nome.
- **Teste marcado como "erro" porque a finalização também falhou** (scrapy-24): conta como teste que falha, porque a execução falhou.
- **Estado deixado entre execuções** (fastapi): um exemplo do tutorial grava `test.db` e não apaga; na execução seguinte, um teste falha. O arquivo é apagado antes de cada execução.

**Ambiente**
- **Certificados de teste de 1.024 bits** (tornado, bugs 5 a 15) recusados pelo OpenSSL 3: cerca de 120 falhas falsas por bug. Resolvido com nível de segurança 1. No scrapy o mesmo ajuste não funciona (pyOpenSSL), e de 21 a 25 testes por bug ficam na exclusão.
- **Arquivo de teste que não compila em Python 3.7** (tornado): derrubava o relatório de cobertura. Resolvido deixando as pastas de teste fora da medição.
- **Pacotes removidos do PyPI, versões fora do intervalo do projeto, conflitos de versão, formato de pacote antigo e Python posterior ao bug**: seção 3.4.

**Benchmark**
- **Defeito que some sob cobertura** (tornado-3): o teste roda em subprocesso, falha sem cobertura e passa com ela. Excluído com o motivo.
- **Arquivos faltando na versão com bug** (scrapy-11 e scrapy-33): o BugsInPy copia para a versão com bug só o arquivo de teste. Um arquivo de dados novo (scrapy-11) ou uma função nova importada pelo teste (scrapy-33) faz o teste falhar sem relação com o defeito. Excluídos com o motivo.

---

## 5. Validação da ferramenta

| # | Verificação | Resultado |
|---|---|---|
| 1 | Testes automáticos: exemplo de brinquedo (4 comandos × 3 testes), empates, divisões por zero, montagem do espectro, pastas de teste, sensibilidade, janelas | 28 testes passam |
| 2 | Cálculo das janelas comparado com uma implementação independente (pandas `DateOffset`) | Igual em 115 âncoras × 4 janelas |
| 3 | Fórmulas comparadas com o **Jaguar2** (ferramenta Java), usando as contagens dele no bug Csv-1 do Defects4J | Ochiai idêntico nas 125 linhas; mesma posição do bug (103/105/107) |
| 4 | Espectro comparado com o **CharmFL** no luigi-3 | As 4 linhas mais suspeitas, inclusive a do defeito, idênticas; as diferenças restantes são explicadas pelos defeitos do CharmFL (seção 3.5) |
| 5 | Reprodutibilidade: nova coleta e novo ranking do luigi-3, uma semana depois | Mesmos resultados de teste; arquivos de resultado idênticos byte a byte |
| 6 | Regressão a cada mudança da ferramenta: um bug já pronto rodado de novo numa cópia | Resultados idênticos byte a byte (luigi-7, tornado-12, scrapy-37) |
| 7 | Paralelismo: 3 bugs ao mesmo tempo × 1 sozinho | Mesmas contagens |

---

## 6. Resultados

Os números vêm das tabelas consolidadas da etapa 7. A tabela bug a bug, as causas das exclusões e os comandos para reproduzir cada projeto estão nos documentos de projeto (`<projeto>-project-pt-br.md`).

### 6.1 Funil de bugs (H1)

| Projeto | Bugs | Com gabarito | Elegíveis | % elegíveis | Analisados | Não ranqueados (C2) | Excluídos na execução |
|---|---|---|---|---|---|---|---|
| luigi | 33 | 31 | 24 | 77% | 23 | 1 | 0 |
| tornado | 16 | 12 | 10 | 83% | 8 | 1 | 1 |
| scrapy | 40 | 34 | 21 | 62% | 17 | 2 | 2 |
| fastapi | 16 | 14 | 13 | 93% | 6 | 7 | 0 |
| sanic | 5 | 4 | 4 | 100% | 2 | 2 | 0 |
| **Total** | **110** | **95** | **72** | **76%** | **56** | **13** | **3** |

- **Sem gabarito:** 15 bugs cuja correção só adiciona linhas (B2).
- **Fora da janela de 3 meses:** 23 bugs.
- **Leitura para a H1:** 72 dos 95 candidatos (76%) têm o defeito em arquivos modificados nos 3 meses anteriores ao commit com bug. A proporção vai de 62% (scrapy) a 100% (sanic, com só 4 candidatos).

**Cuidado ao interpretar a H1: idade muito baixa do gabarito.** A idade é o número de dias entre a última modificação real do arquivo do gabarito e o commit com bug.
- 19 dos 72 elegíveis têm idade abaixo de 1 dia; entre os 56 analisados, são 17 (9 no luigi, 2 no tornado, 5 no scrapy, 1 no fastapi).
- Idade zero indica que o próprio commit com bug, ou um imediatamente anterior, modificou o arquivo. Isso depende de como o BugsInPy escolhe o commit com bug e pode inflar a H1. **Ponto a discutir com o orientador antes de escrever conclusões.**

**Por que 13 bugs elegíveis ficam sem ranking:**

| Causa | Bugs | Quantos |
|---|---|---|
| O código do defeito roda **na definição** (importação do módulo de teste, declaração de rotas, modelos, decoradores, dicionários de configuração), e a P7 descarta esse código | luigi-22, tornado-6, scrapy-13, fastapi 2, 5, 8, 9, 11, 13 e 14, sanic-5 | 11 |
| A linha do gabarito é um `else:`, levado pela P8 para o comando anterior, no bloco de cima | scrapy-22 | 1 |
| O teste falha antes de chegar à linha do gabarito; o comportamento cobrado está nas linhas acrescentadas pela correção (B1) | sanic-3 | 1 |

O fastapi concentra o primeiro caso: num framework declarativo, os testes montam o app no nível do módulo, e o código do framework roda nessa hora. 7 dos 13 bugs elegíveis do fastapi se perdem assim. **É o achado metodológico de maior impacto do lado Python** (seção 8).

### 6.2 Características dos 56 bugs analisados

- **Testes que falham (F):** 1 em 33 bugs, 2 em 16 e de 3 a 8 em 7.
- **Testes coletados por bug:** de 285 (scrapy-34) a 2.032 (scrapy-36).
- **Testes excluídos (P6), por projeto:**

| Projeto | Faixa | Mediana | Causa principal |
|---|---|---|---|
| luigi | 2,2% a 18,8% | 3,6% | Testes que dependem de serviços (Hadoop, AWS); 15% a 19% nos bugs de 2015 |
| tornado | 0,26% a 3,17% | 0,34% | SSL e testes isolados |
| scrapy | 0,54% a 20,7% | 8,8% | Código de 2015–2016 em Python 3.8 (`cgi.parse_qs`, `StopIteration` em geradores), certificados fracos, lista de testes ignorados do projeto |
| fastapi | 0% a 0,35% | 0% | Um teste instável |
| sanic | 0% a 0,53% | 0% | — |

### 6.3 Execução completa × janela de 3 meses (Ochiai, posição média, 56 bugs)

| | Completa | 3 meses |
|---|---|---|
| Posição mediana | 8,5 | 7,75 |
| Top-1 | 7 | 7 |
| Top-5 | 24 | 24 |
| Top-10 | 31 | 33 |
| Top-20 | 43 | 43 |
| Top-30 | 43 | 44 |
| EXAM mediano | 9,74% | 9,20% |
| EXAM médio | 17,51% | 16,64% |

**Fórmulas:** diferem em 14 bugs, todos com F ≥ 2. Nesses bugs, o Ochiai fica à frente das outras duas em 10 e atrás em 2: no tornado-4 (Ochiai 8, Tarantula e Jaccard 2) e no fastapi-3 (Ochiai 5,5, Tarantula 2, Jaccard 4,5).

### 6.4 Efeito das janelas (H2)

**Soma dos 56 bugs:**

| Janela | Linhas mantidas | Bugs que sobem (Ochiai, média) | Tarantula e Jaccard (média) | Ochiai, otimista |
|---|---|---|---|---|
| 12 meses | 97,6% | 5 | 5 | 3 |
| 9 meses | 96,6% | 9 | 9 | 7 |
| 6 meses | 93,7% | 11 | 11 | 9 |
| 3 meses | 85,8% | 15 | 16 | 12 |

- Nenhum bug piora; pela construção do método, nenhum pode piorar.
- Na janela de 3 meses, **15 dos 56 bugs (27%) sobem** no Ochiai. Os outros 41 ficam iguais.

**Por projeto (janela de 3 meses, Ochiai, média):**

| | luigi (23) | tornado (8) | scrapy (17) | fastapi (6) | sanic (2) |
|---|---|---|---|---|---|
| Sobem | 6 (26%) | 4 (50%) | 5 (29%) | 0 | 0 |
| Linhas mantidas | 93,6% | 84,6% | 59,2% | 94,6% | 89,6% |
| Maior ganho (posições) | 2 | 51 | 22 | 0 | 0 |

**Os 15 bugs que sobem**, em posições ganhas: tornado-11 (51: 146,5 → 95,5), scrapy-31 (22: 57 → 35), scrapy-37 (9: 34 → 25), tornado-7, tornado-12, scrapy-27 e scrapy-35 (3 cada), scrapy-32 (2,5), luigi-7 e luigi-17 (2 cada), e tornado-15, luigi-10, luigi-11, luigi-19 e luigi-23 (1 cada). O luigi-16 sobe só no Tarantula e no Jaccard.

**Leitura (observação, não conclusão):**
- **O ganho é concentrado.** Em 12 dos 15 bugs que sobem, o ganho é de até 3 posições; só 3 bugs ganham mais que isso (51, 22 e 9).
- **O que favorece o ganho:** módulos grandes e centrais que passam meses sem mudança e são executados por quase todos os testes. Exemplos: `iostream.py` e `stack_context.py` no tornado, `settings/__init__.py` e `http/headers.py` no scrapy.
- **O que limita o ganho:**
  - *arquivos muito ativos* com granularidade por arquivo: no luigi, `scheduler.py` está no gabarito de 11 bugs e é modificado o tempo todo, e a janela remove pouco;
  - *projeto jovem*: no fastapi, quase todo arquivo era modificado a cada poucos meses, e a janela de 6 meses ainda mantém 100% das linhas;
  - *defeito já no topo*: no scrapy, 10 dos 17 bugs já estão entre as 5 primeiras posições, e a janela remove muitas linhas, mas abaixo do bug. O mesmo vale para os 2 do sanic.
- **O scrapy é o projeto em que a janela mais remove** (41% das linhas), mas a proporção de bugs que sobem é parecida com a do luigi.

### 6.5 Sensibilidade à exclusão de testes (P6, opção C)

- Contando os testes excluídos como aprovados, a posição muda em **10 bugs** em alguma combinação de fórmula, janela e regra de empate: luigi 10, 11, 16, 19, 29 e 33; scrapy 25, 27 e 35; tornado-12.
- No Ochiai, posição média, mudam 7 bugs:

| Bug | Completa: principal → sensibilidade | 3 meses: principal → sensibilidade |
|---|---|---|
| luigi-10 | 9 → 10 | 8 → 9 |
| luigi-11 | 87,5 → 88 | 86,5 → 87 |
| luigi-29 | 13 → 14 | 13 → 14 |
| scrapy-25 | 5 → 8,5 | 5 → 8,5 |
| scrapy-35 | 15 → 19 | 12 → 14,5 |
| scrapy-27 | 10,5 → 5 | 7,5 → 5 |
| tornado-12 | 15,5 → 9 | 12,5 → 9 |

- **Em 2 bugs, o ganho da janela desaparece na sensibilidade:** tornado-12 e scrapy-27 (9 → 9 e 5 → 5). Os testes excluídos desfazem os empates à frente do defeito, e a janela deixa de ter o que remover. Ou seja, 2 dos 15 ganhos da seção 6.4 dependem da exclusão de testes.
- O luigi-3, preparado à mão no piloto, não tem essa análise.

---

## 7. Limitações e ameaças à validade

**Do método**
- **Código executado na definição fica fora do espectro** (P7): 11 dos 72 elegíveis (15%) ficam sem ranking por isso, 7 deles no fastapi. Isso tira do experimento justamente os defeitos em código de configuração e declaração.
- **Granularidade por arquivo:** arquivos muito ativos ficam em quase todas as janelas, e o filtro remove pouco. Um bug em arquivo pouco modificado nunca entra na comparação (B5).
- **Comentários contam como modificação real** (A4). No luigi, commits de documentação em massa de janeiro a março de 2015 (cabeçalho de licença, docstrings) provavelmente explicam por que os rankings dos bugs 28, 29, 30, 31 e 33 não mudam em nenhuma janela, e podem favorecer a H1. Só os títulos e os tamanhos desses commits foram conferidos.
- **`else:` e `finally:` no gabarito** (P8): vão para o comando anterior, que pode estar em outro bloco (scrapy-22).
- **Docstrings** não são reconhecidas como comentário.
- **Código executado em outros processos** não entra na cobertura (tornado-3).
- **EXAM** dividido pelo ranking completo, e não pelo programa inteiro (C6): não é comparável diretamente com a literatura que divide pelo programa.
- **Um teste falhando** em 33 dos 56 bugs: nesses, as três fórmulas dão a mesma ordem.

**Do ambiente**
- **Ambiente mais novo que o código:** os bugs de 2015–2016 do luigi e do scrapy rodam em Python 3.8, lançado em 2019, o que explica parte das exclusões de até 20%. Só o sanic-5 teve o Python trocado.
- **Desvios deliberados do BugsInPy** (seção 3.4): pacote acrescentado (scrapy), versões trocadas (fastapi 9 e 11), pacote de um repositório arquivado (sanic 4 e 5), instalação sem resolver dependências (sanic), Python trocado (sanic-5). Todos registrados por bug. O único conferido contra um resultado que já existia (o `pytest-twisted`, no scrapy-37) não mudou nada.
- **Testes excluídos** (P6): o espectro perde a informação deles. A sensibilidade é aproximada, porque os excluídos entram com o que executaram até falhar.
- **Executor diferente do benchmark** (P2): o pytest roda a suíte de forma diferente do `unittest`. A validação por projeto reduz o risco, mas não o elimina. Doctests ficam fora da coleta.

**Do benchmark**
- **Idade zero do gabarito** em 17 dos 56 analisados: possível efeito da seleção do commit com bug pelo BugsInPy (seção 6.1).
- **Bugs com arquivos faltando na versão com bug** (scrapy-11 e 33): defeito do próprio BugsInPy.

**Validade externa**
- 56 bugs de 5 projetos Python, com distribuição desigual (23 do luigi, 2 do sanic). Os projetos de ambiente caro (pandas, keras, matplotlib, spacy, ansible) ficaram de fora.

---

## 8. Situação e pendências (2026-11-07)

| Item | Situação |
|---|---|
| Regras (Java e Python) | Fechadas (versão 1), com as decisões por bug registradas |
| Pipeline Python, etapas 0 a 8 | **Pronto e executado nos 5 projetos** |
| Documentos por projeto | `luigi-`, `tornado-`, `scrapy-`, `fastapi-` e `sanic-project-pt-br.md` |
| luigi-3 | Preparar de novo com o script, para ficar igual aos demais (falta a sensibilidade) |
| Regra de empate principal (C5) | A decidir com o orientador |
| Limite aceitável de testes excluídos (P6) | A decidir com o grupo (chega a 20,7% no scrapy) |
| Código executado na definição (P7) | **A discutir com o orientador:** atribuir esse código aos testes do módulo exigiria coletar a cobertura arquivo por arquivo |
| Idade zero do gabarito e commits de documentação em massa (A4) | A discutir com o orientador antes das conclusões da H1 |
| Alinhamento das tabelas com o lado Java | Em aberto (coluna de situação do bug) |
| Análise por bloco | Não iniciada. Sugestão do orientador: se um bloco de código é sequencial e o erro está nele, todo o bloco tem a mesma nota; avaliar o ranking por bloco |
| Lado Java (Defects4J + Jaguar2 via Maven) | Outra frente de trabalho; ainda sem resultados para este documento |

---

## 9. Estrutura sugerida para o texto

Pensada para o modelo de monografia do PCS (Introdução, Aspectos Conceituais, Tecnologias, Metodologia, Requisitos, Projeto e Implementação, Testes e Avaliação, Considerações Finais). Se o grupo usar outra estrutura, o conteúdo se redistribui da mesma forma.

| Capítulo | O que entra da frente de SFL | Seções deste documento |
|---|---|---|
| Aspectos Conceituais | SFL, contagens, fórmulas, empates, EXAM, Top-n; benchmarks (Defects4J, BugsInPy) | 2 |
| Tecnologias Utilizadas | BugsInPy, pytest, pytest-cov e coverage.py (contexto por teste), Docker, git; CharmFL avaliado e descartado | 3.5, 4.1 |
| Metodologia | Pergunta e H1/H2; fluxo "SFL completo, filtro depois"; regras A, B, C e P com justificativas; seleção de projetos e bugs; executor e ajustes de ambiente por projeto; etapas do pipeline | 1.1, 1.2, 3 |
| Projeto e Implementação | Arquitetura do pipeline, módulos, configuração por projeto, preparação por bug, problemas e soluções | 3.6, 4 |
| Testes e Avaliação | Validação da ferramenta; resultados (funil, posições, janelas, sensibilidade); discussão; ameaças à validade | 5, 6, 7 |
| Considerações Finais | O que se conclui com cautela; trabalhos futuros (código executado na definição, bloco, granularidade por linha) | 7, 8 |

Ordem de escrita sugerida: Metodologia e Projeto e Implementação primeiro, porque estão estáveis. Os resultados do Python também estão fechados; a discussão final depende do lado Java e das conversas com o orientador listadas na seção 8.
