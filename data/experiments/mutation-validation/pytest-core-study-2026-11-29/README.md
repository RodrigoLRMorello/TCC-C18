# pytest: medição preliminar de asserções e relatório de falhas

Em 29/11/2026, esta análise usou a âncora selecionada `0212785e34eb635b3359e4eccc757de95bf39036`, de 30/10/2026. A enumeração local usou Cosmic Ray 8.7.0 e os 20 operadores do perfil do projeto, sem executar mutantes.

O núcleo de asserções (`src/_pytest/assertion/` e `src/_pytest/_io/saferepr.py`, usado pela reescrita e apresentação de asserções) contém 13 arquivos e 346 mutantes: 260, 325, 346 e 346 nos arquivos observados nas janelas de 3, 6, 9 e 12 meses, respectivamente. A integral é igual às janelas de 9 e 12 meses.

Uma alternativa mais abrangente acrescenta os relatórios de teste, apresentação no terminal, progresso no terminal e depuração pós-falha (`src/_pytest/reports.py`, `terminal.py`, `terminalprogress.py` e `debugging.py`). Esses 17 arquivos somam 5.624 linhas físicas e os seguintes números preliminares:

| Condição | Mutantes |
| --- | ---: |
| Integral | 751 |
| 3 meses | 633 |
| 6 meses | 698 |
| 9 meses | 719 |
| 12 meses | 751 |

As quatro janelas desse conjunto são distintas; a de 12 meses coincide com a integral. A diferença entre 9 e 12 meses é pequena: 28 mutantes em `debugging.py` e 4 em `terminalprogress.py`. A pertinência científica de incluir esses componentes deve ser decidida pela finalidade do escopo, não apenas pelas datas. As contagens decorrem da enumeração por arquivo e das últimas alterações observadas na primeira linhagem; o controlador oficial deve confirmar os escopos antes da qualificação.

Entre os testes relacionados, `testing/test_assertion.py`, `test_assertrewrite.py`, `test_assertrewrite_coverage.py`, `testing/io/test_saferepr.py`, `test_terminal.py`, `test_debugging.py` e `test_reports.py` têm, respectivamente, 198, 153, 86, 17, 288, 100 e 43 declarações de funções de teste. A parametrização e herança podem alterar o número de casos; essa lista não garante cobertura completa. A coleta local dos testes não iniciou porque o checkout exige geração de `_pytest._version`. Duração, casos coletados, cobertura, timeout e custo permanecem não medidos.

A coleta anterior do pytest integral foi cancelada por custo, e a medição no Windows não substitui baseline, qualificação e avaliação de custo no ambiente Linux da campanha. O fato de o pytest testar partes da própria infraestrutura de testes também exige atenção na preparação.

## Preparação na VM

Em 29/11, o diagnóstico `pytest-assertions-diagnostic-20261129-a` executou a suíte selecionada na VM `i-00543dd997d647adc`, com dois workers de teste: 752 testes aprovados, 2 ignorados e 6 XPASS, em 32,70 s; contêiner com saída zero e sem OOM. A primeira preparação formal (`pytest-assertions-qualification-20261129-a`) parou nos escopos porque o clone era parcial, e foi preservada.

A tentativa `pytest-assertions-qualification-20261129-b` usa histórico completo, a mesma âncora, um worker de mutação, dois workers de teste e timeout de 600 s por mutante, anteriormente autorizado para pytest. O controlador calculou 17 arquivos na integral, 8 na janela de 3 meses, 14 na de 6, 15 na de 9 e 17 na de 12. A baseline formal passou com 752 aprovados, 2 ignorados e 6 XPASS em 35,36 s.

A qualificação foi concluída em 29/11 com decisão técnica `ready-for-collection`: 751 mutantes enumerados e 20 amostrados, dos quais 18 classificados como mortos, 2 sobreviventes e nenhum timeout. As execuções da amostra somaram 702,13 s. Um dos 18 mortos encerrou o comando de teste com código 3, sem saída registrada; o significado e o impacto dessa ocorrência na validade do resultado devem ser investigados. A coleta oficial `pytest-assertions-collection-20261129-a` iniciou em 29/11 às 21:24 UTC na VM `i-00543dd997d647adc`; aceite científico pendente.

A coleta oficial foi concluída, aceita automaticamente e importada. A condição integral teve 751 mutantes, 585 mortos, 162 sobreviventes e quatro timeouts. A janela de 12 meses reutiliza a medição da integral. O impacto do código de saída 3 observado na qualificação segue pendente de análise. [Pacote oficial](../../mutation/pytest/pytest-assertions-collection-20261129-a/attempt-1/README.md)

Projetar a média da amostra sobre os 2.801 mutantes das quatro medições distintas sugere cerca de 27,3 horas de execução de testes, sem considerar toda a sobrecarga e variação entre arquivos. A amostra cobre somente alguns arquivos e essa extrapolação não é garantia de duração ou custo. O ambiente e as evidências nativas permanecem na VM.
