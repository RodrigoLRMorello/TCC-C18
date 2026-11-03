# Disparo de Werkzeug e Jinja com timeout de 60 segundos

O lote `mutation-python-60s-2026-11-02` foi disparado em 02/11/2026,
às 13:26:12 BRT. Os dois workers confirmaram o recebimento dos insumos
congelados, conforme [dispatch-receipt.json](dispatch-receipt.json).

| Worker | Projeto | Instância | Tentativa |
| --- | --- | --- | --- |
| worker-1 | Werkzeug | i-07f4ca393564f6fde | attempt-1 |
| worker-2 | Jinja | i-043c1dfb74ce635b1 | attempt-1 |

As duas configurações congeladas usam `mutant_timeout_seconds: 60`.
A seleção de âncoras da campanha de 31/10 foi preservada. O
[plano](batch-plan.json) identifica as âncoras, configurações e controlador;
[snapshot.json](snapshot.json) registra o checksum do arquivo de insumos.
As tentativas dos lotes anteriores permanecem preservadas.

Cada worker executa preparação, baseline, qualificação e coleta oficial em
um workspace novo. A [fotografia operacional](dispatch-status.json) registra
o estado consultado após o disparo. O recebimento e o início da preparação
não comprovam conclusão da coleta ou aceitação científica.

Foi adicionada à role existente das VMs a política
`mutation-python-60s-2026-11-02-s3`. A
[política](worker-s3-policy.json) permite transferência de objetos apenas nos
prefixos de dados e controle deste lote e listagem do bucket para distinguir
chaves ausentes. As permissões dos lotes anteriores foram preservadas.

Os workers arquivam os resultados no S3, verificam a transferência, executam
a limpeza prevista pelo coordenador e solicitam o desligamento das VMs ao
terminar. O prefixo de controle é
`s3://tcc-c18-mutation-150444860789-us-east-2/mutation-control/mutation-python-60s-2026-11-02`.

A configuração operacional local está em
`qualification-artifacts/python-60s-launch-2026-11-02/batch.local.json` e os
insumos congelados em `control/` nesse mesmo diretório. Para acompanhar:

```powershell
$env:PYTHONPATH = 'tools/mutation-analysis'
python -B -m mutation_analysis batch status --spec qualification-artifacts/python-60s-launch-2026-11-02/batch.local.json --profile tcc --watch
```

Não foram feitos commits.
