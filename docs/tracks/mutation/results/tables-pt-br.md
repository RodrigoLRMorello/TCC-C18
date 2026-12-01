# Tabelas da análise de mutação

[Relatório e interpretação](../results-pt-br.md) · [Script de geração](generate-results.py)

Dados dos pacotes locais em 29/11/2026. Valores arredondados apenas para exibição.

## Java · PIT

As colunas percentuais, exceto a fração de projetos mais rápidos e a faixa de economia, apresentam medianas por projeto.

**Tabela — Síntese dos resultados por janela em Java · PIT**

| Meses | Mais rápidos | Economia | Faixa de economia | Menos arquivos | Menos mutantes | Ret. mortos | Ret. sobreviventes | Δ escore (p.p.) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 10/10 | 16,4% | 1,8% a 81,4% | 63,6% | 26,8% | 74,2% | 77,0% | +0,83 |
| 6 | 7/10 | 10,4% | -9,7% a 56,6% | 40,3% | 6,1% | 94,0% | 96,1% | +0,70 |
| 9 | 7/10 | 3,9% | -7,5% a 46,0% | 29,5% | 4,6% | 95,4% | 98,1% | +0,29 |
| 12 | 6/10 | 2,3% | -9,2% a 22,7% | 26,2% | 2,7% | 97,5% | 98,4% | +0,14 |

Correlações de Spearman (ρ) calculadas entre projetos, separadamente para cada janela. Cada linha usa um ponto por projeto. Δ escore é a diferença com sinal em relação à integral.

**Tabela — Correlações entre métricas por janela em Java · PIT**

| Meses | Arquivos × mutantes | Mutantes × tempo | Arquivos × tempo | Mutantes × Δ escore |
| ---: | ---: | ---: | ---: | ---: |
| 3 | 0,78 | 0,84 | 0,76 | 0,44 |
| 6 | 0,70 | 0,84 | 0,87 | 0,62 |
| 9 | 0,72 | 0,79 | 0,77 | 0,39 |
| 12 | 0,84 | 0,84 | 0,68 | 0,09 |

Projetos com alguma janela que atende simultaneamente ao limiar de retenção dos mortos e dos sobreviventes e à economia indicada.

**Tabela — Projetos por limite de retenção e economia em Java · PIT**

| Retenção mínima | Economia > 0% | Economia ≥ 5% | Economia ≥ 10% |
| ---: | ---: | ---: | ---: |
| 80% | 6 | 4 | 4 |
| 90% | 5 | 3 | 2 |
| 95% | 5 | 1 | 0 |
| 99% | 2 | 0 | 0 |

## Projetos · Java · PIT

**Ref.** indica a execução usada quando duas janelas selecionam os mesmos arquivos. **Mud.** conta identidades classificadas como mortas ou sobreviventes na integral cujo status canônico ou nativo mudou. **—** indica comparação inaplicável à integral.

### commons-codec

[Resumo do pacote](../../../../data/experiments/mutation/commons-codec/mutation-campaign-ready-2026-11-01-a/attempt-1/summary.json)

**Tabela — Duração e resultados de mutação por janela em commons-codec**

| Janela | Ref. | Min | Economia | Arq. | Gerados | Mortos | Sobrev. | Sem cob. | Timeout | Erro | Inválido | Escore | Ret. mortos | Ret. sobrev. | Mud. |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| full | — | 45,84 | — | 90 | 4654 | 4123 | 338 | 153 | 39 | 1 | 0 | 89,36% | — | — | — |
| 3 | — | 43,99 | 4,03% | 59 | 3737 | 3344 | 264 | 93 | 35 | 1 | 0 | 90,35% | 81,08% | 78,40% | 3 |
| 6 | — | 43,95 | 4,10% | 75 | 4095 | 3618 | 332 | 106 | 38 | 1 | 0 | 89,20% | 87,73% | 98,22% | 3 |
| 9 | — | 44,18 | 3,62% | 77 | 4199 | 3722 | 333 | 106 | 37 | 1 | 0 | 89,45% | 90,23% | 98,52% | 2 |
| 12 | — | 44,06 | 3,87% | 80 | 4558 | 4080 | 334 | 106 | 37 | 1 | 0 | 90,27% | 98,91% | 98,82% | 0 |

### commons-configuration

[Resumo do pacote](../../../../data/experiments/mutation/commons-configuration/commons-configuration-collection-2026-11-07-a/attempt-1/summary.json)

**Tabela — Duração e resultados de mutação por janela em commons-configuration**

| Janela | Ref. | Min | Economia | Arq. | Gerados | Mortos | Sobrev. | Sem cob. | Timeout | Erro | Inválido | Escore | Ret. mortos | Ret. sobrev. | Mud. |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| full | — | 110,99 | — | 267 | 5671 | 4800 | 389 | 429 | 53 | 0 | 0 | 85,44% | — | — | — |
| 3 | — | 20,63 | 81,41% | 28 | 1462 | 1252 | 129 | 69 | 12 | 0 | 0 | 86,34% | 26,08% | 33,16% | 0 |
| 6 | — | 114,18 | -2,87% | 213 | 5523 | 4729 | 374 | 368 | 52 | 0 | 0 | 86,44% | 98,50% | 96,14% | 0 |
| 9 | — | 118,24 | -6,53% | 219 | 5604 | 4760 | 382 | 410 | 52 | 0 | 0 | 85,73% | 99,15% | 98,20% | 0 |
| 12 | — | 121,22 | -9,22% | 235 | 5670 | 4800 | 390 | 428 | 52 | 0 | 0 | 85,44% | 100,00% | 100,00% | 1 |

### commons-csv

[Resumo do pacote](../../../../data/experiments/mutation/commons-csv/mutation-campaign-ready-2026-11-01-a/attempt-1/summary.json)

**Tabela — Duração e resultados de mutação por janela em commons-csv**

| Janela | Ref. | Min | Economia | Arq. | Gerados | Mortos | Sobrev. | Sem cob. | Timeout | Erro | Inválido | Escore | Ret. mortos | Ret. sobrev. | Mud. |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| full | — | 6,05 | — | 12 | 910 | 857 | 42 | 1 | 10 | 0 | 0 | 95,22% | — | — | — |
| 3 | — | 5,94 | 1,76% | 7 | 910 | 857 | 43 | 1 | 9 | 0 | 0 | 95,12% | 100,00% | 100,00% | 0 |
| 6 | — | 6,09 | -0,68% | 8 | 910 | 857 | 42 | 1 | 10 | 0 | 0 | 95,22% | 100,00% | 100,00% | 1 |
| 9 | — | 6,18 | -2,17% | 10 | 910 | 856 | 43 | 1 | 10 | 0 | 0 | 95,11% | 100,00% | 100,00% | 1 |
| 12 | 9 | 6,18 | -2,17% | 10 | 910 | 856 | 43 | 1 | 10 | 0 | 0 | 95,11% | 100,00% | 100,00% | 1 |

### commons-math

[Resumo do pacote](../../../../data/experiments/mutation/commons-math/commons-math-legacy-core-collection-2026-11-17-a/attempt-1/summary.json)

**Tabela — Duração e resultados de mutação por janela em commons-math**

| Janela | Ref. | Min | Economia | Arq. | Gerados | Mortos | Sobrev. | Sem cob. | Timeout | Erro | Inválido | Escore | Ret. mortos | Ret. sobrev. | Mud. |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| full | — | 9,35 | — | 12 | 1886 | 1545 | 138 | 161 | 42 | 0 | 0 | 83,79% | — | — | — |
| 3 | — | 7,99 | 14,55% | 1 | 1127 | 971 | 72 | 53 | 31 | 0 | 0 | 88,59% | 62,85% | 52,17% | 0 |
| 6 | — | 8,03 | 14,10% | 2 | 1396 | 1182 | 94 | 89 | 31 | 0 | 0 | 86,59% | 76,50% | 68,12% | 0 |
| 9 | — | 8,40 | 10,17% | 3 | 1482 | 1245 | 106 | 100 | 31 | 0 | 0 | 85,80% | 80,58% | 76,81% | 0 |
| 12 | — | 8,54 | 8,70% | 6 | 1488 | 1245 | 106 | 106 | 31 | 0 | 0 | 85,45% | 80,58% | 76,81% | 0 |

### commons-text

[Resumo do pacote](../../../../data/experiments/mutation/commons-text/mutation-commons-text-native-pit-2026-11-03/attempt-2/summary.json)

**Tabela — Duração e resultados de mutação por janela em commons-text**

| Janela | Ref. | Min | Economia | Arq. | Gerados | Mortos | Sobrev. | Sem cob. | Timeout | Erro | Inválido | Escore | Ret. mortos | Ret. sobrev. | Mud. |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| full | — | 30,88 | — | 113 | 4628 | 3830 | 669 | 24 | 97 | 8 | 0 | 84,68% | — | — | — |
| 3 | — | 16,34 | 47,09% | 13 | 2080 | 1562 | 473 | 12 | 33 | 0 | 0 | 76,31% | 40,78% | 70,70% | 2 |
| 6 | — | 33,88 | -9,74% | 80 | 4428 | 3640 | 658 | 24 | 99 | 7 | 0 | 84,22% | 95,07% | 98,51% | 6 |
| 9 | — | 33,19 | -7,47% | 81 | 4454 | 3664 | 658 | 24 | 103 | 5 | 0 | 84,31% | 95,74% | 98,51% | 8 |
| 12 | — | 33,36 | -8,02% | 94 | 4536 | 3738 | 665 | 24 | 103 | 6 | 0 | 84,44% | 97,70% | 99,55% | 8 |

### jackson-core

[Resumo do pacote](../../../../data/experiments/mutation/jackson-core/jackson-core-collection-2workers-2026-11-11-a/attempt-1/summary.json)

**Tabela — Duração e resultados de mutação por janela em jackson-core**

| Janela | Ref. | Min | Economia | Arq. | Gerados | Mortos | Sobrev. | Sem cob. | Timeout | Erro | Inválido | Escore | Ret. mortos | Ret. sobrev. | Mud. |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| full | — | 69,66 | — | 138 | 16804 | 12577 | 2377 | 1740 | 95 | 15 | 0 | 75,34% | — | — | — |
| 3 | — | 60,11 | 13,71% | 51 | 14647 | 11121 | 2081 | 1346 | 83 | 16 | 0 | 76,44% | 88,42% | 87,72% | 18 |
| 6 | — | 63,49 | 8,86% | 66 | 15747 | 11952 | 2169 | 1518 | 91 | 17 | 0 | 76,42% | 94,55% | 94,24% | 77 |
| 9 | — | 66,82 | 4,08% | 69 | 15881 | 11968 | 2270 | 1535 | 93 | 15 | 0 | 75,88% | 95,15% | 95,92% | 29 |
| 12 | — | 69,87 | -0,30% | 74 | 16032 | 12071 | 2261 | 1595 | 90 | 15 | 0 | 75,79% | 95,79% | 96,21% | 38 |

### jackson-dataformat-xml

[Resumo do pacote](../../../../data/experiments/mutation/jackson-dataformat-xml/jackson-xml-collection-2workers-2026-11-12-a/attempt-1/summary.json)

**Tabela — Duração e resultados de mutação por janela em jackson-dataformat-xml**

| Janela | Ref. | Min | Economia | Arq. | Gerados | Mortos | Sobrev. | Sem cob. | Timeout | Erro | Inválido | Escore | Ret. mortos | Ret. sobrev. | Mud. |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| full | — | 6,81 | — | 60 | 2202 | 1486 | 266 | 447 | 3 | 0 | 0 | 67,58% | — | — | — |
| 3 | — | 5,57 | 18,21% | 28 | 2024 | 1353 | 250 | 418 | 3 | 0 | 0 | 66,95% | 91,05% | 93,98% | 0 |
| 6 | — | 5,94 | 12,70% | 33 | 2072 | 1388 | 261 | 420 | 3 | 0 | 0 | 67,09% | 93,41% | 98,12% | 0 |
| 9 | — | 6,76 | 0,65% | 47 | 2172 | 1472 | 266 | 431 | 3 | 0 | 0 | 67,87% | 99,06% | 100,00% | 0 |
| 12 | 9 | 6,76 | 0,65% | 47 | 2172 | 1472 | 266 | 431 | 3 | 0 | 0 | 67,87% | 99,06% | 100,00% | 0 |

### jsoup

[Resumo do pacote](../../../../data/experiments/mutation/jsoup/jsoup-collection-2026-11-06-6h-a/attempt-1/summary.json)

**Tabela — Duração e resultados de mutação por janela em jsoup**

| Janela | Ref. | Min | Economia | Arq. | Gerados | Mortos | Sobrev. | Sem cob. | Timeout | Erro | Inválido | Escore | Ret. mortos | Ret. sobrev. | Mud. |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| full | — | 329,88 | — | 104 | 8382 | 6134 | 1436 | 614 | 194 | 4 | 0 | 74,95% | — | — | — |
| 3 | — | 295,38 | 10,46% | 62 | 7789 | 5725 | 1365 | 515 | 180 | 4 | 0 | 75,28% | 93,27% | 94,99% | 2 |
| 6 | — | 290,46 | 11,95% | 67 | 7907 | 5819 | 1379 | 524 | 181 | 4 | 0 | 75,36% | 94,78% | 96,03% | 3 |
| 9 | — | 306,36 | 7,13% | 72 | 8100 | 5969 | 1409 | 531 | 186 | 5 | 0 | 75,47% | 97,21% | 98,05% | 2 |
| 12 | 9 | 306,36 | 7,13% | 72 | 8100 | 5969 | 1409 | 531 | 186 | 5 | 0 | 75,47% | 97,21% | 98,05% | 2 |

### spring-batch

[Resumo do pacote](../../../../data/experiments/mutation/spring-batch/spring-batch-core-collection-2026-11-18-f/attempt-1/summary.json)

**Tabela — Duração e resultados de mutação por janela em spring-batch**

| Janela | Ref. | Min | Economia | Arq. | Gerados | Mortos | Sobrev. | Sem cob. | Timeout | Erro | Inválido | Escore | Ret. mortos | Ret. sobrev. | Mud. |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| full | — | 46,01 | — | 410 | 4842 | 2642 | 575 | 1557 | 67 | 1 | 0 | 55,34% | — | — | — |
| 3 | — | 32,42 | 29,54% | 147 | 3199 | 1775 | 435 | 954 | 34 | 1 | 0 | 56,10% | 67,22% | 75,65% | 2 |
| 6 | — | 32,69 | 28,94% | 148 | 3261 | 1825 | 440 | 962 | 33 | 1 | 0 | 56,55% | 69,08% | 76,52% | 1 |
| 9 | — | 33,48 | 27,22% | 151 | 3398 | 1863 | 465 | 1036 | 32 | 2 | 0 | 55,38% | 70,51% | 80,87% | 3 |
| 12 | — | 35,58 | 22,67% | 173 | 3658 | 1993 | 489 | 1133 | 42 | 1 | 0 | 55,13% | 75,47% | 85,04% | 2 |

### spring-session

[Resumo do pacote](../../../../data/experiments/mutation/spring-session/spring-session-core-collection-2026-11-15-a/attempt-1/summary.json)

**Tabela — Duração e resultados de mutação por janela em spring-session**

| Janela | Ref. | Min | Economia | Arq. | Gerados | Mortos | Sobrev. | Sem cob. | Timeout | Erro | Inválido | Escore | Ret. mortos | Ret. sobrev. | Mud. |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| full | — | 3,60 | — | 70 | 735 | 563 | 87 | 85 | 0 | 0 | 0 | 76,60% | — | — | — |
| 3 | — | 1,56 | 56,56% | 8 | 174 | 148 | 20 | 6 | 0 | 0 | 0 | 85,06% | 26,29% | 22,99% | 0 |
| 6 | 3 | 1,56 | 56,56% | 8 | 174 | 148 | 20 | 6 | 0 | 0 | 0 | 85,06% | 26,29% | 22,99% | 0 |
| 9 | — | 1,95 | 46,01% | 9 | 374 | 291 | 68 | 15 | 0 | 0 | 0 | 77,81% | 51,69% | 78,16% | 0 |
| 12 | — | 2,86 | 20,57% | 42 | 629 | 475 | 82 | 72 | 0 | 0 | 0 | 75,52% | 84,37% | 94,25% | 0 |


## Python · Cosmic Ray

As colunas percentuais, exceto a fração de projetos mais rápidos e a faixa de economia, apresentam medianas por projeto.

**Tabela — Síntese dos resultados por janela em Python · Cosmic Ray**

| Meses | Mais rápidos | Economia | Faixa de economia | Menos arquivos | Menos mutantes | Ret. mortos | Ret. sobreviventes | Δ escore (p.p.) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 5/6 | 6,6% | -0,1% a 98,8% | 33,5% | 5,4% | 94,1% | 95,7% | -0,03 |
| 6 | 4/6 | 1,9% | -0,6% a 96,3% | 27,8% | 2,5% | 97,2% | 98,5% | -0,05 |
| 9 | 3/6 | 0,8% | -2,7% a 94,7% | 20,8% | 0,3% | 99,7% | 99,7% | +0,03 |
| 12 | 3/6 | 0,8% | -7,4% a 72,7% | 20,8% | 0,3% | 99,8% | 99,7% | +0,03 |

Correlações de Spearman (ρ) calculadas entre projetos, separadamente para cada janela. Cada linha usa um ponto por projeto. Δ escore é a diferença com sinal em relação à integral.

**Tabela — Correlações entre métricas por janela em Python · Cosmic Ray**

| Meses | Arquivos × mutantes | Mutantes × tempo | Arquivos × tempo | Mutantes × Δ escore |
| ---: | ---: | ---: | ---: | ---: |
| 3 | 0,94 | 0,83 | 0,94 | -0,03 |
| 6 | 0,89 | 0,37 | 0,49 | -0,09 |
| 9 | 0,81 | 0,32 | 0,14 | 0,09 |
| 12 | 0,81 | 0,32 | 0,14 | 0,09 |

Projetos com alguma janela que atende simultaneamente ao limiar de retenção dos mortos e dos sobreviventes e à economia indicada.

**Tabela — Projetos por limite de retenção e economia em Python · Cosmic Ray**

| Retenção mínima | Economia > 0% | Economia ≥ 5% | Economia ≥ 10% |
| ---: | ---: | ---: | ---: |
| 80% | 4 | 3 | 0 |
| 90% | 4 | 2 | 0 |
| 95% | 4 | 1 | 0 |
| 99% | 1 | 1 | 0 |

## Python · sem HTTPX

As colunas percentuais, exceto a fração de projetos mais rápidos e a faixa de economia, apresentam medianas por projeto.

**Tabela — Síntese dos resultados por janela em Python · sem HTTPX**

| Meses | Mais rápidos | Economia | Faixa de economia | Menos arquivos | Menos mutantes | Ret. mortos | Ret. sobreviventes | Δ escore (p.p.) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 4/5 | 5,8% | -0,1% a 7,9% | 24,1% | 1,9% | 97,8% | 98,7% | -0,20 |
| 6 | 3/5 | 0,8% | -0,6% a 5,8% | 22,2% | 1,6% | 98,1% | 99,1% | -0,24 |
| 9 | 2/5 | -0,4% | -2,7% a 5,8% | 13,0% | 0,2% | 99,8% | 100,0% | +0,00 |
| 12 | 2/5 | -0,4% | -7,4% a 5,8% | 13,0% | 0,1% | 99,9% | 100,0% | +0,00 |

Correlações de Spearman (ρ) calculadas entre projetos, separadamente para cada janela. Cada linha usa um ponto por projeto. Δ escore é a diferença com sinal em relação à integral.

**Tabela — Correlações entre métricas por janela em Python · sem HTTPX**

| Meses | Arquivos × mutantes | Mutantes × tempo | Arquivos × tempo | Mutantes × Δ escore |
| ---: | ---: | ---: | ---: | ---: |
| 3 | 0,90 | 0,70 | 0,90 | -0,80 |
| 6 | 0,80 | -0,10 | 0,10 | -0,90 |
| 9 | 0,67 | -0,21 | -0,50 | -0,62 |
| 12 | 0,67 | -0,21 | -0,50 | -0,62 |

Projetos com alguma janela que atende simultaneamente ao limiar de retenção dos mortos e dos sobreviventes e à economia indicada.

**Tabela — Projetos por limite de retenção e economia em Python · sem HTTPX**

| Retenção mínima | Economia > 0% | Economia ≥ 5% | Economia ≥ 10% |
| ---: | ---: | ---: | ---: |
| 80% | 4 | 3 | 0 |
| 90% | 4 | 2 | 0 |
| 95% | 4 | 1 | 0 |
| 99% | 1 | 1 | 0 |

## Projetos · Python · Cosmic Ray

**Ref.** indica a execução usada quando duas janelas selecionam os mesmos arquivos. **Mud.** conta identidades classificadas como mortas ou sobreviventes na integral cujo status canônico ou nativo mudou. **—** indica comparação inaplicável à integral.

### celery

[Resumo do pacote](../../../../data/experiments/mutation/celery/celery-worker-no-loops-no-pidbox-test-20261128-a/attempt-1/summary.json)

**Tabela — Duração e resultados de mutação por janela em celery**

| Janela | Ref. | Min | Economia | Arq. | Gerados | Mortos | Sobrev. | Sem cob. | Timeout | Erro | Inválido | Escore | Ret. mortos | Ret. sobrev. | Mud. |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| full | — | 130,10 | — | 21 | 410 | 271 | 138 | 0 | 1 | 0 | 0 | 66,26% | — | — | — |
| 3 | — | 120,60 | 7,30% | 12 | 374 | 244 | 129 | 0 | 1 | 0 | 0 | 65,42% | 90,41% | 92,75% | 1 |
| 6 | — | 126,26 | 2,95% | 14 | 392 | 254 | 137 | 0 | 1 | 0 | 0 | 64,96% | 94,46% | 97,83% | 2 |
| 9 | — | 127,51 | 1,99% | 15 | 401 | 262 | 138 | 0 | 1 | 0 | 0 | 65,50% | 97,42% | 98,55% | 2 |
| 12 | 9 | 127,51 | 1,99% | 15 | 401 | 262 | 138 | 0 | 1 | 0 | 0 | 65,50% | 97,42% | 98,55% | 2 |

### fastapi

[Resumo do pacote](../../../../data/experiments/mutation/fastapi/mutation-fastapi-240s-2026-11-02/attempt-1/summary.json)

**Tabela — Duração e resultados de mutação por janela em fastapi**

| Janela | Ref. | Min | Economia | Arq. | Gerados | Mortos | Sobrev. | Sem cob. | Timeout | Erro | Inválido | Escore | Ret. mortos | Ret. sobrev. | Mud. |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| full | — | 820,76 | — | 52 | 1142 | 879 | 263 | 0 | 0 | 0 | 0 | 76,97% | — | — | — |
| 3 | — | 755,81 | 7,91% | 19 | 1026 | 784 | 242 | 0 | 0 | 0 | 0 | 76,41% | 89,19% | 92,02% | 0 |
| 6 | — | 814,21 | 0,80% | 24 | 1104 | 847 | 257 | 0 | 0 | 0 | 0 | 76,72% | 96,36% | 97,72% | 0 |
| 9 | — | 842,92 | -2,70% | 32 | 1140 | 877 | 263 | 0 | 0 | 0 | 0 | 76,93% | 99,77% | 100,00% | 0 |
| 12 | — | 881,85 | -7,44% | 33 | 1141 | 878 | 263 | 0 | 0 | 0 | 0 | 76,95% | 99,89% | 100,00% | 0 |

### httpx

[Resumo do pacote](../../../../data/experiments/mutation/httpx/mutation-pilot-2026-10-31/attempt-1/summary.json)

**Tabela — Duração e resultados de mutação por janela em httpx**

| Janela | Ref. | Min | Economia | Arq. | Gerados | Mortos | Sobrev. | Sem cob. | Timeout | Erro | Inválido | Escore | Ret. mortos | Ret. sobrev. | Mud. |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| full | — | 69,74 | — | 23 | 625 | 433 | 190 | 0 | 2 | 0 | 0 | 69,50% | — | — | — |
| 3 | — | 0,86 | 98,77% | 2 | 14 | 14 | 0 | 0 | 0 | 0 | 0 | 100,00% | 3,23% | 0,00% | 0 |
| 6 | — | 2,60 | 96,27% | 4 | 38 | 34 | 4 | 0 | 0 | 0 | 0 | 89,47% | 7,85% | 2,11% | 0 |
| 9 | — | 3,70 | 94,70% | 5 | 49 | 37 | 12 | 0 | 0 | 0 | 0 | 75,51% | 8,55% | 6,32% | 0 |
| 12 | — | 19,06 | 72,68% | 7 | 265 | 185 | 80 | 0 | 0 | 0 | 0 | 69,81% | 42,73% | 42,11% | 0 |

### pydantic

[Resumo do pacote](../../../../data/experiments/mutation/pydantic/pydantic-150s-collection-2026-11-14-a/attempt-1/summary.json)

**Tabela — Duração e resultados de mutação por janela em pydantic**

| Janela | Ref. | Min | Economia | Arq. | Gerados | Mortos | Sobrev. | Sem cob. | Timeout | Erro | Inválido | Escore | Ret. mortos | Ret. sobrev. | Mud. |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| full | — | 2524,84 | — | 54 | 2065 | 1386 | 677 | 0 | 2 | 0 | 0 | 67,18% | — | — | — |
| 3 | — | 2412,26 | 4,46% | 41 | 2025 | 1355 | 668 | 0 | 2 | 0 | 0 | 66,98% | 97,76% | 98,67% | 0 |
| 6 | — | 2540,17 | -0,61% | 42 | 2032 | 1359 | 671 | 0 | 2 | 0 | 0 | 66,95% | 98,05% | 99,11% | 0 |
| 9 | — | 2578,86 | -2,14% | 47 | 2056 | 1381 | 673 | 0 | 2 | 0 | 0 | 67,23% | 99,64% | 99,41% | 0 |
| 12 | 9 | 2578,86 | -2,14% | 47 | 2056 | 1381 | 673 | 0 | 2 | 0 | 0 | 67,23% | 99,64% | 99,41% | 0 |

### tornado

[Resumo do pacote](../../../../data/experiments/mutation/tornado/tornado-without-testing-collection-2026-11-09-a/attempt-1/summary.json)

**Tabela — Duração e resultados de mutação por janela em tornado**

| Janela | Ref. | Min | Economia | Arq. | Gerados | Mortos | Sobrev. | Sem cob. | Timeout | Erro | Inválido | Escore | Ret. mortos | Ret. sobrev. | Mud. |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| full | — | 1254,91 | — | 34 | 1782 | 950 | 505 | 0 | 327 | 0 | 0 | 65,29% | — | — | — |
| 3 | — | 1255,87 | -0,08% | 32 | 1778 | 952 | 500 | 0 | 326 | 0 | 0 | 65,56% | 100,00% | 99,21% | 1 |
| 6 | 3 | 1255,87 | -0,08% | 32 | 1778 | 952 | 500 | 0 | 326 | 0 | 0 | 65,56% | 100,00% | 99,21% | 1 |
| 9 | — | 1259,69 | -0,38% | 33 | 1782 | 950 | 505 | 0 | 327 | 0 | 0 | 65,29% | 100,00% | 100,00% | 0 |
| 12 | 9 | 1259,69 | -0,38% | 33 | 1782 | 950 | 505 | 0 | 327 | 0 | 0 | 65,29% | 100,00% | 100,00% | 0 |

### werkzeug

[Resumo do pacote](../../../../data/experiments/mutation/werkzeug/mutation-werkzeug-30s-2026-11-02/attempt-1/summary.json)

**Tabela — Duração e resultados de mutação por janela em werkzeug**

| Janela | Ref. | Min | Economia | Arq. | Gerados | Mortos | Sobrev. | Sem cob. | Timeout | Erro | Inválido | Escore | Ret. mortos | Ret. sobrev. | Mud. |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| full | — | 255,68 | — | 54 | 1612 | 988 | 590 | 0 | 34 | 0 | 0 | 62,61% | — | — | — |
| 3 | — | 240,83 | 5,81% | 49 | 1612 | 992 | 589 | 0 | 31 | 0 | 0 | 62,75% | 100,00% | 100,00% | 1 |
| 6 | 3 | 240,83 | 5,81% | 49 | 1612 | 992 | 589 | 0 | 31 | 0 | 0 | 62,75% | 100,00% | 100,00% | 1 |
| 9 | 3 | 240,83 | 5,81% | 49 | 1612 | 992 | 589 | 0 | 31 | 0 | 0 | 62,75% | 100,00% | 100,00% | 1 |
| 12 | 3 | 240,83 | 5,81% | 49 | 1612 | 992 | 589 | 0 | 31 | 0 | 0 | 62,75% | 100,00% | 100,00% | 1 |
