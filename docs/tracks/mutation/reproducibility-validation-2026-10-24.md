# Validação do pacote reproduzível — 24/10/2026

A implementação local foi validada com testes de regressão, integração e
execuções reais Java/PIT e Python/Cosmic Ray. Não houve coleta de repositórios
do corpus, alteração de autorizações históricas ou concessão de aceite científico.

O controlador final tem SHA-256
`61e7d08d7f1c7130b1a55c499c0218fa9cfeb4ec4922c1238512bf1acec48625`.
O digest coincide com a suíte Linux final, os dois pacotes nativos e o código
local entregue. Os arquivos abaixo estão sob a raiz local ignorada
`qualification-artifacts/reproducibility-2026-10-24/`.

## Resultado final

| Verificação | Resultado | Evidência local |
| --- | --- | --- |
| Suíte completa Linux | 279 casos descobertos; 263 passaram; 16 integrações nativas opcionais ignoradas; zero falhas/erros. | `standard-linux-final/validation.json`, `tests.log` |
| Java/PIT: pacote e restauração reais | Passou; três repetições, imagem preservada, auditoria e bytes nativos conferidos. | `native-attempt-3/java/` |
| Python/Cosmic Ray: pacote e restauração reais | Passou, incluindo Dockerfile versionado no próprio clone Git. | `native-attempt-3/python/` |
| Novos testes nativos | Dois executados, zero skips, em 349,126 s. | `native-attempt-3/tests.log`, `validation.json` |
| Cópia dos pacotes para o projeto | Inventários externos/internos e hashes novamente verificados em Windows. | `closure.json`, `native-attempt-3/validation.json` |
| Diff | `git diff --check` passou; avisos locais de conversão LF/CRLF não são erros de whitespace. | Verificação final do working tree. |

`closure.json` consolida somente os resultados finais. Os dois pacotes completos,
incluindo evidência nativa e imagens, ficam em
`native-attempt-3/{java,python}/package/`. Os recibos de restauração e logs foram
copiados ao lado. `catalog-import.csv` é uma cópia do índice produzido no
ambiente de teste, não um catálogo ativo nessa pasta de validação.

O volume Docker `tcc-mutation-reproducibility-20261025-a1` conserva a origem,
incluindo fontes de validação, workspaces originais/restaurados e tentativas
anteriores. Nenhuma evidência nativa anterior foi sobrescrita. A geração usa
fixtures pequenas e autorizações explicitamente identificadas como fixtures;
seus resultados não aceitam candidatos reais.

## Cobertura e correções

Os testes verificam compactação determinística, bytes binários, diretórios
vazios e bits executáveis; corrupção, membros ausentes/duplicados, links e
escapes de caminho; importação idempotente, conflitos de identidade e proteção
dos hashes anteriores do catálogo; configuração/contexto sobrepostos, captura
interrompida e preservação de restaurações bloqueadas.

A verificação final relê a árvore de evidências para detectar também arquivos
adicionados durante a captura. A restauração clona o Git e recupera a saída
antes de copiar as entradas declaradas: isso permite um Dockerfile dentro do
clone, sem criar previamente um diretório que impediria a clonagem. As auditorias
são executadas em processo novo com o controlador preservado.

Três ajustes de teste foram necessários, preservando as regras de produção:

- Delimitar os exemplos operacionais do README pela seção correta, separando
  os novos comandos de pacote da sequência antiga de execução.
- Isolar o mock de `platform.release` nos testes de EC2. O mock anterior podia
  preencher o cache de plataforma do Python com arquitetura vazia em Windows.
- Comparar somas de tempo com tolerância absoluta `1e-6`, já prevista no projeto.
  Uma asserção antiga usava igualdade exata entre `sum` e `math.fsum` e falhou
  por aproximadamente `2e-16`; as métricas e cálculos não foram modificados.

A primeira passagem padrão executada junto da terceira prova nativa preserva
essa falha em `native-attempt-3/standard-first-pass.{json,log}`. Por isso o
contêiner combinado terminou com código 1, embora os dois casos nativos tenham
passado. A suíte padrão foi corrigida e repetida separadamente, com sucesso e
o mesmo digest de runtime, em `standard-linux-final/`. Os resultados finais
não interpretam o código do contêiner combinado como sucesso global.

Uma passagem Windows anterior passou em 277 casos, com 16 skips, antes dos dois
últimos testes de fronteira e ajustes de captura/restauração. Seu resultado está
em `standard-attempt-2/`; não substitui a passagem Linux final. As primeiras
provas nativas permanecem em `native-attempt-1/` e no volume Docker, vinculadas
a seus próprios hashes de controlador.

## Limites e continuidade

A matriz histórica de 14 testes nativos da refatoração não foi reexecutada
neste trabalho. Os dois novos testes nativos de pacote foram executados
separadamente; os skips da suíte padrão não contam como sucesso nativo.

Os pacotes de fixture mediram aproximadamente 400 MiB em Java e 65 MiB em
Python, principalmente pelas imagens. A implementação importa esses arquivos
localmente no diretório do projeto. A política de publicação remota de arquivos
grandes — por exemplo Git LFS ou divisão em partes — ainda precisa ser definida
com o volume das coletas reais. Não houve stage, commit ou push automático.

O [guia de reprodução](reproducibility-pt-br.md) documenta formato, decisões,
limites e comandos. Autorização/aceite automáticos, lote com duas VMs e
transporte/importação S3 continuam como etapas futuras.
