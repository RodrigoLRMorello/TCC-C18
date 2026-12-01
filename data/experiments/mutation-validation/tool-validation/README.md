# Validação técnica do fluxo

Na rodada integrada de 31/10/2026, 278 testes gerais passaram com 17 omissões
opcionais. Os 16 casos nativos em Linux com Docker e o teste local de Git LFS
no Windows passaram em rodadas separadas. As fixtures incluíram importação
e restauração de pacotes Java e Python.

[Resultado da rodada](validation.json) · [Inventário das fontes](source-manifest.json)

Os logs e recibos originais estão no [arquivo histórico](../README.md#arquivo-historico),
sob `flow-validation/`. Consulte o
[README do controlador](../../../../tools/mutation-analysis/README.md) para
reexecutar as verificações.
