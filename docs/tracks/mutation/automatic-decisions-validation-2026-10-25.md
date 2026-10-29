# Validação das decisões automáticas — 25/10/2026

A política fixa `automatic-decisions-v1` passou pela suíte padrão e por duas
provas nativas de reprodução. Os recibos automáticos não atribuem responsável.
As provas usam fixtures pequenas; nenhum repositório do corpus foi coletado ou
aceito por esta validação. Não houve acesso à AWS nem execução em duas VMs.

## Controlador e resultados

SHA-256 do controlador entregue, das duas etapas finais e dos pacotes nativos:

```text
bfb603ca41ff15c2a9d24f608be28e23902bcdaca00d9ee6d25b16d21cbc89cf
```

| Etapa | Casos contabilizados | Aprovados | Ignorados | Falhas/erros |
| --- | ---: | ---: | ---: | ---: |
| Suíte padrão Linux | 294 | 276 | 18 | 0 |
| Reprodução nativa automática Java/PIT e Python/Cosmic Ray | 2 | 2 | 0 | 0 |

Os 18 casos opcionais ignorados não são aprovações. O gate nativo histórico de
14 casos e os dois casos nativos de reprodução com aprovação histórica não
foram reexecutados nesta validação final.

Os testes cobrem prontidão e aceite sem aprovação humana, vínculo individual
com a triagem, imutabilidade, alterações de contexto, evidência incompleta,
processamento individual com a outra linguagem ausente e preservação no pacote.
Escore zero e observações divergentes toleradas pelo consenso são aceitos com
ressalvas. O guard de arquitetura integra a suíte padrão.

## Provas e artefatos preservados

A [conclusão verificável](../../../qualification-artifacts/automatic-decisions-2026-10-25/attempt-2/closure.json)
reúne o hash do controlador, as contagens e a verificação dos pacotes copiados.
Os [resultados padrão](../../../qualification-artifacts/automatic-decisions-2026-10-25/attempt-2/validation/standard/validation.json)
e [resultados nativos](../../../qualification-artifacts/automatic-decisions-2026-10-25/attempt-2/validation/native/validation.json)
têm logs adjacentes. O script
[`validate.py`](../../../qualification-artifacts/automatic-decisions-2026-10-25/validate.py)
e o [contexto da tentativa](../../../qualification-artifacts/automatic-decisions-2026-10-25/attempt-2/setup.json)
registram a execução.

Cada prova nativa executou baseline, qualificação, três repetições oficiais,
relatório e aceite, empacotamento com imagem real, importação e restauração.
A restauração usou o controlador arquivado para reauditar a evidência. Os bytes
nativos permaneceram iguais e os pacotes copiados foram verificados novamente.

| Prova | Diretório local do pacote | Tamanho total dos arquivos |
| --- | --- | ---: |
| Java/PIT | [`native/java/package/`](../../../qualification-artifacts/automatic-decisions-2026-10-25/attempt-2/native/java/package/) | 419.394.712 bytes |
| Python/Cosmic Ray | [`native/python/package/`](../../../qualification-artifacts/automatic-decisions-2026-10-25/attempt-2/native/python/package/) | 68.295.400 bytes |

Os hashes dos manifestos estão em `closure.json`. Os diretórios adjacentes
preservam `validation.json`, `restoration.json` e os logs da auditoria.
Os pacotes contêm arquivos compactados de evidências e de reprodução; imagens
e dados nativos não foram descartados para reduzir seu tamanho.

## Tentativa inicial e limites

A [primeira tentativa](../../../qualification-artifacts/automatic-decisions-2026-10-25/attempt-1/)
foi preservada. Sua suíte padrão registrou dois erros de preparação: faltavam
o documento de especificação e os metadados Git originais no contexto copiado.
Os dois testes nativos passaram com um hash anterior, que não substitui a prova
final. Após corrigir o contexto e incluir os guias automáticos no pacote,
a segunda tentativa repetiu integralmente as duas etapas com o hash acima.

O contrato histórico permanece legível. A restauração ainda exige o caminho
absoluto original livre, conforme o guia de reprodução. A publicação remota de
arquivos grandes, o transporte S3 e a coordenação de duas VMs são etapas
posteriores. Falha no armazenamento não altera a decisão científica, mas impede
tratar a evidência como arquivada e liberada para limpeza.

Referências: [guia operacional](automatic-decisions-pt-br.md),
[decisões e justificativas](automatic-decisions-plan-pt-br.md) e
[reprodução](reproducibility-pt-br.md).
