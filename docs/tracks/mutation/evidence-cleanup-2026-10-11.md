# Limpeza de evidências de mutação em 11 de outubro de 2026

Este documento registra as evidências locais removidas por decisão do
responsável. Os arquivos brutos eram ignorados pelo Git e não podem ser
recuperados pelo histórico do repositório. Os resumos abaixo não substituem
recibos nativos ou resultados científicos.

## Evidência preservada e aprovada

A única execução preservada é a coleta oficial do HTTPX em
`qualification-artifacts/mutation-m16/httpx-official-equivalent-2026-10-10-200925`.

- Projeto: HTTPX no commit `b5addb64f0161ff6bfe94c124ef76f6a1fba5254`.
- Ferramenta: Cosmic Ray 8.7.0.
- Modo: `official`, com três repetições completas e estáveis para cada uma das
  janelas `full`, `3`, `6`, `9` e `12`.
- Exceção autorizada: suíte sem os cinco testes marcados como `network` e imagem
  com a correção de encerramento dos iteradores do HTTPcore.
- Revalidação: aceita em 11 de outubro de 2026 com tolerância absoluta de
  `1e-6` segundo e tolerância relativa zero. A revalidação confirmou que as
  evidências originais permaneceram inalteradas.

Os harnesses HTTPX necessários para reconstruir a imagem-base, aplicar a
correção e auditar a coleta oficial também foram preservados.

## Execuções e evidências removidas

### HTTPX de desenvolvimento concluído

`httpx-2026-10-10-httpcore-fix-development-152241` concluiu uma repetição de
desenvolvimento para cada janela, mas não era a coleta oficial de três
repetições. Seus 2.344 arquivos, aproximadamente 87,34 MiB, foram removidos
depois da aprovação da coleta oficial que o substituiu.

### Werkzeug

`werkzeug-2026-10-06-short-214807` concluiu validação, escopos, baseline e uma
amostra técnica. O baseline executou 1.064 testes, a enumeração encontrou 744
oportunidades e a amostra de dez mutantes resultou em seis mortos, três
sobreviventes e um timeout. As execuções de desenvolvimento permaneceram
incompletas e nenhuma coleta oficial foi aprovada. Seus 3.477 arquivos,
aproximadamente 121,65 MiB, e o harness correspondente foram removidos.

### Tentativas HTTPX falhas ou substituídas

- `httpx-2026-10-10-development-1500`: baseline com 1.413 testes aprovados,
  três falhas de rede e uma instabilidade Trio; nenhuma mutação iniciada.
- `httpx-2026-10-10-offline-baseline-1515`: baseline sem testes `network`,
  ainda bloqueado pela instabilidade Trio; nenhuma mutação iniciada.
- Três verificações transitórias do launcher HTTPcore: falhas em `startup` ou
  `validate`, sem resultados de mutação.
- `httpx-official-2026-10-10-175408`: falha em `record-approval` porque a imagem
  reconstruída diferia da imagem autorizada; nenhuma repetição oficial iniciada.

### Evidências preliminares

Também foram removidos os conjuntos `candidate-selection-2026-10-03`,
`no-candidates-2026-10-03`, o corpus M13 sem candidatos e o arquivo temporário
de migração Azure-AWS. Eles documentavam seleção ou bloqueios preliminares, não
uma execução aceita.

## Harnesses removidos

Foram removidos os harnesses da primeira tentativa HTTPX, da preparação
oficial substituída, da primeira tentativa oficial e do Werkzeug. O harness
offline do HTTPX foi mantido somente como entrada para reconstruir a imagem-base
da coleta aprovada; seus artefatos de execução falha não foram preservados.
