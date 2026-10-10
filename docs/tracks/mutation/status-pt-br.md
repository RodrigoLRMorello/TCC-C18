# Estado atual da trilha de mutação

**Verificado em 8 de outubro de 2026.** Este registro consolida a frente
independente em `tools/mutation-analysis/`. O piloto integrado em
`tools/temporal-analysis/` permanece histórico. A
[proposta de protocolo](protocol-proposal-pt-br.md), o
[plano](implementation-plan-pt-br.md) e o
[fluxo otimizado](optimized-flow-pt-br.md) distinguem validação técnica,
coleta completa e aceitação científica.

## Implementação e qualificação

| Camada | Estado comprovado | Limite |
|---|---|---|
| M01–M15 | Configuração, persistência, escopos Git, Docker, baseline, integração PIT/Cosmic Ray, normalização, execução por condição, corpus e relatórios implementados. | Testes locais e provas em fixtures não qualificam candidatos reais nem validam a hipótese científica. |
| Java/PIT 1.24.0 | Integração Maven/Gradle com provas históricas em fixtures. | Falta a prova em candidato Java real e a validação nativa completa do fluxo otimizado. |
| Python/Cosmic Ray 8.7.0 | Qualificação técnica curta do Werkzeug concluída no contrato `mutation-flow-v2`, com os dez operadores disponíveis. | A amostra não é a coleta completa nem a aceitação científica. |
| M16 | Parcial; a prova técnica Python avançou. | Faltam candidato Java real, execuções completas, autorização individual de coleta oficial, estabilidade, relatórios e aceite do corpus. |
| Desenvolvimento completo e medição oficial | Não iniciados na saída atual. | Desenvolvimento é diagnóstico opcional; coleta oficial exige autorização externa e três repetições por conjunto distinto não vazio. |

## Werkzeug: execução atual preservada

Configuração: [project-with-package-lf-timeout-600.json](../../../qualification-harnesses/mutation-werkzeug-2026-10-03/project-with-package-lf-timeout-600.json).
SHA âncora: `594452f6a4fe4de38a544962fbf04bfc9d37fbc2`.
Saída: `qualification-artifacts/mutation-m16/werkzeug-2026-10-06-short-214807/output/werkzeug`.

| Etapa | Resultado preservado |
|---|---|
| `validate` | Código de saída 0. |
| `scopes` | Código 0; `full=54`, `3=47`, `6=47`, `9=48`, `12=48`. |
| `baseline` | Código 0; suíte original completa, **1.064 testes passaram em 44,10 s** no pytest. |
| Enumeração | **744 oportunidades em 54 arquivos**; os dez operadores têm oportunidades. |
| Amostra técnica | **Dez mutantes**, um por operador: **6 mortos, 3 sobreviventes e 1 timeout** de 600 segundos. |
| `qualify` | Código 0; decisão **`complete`**, `reason=null`; perfil científico continua **`qualified=false`**. |
| `run` / `report` | Ainda não executados nessa saída. |

O processo começou em **6 de outubro, às 21h48min29s**, e terminou às
**22h31min49s**, horário de São Paulo (UTC−03:00), com duração total de
**43 minutos e 20 segundos**. O tempo total inclui as etapas de preparação;
o tempo do pytest no baseline não representa a duração total do fluxo.

Pontos de entrada para conferência:

- [Resultado final do processo](../../../qualification-artifacts/mutation-m16/werkzeug-2026-10-06-short-214807/launch/result.json).
- [Configuração e baseline congelados](../../../qualification-artifacts/mutation-m16/werkzeug-2026-10-06-short-214807/output/werkzeug/project.lock.json).
- [Decisão técnica e amostra](../../../qualification-artifacts/mutation-m16/werkzeug-2026-10-06-short-214807/output/werkzeug/qualification/decision.json).
- [Auditoria da sessão com timeout](../../../qualification-artifacts/mutation-m16/werkzeug-2026-10-06-short-214807/output/werkzeug/qualification/native/sessions/session-0003/audit.json).

Os recibos, bancos SQLite, dumps e eventos da amostra foram conferidos em
conjunto. O timeout pertence ao mutante de comparação de igualdade em
`_internal.py`, função `_log`; foi registrado pelo observador estruturado.
O comando dos mutantes inclui `pytest -x`; o baseline mantém o comando original.
O erro de encaminhamento de `on_task_complete` no adaptador foi corrigido antes
dessa execução.

## Próxima validação e limites

As janelas de 3 e 6 meses selecionam os mesmos 47 caminhos; as de 9 e 12,
os mesmos 48. São três condições distintas, incluindo `full`. O desenvolvimento
executa uma repetição por condição; a coleta oficial executa três. Referências
entre janelas serão criadas quando `run` começar, sem gerar medições independentes
para condições compartilhadas.

Mantêm-se `workers=1`, timeout de baseline de 1.800 segundos, limite por mutante
de 600 segundos e limite por comando nativo de 172.800 segundos. Não há prazo
global garantido. O computador deve permanecer acordado e o Docker disponível.
Nenhuma coleta oficial ou aprovação científica foi criada.

## Limpeza autorizada em 8 de outubro de 2026

As três tentativas anteriores do Werkzeug foram removidas, sem arquivamento,
por solicitação do responsável. Eram a preparação inicial de 3 de outubro,
a qualificação bloqueada de 4 de outubro e a primeira amostra curta que falhou
no adaptador. Seus logs e recibos já não estão disponíveis; não são utilizados
como prova da execução atual.

A saída concluída, a triagem de candidatos e o harness foram preservados.
`/qualification-artifacts/` é ignorado pelo Git; ignorar não remove as evidências
locais. Configurações e artefatos da execução atual não foram reescritos.
A configuração conserva o caminho reservado para uma futura autorização,
que ainda não existe; essa referência não é uma prova histórica removida.
