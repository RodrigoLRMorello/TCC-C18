# Validação nativa local obrigatória

Opção A autorizada pelo usuário em 24/10/2026. Código em
`tools/mutation-analysis/validate-native.py`. O gate complementa a suíte padrão:
uma suíte rápida com integrações ignoradas não autoriza liberação nativa.

## Contrato

- Descobrir todos os 14 casos nativos: os 13 anteriores e a nova instalação Linux.
- Rejeitar caso ausente, erro de importação, falha, erro ou qualquer skip.
- Parar na primeira falha; uma execução parcial permanece bloqueada.
- Registrar IDs dos casos, imagens resolvidas, falhas e skips em `validation.json`,
  com o log completo em `tests.log` e recibos nativos em subdiretórios próprios.
- Usar uma raiz nova por tentativa. Nunca completar uma tentativa parcial
  regravando sua saída como se fosse a execução integral seguinte.

Esses testes comprovam os contratos técnicos cobertos. Não concedem qualificação
científica aos perfis nem aceite de corpus. Imagens, operadores, isolamento,
suítes das fixtures e regras de resultado continuam sujeitos aos contratos
existentes. Os testes negativos só passam quando observam o bloqueio esperado.

## Preparação e execução

Usar Python >=3.11, Git, cliente Docker e servidor Docker Linux. Preparar as
imagens dos Dockerfiles em `tests/fixtures/{java-maven,java-gradle,python-project}`
e suas bases/cache. O cliente e as imagens usados precisam estar acessíveis
ao processo que executa o gate.

No diretório `tools/mutation-analysis`:

```sh
python validate-native.py --prepare-only --output NEW-PREPARATION-OUTPUT
python validate-native.py --output NEW-NATIVE-OUTPUT --python-image temporal-analysis-cosmic-ray-qualification:8.7.0 --java-image temporal-analysis-commons-csv-coverage:20260923-r1
```

Os nomes de saída são placeholders para diretórios novos. `--prepare-only`
exercita os construtores por caso, sem executar corpos nativos ou inicialização
de classe que produz I/O externo. Seu resultado é `prepared-only`, sempre com
`native_validated=false`.

A imagem Python deve ter Python, setuptools >=68 e wheel e ser indicada por
uma tag local utilizável em `FROM`. O executor recebe seu ID resolvido. A imagem
Java usada no teste negativo deve ter Java/Maven, mas não PIT no cache offline
`/opt/temporal-analysis-m2`; as provas positivas usam os Dockerfiles completos
Maven/Gradle. Não usar a imagem positiva para falsificar a ausência de PIT.

O gate prepara TEMP/TMP e o limite de descoberta Git em sua própria raiz,
habilita explicitamente as integrações e não aceita seus skips. A instalação
Linux ocorre sem rede, fora do checkout, verificando imports recursivos, perfis,
bytes do observador e as três entradas CLI.

O workspace Linux precisa permitir execução de arquivos. O gate rejeita um
TEMP montado com `noexec` antes de iniciar a matriz. Nesta máquina, o `/tmp`
da VM Docker tinha essa restrição; a preparação usa volume Linux próprio com
execução permitida. Nenhuma checagem do executor ou limite dos testes é relaxado.

## Referências nativas reproduzíveis

Os antigos bundles M08/M09 não foram localizados. Com autorização explícita,
os dois testes de resultados agora geram suas referências por execução real
das fixtures versionadas, sem modificar as verificações existentes:

- PIT Maven e Gradle: 24 mutantes no escopo completo e 22 no restrito, com
  inclusão estrita das identidades restritas no conjunto completo.
- Cosmic Ray: dumps reais e rejeição da normalização sem evidência estruturada
  de timeout; comparação real de timeout e falha que imprimem o mesmo texto.

`results/reference/reference.json` marca `kind=fresh-native-fixtures` e
`historical_bundles_recovered=false`. Fontes/configurações, baseline, mapas,
comandos e recibos são gerados em saída nova. Isso não recupera os bundles
antigos nem revalida retroativamente suas execuções.

Se os originais forem recuperados, `--historical-evidence PATH` usa explicitamente
os layouts `m08-completion/proof-2` e `m09-m10/proof-2` em modo de leitura. Não há
dependência implícita de uma `.venv/acceptance` particular da máquina.

## Evidências desta execução

Tentativas, logs, insumos recuperados e comparações ficam na raiz ignorada
`qualification-artifacts/native-validation-2026-10-24/`. O histórico de falhas
anteriores permanece em
[refactoring-native-validation-pt-br.md](refactoring-native-validation-pt-br.md).
Resultados finais devem distinguir a matriz nativa, a suíte padrão e o replay
histórico; nenhum deles substitui os outros.

## Resultado de fechamento — 24/10/2026

O gate integral da tentativa Linux 7 passou: **14 casos executados, zero skips,
zero falhas e zero erros**, em 959,186 segundos. Evidência local:
`qualification-artifacts/native-validation-2026-10-24/linux-attempt-7/validation.json`,
acompanhada de `tests.log`, recibos e dados nativos. O controlador executou sobre
volume Linux próprio, com o acesso ao socket Docker autorizado explicitamente
pelo usuário. A consulta inicial verifica os IDs e o sistema das imagens em
cache; cada execução mantém também as verificações canônicas do executor.

A suíte padrão final descobriu 258 casos distintos: 244 não nativos passaram,
e os 14 opcionais foram encaminhados ao gate acima, onde efetivamente passaram.
Os seis testes do gate cobrem skip, caso ausente, preparo quebrado, montagem
sem execução, imagem inadequada para `FROM` e os construtores reais. A análise
AST confirmou a preservação dos 13 casos nativos anteriores e suas asserções.
Nenhum código de produção ou regra científica foi alterado neste fechamento.

Falhas e tentativas anteriores foram preservadas. As correções foram:

- Substituir duas referências remanescentes ao construtor antigo por
  `JavaBuildFixture`; o preparo passa antes de invocar Docker.
- Aplicar o modo executável também ao arquivo da fixture OCI, além do índice
  Git. A verificação de preservação de modo permanece obrigatória.
- Usar filesystem Linux com execução permitida. A sondagem mostrou `noexec`
  no `/tmp` da VM e execução efetiva no volume ext4, com o mesmo usuário sem
  privilégios. Nenhum prazo dos casos nativos foi aumentado.
- Gerar referências nativas novas para os dois testes cujos bundles antigos
  não foram localizados, mantendo contagens, identidades e rejeições existentes.

O insumo HTTPX foi restaurado dos objetos Git remanescentes no commit
`b5addb64f0161ff6bfe94c124ef76f6a1fba5254`. O TAR recuperado com a configuração
original de CRLF coincide byte a byte com `source.tar` preservado; o checkout
foi restaurado em LF e está limpo. Somente 125 arquivos ausentes e metadados Git
ausentes foram recuperados; nenhum arquivo existente foi substituído.

Os leitores antigo e novo validaram os relatórios oficiais e as auditorias de
HTTPX e Commons CSV, produzindo projeções com hashes idênticos e sem bloqueios.
A saída de comparação tem SHA-256
`103a6aed290acdc1ea69e1fb120d579106fe01772e6d9e1de763381916b1e2c8`.
O manifesto final confirma **5.775 arquivos científicos intactos**.

`closure.json` na raiz dessa execução consolida os resultados, conferidos por
`audit-closure.py`. A validação técnica está encerrada. Não houve nova coleta
oficial, alteração de aprovação histórica ou concessão de aceite científico.
