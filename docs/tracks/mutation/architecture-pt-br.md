# Arquitetura da ferramenta de mutação

Escopo: `tools/mutation-analysis/`, frente independente Java/PIT e Python/Cosmic
Ray. O piloto em `tools/temporal-analysis/` permanece histórico e separado.

## Fluxo e responsabilidades

`cli.py` traduz argumentos e resultados em códigos de saída. O fluxo operacional
continua `validate → scopes → baseline → qualify → run → report → corpus`.
Execução de desenvolvimento completa é opcional antes da coleta oficial
autorizada. Qualificação técnica não equivale a aceite científico.

| Pacote | Responsabilidade e fronteira |
|---|---|
| `configuration/` | Validar configuração e perfis literais. |
| `evidence/` | Publicação imutável, contenção de caminhos e leitura de recibos. |
| `history/` | Modelos, acesso Git e seleção temporal por primeiro pai. |
| `adapters/pit/` | Filtros Maven/Gradle, mapeamento Java, execução, XML e auditoria PIT. |
| `adapters/cosmic_ray/` | Configuração, capacidades, mapeamento Python, execução, dumps, SQLite e observador. |
| `execution/` | Pré-requisitos, baseline, amostragem, qualificação, condições e ciclo OCI. |
| `infrastructure/` | Lançador EC2, ambiente/IMDSv2 e transporte de pacotes via AWS CLI. |
| `infrastructure/batch/` | Snapshot de entradas, dois disparos independentes, worker sequencial, status S3, importação serial e limpeza confirmada. Não decide aceite científico. |
| `results/` | Registros, normalização, estatísticas e consenso derivado. |
| `reporting/` | Leitura estrita, condições, comparação, resumo, renderização e publicação. |
| `acceptance/` | Política fixa, decisões automáticas, leitura de aprovações históricas, auditoria individual e corpus. |
| `resources.py` | Perfis/observador instaláveis, raiz explícita e inventário do controlador. |
| `reproducibility/` | Pacote local, inventários, arquivos compactados, restauração auditada e catálogo. |

Dependências de baixo nível não importam a CLI. O coordenador de execução usa
evidências, história, infraestrutura de execução e adaptadores. Relatórios e
aceitação leem as evidências produzidas, mantendo seus critérios próprios de
rejeição. A verificação automatizada percorre também imports dentro de funções
e bloqueia ciclos; a extração não esconde dependências em imports locais.

O cliente Git conserva o estado necessário ao checkout e aos comandos. O
executor OCI conserva o ciclo de criação, cópia, execução, inspeção e limpeza.
Modelos e helpers de workspace ficam separados, sem quebrar esses ciclos em
objetos sem responsabilidade própria. Cálculos de escopo, normalização,
estatísticas e consenso permanecem distinguíveis das operações de I/O.

O [coordenador de duas VMs](two-vm-coordination-pt-br.md) chama o lançador e o
transporte existentes. Projeções de progresso ficam fora da captura científica;
receitas do host são recursos instaláveis e integram o hash do controlador.

## Mapa antigo → novo

| Import anterior | Implementação atual |
|---|---|
| `config`, `profiles` | `configuration.config`, `configuration.profiles` |
| `artifacts` | `evidence.artifacts` |
| `history_scopes` | `history.models`, `history.git`, `history.scopes` |
| `java_mapping`, `pit` | `adapters.pit.*` |
| `python_mapping`, `cosmic_ray`, `cosmic_timeout` | `adapters.cosmic_ray.*` e coordenação em `execution.qualification_entrypoints` |
| `baseline`, `qualification`, `runner` | `execution.*` |
| `oci_executor` | `execution.oci_executor`, `execution.models`, `execution.workspace` |
| `aws_vm` | `infrastructure.launcher`, `infrastructure.environment` |
| `results.py` | pacote `results/`, com exportações em `__init__.py` |
| `report` | `reporting.*` |
| `research_approval`, `corpus` | `acceptance.*` |

Módulos antigos permanecem como fachadas de compatibilidade, inclusive acessos
privados identificados nos harnesses preservados. Código novo usa a fronteira
canônica. `mutation-analysis`, `python -m mutation_analysis` e
`python -m mutation_analysis.aws_vm` mantêm suas entradas.

Leitores com rejeições diferentes não foram fundidos em um leitor permissivo.
Modelos de execução e recibos compartilhados evitam dependências entre
coordenadores. O inventário do controlador inclui recursivamente os subpacotes;
seu hash novo identifica código novo, sem substituir hashes históricos.

## Recursos e testes

Setuptools descobre recursivamente `mutation_analysis*`. Os perfis JSON e o
observador executável integram a instalação normal. O observador foi transferido
sem alterar bytes; seu SHA-256 continua
`9684cfa16e6fb20e466d45f2fac866d256d4b7e54b0256360f8e32a4718a98d9`.
Uma regra `.gitattributes` preserva esses bytes também no checkout Windows.

`tests/unit/`, `tests/integration/` e `tests/regression/` têm descoberta própria.
`tests/support/` contém construtores sem métodos de teste. Testes não importam
outros módulos de teste. Fixtures nativas permanecem em `tests/fixtures/`.
O probe diferencial usa as fachadas para comparar a versão congelada com a nova
em processos isolados, sem alterar caminhos e formatos de evidências.

Comandos no [README](../../../tools/mutation-analysis/README.md).
Formato e decisões de arquivamento no [guia de reprodução](reproducibility-pt-br.md).
O [transporte S3](s3-transport-pt-br.md) separa `aws_s3.py` (processos e streaming)
de `package_transport.py` (recibo, envio e importação). Reutiliza os contratos
de reprodução e não é importado por cálculos científicos. Git LFS preserva os
arquivos grandes da coleção; recibos posteriores ficam fora do pacote selado.
O [guia de decisões automáticas](automatic-decisions-pt-br.md) descreve a política
fixa, sem atribuição de responsável. `reporting/document.py` mantém a construção
somente de leitura, permitindo que o publicador finalize a auditoria nativa sem
criar dependência circular entre relatórios e aceitação.
Resultados no [registro da execução](refactoring-progress-pt-br.md).
Execuções externas pendentes no [registro nativo](refactoring-native-validation-pt-br.md).
O [arquivo histórico](historical-implementation-pt-br.md) conserva o README
anterior com decisões, resultados e limites datados.
