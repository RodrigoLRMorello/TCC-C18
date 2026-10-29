# Executar a trilha de mutação em duas VMs

Implementação de 28/10/2026. Duas listas fixas, uma por EC2, executam projetos
sequencialmente. O computador pessoal apenas dispara e consulta; cada worker
continua em `tmux` depois de desconectar o SSH. As configurações científicas,
três repetições e critérios de aceite continuam no núcleo existente.

## Preparar o lote

Copiar [`batch.example.json`](../../../tools/mutation-analysis/aws/batch.example.json)
para um arquivo próprio. Os IDs de instâncias, chave e configuração Java são
placeholders; o exemplo não representa um piloto já preparado. Caminhos de
arquivos são relativos ao JSON que os declara.

Cada tarefa indica configuração, URL HTTPS sem credenciais, projeto e
tentativa. Não é preciso ter o checkout do alvo no PC. São necessários o
Dockerfile, contexto de construção e triagem, que o worker receberá junto ao
controlador. `repository_path` é substituído pelo checkout na VM; caminhos do
contexto, Dockerfile e triagem são ajustados antes de congelar a configuração.
Seleção de testes, SHA, operadores, timeouts e `workers` não são alterados.

A configuração precisa usar `automatic-decisions-v1`, sem `research_approval`,
e o Dockerfile deve ficar no contexto de construção. O contexto deve ser
dedicado, sem `.git`, credenciais ou chaves. Ele precisa ser construível na
VM: imagens-base locais de outros harnesses devem estar disponíveis ali ou o
Dockerfile deve conter sua receita completa. O exemplo HTTPX histórico depende
de uma imagem-base local; copiar somente seu Dockerfile corretivo para uma VM
vazia não constrói essa base. O coordenador não inventa adaptações do harness.

Os projetos são atribuídos alternadamente a `worker-1` e `worker-2`; a ordem
fica congelada. Não há roubo de tarefas nem redistribuição automática. A
configuração científica por projeto é a mesma nas duas linguagens.

## Instâncias e acesso

Cada worker declara **uma** destas opções:

- `instance_id`: usar a EC2 existente, iniciando-a se estiver parada.
- `launch`: caminho para um JSON como
  [`worker-launch.example.json`](../../../tools/mutation-analysis/aws/worker-launch.example.json).
  O controlador cria uma instância por worker usando os parâmetros explícitos.

Os parâmetros de launch também ficam congelados no plano. A criação usa token
determinístico e procura instâncias já marcadas para o lote/worker antes de
criar outra. A região, AMI, tipo, disco, subnet, security group, chave e
instance profile precisam ser definidos para a conta; os exemplos não decidem
capacidade ou orçamento. A implementação não cria VPC, regras de SSH, chave ou
função IAM, nem muda o plano da conta. O lançamento solicita IPv4 público para
SSH; a subnet precisa ter rota de acesso adequada. EC2, EBS, IPv4 e transporte
compõem o custo a estimar antes do piloto.

Os hosts precisam ser Ubuntu 24.04 x86-64, On-Demand, com raiz EBS, instance
profile e IMDSv2 obrigatório. O comportamento de shutdown deve ser `stop`.
Hosts novos recebem Docker e ferramentas pelo bootstrap já existente; AWS CLI
v2 é instalada se ausente. Não se atualiza Docker de um host preparado.
SSH/SCP/ssh-keyscan/ssh-keygen precisam estar no PATH do computador operador.

`ssh_key` aponta para a chave local, que não entra no snapshot ou no S3. A
chave de host Ed25519 é conferida contra as fingerprints do console obtidas
pela API EC2 autenticada; nunca se desativa `StrictHostKeyChecking`. Como
alternativa, `known_hosts` pode apontar para um arquivo previamente conferido,
com o ID da instância como alias. Se o console não fornecer a fingerprint,
o disparo falha conservando a instância para inspeção, sem confiar na rede.

O perfil local `tcc` precisa executar as chamadas EC2 de descrição,
criação/início e console, além de ler/escrever o prefixo de controle no S3.
Para criação, precisa passar o papel escolhido. A função da VM usa credenciais
temporárias: precisa ler o plano, ler/escrever/listar os prefixos do lote nos
destinos de pacotes e controles e suportar o multipart da AWS CLI. Não se
copiam credenciais pessoais para os hosts. As políticas IAM devem ser
preparadas com esses recursos concretos antes do piloto.

Antes de iniciar mutação, o worker verifica leitura do plano/binding e publica
um pequeno recibo de acesso em `mutation/<batch>/worker-probes/<worker>.json`,
conferindo sua releitura. Falta conhecida de permissão nesse passo impede a
coleta; isso não valida multipart nem garante disponibilidade durante todo o
lote. Depois de iniciada uma medição, falhas de heartbeat continuam toleradas.

## Disparar, acompanhar e baixar

Com o pacote instalado, ou `PYTHONPATH=tools/mutation-analysis` e
`python -B -m mutation_analysis` no lugar de `mutation-analysis`:

```sh
mutation-analysis batch start --spec BATCH.json --profile tcc
mutation-analysis batch status --spec BATCH.json --profile tcc
mutation-analysis batch status --spec BATCH.json --profile tcc --watch
mutation-analysis batch status --spec BATCH.json --profile tcc --json
mutation-analysis batch logs --spec BATCH.json --worker worker-1 --profile tcc
mutation-analysis batch fetch --spec BATCH.json --destination data/experiments/mutation --profile tcc
```

`start` congela controlador, entradas, documentação e atribuições em
`qualification-artifacts/mutation-batches/<batch>/`. `--control DIRECTORY`
permite escolher outro diretório local de controle. Os dois disparos são
concorrentes; a falha de um não cancela o outro. O comando espera um sinal de
início, sem aguardar a coleta inteira. Se falhar, ler `dispatch.json` e os logs
por worker antes de repetir. Mesma identidade com outros insumos é rejeitada;
usar outro `batch_id` quando esses insumos mudarem.

Repetir `start` reconcilia os registros e não reinicia workers já disparados,
inclusive quando o heartbeat estiver velho. Travas impedem dois executores
na mesma VM e o recibo `started.json` bloqueia repetição da lista após queda.
O retorno de SSH sozinho não comprova que o worker começou.

`status` lê somente documentos pequenos no S3; não precisa de SSH. Cada worker
publica heartbeat a cada minuto e nas mudanças de etapa. São mostrados projeto,
etapa, duração, espaço livre e última atualização. `--json` também preserva os
resultados individuais e motivos. Mais de três minutos sem sinal de um worker
`running` aparece como desatualizado; não significa reprovação ou novo disparo.
`Ctrl+C` encerra apenas a consulta. `logs` lê a cauda, limitada a 64 KiB;
logs integrais ficam no pacote ou, em falha de captura, no EBS.

Execução, aceite e arquivamento são campos independentes. As contagens refletem
a última confirmação do worker; um reenvio posterior pode ser encontrado por
`fetch` mesmo que o resultado terminal do worker ainda registre a pausa original.
Não há percentual de mutantes, ETA ou leitura de SQLite em uso.

O acompanhamento compartilha CPU, memória e rede do host com a ferramenta;
seu custo não é zero. Cadência de 60 segundos e cauda limitada ficam fixas
no controlador preservado. O piloto deve medir essa sobrecarga e a memória
disponível; mantê-las iguais entre condições e registrar esse limite na análise
de custo computacional, sem descontar tempos estimados dos recibos nativos.

`fetch` percorre a lista congelada e importa sequencialmente somente recibos
`transfer.json` existentes, com a verificação completa do importador. Pode ser
repetido durante o lote: a importação é idempotente e as tarefas sem recibo
ficam listadas como pendentes. Não executa testes, não muda decisões e não
faz commit ou push. Outro processo não deve importar manualmente na mesma
coleção ao mesmo tempo. Os arquivos compactados seguem as regras Git LFS.

## Arquivamento, limpeza e falhas

O worker chama `prepare`, `collect`, `package` e `upload-package` existentes.
Falha técnica tenta gerar diagnóstico; falha de captura preserva a tentativa
no EBS. O upload admite três novas tentativas sobre o mesmo pacote selado,
sem repetir mutação. Após releitura SHA-256 e recibo preservado, publica o
resultado operacional e pode limpar o workspace e sua cópia local do pacote.

A limpeza exige captura da imagem e usa caminhos canônicos exatos
`/opt/tcc-mutation/<batch>/<project>/<attempt>` e
`/opt/tcc-packages/<batch>/<project>/<attempt>`. Remove somente a imagem final
nova e sem tags que não existia antes da tentativa, sem `--force`. Imagens
preexistentes, com tags e caches Docker compartilhados são conservados; não
há `docker system prune`. O limite de espaço livre pausa antes do próximo
projeto, sem reprovar cientificamente o anterior. Não se promete liberar todo
o armazenamento Docker a cada projeto.

Com falha persistente de arquivo ou falha de limpeza, a lista pausa e o worker
solicita parada do host, preservando EBS. Diagnóstico válido arquivado permite
avançar. Se não houver imagem capturada, o workspace fica conservado no EBS;
a ausência da imagem não acrescenta um bloqueio científico nem pausa sozinha
a lista. A checagem de espaço continua valendo antes da tarefa seguinte.
A outra VM continua sua lista. Ao terminar normalmente, a VM também solicita
parada. Não há término de instância nem exclusão de volumes; EBS continua
ocupando armazenamento. Falha abrupta antes da finalização pode deixar o host
ligado e precisa de diagnóstico pelo operador.

Para recuperar um pacote selado após falha de rede, iniciar a VM preservada e
usar `upload-package` com o pacote e recibo local da tentativa. Não chamar
`prepare`/`collect` novamente. Tarefas não iniciadas podem compor outro lote.
Uma coleta oficial parcial sempre exige tentativa e saída novas.

## Onde ler as evidências

- Local: `batch-plan.json`, `snapshot.json`, `dispatch.json` e logs por worker
  no controle do disparo. O snapshot não contém clones dos alvos nem chaves.
- VM: `/opt/tcc-batches/<batch>/<worker>/` guarda estados e recibos;
  os diretórios de tentativa ficam nos caminhos acima enquanto preservados.
- S3: `mutation-control/<batch>/` contém plano, bindings, projeções e resultados
  operacionais; `mutation/<batch>/<project>/<attempt>/transfer.json` referencia
  o pacote canônico. Não se mistura heartbeat aos arquivos selados.
- Repositório local: `data/experiments/mutation/` e a coleção irmã de recibos,
  alimentadas por `fetch`. Ler resumo, decisão e métricas antes dos arquivos brutos.

O worker preserva plano, tarefa e receita do host no controle de disparo
capturado junto aos controles encerrados de preparação/coleta. A especificação
também é preservada quando disponível no checkout usado para congelar o lote.
As receitas do host acompanham o pacote Python instalado; não dependem da
pasta `aws/` do checkout para o disparo.
O acompanhamento ativo fica fora da captura, evitando mudanças durante o
empacotamento. Nova implementação identifica outro hash de controlador e exige
baseline/tentativa novos; não altera pacotes históricos.

A validação da implementação está no
[registro técnico](two-vm-coordination-validation-2026-10-28.md).
Provisão, autenticação, execução real, importação e restauração foram
conferidas no [piloto de duas EC2](two-vm-pilot-validation-2026-10-29.md).
O resultado vale para esse par e não qualifica automaticamente outros alvos.
Ver também a
[especificação e justificativas](two-vm-coordination-spec-pt-br.md).
