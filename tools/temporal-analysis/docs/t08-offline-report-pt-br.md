# T08: Diagnóstico e Resumo Parcial Offline — Guia de Revisão

> **Task:** T08 do [plano de implementação](../../../docs/methodology/temporal-analysis-implementation-plan-pt-br.md)
> (Seções 7.9 e 8), com a Seção 7 da
> [proposta do piloto](../../../docs/methodology/temporal-analysis-pilot-pt-br.md).
>
> **Situação:** implementada em 21/09/2026.
>
> **Registro metodológico:** Seção 11 de
> [Metodologia e Progresso da Implementação do Piloto](../../../docs/methodology/temporal-analysis-implementation-progress-pt-br.md).

---

## 1. O que a task pede

Um piloto interrompido continua precisando de uma saída legível. Se o
`preflight` parar no terceiro candidato, ou se a décima condição falhar, alguém
tem que abrir um arquivo e entender **o que existe, o que falta e por quê** —
sem rodar ferramenta nenhuma, sem rede e sem Docker.

O risco que a T08 combate é o mais comum em relatórios: confundir **ausência com
zero**. Um piloto sem resultados não tem cobertura de 0%; ele não tem cobertura
medida. A regra é simples e dura: o que não pode ser verificado fica `blocked`,
e qualquer coisa que não seja evidência completa mais confirmação humana é
`no-go`.

| Critério de aceite do plano | Como foi atendido |
|---|---|
| Funciona só com preliminar ou qualificação interrompida | O relatório escolhe o manifesto mais avançado que existir; sem nenhum, ainda emite diagnóstico |
| Distingue ausente de zero | Conjunto de dados ausente vira `blocked` com motivo, nunca linha com zero; condição sem execução é `blocked`/`not-executed` |
| Não usa rede nem Docker | Os dois módulos não importam `subprocess`, `socket`, `urllib`, o executor nem o leitor de Git — há teste que verifica isso |
| Informa `no-go` e o motivo | O motivo é o identificador da primeira regra quebrada, por exemplo `condition-completeness-invalid` |
| As seis combinações aparecem mesmo sem unidades | A matriz é construída a partir da lista fixa de trilhas, não do que foi executado |
| Não aplica cross-check sem suas entradas | As três regras de cross-check ficam `blocked` enquanto não houver um par (`full`, janela restrita) |

---

## 2. Arquivos

| Arquivo | Papel |
|---|---|
| `temporal_analysis/pilot_report.py` | Lê a raiz, aplica as regras e decide |
| `temporal_analysis/pilot_summary.py` | Escreve o resumo em seis seções e as duas projeções |
| `tests/test_pilot_report.py` | Testes do diagnóstico e do resumo |

---

## 3. Em que etapa o piloto está

O relatório não recebe a etapa: ele descobre, procurando o manifesto mais
avançado que a raiz tiver.

| Arquivo na raiz | Etapa | O que dá para dizer |
|---|---|---|
| `manifest.locked.json` | bloqueada | As 30 condições existem e podem ser conferidas uma a uma |
| `manifest.qualified.json` | qualificada | Há unidades selecionadas, mas nenhuma condição materializada |
| `manifest.input.json` | preliminar | Só a fila e os perfis; nada foi qualificado |
| nenhum | — | `no-go` com motivo `manifest-missing` |

O manifesto encontrado é validado pelos schemas e regras semânticas da T02. Se
ele não passar, a etapa continua sendo informada, mas nada dele é usado: um
manifesto inválido não vira evidência.

---

## 4. O catálogo de regras

O plano fixa 23 regras. Cada uma vira uma linha de `validation-results.csv`, com
um dos quatro status:

| Status | Significado |
|---|---|
| `valid` | A regra foi aplicada e passou |
| `invalid` | A regra foi aplicada e a evidência falhou |
| `blocked` | A regra **não pôde** ser aplicada: falta entrada |
| `not-applicable` | A regra não faz sentido naquele objeto |

O que a T08 aplica de verdade:

| Regra | O que verifica |
|---|---|
| `manifest-schema` | Estrutura e regras semânticas do manifesto da etapa |
| `artifact-reference` | Todo caminho que o manifesto cita existe na raiz |
| `dataset-schema`, `dataset-key` | Cada um dos oito CSVs presentes segue seu contrato e suas chaves |
| `scope-nesting`, `scope-distinct` | 3 ⊆ 6 ⊆ 9 ⊆ 12 ⊆ full por unidade, e ao menos uma janela restrita menor que `full` |
| `condition-completeness` | Cada condição tem um resultado `completed` preservado |
| `native-outcome` | O código de saída preservado é um dos que a condição declarou |
| `mapping-completeness` | Todo arquivo da janela tem linha de mapeamento, e nenhuma linha sai da janela |
| `filter-use` | O mapeamento aponta para o filtro registrado na condição |
| `coverage-counts` | O percentual de cada linha de cobertura é recalculado a partir dos contadores |
| `track-status` | As seis combinações, sempre |
| `technical-readiness`, `human-confirmation`, `main-study-readiness` | A decisão |

O que fica `blocked` até a task da trilha correspondente: `mutation-identity`,
`mutation-status`, `sfl-tests`, `sfl-ground-truth`, `sfl-counts` e os três
`cross-check-*`. Elas aparecem no CSV desde já, com o motivo escrito, em vez de
sumirem — assim o catálogo está completo e o `no-go` é sustentado.

---

## 5. Condições: ausente não é zero

Para cada uma das 30 condições, o relatório procura o resultado oficial em
`pilot-runs.csv` e classifica:

| Situação | Status | Motivo |
|---|---|---|
| Existe tentativa `completed` | `valid` | `completed` |
| A última tentativa terminou em `failed-technical`, `failed-tool` ou `invalid` | `invalid` | o status da última tentativa |
| Não há tentativa | `blocked` | `not-executed` |

A segunda tentativa vale quando ela completou: o relatório procura qualquer
tentativa `completed`, da mais recente para a mais antiga, e informa qual foi
usada. Quando nenhuma completou, a linha mostra a **última** — é ela que explica
por que a condição parou.

---

## 6. As seis combinações aparecem sempre

A matriz não é montada a partir do que foi executado, e sim da lista fixa das
seis combinações obrigatórias. Com um manifesto preliminar, ela sai assim:

```text
| Linguagem | Trilha    | Unidade         | Ferramenta | Condições válidas | Status    | Motivo       |
| java      | cobertura | não selecionada | —          | 0/5               | `blocked` | not-executed |
```

Com um manifesto qualificado, a coluna "Unidade" já traz a unidade escolhida,
mesmo sem nenhuma condição executada. Uma combinação ainda não executada é
`blocked` com motivo `not-executed`, nunca `invalid` — como o plano exige.

---

## 7. A decisão conservadora

```text
go  ⇔  nenhuma regra inválida ou bloqueada
       + 30 condições válidas
       + 6 trilhas validated
       + confirmação humana registrada
```

Qualquer outra combinação é `no-go`, e o motivo é explícito:

| Motivo | Quando |
|---|---|
| `manifest-missing` | A raiz não tem manifesto |
| `<regra>-invalid` | Alguma evidência falhou; a primeira regra inválida dá o nome |
| `<regra>-blocked` | Falta entrada para alguma regra |
| `human-confirmation-pending` | Tudo técnico passou, mas ninguém confirmou |
| `human-confirmation-rejected` | A confirmação foi recusada |

A linha `main-study-readiness` fica `blocked` quando só falta evidência e
`invalid` quando alguma regra falhou — a diferença importa, porque só a segunda
significa "tem coisa errada", e é ela que muda a próxima ação sugerida.

A confirmação humana é lida de `decisions.json`, que nenhum comando escreve. Uma
aprovação não conserta evidência: ela só libera o `go` que as regras já
sustentam.

---

## 8. O resumo em seis seções

`pilot-summary.md` segue a ordem fixa da Seção 8 do plano. Ele é escrito em
português, porque é o documento que uma pessoa lê e que a monografia cita; os
identificadores dos conjuntos de dados continuam como estão nos CSVs.

```text
## 1. Decisão

| Campo                   | Valor                          |
| Decisão                 | `no-go`                        |
| Prontidão técnica       | não                            |
| Confirmação humana      | pendente                       |
| Etapa alcançada         | preliminar                     |
| Motivo                  | `dataset-schema-blocked`       |
| Próxima ação permitida  | executar `preflight`           |
```

As demais seções trazem a matriz das seis combinações, as condições com link
relativo para a evidência, os resultados por janela (com `N/A` e motivo quando a
trilha ainda não executou), as regras que não passaram e, por fim, os limites do
piloto. Todo link do resumo aponta para um arquivo que existe na raiz — há teste
que abre todos.

Quando existe cobertura preservada, a seção 4 soma as linhas executáveis e
cobertas por unidade e janela e recalcula o percentual. Linhas marcadas como
inválidas ficam de fora do agregado, como manda a Seção 8 do plano.

---

## 9. Testes

São 27 testes, todos offline, que montam raízes de artefatos em pastas
temporárias:

| Cenário | O que é exigido |
|---|---|
| Raiz vazia | `no-go`, motivo `manifest-missing`, seis trilhas mesmo assim |
| Manifesto malformado | `manifest-schema` inválida, nada do manifesto é usado |
| Só preliminar, só qualificado | Etapa informada e próxima ação correta |
| Bloqueado sem execuções | 30 condições `blocked`/`not-executed` |
| CSV vazio | Conjunto válido com zero linhas, e condições continuam `not-executed` |
| Resultado inválido | Condição inválida, trilha inválida, motivo na decisão |
| Segunda tentativa | A tentativa que completou é a oficial |
| Código de saída fora do declarado | `native-outcome` inválida |
| Janelas quebradas | `scope-nesting` e `scope-distinct` inválidas, com a unidade no texto |
| Mapeamento fora da janela ou com outro filtro | `mapping-completeness` e `filter-use` inválidas |
| Percentual de cobertura adulterado | `coverage-counts` inválida |
| Execução completa | 30 condições válidas, seis trilhas `validated`, e o que sobra bloqueado são as regras das trilhas pendentes |
| Decisões humanas | Aprovada, recusada e ausente |
| Saída | Duas projeções gravadas, seis seções em ordem, todo link existente |

**Verificação por mutação:** ver a Seção 11.

---

## 10. Decisões tomadas

| Decisão | Alternativa | Por quê |
|---|---|---|
| Catálogo completo desde já, com regras `blocked` | Emitir só as regras implementadas | O CSV já mostra o que falta, e o `no-go` fica sustentado |
| Motivo da decisão = primeira regra quebrada | Texto livre | Vira slug estável, comparável entre execuções |
| `main-study-readiness` `blocked` sem evidência | Sempre `invalid` | "Falta evidência" e "evidência errada" pedem ações diferentes |
| Resumo em português | Inglês, como o código | É o documento lido por pessoas e citado na monografia |
| Caminhos descobertos pelo nome do campo (`*_path`) | Lista fixa de campos | Novos campos de caminho entram na verificação sem alterar o relatório |
| Relatório lê `pilot-runs.csv`, não as pastas | Varrer `conditions/` | A projeção da T04 já é reconstruída a partir das fontes |

---

## 11. Como verificar

### 11.1. Testes automáticos

```powershell
..\temporal-analysis-venv\Scripts\python -m unittest discover tools/temporal-analysis/tests -v
```

Os testes da T08 não precisam de Docker nem de Git.

### 11.2. Verificação por mutação

Foram aplicadas 30 alterações deliberadas nos dois módulos — por exemplo, aceitar
qualquer código de saída, considerar uma trilha validada com uma janela só,
ignorar regras bloqueadas na prontidão técnica, agregar linhas inválidas no
resumo e deixar de gerar os links. Na primeira rodada, 26 foram detectadas. Os
quatro sobreviventes levaram a correções:

- **manifesto inválido com valor "válido":** nenhum teste conferia o valor
  observado da regra, só o status;
- **arquivo da janela sem linha de mapeamento:** faltava esse caso; havia teste
  para mapeamento *a mais*, não para mapeamento *a menos*;
- **tabela de falhas vazia no resumo:** nenhum teste exigia que as regras
  quebradas aparecessem listadas;
- **prontidão técnica sem olhar as condições:** mutante equivalente. Como cada
  condição já emite a sua própria regra, a checagem extra era redundante e foi
  removida do código.

Depois das correções, as 29 alterações restantes são todas detectadas.

Para repetir uma à mão, altere uma linha e rode os testes sem cache de
*bytecode*:

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"; ..\temporal-analysis-venv\Scripts\python -m unittest discover tools/temporal-analysis/tests -p "test_pilot_report.py"
```

---

## 12. Limitações e próximos passos

- **Agregados de mutação e SFL** dependem das trilhas (T11 em diante e T20); a
  seção 4 do resumo mostra `N/A` com motivo até lá.
- **Os três cross-checks** e o catálogo completo de regras são da T24, que
  também emite a solicitação de confirmação humana.
- **A linha de comando** ainda não chama o relatório: o `report` continua
  respondendo "não implementado" até a T24. O núcleo já está pronto e testado.
- **Prontidão técnica nunca é verdadeira hoje**, porque as regras das trilhas
  pendentes ficam bloqueadas — o que é o comportamento correto e conservador,
  mas significa que o caminho do `go` só é exercitado por teste direto da função
  de decisão.
