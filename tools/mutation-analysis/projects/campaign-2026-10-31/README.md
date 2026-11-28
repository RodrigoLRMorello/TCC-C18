# Preparação da campanha com 44 repositórios

O controlador atual usa novamente o timeout nativo do PIT. A qualificação local
do Commons Text com o agente de 60s é histórica e não qualifica o controlador
atual; uma nova preparação e qualificação são necessárias. O quadro abaixo é
uma fotografia anterior à reversão do timeout Java.

Estado anterior: consultar a [conciliação de 02/11](../../../../data/experiments/mutation-validation/README.md#arquivo-historico) (`state-reconciliation-2026-11-02/README.md`)
e [environment-status.csv](environment-status.csv). A inspeção e as tentativas
descritas abaixo permanecem como histórico. Jinja concluiu a coleta nova com
60s; FastAPI concluiu a qualificação antiga com 600s e aguarda a nova verificação.
Receitas disponíveis e resultados históricos não autorizam outro disparo sem
preparação compatível com o controlador e a configuração congelados.

A lista contém exatamente os 44 aprovados em
[repository-test-validation-results.csv](../../../../data/processed/repository-test-validation-results.csv):
24 Java e 20 Python. A coluna source preserva a origem da triagem; nomes como
Chart e Csv foram vinculados aos repositórios jfreechart e commons-csv, sem
substituir a análise da branch padrão por um checkout de benchmark.

As 44 âncoras estão selecionadas no corte comum **2026-10-31T19:41:33+00:00**.
As escolhas anteriores de HTTPX e Commons CSV foram preservadas. Consultamos as
raízes e 167 arquivos de construção/CI dessas versões pelo conector GitHub;
todos os conteúdos correspondem aos hashes de blob Git esperados. A seleção de
âncoras usou Git com metadados temporários, sem checkout ou download completo dos
projetos no PC. Essa inspeção inicial não iniciou EC2 ou executou mutantes.
As verificações locais dos primeiros ambientes são uma etapa posterior.

## Arquivos

| Arquivo | Uso |
|---|---|
| [inventory.csv](inventory.csv) | Retrato da inspeção inicial dos 44: SHA, linguagem, grupo e estado naquele momento. |
| [environment-status.csv](environment-status.csv) | Quadro conciliado dos 44: etapas, contrato de timeout, prontidão, coleta, aceite, arquivamento e referências de evidência. |
| [repositories.csv](repositories.csv) | Vínculo com nomes, URLs e contagens históricas da triagem. |
| [anchor-selection.json](anchor-selection.json) | Corte, branch, topo observado e SHA escolhido. |
| [preparation.json](preparation.json) | Detalhes dos manifests, módulos e versões declaradas. |
| [preparation-order.json](preparation-order.json) | Ordem inicial de preparação e candidatos maiores. |
| [batch.pending.json](batch.pending.json) | Modelo completo de 44 tarefas; não está pronto para disparo. |
| [first-batch.pending.json](first-batch.pending.json) | Primeiro grupo candidato, com seis tarefas. |
| [screening-observations.json](screening-observations.json) | Observações de idade das âncoras; nenhum projeto foi excluído. |
| [provenance.json](provenance.json) | Hash da triagem e regra de identificação dos projetos. |

Os caminhos config dos modelos apontam para os arquivos que precisam ser
preparados em projects/. Eles não representam 44 configurações executáveis já
criadas. As instâncias e a chave SSH dos modelos são placeholders.

## Grupos encontrados

| Preparação | Projetos |
|---|---:|
| Maven de módulo único | 12 |
| Maven multimódulo | 5 |
| Gradle | 6 |
| Bazel | 1 |
| Python sem indicação direta de compilação no build inspecionado | 14 |
| Python com indicação de compilação nativa, eventualmente opcional | 6 |

A inspeção inicial não realizou build, baseline ou qualificação. Seus estados
foram mantidos como registro dessa etapa. HTTPX tem receita do piloto na mesma
âncora. Os insumos dos primeiros seis ambientes já foram preparados, incluindo
a atualização de Commons CSV ao novo SHA. A prontidão depende das verificações
nativas; a existência da receita não basta. Os demais ambientes e a integração
Bazel continuam na preparação, sem reaprovação manual ou novos limiares de aceite.

## Primeiros ambientes

Preparar e verificar Commons CSV, Jinja, Commons Codec, Werkzeug, Commons Text e FastAPI.
Esse grupo reutiliza os padrões Maven e Python já exercitados. O modelo de lote
distribui três projetos Java para worker-1 e três Python para worker-2; isso é uma
proposta inicial, não uma previsão de balanceamento de tempo.

As seis receitas têm fontes compactadas com SHA-256, configuração na âncora e
dependências de construção definidas. Os arquivos grandes de fonte usam Git LFS.
A [validação local dos primeiros ambientes](../../../../data/experiments/mutation-validation/README.md#arquivo-historico) (`first-environments-2026-10-31/README.md`)
registra três projetos qualificados e três bloqueios na tentativa encerrada,
com todos os arquivos recuperados. Commons Codec e FastAPI têm
[correções e nova verificação](../../../../data/experiments/mutation-validation/README.md#arquivo-historico) (`preparation-compatibility-2026-10-31/README.md`).
Esses
resultados de preparação não são a coleta oficial da pesquisa. Para Commons
Text, foi autorizada a [exclusão de um único teste de estresse](../commons-text/README.md),
sem aumentar a memória das VMs. A receita aplica o patch antes do Maven na
baseline e no PIT; a prontidão exige baseline e qualificação completas.
O [registro dessa verificação](../../../../data/experiments/mutation-validation/README.md#arquivo-historico) (`commons-text-memory-test-2026-11-01/README.md`)
confirma a correção do erro de memória e identifica outro bloqueio: a baseline
isolada tem 18 erros em testes de DNS/HTTPS. O projeto ainda não está pronto
para coleta naquela tentativa; a qualificação não foi iniciada.
Na [adaptação offline seguinte](../../../../data/experiments/mutation-validation/README.md#arquivo-historico) (`commons-text-offline-2026-11-01/README.md`),
foram omitidos os dois testes externos e configurada a resolução do hostname
local para preservar os outros 16 testes. A baseline offline passou com 1.989
testes registrados, zero falhas/erros e seis omissões. A qualificação permanece
bloqueada porque o leitor de pacotes Java rejeita literais Unicode de controle
em `StringEscapeUtils.java`. O projeto ainda não está pronto para coleta.

Incluir Spring Framework e pandas na preparação dos ambientes maiores logo no
início. Medir build, baseline e qualificação nesses projetos antes de extrapolar
o custo da coleta completa. As contagens de testes da triagem são estáticas,
anteriores à seleção atual, e não estimam quantidade de mutantes ou duração.

Os [requisitos adicionais dos dois projetos maiores](../../../../data/experiments/mutation-validation/README.md#arquivo-historico) (`large-environment-preparation-2026-10-31/README.md`)
foram inspecionados e preservados: Gradle multimódulo/JDK 25 para Spring e
compilação nativa/Pixi/serviços de teste para pandas. Suas receitas executáveis,
baselines e qualificações continuam pendentes.

Closure Compiler usa Bazel. O adaptador Java atual suporta Maven/Gradle; sua
integração precisa de trabalho específico. Não foi criado um POM substituto,
reduzida a suíte ou excluído o projeto para contornar essa diferença.

Ansible declara Python >=3.13; Django e Matplotlib, >=3.12. Logo, a imagem Python
3.11 do piloto não atende a todos. A escolha dos ambientes desses três projetos
foi adiada pelo autor; eles continuam no conjunto de 44. As propriedades source/target dos POMs
também não determinam, sozinhas, o JDK exigido pelos plugins de construção.

## Observações metodológicas

O critério de atividade recente foi satisfeito na seleção dos repositórios e
não será aplicado novamente na escolha das âncoras. Chart/jfreechart, Jinja,
HTTPX e thefuck continuam na campanha, embora suas âncoras da branch padrão
sejam anteriores aos seis meses que antecedem o corte. As colunas de idade da
triagem referem-se à época em que ela foi feita. A escolha do último commit no
corte fixa a versão analisada; não modifica a composição do corpus aprovado.

O endereço junit-team/junit5 redireciona para junit-team/junit-framework, com o
mesmo ID GitHub 29102367. A identificação original foi preservada e o destino
canônico ficou registrado na inspeção.

A [evidência compactada e sua reprodução](../../../../data/experiments/mutation-validation/README.md#arquivo-historico) (`campaign-preparation-2026-10-31/README.md`)
permitem conferir os arquivos inspecionados. Esta preparação não altera os
resultados dos pilotos, a monografia ou as decisões científicas já arquivadas.
