# Pacote reproduzível e restauração

Cada tentativa tem sete arquivos: README.md, manifest.json, decision.json,
summary.json, metrics.csv, evidence.tar.gz e reproduction.tar.gz. Pacotes
diagnósticos de tentativas interrompidas não apresentam resumo ou métricas oficiais.

| Arquivo | Finalidade |
|---|---|
| summary.json | Projeção compacta de análise, com duração observada uma vez. |
| metrics.csv | Uma linha por execução canônica, sem duplicar janelas compartilhadas. |
| decision.json | Resultado da auditoria e recibo de aceite automático. |
| manifest.json | Identidades, caminhos, inventários e hashes dos arquivos. |
| evidence.tar.gz | Baseline, qualificação, execuções, recibos, XML/SQLite/dumps e relatórios completos. |
| reproduction.tar.gz | Controlador, bundle Git, imagem Docker, entradas, documentação e controles. |

O resumo usa schema 3 e o pacote usa schema 3. Esses números identificam formatos
para os leitores; a seleção de operadores não tem rótulo de revisão. Versões
reais das ferramentas e hashes do controlador/imagem continuam registrados.

```sh
mutation-analysis package --help
mutation-analysis verify-package --package PACKAGE
mutation-analysis restore --package PACKAGE --destination ORIGINAL-WORKSPACE
mutation-analysis import-package --package PACKAGE --destination data/experiments/mutation
```

A restauração requer plataforma compatível e o caminho absoluto original livre.
Reconstrói fontes e imagem e audita com o controlador preservado, sem reexecutar
mutantes. Confere relatórios, métricas, aceite e inventário inalterado. Uma nova
execução científica usa outra tentativa; restaurar não produz novas medições.

Os arquivos compactados usam Git LFS. O S3 transporta pacotes completos; a
importação baixa, verifica e indexa os mesmos bytes. Os resultados finais da
pesquisa devem ficar na coleção do repositório, com os objetos LFS publicados.
O catálogo só indexa pacotes verificados; não concede aceite nem mistura campanhas.
