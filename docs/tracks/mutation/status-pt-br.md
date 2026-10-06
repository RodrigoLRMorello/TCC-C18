# Estado atual da trilha de mutação

**Verificado em 6 de outubro de 2026.** Este registro consolida o estado da
frente independente em `tools/mutation-analysis/`. O piloto integrado em
`tools/temporal-analysis/` permanece histórico. A
[proposta de protocolo](protocol-proposal-pt-br.md) define a metodologia; o
[plano](implementation-plan-pt-br.md) define os critérios de aceite; o
[guia operacional](../../../tools/mutation-analysis/README.md) conserva os
comandos e as provas históricas de implementação.

## Implementação e qualificação

| Camada | Estado comprovado | Limite |
|---|---|---|
| M01–M15 | Configuração, persistência, escopos Git, Docker, baseline, integração PIT/Cosmic Ray, normalização, execução por condição, corpus e relatórios implementados, com provas registradas no guia. | Testes locais e provas nativas em fixtures não qualificam um candidato real ou validam a hipótese científica. |
| Java/PIT 1.24.0 | Integração Maven/Gradle com evidência nativa em fixtures. | Falta prova M16 em candidato Java real; não há perfil científico qualificado. |
| Python/Cosmic Ray 8.7.0 | Dez operadores selecionados, restrição antes de `init` e observador estruturado de timeout implementados. Werkzeug tem baseline e escopos reais completos. | A tentativa nativa mais recente terminou bloqueada, sem qualificação completa. |
| M16 | Parcial e bloqueada. | Faltam prova real completa nas duas linguagens, aceite individual do corpus, aprovação de pesquisa, execuções de desenvolvimento nos cinco escopos e relatórios. |
| Medição oficial | Não iniciada nesta prova M16. | Exige tarefa posterior explícita e três repetições independentes e estáveis por condição não vazia. |

## Werkzeug: tentativa mais recente

Configuração: [project-with-package-lf-timeout-600.json](../../../qualification-harnesses/mutation-werkzeug-2026-10-03/project-with-package-lf-timeout-600.json).
SHA âncora: `594452f6a4fe4de38a544962fbf04bfc9d37fbc2`.
Saída: `qualification-artifacts/mutation-m16/werkzeug-2026-10-04/output-timeout-600/werkzeug`.

| Etapa | Resultado preservado |
|---|---|
| `validate` | Exit 0. |
| `baseline` | Exit 0; suíte original completa, **1.064 testes passaram em 46,00 s** no pytest. Esse tempo não inclui toda a preparação. |
| `scopes` | Exit 0; `full=54`, `3=47`, `6=47`, `9=48`, `12=48`, no mesmo SHA e com histórico first-parent. |
| `qualify` | Exit 1; decisão **`blocked`**, perfil **`qualified=false`**. |
| `run` / `report` de desenvolvimento | Não executados nesta tentativa; não existem resultados dos cinco escopos. |

O processo em segundo plano começou em **4 de outubro, às 20h55**, e terminou
com falha em **5 de outubro, às 17h40**, horário de São Paulo (UTC−03:00).
O [resultado do launcher](../../../qualification-artifacts/mutation-m16/werkzeug-2026-10-04/launch-timeout-600-4284/result.json)
e a [decisão nativa](../../../qualification-artifacts/mutation-m16/werkzeug-2026-10-04/output-timeout-600/werkzeug/qualification/decision.json)
registram esse encerramento; a tentativa não está em andamento.

Foram auditadas **38 de 54 sessões**: **468 mutantes**, dos quais **295 mortos,
167 sobreviventes e 6 timeouts**. São resultados parciais, sem escore final ou
aceite científico. A sessão 39, `src/werkzeug/sansio/http.py`, falhou durante
`exec`; as outras 15 sessões não foram concluídas nessa tentativa.

O [recibo da falha](../../../qualification-artifacts/mutation-m16/werkzeug-2026-10-04/output-timeout-600/werkzeug/qualification/native/sessions/session-0039/exec/receipt.json)
registra código 125 e `timed_out=false`. O
[stderr](../../../qualification-artifacts/mutation-m16/werkzeug-2026-10-04/output-timeout-600/werkzeug/qualification/native/sessions/session-0039/exec/stderr.log)
contém `error waiting for container: unexpected EOF`. Isso comprova falha no
acompanhamento Docker, sem identificar sua causa raiz. Não classificar como
timeout de mutante, falha dos testes ou falta de memória. A inspeção preservada
ainda mostrava o contêiner ativo naquele instante; ela não comprova conclusão
posterior da sessão.

## Limites, desempenho e novas tentativas

O timeout por mutante foi recalibrado de **1.800 para 600 segundos** somente
na nova configuração. Baseline continua com 1.800 segundos e cada comando
nativo com 172.800 segundos; não existe prazo global garantido para a execução.
Cada mutante executa a suíte original completa, sequencialmente por arquivo.

`accept.py` concluiu 45 mutantes, com 37 mortos, 8 sobreviventes e zero timeouts.
A sessão durou cerca de 9h16 de relógio, enquanto os tempos do pytest somam
cerca de 44 minutos. A consulta aos eventos do Windows identificou suspensão
entre 22h16 de 4 de outubro e 06h43 de 5 de outubro. O tempo de relógio inclui
essa pausa e não representa nove horas de processamento contínuo. Essa
observação operacional não altera os recibos ou cria medição oficial.

A [avaliação de objetos Git em lote](../../../qualification-artifacts/mutation-m16/werkzeug-2026-10-04/README.md)
mediu medianas locais de 11,392083 s para a verificação existente e 0,480991 s
para o protótipo, ganho de 23,68 vezes nessa operação. A projeção de cerca de
49 minutos para 270 verificações não é ganho ponta a ponta comprovado.
O protótipo **não foi integrado ao executor**. O lote de objetos de commits
no auditor de histórico é uma otimização distinta, já implementada.

Uma nova tentativa exige saída nova e baseline compatível; sessões parciais
não são retomadas ou sobrescritas pelo contrato atual. A documentação não
autoriza correção de infraestrutura, execução adicional, aprovação de pesquisa
ou coleta oficial. O launcher local não faz chamadas de modelo nem registra
automação; encerrar a solicitação do agente permite que o processo prossiga
sem monitoramento automático. O computador deve permanecer acordado e o
Docker disponível; apagar somente a tela não equivale a suspender o sistema.
