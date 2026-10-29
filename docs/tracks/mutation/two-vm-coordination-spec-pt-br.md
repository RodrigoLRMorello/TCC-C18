# Especificação da coordenação de duas VMs

Especificação de 25/10/2026. Os comandos `batch` foram implementados em
28/10/2026, conforme o [guia operacional](two-vm-coordination-pt-br.md).
O transporte S3, os pacotes e as decisões automáticas existentes são
reutilizados. A validação em duas EC2 ainda depende do piloto; documentação
e testes controlados não comprovam provisão ou execução real na AWS.

## 1. Modelo recomendado e alternativas

Recomenda-se **AWS CLI + SSH para o disparo, dois workers independentes e S3
para acompanhamento e resultados**. O computador pessoal prepara o lote e
inicia os workers; não precisa permanecer ligado depois da confirmação do
disparo. Cada VM executa um projeto por vez, sem concorrência de coletas no
mesmo host. As duas podem executar Java ou Python.

| Escolha | Opção recomendada nesta proposta | Alternativa e consequência |
|---|---|---|
| Disparo | SSH e sessão `tmux`, já usados pelo projeto | SSM Run Command elimina o SSH de entrada, mas exige preparar e verificar agente, permissões e conectividade adicionais. |
| Distribuição | Duas listas fixas, entregues integralmente no início | Fila dinâmica aproveita melhor tempos diferentes, mas acrescenta coordenação de reservas, falhas e duplicação. |
| Consulta | Comando de terminal que lê projeções pequenas no S3 | Dashboard web acrescenta aplicação e hospedagem; pode ser posterior. |
| Encerramento | Worker para sua própria VM ao encerrar ou pausar a lista | Parada pelo computador pessoal depende de ele continuar disponível. |

As recomendações de duas listas fixas, SSH/tmux e consulta pelo S3 foram
adotadas pela implementação autorizada em 28/10/2026. Não se propõem AWS Batch, SQS, banco, uma
terceira VM coordenadora ou mudança de plano AWS.

O custo da lista fixa é explícito: se uma VM terminar antes, ela para e a
outra continua. Não há redistribuição automática nesta versão. Isso pode
alongar o lote; não há promessa de concluir cinquenta repositórios até o fim
do mês antes de medir o piloto.

## 2. Insumos e divisão do lote

Um `batch.json` versionável descreve: `batch_id`, região, destino S3, as duas
instâncias ou a configuração para criá-las, e uma lista ordenada de tarefas.
Cada tarefa informa `project_id`, `attempt_id`, configuração, URL e SHA alvo,
triagem e contexto de construção. As configurações seguem os contratos atuais
e usam `automatic-decisions-v1`, sem aprovação humana ou campo de responsável.

O comando de disparo resolve caminhos, congela esses insumos em um pacote de
entrada e registra seus hashes, inclusive o do controlador efetivo. Não basta
clonar uma branch mutável: alterações locais ainda não publicadas precisam
integrar esse snapshot. Chaves SSH e credenciais AWS ficam fora dele.

A lista é dividida alternadamente entre `worker-1` e `worker-2`, preservando
a ordem; é possível ordenar os projetos antes do disparo para distribuir os
mais demorados. A atribuição resolvida é congelada em `batch-plan.json`.
Não se fixa uma VM para Java e outra para Python, pois isso pode concentrar
toda a carga em uma delas. O piloto inclui um alvo de cada linguagem.

Identidades de tarefa não se repetem dentro do lote. O mesmo projeto não é
executado simultaneamente nas duas VMs. Cada tentativa fica em um workspace
canônico próprio, por exemplo:

```text
/opt/tcc-mutation/<batch>/<project>/<attempt>/
  inputs/                  # configuração, triagem e plano atribuído
  repository/              # checkout com histórico e SHA fixo
  build-context/           # Dockerfile, harnesses e patches
  output/<project>/        # evidência científica
  dispatch-control/        # recibo encerrado do disparo e plano congelado
  prepare-control/         # status, logs e recibo do lançador
  collect-control/
```

`dispatch-control/` preserva a atribuição, os hashes dos insumos, a versão desta
especificação e o recibo do disparo local concluído, com `status.json` em
`completed`. É um controle técnico real, sem aprovação adicional. Passá-lo a
`package --control`, junto aos controles de preparação/coleta: o empacotador
atual não captura arquivos arbitrários de `inputs/` apenas por estarem ali.

O pacote selado fica fora desse workspace. Esse arranjo respeita o requisito
atual de capturar todos os insumos e controles dentro do workspace, sem
inserir o próprio pacote em sua árvore. Caminhos originais continuam preservados.

## 3. Como as VMs serão disparadas

Interface implementada; exige preencher o plano e os acessos descritos no guia:

```sh
mutation-analysis batch start --spec BATCH.json --profile tcc
```

O comando deve realizar a sequência abaixo e emitir um recibo do disparo:

1. Ler o plano e conferir somente os requisitos necessários: identidades,
   arquivos, destinos, acesso AWS e possibilidade de usar duas instâncias na
   região. Registrar o snapshot e a atribuição antes de executar tarefas.
2. Criar duas EC2 com configuração explícita ou iniciar as duas instâncias
   paradas indicadas no plano. Esperar a inicialização e descobrir seus IPs
   atuais; IP público anterior não é uma identidade persistente.
3. Em hosts novos, executar a preparação inicial, instalar AWS CLI v2 e validar
   acesso ao bucket pela função IAM da instância. Em hosts preparados, verificar
   o ambiente sem reinstalar ou atualizar Docker durante o experimento.
4. Transferir os insumos por SCP/SSH, conferir os hashes e iniciar um worker
   em sessão `tmux` identificada por lote/worker. Registrar ID da instância,
   snapshot, tarefas atribuídas e o início efetivo do processo.
5. Confirmar o primeiro estado publicado por cada worker. O comando retorna
   quando ambos responderem ou quando houver falha explícita de disparo;
   não espera horas pela coleta.

Uma falha de disparo da segunda VM não cancela uma coleta já iniciada na
primeira. O recibo identifica qual worker foi iniciado e qual precisa de
recuperação. Não se informa sucesso das duas apenas porque `RunInstances`
ou o comando SSH retornou zero.

Repetir `start` para a mesma identidade e snapshot consulta os workers já
atribuídos; não cria outras duas VMs nem reinicia a mesma coleta. Divergência
de snapshot exige outro lote. O worker usa uma trava local de processo e um
registro das tarefas iniciadas para impedir dois executores da mesma lista.
Ausência de heartbeat, sozinha, nunca autoriza um segundo disparo da tarefa.

Depois da confirmação, fechar SSH ou desligar o computador pessoal não
interrompe o lote. Queda da VM, reinicialização ou morte do worker são falhas
distintas: `tmux` não oferece retomada após esses eventos.

## 4. Fluxo autônomo de cada worker

```text
insumos e checkout
  → prepare: validate → scopes → baseline → qualify
  → collect: run official → report official
  → package → verify-package → upload-package
  → confirmar transfer.json → próxima tarefa
```

O worker chama os componentes existentes, em vez de implementar outra política
de aceite. `qualify` decide prontidão e `report` decide aceite usando os
critérios fixos atuais. Permanecem três repetições canônicas e a tolerância de
`conclusive-consensus-v1`; instabilidade tolerada não se torna falha de lote.
O coordenador não ajusta testes, timeouts, operadores ou paralelismo para
conseguir uma aprovação.

Se a tentativa não puder gerar pacote oficial, tentar o pacote diagnóstico
existente depois de encerrar seus processos. Uma reprovação técnica com
diagnóstico arquivado não impede executar o próximo projeto. Falhas anteriores
aos pré-requisitos do empacotador, como clone incompleto, podem impedir até o
diagnóstico: preservar controles e entradas no EBS e registrar essa limitação,
sem anunciar pacote reproduzível completo.

Falha de transporte permite até três novas tentativas de envio, com espera
curta e limitada. Reenviar reutiliza o pacote selado e o transporte idempotente;
não executa novamente mutação. Se persistir falha de arquivamento, o worker
pausa sua lista, preserva o EBS e para a VM, em vez de acumular novas evidências
sem destino confirmado. A outra VM pode continuar.

Não há nova tentativa científica automática. Uma coleta oficial interrompida
fica preservada; executá-la novamente exige nova identidade e raiz de saída.
O transporte de um pacote já selado pode ser repetido com `upload-package`
depois de iniciar a VM preservada, sem chamar `prepare` ou `collect`.
Tarefas ainda não iniciadas podem compor um novo lote, com novo `batch_id` e
atribuição congelada. A primeira versão não redistribui tarefas de um lote
pausado em execução nem reabre seu resultado terminal imutável. Após reboot
não se inicia automaticamente uma coleta parcial.

## 5. Como acompanhar o andamento

Interface implementada:

```sh
mutation-analysis batch status --spec BATCH.json --profile tcc
mutation-analysis batch status --spec BATCH.json --profile tcc --watch
mutation-analysis batch logs --spec BATCH.json --worker worker-1 --profile tcc
```

Cada worker publica uma projeção compacta no S3 a cada 60 segundos e nas
mudanças de etapa. `status --watch` relê a cada 60 segundos; `logs` mostra
somente a cauda mais recente, limitada a 64 KiB. Consultar não precisa de SSH
nem de uma VM em execução. Acesso por SSH fica disponível para diagnóstico.

O status deve apresentar:

- Worker e instância, tarefa atual, posição na lista e etapa (`inputs`,
  `prepare`, `collect`, `package` ou `upload`).
- Horários UTC de início, atualização e heartbeat; duração e espaço livre.
- Resultado operacional, aceite científico e estado de arquivamento separados.
- Quantidades de tarefas encerradas, aceitas, arquivadas e ainda não iniciadas,
  além de motivo de falha ou pausa e URI dos recibos disponíveis.

Os campos de tarefa seguem três eixos curtos, sem uma lista combinatória de
estados: `execution_state` (`queued`, `running`, `completed`, `failed`),
`scientific_acceptance` (decisão existente ou `not-evaluated`) e
`archive_state` (`pending`, `verified`, `failed`). Uma coleta concluída e
aceita pode ter arquivamento pendente; um diagnóstico arquivado pode registrar
falha de execução. O estado do worker, separado, é `running`, `finished` ou
`paused`.

Exemplo ilustrativo, não evidência de execução:

```text
worker-1  running  httpx        collect  2/6 encerradas  atualizado há 22 s
worker-2  running  commons-csv  package  1/6 encerradas  atualizado há 31 s
Lote: 3/12 encerradas | 2 aceitas | 3 arquivadas | 0 pendências de arquivo
```

Nesta primeira versão não se promete percentual de mutantes, janela/repetição
ativa ou previsão de término: o lançador atual informa a etapa, mas não possui
um contrato de progresso interno. Não inferir percentual pelo tamanho do log
ou consultar SQLite ainda em escrita. Mostrar a cauda do log complementa a
etapa sem duplicar a interpretação das ferramentas nativas.

Para worker `running`, mais de três minutos sem atualização é exibido como
**sinal desatualizado**,
sem mudar o aceite nem concluir que a tarefa falhou. O heartbeat informa vida
do worker, não avanço da ferramenta. Uma etapa longa com heartbeat atual pode
ser normal; diagnóstico adicional pode consultar processos e logs por SSH.
Falha de publicação do progresso não interrompe uma medição ativa; o estado
local é preservado e a publicação é tentada novamente no ciclo seguinte.

## 6. O que fica no S3 e como consultar resultados

O prefixo dos pacotes existentes é preservado. Os controles operacionais
ficam em outro prefixo, para não alterar pacotes selados ou `transfer.json`:

```text
s3://<bucket>/mutation/<batch>/<project>/<attempt>/
  packages/<manifest-sha256>/...   # pacote canônico existente
  transfer.json                  # confirmação imutável existente
s3://<bucket>/mutation-control/<batch>/
  batch-plan.json                # snapshot/atribuição imutáveis
  workers/worker-1/
    status.json                  # projeção substituível, um escritor
    log-tail.txt                 # projeção substituível e limitada
    attempts/<project>/<attempt>/result.json  # término operacional imutável
    result.json                  # término/pausa deste worker, imutável
  workers/worker-2/...            # mesmo contrato, sem escritor compartilhado
```

Não existe um `status.json` global com dois escritores. O comando de consulta
combina o plano e os dois estados. Ao terminar uma tarefa, seu resultado
operacional relaciona estado, decisão, motivo e URI de `transfer.json`.
Sem esse recibo verificado, a tentativa permanece não arquivada.

As projeções locais do worker ficam fora dos workspaces capturados, por
exemplo em `/opt/tcc-batches/<batch>/`. Não passar diretórios com heartbeat
ativo para `package --control`: somente os controles encerrados de disparo,
`prepare` e `collect` e os insumos congelados devem compor a captura. Isso evita que o
próprio acompanhamento altere arquivos durante o empacotamento.

O estado operacional não concede aceite. Os documentos pequenos do pacote
continuam acessíveis no prefixo por hash: ler primeiro `summary.json`,
`decision.json` e `metrics.csv`, quando presentes. Diagnósticos podem não
conter resumo/métricas. Evidências nativas extensas continuam compactadas em
`evidence.tar.gz`; fontes, imagem e insumos ficam em `reproduction.tar.gz`.
Logs integrais ficam nos controles capturados no pacote, sem duplicar todos
os logs nativos como objetos S3 avulsos.

Para trazer os resultados ao repositório local:

```sh
mutation-analysis batch fetch --spec BATCH.json --destination data/experiments/mutation --profile tcc
```

Esse comando percorre em ordem as URIs confirmadas e chama sequencialmente
`import-s3-package`, preservando o contrato de escritor único do catálogo.
Pode ser executado enquanto o lote continua e repetido: importa somente o que
já está confirmado, sem duplicar entradas nem esconder tarefas pendentes.
Um objeto de status sozinho nunca autoriza importação sem conferir o recibo.

A importação preserva o pacote original, os recibos irmãos e o catálogo. Não
reexecuta testes nem publica Git. Arquivos grandes usam as regras LFS atuais;
commit/push da coleção continuam operações separadas. A consolidação científica
por `corpus` também é separada: relatórios de status não substituem sua auditoria.

## 7. Recursos, encerramento e preservação

As duas VMs devem usar Ubuntu 24.04 x86-64, Docker local, EBS criptografado e
configurações equivalentes, com identidade do ambiente registrada por
tentativa. Configurações diferentes ficam explícitas nos resultados. Nenhuma
mudança de ambiente é feita entre preparação e coleta do mesmo projeto.

Antes da provisão, verificar elegibilidade, cota regional e capacidade para
duas instâncias. O Free plan não garante que dois lançamentos sejam possíveis:
ver [elegibilidade EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-free-tier-usage.html)
e [cotas regionais](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-resource-limits.html).
Tipo, AMI, capacidade EBS e estimativa de custo precisam ser preenchidos no
plano operacional antes de executar `start`; não há escolha silenciosa de
instância maior ou mudança para Paid plan. O saldo informado de US$195,93 não
foi consultado novamente nesta especificação.

O host usa credenciais temporárias de uma função IAM por instance profile,
sem copiar o perfil pessoal `tcc`. O papel precisa ler entradas e ler/escrever
os prefixos de pacotes e controles do lote, incluindo listagem limitada e as
operações multipart exigidas pela CLI; não precisa apagar evidências ou criar
outras VMs. Detalhes da política serão definidos na implementação. Ver
[funções IAM para EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/iam-roles-for-amazon-ec2.html).
SSH deve ficar restrito à origem do operador e validar a identidade do host;
não desabilitar a verificação de host para automatizar a conexão.

Ao acabar sua lista ou pausar por erro sem trabalho ativo, o worker grava o
resultado local, tenta publicá-lo e solicita `shutdown` no host. Configurar e
conferir explicitamente `InstanceInitiatedShutdownBehavior=stop`, nunca
`terminate`. Isso permite parar sem depender do computador pessoal nem conceder
permissão EC2 de parada ao worker. Essa ação exige permissão local limitada
para desligar o host, sem executar o controlador inteiro como root. O
[comportamento de shutdown](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/Using_ChangingInstanceInitiatedShutdownBehavior.html)
deve ser verificado no piloto.

Parar preserva os volumes EBS; armazenamento ainda gera uso/custo. Não há
terminação nem exclusão automática de volumes. Falha abrupta que mate o worker
antes da finalização pode deixar uma VM ligada: o sinal desatualizado deve
ficar visível, sem prometer parada garantida em qualquer falha.

Limpeza ampla é outra etapa. Nesta coordenação, somente liberar arquivos
locais de uma tentativa depois de confirmar seu pacote por releitura SHA-256
e preservar o recibo, usando remoção restrita ao workspace correspondente.
Não usar `docker system prune` global nem remover imagens necessárias a
tentativas pendentes. Se o espaço não comportar evidência, captura da imagem,
staging e pacote, pausar antes do próximo projeto. Com pacote diagnóstico
incompleto ou captura não confirmada, conservar os insumos/evidências no EBS.

## 8. Implementação e prova antes do lote completo

As etapas 1–4 foram implementadas em 28/10/2026 e verificadas com fixtures
controladas. A etapa 5, com duas EC2 reais, permanece pendente. A organização
adotada mantém o núcleo científico existente:

1. Plano e worker sequencial; saída nova por tarefa, encadeamento automático,
   pacote e transporte. Testar que nenhuma decisão científica é duplicada.
2. Disparo/reconciliação das duas VMs; trava local e repetição segura de `start`.
3. Publicação compacta de status, `status`, `logs` e `fetch`; importação serial.
4. Encerramento, falhas e recuperação de transporte/lista não iniciada.
5. Piloto real com um Java e um Python em paralelo, seguido de revisão de
   tempo, memória, espaço e custos antes de distribuir todos os candidatos.

Comprovar no piloto: desligar o computador após o disparo não para os workers;
ambos publicam progresso; um projeto reprovado com diagnóstico arquivado não
trava o outro; falha de upload não repete mutação; repetir `fetch` não duplica
o catálogo; sinal desatualizado não dispara outra coleta; as duas VMs param
sem apagar EBS; restaurar os pacotes recuperados passa na auditoria existente.
Usar fixtures controladas para falhas e repetir o piloto científico em raízes
novas caso haja interrupção, sem reaproveitar repetições parciais.

Referências locais: [lançador de uma VM](aws-vm-pt-br.md),
[decisões automáticas](automatic-decisions-pt-br.md),
[pacotes e restauração](reproducibility-pt-br.md),
[transporte](s3-transport-pt-br.md),
[prova S3](s3-live-validation-2026-10-25.md) e
[prova LFS](lfs-live-validation-2026-10-25.md).
Para a alternativa ao SSH, ver os
[pré-requisitos SSM](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-prerequisites.html).
