# Handover: escrita da seção de resultados da trilha de SFL

Este documento serve para um assistente (Claude Chat) ajudar a escrever a seção de resultados da trilha de **localização de defeitos baseada em espectro (SFL)**, no capítulo 5 ("Resultados e Discussões") da monografia. Ele é autocontido: traz o contexto, as definições, todos os números, as figuras e as tabelas já geradas, e os cuidados de interpretação.

**Anexos que devem acompanhar este arquivo na conversa:**
- as 4 figuras em PNG (`figures/figura-a-...png` a `figura-d-...png`), para o assistente vê-las;
- `tables/tabela-h-bugs-java.csv` e `tables/tabela-h-bugs-python.csv` (resultados bug a bug), se a discussão precisar citar bugs individuais;
- opcionalmente, o PDF atual da monografia, para o assistente seguir o estilo dos capítulos 3 e 4.

---

## 1. Regras para o assistente

1. **Use só os números deste documento e dos anexos.** Não estime, não arredonde de outro jeito e não invente valores. Se faltar um número, diga que falta.
2. **Não some Java com Python.** A unidade do ranking difere: em Java é a linha (por classe) e em Python é o comando. Por isso as posições não são comparáveis em valor absoluto (§3.5.6 da monografia). Compare tendências, não valores.
3. **O custo medido é o esforço de inspeção**: quantos elementos do ranking o desenvolvedor examina até achar o defeito. O tempo de execução da ferramenta **não** foi comparado, porque a SFL roda uma única vez por bug, com a suíte completa (§3.5.1).
4. **Condição padrão:** fórmula Ochiai e posição média (a regra de empate C5). As outras fórmulas e regras de empate aparecem só nas tabelas E e G.
5. **Não reexplique a metodologia.** As regras (Quadros 2 a 6) e o fluxo já estão no capítulo 3 (§3.5) e o desenvolvimento está no capítulo 4 (§4.4). Os resultados citam as regras pelo identificador: A4, A5, B2, C2, P6, P7 etc.
6. **Estilo da monografia:** português formal e impessoal ("observa-se", "nota-se"), terceira pessoa, conectivos como "Dessa forma", "Além disso", "Junto a isso". Toda tabela, quadro e figura é citada no texto antes de aparecer e leva "Fonte: Elaborado pelos autores."
7. **Use os termos do texto:** execução completa, janela (de 3, 6, 9 e 12 meses), âncora, gabarito, candidatos, elegíveis, analisados, não ranqueado, fração mantida do ranking, posição do defeito, EXAM, top-n.

---

## 2. Contexto mínimo

- **TCC:** "Avaliação temporal de repositórios de software para tarefas de teste e depuração automatizadas" (Poli-USP, PCS, 2026). O trabalho tem três trilhas: cobertura, mutação e SFL. Esta seção trata só da SFL.
- **Hipótese geral:** restringir a análise ao código modificado recentemente reduz o custo sem perda relevante de qualidade.
- **Na SFL:** para cada bug real, roda-se a SFL uma vez sobre a versão com bug, com a suíte completa. Isso produz o ranking da execução completa, R. Depois o ranking é filtrado: ficam só os elementos cujo **arquivo** teve modificação real nos últimos m meses antes do commit com bug (m = 3, 6, 9, 12), o que produz R_m. As notas não mudam; a janela só remove competidores. Por isso **o defeito só pode subir ou ficar na mesma posição**.
- **Ferramentas:** Java usa Jaguar2 (via Maven) sobre o Defects4J 3.0.1. Python usa um instrumento próprio (pytest-cov com contexto por teste) sobre o BugsInPy. A CharmFL foi descartada (§4.4).
- **Perguntas:**
  - **H1 (inclusão):** o código com defeito costuma ser recente? A medida é a fração de candidatos cujos arquivos do gabarito tiveram modificação real na janela de 3 meses (os elegíveis).
  - **H2 (redução):** nos bugs em que o defeito é recente, a janela melhora a posição do defeito? A H2 é medida só nos bugs **analisados**: elegíveis em 3 meses, reproduzidos e com ranking. Como as janelas são aninhadas, o gabarito desses bugs está presente em todas as janelas.
- As duas perguntas devem ser lidas juntas. **O custo da janela aparece só na H1**, na forma de defeitos deixados de fora. **O ganho aparece só na H2.**

---

## 3. Figuras e tabelas disponíveis

Todas são geradas por `experiments/sfl/results-chapter/make-figures-tables.py`. As tabelas `.tex` já têm `\caption` e `\label`. As figuras ainda não têm label: os sugeridos abaixo são só sugestão.

| Item | Label | Conteúdo | Uso |
|---|---|---|---|
| Tabela A | `tab:sfl-funil` | Funil de seleção por projeto | 5.x.1 e H1 |
| Quadro B | `qua:sfl-c2` | Causas dos não ranqueados (C2) | 5.x.1 |
| Figura A | `fig:sfl-inclusao` (sugerido) | Curva de inclusão | H1 |
| Figura B | `fig:sfl-idade` (sugerido) | Distribuição acumulada da idade do gabarito | H1 |
| Tabela C | `tab:sfl-h2-janelas` | Indicadores da H2 por janela | H2 |
| Tabela D | `tab:sfl-h2-projetos` | H2 por projeto, janela de 3 meses | H2 |
| Figura C | `fig:sfl-dispersao` (sugerido) | Posição completa × posição em 3 meses | H2 |
| Figura D | `fig:sfl-compromisso` (sugerido) | Inclusão, bugs que sobem e ranking mantido por janela | H1 + H2 |
| Tabela E | `tab:sfl-formulas` | Fórmulas nos bugs com NF ≥ 2 | Fórmulas |
| Tabela F | `tab:sfl-sensibilidade` | Sensibilidade à regra P6 (Python) | Validade |
| Quadro C | `qua:sfl-casos` | Casos ilustrativos | Discussão |
| Tabela G | `tab:sfl-empates` | Três regras de empate | Apêndice |
| Tabelas H | `tab:sfl-bugs-java`, `tab:sfl-bugs-python` | Resultados bug a bug | Apêndice |

**Estrutura sugerida para a seção** (a numeração 5.x depende de como o grupo organizar o capítulo):
1. **5.x.1 Do benchmark ao conjunto analisado:** Tabela A e Quadro B.
2. **5.x.2 H1, inclusão:** Figuras A e B, mais a coluna "% eleg." da Tabela A.
3. **5.x.3 H2, redução:** Tabelas C e D, Figura C.
4. **5.x.4 Inclusão e redução em conjunto:** Figura D.
5. **5.x.5 Fórmulas, empates e sensibilidade:** Tabelas E e F; a Tabela G vai para o apêndice.
6. **5.x.6 Discussão:** Quadro C, ligação com as ameaças da §3.5.7 e resposta às duas perguntas.

---

## 4. Números

### 4.1 Funil de seleção (Tabela A)

| Projeto | Bugs | B2 | A5 | Candidatos | Elegíveis | % eleg. | Excl. exec. | C2 | Analisados |
|---|---|---|---|---|---|---|---|---|---|
| Csv | 16 | 7 | 0 | 9 | 8 | 89% | 0 | 2 | 6 |
| Codec | 18 | 2 | 0 | 16 | 7 | 44% | 0 | 1 | 6 |
| Compress | 47 | 12 | 0 | 35 | 27 | 77% | 0 | 2 | 25 |
| Jsoup | 93 | 32 | 12 | 49 | 26 | 53% | 0 | 3 | 23 |
| Gson | 18 | 8 | 0 | 10 | 6 | 60% | 0 | 1 | 5 |
| JacksonCore | 26 | 10 | 0 | 16 | 11 | 69% | 1 | 2 | 8 |
| JacksonDatabind | 110 | 39 | 0 | 71 | 32 | 45% | 0 | 3 | 29 |
| JacksonXml | 6 | 1 | 0 | 5 | 1 | 20% | 0 | 0 | 1 |
| **Total Java** | **334** | **111** | **12** | **211** | **118** | **55,9%** | **1** | **14** | **103** |
| luigi | 33 | 2 | 0 | 31 | 24 | 77% | 0 | 1 | 23 |
| tornado | 16 | 4 | 0 | 12 | 10 | 83% | 1 | 1 | 8 |
| scrapy | 40 | 6 | 0 | 34 | 21 | 62% | 2 | 2 | 17 |
| fastapi | 16 | 2 | 0 | 14 | 13 | 93% | 0 | 7 | 6 |
| sanic | 5 | 1 | 0 | 4 | 4 | 100% | 0 | 2 | 2 |
| **Total Python** | **110** | **15** | **0** | **95** | **72** | **75,8%** | **3** | **13** | **56** |

O que cada coluna conta:
- **B2:** a correção só adiciona linhas, então não há gabarito a ranquear. São 111 de 334 bugs em Java (33%) e 15 de 110 em Python (14%).
- **A5:** bug cujo commit cai numa reescrita do histórico. Só acontece no Jsoup.
- **Excl. exec.:** bugs que não se reproduzem no ambiente de coleta.
  - JacksonCore-25: o teste só falha sozinho ou na ordem do Defects4J.
  - tornado-3: o teste roda em subprocesso e passa sob cobertura.
  - scrapy-11: falta na versão com bug um arquivo de dados que a correção adicionou.
  - scrapy-33: o arquivo de teste da correção importa uma função que não existe na versão com bug.
- **C2:** bugs elegíveis em que nenhum elemento do gabarito recebe nota positiva. São 14 de 118 elegíveis em Java (11,9%) e 13 de 72 em Python (18,1%).
- O Time (Defects4J) foi retirado por prazo antes de qualquer etapa, o que já está registrado na §3.5.3.

### 4.2 Causas dos não ranqueados (Quadro B)

| Linguagem | Causa | Bugs | n |
|---|---|---|---|
| Java | Linha que lança exceção ou bloco que termina em exceção: o JaCoCo não marca a linha como executada | Csv-4, Compress-12, Compress-32, JacksonCore-1, JacksonDatabind-66, Jsoup-89 | 6 |
| | Inicializador estático ou campo estático, executado na carga da classe e não pelo teste | Csv-12, Codec-16, Jsoup-25 | 3 |
| | Linha sem código executável (declaração de classe, `else {`) | JacksonDatabind-26, Jsoup-74 | 2 |
| | Correção quase só de adição: a regra B1 escolhe como gabarito linhas que o teste que falha não executa | JacksonCore-2, JacksonDatabind-81 | 2 |
| | Gabarito formado só por linha em branco (artefato do patch) | Gson-1 | 1 |
| Python | Código executado na definição (importação, rotas, modelos, decoradores), descartado pela regra P7 | luigi-22, tornado-6, scrapy-13, fastapi-2, 5, 8, 9, 11, 13, 14, sanic-5 | 11 |
| | Linha `else:` associada ao comando anterior (P8), em outro bloco | scrapy-22 | 1 |
| | Gabarito em um ramo que o teste que falha não alcança (a falha ocorre antes) | sanic-3 | 1 |

**Leitura:** o C2 é uma limitação da técnica ou da instrumentação, não da janela. No fastapi, 7 dos 13 elegíveis ficam sem ranking, porque o defeito está em código de declaração (rotas, modelos), que roda na importação.

### 4.3 H1: inclusão (Figuras A e B)

**Curva de inclusão** (fração dos candidatos cujo gabarito está contido na janela):

| Janela | 3 meses | 6 meses | 9 meses | 12 meses |
|---|---|---|---|---|
| Java (211 candidatos) | 55,9% (118) | 71,1% (150) | 81,5% (172) | 87,2% (184) |
| Python (95 candidatos) | 75,8% (72) | 89,5% (85) | 93,7% (89) | 95,8% (91) |

Os demais candidatos (27 em Java e 4 em Python) têm gabarito sem modificação real nos 12 meses anteriores.

**Idade do gabarito** (dias entre a última modificação real do arquivo do gabarito mais antigo e a âncora):

| | Java | Python |
|---|---|---|
| Mediana entre os candidatos | 63,7 dias | 26,1 dias |
| Mediana entre os elegíveis | 9,5 dias | 13,5 dias |
| Menor idade entre os não elegíveis | 96,8 dias | 93,4 dias |
| Mediana entre os não elegíveis | 234,3 dias | 169,4 dias |
| Candidatos com idade < 1 dia | 31 de 211 (14,7%) | 19 de 95 (20,0%) |
| Candidatos com idade exatamente 0 | 22 | 14 |
| Candidatos com idade < 7 dias | 49 | 29 |
| Candidatos com idade > 24 meses | 8 | 1 |

Por projeto, a taxa de elegíveis vai de 20% (JacksonXml, com 1 de 5) a 89% (Csv) em Java e de 62% (scrapy) a 100% (sanic) em Python.

**Cuidados na leitura da H1:**
- **Idade zero.** Os 31 bugs Java e os 19 bugs Python com idade menor que 1 dia são todos elegíveis. Eles vêm da forma como os benchmarks definem o commit com bug: no BugsInPy, é o pai direto da correção; no Defects4J, a versão executada é obtida desfazendo a correção. Por isso o arquivo do gabarito costuma ter sido modificado pelo próprio commit com bug ou pelo anterior. Isso **pode inflar a H1** (ameaça já registrada na §3.5.7).
- **Comentários contam (A4).** Um commit só de documentação mantém o arquivo na janela. O Gson-3 só é elegível por uma correção de digitação no Javadoc. No luigi, commits de documentação em massa de 2015 (cabeçalhos de licença e docstrings em dezenas de arquivos) tornam arquivos inteiros "recentes".
- **Granularidade por arquivo.** Basta uma modificação em qualquer ponto do arquivo, então "recente" significa "arquivo tocado recentemente", e não "linha recente".
- **B2 exclui os defeitos de omissão:** um terço dos bugs Java. A H1 vale para defeitos com linha a ranquear.
- **A curva é calculada sobre os candidatos.** A H2, por outro lado, só usa os elegíveis em 3 meses (ver 4.6).

### 4.4 H2: redução por janela (Tabela C)

| Indicador | Completa | 12 meses | 9 meses | 6 meses | 3 meses |
|---|---|---|---|---|---|
| **Java (103 bugs analisados)** | | | | | |
| Elementos no ranking (soma) | 76.998 | 71.554 | 68.085 | 61.289 | 49.187 |
| Fração mantida, soma | 100,0% | 92,9% | 88,4% | 79,6% | 63,9% |
| Fração mantida, mediana por bug | 100,0% | 97,0% | 94,9% | 91,9% | 76,2% |
| Bugs em que o defeito sobe | – | 21 | 25 | 30 | 40 |
| Subida mediana entre os que sobem (posições) | – | 8 | 7 | 8,25 | 9,75 |
| Posição mediana | 14,5 | 13 | 12,5 | 12,5 | 11 |
| EXAM mediano | 4,2% | 3,9% | 3,9% | 3,6% | 3,6% |
| Top-5 (bugs) | 31 | 32 | 32 | 34 | 37 |
| Top-10 | 46 | 47 | 47 | 48 | 50 |
| Top-20 | 61 | 62 | 62 | 64 | 65 |
| Top-30 | 71 | 71 | 73 | 74 | 75 |
| **Python (56 bugs analisados)** | | | | | |
| Elementos no ranking (soma) | 17.977 | 17.543 | 17.371 | 16.840 | 15.431 |
| Fração mantida, soma | 100,0% | 97,6% | 96,6% | 93,7% | 85,8% |
| Fração mantida, mediana por bug | 100,0% | 100,0% | 100,0% | 99,6% | 90,3% |
| Bugs em que o defeito sobe | – | 5 | 9 | 11 | 15 |
| Subida mediana entre os que sobem (posições) | – | 2,5 | 2 | 2 | 2,5 |
| Posição mediana | 8,5 | 8,5 | 8 | 8 | 7,75 |
| EXAM mediano | 9,7% | 9,7% | 9,5% | 9,5% | 9,2% |
| Top-5 (bugs) | 24 | 24 | 24 | 24 | 24 |
| Top-10 | 31 | 31 | 31 | 31 | 33 |
| Top-20 | 43 | 43 | 43 | 43 | 43 |
| Top-30 | 43 | 44 | 44 | 44 | 44 |

Top-n é o número de bugs com posição média ≤ n. O EXAM usa sempre |R| da execução completa como denominador (C6).

**Números complementares da janela de 3 meses:**

| | Java | Python |
|---|---|---|
| Bugs em que a janela não remove nenhum elemento | 22 de 103 | 16 de 56 |
| Bugs em que a janela remove elementos, mas o defeito não sobe (só sai quem estava abaixo dele) | 41 | 25 |
| Bugs em que o defeito sobe | 40 | 15 |
| Subida relativa mediana entre os que sobem | 40% da posição | 16% da posição |
| Fração mantida mediana: bugs que sobem × bugs que não sobem | 65% × 89% | 78% × 97% |
| Bugs que entram no top-1 / top-5 / top-10 / top-20 só com a janela | 2 / 6 / 4 / 4 | 0 / 0 / 2 / 0 |
| Tamanho de R na execução completa (mediana; mín.–máx.) | 507 (6–3.191) | 116 (2–1.873) |
| Bugs já em 1º lugar na execução completa | 10 | 7 |

**Maiores subidas em 3 meses (Ochiai, posição média; ranking completo → R3):**

| Java | Posição | Ranking |
|---|---|---|
| JacksonDatabind-73 | 2.023 → 782 | 2.770 → 1.183 |
| Jsoup-51 | 311,5 → 84 | 578 → 224 |
| JacksonDatabind-33 | 318,5 → 123,5 | 951 → 487 |
| JacksonDatabind-12 | 214 → 36 | 2.097 → 92 |
| Jsoup-45 | 209,5 → 61,5 | 741 → 328 |
| JacksonDatabind-22 | 117 → 62 | 1.022 → 771 |
| JacksonDatabind-83 | 82 → 30 | 1.572 → 658 |

| Python | Posição | Ranking |
|---|---|---|
| tornado-11 | 146,5 → 95,5 | 1.347 → 864 |
| scrapy-31 | 57 → 35 | 141 → 88 |
| scrapy-37 | 34 → 25 | 66 → 36 |
| scrapy-27 | 10,5 → 7,5 | 268 → 121 |
| scrapy-35 | 15 → 12 | 57 → 16 |
| tornado-7 | 10,5 → 7,5 | 299 → 175 |

### 4.5 H2 por projeto, janela de 3 meses (Tabela D)

| Projeto | Analisados | Sobem | \|R\| (soma) | % de \|R\| | Mantido | Pos. completa | Pos. 3 meses |
|---|---|---|---|---|---|---|---|
| Csv | 6 | 1 | 632 | 0,8% | 83,7% | 14,5 | 13 |
| Codec | 6 | 2 | 348 | 0,5% | 88,5% | 13,5 | 13,5 |
| Compress | 25 | 4 | 5.332 | 6,9% | 86,2% | 21,5 | 11 |
| Jsoup | 23 | 9 | 16.274 | 21,1% | 66,6% | 14,5 | 8,5 |
| Gson | 5 | 3 | 1.868 | 2,4% | 72,3% | 28 | 21 |
| JacksonCore | 8 | 4 | 2.749 | 3,6% | 65,0% | 6,5 | 3,75 |
| JacksonDatabind | 29 | 17 | 49.400 | 64,2% | 59,9% | 17,5 | 14 |
| JacksonXml | 1 | 0 | 395 | 0,5% | 52,2% | 2,5 | 2,5 |
| **Total Java** | **103** | **40** | **76.998** | **100%** | **63,9%** | **14,5** | **11** |
| luigi | 23 | 6 | 5.037 | 28,0% | 93,6% | 12 | 12 |
| tornado | 8 | 4 | 10.212 | 56,8% | 84,6% | 11,25 | 9,5 |
| scrapy | 17 | 5 | 1.275 | 7,1% | 59,2% | 4 | 4 |
| fastapi | 6 | 0 | 386 | 2,1% | 94,6% | 4,25 | 4,25 |
| sanic | 2 | 0 | 1.067 | 5,9% | 89,6% | 2,25 | 2,25 |
| **Total Python** | **56** | **15** | **17.977** | **100%** | **85,8%** | **8,5** | **7,75** |

"Mantido" é |R3|/|R| somado sobre os bugs do projeto. "Pos." é a posição mediana.

**Leitura:**
- O JacksonDatabind tem 64% de todos os elementos dos rankings Java, e o tornado tem 57% dos de Python. Por isso a fração mantida "somada" reflete sobretudo esses projetos, e a leitura deve ser feita por projeto e pela mediana por bug.
- O efeito depende do projeto. Em Java, a janela atua mais nos projetos Jackson e no Jsoup, que mantêm de 52% a 67% do ranking. Nos Commons (Csv, Codec, Compress), que mantêm de 84% a 89%, atua menos.
- Em Python, o fastapi e o sanic não têm nenhuma subida. O fastapi é um projeto jovem e muito ativo: a janela mantém 94,6% do ranking.
- No scrapy, a janela corta bastante (mantém 59%), mas a mediana não muda, porque os defeitos já estão no topo (mediana 4).

### 4.6 Inclusão e redução em conjunto (Figura D)

A Figura D tem três painéis, todos com o eixo x nas janelas de 3, 6, 9 e 12 meses:
- **(a)** candidatos incluídos: Java de 56% a 87%, Python de 76% a 96%;
- **(b)** analisados em que o defeito sobe: Java de 39% em 3 meses a 20% em 12 meses, Python de 27% a 9%;
- **(c)** fração do ranking mantida (soma): Java de 64% a 93%, Python de 86% a 98%.

É o compromisso descrito na §3.5.1: a janela curta remove mais código e faz mais defeitos subirem, mas deixa mais defeitos fora do escopo. Em 3 meses, 44% dos candidatos Java (93 de 211) e 24% dos candidatos Python (23 de 95) ficam fora da janela.

**Limitação da figura:** os painéis (b) e (c) são calculados sobre os bugs elegíveis em 3 meses, porque só eles têm o defeito presente em todas as janelas (regra B5). Logo, o ganho em 12 meses não inclui os bugs que só seriam elegíveis em 12 meses. Esse aviso deve ir na legenda ou no texto.

### 4.7 Fórmulas (Tabela E)

Quando um único teste falha (NF = 1), as três fórmulas produzem a mesma ordem (§3.5.6). A comparação só usa os bugs com NF ≥ 2:
- **Java:** 26 de 103. As fórmulas dão posições diferentes em 17 deles.
- **Python:** 23 de 56. As fórmulas diferem em 14.

| Fórmula | Java: completa | Java: 3 meses | Java: melhor | Python: completa | Python: 3 meses | Python: melhor |
|---|---|---|---|---|---|---|
| Ochiai | 11,75 | 11,75 | 7 | 12 | 12 | 10 |
| Tarantula | 12,75 | 12,75 | 4 | 12 | 12 | 1 |
| Jaccard | 13,5 | 13,5 | 0 | 12 | 12 | 0 |

"Completa" e "3 meses" são posições medianas. "Melhor" é o número de bugs em que a fórmula fica estritamente à frente das outras duas na execução completa.

**Leitura:** Ochiai é a melhor com mais frequência nas duas linguagens, e Jaccard nunca fica sozinha à frente. As medianas não mudam entre a execução completa e a janela, porque a janela não altera as notas: só remove competidores, e isso afeta as três fórmulas do mesmo modo. A escolha de Ochiai como condição padrão é coerente com esse resultado. A NF de Python conta os testes que falham na coleta, incluindo os testes extras que revelam o bug, e não só os do benchmark.

### 4.8 Regras de empate (Tabela G, apêndice)

Posição mediana do defeito com Ochiai:

| Linguagem | Regra | Completa | 12 meses | 9 meses | 6 meses | 3 meses |
|---|---|---|---|---|---|---|
| Java | Otimista | 10 | 10 | 10 | 8 | 7 |
| | Média | 14,5 | 13 | 12,5 | 12,5 | 11 |
| | Pessimista | 19 | 17 | 16 | 16 | 14 |
| Python | Otimista | 4 | 4 | 4 | 4 | 3 |
| | Média | 8,5 | 8,5 | 8 | 8 | 7,75 |
| | Pessimista | 10,5 | 10,5 | 10,5 | 10,5 | 10 |

A tendência é a mesma nas três regras, então a conclusão não depende da regra de empate.

### 4.9 Sensibilidade à exclusão de testes (Tabela F, só Python)

A regra P6 exclui testes que falham também na versão corrigida, que são intermitentes ou que travam a suíte. A fração de testes excluídos nos bugs analisados tem mediana de 3,6% e máximo de 20,7%. A análise de sensibilidade reconta esses testes como aprovados.

| Bug | Testes excluídos | Completa: base | Completa: sensib. | 3 meses: base | 3 meses: sensib. |
|---|---|---|---|---|---|
| luigi-10 | 3,15% | 9 | 10 | 8 | 9 |
| luigi-11 | 3,16% | 87,5 | 88 | 86,5 | 87 |
| luigi-29 | 15,30% | 13 | 14 | 13 | 14 |
| scrapy-25 | 5,62% | 5 | 8,5 | 5 | 8,5 |
| scrapy-27 | 16,50% | 10,5 | 5 | 7,5 | 5 |
| scrapy-35 | 20,68% | 15 | 19 | 12 | 14,5 |
| tornado-12 | 2,90% | 15,5 | 9 | 12,5 | 9 |

**Leitura:**
- A sensibilidade existe para 55 dos 56 bugs analisados. O luigi-3, piloto preparado à mão, não tem essa análise. Nos outros 48 bugs, nenhuma posição muda. A maior mudança é de 6,5 posições (tornado-12, na execução completa).
- Em dois bugs, **o ganho da janela desaparece** na sensibilidade: scrapy-27 (5 → 5) e tornado-12 (9 → 9). Com isso, os bugs Python que sobem em 3 meses passariam de 15 para 13. O luigi-3 está em 1º lugar em todas as janelas, então não altera essa contagem.
- Na maioria das mudanças o defeito piora (luigi-10, luigi-11, luigi-29, scrapy-25, scrapy-35), mas em scrapy-27 e tornado-12 ele melhora. Não há uma direção única.
- A sensibilidade é aproximada: os testes excluídos entram com o que executaram até falhar (§3.5.7).

### 4.10 Casos ilustrativos (Quadro C)

| Caso | Bug | Números (Ochiai, posição média) | Mecanismo |
|---|---|---|---|
| Ganho grande | JacksonDatabind-12 | Posição 214 → 36; ranking 2.097 → 92 elementos | A janela retira a maior parte dos elementos que competiam com o defeito |
| Janela sem efeito | Csv-1 | Posição 105 → 105; ranking 125 → 125 | Todos os arquivos do ranking foram modificados nos 3 meses anteriores |
| Modificação só em comentário (A4) | Gson-3 | Posição 34 → 21; ranking 504 → 315; idade do gabarito 38,5 dias | O arquivo do gabarito só entra na janela por uma correção de digitação no Javadoc ("subytpes" → "subtypes", 2015-09-27); a modificação de código anterior é de 2013. Sem a A4, o bug não seria elegível |
| Sensibilidade à P6 | scrapy-27 | Posição 10,5 → 7,5; ranking 268 → 121; na sensibilidade, 5 → 5 | O ganho da janela desaparece quando os testes excluídos entram como aprovados |

---

## 5. O que os resultados permitem afirmar

**H1 (inclusão):**
- A maioria dos candidatos tem o gabarito em arquivo modificado nos 3 meses anteriores ao bug: 55,9% em Java e 75,8% em Python. Em 12 meses, a inclusão chega a 87,2% e 95,8%.
- A afirmação é condicionada a três fatores:
  - a definição de commit com bug dos benchmarks: 15% a 20% dos candidatos têm idade menor que 1 dia;
  - a granularidade por arquivo;
  - a regra A4, pela qual comentários contam como modificação.
- Ela também não cobre os defeitos de omissão (B2).

**H2 (redução):**
- A janela de 3 meses faz o defeito subir em 40 de 103 bugs Java (39%) e em 15 de 56 bugs Python (27%). Nos demais, a posição fica igual; nunca piora, por construção.
- O ganho típico é moderado. Entre os bugs que sobem, a subida mediana é de 9,75 posições (40%) em Java e de 2,5 posições (16%) em Python. A posição mediana geral vai de 14,5 a 11 em Java e de 8,5 a 7,75 em Python.
- O efeito é concentrado: em Java, os ganhos grandes estão no JacksonDatabind e no Jsoup.
- O ganho existe só quando a janela retira elementos que estavam **acima** do defeito. Em 41 bugs Java e 25 Python, a janela corta o ranking sem mudar a posição, porque só sai código menos suspeito que o defeito.
- Janelas mais longas preservam mais defeitos (H1), mas reduzem menos o ranking e fazem menos defeitos subir (Figura D).

**O que não se deve afirmar:**
- que a janela reduz o tempo de execução da SFL, pois isso não foi medido;
- que Java "funciona melhor" que Python em valores absolutos, pois as unidades de ranking diferem;
- que a idade do código causa o defeito, pois o estudo é observacional e a granularidade é por arquivo;
- conclusões estatísticas fortes por projeto pequeno: JacksonXml tem 1 bug analisado, sanic tem 2 e Gson tem 5.

---

## 6. Ligação com as ameaças à validade (§3.5.7 da monografia)

| Ameaça já escrita | Evidência nos resultados |
|---|---|
| Granularidade por arquivo | 22 bugs Java e 16 Python com janela que não remove nada (ex.: Csv-1) |
| Comentários contam (A4) e commits de documentação em massa | Gson-3; commits de documentação em massa no luigi |
| Data de registro e histórico reescrito (A5) | 12 bugs do Jsoup excluídos |
| Reconstrução dos ambientes, P6 | Tabela F: 7 bugs mudam e 2 ganhos desaparecem |
| Posição como medida de esforço (Parnin; Orso, 2011) | Vale para todo o H2; a janela não captura o custo de deixar defeitos de fora, que aparece na H1 |
| NF = 1, fórmulas iguais | 77 de 103 bugs Java e 33 de 56 Python têm NF = 1 |
| Commit com bug dos benchmarks (idade muito baixa) | 31 candidatos Java e 19 Python com idade < 1 dia, todos elegíveis |
| Exclusão dos defeitos de omissão (B2) | 111 bugs Java (33%) e 15 Python (14%) |
| Limitações de instrumentação (C2) | Quadro B: 14 bugs Java e 13 Python; 11 dos 13 em Python são código executado na definição |

---

## 7. Pedido sugerido para o Claude Chat

> Com base neste handover e nas figuras anexas, escreva a seção de resultados da trilha de SFL do capítulo 5, na estrutura da seção 3 deste documento (5.x.1 a 5.x.6), em LaTeX com abnTeX2. Cite as tabelas e os quadros pelos labels indicados e inclua as figuras com `\includegraphics` a partir de `figures/*.pdf`. Respeite as regras da seção 1. Comece pela 5.x.1 e espere minha revisão antes de seguir.
