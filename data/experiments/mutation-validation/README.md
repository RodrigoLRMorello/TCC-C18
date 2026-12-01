# Validação dos experimentos de mutação

Cada pasta de projeto apresenta a última execução documentada e seus
comprovantes essenciais. Use o [controle dos projetos](../../../docs/tracks/mutation/controle-projetos-pt-br.md)
para acompanhar preparação, qualificação, coleta e aceite. As métricas e os
pacotes para reprodução ficam na [coleção de resultados](../mutation/README.md).

## Projetos

- [aiohttp](aiohttp/README.md)
- [ansible](ansible/README.md)
- [celery](celery/README.md)
- [commons-codec](commons-codec/README.md)
- [commons-configuration](commons-configuration/README.md)
- [commons-csv](commons-csv/README.md)
- [commons-math](commons-math/README.md)
- [commons-text](commons-text/README.md)
- [fastapi](fastapi/README.md)
- [gson](gson/README.md)
- [guava](guava/README.md)
- [httpx](httpx/README.md)
- [jackson-databind](jackson-databind/README.md)
- [jsoup](jsoup/README.md)
- [junit5](junit5/README.md)
- [keras](keras/README.md)
- [luigi](luigi/README.md)
- [matplotlib](matplotlib/README.md)
- [maven](maven/README.md)
- [mockito](mockito/README.md)
- [pydantic](pydantic/README.md)
- [pytest](pytest/README.md)
- [sanic](sanic/README.md)
- [spacy](spacy/README.md)
- [spring-batch](spring-batch/README.md)
- [spring-session](spring-session/README.md)
- [werkzeug](werkzeug/README.md)

## Campanha e ferramenta

- [Campanha de mutação](campaign/README.md)
- [Validação técnica do fluxo](tool-validation/README.md)

## Arquivo histórico

As cópias locais ficam na pasta irmã do checkout `TCC-C18-mutation-validation-archive/`. Cada lote tem `history.tar`, `inventory.csv` e `history.tar.sha256`. O inventário registra o caminho original relativo a esta pasta e o SHA-256 de cada arquivo recuperável.

- `validation-2026-11-28/` reúne tentativas anteriores, capturas de transferência, logs, imagens e insumos congelados. SHA-256 do TAR `ae750765daa5435f568f8688ddb211f5b5d88b874fde0f42977f1df739cc0cb4`.
- `validation-2026-12-01/` reúne os registros avulsos do fim da campanha, incluindo preparações e diagnósticos de aiohttp, Celery e pytest e estudos preliminares de Luigi e Scrapy. SHA-256 do TAR `0436c09a770e3499b891d678836b46e6d40305e47244318dae1e867f76d6a366`.

Para recuperar um arquivo, procure o caminho original no inventário, confira o SHA-256 do TAR e extraia a entrada em uma pasta de trabalho separada.
