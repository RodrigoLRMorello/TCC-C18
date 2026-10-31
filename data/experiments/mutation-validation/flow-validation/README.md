# Validação técnica do fluxo final

Registro de 31/10/2026, executado sobre uma cópia isolada do código. Os testes
usam fixtures pequenas e controladas. Não são resultados científicos de HTTPX,
Commons CSV ou dos demais repositórios selecionados.

| Verificação | Resultado |
|---|---|
| Suíte geral Linux | 278 passaram; 17 opcionais omitidos; zero falhas/erros. |
| Integrações nativas Linux/Docker | 16 passaram; zero omissões/falhas/erros. |
| Git LFS no Windows | Um teste real de clean/smudge passou, sem publicação remota. |
| Restauração Java e Python | Pacotes importados e restaurados com evidência nativa inalterada. |

As 17 omissões da suíte geral são os 16 casos executados pela rodada nativa
separada e o caso LFS executado no Windows. O teste LFS usa somente um índice
Git temporário. Nenhum commit ou alteração no índice do projeto é necessário.

## Evidências

- [validation.json](validation.json): resultados consolidados, ambiente de
  controle, limites e hashes dos arquivos deste registro.
- [source-manifest.json](source-manifest.json): hashes dos arquivos congelados
  antes dos testes, incluindo controlador, testes, perfis e documentação.
- [evidence.tar.gz](evidence.tar.gz): logs completos, resultados das suítes,
  ambiente, recibos de restauração, manifestos dos pacotes das fixtures e
  conferência dos insumos preservados.

O arquivo compactado conserva a comprovação técnica, sem duplicar as imagens
Docker e os workspaces temporários. Os testes, fontes das fixtures e ferramentas
de validação permanecem em `tools/mutation-analysis/`. O inventário identifica
os bytes usados; documentos de estado podem ser atualizados após a validação.

## Reexecutar

Em um workspace Linux executável, com Docker, as imagens e dependências das
fixtures já disponíveis, seguir a seção Verify do
[README do componente](../../../../tools/mutation-analysis/README.md).
`validate-native.py` exige todos os 16 casos sem omissões. A validação de
restauração usa as imagens de fixtures `tcc-mutation-native-python:20261024` e
`tcc-mutation-native-maven:20261024`; seus IDs e os das imagens de execução
ficam registrados nos manifestos/logs arquivados.

Esta rodada confirma execução única por conjunto distinto de arquivos, aceite
automático sem responsável ou limiar de escore, preservação dos estados nativos,
integridade de transporte e restauração. O ganho de tempo e o comportamento nos
repositórios reais ainda dependem de uma nova coleta nas duas VMs. Não houve
operação AWS, publicação remota Git/LFS ou revisão da monografia nesta rodada.
