# Comparação do escore para os mesmos mutantes

[Relatório e método](../results-pt-br.md#escore-dos-mesmos-mutantes)

Quanto o escore mudou porque a janela avaliou um conjunto menor de mutantes? Quanto mudou porque os mesmos mutantes tiveram resultados diferentes?

Em **46 de 53 comparações**, a primeira parcela foi maior em valor absoluto. A segunda foi maior em **4**, com **3 empates**. Essa contagem usa os valores antes do arredondamento.

- **Variação total** é a diferença entre o escore da janela e o da integral.
- **Ao restringir os mutantes**, recalculamos o escore da integral usando só os mutantes que também foram gerados na janela, com as classificações registradas na integral.
- **Ao usar os resultados da janela**, mantemos esses mesmos mutantes e usamos as classificações registradas na janela. Essa parcela também reflete mutantes que passam a entrar ou sair do cálculo do escore, por exemplo, quando há timeout em apenas uma execução.

As duas parcelas somam a variação total antes do arredondamento. Valores positivos indicam aumento e negativos indicam queda. As diferenças estão em pontos percentuais (p.p.). Se duas janelas compartilham uma medição, a tabela exibe a primeira.

## Java · PIT

**Tabela — De onde veio a variação do escore em Java · PIT (p.p.)**

| Projeto | Meses | Variação total | Ao restringir os mutantes | Ao usar os resultados da janela |
| --- | ---: | ---: | ---: | ---: |
| commons-codec | 3 | +1,00 | +0,97 | +0,03 |
| commons-codec | 6 | −0,16 | −0,16 | 0,00 |
| commons-codec | 9 | +0,09 | +0,09 | +0,01 |
| commons-codec | 12 | +0,91 | +0,90 | 0,00 |
| commons-configuration | 3 | +0,91 | +0,91 | 0,00 |
| commons-configuration | 6 | +1,00 | +1,00 | 0,00 |
| commons-configuration | 9 | +0,30 | +0,29 | 0,00 |
| commons-configuration | 12 | 0,00 | +0,02 | −0,02 |
| commons-csv | 3 | −0,11 | 0,00 | −0,11 |
| commons-csv | 6 | 0,00 | 0,00 | 0,00 |
| commons-csv | 9 | −0,11 | 0,00 | −0,11 |
| commons-math | 3 | +4,81 | +4,81 | 0,00 |
| commons-math | 6 | +2,81 | +2,81 | 0,00 |
| commons-math | 9 | +2,02 | +2,02 | 0,00 |
| commons-math | 12 | +1,66 | +1,66 | 0,00 |
| commons-text | 3 | −8,37 | −8,37 | 0,00 |
| commons-text | 6 | −0,46 | −0,47 | +0,02 |
| commons-text | 9 | −0,37 | −0,38 | +0,01 |
| commons-text | 12 | −0,24 | −0,25 | +0,01 |
| jackson-core | 3 | +1,11 | +1,11 | 0,00 |
| jackson-core | 6 | +1,09 | +0,68 | +0,40 |
| jackson-core | 9 | +0,54 | +0,51 | +0,03 |
| jackson-core | 12 | +0,45 | +0,30 | +0,16 |
| jackson-dataformat-xml | 3 | −0,63 | −0,63 | 0,00 |
| jackson-dataformat-xml | 6 | −0,49 | −0,49 | 0,00 |
| jackson-dataformat-xml | 9 | +0,29 | +0,29 | 0,00 |
| jsoup | 3 | +0,33 | +0,32 | +0,01 |
| jsoup | 6 | +0,41 | +0,38 | +0,03 |
| jsoup | 9 | +0,52 | +0,50 | +0,02 |
| spring-batch | 3 | +0,76 | +0,77 | −0,01 |
| spring-batch | 6 | +1,21 | +1,21 | 0,00 |
| spring-batch | 9 | +0,04 | +0,04 | 0,00 |
| spring-batch | 12 | −0,21 | −0,20 | −0,01 |
| spring-session | 3 | +8,46 | +8,46 | 0,00 |
| spring-session | 9 | +1,21 | +1,21 | 0,00 |
| spring-session | 12 | −1,08 | −1,08 | 0,00 |

**Tabela — Memória de cálculo em Java · PIT**

| Projeto | Meses | Escore integral | Integral só com mutantes da janela | Escore observado na janela | Mutantes em comum | Mudaram de categoria |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| commons-codec | 3 | 89,36% | 90,33% | 90,35% | 3737 | 5 |
| commons-codec | 6 | 89,36% | 89,20% | 89,20% | 4095 | 5 |
| commons-codec | 9 | 89,36% | 89,44% | 89,45% | 4199 | 4 |
| commons-codec | 12 | 89,36% | 90,26% | 90,27% | 4558 | 2 |
| commons-configuration | 3 | 85,44% | 86,34% | 86,34% | 1462 | 0 |
| commons-configuration | 6 | 85,44% | 86,44% | 86,44% | 5523 | 1 |
| commons-configuration | 9 | 85,44% | 85,73% | 85,73% | 5604 | 1 |
| commons-configuration | 12 | 85,44% | 85,45% | 85,44% | 5670 | 2 |
| commons-csv | 3 | 95,22% | 95,22% | 95,12% | 910 | 1 |
| commons-csv | 6 | 95,22% | 95,22% | 95,22% | 910 | 2 |
| commons-csv | 9 | 95,22% | 95,22% | 95,11% | 910 | 2 |
| commons-math | 3 | 83,79% | 88,59% | 88,59% | 1127 | 0 |
| commons-math | 6 | 83,79% | 86,59% | 86,59% | 1396 | 0 |
| commons-math | 9 | 83,79% | 85,80% | 85,80% | 1482 | 0 |
| commons-math | 12 | 83,79% | 85,45% | 85,45% | 1488 | 0 |
| commons-text | 3 | 84,68% | 76,31% | 76,31% | 2080 | 4 |
| commons-text | 6 | 84,68% | 84,20% | 84,22% | 4428 | 16 |
| commons-text | 9 | 84,68% | 84,30% | 84,31% | 4454 | 16 |
| commons-text | 12 | 84,68% | 84,43% | 84,44% | 4536 | 14 |
| jackson-core | 3 | 75,34% | 76,44% | 76,44% | 14647 | 24 |
| jackson-core | 6 | 75,34% | 76,02% | 76,42% | 15747 | 78 |
| jackson-core | 9 | 75,34% | 75,85% | 75,88% | 15881 | 35 |
| jackson-core | 12 | 75,34% | 75,63% | 75,79% | 16032 | 47 |
| jackson-dataformat-xml | 3 | 67,58% | 66,95% | 66,95% | 2024 | 0 |
| jackson-dataformat-xml | 6 | 67,58% | 67,09% | 67,09% | 2072 | 0 |
| jackson-dataformat-xml | 9 | 67,58% | 67,87% | 67,87% | 2172 | 0 |
| jsoup | 3 | 74,95% | 75,27% | 75,28% | 7789 | 9 |
| jsoup | 6 | 74,95% | 75,33% | 75,36% | 7907 | 8 |
| jsoup | 9 | 74,95% | 75,45% | 75,47% | 8100 | 10 |
| spring-batch | 3 | 55,34% | 56,11% | 56,10% | 3199 | 3 |
| spring-batch | 6 | 55,34% | 56,55% | 56,55% | 3261 | 2 |
| spring-batch | 9 | 55,34% | 55,38% | 55,38% | 3398 | 6 |
| spring-batch | 12 | 55,34% | 55,14% | 55,13% | 3658 | 3 |
| spring-session | 3 | 76,60% | 85,06% | 85,06% | 174 | 0 |
| spring-session | 9 | 76,60% | 77,81% | 77,81% | 374 | 0 |
| spring-session | 12 | 76,60% | 75,52% | 75,52% | 629 | 0 |

## Python · Cosmic Ray

**Tabela — De onde veio a variação do escore em Python · Cosmic Ray (p.p.)**

| Projeto | Meses | Variação total | Ao restringir os mutantes | Ao usar os resultados da janela |
| --- | ---: | ---: | ---: | ---: |
| celery | 3 | −0,84 | −0,58 | −0,27 |
| celery | 6 | −1,30 | −0,79 | −0,51 |
| celery | 9 | −0,76 | −0,26 | −0,50 |
| fastapi | 3 | −0,56 | −0,56 | 0,00 |
| fastapi | 6 | −0,25 | −0,25 | 0,00 |
| fastapi | 9 | −0,04 | −0,04 | 0,00 |
| fastapi | 12 | −0,02 | −0,02 | 0,00 |
| httpx | 3 | +30,50 | +30,50 | 0,00 |
| httpx | 6 | +19,97 | +19,97 | 0,00 |
| httpx | 9 | +6,01 | +6,01 | 0,00 |
| httpx | 12 | +0,31 | +0,31 | 0,00 |
| pydantic | 3 | −0,20 | −0,20 | 0,00 |
| pydantic | 6 | −0,24 | −0,24 | 0,00 |
| pydantic | 9 | +0,05 | +0,05 | 0,00 |
| tornado | 3 | +0,27 | +0,18 | +0,09 |
| tornado | 9 | 0,00 | 0,00 | 0,00 |
| werkzeug | 3 | +0,13 | 0,00 | +0,13 |

**Tabela — Memória de cálculo em Python · Cosmic Ray**

| Projeto | Meses | Escore integral | Integral só com mutantes da janela | Escore observado na janela | Mutantes em comum | Mudaram de categoria |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| celery | 3 | 66,26% | 65,68% | 65,42% | 374 | 1 |
| celery | 6 | 66,26% | 65,47% | 64,96% | 392 | 2 |
| celery | 9 | 66,26% | 66,00% | 65,50% | 401 | 2 |
| fastapi | 3 | 76,97% | 76,41% | 76,41% | 1026 | 0 |
| fastapi | 6 | 76,97% | 76,72% | 76,72% | 1104 | 0 |
| fastapi | 9 | 76,97% | 76,93% | 76,93% | 1140 | 0 |
| fastapi | 12 | 76,97% | 76,95% | 76,95% | 1141 | 0 |
| httpx | 3 | 69,50% | 100,00% | 100,00% | 14 | 0 |
| httpx | 6 | 69,50% | 89,47% | 89,47% | 38 | 0 |
| httpx | 9 | 69,50% | 75,51% | 75,51% | 49 | 0 |
| httpx | 12 | 69,50% | 69,81% | 69,81% | 265 | 0 |
| pydantic | 3 | 67,18% | 66,98% | 66,98% | 2025 | 0 |
| pydantic | 6 | 67,18% | 66,95% | 66,95% | 2032 | 0 |
| pydantic | 9 | 67,18% | 67,23% | 67,23% | 2056 | 0 |
| tornado | 3 | 65,29% | 65,47% | 65,56% | 1778 | 2 |
| tornado | 9 | 65,29% | 65,29% | 65,29% | 1782 | 0 |
| werkzeug | 3 | 62,61% | 62,61% | 62,75% | 1612 | 5 |

## Dois exemplos de leitura

**Figura — Decomposição da mudança de escore em Spring Session e Celery**

![Gráficos em cascata com o escore integral, as duas parcelas da variação e o escore da janela](score-decomposition.png)

- **Spring Session · 3 meses.** O escore passou de **76,60%** para **85,06%** ao restringir os mutantes. A execução da janela teve o mesmo escore e nenhum dos mutantes em comum mudou de categoria.
- **Celery · 6 meses.** O escore caiu de **66,26%** para **65,47%** ao restringir os mutantes e para **64,96%** ao usar os resultados da janela. Dois mutantes que morreram na integral sobreviveram na janela. A queda de **1,30 p.p.** se divide em **0,79 p.p.** pela seleção e **0,51 p.p.** pelos resultados diferentes.

Em **9 comparações**, houve mudança de categoria em algum mutante, embora a parcela associada aos resultados da janela apareça como **0,00 p.p.**. No Commons Codec, com 6 meses, cinco mutantes mudaram de categoria. Mudanças individuais podem se compensar no escore ou produzir uma diferença menor que a precisão exibida. Como houve uma execução por conjunto de arquivos, a análise descreve o que foi observado nessas execuções.
