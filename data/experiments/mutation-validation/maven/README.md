# Maven

A coleta `maven-core-collection-large-20261124-a` usou dois workers, timeout nativo do PIT por teste e limite de 3.600 s por condição. As cinco condições atingiram esse limite. Estado nativo `failed`, código 1 e sem aceite.

O PIT 1.24.0 registrou saídas de minions como `MEMORY_ERROR` em todas as condições (553/596/606/583/555 ocorrências na integral e nas janelas 3/6/9/12). Os recibos registraram `OOMKilled=false`. O XML capturado estava incompleto, e a causa específica nos processos filhos permanece indeterminada. Os números são ocorrências de log.

No arquivo histórico, `maven-home-fix-2026-11-22/` contém o relato, as configurações da execução, a imagem e o pacote qualificado. O registro informa evidências restantes no EBS.

[Localização do arquivo histórico](../README.md#arquivo-historico).
