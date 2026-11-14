# Controle dos 44 projetos da campanha de mutação

Atualizado em 14/11/2026 a partir dos registros locais e de consultas AWS. Este é um quadro de acompanhamento manual: estados de processos são a última observação documentada, não uma consulta em tempo real.

A coluna **Etapa** descreve o estado da preparação ou coleta; **Resultado local** registra a importação separadamente. Uma qualificação aprovada não implica coleta concluída nem aceite científico. “Pendente” significa que não há resultado importado confirmado para a coleta indicada; “não confirmado” exige consulta ao lote. Os pilotos históricos permanecem identificados separadamente.

## Resumo dos 44 projetos

Contagem reconciliada após a coleta do The Fuck em 12/11/2026.
As categorias abaixo são
exclusivas e somam 44 projetos:

| Situação | Projetos |
| --- | ---: |
| Resultados de coleta concluída e aceita | 14 |
| Pendentes sem bloqueio registrado | 22 |
| Coletas canceladas por custo | 2 |
| Bloqueados | 6 |
| **Total** | **44** |

Dos 22 pendentes, Jackson Databind e Luigi estão em preparação, Celery está em requalificação antes da coleta,
16 aguardam preparação e três aguardam decisão de ambiente. Scrapy e pytest tiveram coletas canceladas
por custo. Há **30 projetos sem resultado aceito**: 22 pendentes, dois cancelados
e seis bloqueados. Os bloqueados são Closure Compiler, Commons Collections,
Commons Compress, Commons Lang, Sanic e Gson. A coleta do Sanic com timeout de
480 s falhou por falta de memória e permanece bloqueada.

Os quatorze projetos com resultado aceito têm resultado importado; cinco deles
tiveram restauração verificada anteriormente. As nove novas importações não foram restauradas.
Resultado aceito, arquivamento S3 e importação são estados distintos. O HTTPX
inclui a coleta do piloto considerada concluída por decisão do usuário.

| Projeto | Linguagem | Etapa | Resultado local | Observação / impedimento |
| --- | --- | --- | --- | --- |
| jfreechart | Java | Concluído | Importado | Coleta aceita; pacote local importado e catalogado. Restauração não realizada nesta recuperação. |
| closure-compiler | Java | Bloqueado | Pendente | Integração com Bazel e adaptador necessários. |
| commons-codec | Java | Concluído | Importado | Coleta oficial aceita e restauração verificada; nova configuração requer requalificação. |
| commons-collections | Java | Bloqueado na qualificação | Pendente | Tentativa `commons-collections-qualification-2026-11-12-a`: baseline aprovada, PIT executou 473 casos Guava sem inicializar o gerador. Diagnóstico `commons-collections-guava-diagnostic-2026-11-12-a` reproduziu as 473 falhas; teste Vintage também falhou; diagnóstico `commons-collections-guava-filter-diagnostic-2026-11-12-c` aplicou filtro, mas reproduziu 473 falhas; coleta pendente. |
| commons-compress | Java | Bloqueado na coleta | Pendente | `commons-compress-collection-2026-11-06-b` falhou: full, 6 e 12 meses tiveram timeout; 6, 9 e 12 tiveram OOMKilled. Sem aceite. |
| commons-csv | Java | Concluído | Importado | Coleta oficial da campanha aceita e restauração verificada; piloto separado. |
| gson | Java | Bloqueado no diagnóstico PIT | Pendente | Filtro de testes Gson não resolveu 478 falhas na cobertura; qualificação oficial pendente. |
| jackson-core | Java | Concluído | Importado | Coleta com dois workers concluída e aceita; pacote local importado, sem restauração nesta recuperação. |
| jackson-databind | Java | Preparação iniciada | Pendente | Tentativa `jackson-databind-qualification-2026-11-12-a` com 1 worker; baseline aprovada e qualificação em andamento. Testes incluem Guava, a verificar no PIT. |
| jackson-dataformat-xml | Java | Concluído | Importado | Coleta `jackson-xml-collection-2workers-2026-11-12-a` concluída e aceita; pacote local importado, sem restauração nesta recuperação. |
| jsoup | Java | Concluído | Importado | Coleta aceita; quatro condições distintas concluídas sem timeout ou OOM. Pacote local importado, sem restauração nesta recuperação. A tentativa anterior de 05/11 falhou por timeout. |
| commons-lang | Java | Qualificação local bloqueada | Pendente | Baseline passou; enumeração PIT falhou por `OutOfMemoryError: Java heap space` durante cobertura. Sem timeout ou OOMKilled; causa requer investigação. |
| commons-math | Java | Aguardando preparação | Pendente | Receita executável, baseline e qualificação pendentes. |
| mockito | Java | Aguardando preparação | Pendente | Receita executável, baseline e qualificação pendentes. |
| ansible | Python | Decisão de ambiente pendente | Pendente | Escolha do runtime adiada; requisito Python >= 3.13. |
| fastapi | Python | Concluído | Importado | Coleta oficial aceita e pacote local importado; restauração não realizada nesta recuperação. |
| keras | Python | Aguardando preparação | Pendente | Receita executável, baseline e qualificação pendentes. |
| luigi | Python | Preparação iniciada | Pendente | `luigi-core-ci-qualification-540s-2026-11-12-a` usa suíte core de CI com exclusões escolhidas, 1 worker e 540 s por mutante. Baseline e qualificação pendentes. |
| matplotlib | Python | Decisão de ambiente pendente | Pendente | Escolha do runtime adiada; requisito Python >= 3.12. |
| pandas | Python | Aguardando preparação | Pendente | Compilação nativa, extensões, imports e serviços da suíte exigem integração; baseline e qualificação pendentes. |
| sanic | Python | Bloqueado na coleta | Pendente | `sanic-collection-480s-2026-11-08-a` falhou por falta de memória nas condições integral e 6 meses. Apenas 3 meses concluiu; 9 e 12 compartilham a medição de 6 meses. Sem aceite. |
| scrapy | Python | Coleta cancelada por custo | Pendente | 584 resultados parciais, incluindo 50 timeouts; evidências no EBS. Sem aceite. |
| spacy | Python | Aguardando preparação | Pendente | Receita executável, baseline e qualificação pendentes. |
| thefuck | Python | Concluído | Importado | Coleta `thefuck-no-functional-collection-2026-11-12-a` aceita com 1 worker e 60 s por mutante; funcionais excluídos por decisão do usuário. Pacote local importado, sem restauração nesta recuperação. |
| tornado | Python | Concluído | Importado | Coleta aceita com `tornado/testing.py` excluído da mutação; pacote local importado, sem restauração nesta recuperação. |
| guava | Java | Aguardando preparação | Pendente | Receita executável, baseline e qualificação pendentes. |
| junit5 | Java | Aguardando preparação | Pendente | Receita executável, baseline e qualificação pendentes. |
| spring-framework | Java | Aguardando preparação | Pendente | Ambiente inspecionado: 27 módulos Gradle e JDK 25 na CI; baseline e qualificação pendentes. |
| spring-boot | Java | Aguardando preparação | Pendente | Receita executável, baseline e qualificação pendentes. |
| maven | Java | Aguardando preparação | Pendente | Receita executável, baseline e qualificação pendentes. |
| commons-text | Java | Concluído | Importado | Attempt-2 oficial aceita e pacote local importado; restauração não realizada nesta recuperação. |
| jinja | Python | Concluído | Importado | Coleta oficial aceita; restauração verificada. |
| werkzeug | Python | Concluído | Importado | Coleta oficial com 30 s aceita e restauração verificada; tentativa anterior de 60 s falhou por memória e foi preservada como diagnóstico. |
| pytest | Python | Coleta cancelada por custo | Pendente | `pytest-collection-2026-11-08-a` foi cancelada em 11/11 por custo. Havia 974 resultados parciais, incluindo 1 timeout; sem aceite. |
| httpx | Python | Concluído | Importado | Coleta do piloto aceita e restaurada na âncora da seleção; considerada concluída por decisão do usuário, preservando o contrato original de timeout. |
| spring-security | Java | Aguardando preparação | Pendente | Receita executável, baseline e qualificação pendentes. |
| spring-batch | Java | Aguardando preparação | Pendente | Receita executável, baseline e qualificação pendentes. |
| spring-session | Java | Aguardando preparação | Pendente | Receita executável, baseline e qualificação pendentes. |
| commons-configuration | Java | Concluído | Importado | Coleta aceita nas cinco condições; pacote local importado, sem restauração nesta recuperação. |
| aiohttp | Python | Aguardando preparação | Pendente | Receita executável, baseline e qualificação pendentes. |
| django | Python | Decisão de ambiente pendente | Pendente | Escolha do runtime adiada; permanece no corpus. |
| celery | Python | Coleta sem processo ativo | Pendente | Em 14/11, controle da coleta registra `running`, mas o PID registrado não existe, não há contêiner ativo nem resultado final; exige diagnóstico. Tentativa usa 1 worker e 300 s. |
| sqlalchemy | Python | Aguardando preparação | Pendente | Receita executável, baseline e qualificação pendentes. |
| pydantic | Python | Aguardando preparação | Pendente | Receita executável, baseline e qualificação pendentes. |

## Referências e manutenção

O [catálogo](../../../data/experiments/mutation/catalog.csv) identifica os pacotes importados; cada pacote contém sua decisão, métricas e insumos congelados. O [inventário](../../../tools/mutation-analysis/projects/campaign-2026-10-31/inventory.csv) registra os 44 projetos.

Atualizar a data e distinguir coleta, aceite, arquivamento, importação e restauração. Os estados de execução são observações históricas, não consultas em tempo real.
