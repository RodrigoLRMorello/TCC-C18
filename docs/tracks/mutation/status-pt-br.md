# Estado da trilha de mutação

O fluxo final usa uma execução por condição distinta, perfis fixos com 20
operadores Python e 11 Java e aceite automático baseado em evidência nativa.
Os guias descrevem somente esse fluxo. Resultados de pilotos não integram a
coleção final; a pesquisa será coletada novamente com os insumos finais.

A validação técnica foi concluída: 278 testes gerais, 16 testes nativos e um
teste local de Git LFS passaram, sem falhas. As provas nativas incluem pacote,
importação e restauração de Java e Python com evidências inalteradas. O
[registro de validação](../../../data/experiments/mutation-validation/flow-validation/README.md)
reúne inventário, logs e recibos compactados. São fixtures, não resultados
científicos dos projetos selecionados.

O [piloto com projetos reais de 31/10](../../../data/experiments/mutation-validation/pilot-2026-10-31/README.md)
também foi encerrado: HTTPX e Commons CSV foram importados do S3 e restaurados
com o controlador arquivado e evidências inalteradas. As duas EC2 estão paradas.
O registro documenta as ocorrências de limpeza e permissões no Windows e a
recuperação realizada. Esse piloto mantém as âncoras anteriores.

A [seleção automática de âncoras](../../../data/experiments/mutation-validation/anchor-selection-2026-10-31/README.md)
foi implementada. O corte comum é `2026-10-31T19:41:33+00:00`; a consulta Git
real manteve o SHA de HTTPX e selecionou um SHA novo de Commons CSV. A suíte
Linux terminou com 287 casos aprovados, 17 opcionais omitidos e zero falhas.
O registro preserva fonte testada, logs e escolhas. Nenhuma nova coleta foi
disparada; os insumos de construção ainda precisam acompanhar as novas âncoras.

Próximas etapas:

1. Preparar os insumos de construção e dependências para as âncoras selecionadas,
   especialmente a nova versão de Commons CSV.
2. Selecionar os demais projetos com o mesmo corte e preservar seus registros;
   executar baseline, qualificação e coleta com novas identidades de lote.
   HTTPX e Commons CSV também precisam dessa coleta para a pesquisa final.
3. Organizar os demais repositórios em lotes usando os tempos observados. Projetos
   maiores podem exigir mais tempo; o piloto pequeno não garante o prazo deles.
4. Conferir importação/restauração dos novos pacotes e publicar os resultados
   verificados e seus objetos LFS mediante autorização. O custo efetivamente
   cobrado pela AWS ainda não foi apurado.

Os insumos reutilizáveis ficam em `tools/mutation-analysis/projects/`. A
revisão da monografia foi adiada a pedido do usuário. Publicação Git/LFS e
recuperação por clone são etapas posteriores à autorização de publicação.
