# Pacotes reproduzíveis da trilha de mutação

**Transporte de 25/10/2026:** [S3 e Git LFS](s3-transport-pt-br.md) agora
consomem este formato sem alterar os pacotes. Trechos históricos abaixo que
adiam S3/publicação descrevem o escopo original do empacotador local.

**Extensão de 25/10/2026:** pacotes com decisões automáticas usam schema 2 e
preservam `decisions/policy.json`, `collection.json` e `acceptance.json` na
evidência original. Seu aceite vem da auditoria automática anterior; a
restauração o confere. O [guia de decisões](automatic-decisions-pt-br.md)
documenta essa modalidade. As regras de schema 1 e aprovação responsável
abaixo permanecem aplicáveis ao contrato histórico, sem reescrita dos pacotes.

Este documento define o formato local `schema_version=1`, sua motivação e os
comandos de empacotamento, verificação, restauração e importação local. Aplica-se
igualmente a Java/PIT e Python/Cosmic Ray. Não implementa autorização ou aceite
automáticos, transporte S3, provisionamento ou coordenação de duas VMs.

## Fluxo implementado

`coleta encerrada → auditoria → pacote → verificação → importação local → catálogo`

A restauração é uma operação independente: verifica o pacote, recupera fontes,
entradas e imagem e executa a auditoria com o controlador arquivado. Não executa
novamente a mutação. Uma nova coleta precisa de configuração, autorização e saída
novas; nenhuma restauração retoma sessões oficiais parciais.

Integridade de bytes, completude da coleta, autorização e aceite científico são
estados diferentes. `decision.json` registra a auditoria existente, com
`scientific_acceptance=not-evaluated`. `summary.json` continua com seu contrato
original. O empacotador não fabrica aprovações nem altera a política
`conclusive-consensus-v1`: divergências entre três repetições continuam visíveis
nos resultados originais, e o consenso permanece uma derivação separada.

## Organização da nova coleta

Cada tentativa usa um workspace dedicado. Para as próximas coletas Linux,
padronizar `/opt/tcc-mutation/<attempt-id>` desde antes do baseline:

```text
/opt/tcc-mutation/<attempt-id>/
  inputs/
    config.json
    screening.csv
    collection-approval.json
  repository/
  build-context/
    Dockerfile
    ... harnesses e patches necessários à construção ...
  output/
    <project-id>/
  prepare-control/                 # quando o lançador EC2 for usado
  collect-control/
```

Todos os caminhos declarados, incluindo Dockerfile, triagem e autorização, devem
ficar nesse workspace. Repositório, contexto de construção, saída e controles
devem ser árvores separadas, sem sobreposição. Configuração e referências de
pesquisa ficam fora dessas árvores. O contexto deve ser dedicado e conter os
arquivos necessários ao build; evitar usar a raiz inteira do TCC como contexto.
O Dockerfile pode ficar no contexto de construção.
Também pode ser um arquivo versionado no clone Git; a restauração preserva
essa posição sem criar um conflito com a clonagem.

Motivo: os contratos atuais vinculam caminhos absolutos. Adotou-se restaurar os
mesmos caminhos, preservando os validadores. Uma alternativa seria introduzir
referências lógicas portáveis e versionar os contratos de configuração,
autorização e auditoria; isso ampliaria consideravelmente esta alteração.
Não se usam symlinks nem se editam recibos para simular os caminhos antigos.

O pacote pode ser inspecionado/importado em Windows ou Linux. A restauração
auditada exige plataforma compatível e o mesmo caminho absoluto, em máquina
limpa ou após preservar o workspace anterior em outro local. O diretório de
destino não pode existir, mesmo vazio. A CLI não move nem remove dados existentes.

## Conteúdo e finalidade

```text
data/experiments/mutation/
  README.md
  catalog.csv                         # gerado pelo importador
  <batch-id>/<project-id>/<attempt-id>/
    README.md
    manifest.json
    decision.json
    summary.json                      # somente pacote oficial completo
    metrics.csv                       # somente pacote oficial completo
    evidence.tar.gz
    reproduction.tar.gz
```

| Arquivo | Finalidade e leitura |
| --- | --- |
| `README.md` | Índice curto, estado, identidade e localização da evidência nos arquivos compactados. |
| `manifest.json` | Inventário para máquinas: identidade, ambiente, caminhos, tamanhos, permissões e SHA-256 de arquivos externos e membros internos. Pode ser extenso; não é o relatório de análise. |
| `decision.json` | Resultado da auditoria nativa e motivos de bloqueio, política aplicada e limites do pacote. Não representa um novo aceite. |
| `summary.json` | Cópia sem alterações do resumo oficial existente. Suas referências em `details` apontam para os arquivos dentro de `evidence.tar.gz`. |
| `metrics.csv` | Uma linha por marcador vazio ou repetição de condição canônica, com estado, contagens, escore bruto e duração preservados. Valores indefinidos ficam vazios. Não duplica aliases de janelas nem recalcula consenso. |
| `evidence.tar.gz` | Toda a saída original do projeto: lock, escopos, logs, recibos, entradas, baseline, qualificação, XML, SQLite, dumps, observações de timeout, JSONL, repetições e relatórios produzidos. Não filtra evidência nativa. |
| `reproduction.tar.gz` | Controlador, histórico Git autocontido, entradas declaradas, contexto de construção, controles fornecidos, documentação disponível e imagem exata da ferramenta. |
| `catalog.csv` | Índice ordenado de pacotes importados: lote, projeto, tentativa, tipo, linguagem, SHA, hash do manifesto, caminho e tamanho compactado. |

Em `reproduction.tar.gz`:

- `workspace/`: entradas e controles nas posições relativas originais. A triagem
  é preservada inteira, pois a autorização vincula o hash do arquivo completo.
- `repository.bundle`: histórico Git alcançável a partir de `HEAD`, incluindo
  o anchor e seus ancestrais. A criação verifica checkout limpo, história completa
  e bytes do Git; clones rasos, submódulos e links Git não são suportados.
- `controller/mutation_analysis/`: inventário de runtime usado pelo digest do
  controlador, incluindo perfis e observador. A execução não depende de pip nem
  de instalar dependências de build na restauração.
- `images/tool.tar`: imagem salva por ID completo, com camadas e configuração.
  A restauração a carrega e confere ID, sistema Linux e arquitetura. A receita
  também é preservada; ela, sozinha, poderia depender de downloads futuros.
- `documentation/`: cópia das decisões e arquitetura disponíveis no checkout
  do controlador, incluindo este documento. Uma instalação sem o checkout não
  possui esse contexto documental; os arquivos técnicos obrigatórios continuam
  preservados. Usar o checkout documentado nas coletas da pesquisa.

Caches Python e ambientes virtuais são excluídos dos inputs de construção e
controle. Diretórios/arquivos conhecidos de credenciais nesses inputs causam
bloqueio. Não se exporta o ambiente de variáveis do host nem a configuração AWS.
Revisar os inputs declarados: nomes de arquivos não permitem detectar todo segredo.
Python >=3.11, Git >=2.31, Docker Linux, arquitetura compatível e recursos de
CPU/memória/disco continuam sendo pré-requisitos do host. O pacote não é uma
imagem completa da VM e não promete tempos ou resultados idênticos numa nova coleta.

## Proveniência e imutabilidade

Novos baselines gravam `controller_sha256` em `project.lock.json`; qualificação,
execução e auditoria nativa recusam mudança do controlador quando esse vínculo existe. Locks
históricos sem o campo continuam legíveis; não são reescritos, mas não podem
originar um pacote oficial com proveniência completa. Podem ser arquivados como
diagnóstico. O pacote oficial exige o controlador vinculado e a auditoria
individual completa; não usa o resultado global do corpus, que exige ambas as
linguagens, como pré-requisito para arquivar um projeto.

Encerrar produtores antes de empacotar. O processo confere inventários antes e
depois da captura e não altera a saída original. Sessões oficiais SQLite devem
estar fechadas, sem arquivos WAL/SHM/journal. O empacotador não faz checkpoint
nem modifica bancos preservados. Diagnósticos mantêm também os sidecars existentes.

Os arquivos tar/gzip têm ordem e metadados normalizados, preservando conteúdo e
bits executáveis relevantes. Não incluem horário de empacotamento variável.
O manifesto não contém seu próprio hash; o catálogo registra esse hash. Isso
detecta divergência e corrupção, mas não é uma assinatura de autenticidade:
preservar a referência confiável no histórico Git. Não há commit/push automático.

## Comandos

Após concluir o relatório oficial, usando caminhos concretos da tentativa:

```sh
mutation-analysis package --config /opt/tcc-mutation/attempt-1/inputs/config.json --output /opt/tcc-mutation/attempt-1/output --workspace /opt/tcc-mutation/attempt-1 --destination /srv/packages/project-attempt-1 --batch-id batch-1 --attempt-id attempt-1
mutation-analysis verify-package --package /srv/packages/project-attempt-1
mutation-analysis import-package --package /srv/packages/project-attempt-1 --destination data/experiments/mutation
```

O destino do pacote deve ser novo e externo ao workspace. Fornecer controles do
lançador com `--control PATH`, repetível; eles não são descobertos implicitamente.
Pacotes oficiais exigem controles fornecidos em estado `completed`. Os controles
devem ser preservados para diagnóstico operacional, além da saída científica.

Para uma tentativa interrompida, usar os mesmos argumentos com
`--kind diagnostic`. Esse modo não cria resumo/métricas oficiais. Se a imagem
não estiver disponível, preserva a causa em `environment.image_capture_error`.
Os logs e resultados parciais permanecem no pacote. Não se deve interpretar
`diagnostic-restored` como coleta oficial completa ou autorização para retomá-la.
Esse modo ainda exige configuração válida e checkout/histórico Git íntegros;
não é um coletor genérico de diretórios cuja clonagem ou configuração falhou.
Falhas anteriores a esses pré-requisitos precisam conservar seus controles
originais até a futura integração do coordenador de lotes.

Em outro host compatível, com o caminho original livre:

```sh
mutation-analysis restore --package /srv/packages/project-attempt-1 --destination /opt/tcc-mutation/attempt-1
```

A restauração primeiro verifica arquivos e membros dos arquivos compactados.
Rejeita membros extras/duplicados, escapes de caminho, links e tipos especiais;
não usa `extractall`. Reconstrói o Git sem converter LF/CRLF, preserva entradas,
carrega a imagem e publica o workspace. Depois executa uma auditoria em processo
novo, com `PYTHONPATH` apontando para o controlador arquivado. Compara o inventário
nativo, relatório, resumo e CSV com a coleta original. Não chama `prepare` ou
`collect` do lançador EC2, que verificariam a identidade da VM original.

O recibo e logs dessa auditoria ficam em `.reproduction/`, fora da saída científica.
Se a auditoria falhar após publicação, a CLI retorna erro e preserva o workspace
e `restoration.json` como `blocked` para diagnóstico. Não há limpeza automática.

Para executar a pesquisa novamente, usar outro workspace e outra saída. A imagem
carregada pode receber uma tag local e servir como base de um novo Dockerfile;
assim, as ferramentas e dependências já preservadas não precisam ser baixadas.
Apontar a nova configuração para esse contexto e executar o fluxo normal desde
o baseline, com a autorização correspondente. Não alterar o pacote restaurado
ou reutilizar seus recibos como evidência da nova execução. Reconstituir apenas
pela receita original é uma alternativa que pode exigir acesso externo às bases
e registries; a imagem salva evita essa dependência para o ambiente da ferramenta.

## Importação e catálogo

`import-package` recebe um diretório local já disponível. Faz staging, verifica
os bytes copiados e publica em `<batch>/<project>/<attempt>`. Reimportação idêntica
é idempotente; mesmo identificador com outro manifesto bloqueia. O catálogo é
derivado dos manifestos e substituído atomicamente; não mantém um banco de dados.
Somente um importador deve escrever na coleção por vez.

O catálogo não substitui `verify-package`: ele identifica o manifesto de cada
pacote importado, sem reler todos os arquivos compactados antigos a cada importação.
Antes de atualizar o catálogo, o importador confere os hashes dos manifestos já
catalogados e bloqueia alterações ou remoções. Um pacote local recuperado sem
entrada anterior passa por uma verificação completa antes de entrar no índice.
Depois de importar, preservar pacotes como imutáveis. Arquivos grandes continuam
compactados. A escolha entre Git LFS e divisão em partes para publicação remota
foi resolvida a favor de Git LFS na integração de transporte posterior.

## Validação e próximos passos

Testes unitários cobrem determinismo, extração segura, corrupção e preservação.
Testes de integração usam Git real, auditorias completas Java/Python e um processo
novo com o controlador arquivado; o transporte de imagens desses testes é simulado.
Essas fixtures não qualificam repositórios científicos. Validação nativa deve
registrar separadamente o uso de ferramentas e imagens reais.

O módulo de reprodução oferece quatro casos nativos: dois com o contrato
histórico e dois com decisões automáticas. Eles são separados do gate histórico
de 14 casos. Em
Linux com filesystem executável e imagens das fixtures já preparadas, configurar
`MUTATION_REPRODUCIBILITY_EVIDENCE` para uma raiz nova e
`MUTATION_REPRODUCIBILITY_PYTHON_IMAGE` / `MUTATION_REPRODUCIBILITY_JAVA_IMAGE`
para as imagens locais completas Python/Cosmic Ray e Java/Maven/PIT. Executar:

```sh
python -B -m unittest discover -s tests/integration -t tests -p test_reproducibility_native.py -v
```

Esse comando executa baseline, qualificação e três repetições reais das pequenas
fixtures, empacota incluindo a imagem, importa localmente e restaura no caminho
original. `validation.json` e os recibos ficam na raiz solicitada. Aprovações
históricas e decisões automáticas usadas pertencem exclusivamente às fixtures
de teste, nunca ao corpus científico.

As decisões automáticas estão implementadas. Sua
[validação de 25/10](automatic-decisions-validation-2026-10-25.md) executou
explicitamente os dois casos automáticos; não reexecutou os dois históricos.
O transporte S3 e a importação remota estão no guia específico acima.
Etapas futuras: validação no serviço real e lote com duas VMs.
Elas devem consumir o formato local existente. Nenhuma etapa
futura pode apagar a evidência antes de confirmar a integridade do arquivamento.

Resultados, evidências e limites da implementação estão no
[registro de validação](reproducibility-validation-2026-10-24.md).
