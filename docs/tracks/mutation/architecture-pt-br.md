# Arquitetura da ferramenta de mutação

Escopo: `tools/mutation-analysis/`, frente independente Java/PIT e Python/Cosmic
Ray.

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
| `results/` | Registros, normalização, contagens e escore. |
| `reporting/` | Leitura estrita, condições, comparação, resumo, renderização e publicação. |
| `acceptance/` | Decisões automáticas, auditoria individual e corpus. |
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
contagens permanecem distinguíveis das operações de I/O.

O [coordenador de duas VMs](two-vm-coordination-pt-br.md) chama o lançador e o
transporte existentes. Projeções de progresso ficam fora da captura científica;
receitas do host são recursos instaláveis e integram o hash do controlador.

## Recursos e verificação

Os perfis e scripts do observador são recursos instaláveis. O hash do controlador
inclui os arquivos de implementação e os recursos efetivamente usados. Testes
unitários, de integração e de regressão ficam em `tests/`; construtores de
fixtures ficam em `tests/support/`. A matriz nativa verifica as duas ferramentas,
os runners e os pacotes/restauração sem substituir a coleta científica.
