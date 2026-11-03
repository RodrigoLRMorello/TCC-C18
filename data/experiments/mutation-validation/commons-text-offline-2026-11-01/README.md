# Commons Text com execução sem internet

A adaptação segue a abordagem já usada no HTTPX: manter o isolamento de rede e
omitir somente os testes que dependem de serviços externos. Commons Text não
tem uma marcação de rede equivalente à do HTTPX, por isso foram adicionadas
duas anotações `@Disabled`, com justificativas explícitas:

| Classe | Método | Dependência |
| --- | --- | --- |
| `StringSubstitutorWithInterpolatorStringLookupTest` | `testDnsLookupAddress` | DNS de `apache.org` |
| `lookup.UrlStringLookupTest` | `testHttpScheme` | Páginas HTTPS da Apache e do Google |

A desativação anterior de `TextStringBuilderTest.testOutOfMemoryError` permanece,
totalizando três métodos adaptados. As classes e os demais métodos continuam
disponíveis. Os 16 testes que falharam apenas por falta de resolução do hostname
local não foram omitidos: o wrapper fornece à JVM um arquivo de hosts com o
nome real do contêiner associado a loopback.

O controlador mantém `--network none`. Baseline, compilação para mapeamento e
PIT usam os mesmos patches e o mesmo resolvedor local em comandos `--offline`.
A construção da imagem mantém a resolução normal para baixar dependências.
Esse tratamento fica na [receita do projeto](../../../../tools/mutation-analysis/projects/commons-text/README.md),
sem modificar o controlador, o código de produção ou o checkout original.

Os patches e os hashes dos três arquivos antes/depois integram o contexto de
build preservado no pacote reproduzível. As comparações entre janelas usam a
mesma suíte adaptada; seus resultados não representam a suíte upstream completa.

## Validação

Os sete testes de regressão passaram. Cobrem alterações restritas aos métodos
autorizados, reaplicação, recusa de fontes divergentes/parcialmente adaptadas,
preservação dos argumentos e das opções Java, uso do resolvedor em `--offline`
e `-o`, e resolução normal para download de dependências.

A baseline offline da tentativa `commons-text-offline-20261101-b` concluiu:
1.989 testes registrados, 1.983 aprovados, zero falhas, zero erros e seis omissões.
Os 16 testes de hostname continuaram habilitados e passaram. As omissões são os
três métodos autorizados, dois abortos de memória previstos pelo código original
e uma condição original de acesso ao módulo Java. A qualificação foi bloqueada
na leitura dos pacotes Java, antes de executar mutantes. A
[tentativa anterior](../commons-text-memory-test-2026-11-01/README.md), com os
18 erros de DNS/HTTPS, foi preservada. Uma construção intermediária mostrou que
o resolvedor local não deve ser aplicado ao download Maven; essa falha também
foi preservada com os insumos executados. Não houve mudança no lote ativo nas VMs.

## Bloqueio da qualificação

O controlador rejeita escapes Unicode ASCII em qualquer parte do código de
produção antes de identificar a declaração `package`. `StringEscapeUtils.java`
usa literais válidos de controle, como `"\u0000"`, `"\u0001"` e `"\u000B"`.
A compilação e a baseline passaram, mas a verificação conservadora do mapeamento
recusa esse arquivo. O motivo nativo é
`Unicode-escaped Java source needs explicit package verification`.

A correção desse leitor é uma etapa adicional. O projeto permanece sem
prontidão para coleta, e nenhum arquivo de produção foi excluído ou modificado
para contornar o bloqueio. As adaptações de memória/rede estão validadas.

## Evidência recuperada

[validation.json](validation.json) resume os estados, contagens, imagem,
controlador e checksum. [commons-text-qualification.tar.gz](commons-text-qualification.tar.gz)
tem aproximadamente 1,35 MiB e 344 arquivos sob regra Git LFS; seus membros
foram conferidos por SHA-256 após a compactação e a recuperação.

| Caminho no arquivo | Conteúdo |
| --- | --- |
| `output/commons-text/` | Escopos, imagem, baseline aprovada, compilação e decisão de qualificação bloqueada |
| `workspaces/commons-text/build-context/` | Receita congelada, fontes, patches, hashes e testes de regressão |
| `checks/` | Sete regressões aprovadas e XMLs JUnit da construção da imagem |
| `control/`, `logs/`, `native-results.json` | Configuração, triagem, comandos e tempos |
| `diagnostics/first-build/` | Falha intermediária de download Maven e seus insumos originais |
| `replay/` | Helpers utilizados nesta preparação e no arquivamento |
| `archive-manifest.json` | Hashes individuais dos membros |

Os XMLs em `checks/` pertencem à construção da imagem. A baseline offline
independente tem seus próprios logs e recibos em `output/commons-text/baseline/`.
O checkout original permaneceu limpo e os insumos executáveis foram comparados
com a receita congelada, sem divergências. O controlador usado está preservado
na [validação de compatibilidade](../preparation-compatibility-2026-10-31/README.md).

Este registro é de preparação técnica. Coleta oficial, aceite científico e
restauração de um pacote oficial com a nova receita são etapas posteriores.
