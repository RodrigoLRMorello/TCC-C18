# T09: Primeiro Fluxo Completo com Cobertura Java — Guia de Revisão

> **Task:** T09 do [plano de implementação](../../../docs/methodology/temporal-analysis-implementation-plan-pt-br.md)
> (Seções 4.3, 4.4, 6.1 e 6.2), com as Seções 4.3 e 7.2 da
> [proposta do piloto](../../../docs/methodology/temporal-analysis-pilot-pt-br.md).
>
> **Situação:** implementada em 21/09/2026.
>
> **Registro metodológico:** Seção 11 de
> [Metodologia e Progresso da Implementação do Piloto](../../../docs/methodology/temporal-analysis-implementation-progress-pt-br.md).

---

## 1. O que a task pede

Até a T08 cada peça funcionava sozinha: a mineração do histórico (T06), o
executor de contêineres (T05), o adaptador do JaCoCo (T07) e o relatório offline
(T08). A T09 é a primeira vez que elas trabalham **juntas, do início ao fim, com
a ferramenta real**: minerar as cinco janelas, materializar cinco filtros,
executar cinco contêineres, normalizar cada execução e produzir um resumo.

O propósito, nas palavras do plano, é "detectar problemas de integração antes de
completar os outros adaptadores". É barato descobrir agora que a costura entre
coordenador e adaptador não fecha; é caro descobrir isso depois de escrever mais
três adaptadores em cima da mesma costura.

| Critério de aceite do plano | Como foi atendido |
|---|---|
| Cinco filtros | `consolidate_coverage` escreve `filters/<condição>.txt` para as cinco janelas, e o teste confere que 3 ⊂ 6 ⊂ 9 ⊂ 12 ⊂ `full` |
| Cinco execuções reais de cobertura | Sete contêineres no total: baseline, sonda restrita e as cinco janelas, cada um com JaCoCo 0.8.15 de verdade |
| Registros rastreáveis | Cada tentativa tem `attempt.json`, recibo, logs, artefatos nativos e um `result.json` selado; `pilot-runs.csv` aponta para eles |
| Resultado derivado de `full` coincide com cada restrição | `derive_from_full` mais `cross_check`: zero diferenças nas quatro janelas restritas |
| Resumo parcial mostra a cobertura disponível | Seção 4 do resumo traz as cinco janelas com arquivos, linhas elegíveis e cobertas |
| Demais combinações não executadas, com `no-go` | As outras cinco trilhas ficam `blocked` e 25 condições ficam `not-executed`; a decisão é `no-go` |
| Retomada não chama novamente JaCoCo | O segundo fluxo cria **zero** contêineres e reconstrói as linhas a partir dos artefatos preservados |

A verificação do plano também impõe dois limites que valem repetir: o fluxo é
local e a fixture **não entra na fila real de candidatos**; e a prova usa os
serviços que a CLI vai usar, **sem comando experimental alternativo**. Por isso a
T09 não criou um script de demonstração: ela criou o módulo de serviços
`pilot_flow.py`, que as tasks T21 a T24 vão chamar, e o exercitou por testes.

---

## 2. Arquivos

| Arquivo | Papel |
|---|---|
| `temporal_analysis/pilot_flow.py` | Os serviços: qualificar, consolidar, executar, normalizar e retomar |
| `temporal_analysis/coverage_results.py` | Ganhou o vocabulário da trilha (unidade, evidência, contrato do adaptador) e o `derive-from-full` |
| `temporal_analysis/jacoco_adapter.py` | Ganhou a instância do contrato: `ADAPTER` |
| `temporal_analysis/artifacts.py` | Ganhou `preflight_unit`, a pasta de evidência de uma unidade |
| `tests/flow_fixtures.py` | A unidade Java, seu ambiente e o manifesto bloqueado da fixture |
| `tests/test_pilot_flow.py` | 23 testes do fluxo contra um contêiner simulado |
| `tests/test_java_flow_integration.py` | 7 testes do fluxo real, em contêineres, na fixture Java |

---

## 3. O contrato do adaptador: cinco operações, sem hierarquia de classes

O plano (Seção 6.1) define cinco operações por adaptador — `qualify`, `map`,
`execute`, `normalize` e `derive-from-full` — e diz explicitamente para não impor
hierarquia de classes. A tradução escolhida foi um `dataclass` de funções:

```python
@dataclass(frozen=True)
class CoverageAdapter:
    tool: str
    native_report: str
    read_evidence: Callable[[Path, Sequence[str]], NativeEvidence]
    qualify: Callable[..., Baseline]
    probe_target: Callable[[TemporalScopes, Mapping[str, Any]], str]
    map_window: Callable[[Any, Collection[str]], Any]
    check_filter: Callable[[bytes, Any], None]
    mapping_rows: Callable[[ConditionContext, Any, str], list[dict[str, Any]]]
    normalize: Callable[[NativeEvidence, Any, Mapping[str, Any], CoverageUnit], list[FileCoverage]]
```

O JaCoCo constrói uma instância (`jacoco_adapter.ADAPTER`) e o coordenador nunca
importa um módulo de ferramenta. A T10, que integra o `coverage.py`, só precisa
construir a segunda instância: se `pilot_flow.py` tiver que mudar para isso, a
costura estava errada — e era exatamente isso que a T09 existia para descobrir.

`execute` não é um campo do contrato porque ela não depende da ferramenta: quem
executa é sempre o executor de contêineres da T05, com o comando que a condição
declara.

Duas funções mudaram de casa nesse movimento: `suite_summary` e
`check_suite_passed` saíram do adaptador do JaCoCo para `coverage_results.py`.
JUnit XML é formato do executor de testes, não do JaCoCo, e o `pytest` da T10
escreve o mesmo formato.

---

## 4. Qualificação: a baseline e a sonda restrita

`qualify_coverage` roda duas tentativas reais, cada uma com seu `attempt.json` e
seu `result.json`, nas pastas de prova da Seção 4.1 do plano:

| Etapa | Pasta | Comando | O que produz |
|---|---|---|---|
| `coverage` | `raw/preflight/java/1/general/coverage/attempt-1/` | `baseline_command` | Relatório da unidade inteira → `inventories/java-general/coverage.json` |
| `scope-mapping` | `raw/preflight/java/1/general/scope-mapping/attempt-1/` | `restricted_probe_command` | Prova de que o filtro restringe a instrumentação |

O inventário da baseline é o denominador de tudo o que vem depois: nenhuma janela
inventa linhas elegíveis, todas reconciliam contra ele.

A sonda usa o menor arquivo coberto da janela de 3 meses (`probe_target`) e tem
uma verificação que vale explicar, porque ela nasceu da análise de mutantes:

```python
def check_probe(target, results, inventory) -> None:
    """The restricted probe must measure the file exactly as the baseline measured it."""
```

A primeira versão conferia apenas que a sonda reportou aquele arquivo — e um
mutante sobreviveu, porque essa conferência era **redundante**: o normalizador já
reconcilia exatamente os caminhos do mapeamento. A verificação foi substituída
por uma que não é redundante e é a que interessa: restringir a instrumentação não
pode mudar o que a suíte executa, então a sonda tem de medir **os mesmos
contadores** que a baseline mediu para aquele arquivo. É o mesmo raciocínio da
verificação cruzada, aplicado já na qualificação.

---

## 5. Consolidação: cinco filtros, um mapeamento, cinco condições

`consolidate_coverage` é o serviço que transforma escopos em condições:

1. preserva os escopos da unidade (`temporal-scopes.csv` e
   `history-evidence.json`) na pasta da unidade;
2. para cada janela, mapeia arquivos para classes e escreve
   `filters/<condição>.txt`;
3. escreve o mapeamento da unidade como evidência preservada;
4. devolve as cinco condições e a entrada de `prepared_units`.

O filtro e o mapeamento são **fontes**, não projeções: a raiz de artefatos recusa
sobrescrevê-los com conteúdo diferente. Uma consolidação repetida escreve os
mesmos bytes e passa; uma que produzisse outro filtro para a mesma condição seria
recusada na hora da escrita. Há teste que compara a raiz inteira, byte a byte,
antes e depois de consolidar de novo.

A consolidação devolve apenas a parte de cobertura de `prepared_units`
(`coverage_inventory_path`); os campos de mutação e de SFL pertencem às tasks das
outras trilhas. Quem monta o manifesto de 30 condições é a T22.

---

## 6. Execução e retomada: uma ação por pasta

Todo o comportamento de retomada da Seção 4.4 do plano está em uma função
(`_attempt`), usada tanto pelas provas de qualificação quanto pelas condições
oficiais. Ela pergunta à T04 qual é a **única** ação permitida para aquela pasta:

| Evidência na pasta | Ação | Chama a ferramenta? |
|---|---|---|
| Nada | `start` | Sim: grava `attempt.json`, executa, preserva |
| `result.json` legível | `reuse-result` | Não: renormaliza dos artefatos preservados |
| Recibo e saídas, sem resultado | `normalize-outputs` | Não: normaliza e sela o resultado |
| Sem recibo e sem contêiner ativo | `seal-failed-technical` | Não: sela `failed-technical` |
| Contêiner ainda ativo | — | Não: `FlowError`, decisão humana |
| `result.json` ilegível | — | Não: `FlowError`, decisão humana |

Note o que acontece na retomada de um resultado `completed`: o fluxo **renormaliza
os artefatos nativos** em vez de reaproveitar linhas de CSV. É o que o plano pede
("reutiliza uma saída completa", "os CSVs são projeções reconstruíveis") e é o
que torna a prova da retomada forte: as linhas de `coverage-results.csv` da
segunda passada são idênticas às da primeira, sem nenhum contêiner criado.

---

## 7. Qual falha é de quem

O `result.json` tem quatro status, e a T09 precisou decidir qual usar em cada
caso concreto:

| O que aconteceu | Status | `reason_code` |
|---|---|---|
| Normalizou | `completed` | — |
| Sem recibo (interrupção, contêiner sumiu) | `failed-technical` | `no-receipt` |
| Código de saída fora do declarado | `failed-tool` | `unexpected-exit-code` |
| Suíte com falha ou erro | `failed-tool` | `suite-failed` |
| Saída declarada ausente | `invalid` | `missing-output` |
| Recibo ilegível | `invalid` | `unreadable-receipt` |
| Erro de normalização | `invalid` | o código do erro (`filter-mismatch`, `filter-not-applied`, `denominator-mismatch`, …) |

A distinção importa porque só `failed-technical` autoriza a tentativa 2
(proposta, Seção 7.3). Uma suíte que falha é a ferramenta dizendo que não há
resultado válido a produzir — repetir não muda isso; um contêiner que morreu por
infraestrutura pode ser repetido uma vez.

---

## 8. Verificação cruzada: derivar de `full`

A proposta (Seção 7.2) exige que, para cada par (`full`, janela restrita), a
janela derivada de `full` coincida com a execução restrita real em três coisas:
conjunto de arquivos, contadores por arquivo e percentuais recalculados.

```python
derived = derive_from_full(full_results, window_paths)
differences = cross_check(derived, observed)   # [] quando coincidem
```

`derive_from_full` nunca cria tentativa: é uma visão em memória, como o plano
determina. E `cross_check` compara os campos da Seção 7.2 mais os contadores de
ramos — **menos `report_status`**. Essa exclusão é deliberada: uma ferramenta que
omite do relatório um arquivo nunca executado informa os mesmos contadores sob
outro status (`validated-zero` em vez de `reported`), e reprovar por isso seria
inventar uma regra que a proposta não pede. O `coverage.py` da T10 é exatamente
esse caso. Há teste para as duas direções e um mutante que tenta incluir
`report_status` na comparação — e é morto.

Na fixture, o resultado é literal: **zero diferenças** nas quatro janelas.
Instrumentar dez classes ou três não muda o que a suíte executa.

---

## 9. O que o fluxo produziu na fixture

Sete contêineres, todos com saída 0, entre 5,7 s e 6,6 s cada:

| Condição | Janela | Arquivos | Linhas cobertas / elegíveis |
|---|---|---|---|
| `java-general-coverage-jacoco-full` | `full` | 10 | 19/24 |
| `java-general-coverage-jacoco-3m` | 3 | 3 | 5/7 |
| `java-general-coverage-jacoco-6m` | 6 | 4 | 15/17 |
| `java-general-coverage-jacoco-9m` | 9 | 5 | 16/18 |
| `java-general-coverage-jacoco-12m` | 12 | 6 | 18/20 |

Esses são os primeiros números do piloto, e servem para ilustrar o que a hipótese
da pesquisa procura: a janela de 3 meses tem 3 dos 10 arquivos e 7 das 24 linhas
elegíveis — menos de um terço do trabalho de instrumentação e de leitura. Eles
**não** sustentam nenhuma conclusão: a fixture é artificial, feita para exercitar
os casos difíceis (classe aninhada, linha parcial, arquivo sem classe), e o
piloto real usa repositórios de verdade.

O resumo gerado diz, na primeira seção, `no-go`, com prontidão técnica "não" e
confirmação humana "pendente", e mostra as seis combinações:

| Linguagem | Trilha | Condições válidas | Status |
|---|---|---|---|
| java | cobertura | 5/5 | `validated` |
| java | mutação | 0/5 | `blocked` |
| java | SFL | 0/5 | `blocked` |
| python | cobertura | 0/5 | `blocked` |
| python | mutação | 0/5 | `blocked` |
| python | SFL | 0/5 | `blocked` |

É exatamente o resumo parcial que a T09 pede: mostra a cobertura que existe, diz
que as outras 25 condições não foram executadas e recusa declarar o piloto
validado.

---

## 10. Uma regra da T08 teve de ser corrigida

A primeira execução do fluxo completo reprovou o manifesto por um motivo
inesperado: as cinco condições de **mutação** da unidade Java ficaram
`mapping-completeness = invalid`. Elas têm escopos (a mineração é por unidade,
não por trilha), mas nenhuma linha de mapeamento, porque o adaptador do PIT
ainda não existe.

Isso contradizia o princípio da própria T08 — falta de entrada bloqueia a regra,
ausência não é zero. A regra passou a distinguir os dois casos:

- condição **sem nenhuma** linha de mapeamento: `blocked`, "the condition has no
  mapping row" (é o que a regra `filter-use` já fazia);
- condição com algumas linhas e arquivos faltando: `invalid`, como antes.

Uma condição jamais mapeada continua impedindo o `go`, porque ela nunca tem
resultado válido e sua trilha não fica `validated`. Este é o tipo de defeito que
só aparece quando as peças rodam juntas — e é o motivo de a T09 existir antes das
tasks T10 a T20.

---

## 11. Testes

| Arquivo | Testes | O que cobre |
|---|---|---|
| `tests/test_pilot_flow.py` | 23 | O fluxo inteiro contra um contêiner simulado: qualificação, consolidação, execução, quatro caminhos de retomada, falhas de suíte, filtro adulterado, verificação cruzada e relatório parcial |
| `tests/test_java_flow_integration.py` | 7 | O fluxo real em contêineres: qualificação, cinco filtros, cinco execuções, restrição comprovada, verificação cruzada, resumo parcial e retomada |

O simulador de contêiner merece explicação, porque é a única peça de teste que
finge ser uma ferramenta. Ele deriva cada execução do **relatório real que a
fixture preservou na T07**, removendo as classes que não estão no filtro que
recebeu. Isso deixa o fluxo inteiro testável sem Docker — inclusive os caminhos
de falha, que o contêiner real não produz espontaneamente — mas não prova nada
sobre o JaCoCo: a prova da ferramenta é o teste de integração, que roda os
contêineres de verdade e é pulado quando não há runtime ou Git.

A fixture Java **não é registrada em fila real** em nenhum dos dois testes: o
manifesto bloqueado é montado em uma pasta temporária, com as outras 25 condições
mantidas como as da fixture de manifesto da T02.

---

## 12. Decisões tomadas

| Decisão | Alternativa | Por quê |
|---|---|---|
| Serviços em `pilot_flow.py`, chamados pelos testes | Script de demonstração da T09 | O plano proíbe comando experimental alternativo; a CLI vai chamar estes mesmos serviços |
| Contrato do adaptador como `dataclass` de funções | Classe base abstrata | O plano pede explicitamente "sem impor hierarquia de classes" |
| `check_probe` compara contadores com a baseline | Conferir só o arquivo reportado | A conferência do arquivo era redundante (um mutante sobreviveu); a comparação de contadores é a prova real da restrição |
| `report_status` fora da verificação cruzada | Comparar o registro inteiro | A proposta lista arquivos, contadores e percentuais; o status difere legitimamente em ferramentas que omitem arquivos não executados |
| Renormalizar na retomada | Reler o CSV já escrito | Os CSVs são projeções; as fontes são os artefatos nativos preservados |
| Inventário em `inventories/<unidade>/coverage.json` | Dentro da pasta da tentativa | É o caminho que a condição referencia e que `prepared_units` declara |
| Suíte que falha é `failed-tool` | `invalid` | `invalid` é para evidência que quebra regra; a suíte falhando é a ferramenta sem resultado válido a entregar |

---

## 13. Como verificar

### 13.1. Testes automáticos

```bash
cd tools/temporal-analysis && python -m unittest tests.test_pilot_flow -v
```

```bash
cd tools/temporal-analysis && python -m unittest tests.test_java_flow_integration -v
```

O segundo precisa de Docker e Git e leva cerca de um minuto: ele constrói a
imagem (em cache depois da primeira vez) e roda sete contêineres.

### 13.2. Verificação por mutação

A capacidade de detectar defeitos foi medida com 26 alterações deliberadas no
código dos serviços, do vocabulário da trilha e da regra corrigida da T08 — todas
detectadas, sendo que duas só depois de trocar a verificação redundante da sonda
por `check_probe` e de o teste do relatório passar a conferir os números de
cobertura do resumo.

Entre as alterações testadas: aceitar código de saída inesperado, aceitar saída
declarada ausente, não conferir o filtro registrado, não conferir a suíte,
executar a ferramenta de novo em uma retomada, ignorar um contêiner ainda ativo,
usar o filtro da janela `full` em todas as janelas, não listar os artefatos
nativos no resultado, comparar `report_status` na verificação cruzada e voltar a
reprovar uma condição jamais mapeada.

Mutante em arquivo do próprio pacote exige `PYTHONDONTWRITEBYTECODE=1` e um
`PYTHONPYCACHEPREFIX` limpo; sem isso, um mutante do mesmo tamanho deixa bytecode
válido para a fonte restaurada e o resultado da execução seguinte é mentira.

---

## 14. Limitações e próximos passos

- O fluxo cobre uma trilha e uma unidade. As tasks T21 a T23 generalizam para as
  quatro unidades e as 30 condições, com filas, decisões e o manifesto montado
  pelo comando `prepare`.
- A verificação cruzada roda no fluxo, mas ainda não é uma linha de
  `validation-results.csv`: as regras `cross-check-*` da T08 continuam `blocked`
  até a T24 aplicá-las.
- A tentativa 2 não é acionada automaticamente, e não deve ser: a proposta manda
  o operador pedir a repetição explicitamente. `run_unit_coverage` sempre usa a
  tentativa 1; a T23 é quem vai receber o pedido do operador.
- A CLI ainda não chama nada disso (task T21 em diante).
- A T10 integra o `coverage.py` construindo a segunda instância do contrato de
  adaptador, e é o teste real de que a costura da T09 está no lugar certo.

---

## 15. Perguntas para a revisão

1. A `check_probe` compara os contadores da sonda com os da baseline. Existe
   alguma ferramenta de cobertura em que restringir a instrumentação **deveria**
   mudar os contadores do arquivo restante? Se existir, essa verificação precisa
   virar opcional por adaptador.
2. Deixar `report_status` fora da verificação cruzada é o comportamento desejado,
   ou o piloto prefere reprovar também a divergência de status e tratar o caso do
   `coverage.py` explicitamente?
3. O contrato do adaptador tem nove campos. A T10 vai dizer se ele está no
   tamanho certo; se sobrar campo, vale enxugar antes das trilhas de mutação.
