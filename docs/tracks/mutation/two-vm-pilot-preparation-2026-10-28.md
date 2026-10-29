# Preparação do piloto de duas VMs — 28/10/2026

**Fechamento em 29/10/2026:** as etapas pendentes abaixo foram concluídas para
HTTPX e Commons CSV. Ambos os pacotes oficiais foram aceitos, arquivados,
importados e restaurados com evidência inalterada. Este documento preserva a
preparação; o [registro final](two-vm-pilot-validation-2026-10-29.md) contém
resultados, recibos, limites e planejamento da limpeza da branch.

**Estado: opção A escolhida pelo usuário, IAM e duas EC2 provisionados;
SSH autenticado conferido e dois workers em `prepare/qualify`.**
O usuário confirmou HTTPX e Commons CSV. A preparação agora inclui duas VMs
novas e o piloto foi disparado. Nenhuma coleta oficial foi confirmada até o
primeiro heartbeat e nenhum resultado anterior foi retomado.

## Configuração do piloto

Os arquivos estão em
[`aws/pilot-2026-10-28/`](../../../tools/mutation-analysis/aws/pilot-2026-10-28/README.md).
A configuração de lote está em `batch.pending.json`, deliberadamente marcada
como pendente; o procedimento de preenchimento está no README dessa pasta.

| Worker | Projeto | SHA escolhido | Perfil | Produção no SHA |
|---|---|---|---|---|
| `worker-1` | HTTPX | `b5addb64f0161ff6bfe94c124ef76f6a1fba5254` | Python 3.11.17 / Cosmic Ray 8.7.0 | 23 arquivos `.py`, 284.402 bytes |
| `worker-2` | Commons CSV | `33a8b59e82c49b10add9c40c771836a4d54788a9` | Maven 3.9.13 / Java 21 / PIT 1.24.0 | 12 arquivos `.java`, 246.921 bytes |

Os SHAs e comandos preservam o escopo já documentado para esses projetos.
Não foram substituídos pelo HEAD atual nem escolhidos novos testes para
acelerar o piloto. As contagens estáticas da triagem são 539 e 500 testes;
não representam contagem executada, quantidade de mutantes ou previsão de tempo.

Cada projeto tem seu próprio JSON, contexto de construção e arquivo de fontes
compactado. `automatic-decisions-v1`, `workers=1`, janelas e três repetições
canônicas oficiais permanecem definidos pelo fluxo atual. Não há responsável
atribuído ou aprovação manual intermediária.

## Receitas portáveis e adaptações preservadas

As antigas receitas começavam por imagens locais de tentativas anteriores.
Havia duas alternativas: carregar essas imagens antes do lote ou construir
receitas a partir de bases públicas. A preparação adotou a segunda, compatível
com o plano de workers novos e sem uma etapa manual de pré-carga.

As bases foram verificadas no registry e fixadas por digest:

- `python:3.11.17-slim`:
  `sha256:b7a9e5f6a93d6d4a31f129bbd4bdee69efccb6ded0fb230d78aafaf37af98377`.
- `maven:3.9.13-eclipse-temurin-21`:
  `sha256:850d3575de1cf32ee99e6da31acd943242113ee9b7d320564784a30b2f9b0a42`.

O [registro de preparação](../../../tools/mutation-analysis/aws/pilot-2026-10-28/preparation.json)
também identifica os manifests Linux/amd64. As distribuições são as imagens
oficiais [Python](https://hub.docker.com/_/python) e
[Maven](https://hub.docker.com/_/maven). Uma imagem construída agora ainda
precisa de baseline e qualificação novos, mesmo preservando versões conhecidas.

No HTTPX, conservaram-se a seleção `not network` e os dois ajustes de limpeza
de iteradores do HTTPcore 1.0.9 já documentados. O novo contexto contém 104
pins de dependências, os scripts de aplicação/regressão e um snapshot compacto
dos dois diffs aplicados. O hash do snapshot original e o commit upstream ficam
na proveniência. Não se reescreveu o código de produção do HTTPX.

No Commons CSV, conservaram-se o runner e o POM derivado. Foi comprovado que,
removido apenas o plugin PIT acrescentado, a estrutura XML coincide com o POM
do commit. A suíte padrão upstream e suas exclusões não foram alteradas.
O dry run de Lexer no Dockerfile é aquecimento de dependências, anterior à
medição; a coleta oficial continua abrangendo a produção elegível completa.

## Artefatos e organização

Ler primeiro o README da pasta e os dois JSONs de projeto. Depois:

- `provenance.json`: SHAs, dimensões da produção, arquivos conferidos e origem
  dos ajustes. Todos os 125 arquivos rastreados do HTTPX e os 124 do Commons
  CSV nos arquivos de fontes foram comparados aos respectivos blobs Git.
- `inputs-manifest.json`: inventário SHA-256 dos insumos científicos e vínculo
  ao CSV de triagem. Não inclui os parâmetros AWS ainda não resolvidos.
- `preparation.json`: resultado dos controles locais, digests das bases,
  distribuição dos workers e campos pendentes.
- `harnesses/<project>/source.tar.gz`: arquivos completos do commit, com
  recursos de testes; não são evidências de execuções anteriores. Os dois
  arquivos totalizam 39.306.826 bytes e usam Git LFS. Não se incluiu `.git`.

Foram usados checkouts locais já existentes somente para leitura e exportação;
nenhum repositório novo foi clonado no PC. No fluxo real, cada VM continuará
fazendo o clone com histórico completo. Os arquivos compactados são insumos
do build e não substituem esse histórico para calcular as janelas temporais.

## Verificação realizada e limites

Passaram:

1. Existência dos commits e comparação de cada arquivo exportado com seu blob.
2. Contrato dos campos de configuração e perfis reais, usando os checkouts já
   existentes apenas para resolver a validação Git local.
3. Vínculo exato de cada projeto ao registro aprovado de sua triagem.
4. Comparação estrutural do POM e preservação dos scripts de adaptação.
5. `docker buildx build --check` para os dois Dockerfiles, com código zero.
6. Congelamento local de uma prévia com HTTPX em `worker-1` e Commons CSV em
   `worker-2`, sem cliente AWS nem publicação de plano no S3.

A prévia ficou em
`qualification-artifacts/two-vm-pilot-preparation-2026-10-28/snapshot-preview-final/`,
com 39.739.231 bytes. Logs dos checks e o inventário de dependências lido da
imagem anterior também ficaram nesse controle local ignorado pelo Git.
Essa prévia não deve ser usada como plano operacional: um novo snapshot será
gerado com os parâmetros reais ao disparar o lote.

O POM copiado e dois testes de regressão receberam apenas normalização de
CRLF para LF. Os hashes anteriores e posteriores estão em `provenance.json`,
e o inventário foi recalculado após essa normalização. Os 15 arquivos do
inventário e os seis registros de evidência tiveram seus hashes conferidos.
O rascunho também foi verificado para confirmar que a chave SSH pendente
impede seu uso direto pelo carregador do lote.

O modo `--check` não construiu imagens nem instalou dependências. Não houve
baseline, qualificação ou mutação nativa dos projetos nesta preparação. A
disponibilidade dos downloads e o funcionamento das imagens recém-construídas
serão verificados na preparação real das VMs. Os estados científicos continuam
`not-evaluated`.

## Inventário AWS após a renovação do login

A autenticação do perfil `tcc` foi confirmada por STS na conta `150444860789`.
Consultas feitas em 28/10/2026 confirmaram:

- Free plan `ACTIVE`, US$193,57 de créditos e expiração informada pela API em
  10/04/2027. São valores da consulta, sujeitos a atualização.
- Cota Standard On-Demand de 32 vCPUs em `us-east-2` e nenhuma instância em
  execução nessa região. A instância histórica `i-0a18dd0849f0f9b0c` está
  parada, com EBS gp3 criptografado de 30 GiB; não será alterada pela proposta.
- Bucket acessível em `us-east-2`, SSE-S3/AES256 e política de HTTPS. O prefixo
  de controle deste piloto ainda não tem objetos.
- AMI Ubuntu 24.04 x86-64 `ami-0ea1cddefe0c4aed5`, da Canonical, disponível
  e marcada como Free Tier elegível, com raiz `/dev/sda1`.
- Subnet `subnet-0ca6aa27c6391e463` em `us-east-2c`, IP público automático e
  rota para Internet Gateway. O grupo `sg-00a7aab8a71d28255` permite SSH de
  uma única origem IPv4 `/32`; sua correspondência com a origem atual do
  operador ainda não foi confirmada. Não se adotará o grupo aberto existente.
- Key pair `tcc-mutation-key` existente, mas caminho privado local ainda não
  identificado. Nenhuma chave foi copiada para o repositório.
- Não há instance profiles existentes. Os workers precisarão de um novo
  profile; a instância histórica também não tem profile associado.

O inventário e as propostas estão em
[`infrastructure-plan.json`](../../../tools/mutation-analysis/aws/pilot-2026-10-28/infrastructure-plan.json).
Foram usados STS, `freetier get-account-plan-state`, consultas EC2 de
instâncias, volumes, tipos, ofertas, imagens, subnets, grupos, rotas e key
pairs, `iam list-instance-profiles`, Service Quotas e consultas S3 de bucket,
prefixo, política e criptografia. Oferta na zona e cota não garantem
capacidade disponível nem sucesso de um lançamento real.

## Duas opções de capacidade

As duas opções propõem workers novos. Cada VM terá um disco gp3 criptografado
de 60 GiB, sem exclusão na terminação, IMDSv2 obrigatório e shutdown como
`stop`. Os 60 GiB são uma proposta de margem para camadas Docker, evidências
e exportação da imagem antes de upload/limpeza; não são um requisito medido
para os 50 projetos. O usuário escolheu a opção A; a B fica como comparação.

| Opção | HTTPX | Commons CSV | Par por 24 h | Par por 72 h |
|---|---|---|---|---|
| A, recomendada | `m7i-flex.large`, 2 vCPU / 8 GiB | `m7i-flex.large`, 2 vCPU / 8 GiB | US$5,15 | US$15,46 |
| B | `m7i-flex.large`, 2 vCPU / 8 GiB | `c7i-flex.large`, 2 vCPU / 4 GiB | US$4,89 | US$14,67 |

Ambos os tipos foram retornados como elegíveis pela API EC2 e ofertados em
`us-east-2c`. A opção A mantém a mesma capacidade nas duas linguagens e mais
memória para Java. A opção B economiza aproximadamente US$0,26 por dia,
reduzindo a memória do Java pela metade. Nem 8 GiB garantem que todos os
projetos caberão: esse limite será medido no piloto e avaliado por projeto,
sem alterar o escopo silenciosamente.

O AWS Price List em `us-east-1`, filtrado para Linux, Shared, On-Demand e
Ohio, retornou US$0,09576/h para `m7i-flex.large`, US$0,08479/h para
`c7i-flex.large` e US$0,08/GiB-mês para gp3. As estimativas incluem duas IPv4
públicas a US$0,005/h cada, conforme a
[tabela VPC](https://aws.amazon.com/vpc/pricing/), e rateiam 120 GiB por
730 horas/mês. Os cálculos com `Decimal` estão registrados no JSON.
Não incluem S3, tráfego, impostos, outros recursos ou o EBS histórico de
30 GiB, estimado em US$2,40/mês. Os novos discos custam aproximadamente
US$9,60/mês enquanto existirem, inclusive com as VMs paradas. Esses valores
não são um teto de gastos nem previsão de duração ou conclusão até o fim do mês.

## Permissões propostas e próximo passo

`worker-trust-policy.json` e `worker-s3-policy.json` propõem o papel e instance
profile `tcc-c18-mutation-pilot-worker`. A confiança permite assunção por EC2.
As permissões de objetos ficam limitadas aos prefixos deste piloto, para
evidências e controles, com leitura, escrita, aborto de multipart e listagem
de suas partes. Não há exclusão de objetos ou gerenciamento de IAM/EC2.

A listagem de nomes fica limitada ao bucket dedicado, mas não a um prefixo.
Essa escolha permite distinguir objeto ausente de acesso negado nas consultas
`HeadObject`: a [documentação S3](https://docs.aws.amazon.com/AmazonS3/latest/API/API_HeadObject.html)
explica a necessidade de `s3:ListBucket` para retornar 404. O papel poderá
listar outros nomes no bucket, sem ler ou alterar conteúdo fora do piloto.
Isso evita mudar o controlador para contornar a consulta de objeto inexistente.
O papel/profile foi criado e a política aplicada foi relida da AWS e comparada
com o documento validado. Não se copiou o perfil pessoal `tcc` para as VMs.

A política de permissões passou em `accessanalyzer validate-policy`, sem
findings. A simulação `iam simulate-custom-policy` confirmou 13 combinações
de ação/recurso: acesso aos objetos do piloto e metadados do bucket permitido,
exclusão de objeto e leitura/escrita de outro lote negadas. O resultado e os
hashes estão referenciados em `infrastructure-plan.json` e `preparation.json`;
o detalhe local está em `qualification-artifacts/two-vm-pilot-preparation-2026-10-28/iam-preflight.json`.
A primeira tentativa de simulação usou uma lista de documentos no formato
incorreto; o erro foi preservado em `iam-preflight-initial.json` e a execução
corrigida passou. A simulação não comprova acesso real de uma EC2 assumindo
o papel nem substitui a prova S3 do worker após o lançamento.

O `dry-run` de duas instâncias confirmou permissões antes do lançamento real.
As VMs criadas são `i-07f4ca393564f6fde` (`worker-1`) e
`i-043c1dfb74ce635b1` (`worker-2`), ambas com status EC2/sistema `ok`.
O EBS e a instância históricos não foram alterados.

A chave privada indicada pelo usuário foi localizada fora do repositório;
sua chave pública derivada coincide com a key pair EC2. O caminho fica apenas
em `batch.local.json`, ignorado pelo Git. A origem SSH antiga estava desatualizada,
apesar da mesma conexão. Após autorização explícita para consultar o IP, criou-se
o grupo exclusivo `sg-03ba56547f56b5ddc` com a origem atual `/32`, associado
somente aos workers novos. O grupo histórico foi preservado.

O SSH passou nas duas VMs com verificação estrita da identidade. O scanner
OpenSSH 9.5 do Windows falhou ao negociar KEX, um
[defeito conhecido](https://github.com/PowerShell/Win32-OpenSSH/issues/2140).
Usou-se o scanner já instalado com Git, comparando a chave Ed25519 recebida
com os fingerprints publicados no console EC2 autenticado. Os arquivos de
hosts ficam no controle local e são referenciados por `batch.local.json`.

As duas VMs retornaram UID/GID `1000:1000`. Esse valor substituiu
`65532:65532` nas configurações antes da coleta, para que caches/diretórios
criados nos contêineres tenham o dono do host e possam ser removidos pelo
fluxo normal. Não se alterou seleção de testes, SHA ou critério científico.
`provenance.json` registra os hashes anteriores e o inventário foi recalculado.
As configurações atualizadas passaram novamente no contrato do controlador.

Antes do disparo, será congelado um snapshot operacional novo.
`batch.pending.json` continua sendo um modelo sem a chave local; o comando
real usará `batch.local.json`, com os hosts autenticados e caminhos privados
excluídos do plano e do arquivo transferido.

Depois disso, executar o piloto e conferir: dois workers ativos, evolução
remota, decisões automáticas, pacotes, importação idempotente, restauração,
limpeza confirmada e parada das instâncias preservando EBS. Ver o
[guia do coordenador](two-vm-coordination-pt-br.md).

## Disparo real e primeira observação

O `batch start` terminou com `acknowledged` para os dois workers. O recibo foi
iniciado às 23:14:51 de 28/10/2026 em São Paulo (02:14:51 UTC de 29/10).
Os primeiros sinais de atividade consultados mostram ambos `running`, em
`prepare` / `baseline`, sem sinal desatualizado. Ainda não há resultado final,
aceite ou arquivamento de tentativa concluída.

Na consulta seguinte, às 23:19:39 de 28/10 em São Paulo, ambos já haviam
avançado para `prepare/qualify`, ainda `running` e sem sinal desatualizado.
Essa observação está em `status-after-dispatch.json`, com hash registrado nos
metadados de preparação. A progressão do baseline não constitui aceite final.

O snapshot operacional tem 39.742.633 bytes e SHA-256
`74bcecee3ef7eb5f3ba46e125e8d5c54ed570b1b958559e07cfc00c03c0eacb8`.
Seu hash de plano é
`5213d5f3e4f5000c38477e1186812f2008baf5df6aa3a4bb7f823f53b02f9b75`.
O controlador permanece `7895228eeb162900c696d57d6a39d7ae60c84dff5c488410f615f4cc1ce917f3`.
O inventário e os hashes foram conferidos; o plano/arquivo não contêm chave
privada, caminho da chave ou arquivos locais de hosts. Os probes dos workers
nos prefixos S3 passaram usando o instance profile, antes de executar os projetos.

Recibos e snapshot ficam em
`qualification-artifacts/mutation-batches/mutation-pilot-2026-10-28/`.
O controle de preparação contém `first-live-status.json`, logs iniciais,
validação do snapshot, bindings SSH e recibos de provisão. `preparation.json`
referencia os hashes dos controles aplicáveis. São evidências operacionais;
os pacotes científicos serão produzidos e auditados pelo fluxo de coleta.

Use `batch status --watch` para observar, `batch logs --worker worker-1` ou
`worker-2` para consultar o trecho publicado e, ao final, `batch fetch` para
importar os pacotes. O README da configuração contém comandos PowerShell
executáveis mesmo sem o entry point instalado. Não reiniciar a coleta nem
reutilizar tentativas parciais. Se houver falha, preservar a tentativa para
diagnóstico e usar uma identidade nova para a execução corrigida.
