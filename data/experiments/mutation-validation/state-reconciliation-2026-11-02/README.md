# Conciliação dos estados dos 44 projetos

Esta projeção de 02/11/2026 concilia os registros locais e consultas novas ao
S3/EC2. O corpus continua com 44 projetos: 24 Java e 20 Python, nas âncoras do
corte `2026-10-31T19:41:33+00:00`. Existem sete receitas e 37 ambientes ainda
sem configuração executável. Os modelos `batch.pending.json` não são lotes
prontos para disparo.

[project-states.json](project-states.json) contém os 44 estados e suas razões;
[environment-status.csv](environment-status.csv) é a projeção tabular, também
publicada no diretório da campanha. O campo `as_of_utc` registra a geração da
projeção; as fotografias AWS têm os próprios horários de atualização/consulta.
Os estados não são um monitor em tempo real.

## Resultados conciliados

| Projeto | Evidência | Consequência |
| --- | --- | --- |
| Jinja | Lote novo de 60s: coleta concluída, aceite, S3 verificado e limpeza concluída. | Resultado preservado; importação/restauração local desse pacote ainda não conferida. |
| Werkzeug | Lote novo de 60s: worker em `collect/run` na consulta. | Coleta ainda pendente de resultado final. |
| Commons CSV e Commons Codec | Lote anterior encerrado com pacotes oficiais aceitos e arquivados. | Evidência válida para seus insumos antigos; requalificação/coleta com a política de 60s ainda pendentes. |
| FastAPI | Qualificação de 60s concluída na VM: 15 mortos e três timeouts; evidência verificada e VM parada. | Prontidão técnica estabelecida; avaliar a adequação de 60s diante da baseline de 120s antes de coletar. |
| Commons Text | Nova baseline e qualificação locais concluídas com 60s; decisão `ready-for-collection`. | Candidato para preparação na VM; ainda não houve coleta oficial. |
| HTTPX | Piloto anterior aceito, importado e restaurado. | Não foi convertido em coleta nova com 60s. |
| Outros 37 | Âncoras e requisitos inspecionados. | Receitas executáveis e validações ainda pendentes; exceções permanecem explícitas. |

O lote anterior contém também as falhas de Jinja/Werkzeug com pacotes
diagnósticos verificados. A tentativa nova não sobrescreve essas falhas.

## Critérios da projeção

- `scopes`, `baseline` e `qualification` descrevem a evidência identificada na
  linha, incluindo evidência histórica. `qualification_timeout_contract`
  distingue 600s antigos, limite PIT antigo por teste e 60s totais atuais.
  `evidence_ref` usa caminhos relativos à raiz do repositório, igualmente válidos
  no JSON e nas duas cópias do CSV.
- `readiness_state` distingue receita pendente, decisão de ambiente adiada,
  integração necessária, requalificação, qualificação local, coleta e resultado
  coletado. Uma receita ou qualificação histórica não comprova prontidão atual.
- `execution_ready=true` identifica um candidato tecnicamente qualificado.
  Candidatos locais precisam de preparação nova na VM; candidatos já qualificados
  na VM dependem da preservação e reconferência do ambiente e dos insumos.
  Essa prontidão não comprova adequação do timeout ou aceitação científica. Projetos coletados ou em
  execução não são classificados como novos candidatos para disparo.
- Coleta, aceite, arquivamento, limpeza e importação/restauração têm colunas
  separadas. O aceite informado pelo worker não comprova restauração local.
- Uma correção do controlador não modifica retroativamente o resultado ou
  aceite do pacote congelado anterior. Novas tentativas preservam a identidade
  do controlador que efetivamente executaram.

## Fontes preservadas

- [current-batch-status.json](current-batch-status.json) e
  [previous-batch-status.json](previous-batch-status.json): projeções consultadas
  no S3, com resultados por tentativa e URIs de transferência.
- [current-batch-plan.json](current-batch-plan.json) e
  [previous-batch-plan.json](previous-batch-plan.json): controladores, âncoras e
  configurações congeladas desses lotes.
- [ec2-state.json](ec2-state.json): estado das duas instâncias na consulta.
- [fastapi-attempt-5.json](fastapi-attempt-5.json): resultado recuperado, com
  4.732 testes aprovados, 20 omitidos, um xfailed, 17 mutantes mortos e um timeout.
- [fastapi-attempt-5-qualification.tar.gz](fastapi-attempt-5-qualification.tar.gz):
  1.403 arquivos de evidência técnica antiga, com hashes dos membros conferidos.
- [previous-environment-status.csv](previous-environment-status.csv) e
  [previous-status-pt-br.md](previous-status-pt-br.md): projeções substituídas,
  preservadas sem reescrever os registros históricos de cada tentativa.
- [Commons Text](../commons-text-unicode-2026-11-02/README.md): correção, testes,
  tentativa nova e decisão nativa atual.

O [gerador desta projeção](reconcile-states.py) acompanha este registro; sua
versão inicial também está preservada na evidência da correção do Commons Text. Não foram alterados o inventário inicial, as âncoras, a seleção dos 44,
os lotes congelados ou a monografia. Não houve commits ou publicação Git/LFS.

A [preparação atual do FastAPI](../fastapi-60s-vm-2026-11-02/README.md)
reutiliza a instância liberada pelo Jinja. Assim, o resultado encerrado do worker
Jinja e uma EC2 novamente em execução são estados compatíveis. A classificação
do lançamento inicial que não gerou controles está preservada em `launch-a/`
nesse registro; somente a identidade com sufixo `-b` executou a preparação real.
