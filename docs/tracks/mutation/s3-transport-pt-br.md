# Transporte S3 e Git LFS

O controlador usa AWS CLI v2, mantendo apenas biblioteca padrão em Python. O
mesmo transporte atende Java e Python e não altera o aceite ou o conteúdo dos
pacotes. Arquivos nativos numerosos ficam nos arquivos compactados, evitando
milhares de objetos S3 separados.

```sh
mutation-analysis upload-package --package PACKAGE --destination s3://BUCKET/mutation --receipt CONTROL/s3.json --region us-east-2
mutation-analysis import-s3-package --source s3://BUCKET/mutation/BATCH/PROJECT/ATTEMPT/transfer.json --destination data/experiments/mutation --region us-east-2
```

Substituir os placeholders. Localmente, usar um perfil autenticado; na EC2,
credenciais temporárias da função IAM. O bucket deve ser privado, com HTTPS e
acesso de leitura/escrita limitado aos prefixos necessários. O transporte não
requer permissão de exclusão de objetos.

O envio verifica o pacote local, publica os arquivos, relê os objetos e confere
SHA-256 antes de criar o recibo remoto. Uma identidade de lote/projeto/tentativa
não pode receber outro conteúdo. Falhas preservam o pacote para reenvio; não
reexecutam mutantes. A importação verifica os arquivos temporários e grava
o pacote em `mutation/<projeto>/<lote>/<tentativa>/` e o recibo em
`mutation-transfers/<projeto>/<lote>/<tentativa>/s3.json`. As chaves S3
mantêm a ordem lote, projeto e tentativa.

Os arquivos evidence.tar.gz, reproduction.tar.gz e source.tar.gz dos contextos
de construção usam Git LFS. Documentos pequenos continuam em Git comum, com
bytes preservados. Após clonar, executar git lfs pull antes de usar os arquivos.
A publicação requer os ponteiros e os objetos LFS; remover um piloto da branch
não reescreve o histórico nem exclui objetos remotos.

O [guia de reprodução](reproducibility-pt-br.md) explica a restauração. O
[guia de duas VMs](two-vm-coordination-pt-br.md) descreve limpeza após confirmação,
parada dos workers e importação serial.
