# Transporte S3 e Git LFS da trilha de mutação

Implementação de 25/10/2026. O controlador Python chama AWS CLI v2 e reutiliza
`verify-package` e o importador local. Não depende de boto3. O mesmo contrato
transporta pacotes Java/PIT e Python/Cosmic Ray, oficiais ou diagnósticos.

## Decisões e justificativas

Foi escolhida a alternativa AWS CLI, em vez de SDK boto3 opcional, para manter
o controlador com biblioteca padrão e aproveitar a autenticação da CLI.
O transporte não modifica o pacote, não repete mutação nem concede aceite.
O aceite científico preservado e a confirmação de transporte são documentos
separados. Não há responsável atribuído ao recibo de transporte.

O novo código identifica um novo hash do controlador. Novas coletas precisam
de baseline e tentativa novos; hashes históricos não são reescritos. O
transporte de pacotes já selados continua independente desse hash atual, e a
restauração utiliza o controlador que o pacote preservou.

O pacote já possui arquivos compactados e um manifesto com SHA-256. Enviar
esses arquivos evita milhares de objetos nativos individuais e outra camada
de compactação. Os documentos pequenos continuam legíveis diretamente.

Cada tentativa é identificada por lote/projeto/tentativa. O hash do manifesto
isola conteúdos diferentes; um recibo publicado por criação condicional fixa
qual conteúdo foi confirmado para aquela identidade. Não há renomeação de
diretório no S3, catálogo compartilhado, fila, banco ou sincronização destrutiva.

## Pré-requisitos

- AWS CLI v2 no `PATH`, com suporte a `s3api put-object --if-none-match`.
- Bucket privado e prefixo disponíveis, preferencialmente em `us-east-2`.
- Na EC2, credenciais temporárias da função IAM; localmente, um perfil AWS.
- Permissões de leitura e escrita dos objetos no prefixo. `HeadObject` precisa
  distinguir ausência de acesso negado; permitir listagem limitada ao prefixo
  para que uma chave ausente seja reconhecida como tal. Não conceder exclusão
  de objetos ao transportador.
- Git LFS instalado no computador que publicará ou recuperará os pacotes.

O código não cria bucket, função IAM ou instâncias e não instala AWS CLI/Git
LFS. A autenticação usa a cadeia normal da CLI; chaves e tokens não entram em
JSONs, argumentos de credenciais, pacotes ou logs do controlador.

### Preparação do bucket

O transporte continua separado da provisão. O script auxiliar
[`prepare-s3-bucket.py`](../../../tools/mutation-analysis/aws/prepare-s3-bucket.py)
prepara um bucket dedicado em `us-east-2`, com nome derivado da conta retornada
pelo STS e prefixo `mutation/`. Exemplo a partir da raiz do projeto:

```sh
python -B tools/mutation-analysis/aws/prepare-s3-bucket.py --profile tcc --output qualification-artifacts/s3-bucket-2026-10-25/bucket.json
```

Aplica bloqueio público completo, ACLs desabilitadas, SSE-S3, exigência de HTTPS,
tags do projeto e aborto de uploads multipart incompletos após sete dias.
Não expira objetos completos. Operações no bucket conferem o proprietário
esperado; o recibo local registra as configurações relidas, sem credenciais.
O script não muda o plano da conta, não cria funções IAM nem habilita serviços
adicionais de logs. A [documentação dos scripts](../../../tools/mutation-analysis/aws/README.md)
explica repetição, falhas e custos.

O [registro de 25/10](s3-bucket-2026-10-25.md) confirma a criação e leitura
das configurações do bucket dedicado. Essa preparação não inclui envio de
pacotes; a [prova do transportador](s3-live-validation-2026-10-25.md) foi
concluída e registrada separadamente.

## Envio

Com um pacote já encerrado e verificado:

```sh
mutation-analysis upload-package --package PACKAGE --destination s3://BUCKET/mutation --receipt CONTROL/s3.json --region us-east-2
```

`PACKAGE`, `BUCKET` e `CONTROL` são placeholders. O recibo local precisa estar
fora do pacote imutável. `--profile PROFILE` é opcional; na VM não é necessário
quando a função IAM já fornece as credenciais. Os mesmos argumentos de perfil
e região são aceitos na importação.

```text
s3://<bucket>/mutation/<batch>/<project>/<attempt>/
  packages/<manifest-sha256>/
    manifest.json
    README.md
    decision.json
    summary.json                  # somente quando existente no pacote
    metrics.csv                   # somente quando existente no pacote
    evidence.tar.gz
    reproduction.tar.gz
  transfer.json
```

O envio verifica o pacote local e, para cada arquivo, envia se estiver ausente
e relê o objeto remoto inteiro para comparar SHA-256 e tamanho. A releitura
usa blocos, sem segunda cópia completa em disco ou arquivo inteiro em memória.
Arquivos existentes também são conferidos; divergência bloqueia em vez de
sobrescrever silenciosamente. AccessDenied ou credenciais expiradas não são
interpretados como objeto ausente.

Somente depois dessa conferência o controlador publica `transfer.json` com
`If-None-Match: *`, relê o recibo vencedor e preserva sua cópia local. Publicação
concorrente idêntica é aceita; conteúdo diferente para a mesma identidade
bloqueia. O namespace por hash separa arquivos de publicações conflitantes.
Essa imutabilidade é um contrato do transportador; não substitui controle de
acesso do bucket contra outros escritores.

O recibo determinístico tem `schema_version=1`, `state=verified`,
`verification=sha256-readback`, lote/projeto/tentativa, URI do pacote, hash do
manifesto, quantidade de arquivos e total de bytes. Horários operacionais podem
ficar nos logs do chamador, sem tornar a repetição do recibo não idempotente.
Não basta encontrar um arquivo no prefixo para considerar a tentativa arquivada.

## Download e importação no repositório

Usar a URI de `transfer.json` devolvida pelo envio:

```sh
mutation-analysis import-s3-package --source s3://BUCKET/mutation/BATCH/PROJECT/ATTEMPT/transfer.json --destination data/experiments/mutation --region us-east-2
```

O controlador verifica formato, identidade e localização do recibo, baixa o
manifesto em streaming, confere seu hash e valida seu contrato existente.
Baixa somente os arquivos declarados, em staging temporário, confere bytes e
inventários internos com `verify-package` e chama `import-package`.

O importador mantém seu contrato de escritor único, conflitos e idempotência:

```text
data/experiments/
  mutation/
    README.md
    catalog.csv
    <batch>/<project>/<attempt>/   # pacote original, sem novos arquivos
  mutation-transfers/
    README.md
    <batch>/<project>/<attempt>/s3.json
```

Para outro destino, a coleção de recibos será sua irmã `<destination>-transfers`.
Não alterar o pacote para inserir recibos posteriores: isso invalidaria o
manifesto. Se a cópia do recibo local falhar após uma importação válida,
repetir o comando completa a publicação idempotente, sem desfazer o pacote.
Somente um importador pode escrever na coleção local por vez.

## Arquivos grandes com Git LFS

`.gitattributes` associa `evidence.tar.gz` e `reproduction.tar.gz` dentro de
`data/experiments/mutation/` ao Git LFS. Manifestos, decisões, resumo, métricas,
catálogo e recibos continuam no Git comum. As duas coleções usam `-text` para
preservar os bytes mesmo com `core.autocrlf=true`.

Antes de versionar os primeiros pacotes, instalar os hooks locais com
`git lfs install`. Depois da importação, conferir `git lfs ls-files` ao preparar
o versionamento. O transportador não executa stage, commit ou push e não migra
histórico Git existente. O envio dos objetos LFS ocorre no fluxo de publicação
Git, separado do envio S3.

Ao clonar para reproduzir, usar Git LFS e executar `git lfs pull` para materializar
os arquivos antes de `verify-package` ou `restore`. Ponteiros não substituem os
arquivos compactados. Cotas e limites do provedor LFS precisam comportar os
pacotes medidos; o controlador não divide ou descarta evidências para contorná-los.

## Falhas, custos e escopo

A CLI usa tentativas de rede limitadas, timeouts de conexão/leitura e limite
de uma hora por processo. Erros retornam código não zero; não há confirmação
local nova se envio, releitura ou publicação final falhar. Repetir o transporte
reaproveita objetos íntegros; não retoma uma repetição oficial parcial.

Downloads temporários são descartáveis porque a fonte remota permanece
preservada. Pacotes originais e objetos remotos não são apagados pelo código.
Uma tentativa anterior pode conservar um recibo válido à época; uma auditoria
posterior com falha não reescreve esse documento histórico.

O transporte aceita diagnósticos suportados pelo empacotador. Falhas anteriores
a seus pré-requisitos continuam nos controles locais, sem confirmação falsa
de arquivamento e sem liberação para limpeza.

Recomenda-se HTTPS, Block Public Access, SSE-S3 e permissões restritas ao prefixo.
O envio solicita SSE-S3 e S3 Standard. Logs de acesso, eventos de dados CloudTrail
e métricas CloudWatch são recomendações operacionais separadas do aceite.
Uma regra de lifecycle pode abortar multipart uploads abandonados, sem expirar
pacotes completos. O módulo não aplica configurações da conta automaticamente.

Há custos de armazenamento, requisições e transferência. A confirmação inclui
uma leitura completa no S3; a importação realiza outro download. Git LFS tem
orçamento e cotas próprios, além do armazenamento S3. Não há estimativa de custo
ou capacidade de contas sem consulta do ambiente efetivo.

Provisão, distribuição entre duas VMs, limpeza e publicação Git automática
permanecem fora desta etapa. O futuro executor de lotes deve consumir a URI do
recibo confirmado. A verificação de transporte não substitui a auditoria nativa
da restauração nem uma nova coleta científica.

A [coordenação de duas VMs](two-vm-coordination-pt-br.md) foi implementada
separadamente em 28/10/2026 e reutiliza esse recibo, sem mudar o contrato do
transportador. Seu piloto real ainda precisa verificar os ambientes e acessos.

## Verificação

Testes simulam apenas a fronteira S3 e reutilizam pacotes, verificação e
importação reais. Cobrem Java/Python, diagnósticos, interrupção, repetição,
bytes corrompidos, conflitos e recibos inválidos. Testes do cliente executam
processos locais para conferir streaming, limites e encerramento por timeout.
Uma prova local com Git LFS verifica ponteiros e recuperação dos bytes com
conversão de linhas ativada; é ignorada quando Git LFS não está instalado.
Uma [prova remota Git LFS](lfs-live-validation-2026-10-25.md) confirmou envio
de quatro objetos e recuperação em cache vazio, com hashes e pacotes íntegros.
Não publicou commits; a recuperação por clone comum da coleção ainda depende
de publicar ponteiros e metadados no Git.
Os testes locais não demonstram autenticação, IAM ou multipart no serviço real.
A [prova real](s3-live-validation-2026-10-25.md) confirmou envio/importação,
idempotência e multipart com o perfil do operador Windows. As permissões e
o ambiente dos workers EC2 ainda exigem validação própria antes do lote.
Os resultados locais e os limites estão no
[registro de validação](s3-transport-validation-2026-10-25.md).

Referências: [pacotes](reproducibility-pt-br.md),
[coleção](../../../data/experiments/mutation/README.md),
[escrita condicional S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html),
[integridade S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/checking-object-integrity-upload.html),
[configuração LFS](https://docs.github.com/en/repositories/working-with-files/managing-large-files/configuring-git-large-file-storage)
e [custos S3](https://aws.amazon.com/s3/pricing/).
