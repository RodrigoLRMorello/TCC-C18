# Validações nativas da refatoração

**Atualização de fechamento, 24/10/2026:** a opção A foi executada. A rodada
integral passou nos 14 casos nativos, sem skips, falhas ou erros. O replay HTTPX
também foi concluído após recuperar seu insumo Git. Veja o
[guia e resultado atual](native-validation-pt-br.md). As seções seguintes
preservam as tentativas e pendências do estado anterior; não descrevem mais
o estado final da validação técnica.

Registro separado das verificações locais, em 24/10/2026. Nenhum resultado de
fixture sintética ou teste ignorado comprova execução nativa ou aceite científico.
Evidências históricas continuam válidas apenas para seus próprios contextos;
não são apresentadas como execução do controlador refatorado.

## Tentativas e impedimentos

Docker informou servidor Linux. Uma sondagem da imagem local
`temporal-analysis-cosmic-ray-qualification:8.7.0` executou e informou setuptools
79.0.1. Isso comprova somente a disponibilidade dessa sondagem.

A prova OCI com a imagem local
`sha256:03986f0003ee65f83f4cf1b5dc5c26d53074193fbe8b14b21c4a2bd328817370`
falhou em `docker create`, após o limite original de 30 segundos, antes da
execução do candidato. O comando usava bind mounts Windows. Não se alteraram
isolamento, limite ou regras científicas para obter sucesso. Log e recibo:
`qualification-artifacts/refactoring-2026-10-24/native-reference-oci.log` e
`native-reference-oci/success/verification/receipt.json` sob a mesma raiz.

A tentativa de instalação Linux por cópia para um contêiner sem bind mount
também ficou em `docker create`; foi interrompida antes da instalação. Não há
sucesso de instalação Linux. O teste Windows de instalação normal, offline e
fora do checkout passou e permanece na suíte padrão.

Na retomada, a inspeção Docker respondeu e confirmou que os dois contêineres
temporários das tentativas anteriores não existiam. Repetiu-se então a prova
OCI com o controlador final, a mesma imagem e uma raiz nova:
`qualification-artifacts/refactoring-2026-10-24/native-final-oci/`.
O teste falhou na verificação inicial: `docker create` novamente excedeu
30 segundos; a remoção do contêiner temporário também excedeu 30 segundos.
O recibo em `success/verification/receipt.json` preserva ambos os erros.
O log separado é `native-final-oci.log` na raiz da refatoração. Não houve
execução do candidato, nem sucesso nas condições de saída não zero ou timeout.
Essa falha não foi transformada em teste ignorado ou aprovação nativa.
Uma inspeção posterior confirmou que o contêiner da última tentativa também
não existia; resultado preservado em `native-final-container-inspection.json`.

Uma execução posterior dos testes e do replay foi impedida pelo limite de uso
da revisão automática de aprovação. Após retomada autorizada pelo usuário,
essas verificações locais puderam executar. Esse impedimento não é resultado
de um teste nativo.

## Matriz ainda pendente

| Validação | Estado nesta refatoração |
|---|---|
| Instalação normal e recursos em Windows | Passou na suíte padrão. |
| Instalação normal e recursos em Linux | Pendente: criação de contêiner não concluiu. |
| Ciclo OCI e baseline reais | Pendente: criação de contêiner não concluiu. |
| Compilação Java, PIT Maven e PIT Gradle reais | Não executados nesta refatoração. |
| Cosmic Ray real, timeout estruturado e sessões paralelas | Não executados nesta refatoração. |
| Runner e fluxo otimizado nativos | Não executados nesta refatoração. |
| Releitura dos antigos bundles `.venv/acceptance` | Testes opcionais não habilitados; bundles exigidos pelos testes. |

A suíte padrão descobre e ignora explicitamente 13 testes nativos. Nenhum foi
removido para deixar a suíte verde. O teste de timeout foi adaptado ao fluxo
vigente: executar desenvolvimento completo antes de ler a população completa,
resolver referências entre janelas e exigir bloqueio oficial sem autorização.
Mantém timeout, morte, sobrevivência, escore e distinção de stdout. Essa
adaptação ainda precisa de execução nativa; qualificação amostral não substitui
a população de uma execução completa.

## Como executar depois

No diretório `tools/mutation-analysis`, com o pacote instalado, Docker Linux
funcional e imagens congeladas disponíveis, habilite somente a integração
pretendida. Use diretórios novos para cada saída. Não reutilize raízes com
tentativas anteriores. Exemplos PowerShell:

```powershell
$env:MUTATION_TEST_IMAGE = 'sha256:IMAGE_ID_LOCAL'
$env:MUTATION_TEST_EVIDENCE = 'C:/evidence/NEW-OCI-ROOT'
python -m unittest discover -s tests/integration -p test_native_oci_executor.py -t tests -v

$env:MUTATION_PIT_NATIVE_EVIDENCE = 'C:/evidence/NEW-PIT-ROOT'
python -m unittest discover -s tests/integration -p test_native_pit.py -t tests -v

$env:MUTATION_COSMIC_NATIVE_EVIDENCE = 'C:/evidence/NEW-COSMIC-ROOT'
python -m unittest discover -s tests/integration -p test_native_cosmic_ray.py -t tests -v

$env:MUTATION_TIMEOUT_EVIDENCE = 'C:/evidence/NEW-TIMEOUT-ROOT'
python -m unittest discover -s tests/integration -p test_native_cosmic_timeout.py -t tests -v
```

Os placeholders exigem valores locais reais. O teste PIT Maven/Gradle usa seus
Dockerfiles de fixture; o teste opcional de imagem Java existente é distinto.
Para os demais módulos, variáveis de habilitação e requisitos:

| Módulo `test_native_*.py` | Variável principal / requisito |
|---|---|
| `baseline` | `MUTATION_TEST_BASE_IMAGE`; opcional `MUTATION_TEST_EVIDENCE` |
| `java_mapping` | `MUTATION_JAVA_TEST_IMAGE`; opcional `MUTATION_JAVA_TEST_EVIDENCE` |
| `pit` (imagem existente) | `MUTATION_JAVA_TEST_IMAGE`; opcional `MUTATION_JAVA_TEST_EVIDENCE` |
| `results` | `MUTATION_RESULTS_EVIDENCE` e bundles históricos `.venv/acceptance` nos caminhos exigidos |
| `runner` | `MUTATION_RUNNER_EVIDENCE` |
| `optimized_flow` | `MUTATION_OPTIMIZED_NATIVE_EVIDENCE` |

Substitua o nome do módulo no comando de descoberta. Variáveis de evidência
apontam para saídas novas, não para originais históricos. Registre comandos,
versões, recibos, resultados e divergências antes de declarar liberação nativa.
Não iniciar coleta oficial cara para contornar os impedimentos destas provas.

## Replay histórico somente de leitura

O replay compara os leitores congelado e refatorado nos mesmos insumos;
serializa novas projeções apenas em memória e grava comparações em raiz nova.
Não publica relatórios, resumos ou decisões nos diretórios originais.

Commons CSV: relatório oficial validado e auditoria com `collection_complete=true`
e sem razões de bloqueio em ambas as versões. Essa igualdade preserva a decisão
anterior; não representa novo aceite científico ou nova execução PIT.

HTTPX: ambos os leitores bloqueiam na configuração porque `repository_path`
não contém um repositório Git válido; o commit âncora não pode ser confirmado.
Não se reconstruiu o checkout nem se contornou essa validação. O replay dos
resultados HTTPX permanece pendente, apesar das evidências históricas preservadas.
