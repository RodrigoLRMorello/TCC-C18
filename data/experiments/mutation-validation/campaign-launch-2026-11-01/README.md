# Revalidação e primeiro lote apto

## Disparo confirmado

O lote efetivamente iniciado é mutation-campaign-ready-2026-11-01-a. Os dois
workers confirmaram o recebimento e publicaram heartbeats: worker-1 prepara
Commons CSV e depois executará Commons Codec; worker-2 prepara Jinja e depois
executará Werkzeug. A fotografia do início está em
[dispatch-status.json](dispatch-status.json), com a confirmação em
[dispatch-receipt.json](dispatch-receipt.json). Ainda não havia resultados
oficiais concluídos nessa fotografia.

O congelamento anterior foi preservado. Uma mudança apenas na documentação de
status exigiu uma nova identificação antes do disparo. Na inicialização, o papel
das VMs ainda só acessava os prefixos dos pilotos. [worker-s3-policy.json](worker-s3-policy.json)
registra a permissão adicionada: objetos apenas nos dois prefixos deste lote e
listagem do bucket de pesquisa. Essa listagem permite distinguir objetos ausentes
de acesso negado, conforme a [documentação S3](https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObject.html).
O acesso foi conferido na VM; a inicialização foi repetida antes de qualquer
started.json ou medição, preservando as tentativas de pesquisa.

A configuração operacional usada é batch.start.json e o controle é control-start/,
ambos em qualification-artifacts/campaign-launch-2026-11-01/. Para acompanhar:

```powershell
$env:PYTHONPATH = 'tools/mutation-analysis'
python -B -m mutation_analysis batch status --spec qualification-artifacts/campaign-launch-2026-11-01/batch.start.json --profile tcc --watch
```

O contêiner local tcc-fastapi-native-5 não foi encontrado na conferência de
01/11. Sua conclusão permanece sem comprovação; FastAPI continua fora deste lote.
Os registros abaixo preservam a preparação anterior ao disparo confirmado.

## Preparação anterior

Foram conferidos novamente os recibos nativos de Commons CSV, Jinja, Commons
Codec e Werkzeug: todos concluíram a qualificação técnica na âncora preservada.
O [registro](validation.json) identifica as imagens, versões e tentativas usadas.
Isso comprova a preparação técnica; a coleta oficial ainda será executada.

O lote mutation-campaign-ready-2026-11-01 está congelado localmente, com o
controlador testado, quatro tarefas e a seleção de âncoras da campanha. O arquivo
inputs.tar.gz teve seu checksum conferido. As filas são duas tarefas Java e duas
Python, usando as duas instâncias existentes; o worker executará preparação,
qualificação e coleta com o controlador final em cada novo workspace.

O [modelo público](../../../../tools/mutation-analysis/projects/campaign-2026-10-31/first-ready-batch.pending.json)
mantém placeholders de infraestrutura. A configuração operacional com as duas
instâncias e os caminhos locais de SSH fica em
qualification-artifacts/campaign-launch-2026-11-01/batch.local.json; os insumos
congelados estão em control/ nesse mesmo diretório ignorado.

## FastAPI

A tentativa attempt-4 passou pelos escopos com o timeout Git corrigido. A suíte
teve 4.731 testes aprovados, 20 omitidos, um xfailed e uma falha: um teste de
scripts chama Git, ausente na imagem. O Dockerfile passou a instalar Git e a
guardar o inventário de pacotes do sistema. Os comandos e arquivos de teste
permaneceram iguais. A tentativa nova, attempt-5, está em execução local.

[input-change.tar.gz](input-change.tar.gz) preserva o Dockerfile anterior e o
atual. A cópia anterior corresponde ao hash do inventário de 40 insumos da
preparação inicial. Para reproduzir aquela conferência histórica, usar um clone
separado com esse Dockerfile anterior; o arquivo atual tem uma alteração
intencional de dependência. As receitas usadas por cada tentativa continuam
preservadas no respectivo workspace e nos controles.

## Configuração operacional

O pacote original e sua configuração batch.local.json permanecem preservados
como preparação anterior. O disparo confirmado utilizou batch.start.json e
control-start/. O comando de acompanhamento válido está no início deste registro.

FastAPI e Commons Text continuam fora deste primeiro lote enquanto suas
pendências de ambiente são verificadas. Permanecem no corpus de 44 projetos.
Não houve commits nem alterações nos arquivos da monografia.
