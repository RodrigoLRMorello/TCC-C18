# FastAPI: preparação na VM com 60 segundos por mutante

A preparação `fastapi-60s-2026-11-02-b` foi iniciada na instância existente
`i-043c1dfb74ce635b1`, anteriormente usada pelo worker-2/Jinja. O resultado do
Jinja estava concluído, aceito, arquivado e limpo; a EC2 estava parada. Após
ligá-la, a conexão SSH verificada confirmou ausência de contêineres ativos e da
sessão antiga antes do novo lançamento. Werkzeug não foi interrompido.

[dispatch-receipt.json](dispatch-receipt.json) registra a confirmação do
processo remoto em 02/11, aproximadamente às 16:16 BRT. O
[plano](launch-plan.json) e [snapshot.json](snapshot.json) identificam os insumos
congelados. A âncora é `45cb2252c737906f37544f5ba6bee0295fb81468`; o
controlador é `76e64d28241e85db93628b5d3aeb19abff8788e1312dbde03b942cb37e072d85`.

O comando preserva `tests` e `scripts/tests`, `-n 0`, as dependências congeladas
e os limites próprios da baseline. `mutant_timeout_seconds` é 60. O lançador
existente executa somente `prepare`: validate, scopes, baseline e qualify.
Não foi iniciada coleta oficial.

## Identidade operacional

- Configuração local: `qualification-artifacts/fastapi-60s-vm-2026-11-02-b/`.
- Raiz remota: `/home/ubuntu/tcc-preparation/fastapi-60s-2026-11-02-b`.
- Sessão tmux: `tcc-fastapi-60s-qualify`.
- Workspace: `/opt/tcc-mutation/fastapi-60s-2026-11-02-b/fastapi/attempt-1`.
- Controle da preparação: `prepare-control/status.json` nesse workspace.
- Recibos do lançamento: `state/started.json`, `state/status.json` e
  `state/result.json` na raiz remota; `preparation.log` guarda a saída externa.

O processo usa o mesmo bloqueio de host dos workers. O recibo `started.json`
impede reiniciar a identidade. Se a preparação falhar, preservar o resultado e
usar outra identidade; não retomar ou sobrescrever a saída. O acompanhamento
deve consultar esta execução antes de cogitar qualquer outro disparo.

Ao terminar, recuperar e conferir a decisão, os logs e a evidência nativa antes
de desligar a instância. A imagem e o workspace permanecem preservados no EBS.
A aceitação científica e a coleta oficial continuam fora deste acompanhamento.
Não houve commits.

## Lançamento inicial preservado

A identidade sem o sufixo `-b` clonou o repositório, mas chamou um módulo sem
entrada executável; não gerou controles de preparação. O retorno zero do wrapper
não comprovou qualificação. Seus recibos e a classificação operacional estão em
`launch-a/`. A identidade nova chama a entrada existente `mutation_analysis.aws_vm`
e exige o recibo terminal real do lançador antes de declarar conclusão.

A consulta final dos controles reais confirmou `validate`, `scopes`, `baseline`
e `qualify` concluídos, com decisão `ready-for-collection`. A fotografia fica
em [current-status.json](current-status.json).

## Resultado final

A preparação concluiu em 02/11/2026 às 16:36 BRT. A baseline teve 4.732 testes
aprovados, 20 omitidos e um xfailed em 120,34 segundos; o recibo completo da
execução registrou 127,68 segundos. As sete verificações nativas executaram
18 mutantes: 15 mortos e três timeouts (16,7%), sem sobreviventes conclusivos.

O Cosmic Ray registra os 18 como `KILLED`; o observador estruturado comprova
que três foram interrompidos pelo limite. Esses três permanecem inconclusivos,
sem conversão para mutantes mortos. Estão em `_compat/v2.py` (linhas 64 e 147)
e `telemetry/_asgi.py` (linha 383), com identidades e eventos preservados em
[validation.json](validation.json). Os bancos guardam apenas `timeout` nesses
resultados; eles não permitem concluir se houve loop infinito. O prazo de 60s
é inferior à duração observada da suíte sem mutações nessa VM e pode impedir
execuções normais de terminarem. A qualificação técnica não demonstra que o
limite seja adequado para uma coleta completa.

[fastapi-qualification.tar.gz](fastapi-qualification.tar.gz) contém 1.432 arquivos
de evidência, controles, configuração, build context e o snapshot congelado.
O SHA-256 do arquivo e de cada membro foi conferido após o download; o checksum
do snapshot interno também corresponde ao recibo de lançamento. O arquivo usa
a regra Git LFS existente, sem publicação.

Após confirmar ausência de contêineres/processos da preparação e a recuperação
verificada das evidências, somente a instância do FastAPI foi parada.
[ec2-stop.json](ec2-stop.json) confirma `stopped` às 16:44 BRT. Imagem, workspace
e as duas identidades permanecem no EBS; nenhuma limpeza global foi executada.
Não houve coleta oficial, aceitação científica, alteração do timeout ou commits.
