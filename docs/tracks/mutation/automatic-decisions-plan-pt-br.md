# Plano de decisões automáticas da trilha de mutação

Atualizado em 25/10/2026. A opção A foi escolhida: uma política explícita com
critérios fixos, sem responsável atribuído e sem aprovação por execução.
A implementação passou pela suíte padrão e por duas provas nativas de pacote e
restauração, conforme o [registro de validação](automatic-decisions-validation-2026-10-25.md).
S3 foi integrado e [validado posteriormente](s3-live-validation-2026-10-25.md);
a coordenação de duas VMs continua posterior. O
[guia operacional](automatic-decisions-pt-br.md) descreve os campos e artefatos
implementados.

## Decisões adotadas

- Uma única política: `automatic-decisions-v1`. Sem perfis por projeto,
  limiares configuráveis ou framework de regras.
- Usar os comandos existentes. `qualify` registra prontidão e `report`
  finaliza a auditoria e o aceite, sem comando adicional de aprovação.
- Não gerar `responsible`, responsável fictício ou assinatura humana.
  Aprovações antigas permanecem somente no contrato histórico.
- Reusar baseline, auditoria técnica, auditoria nativa e
  `conclusive-consensus-v1`, sem duplicar parsing ou cálculos científicos.
- Registrar conflitos, recuperações, inconclusivos e escores indefinidos como
  ressalvas. Não impor escore mínimo nem exigir estabilidade estrita onde o
  consenso vigente admite divergência.
- Bloquear quando falta evidência essencial, quando uma repetição está
  incompleta ou quando os resultados não correspondem ao contexto/evidência.
  Falhas de armazenamento não alteram o aceite científico.

## Fluxo implementado

`validate → scopes → baseline → qualify/prontidão → run official → report/aceite → package`

A configuração seleciona explicitamente a política automática. A referência
individual é a URL exata no CSV de triagem: configuração e recibos guardam
identificador e hashes, sem duplicar linhas extensas. Não se inventam comandos,
harnesses ou novos critérios para selecionar candidatos.

`decisions/policy.json`, `collection.json` e `acceptance.json` são imutáveis e
ficam dentro da saída de cada projeto. Seus formatos são pequenos e
idempotentes. Os controles nativos já conservam os horários, sem um relógio
adicional ou identidade de pessoa nas decisões.

## Implementação e fronteiras

| Parte | Solução |
| --- | --- |
| Política | `acceptance/policy.py`: identificador, critérios fixos e referência ao consenso. |
| Recibos | `acceptance/decisions.py`: vínculo com evidência, leitura e publicação imutável. |
| Prontidão | Reutilizar `execution/prerequisites.py` depois da auditoria técnica e registrar o resultado da qualificação. |
| Aceite | `acceptance/candidate.py`: auditoria individual existente e finalização automática. |
| Relatórios | Separar a construção somente de leitura em `reporting/document.py`; o publicador pode finalizar o aceite sem ciclos. |
| Consolidação | Decisão individual não depende da outra linguagem; registrar cobertura Java/Python separadamente. |
| Reprodução | Schema 2 copia e verifica decisões automáticas; schema 1 permanece legível com seus limites originais. |

Não acrescentar serviço externo, banco, cache persistente de auditoria ou
múltiplos mecanismos de autorização automática. Consumidores reutilizam a
mesma decisão e seus vínculos; o relatório não repete sua leitura para cada
repetição. A auditoria de resultados nativos permanece nos pontos em que é
necessária para emitir e conferir o aceite.

## Verificação

Os testes cobrem:

1. Java e Python passam pelo fluxo sem arquivo de aprovação humana e sem
   campo de responsável nos novos recibos.
2. Escore zero e divergências toleradas são aceitos com ressalvas; evidência
   incompleta não produz resumo oficial nem aceite.
3. Configuração, triagem, política ou resultados alterados não reutilizam uma
   decisão de outro contexto.
4. Projeto válido continua processável com a outra linguagem ainda ausente;
   isso não declara completo o corpus científico.
5. Pacote, importação e restauração preservam política, decisões e bytes
   nativos; o controlador arquivado reproduz a auditoria.
6. A suíte padrão, o guard de arquitetura e provas nativas pertinentes passam
   com o hash do controlador entregue. Fixtures não aceitam candidatos reais.

## Próximas integrações

O [transporte S3 e Git LFS](s3-transport-pt-br.md) foi implementado após este
plano, com validação local e [prova real S3](s3-live-validation-2026-10-25.md)
concluídas. O [envio e a recuperação remotos Git LFS](lfs-live-validation-2026-10-25.md)
também passaram; a publicação dos ponteiros e metadados em commit ainda é
necessária para recuperar a coleção por clone comum. A coordenação de duas
VMs foi implementada em 28/10/2026, conforme o
[guia operacional](two-vm-coordination-pt-br.md). A próxima etapa é o piloto
real com acessos, ambientes e capacidade definidos para as duas EC2.
A limpeza somente pode
ocorrer depois da confirmação de arquivamento. Falhas anteriores aos
pré-requisitos de um pacote diagnóstico precisam conservar seus controles.

Referências: [arquitetura](architecture-pt-br.md),
[protocolo](protocol-proposal-pt-br.md),
[fluxo](optimized-flow-pt-br.md) e [pacotes](reproducibility-pt-br.md).
