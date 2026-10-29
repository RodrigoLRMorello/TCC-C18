# Prova real do transporte S3 — 25/10/2026

Envio, releitura SHA-256, repetição idempotente, proteção condicional do recibo
e importação local foram aprovados no S3 real. A prova utilizou AWS CLI
`2.37.12`, perfil `tcc`, região `us-east-2` e o bucket
`tcc-c18-mutation-150444860789-us-east-2`.

Os objetos estão sob `mutation/validation-2026-10-25/`, separados do futuro
lote científico. Não houve coleta de candidatos, alteração de IAM, execução
nova de mutação, publicação Git/LFS, commit ou limpeza de evidências.

## Pacotes e resultados

| Caso | Pacote | Bytes do pacote | Objetos, incluindo recibo | Partes do arquivo de reprodução |
| --- | --- | ---: | ---: | ---: |
| Pequeno | Diagnóstico Python, schema 1 | 154.144 | 6 | 1 |
| Multipart | Fixture nativa Python/Cosmic Ray, schema 2 | 68.295.400 | 8 | 9 |

O diagnóstico foi construído para a prova, com Git e empacotador reais, sem
executar mutação. O caso multipart transportou o pacote nativo já preservado
na validação anterior. Nenhum arquivo desse pacote original foi modificado.

Ambos passaram por `upload-package`, repetição do envio, `import-s3-package`,
repetição da importação e `verify-package` do conteúdo importado. As listagens
antes/depois da repetição mantiveram chaves, tamanhos, ETags e horários de
modificação. Uma tentativa direta de criação do recibo com `If-None-Match: *`
foi rejeitada com `PreconditionFailed`, sem sobrescrever o objeto existente.

O transportador relê todos os arquivos e confere SHA-256 e tamanho, incluindo
o manifesto. A importação também verifica os inventários internos dos arquivos
compactados. Os inventários completos antes/depois comprovam igualdade entre
pacotes de origem e importados. A cópia local do recibo corresponde ao recibo
do envio. O catálogo possui uma entrada por pacote, sem duplicação.

`HeadObject --part-number 1` confirmou `PartsCount=9` no arquivo de reprodução
maior e SSE-S3 `AES256`. A integridade usa os SHA-256 do manifesto; o ETag é
usado na comparação de metadados, sem substituí-los.

## Identidade e localização das evidências

SHA-256 do controlador de transporte, inalterado durante as provas:

```text
820c40bb66d3666442e6f5baf600a4da06a0dbb1ae617d50b39c06d482473f7d
```

O pacote nativo mantém seu controlador arquivado
`bfb603ca41ff15c2a9d24f608be28e23902bcdaca00d9ee6d25b16d21cbc89cf`.
Transportar um pacote selado não exige reescrever seu hash ou suas decisões
para coincidir com o transportador atual.

- [Conclusão e hashes dos resultados](../../../qualification-artifacts/s3-live-2026-10-25/closure.json).
- [Prova pequena](../../../qualification-artifacts/s3-live-2026-10-25/attempt-3/small/validation.json).
- [Prova multipart](../../../qualification-artifacts/s3-live-2026-10-25/attempt-3/multipart/validation.json).
- [Script da prova](../../../qualification-artifacts/s3-live-2026-10-25/validate.py).
- [Catálogo observado](../../../qualification-artifacts/s3-live-2026-10-25/catalog.csv).

Cada diretório de caso conserva `operations.json`, argumentos e códigos de
saída, stdout/stderr por operação, listagens antes/depois, inventário de origem,
metadados `archive-head` e recibo de transporte. Não há credenciais nos registros.

Os pacotes importados estão na coleção versionável:

Os pacotes técnicos usados nessa prova foram retirados da coleção científica
na limpeza de 29/10/2026. Os registros compactos ficam em
[`mutation-validation/`](../../../data/experiments/mutation-validation/README.md).
As fixtures são reconstruídas pelos testes; seus resultados não entram no corpus.

Os READMEs dos lotes identificam essas provas como infraestrutura. O diagnóstico
permanece `not-evaluated`; o `accepted` do pacote nativo é a decisão anterior
da fixture, preservada sem nova aprovação. Ambos ficam fora das métricas do
corpus científico. Recibos posteriores estão em `data/experiments/mutation-transfers/`.

## Tentativas anteriores e ajuste da instrumentação

A primeira tentativa parou antes do envio: o script da prova serializou um
campo vazio não permitido na configuração. A fixture foi corrigida; a saída
original foi preservada em `attempt-1/small/`.

Em `attempt-2/small/`, envio, repetições e importação passaram. A consulta extra
`GetObjectAttributes` foi negada pelas permissões efetivas do perfil. As opções
eram usar `HeadObject`, já necessário ao transporte, ou ampliar permissões para
a consulta adicional. Foi usado `HeadObject --part-number 1`, sem alterar IAM
ou o transportador. A resposta da AWS preservada comprova as partes multipart.

A tentativa final pequena reutilizou o mesmo pacote selado, sem reconstruir
sua identidade nem sobrescrever os controles anteriores. Todos os casos
finais foram registrados em saídas novas sob `attempt-3/`. As falhas anteriores
não foram reclassificadas como aprovações.

## Volume, custos e limites

Foram preservados 14 objetos, totalizando 68.450.696 bytes no S3, incluindo os
dois recibos. Cada caso completo relê o conteúdo no envio e em sua repetição e
baixa o pacote nas duas importações. Há armazenamento, requisições e tráfego;
o valor monetário efetivo não foi apurado. A referência é a
[tarifação S3](https://aws.amazon.com/s3/pricing/). Nenhum objeto foi apagado.

Esta prova cobre o operador Windows e suas permissões efetivas. Não cobre
credenciais/funções IAM dos futuros workers EC2, execução em duas VMs,
recuperação após queda de rede real, publicação remota Git LFS ou uma nova
auditoria nativa das ferramentas. Os testes locais continuam cobrindo falhas
simuladas; os resultados científicos originais permanecem no pacote.

O [envio e a recuperação remotos Git LFS](lfs-live-validation-2026-10-25.md)
foram validados posteriormente, sem publicar commits. A próxima etapa
operacional é implementar o coordenador das duas VMs, seguido de um lote
piloto real Java/Python.

Referências: [contrato de transporte](s3-transport-pt-br.md),
[preparação do bucket](s3-bucket-2026-10-25.md),
[validação local](s3-transport-validation-2026-10-25.md) e
[metadados multipart com HeadObject](https://docs.aws.amazon.com/cli/latest/reference/s3api/head-object.html).
