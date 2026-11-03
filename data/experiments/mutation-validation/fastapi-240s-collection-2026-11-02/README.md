# FastAPI: coleta com timeout de 240 segundos

O lote `mutation-fastapi-240s-2026-11-02` foi iniciado em 02/11/2026, com
FastAPI como única tarefa. A VM `i-043c1dfb74ce635b1` confirmou o recebimento
como `worker-1` deste lote. Às 21:40 BRT, a tarefa estava em `prepare`; ainda
não havia resultado ou aceite científico.

A tentativa usa timeout de 240 segundos por mutante, âncora
`45cb2252c737906f37544f5ba6bee0295fb81468` e controlador SHA-256
`8c2c7720dbf709136a81f8e5445159cfc923afe9793d069b075e46c6886f37e5`.
O worker repetirá preparação e qualificação; se aprovadas, continuará para
coleta oficial e tentará arquivar e verificar o pacote. Evidência local é
preservada em falha de arquivamento. O encerramento solicita a parada da VM.

A role recebeu a política `mutation-fastapi-240s-2026-11-02-s3`, autorizada
pelo usuário e restrita aos prefixos de objetos deste lote. O plano e recibos
de despacho ficam em `qualification-artifacts/fastapi-240s-collection-2026-11-02/`.
O worker do Werkzeug continua em outro lote e outra VM.

```powershell
aws s3 cp s3://tcc-c18-mutation-150444860789-us-east-2/mutation-control/mutation-fastapi-240s-2026-11-02/workers/worker-1/status.json - --profile tcc --region us-east-2
```

A preparação independente anterior, concluída e verificada, permanece em
`data/experiments/mutation-validation/fastapi-240s-vm-2026-11-02/`.
Nenhum commit foi criado.
