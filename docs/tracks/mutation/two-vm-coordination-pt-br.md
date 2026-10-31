# Executar a trilha em duas VMs

Duas filas fixas executam um projeto por vez em cada EC2. O computador pessoal
prepara o lote, dispara e consulta. Os workers continuam em tmux após desconectar
SSH e clonam os repositórios nas VMs; não é necessário baixar os alvos no PC.

## Preparar e disparar

Preencher [batch.example.json](../../../tools/mutation-analysis/aws/batch.example.json)
com as duas instâncias, conexão SSH verificada e tarefas. Cada tarefa informa
projeto, tentativa, configuração e URL HTTPS sem credenciais. As
[receitas dos projetos](../../../tools/mutation-analysis/projects/README.md) são
insumos de construção, separados dos resultados. Materializar arquivos LFS
antes de congelar o lote. Usar outro batch_id para uma coleta nova.

São necessários Linux x86-64 On-Demand, Docker local, tmux, Git, AWS CLI v2,
IMDSv2 e acesso S3 pela função IAM da instância. A chave privada fica no PC,
fora do snapshot e do Git. O Dockerfile deve ser construível na VM com os insumos
fornecidos. A configuração inclui triagem individual e não seleciona políticas.

```sh
mutation-analysis batch select-anchors --spec BATCH.json --cutoff 2026-10-31T19:41:33Z --destination ANCHORS.json
mutation-analysis batch start --spec BATCH.json --anchors ANCHORS.json --profile tcc
mutation-analysis batch status --spec BATCH.json --profile tcc --watch
mutation-analysis batch logs --spec BATCH.json --worker worker-1 --profile tcc
mutation-analysis batch fetch --spec BATCH.json --destination data/experiments/mutation --profile tcc
```

Selecionar as âncoras antes de preparar o ambiente de cada projeto. A consulta usa
Git com histórico temporário filtrado, sem baixar fontes ou criar checkout no PC.
O arquivo ANCHORS.json pode abranger todos os projetos e ser reutilizado por
lotes com subconjuntos deles. Se a consulta falhar, nenhum arquivo parcial é
publicado; repetir com um arquivo existente preserva a seleção sem rede.

O primeiro comando aceita omitir `--cutoff` para registrar o instante atual.
Para outros conjuntos de projetos da mesma campanha, informar explicitamente o
mesmo corte em um novo arquivo. O registro já produzido em
[anchor-selection.json](../../../tools/mutation-analysis/projects/anchor-selection.json)
contém HTTPX e Commons CSV. As receitas ainda precisam ser conferidas para as
versões selecionadas, especialmente quando a âncora muda.

O start exige `--anchors`: o congelamento aplica o SHA selecionado à configuração
copiada para o worker, preservando o modelo local. O plano guarda branch, corte,
topo observado e data do commit; o registro completo acompanha o snapshot e o
pacote em dispatch-control. Arquivos congelados não são atualizados para outro SHA.

O disparo congela controlador e entradas, distribui tarefas alternadamente entre
os workers e registra o plano. Cada tarefa clona o histórico, fixa o SHA e executa
prepare, collect, pacote e upload. A coleta oficial usa uma execução por conjunto
distinto de arquivos. A suíte, operadores, timeouts e workers não variam por janela.

## Acompanhamento e recuperação

O status e o heartbeat ficam no S3, separados da evidência científica. Consultar
fase, projeto, etapa e erro; acompanhar logs do worker correspondente. Heartbeat
atrasado requer diagnóstico, não outro disparo automático. Execução concluída,
aceite e arquivamento têm estados distintos.

Depois da confirmação SHA-256 e releitura do pacote no S3, o worker limpa somente
o checkout, saídas e recursos Docker que pertencem à tentativa. Imagens
compartilhadas não são removidas à força. Falha de upload preserva os dados e
pausa a fila; o reenvio reutiliza o pacote fechado. Falha de execução preserva
diagnóstico e exige nova tentativa para coletar novamente.

Ao concluir a fila, solicita parada da EC2, preservando EBS. Não termina a
instância nem executa limpeza global do Docker. O fetch importa os pacotes
serialmente, atualiza o catálogo e mantém os recibos de transporte. Conferir
restauração e aceite antes de utilizar os resultados. Publicação Git/LFS é separada.
