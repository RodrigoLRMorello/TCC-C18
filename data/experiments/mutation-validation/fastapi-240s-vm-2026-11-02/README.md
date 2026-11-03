# Preparação do FastAPI com timeout de 240 segundos

A preparação `fastapi-240s-2026-11-02` foi iniciada em 02/11/2026 na VM
`i-043c1dfb74ce635b1`, sem iniciar coleta oficial. Ela usa a âncora
`45cb2252c737906f37544f5ba6bee0295fb81468`, o controlador SHA-256
`8c2c7720dbf709136a81f8e5445159cfc923afe9793d069b075e46c6886f37e5`
e o timeout configurado de 240 segundos por mutante.

A tentativa é isolada das anteriores. O processo executa `validate`, `scopes`,
`baseline` e `qualify` no caminho
`/opt/tcc-mutation/fastapi-240s-2026-11-02/fastapi/attempt-1`.
Os insumos congelados e os recibos de lançamento ficam em
`qualification-artifacts/fastapi-240s-vm-2026-11-02/`.

O resultado da qualificação e a evidência nativa devem ser recuperados e
verificados antes de desligar a VM. A preparação técnica não implica coleta
oficial ou aceitação científica. Nenhum commit foi criado.

## Resultado da preparação

A preparação concluiu em 02/11/2026 às 19:20 BRT com decisão técnica
`ready-for-collection`. A baseline registrou 4.732 testes aprovados, 20
omitidos e um xfailed em 109,78 segundos; o recibo completo registrou 117,93
segundos. As sete verificações nativas executaram 18 mutantes: 16 mortos,
dois sobreviventes e nenhum timeout, erro ou inválido. Trata-se de uma amostra
de qualificação, não da coleta oficial ou de aceite científico.

O [resumo](validation.json) e o [pacote de evidência](fastapi-qualification.tar.gz)
foram recuperados. O SHA-256 do pacote e de seus 1.425 membros foi conferido,
assim como o hash do snapshot congelado. Imagem e workspace permanecem no EBS;
a parada da VM foi solicitada após a verificação e não afeta o worker Werkzeug.
