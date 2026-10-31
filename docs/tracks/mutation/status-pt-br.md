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

Próximas etapas:

1. Preparar um lote novo de HTTPX e Commons CSV com os insumos atuais e conferir
   as conexões das duas VMs, sem reutilizar identidades de tentativas anteriores.
2. Executar o par, recuperar os pacotes do S3, conferir importação/restauração e
   medir tempo e custo do fluxo final.
3. Usar essa medição para organizar os demais repositórios em lotes. Projetos
   maiores podem exigir mais tempo; o piloto pequeno não garante o prazo deles.
4. Publicar os resultados verificados e seus objetos LFS mediante autorização.

Os insumos reutilizáveis ficam em `tools/mutation-analysis/projects/`. A
revisão da monografia foi adiada a pedido do usuário. Publicação Git/LFS e
recuperação por clone são etapas posteriores à autorização de publicação.
