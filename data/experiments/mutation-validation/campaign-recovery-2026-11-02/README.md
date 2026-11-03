# Recuperação e conferência dos primeiros resultados

Consulta de 02/11/2026: as duas EC2 estavam paradas. O lote Python encerrou:
Jinja terminou com aceite e Werkzeug falhou durante a coleta. Os quatro pacotes
abaixo foram baixados do S3, verificados pelo importador e indexados no catálogo
local, com recibos de transporte separados. Pacote diagnóstico não é aceite.

| Projeto | Lote | Pacote | Restauração |
|---|---|---|---|
| Jinja | mutation-python-60s-2026-11-02 | Oficial, aceito e verificado | Verificada com controlador preservado; evidência inalterada. |
| Commons CSV | mutation-campaign-ready-2026-11-01-a | Oficial, aceito e verificado | Verificada com controlador preservado; evidência inalterada. |
| Commons Codec | mutation-campaign-ready-2026-11-01-a | Oficial, aceito e verificado | Verificada após liberação de espaço, com controlador preservado e evidência inalterada. |
| Werkzeug | mutation-python-60s-2026-11-02 | Diagnóstico, verificado; aceite não avaliado | Não realizada; coleta incompleta, sem resultado oficial. |

As restaurações verificadas usaram um volume Linux isolado, sem executar mutantes.
Os recibos e logs estão em `qualification-artifacts/campaign-recovery-2026-11-02/`.
As cópias temporárias do Jinja e do Commons CSV nesse volume foram removidas após
conferência dos recibos; os pacotes importados e os recibos continuam preservados.
A primeira tentativa do Jinja usando o controlador atual foi bloqueada por
incompatibilidade do inventário do controlador; uma nova tentativa usou os bytes
verificados do controlador arquivado no pacote e concluiu a auditoria.

No Werkzeug, o resultado `full` ficou incompleto na sessão 0023 de
`src/werkzeug/http.py`. O recibo da execução registra `OOMKilled=true`, estado
`blocked`, código nativo zero e `timed_out=false`. Não há, nessa evidência,
estimativa do pico de memória. Duas mutações em `parse_cookie` receberam sinal
`-9` sem timeout; uma simulação limitada reproduziu crescimento da lista em ambas.
A tentativa anterior também registrou falta de memória em mutações de `etag.py`.
Detalhes, identidades e limites das conclusões estão no
[diagnóstico do Werkzeug](werkzeug-diagnosis.md). O resultado permanece
diagnóstico; uma nova execução exige nova tentativa e decisão de tratamento.

O catálogo está em `data/experiments/mutation/catalog.csv` e os recibos do S3 em
`data/experiments/mutation-transfers/`. A restauração do Commons Codec foi concluída após liberação de espaço; seu
recibo de auditoria está no diretório de evidências da restauração.
Nenhuma EC2 foi iniciada ou alterada nesta conferência.
