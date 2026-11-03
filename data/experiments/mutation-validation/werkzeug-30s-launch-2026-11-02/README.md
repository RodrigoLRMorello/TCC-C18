# Werkzeug: tentativa com 30 segundos

O lote `mutation-werkzeug-30s-2026-11-02` contém apenas Werkzeug, atribuído ao
worker 1 (`i-07f4ca393564f6fde`), com a âncora
`2adaad1ab68312fa46efb07ff072b15b720e2444` e timeout de 30 segundos por mutante.
O controlador congelado tem SHA-256
`8c2c7720dbf709136a81f8e5445159cfc923afe9793d069b075e46c6886f37e5`.
A tentativa tem identidade nova e não altera os resultados anteriores.

O worker confirmou o disparo em 02/11/2026. Às 18:53 BRT ele estava em
`prepare/scopes`; a coleta ainda não estava comprovadamente iniciada. A segunda
VM permaneceu parada. O fluxo executa preparação, baseline e qualificação antes
da coleta; arquivamento, limpeza e parada da VM seguem o procedimento do worker.
A conclusão e o aceite dependem de evidência terminal, ainda não disponível.

A política IAM `mutation-werkzeug-30s-2026-11-02-s3` foi autorizada e adicionada
à role existente, com acesso de objetos limitado aos dois prefixos desse lote;
o plano local, snapshot, recibo de disparo e política estão em
`qualification-artifacts/werkzeug-30s-launch-2026-11-02/`.
O coordenador padrão despacharia as duas VMs; foi usada a função de despacho
existente somente para o worker 1. O worker 2 não tem tarefa neste lote.

Acompanhar o progresso real do worker com:

```powershell
aws s3 cp s3://tcc-c18-mutation-150444860789-us-east-2/mutation-control/mutation-werkzeug-30s-2026-11-02/workers/worker-1/status.json - --profile tcc --region us-east-2
```

Nenhum commit foi criado.
