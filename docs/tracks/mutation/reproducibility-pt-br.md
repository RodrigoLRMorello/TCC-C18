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

Nos lotes preparados com seleção automática, dispatch-control/anchor-selection.json
preserva o corte comum e as âncoras. O plano e a tarefa também registram branch,
topo observado e data do commit. Esse controle acompanha reproduction.tar.gz;
summary.json continua mostrando somente o SHA utilizado, sem duplicar a
proveniência completa. A restauração usa os registros arquivados, sem consultar
o topo atual do projeto ou atualizar sua âncora.

```sh
mutation-analysis package --help
mutation-analysis verify-package --package PACKAGE
mutation-analysis restore --package PACKAGE --destination ORIGINAL-WORKSPACE
mutation-analysis import-package --package PACKAGE --destination data/experiments/mutation
```

A importação organiza a coleção local em `<projeto>/<lote>/<tentativa>/` e
registra o caminho em `data/experiments/mutation/catalog.csv`.

A restauração requer plataforma compatível e o caminho absoluto original livre.
Reconstrói fontes e imagem e audita com o controlador preservado, sem reexecutar
mutantes. Confere relatórios, métricas, aceite e inventário inalterado. Uma nova
execução científica usa outra tentativa; restaurar não produz novas medições.

Pacotes produzidos em Linux devem ser restaurados em Linux. Se foram baixados no
Windows, um bind mount do Docker Desktop pode apresentar permissões diferentes
das originais. Nesse caso, usar uma cópia em volume Linux, com os modos registrados
no manifesto. Os bytes e o manifesto permanecem intactos e a verificação completa
continua obrigatória antes da restauração.

Os arquivos compactados usam Git LFS. O S3 transporta pacotes completos; a
importação baixa, verifica e indexa os mesmos bytes. Os resultados finais da
pesquisa devem ficar na coleção do repositório, com os objetos LFS publicados.
O catálogo só indexa pacotes verificados; não concede aceite nem mistura campanhas.
