# Validação local do transporte S3 e Git LFS — 25/10/2026

**Prova posterior concluída:** o [bucket foi preparado](s3-bucket-2026-10-25.md)
e a [prova real S3](s3-live-validation-2026-10-25.md) aprovou envio, repetição,
importação e multipart. Os resultados abaixo descrevem a validação local
anterior, sem reclassificar seus testes como operações na AWS.

Envio e importação S3 estão implementados com AWS CLI v2. Os testes locais
passaram; à época, a prova no serviço real dependia de bucket/prefixo e perfil.
Não houve acesso à conta AWS, envio remoto, coleta de candidatos, stage ou
commit no repositório do projeto.

## Resultados e identidade

SHA-256 do controlador entregue, da suíte Linux e da prova LFS registrada:

```text
820c40bb66d3666442e6f5baf600a4da06a0dbb1ae617d50b39c06d482473f7d
```

| Verificação | Contabilizados | Aprovados | Ignorados | Falhas/erros |
| --- | ---: | ---: | ---: | ---: |
| Suíte padrão Linux | 312 | 293 | 19 | 0 |
| Git LFS real em fixture Windows, com registro próprio | 1 | 1 | 0 | 0 |

Os 19 casos ignorados em Linux são 18 testes nativos opcionais e a prova LFS,
pois a imagem de validação não possui Git LFS. A prova Windows cobre esse
último caso. Os testes focados anteriores também passaram: 20 casos de
transporte, cliente AWS CLI, LFS e arquitetura. Não somar essas contagens como
coberturas independentes: há sobreposição.

A primeira execução focada no sandbox Windows encontrou `WinError 5` no hard
link usado pela publicação imutável existente. A execução com a permissão
necessária passou, sem trocar esse mecanismo por uma escrita permissiva.

## Evidências

- [Resultado Linux](../../../qualification-artifacts/s3-transport-2026-10-25/attempt-1/validation/validation.json)
  e [log completo](../../../qualification-artifacts/s3-transport-2026-10-25/attempt-1/validation/tests.log).
- [Preparação isolada](../../../qualification-artifacts/s3-transport-2026-10-25/attempt-1/setup.json)
  e [script de validação](../../../qualification-artifacts/s3-transport-2026-10-25/validate.py).
- [Resultado Git LFS](../../../qualification-artifacts/s3-transport-2026-10-25/lfs-windows/validation.json)
  e [log](../../../qualification-artifacts/s3-transport-2026-10-25/lfs-windows/tests.log).

A suíte Linux usa um volume novo, a imagem local
`tcc-mutation-validation-controller:20261024-buildx` e os metadados Git
originais montados somente para leitura. Não recebe credenciais AWS nem socket
Docker. A cópia de fontes e os logs foram preservados no diretório da tentativa;
o contêiner encerrado e seu volume também permanecem disponíveis.

## Comportamentos comprovados

Pacotes automáticos Java/Python e diagnósticos atravessam uma fronteira S3
simulada. A verificação de arquivos compactados, os inventários, a importação
e o catálogo são reais. Os bytes e o estado científico anterior são preservados.

Os testes exercitam interrupção sem confirmação, repetição sem reenviar objetos
íntegros, corrupção na releitura/download, manifesto alterado, conflito de
identidade, publicação concorrente do recibo, recibos inválidos e erros da CLI.
Processos Python locais comprovam leitura em blocos, limite de tamanho,
encerramento por timeout e tratamento de stderr sem expor seu conteúdo bruto.
O guard de arquitetura e a instalação fora do checkout integram a suíte padrão.

Git LFS real executou clean/smudge em um repositório temporário, sem remoto ou
commit. Seu índice contém ponteiros para os dois arquivos compactados; os
documentos pequenos conservam bytes originais e o checkout recupera os arquivos
mesmo com `core.autocrlf=true`. O índice do projeto não foi alterado.

O ambiente Windows possui AWS CLI `2.37.12` e Git LFS `3.4.1`. O comando local
`aws s3api put-object --generate-cli-skeleton input` confirmou o campo
`IfNoneMatch`, sem fazer requisição ao serviço. Esses dados não comprovam
credenciais válidas, permissões IAM ou cotas disponíveis.

## Limites e próximo passo

Não foram reexecutados os testes nativos PIT/Cosmic Ray; as provas anteriores
pertencem ao hash documentado em seu próprio registro. A suíte atual usa
fixtures sintéticas e não aceita nenhum candidato científico.

A próxima prova deve enviar um pacote pequeno a um prefixo autorizado,
conferir releitura e recibo, repetir o envio e importar do S3. Usar depois um
pacote que exercite multipart. Registrar região, versões, resultado e hashes,
sem credenciais. Nenhuma limpeza automática ocorrerá nesta etapa.

Publicação dos objetos no servidor Git LFS, cotas do provedor, provisão e lote
com duas VMs continuam separados dessa validação local.

Referências: [contrato e comandos](s3-transport-pt-br.md),
[reprodução](reproducibility-pt-br.md) e
[validação anterior das decisões](automatic-decisions-validation-2026-10-25.md).
