# Análise de resultados da trilha de mutação

**Resultados parciais de 29 de novembro de 2026.** O experimento investiga se aplicar o teste de mutação apenas aos arquivos modificados recentemente reduz o tempo de execução. A janela de 3 meses apresentou a maior economia mediana nas duas linguagens, **16,4% em Java** e **6,6% em Python**, em relação à execução que abrange todos os arquivos elegíveis. Em Java, essa janela também deixou de fora uma parcela maior dos mutantes que os testes haviam detectado na execução completa. O relatório compara quanto tempo cada janela economizou e quanto do conjunto de mutantes da execução completa ela preservou.

[Apresentação visual em HTML](results/index.html) · [Como ler as tabelas](#como-ler-as-tabelas) · [Tempo e retenção](#economia-de-tempo-e-retenção) · [Análise do escore](#variação-do-escore-de-mutação) · [Tabelas completas](results/tables-pt-br.md) · [Catálogo de pacotes](../../../data/experiments/mutation/catalog.csv) · [Exemplos de gráficos](#apêndice--formas-alternativas-de-representar-o-escore)

## Amostra e método

No teste de mutação, a ferramenta introduz pequenas alterações no código, como trocar `<` por `<=`, e executa testes para verificar se eles detectam a alteração. Cada versão com uma dessas alterações é um **mutante**. Um mutante é **morto** quando um teste detecta a alteração e **sobrevivente** quando os testes executados passam. O resultado ajuda a avaliar a capacidade dos testes de detectar mudanças de comportamento.

**Execução integral (`full`)** é a execução de referência de cada projeto. Para gerar mutantes, ela considera todos os arquivos do código de produção incluídos na configuração do experimento, sem filtro por data. Quando a configuração abrange apenas um módulo ou define exclusões, a integral respeita esses limites. As janelas de **3, 6, 9 e 12 meses** selecionam, entre esses mesmos arquivos, os que foram modificados dentro do intervalo. Por exemplo, a janela de 3 meses considera o período de três meses que termina na data da versão escolhida no histórico do projeto (o *commit de referência*). A integral e as janelas usam essa mesma versão do código, com a mesma configuração de testes e da ferramenta. [Protocolo de mutação](protocol-pt-br.md)

Foram analisados **16 dos 41 projetos selecionados**, com resultados completos e aprovados segundo o protocolo do experimento. Entraram **10 dos 23 projetos Java** com PIT 1.24.0 e **6 dos 18 projetos Python** com Cosmic Ray 8.7.0. As tabelas têm cinco linhas por projeto, correspondentes à integral e às quatro janelas. Das 80 linhas, **69 correspondem a execuções distintas**. Quando duas janelas selecionam exatamente os mesmos arquivos, elas usam o resultado de uma única execução. [Seleção de projetos](../../../tools/mutation-analysis/projects/campaign-2026-10-31/anchor-selection-analysis.json) · [Controle da campanha](controle-projetos-pt-br.md)

Os pacotes aceitos de aiohttp e pytest constam no catálogo. Suas medições ficam fora deste recorte de 16 projetos.

## O que as métricas medem

**Tabela 1 — Cálculo e interpretação das métricas de mutação**

| Métrica | Cálculo e interpretação |
| --- | --- |
| Economia de tempo | `100 × (tempo da integral − tempo da janela) / tempo da integral`. Com 100 minutos na integral e 80 na janela, a economia é de 20%. Um valor negativo indica que a janela demorou mais. A duração refere-se à execução da condição de mutação. |
| Redução de arquivos | Percentual de arquivos da integral que ficaram fora da janela. Passar de 100 para 60 arquivos corresponde a uma redução de 40%. |
| Redução de mutantes gerados | Diferença entre o total gerado na integral e o total gerado na janela, dividida pelo total da integral. Passar de 1.000 para 900 mutantes corresponde a uma redução de 10%. |
| Escore operacional de mutação | Percentual de mutantes mortos entre os mortos, os sobreviventes e os sem cobertura **da própria execução**. Um escore de 75% significa que os testes detectaram 75 de cada 100 mutantes considerados nesse cálculo. Timeouts, erros e inválidos ficam fora do denominador. |
| Retenção de mutantes mortos | Dos mutantes que **os testes detectaram na integral**, quantos também foram gerados na janela? Se a integral matou 100 mutantes e a janela gerou 70 desses mesmos mutantes, a retenção é de 70%. Mesmo que algum deles sobreviva na janela, ele conta como retido porque foi gerado. |
| Retenção de mutantes sobreviventes | Dos mutantes que **sobreviveram aos testes na integral**, quantos também foram gerados na janela? Se a integral registrou 40 sobreviventes e a janela gerou 30 desses mesmos mutantes, a retenção é de 75%. |
| Resultados excluídos do escore | Contagens de mutantes cuja execução excedeu o tempo permitido (`timeout`), terminou com falha (`erro`) ou recebeu a classificação `inválido` da ferramenta. Dividir a soma dessas contagens pelo total gerado mostra quanto da execução ficou fora do escore. |
| Mudanças de classificação | Conta os mutantes mortos ou sobreviventes na integral que foram gerados na janela e receberam um status diferente. Por exemplo, um mutante morto na integral pode ter sobrevivido na janela. A comparação também registra diferenças no status original reportado pela ferramenta. |

**Escore e retenção respondem a perguntas diferentes.** Suponha que todos os 100 mutantes da integral entrem no cálculo do escore e que 75 sejam mortos. Uma janela gera apenas 30 desses 75 mutantes e mata todos eles. O escore sobe de 75% para 100%, enquanto a janela preserva apenas 30 dos 75 mortos da integral, ou 40%. Para saber se um mutante é o mesmo nas duas execuções, o relatório compara a identificação da alteração no código fornecida ou derivada da ferramenta. [Protocolo de mutação](protocol-pt-br.md) · [Implementação da comparação](../../../tools/mutation-analysis/mutation_analysis/reporting/comparison.py)

### O que é a mediana e por que usá-la

A **mediana** é o valor do meio depois que os resultados são colocados em ordem. Com um número par de resultados, calcula-se a média dos dois valores centrais. Por exemplo, para economias de 2%, 5%, 9% e 80%, a mediana é **7%**, a média de 5% e 9%. A mediana ajuda a descrever um resultado típico quando há diferenças grandes entre projetos. No exemplo, a economia de 80% eleva a média para 24%, enquanto a mediana permanece próxima da maioria dos valores.

Primeiro se calcula cada métrica comparando a janela com a integral **do mesmo projeto**. Depois se calcula a mediana entre os projetos da linguagem. Cada projeto fornece um valor por coluna e janela, independentemente de quanto tempo durou ou de quantos mutantes gerou.

Nos gráficos de distribuição, **cada círculo representa um projeto** e **o losango marca a mediana** da janela. A linha cinza vai do menor ao maior valor observado. Leia os valores pela posição horizontal. A posição vertical dos círculos dentro de uma mesma janela só serve para evitar sobreposição. Assim, é possível ver se os projetos ficaram próximos da mediana ou se tiveram resultados muito diferentes.

## Como ler as tabelas

### Síntese por linguagem e janela

**Tabela 2 — Guia das colunas das tabelas de síntese**

| Coluna | Como interpretar |
| --- | --- |
| **Janela** ou **Meses** | Período de 3, 6, 9 ou 12 meses usado para selecionar os arquivos elegíveis modificados nesse intervalo. A comparação é sempre com a integral do mesmo projeto, no mesmo commit. |
| **Mais rápidos** | Número de projetos cujo tempo de janela foi menor que o da integral, dividido pelo número de projetos analisados. Por exemplo, `7/10` indica ganho observado em sete dos dez projetos. |
| **Economia mediana** ou **Economia** | Valor central das economias percentuais calculadas projeto a projeto. Uma economia de 10% indica duração 10% menor, enquanto −10% indica duração 10% maior. |
| **Faixa de economia** | Menor e maior economia observadas entre os projetos. Uma faixa que cruza zero reúne projetos que ficaram mais rápidos e outros que ficaram mais lentos. |
| **Menos arquivos** e **Menos mutantes** | Reduções medianas nas respectivas contagens. As duas colunas podem diferir bastante porque os arquivos contêm quantidades diferentes de pontos onde os operadores podem gerar mutantes. |
| **Retenção mediana de mortos** e **de sobreviventes** | Cada projeto fornece dois percentuais, um para os mutantes que morreram na integral e outro para os que sobreviveram na integral. Calcula-se uma mediana para cada coluna. Por exemplo, **94% de retenção mediana de mortos** indica que o valor central entre os projetos corresponde a incluir 94 em cada 100 mutantes que haviam sido mortos na integral. |
| **Δ mediana do escore** ou **Δ escore (p.p.)** | Mediana das diferenças entre o escore de cada janela e o da integral correspondente. Passar de 75% para 76% equivale a +1 ponto percentual. O escore descreve os mutantes da própria execução e pode subir mesmo quando a janela exclui muitos mutantes. |

Os valores centrais de colunas diferentes podem vir de projetos diferentes. Em Java, com 6 meses, `7/10`, `10,4%` e `94,0%` indicam, respectivamente, sete projetos mais rápidos, economia mediana de 10,4% e retenção mediana de 94,0% dos mortos.

### Resultados detalhados por projeto

**Tabela 3 — Guia das colunas das tabelas por projeto**

| Coluna | Como interpretar |
| --- | --- |
| **Janela** e **Ref.** | `full` é a execução integral. Um número em **Ref.** indica a janela cuja execução foi reutilizada. Um travessão em **Ref.** indica uma medição própria. Nas colunas de comparação, o travessão da linha `full` indica que ela é a referência. |
| **Min** e **Economia** | Duração em minutos decimais e diferença percentual em relação à integral. Os minutos ajudam a avaliar se uma economia percentual tem relevância prática. |
| **Arq.** e **Gerados** | Número de arquivos selecionados e total de mutantes registrados na condição. Os mutantes gerados se distribuem pelas seis colunas de resultado a seguir. |
| **Mortos**, **Sobrev.** e **Sem cob.** | Mutantes cuja alteração foi detectada pelos testes, mutantes cuja alteração permaneceu sem detecção após os testes executados e mutantes sem cobertura pelos testes, respectivamente. |
| **Timeout**, **Erro** e **Inválido** | Mutantes cuja avaliação atingiu o limite de tempo, teve erro de execução ou foi classificada como inválida pela ferramenta. Essas contagens ajudam a dimensionar a parcela excluída do escore. |
| **Escore** | Percentual de mortos entre a soma de mortos, sobreviventes e mutantes sem cobertura na própria linha. |
| **Ret. mortos** e **Ret. sobrev.** | Percentuais dos mutantes mortos e dos sobreviventes na integral que também foram gerados na janela. Cada percentual usa como denominador a contagem correspondente na integral. |
| **Mud.** | Número de mutantes em comum que eram mortos ou sobreviventes na integral e tiveram classificação alterada na janela, na categoria padronizada ou no status original da ferramenta. Mutantes ausentes da janela ficam fora dessa contagem. |

No **jsoup**, a janela de 9 meses levou **306,36 min**, ante **329,88 min** na integral. A economia de **7,13%** equivale a cerca de **24 min**. Dos **6.134** mutantes mortos na integral, **5.963** foram gerados na janela, o que dá **97,21%** de retenção. Dos **1.436** sobreviventes da integral, **1.408** foram gerados na janela, o que dá **98,05%**. Já o **escore de 75,47%** usa as contagens da própria janela, que registrou **5.969 mortos**, **1.409 sobreviventes** e **531 sem cobertura**. A linha de 12 meses tem `Ref. = 9` porque reutiliza essa execução. [Tabela do jsoup](results/tables-pt-br.md#jsoup)

### Correlações e limiares de escolha

- Nas tabelas de **correlação**, o símbolo **×** indica o par de métricas comparadas. **Mutantes × tempo**, por exemplo, relaciona redução de mutantes e economia de tempo. O coeficiente de Spearman ordena os projetos pelas duas medidas e compara essas ordens. Se os projetos que mais reduziram mutantes também tenderam a ser os que mais economizaram tempo, o coeficiente é positivo. Tendências opostas dão coeficiente negativo, e valores próximos de zero indicam pouca associação entre as duas ordens. A escala vai de −1 a +1. As correlações descrevem os projetos observados em cada linguagem e janela.
- Nas tabelas de **limiares**, **Retenção mínima** é o piso exigido separadamente para mortos e sobreviventes. As colunas de **Economia** ou **Ganho** contam quantos projetos tiveram ao menos uma janela que atingiu os dois pisos de retenção e o ganho de tempo indicado. Cada projeto conta uma vez, mesmo se várias janelas satisfizerem os critérios.

## Java · PIT

**Tabela 4 — Economia de tempo, redução de mutantes, retenção e escore em Java por janela**

| Janela | Mais rápidos | Economia mediana | Redução mediana de mutantes | Retenção mediana de mortos | Retenção mediana de sobreviventes | Δ mediana do escore |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 meses | 10/10 | 16,4% | 26,8% | 74,2% | 77,0% | +0,83 p.p. |
| 6 meses | 7/10 | 10,4% | 6,1% | 94,0% | 96,1% | +0,70 p.p. |
| 9 meses | 7/10 | 3,9% | 4,6% | 95,4% | 98,1% | +0,29 p.p. |
| 12 meses | 6/10 | 2,3% | 2,7% | 97,5% | 98,4% | +0,14 p.p. |

**Figura 1 — Distribuição das métricas de mutação por projeto e janela em Java**

![Distribuição dos resultados dos dez projetos Java e medianas por janela](results/java-medians.png)

Em **Java, com 3 meses**, todos os pontos da economia de tempo ficam à direita de zero, mas vão de **1,8% a 81,4%**. O losango em **16,4%** mostra o centro dessa distribuição. Em 6 meses, três projetos passam para o lado esquerdo de zero, embora a mediana ainda indique economia.

**Figura 2 — Economia de tempo e menor retenção de mutantes por projeto e janela em Java**

![Economia de tempo e menor retenção por projeto Java e janela](results/java-windows.png)

O salto de 3 para 6 meses aumentou a retenção mediana em cerca de **20 p.p.** para mortos e **19 p.p.** para sobreviventes, enquanto a economia mediana caiu **6 p.p.**. Embora o escore tenha subido pela mediana em todas as janelas, em 3 meses ele variou de **−8,37 p.p.** em Commons Text a **+8,46 p.p.** em Spring Session. As diferenças de composição entre os escopos são grandes o suficiente para que a mediana do escore oculte comportamentos opostos.

**Tabela 5 — Comparação das janelas com a execução integral por projeto Java**

| Projeto | Leitura da comparação com a integral |
| --- | --- |
| Commons Codec | As quatro economias ficam entre 3,6% e 4,1%. Em 12 meses, a menor retenção entre mortos e sobreviventes fica em 98,8%, com economia de 3,9%. |
| Commons Configuration | Em 3 meses, a economia chega a 81,4%, com 26,1% de retenção dos mortos e escore 0,91 p.p. maior. As janelas de 6 a 12 meses recuperam escopo e demoram mais que a integral. |
| Commons CSV | Todas as janelas geram os mesmos 910 mutantes da integral, apesar de usarem menos arquivos. A melhor economia é de 1,8% em 3 meses, cerca de 6 segundos. |
| Commons Math · Legacy Core | Três meses guardam somente 1 dos 12 arquivos elegíveis e economizam 14,6%, com 62,8% dos mortos e 52,2% dos sobreviventes. A integral tem 42 timeouts. |
| Commons Text | Três meses economizam 47,1% e o escore cai 8,37 p.p. De 6 a 12 meses, cada janela inclui mais de 95% dos mortos e mais de 95% dos sobreviventes da integral, mas demora mais. |
| Jackson Core | Em 9 meses, a economia é de 4,1%, com 95,1% dos mortos e 95,9% dos sobreviventes. Em 6 meses, a economia é de 8,9%, com 94,6% e 94,2% de retenção, respectivamente. |
| Jackson Dataformat XML | Três meses economizam 18,2% e retêm 91,1% dos mortos e 94,0% dos sobreviventes. Com 9 ou 12 meses, a retenção de ambos passa de 99%, com ganho de cerca de 3 segundos. |
| jsoup | Seis meses dão a maior economia observada, 12,0%, com 94,8% de retenção dos mortos. Nove meses economizam 7,1% (cerca de 24 min) com 97,2% dos mortos e 98,1% dos sobreviventes. A janela de 12 meses reutiliza essa medição. |
| Spring Batch · Core | O escore fica entre −0,21 e +1,21 p.p. da integral, mas a retenção dos mortos varia só de 67,2% a 75,5%. A janela de 12 meses ainda economiza 22,7%. |
| Spring Session · Core | Três e seis meses compartilham a execução. A economia é de 56,6%, o escore sobe 8,46 p.p. e a janela inclui 26,3% dos mortos e 23,0% dos sobreviventes. Em 12 meses ainda há 20,6% de economia, com retenção dos mortos de 84,4%. |

## Python · Cosmic Ray

**Tabela 6 — Economia de tempo, redução de mutantes, retenção e escore em Python por janela**

| Janela | Mais rápidos | Economia mediana | Redução mediana de mutantes | Retenção mediana de mortos | Retenção mediana de sobreviventes | Δ mediana do escore |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 meses | 5/6 | 6,6% | 5,4% | 94,1% | 95,7% | −0,03 p.p. |
| 6 meses | 4/6 | 1,9% | 2,5% | 97,2% | 98,5% | −0,05 p.p. |
| 9 meses | 3/6 | 0,8% | 0,3% | 99,7% | 99,7% | +0,03 p.p. |
| 12 meses | 3/6 | 0,8% | 0,3% | 99,8% | 99,7% | +0,03 p.p. |

**Figura 3 — Distribuição das métricas de mutação por projeto e janela em Python, com medianas com e sem HTTPX**

![Distribuição dos resultados dos seis projetos Python e medianas por janela, com e sem HTTPX](results/python-medians.png)

No gráfico de Python, o **círculo laranja** identifica o HTTPX e o **losango vazado** mostra a mediana calculada sem esse projeto. Os seis círculos continuam visíveis, o que permite comparar a posição do HTTPX com os demais projetos e ver quanto ele desloca a mediana.

**Figura 4 — Economia de tempo e menor retenção de mutantes por projeto e janela em Python**

![Economia de tempo e menor retenção por projeto Python e janela](results/python-windows.png)

Para avaliar a influência do maior ganho individual, repetimos o cálculo sem o HTTPX. A economia mediana fica em **5,8%** para 3 meses, **0,8%** para 6 meses e **−0,4%** para 9 e 12 meses. Em 3 meses, a faixa de economia vai de **−0,1% a 7,9%** sem HTTPX, ante **−0,1% a 98,8%** na amostra completa. A economia mediana de 3 meses permanece positiva. [Registro da coleta do HTTPX](../../../data/experiments/mutation-validation/httpx/README.md)

**Tabela 7 — Comparação das janelas com a execução integral por projeto Python**

| Projeto | Leitura da comparação com a integral |
| --- | --- |
| Celery · Worker | A janela de 3 meses economiza 7,3% (cerca de 9,5 min) e inclui 90,4% dos mortos e 92,8% dos sobreviventes da integral. Em 9 meses, a economia é de 2,0%, com 97,4% dos mortos e 98,6% dos sobreviventes. A janela de 12 meses reutiliza essa execução. |
| FastAPI | A janela de 3 meses economiza 7,9% (cerca de 65 min), com 89,2% dos mortos e 92,0% dos sobreviventes. Em 6 meses, a retenção sobe para 96,4% e 97,7%, com ganho de 0,8%. |
| HTTPX | Três meses economizam 98,8% e matam os 14 mutantes gerados, com 100% de escore. O escopo inclui somente 14 dos 433 mortos da integral e nenhum de seus 190 sobreviventes. Em 12 meses a janela inclui 42,7% dos mortos e 42,1% dos sobreviventes. |
| Pydantic | A janela de 3 meses economiza 4,5% (cerca de 1 h 53 min) e inclui 97,8% dos mortos e 98,7% dos sobreviventes da integral. As janelas maiores executam quase todos os mutantes da integral e demoram ligeiramente mais. |
| Tornado | O tempo aumenta 0,08% com 3 meses e 0,38% com 9 meses. As janelas de 6 e 12 meses compartilham, respectivamente, essas medições. A integral tem 327 timeouts de 1.782 mutantes (18,4%). As janelas têm proporção semelhante, o que reduz a parcela de mutantes refletida no escore operacional. |
| Werkzeug | As quatro janelas usam o mesmo conjunto de arquivos e geram os mesmos 1.612 mutantes da integral. Os 5,8% de economia vêm de uma única medição de janela. A contagem de timeouts passa de 34 para 31. |

No Celery, a integral cobre o **módulo Worker**, com a mutação de `celery/worker/loops.py` e o teste `test_Pidbox_green::test_loop` excluídos da configuração que passou no aceite. O mesmo recorte vale para todas as janelas do projeto. A integral gerou 410 mutantes e a janela de 3 meses gerou 374. [Pacote da coleta aceita do Celery](../../../data/experiments/mutation/celery/celery-worker-no-loops-no-pidbox-test-20261128-a/attempt-1/summary.json) · [Controle da campanha](controle-projetos-pt-br.md)

## Relações entre escopo, custo e escore

**Figura 5 — Relação entre redução de mutantes e economia de tempo em Java e Python**

![Dispersão da economia de tempo e redução de mutantes, separada por linguagem](results/mutants-and-time.png)

- **Arquivos e mutantes.** Em 3 meses, Java reduziu pela mediana 63,6% dos arquivos e 26,8% dos mutantes. Em Python, os valores foram 33,5% e 5,4%. A redução de arquivos pode eliminar poucos pontos aos quais os operadores são aplicáveis. Commons CSV e Werkzeug são exemplos com menos arquivos e a mesma contagem de mutantes.
- **Mutantes e tempo.** Em Java, a correlação de Spearman entre redução de mutantes e economia ficou entre **0,79 e 0,84** nas quatro janelas. Em Python, foi **0,83** em 3 meses com HTTPX e **0,70** sem ele. Em 6 meses, passou de **0,37** a **−0,10** ao excluir o piloto. Esses valores descrevem a ordem observada dos projetos. O tempo também depende de quais mutantes saem, de quais testes são necessários, do custo fixo da ferramenta e de timeouts. Com os relatórios agregados, o peso de cada fator permanece indeterminado.
- **Escala absoluta.** As integrais Java geraram de **735 a 16.804 mutantes** e duraram de cerca de **4 min a 5 h 30 min**. Em Python foram **410 a 2.065 mutantes**, com duração de **1 h 10 min a 42 h 5 min**. A contagem de mutantes ajuda a descrever a carga dentro de uma ferramenta, mas uma economia de 4,5% em Pydantic representa mais tempo do que uma economia de 56,6% em Spring Session. Para interpretar o custo de uma janela, convém apresentar percentual e tempo absoluto.
- **Escore e composição.** O escore resume uma proporção dos mutantes da própria janela. Ele pode subir quando sobreviventes ou mutantes sem cobertura ficam de fora com mais frequência do que os mortos. HTTPX e Spring Session ilustram esse efeito. A retenção por identidade quantifica a fração que permaneceu elegível, e a contagem de mudanças de status alerta quando observar a mesma identidade produz classificações diferentes. As tabelas registram ambas.
- **Mutantes sem cobertura.** Na integral de Spring Batch, 1.557 dos 4.842 mutantes ficaram sem cobertura (32,2%). Essa categoria entra no denominador do escore, enquanto o critério de escolha abaixo usa a retenção de mortos e sobreviventes. Se o objetivo incluir diagnóstico de lacunas da suíte, vale avaliar também quantos mutantes sem cobertura permanecem em cada janela. O resumo dos pacotes registra suas contagens, e o cruzamento por identidade exigiria consultar a evidência detalhada.

### Economia de tempo e retenção

**Figura 6 — Economia de tempo versus retenção de mortos e de sobreviventes por linguagem**

![Dispersão do tempo economizado e da retenção, com painéis separados para mortos e sobreviventes em Java e Python](results/time-and-retention.png)

Cada ponto é uma execução distinta de uma janela em um projeto. A legenda indica a primeira janela que usa aquela execução quando vários tamanhos selecionam os mesmos arquivos. Pontos à direita de zero economizaram tempo. Pontos acima da linha pontilhada retiveram mais de 95% dos mutantes mortos ou sobreviventes, conforme o painel. A linha serve como referência ilustrativa. Para saber se uma execução atingiu 95% nos dois painéis, consulte os valores por projeto na tabela.

Em **Java**, a dispersão mostra que alguns dos maiores ganhos vieram de janelas com baixa retenção. Em Spring Session, 3 meses economizaram **56,6%** do tempo, com retenção de **26,3%** dos mortos e **23,0%** dos sobreviventes. O jsoup, com 9 meses, ficou acima de 95% nos dois painéis e economizou **7,1%**. Em **Python**, o HTTPX é o ponto mais à direita para 3 meses, com **98,8%** de economia e retenção de **3,2%** dos mortos e **0%** dos sobreviventes. Pydantic, na mesma janela, economizou **4,5%** e manteve mais de 97% de ambos.

O eixo de custo usa o tempo medido. Reduzir a quantidade de mutantes pode gerar uma economia de tempo diferente, como observaram Guizzo, Sarro e Harman. Já a retenção mede a abrangência da execução, sem indicar quais mutantes são relevantes para uma mudança. Em um estudo de mutação que avaliou alterações por commit, Ojdanic et al. encontraram mutantes relevantes também fora do código alterado. [Guizzo et al. (2020)](https://discovery.ucl.ac.uk/id/eprint/10100738/) · [Ojdanic et al.](https://orbilu.uni.lu/handle/10993/53860?locale=en)

### Variação do escore de mutação

O mapa de calor da **Figura 8** permite comparar as quatro janelas de cada projeto. A **Figura 7** mostra como os resultados se distribuem por janela e qual parcela de mutantes ficou fora do cálculo do escore.

**Figura 7 — Variação do escore em relação à integral e proporção de mutantes excluídos do cálculo**

![Variação do escore e proporção de mutantes excluídos por projeto, linguagem e janela](results/score-by-window.png)

À esquerda, valores positivos indicam escore maior que o da integral do mesmo projeto. A linha da integral fica vazia nesse painel porque ela é a referência. À direita, cada ponto indica qual porcentagem dos mutantes gerados teve timeout, erro ou classificação inválida naquela execução e, portanto, ficou fora do cálculo. Cada círculo representa um projeto, e o losango indica a mediana. Os painéis usam escalas horizontais próprias. Quando duas janelas compartilham a mesma execução, o ponto é exibido nas linhas correspondentes às duas janelas.

**Figura 8 — Diferença de escore em relação à integral por projeto e janela**

![Mapa de calor com a diferença de escore em pontos percentuais para cada projeto e janela](results/score-heatmap.png)

Cada célula mostra a diferença em p.p. em relação à integral, com azul para aumento e vermelho para queda. O asterisco indica medição compartilhada. As escalas de cores são diferentes em Java e Python. Use os valores escritos para comparar as magnitudes entre linguagens. Em Commons Text, a queda de **8,37 p.p.** em 3 meses destoou das janelas maiores.

**Tabela 9 — Direção e tamanho da variação do escore por linguagem e janela**

| Linguagem | Janela | Subiu | Igual | Caiu | Mediana da diferença (p.p.) | Mediana do tamanho da diferença (p.p.) | Menor a maior diferença (p.p.) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Java | 3 meses | 7 | 0 | 3 | +0,83 | 0,95 | −8,37 a +8,46 |
| Java | 6 meses | 6 | 1 | 3 | +0,70 | 0,74 | −0,49 a +8,46 |
| Java | 9 meses | 8 | 0 | 2 | +0,29 | 0,33 | −0,37 a +2,02 |
| Java | 12 meses | 5 | 1 | 4 | +0,14 | 0,37 | −1,08 a +1,66 |
| Python | 3 meses | 3 | 0 | 3 | −0,03 | 0,41 | −0,84 a +30,50 |
| Python | 6 meses | 3 | 0 | 3 | −0,05 | 0,26 | −1,30 a +19,97 |
| Python | 9 meses | 3 | 1 | 2 | +0,03 | 0,09 | −0,76 a +6,01 |
| Python | 12 meses | 3 | 1 | 2 | +0,03 | 0,09 | −0,76 a +0,31 |

A mediana do tamanho da diferença usa o valor absoluto por projeto. Assim, uma queda de 2 p.p. e um aumento de 2 p.p. contam como mudanças de tamanho 2 p.p. Em **Java**, 3 meses produziram as maiores diferenças em ambos os sentidos, enquanto as diferenças em 9 e 12 meses ficaram entre **−1,08 e +2,02 p.p.** Em **Python**, as maiores altas vieram do HTTPX, e a maior queda foi de **1,30 p.p.** no Celery em 6 meses. Nos quatro demais projetos, as diferenças ficaram abaixo de 1 p.p. em valor absoluto nas quatro janelas.

O **Tornado** mostra por que os resultados excluídos precisam aparecer ao lado do escore. Cerca de **18%** dos mutantes tiveram timeout em cada execução, embora o escore tenha mudado no máximo **0,27 p.p.** Esse resultado descreve os mutantes incluídos no cálculo. Estudos que compararam resultados de mutação e detecção de defeitos reais também recomendam cautela ao usar o escore como medida direta de qualidade dos testes. [Just et al. (2014)](https://homes.cs.washington.edu/~mernst/pubs/mutation-effectiveness-fse2014.pdf) · [Papadakis et al. (2018)](https://orbilu.uni.lu/bitstream/10993/34950/1/ICSE-main18b%20%281%29.pdf)

### Escore dos mesmos mutantes

Para explicar a variação do escore, cruzamos as identidades dos mutantes de cada janela com as da integral. A comparação foi feita nas **53 execuções distintas de janelas** dos 16 projetos. Todos os mutantes das janelas foram encontrados na integral do mesmo projeto.

1. **Escore integral.** Usa todos os mutantes da execução de referência que entram no cálculo.
2. **Escore da integral nos mesmos mutantes.** Usa apenas os mutantes presentes na janela e conserva o resultado que cada um deles teve na integral. A diferença em relação ao primeiro escore mostra quanto muda a proporção de mortos só pela seleção dos mutantes.
3. **Escore observado na janela.** Usa o resultado que os mesmos mutantes tiveram na execução da janela. A diferença em relação ao segundo escore mostra a variação associada a mudanças de classificação. Ela também inclui mudanças para dentro ou para fora do cálculo, como um mutante que teve timeout em apenas uma das execuções.

A soma dessas duas diferenças corresponde à mudança do escore da integral para a janela, antes do arredondamento. Cada cálculo usa a regra do escore operacional, que inclui mortos, sobreviventes e mutantes sem cobertura. [Resultados por projeto e janela](results/matched-scores-pt-br.md)

**A seleção dos mutantes teve um efeito maior sobre o escore na maioria das comparações.** Antes do arredondamento, a parcela associada à seleção foi maior, em valor absoluto, em **46 das 53 comparações**. A parcela associada às classificações foi maior em **4**, com **3 empates**. Em Spring Session, com 3 meses, o escore subiu de **76,60%** para **85,06%** ao restringir a integral aos mutantes da janela. A execução da janela também obteve **85,06%**. Em HTTPX, com 3 meses, o escore passou de **69,50%** para **100,00%** só com a seleção. Em Commons Text, com 3 meses, a seleção levou o escore de **84,68%** para **76,31%**, o mesmo valor que a janela apresentou com duas casas decimais.

Entre todas as janelas comparadas, a maior diferença absoluta entre os dois escores calculados sobre os **mesmos mutantes** foi de **0,40 p.p. em Java** (Jackson Core, 6 meses) e **0,51 p.p. em Python** (Celery, 6 meses). No Celery, a queda total de **1,30 p.p.** nessa janela se divide em **0,79 p.p.** pela seleção e **0,51 p.p.** porque dois mutantes mortos na integral sobreviveram na janela. Em Jackson Core, **78 mutantes** mudaram de categoria na janela de 6 meses. No Commons Codec, com 6 meses, houve **cinco** mudanças de categoria e a diferença de escore associada a elas arredondou para **0,00 p.p.**. Seriam necessárias repetições para avaliar a estabilidade das classificações. [Tabela resumida e memória de cálculo](results/matched-scores-pt-br.html) · [Gráfico em cascata de Spring Session e Celery](results/score-decomposition.png)

## Escolha das janelas

Dois critérios de escolha respondem a objetivos diferentes.

1. **Janela fixa por linguagem.** Em **Java, 6 meses** é um ponto de partida quando se busca economia com boa retenção. A retenção mediana dos mortos sobe de 74,2% em 3 meses para 94,0% em 6 meses, com economia mediana de 10,4%. Se a meta for superar 95% de retenção mediana tanto dos mortos quanto dos sobreviventes, **9 meses** atendeu a essa condição com economia mediana de 3,9%. Em **Python, 3 meses** teve a maior economia mediana, **6,6%**, com retenção mediana de **94,1%** dos mortos. Para superar 95% de retenção mediana tanto dos mortos quanto dos sobreviventes, **6 meses** foi a menor janela que atingiu essa marca, com **1,9%** de economia mediana. Cada projeto pode perder uma parcela diferente dos mutantes da integral.
2. **Janela escolhida por projeto.** Definir quanto dos mortos e dos sobreviventes da integral a janela deve incluir e qual economia de tempo é relevante. Escolher a janela mais rápida entre as que atendem a todos esses limites. Usar a integral quando nenhuma janela os atingir. Para verificar a retenção em uma nova versão do projeto, é preciso executar a integral nessa versão ou validar uma forma de estimar o que a janela deixaria de fora.

**Tabela 10 — Projetos que atingem os limites mínimos de retenção e economia de tempo**

| Retenção mínima de mortos e de sobreviventes | Java com ganho positivo | Java com ganho ≥ 5% | Python com ganho positivo | Python com ganho ≥ 5% |
| ---: | ---: | ---: | ---: | ---: |
| 80% | 6/10 | 4/10 | 4/6 | 3/6 |
| 90% | 5/10 | 3/10 | 4/6 | 2/6 |
| 95% | 5/10 | 1/10 | 4/6 | 1/6 |
| 99% | 2/10 | 0/10 | 1/6 | 1/6 |

Esses limiares ilustram a sensibilidade da escolha. Ao exigir **95% de retenção e 5% de economia**, os casos que atendem a ambos são **jsoup** (9 ou 12 meses, com a mesma medição) e **Werkzeug** (qualquer janela, com a mesma medição). Com ganho positivo em vez de 5%, entram também Commons Codec, Commons CSV, Jackson Core, Jackson Dataformat XML, Celery, FastAPI e Pydantic. Parte desses ganhos é de poucos segundos e exige repetição para orientar uma escolha operacional.

## Limitações e impacto na interpretação

- **Amostra de projetos com resultados completos.** Dos 41 projetos selecionados, 25 ficaram fora deste recorte. Entre os motivos registrados estão falhas de integração, falta de memória, limites de execução e cancelamentos por custo. Projetos Python com muitos mutantes têm pouca representação. Os testes de preparação identificaram 19.840 mutantes em Keras e 19.463 em Matplotlib, enquanto o maior total em uma execução integral Python concluída neste recorte foi 2.065. Os números de preparação indicam quantos mutantes poderiam ser testados. Os da execução integral vêm de uma coleta concluída. [Controle da campanha](controle-projetos-pt-br.md)
- **Uma execução por conjunto de arquivos.** Uma única medição deixa em aberto quanto o tempo e a classificação dos mutantes poderiam variar em novas execuções. Uma economia pequena pode se tornar um aumento de tempo quando a medição é repetida. Para verificar diferenças pequenas, seria preciso repetir a integral e a janela no mesmo ambiente, alternando a ordem de execução. [Protocolo](protocol-pt-br.md)
- **Configurações entre projetos.** PIT e Cosmic Ray usam operadores, seleção de testes executados e regras de timeout próprias. O catálogo inclui coletas com diferentes graus de paralelismo e escopos de módulo, além de ajustes de suíte e exclusões documentadas nos pacotes. Preparo, cobertura, inicialização, desempenho da suíte, memória e máquina podem afetar a duração. Diferenças entre linguagens refletem a combinação de ferramenta, conjunto de projetos e configuração usada. [Perfis de operadores](operator-profiles-pt-br.md) · [Controle da campanha](controle-projetos-pt-br.md)
- **Limites do escore e da retenção.** Algumas alterações podem preservar o comportamento do código original. A análise não identificou individualmente esses mutantes equivalentes. Os resultados indicam a capacidade dos testes de detectar as alterações introduzidas no experimento, e a retenção indica quantas delas continuam presentes na janela. Em Tornado, o escore da integral é de 65,29% após excluir os timeouts. Se o denominador incluir todos os mutantes gerados, 53,31% foram mortos. Por isso, a proporção de timeouts deve acompanhar a leitura do escore. [Protocolo](protocol-pt-br.md) · [Tabelas completas](results/tables-pt-br.md)

## Reprodução das tabelas e figuras

As figuras estáticas em Python/Matplotlib permitem usar os mesmos gráficos no repositório, na [apresentação visual](results/index.html) e na monografia. As tabelas em Markdown dão acesso aos valores exatos exibidos e aos pacotes de origem.

A partir da raiz do repositório, executar com Python e Matplotlib (figuras verificadas com Matplotlib 3.11.1).

```powershell
python docs/tracks/mutation/results/generate-results.py
```

O script verifica os hashes do catálogo e dos metadados, o aceite e o alinhamento entre o CSV e o resumo das janelas. A geração usa os arquivos locais leves dos 16 projetos enumerados no recorte. A reprodução de cada coleta usa os insumos e os arquivos de evidência de seu pacote. [Guia de reprodução](reproducibility-pt-br.md)

Para recalcular também a comparação do escore entre os mesmos mutantes, use a opção abaixo com Git LFS e os arquivos de evidência disponíveis localmente. O script lê as listagens de mutantes diretamente dos arquivos compactados e verifica sua integridade.

```powershell
python docs/tracks/mutation/results/generate-results.py --matched
```

Depois de atualizar os apêndices em Markdown, gere novamente as páginas de [tabelas completas](results/tables-pt-br.html) e de [escore dos mesmos mutantes](results/matched-scores-pt-br.html) com Python e `markdown-it-py` (verificado com a versão 4.2.0). As páginas geradas abrem diretamente no navegador.

```powershell
python docs/tracks/mutation/results/generate-details.py
```

## Apêndice — Formas alternativas de representar o escore

As figuras abaixo usam os resultados dos mesmos 16 projetos da [análise do escore](#variação-do-escore-de-mutação). Elas complementam o mapa de calor e permitem acompanhar a variação de um projeto ou comparar os escores absolutos de uma janela com a integral.

### Linhas por projeto

**Figura 9 — Mudança do escore em cada projeto conforme a janela aumenta**

![Dezesseis painéis, um por projeto, com a diferença de escore em relação à integral nas quatro janelas](results/score-lines.png)

Cada painel acompanha um projeto. A linha tracejada em zero marca o escore da integral. Pontos acima dela indicam aumento em pontos percentuais (p.p.). O círculo vazado indica que a janela reutilizou uma execução. As escalas verticais variam entre painéis para tornar mudanças pequenas visíveis. Compare as alturas pela escala de cada painel. Esse formato deixa claro, por exemplo, como o escore do HTTPX se aproxima do valor integral à medida que a janela aumenta.

### Comparação pareada com a integral

**Figura 10 — Escore da integral e da janela de 3 meses em cada projeto**

![Dois pontos ligados por projeto, representando o escore da integral e o escore da janela de três meses](results/score-paired.png)

O círculo marca o escore da integral e o losango, o escore da janela de 3 meses. A distância horizontal entre os pontos mostra o tamanho da mudança. Os marcadores foram ligeiramente separados na vertical para que ambos fiquem visíveis quando os escores são próximos. O eixo mostra o escore absoluto em porcentagem. Em **Spring Session**, por exemplo, é possível localizar a mudança de **76,60% para 85,06%**. Esse formato é mais direto quando a comparação se concentra em uma janela específica.
