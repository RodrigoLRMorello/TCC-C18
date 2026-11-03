# Adaptação de um teste de memória do Commons Text

Foi desativado somente
`org.apache.commons.text.TextStringBuilderTest.testOutOfMemoryError`, na âncora
`5486450b1c004dd4ac8a390e4a59614f58657906`. O teste documenta consumo de pelo
menos 7 GiB e sua primeira alocação acontece antes do tratamento da falta de
memória. O autor optou por omitir esse teste de estresse, mantendo as duas VMs
de 8 GiB. Não foi criado um mecanismo geral para ignorar testes com falha.

A [receita e justificativa](../../../../tools/mutation-analysis/projects/commons-text/README.md)
preservam o patch, os hashes original/adaptado e o aplicador. A adaptação usa
`@Disabled` no método, sem excluir a classe ou modificar código de produção.
Imagem, baseline, compilação para o mapeamento e PIT usam o mesmo aplicador.
O checkout da âncora permanece original; a mudança ocorre nas cópias de execução.
Todas as janelas devem usar essa mesma suíte adaptada, com a exceção declarada
nas análises da pesquisa.

Os quatro testes de regressão passaram: somente o método escolhido muda, a
reaplicação mantém os bytes e fontes divergentes são recusadas sem escrita.
A suíte executada na construção da imagem registrou 1.989 testes, zero falhas,
zero erros e quatro omissões. O XML distingue:

- `testOutOfMemoryError`: desativado explicitamente pelo patch autorizado.
- `testOutOfMemoryError2` e `testOutOfMemoryError3`: abortados pelo próprio
  código original ao detectar falta de heap; os métodos não foram alterados.
- `testSystemPropertyDefaultDefaultEnv`: omitido por uma condição original de
  acesso ao módulo Java. Também não foi alterado.

A validação local usa aproximadamente 3,73 GiB disponíveis no Docker, sem aumento
de memória. Não é uma nova coleta oficial nem aceite científico. O lote de quatro
projetos já iniciado nas VMs não foi alterado por esta adaptação.

## Resultado da tentativa independente

A baseline executada pelo controlador registrou 1.989 testes, zero falhas,
18 erros e quatro omissões. Os erros são de resolução de nomes e acesso HTTPS:
a execução usa rede desativada, enquanto a suíte consulta o próprio hostname,
`apache.org` e páginas HTTPS externas. O erro do teste de memória não se repetiu.
O checkout original permaneceu limpo e os insumos executáveis da receita foram
comparados com a cópia congelada, sem divergências.

O projeto **continua bloqueado para coleta**; a qualificação do PIT não começou.
O dry-run de aquecimento do PIT passou durante a construção, o que não substitui
essa qualificação. O próximo passo exige escolher entre permitir rede para
preservar os testes originais ou adaptá-los para serviços locais reproduzíveis.
Nenhum outro teste foi desativado para contornar o novo bloqueio.

## Evidência recuperada

[validation.json](validation.json) resume os estados e identifica a imagem, o
controlador, a âncora e o checksum do arquivo compactado.
[commons-text-qualification.tar.gz](commons-text-qualification.tar.gz), com cerca
de 730 KiB e 138 arquivos, usa Git LFS. Apesar do nome padronizado, o arquivo
preserva uma tentativa bloqueada, sem resultado de qualificação.

| Caminho no arquivo | Conteúdo |
| --- | --- |
| `output/commons-text/` | Escopos, construção, baseline e lock bloqueado |
| `workspaces/commons-text/build-context/` | Receita congelada, fonte original, patch e aplicador |
| `control/` | Configuração efetiva e registro de triagem |
| `checks/` | Regressão final, build exploratório e 103 XMLs JUnit desse build |
| `logs/`, `native-results.json` | Comandos, estados e tempos da tentativa independente |
| `replay/run-native.py` | Helper usado na preparação local |
| `archive-manifest.json` | Hashes dos membros, conferidos após compactação |

Os XMLs em `checks/` são da construção da imagem; a baseline independente tem
seus próprios logs e recibos em `output/commons-text/baseline/`. O controlador
é o mesmo da [validação de compatibilidade](../preparation-compatibility-2026-10-31/README.md),
que preserva seu código. O erro de heap anterior permanece no registro da
preparação inicial. A restauração de um pacote oficial com esta receita depende
de uma coleta futura; este arquivo é evidência técnica, não um pacote oficial.
