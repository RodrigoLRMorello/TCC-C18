# Validação da seleção de âncoras

A seleção automática por corte comum foi implementada e testada em 31/10/2026.
O [protocolo](../../../../docs/tracks/mutation/protocol-pt-br.md) define a escolha
na cadeia first-parent da branch padrão, usando a data UTC do committer.

`batch select-anchors` usa Git com armazenamento temporário de metadados, sem
árvores, fontes ou checkout local. O registro existente é reutilizado sem rede.
`batch start` exige o arquivo por `--anchors`; o congelamento aplica o SHA à cópia
da configuração, preservando o modelo local. O worker inclui a proveniência no
pacote reproduzível.

## Verificações executadas

- Suíte Linux: 304 casos descobertos, 287 aprovados, 17 opcionais omitidos e
  zero falhas/erros. As omissões são os 16 testes nativos de mutação e Git LFS.
- Os testes específicos usam Git real local com filtro de árvores e conferem
  que somente objetos de commit foram baixados. Exercitam aprofundamento do
  histórico, merges, datas fora de ordem, limite inclusivo e ausência de commit.
- Cobrem corte futuro/inválido, falha de rede sem publicação parcial,
  reutilização sem rede, preservação da seleção e SHA na configuração congelada.
- O teste do worker inclui o registro no pacote e importa duas vezes sem
  duplicar catálogo. Docker/ferramentas e AWS são substituídos nas fronteiras
  desse teste; ele não representa uma nova coleta científica.
- Arquitetura, instalação e regressão integram a suíte. O controlador e os
  testes atuais foram conferidos contra a cópia isolada testada.

## Consulta real

O corte comum é **2026-10-31T19:41:33+00:00**. A consulta HTTPS real, somente
leitura, selecionou:

| Projeto | Branch padrão | SHA escolhido | Data UTC do commit |
|---|---|---|---|
| HTTPX | master | b5addb64f0161ff6bfe94c124ef76f6a1fba5254 | 2026-02-23 10:40:42 |
| Commons CSV | master | b34eae57d98f48824794f42de504f0a13b19ec9f | 2026-10-31 13:01:15 |

O [registro da campanha](../../../../tools/mutation-analysis/projects/anchor-selection.json)
preserva também o topo observado e o início da seleção. HTTPX manteve a âncora
do piloto; Commons CSV mudou. Selecionar não reavalia a triagem nem atualiza os
insumos de construção. Nenhuma nova EC2 foi iniciada ou coleta disparada.

## Artefatos e limites

[validation.json](validation.json) registra resultados, limites, hashes e a
consulta real. [source-manifest.json](source-manifest.json) identifica a fonte
testada. [evidence.tar.gz](evidence.tar.gz) conserva logs, resumo da suíte,
comando Docker e seleção real. Guias de estado podem ser atualizados depois dos
testes; controlador e testes permanecem identificados pelo inventário.

Os testes nativos de mutação não foram repetidos nesta rodada de infraestrutura.
O [piloto anterior](../pilot-2026-10-31/README.md) continua preservado com seu
controlador e âncoras originais. A monografia ficou inalterada. Não houve commit
ou publicação remota. Os ambientes das novas versões ainda precisam ser preparados.
