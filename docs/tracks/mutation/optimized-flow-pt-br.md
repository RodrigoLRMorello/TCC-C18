# Fluxo otimizado da trilha de mutação

Decisão autorizada pelo responsável em 6 de outubro de 2026. Implementação
restrita a `tools/mutation-analysis/`; o piloto integrado e as outras trilhas
permanecem fora deste fluxo. O contrato dos novos artefatos é `mutation-flow-v2`.

## Sequência operacional

1. Fixar o checkout limpo, SHA, raízes de produção, exclusões, imagem,
   comandos, versões, operadores e `workers` antes do baseline. Fixar também
   os caminhos de `screening_reference` e `research_approval`.
2. Executar `validate`, `scopes` e um baseline completo. Qualificação e coleta
   auditam os recibos desse baseline, sem repetir sua suíte sem necessidade.
3. Executar `qualify`: enumerar a produção inteira e executar uma amostra
   técnica determinística. Em Python, selecionar a primeira oportunidade
   estrutural de cada operador disponível, no máximo dez mutantes. A enumeração
   completa permanece em SQLite/dumps; trabalhos fora da amostra permanecem
   pendentes e não entram em escores ou medições. Em Java, enumerar cada filtro
   distinto com PIT em `DRY_RUN` e executar os arquivos representativos que
   contêm a primeira oportunidade de cada operador disponível. PIT filtra
   classes; portanto essa amostra pode conter mais de três mutantes.
4. O responsável revisa a evidência técnica e fornece a autorização externa
   para **coleta**, vinculada à triagem individual, SHA, imagem, configuração e
   digest da decisão. A amostra não qualifica cientificamente um candidato.
5. Executar `run --mode official`: três repetições independentes e completas
   por conjunto distinto de arquivos. Não exigir uma coleta completa anterior
   em `development`; esse modo continua disponível para diagnóstico opcional.
6. Executar `report --mode official` e `corpus`. Aceitar somente após auditar
   os resultados nativos completos, o consenso das três repetições, os
   filtros e a autorização. Pela decisão de 12 de outubro de 2026, aplicar
   `conclusive-consensus-v1`: um único estado conclusivo observado prevalece
   sobre timeout/erro; conflitos morto/sobrevivente e casos apenas timeout/erro
   ficam separados e fora do escore. Preservar a estabilidade estrita e todas as
   observações no relatório. Ausência de identidades, falha ou corrupção continua
   bloqueando. A integração em fixtures não aceita candidatos reais.

Operadores sem oportunidades são registrados como ausentes naquele projeto;
não são removidos do perfil. Falha de execução de um operador disponível
bloqueia a validação técnica. Versões e operadores não mudam entre condições.

## Primeira falha e isolamento

O baseline usa o comando original. O comando de mutação mantém os mesmos
testes disponíveis e acrescenta `-x` ao pytest ou `-f` ao unittest. O teste que
falha já distingue o mutante do original: os testes seguintes deixam de executar
para aquele mutante. Sobreviventes continuam precisando passar todos os testes.
Runners personalizados conservam o comando declarado; não há flag genérica
de interrupção presumida para wrappers.

PIT recebe `fullMutationMatrix=false`: usa a seleção e interrupção nativas, sem
exigir uma matriz completa de testes por mutante. Maven e Gradle recebem o
mesmo perfil, limite e número de threads; os logs efetivos são auditados.
Gradle recebe `--dryRun true` pelo `argumentProviders` público de `JavaExec`.

`workers` é inteiro positivo, padrão `1`, e fica congelado na configuração.
Em Python controla sessões **por arquivo** em paralelo, cada uma em seu próprio
checkout, contêiner e diretório de evidência. Dentro de cada sessão, o distribuidor
local continua sequencial e conserva o observador de timeout. Em PIT controla
as threads nativas. Aumentar `workers` exige uma nova configuração e saída;
nunca variar recursos entre janelas de um mesmo experimento.

Os mutantes continuam sendo avaliados individualmente: não se aplicam várias
mutações simultaneamente ao mesmo programa. O paralelismo não mistura estados
ou resultados. Não se introduz seleção de testes por cobertura em Python.

## Condições idênticas e tempo

Agrupar somente janelas com o mesmo conjunto exato de arquivos no mesmo
ambiente. A primeira condição na ordem `full, 3, 6, 9, 12` é a canônica. As demais
recebem apenas `reference.json`, que aponta explicitamente para ela. A auditoria
recalcula os grupos e rejeita referências incorretas, ciclos ou dados extras.

Relatórios preservam as cinco janelas, mas identificam `canonical_window`,
`shared_measurement` e `independent_condition`. Resultados compartilhados não
criam observações independentes ou tempos novos. Cada conjunto distinto mantém
suas três repetições completas. O número de execuções oficiais é `3 × U`, com
`U` conjuntos distintos não vazios; escopos vazios recebem um marcador.

Após concluir a coleta e validar `report --mode official`, o fluxo publica
`summary.json` na raiz do projeto, depois de `report.json` e `report.md`.
O resumo estruturado apresenta conclusão, estabilidade, métricas por janela,
economia de tempo e contagens de identidades de `full` incluídas ou omitidas.
Janelas compartilhadas ficam explícitas e não duplicam os totais. Execuções
parciais, bloqueadas, instáveis ou com evidência inválida não publicam nem
substituem esse resumo. Desenvolvimento não o gera. Sua geração não executa
a auditoria de aceitação do `corpus`; essa distinção aparece no próprio JSON.
As três projeções podem ser reconstruídas sem modificar a evidência nativa.

Nos novos resultados, `duration_seconds` mede o tempo decorrido da condição,
incluindo preparação das cópias, enumeração, execução, dumps, auditoria e
normalização. `timing.json` e `auxiliary_durations_seconds` preservam separadamente
o tempo decorrido e o esforço nativo somado (`init + exec` em Python; comando
PIT em Java). A soma de sessões paralelas não representa o tempo decorrido.
Imagem, baseline, qualificação e relatório não entram no cronômetro da condição.
O executor verifica os blobs Git em uma chamada `cat-file --batch`, preservando
bytes exatos e modos, sem filtros de texto ou conversão de quebras de linha.

## Autorização e estados

**Revisão de 25/10/2026:** novas coletas podem usar
`decision_policy="automatic-decisions-v1"`, com triagem vinculada por URL.
`qualify` produz a prontidão; `report --mode official` registra o aceite após
auditoria nativa. Não há responsável atribuído, aprovação por execução ou
limiar novo de escore/conflitos. Os parágrafos de aprovação individual abaixo
descrevem a modalidade histórica. Ver o [guia atual](automatic-decisions-pt-br.md).

Para `mutation-flow-v2`, a aprovação mantém os campos de vínculo descritos no
guia operacional e usa `schema_version=2`, `purpose="collection"`,
`mutation_argv` e `workers` idênticos à configuração congelada. O programa não
gera aprovação do responsável. Os inputs oficiais preservam essa aprovação;
`qualification/profile.json` continua com `qualified=false`.

Antes da coleta, o corpus pode registrar `ready-for-collection` em
`corpus/collection-readiness.json`, sem marcar o candidato `accepted`.
Após a coleta, `corpus/mutation-corpus.json` registra a decisão final; a
aceitação exige a auditoria de todas as execuções canônicas e referências.
Esses dois documentos são imutáveis e não sobrescrevem um ao outro.

Evidências anteriores conservam seu contrato e suas limitações. Aprovações da
versão anterior não liberam o novo fluxo. Qualificações parciais antigas não
são retomadas, promovidas ou transformadas em amostras aprovadas. Usar uma
saída nova para novas execuções. Não comparar tempos do contrato antigo,
baseados na soma nativa, diretamente com os tempos decorridos do contrato novo.

## Comandos

Executar no diretório `tools/mutation-analysis/`, com `PROJECT.json` fornecido
pelo responsável. Os exemplos não constituem autorização de coleta real.

```powershell
python -m mutation_analysis validate --config PROJECT.json
python -m mutation_analysis scopes --config PROJECT.json --output OUTPUT
python -m mutation_analysis baseline --config PROJECT.json --output OUTPUT
python -m mutation_analysis qualify --config PROJECT.json --output OUTPUT
# Após revisão e autorização externa de coleta:
python -m mutation_analysis run --config PROJECT.json --output OUTPUT --mode official
python -m mutation_analysis report --config PROJECT.json --output OUTPUT --mode official
python -m mutation_analysis corpus --configs PROJECT-LIST.json --output OUTPUT
```

Este fluxo reduz trabalho repetido; não estabelece uma redução de tempo medida
no Werkzeug ou no corpus. A qualificação técnica curta do Werkzeug terminou
com sucesso em 6 de outubro de 2026; coleta completa e aceitação científica
continuam pendentes. O [estado atual](status-pt-br.md) identifica a saída
preservada e a limpeza das tentativas antigas autorizada em 8 de outubro.
