# Controle dos 44 projetos da campanha de mutação

Última atualização em 01/12/2026. Este é um quadro de acompanhamento manual; os estados das execuções correspondem à última observação documentada.

A coluna **Etapa** descreve o estado da preparação ou coleta; **Resultado local** registra a importação separadamente. Uma qualificação aprovada não implica coleta concluída nem aceite científico. “Pendente” significa que não há resultado importado confirmado para a coleta indicada; “não confirmado” exige consulta ao lote. Os pilotos históricos permanecem identificados separadamente.

## Resumo dos 44 projetos

Contagem reconciliada com as linhas individuais e o catálogo de pacotes oficiais. As categorias são exclusivas:

| Situação | Projetos |
| --- | ---: |
| Resultados de coleta concluída e aceita | 21 |
| Qualificados, aguardando coleta | 2 |
| Coletas iniciadas, em verificação ou execução | 0 |
| Coletas canceladas ou interrompidas | 6 |
| Coletas com falha | 1 |
| Bloqueados | 7 |
| Outros pendentes de preparação ou qualificação | 7 |
| **Total** | **44** |

Dos 21 projetos com coleta aceita, **11 são Java e 10 Python**; os 23 restantes são 13 Java e 10 Python. Keras e Matplotlib estão tecnicamente qualificados; pytest foi coletado e importado, mas exige análise de uma saída de teste com código 3 observada na qualificação. As coletas do Celery Worker e do aiohttp Web + WebSocket foram aceitas e importadas. A coleta do Maven falhou e Ansible teve coleta cancelada. Há seis projetos com coleta interrompida ou cancelada e sem nova tentativa ativa: Ansible, Jackson Databind, Luigi, Sanic, Scrapy e spaCy. Os sete projetos bloqueados são Closure Compiler, Commons Collections, Commons Compress, Commons Lang, Gson, JUnit 5 e Mockito.

Por decisão de 26/11, JFreeChart, Jinja e The Fuck estão excluídos da análise do estudo. A seleção ativa de 41 projetos está em `tools/mutation-analysis/projects/campaign-2026-10-31/anchor-selection-analysis.json`; a seleção original permanece como registro histórico compartilhado. As coletas permanecem contabilizadas como aceitas na tabela operacional; seus pacotes locais importados foram excluídos a pedido, em 26/11. Há 18 coletas aceitas potencialmente utilizáveis na análise: 10 Java e 8 Python, sujeitas à conferência dos demais critérios. No The Fuck, as janelas de 3 e 6 meses são vazias; 9 e 12 meses selecionam o mesmo escopo. Para JFreeChart e Jinja, as quatro janelas selecionam o mesmo escopo por projeto.

Dos 21 projetos com coletas aceitas, 18 mantêm pacotes locais importados; os pacotes de JFreeChart, Jinja e The Fuck foram excluídos a pedido. Resultado aceito, arquivamento S3, importação e restauração são estados distintos; consulte cada linha para a situação de restauração. O HTTPX inclui a coleta do piloto considerada concluída por decisão do usuário.

| Projeto | Linguagem | Etapa | Resultado local | Observação / impedimento |
| --- | --- | --- | --- | --- |
| jfreechart | Java | Concluído | Excluído | Excluído da análise e pacote local removido a pedido em 26/11; coleta aceita anteriormente. |
| closure-compiler | Java | Bloqueado | Pendente | Integração com Bazel e adaptador necessários. |
| commons-codec | Java | Concluído | Importado | Coleta oficial aceita e restauração verificada; nova configuração requer requalificação. |
| commons-collections | Java | Bloqueado na qualificação | Pendente | Tentativa `commons-collections-qualification-2026-11-12-a`: baseline aprovada, PIT executou 473 casos Guava sem inicializar o gerador. Diagnóstico `commons-collections-guava-diagnostic-2026-11-12-a` reproduziu as 473 falhas; teste Vintage também falhou; diagnóstico `commons-collections-guava-filter-diagnostic-2026-11-12-c` aplicou filtro, mas reproduziu 473 falhas; coleta pendente. |
| commons-compress | Java | Bloqueado na coleta | Pendente | `commons-compress-collection-2026-11-06-b` falhou: full, 6 e 12 meses tiveram timeout; 6, 9 e 12 tiveram OOMKilled. Sem aceite. |
| commons-csv | Java | Concluído | Importado | Coleta oficial da campanha aceita e restauração verificada; piloto separado. |
| gson | Java | Bloqueado no diagnóstico PIT | Pendente | Das 478 falhas na cobertura, 473 são testes auxiliares Guava sem gerador, quatro requerem JAR OSGi e uma envolve reflexão; solução e qualificação pendentes. [Investigação](../../../data/experiments/mutation-validation/gson/README.md). |
| jackson-core | Java | Concluído | Importado | Coleta com dois workers concluída e aceita; pacote local importado, sem restauração nesta recuperação. |
| jackson-databind | Java | Coleta interrompida | Pendente | `jackson-databind-opens-collection-2026-11-14-a` foi interrompida a pedido: janela 3 meses completa; integral e 9 meses atingiram limite global de 3 h; 6 meses teve `OutOfMemoryError: Java heap space`; 12 meses interrompida. Sem aceite científico. [Registro](../../../data/experiments/mutation-validation/jackson-databind/README.md). |
| jackson-dataformat-xml | Java | Concluído | Importado | Coleta `jackson-xml-collection-2workers-2026-11-12-a` concluída e aceita; pacote local importado, sem restauração nesta recuperação. |
| jsoup | Java | Concluído | Importado | Coleta aceita; quatro condições distintas concluídas sem timeout ou OOM. Pacote local importado, sem restauração nesta recuperação. A tentativa anterior de 05/11 falhou por timeout. |
| commons-lang | Java | Qualificação local bloqueada | Pendente | Baseline passou; enumeração PIT falhou por `OutOfMemoryError: Java heap space` durante cobertura. Sem timeout ou OOMKilled; causa requer investigação. |
| commons-math | Java | Concluído | Importado | Legacy Core: coleta aceita e pacote verificado importado; restauração não realizada. Condição integral teve 42 timeouts; avaliar aviso PIT sobre JUnit 5. |
| mockito | Java | Bloqueado na qualificação | Pendente | Baseline passou; PIT da amostra atingiu os limites de 1800 s e, em nova tentativa, 7200 s. Coleta pendente. |
| ansible | Python | Coleta cancelada por custo | Pendente | Em 24/11, a coleta foi interrompida a pedido; na última contagem anterior havia 1.076 mutantes auditados e 185 resultados parciais. Evidências permanecem no EBS; aceite pendente. [Registro](../../../data/experiments/mutation-validation/ansible/README.md). |
| fastapi | Python | Concluído | Importado | Coleta oficial aceita e pacote local importado; restauração não realizada nesta recuperação. |
| keras | Python | Qualificado | Pendente | Tentativa `keras-qualification-numpy-2026-11-19-b`: baseline e qualificação concluídas; 19.840 mutantes enumerados e nenhum timeout na amostra de 20. Coleta oficial e aceite pendentes. [Evidências](../../../data/experiments/mutation-validation/keras/README.md). |
| luigi | Python | Coleta cancelada por custo | Pendente | Cancelada após cerca de 50h; 27 sessões concluídas e snapshot da sessão 28 preservados, sem resultado integral ou aceite. [Registro](../../../data/experiments/mutation-validation/luigi/README.md). |
| matplotlib | Python | Qualificado | Pendente | Baseline e qualificação passaram com dois workers e 400 s por mutante; 19.463 mutantes enumerados. Estimativa com amostra de 20 aponta coleta muito longa, com alta incerteza; ver registro Matplotlib. Coleta e aceite pendentes. [Registro](../../../data/experiments/mutation-validation/matplotlib/README.md). |
| pandas | Python | Aguardando preparação | Pendente | Compilação nativa, extensões, imports e serviços da suíte exigem integração; baseline e qualificação pendentes. |
| sanic | Python | Coleta cancelada por custo | Pendente | Em 20/11, `sanic-64g-480s-20261120-a` foi cancelada a pedido após qualificação e início da coleta. Evidência parcial da sessão ativa foi copiada e verificada; sem coleta completa ou aceite. [Registro](../../../data/experiments/mutation-validation/sanic/README.md). |
| scrapy | Python | Coleta cancelada por custo | Pendente | Condição integral: 2.560 mutantes enumerados; após cerca de 51 horas, 566 resultados auditados e 18 parciais, com 50 eventos de timeout. Evidências no EBS; sem aceite. |
| spacy | Python | Coleta cancelada | Pendente | Coleta interrompida a pedido do usuário; resultados parciais preservados no EBS. Sem aceite científico. [Registro](../../../data/experiments/mutation-validation/spacy/README.md). |
| thefuck | Python | Concluído | Excluído | Excluído da análise e pacote local removido a pedido em 26/11; coleta aceita anteriormente, com testes funcionais excluídos. |
| tornado | Python | Concluído | Importado | Coleta aceita com `tornado/testing.py` excluído da mutação; pacote local importado, sem restauração nesta recuperação. |
| guava | Java | Preparação adiada por custo | Pendente | Diagnóstico `d` passou em 13m39s; suítes geradas somaram 1.738.920 testes (519 ignorados). Baseline formal e qualificação pendentes. |
| junit5 | Java | Bloqueado no PIT | Pendente | PIT 1.24.0 exclui `org.junit.*` da instrumentação de cobertura; 217 mutantes ficaram sem cobertura. Correção exige alteração do PIT ou outra abordagem. Baseline, qualificação e coleta pendentes. |
| spring-framework | Java | Aguardando preparação | Pendente | Ambiente inspecionado: 27 módulos Gradle e JDK 25 na CI; baseline e qualificação pendentes. |
| spring-boot | Java | Aguardando preparação | Pendente | Receita executável, baseline e qualificação pendentes. |
| maven | Java | Coleta falhou por timeout | Pendente | Em 24/11, `maven-core-collection-large-20261124-a` atingiu o limite global de 3600 s em cada uma das cinco condições; recibos indicam OOMKilled=false, mas PIT registrou centenas de saídas de minions classificadas como MEMORY_ERROR em cada condição; código 11 do PIT significa OUT_OF_MEMORY, mas a causa específica permanece não comprovada. Evidências no EBS; sem aceite. Diferença de contagem Maven/PIT ainda exige avaliação. [Registro](../../../data/experiments/mutation-validation/maven/README.md). |
| commons-text | Java | Concluído | Importado | Attempt-2 oficial aceita e pacote local importado; restauração não realizada nesta recuperação. |
| jinja | Python | Concluído | Excluído | Excluído da análise e pacote local removido a pedido em 26/11; coleta aceita anteriormente. |
| werkzeug | Python | Concluído | Importado | Coleta oficial com 30 s aceita e restauração verificada; tentativa anterior de 60 s falhou por memória e foi preservada como diagnóstico. |
| pytest | Python | Concluído | Importado | `pytest-assertions-collection-20261129-a` concluída e aceita; pacote verificado importado. A janela de 12 meses compartilha a medição integral. Na qualificação, um mutante classificado como morto encerrou o comando com código 3, sem saída registrada; seu impacto requer análise. |
| httpx | Python | Concluído | Importado | Coleta do piloto aceita e restaurada na âncora da seleção; considerada concluída por decisão do usuário, preservando o contrato original de timeout. |
| spring-security | Java | Aguardando preparação | Pendente | Receita executável, baseline e qualificação pendentes. |
| spring-batch | Java | Concluído | Importado | Core: coleta aceita e pacote verificado importado; restauração não realizada. |
| spring-session | Java | Concluído | Importado | Coleta aceita e pacote verificado importado; links seguros validados em teste sintético. Restauração real não realizada. |
| commons-configuration | Java | Concluído | Importado | Coleta aceita nas cinco condições; pacote local importado, sem restauração nesta recuperação. |
| aiohttp | Python | Concluído | Importado | Web + WebSocket: cinco condições concluídas e aceitas; pacote local verificado e importado. Integral: 823 mutantes, 65 timeouts; analisar limitações. [Registro](../../../data/experiments/mutation-validation/aiohttp-web-server-2026-11-27/README.md). |
| django | Python | Decisão de ambiente pendente | Pendente | Escolha do runtime adiada; permanece no corpus. |
| celery | Python | Concluído | Importado | Worker: coleta aceita e pacote verificado importado em `celery/celery-worker-no-loops-no-pidbox-test-20261128-a/attempt-1`; restauração não realizada. A mutação exclui `celery/worker/loops.py` e a suíte exclui `test_Pidbox_green::test_loop`. As janelas de 9 e 12 meses compartilham a medição. |
| sqlalchemy | Python | Aguardando preparação | Pendente | Receita executável, baseline e qualificação pendentes. |
| pydantic | Python | Concluído | Importado | Coleta oficial aceita; pacote importado e verificado em `pydantic/pydantic-150s-collection-2026-11-14-a/attempt-1`. Condições integral, 3, 6 e 9 meses completas; restauração não executada. |

As coletas do Celery Worker e aiohttp Web + WebSocket foram concluídas, aceitas e importadas localmente.

Os registros de [Celery Worker](../../../data/experiments/mutation-validation/celery-worker-2026-11-27/README.md), [aiohttp Web + WebSocket](../../../data/experiments/mutation-validation/aiohttp-web-server-2026-11-27/README.md) e [pytest](../../../data/experiments/mutation-validation/pytest-core-study-2026-11-29/README.md) apontam para os pacotes oficiais.

Análise de escopos dos módulos em 27/11: `celery/worker` possui 433 mutantes na integral e 397/415/424/424 nas janelas de 3/6/9/12 meses; as duas últimas são iguais. A combinação `celery/worker` + `celery/contrib` possui 550 na integral e 425/443/468/485 nas janelas, mas sua justificativa e suíte conjunta precisam ser avaliadas. A combinação dos arquivos `aiohttp/web_*.py` e do diretório `aiohttp/_websocket` possui 823 na integral e 749/769/787/790 nas janelas. As contagens foram calculadas sobre a enumeração preservada, não constituem nova qualificação; testes, custo e ausência de OOM continuam pendentes.

Em 27/11, `python-worker-web-queue-20261127-a` concluiu as preparações de Celery Worker e aiohttp Web + WebSocket. A coleta subsequente do Celery foi refeita com escopo e suíte ajustados e aceita em 29/11. A coleta de aiohttp concluiu e foi aceita em 30/11; seus timeouts devem ser considerados na análise.

## Referências e manutenção

O [catálogo](../../../data/experiments/mutation/catalog.csv) identifica os pacotes importados; cada pacote contém sua decisão, métricas e insumos congelados. O [inventário](../../../tools/mutation-analysis/projects/campaign-2026-10-31/inventory.csv) registra os 44 projetos.

Atualizar a data e distinguir coleta, aceite, arquivamento, importação e restauração. Os estados de execução são observações históricas, não consultas em tempo real.
