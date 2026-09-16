# T04: Artefatos Preservados e Retomada — Guia de Revisão

> **Task:** T04 do [plano de implementação](../../../docs/methodology/temporal-analysis-implementation-plan-pt-br.md)
> (Seções 4.1, 4.3, 4.4 e 10).
>
> **Situação:** implementada em 15/09/2026.
>
> **Registro metodológico:** Seção 5 de
> [Metodologia e Progresso da Implementação do Piloto](../../../docs/methodology/temporal-analysis-implementation-progress-pt-br.md).

---

## 1. O que a task pede

O piloto roda ferramentas que levam horas. Se o computador desligar no meio, a
retomada não pode repetir uma ferramenta que já terminou, nem apagar uma
evidência. A T04 cuida disso em três frentes:

1. **Escrita atômica:** um arquivo nunca fica pela metade.
2. **Classificação:** o que é evidência (fonte imutável) e o que pode ser
   reconstruído (projeção).
3. **Retomada:** a partir do que sobrou no disco, decidir a única ação permitida.

| Critério de aceite do plano | Como foi atendido |
|---|---|
| Recusa sobrescrever fontes | Uma fonte só pode ser escrita uma vez; regravar o mesmo conteúdo é aceito, e conteúdo diferente é recusado |
| Reconstrói CSV sem reexecutar | `rebuild_runs_dataset` monta o `pilot-runs.csv` a partir dos `result.json` preservados |
| Recupera recibo válido | O recibo `native-exit.json` é lido e validado pelo schema da T02, e vira o resultado |
| Classifica tentativa interrompida sem recibo como técnica apenas após confirmar que o contêiner não está ativo | A pergunta sobre o contêiner vem antes do selo, e um contêiner ativo interrompe a retomada |
| Nunca cria tentativa 3 | `next_attempt_number` devolve 2 apenas depois de uma falha técnica, e nada além disso |

---

## 2. Arquivos

| Arquivo | Papel |
|---|---|
| `temporal_analysis/artifacts.py` | Raiz de artefatos: layout, classificação, escrita atômica, leitura das evidências e reconstrução |
| `temporal_analysis/attempt_recovery.py` | Máquina de estados da tentativa, numeração e montagem do `result.json` |
| `tests/test_artifacts.py` | Testes da raiz de artefatos |
| `tests/test_attempt_recovery.py` | Testes da máquina de estados |
| `docs/t04-artifacts-and-recovery-pt-br.md` | Este guia |

---

## 3. A raiz de artefatos

`ArtifactsRoot` é a pasta indicada por `--artifacts`, com o layout da Seção 4.1
do plano. Ela sabe montar os caminhos das tentativas:

```text
conditions/<condition-id>/attempts/attempt-<n>/     condição oficial
raw/preflight/<linguagem>/<rank>/<sujeito>/<etapa>/attempt-<n>/   prova de qualificação
```

Cada tentativa guarda `attempt.json` (escrito antes da execução), o recibo
`native-exit.json`, o `result.json` (escrito no fim), os logs e a pasta `raw/`
com as saídas nativas.

**Classificação dos arquivos.** É ela que decide o que pode ser regravado:

| Classe | Arquivos | Regra na escrita |
|---|---|---|
| Projeção | Os oito CSVs e `pilot-summary.md` | Substituídos por completo, sempre que necessário |
| Registro humano | `decisions.json` | Nunca escrito por um comando |
| Fonte | Todo o resto: manifestos, perfis copiados, inventários, filtros, `attempt.json`, `result.json`, recibos e saídas nativas | Escrita apenas uma vez |

Mensagens reais de recusa:

```text
decisions.json is a human record; commands never write it
conditions/java-general-coverage-jacoco-3m/attempts/attempt-1/attempt.json is preserved evidence and cannot be overwritten
```

Regravar uma fonte com **exatamente o mesmo conteúdo** é aceito, sem erro. É o
que permite repetir um comando interrompido sem apagar nada: a etapa que já
tinha sido concluída apenas confirma o que está no disco.

---

## 4. Escrita atômica

```text
_write_atomically(caminho, dados)
   ├── cria a pasta, se faltar
   ├── grava num arquivo temporário .<nome>.<aleatório>.tmp da mesma pasta
   ├── força a gravação em disco (flush + fsync)
   ├── renomeia o temporário por cima do destino (os.replace)
   └── se algo falhar no caminho, apaga o temporário e propaga o erro
```

O temporário fica na **mesma pasta** do destino porque a renomeação só é atômica
dentro do mesmo sistema de arquivos. Um teste força a falha da renomeação e
confirma que o arquivo anterior continua intacto e que nenhum temporário fica
para trás.

Os documentos JSON passam pelo schema e pelas regras semânticas da T02 **antes**
de serem gravados, e os CSVs pelos contratos da T03. Uma evidência inválida nunca
chega ao disco.

---

## 5. A máquina de estados da tentativa

A tabela da Seção 4.4 do plano virou uma função pura: ela recebe o que existe na
pasta e devolve a única ação permitida.

| Evidência | Ação | Pode rodar a ferramenta? |
|---|---|---|
| Nenhum `attempt.json` | `start` | Sim, é uma tentativa nova |
| `result.json` válido | `reuse-result` | Não |
| `result.json` ilegível | `seal-invalid` | Não |
| Sem resultado e contêiner ativo | `wait-for-container` | Não |
| Sem resultado, com recibo e as saídas esperadas | `normalize-outputs` | Não |
| Recibo ilegível, ou saídas esperadas ausentes | `seal-invalid` | Não |
| Sem resultado, sem recibo e sem contêiner | `seal-failed-technical` | Não |

**Ordem de avaliação.** O resultado preservado vem primeiro, porque ele encerra a
tentativa. Em seguida vem a pergunta sobre o contêiner: enquanto ele estiver
ativo, nada é selado, para não competir com um processo em andamento. Só depois
as evidências parciais são classificadas.

**A pergunta sobre o contêiner custa caro** (na T05 será uma chamada ao Docker),
então ela só é feita quando ainda não existe resultado. O contêiner é
identificado pelo nome registrado em `attempt.json`, como manda o plano, e não
pela existência de um relatório.

Só a ação `start` permite executar a ferramenta. Um teste confere isso nas seis
situações de retomada, o que é a forma de garantir que "uma interrupção não
provoca repetição de ferramenta concluída".

**Nunca existe tentativa 3.** `next_attempt_number` devolve:

| Resultados já registrados | Próxima tentativa |
|---|---|
| Nenhum | 1 |
| Falha técnica | 2 |
| `completed`, `failed-tool` ou `invalid` | Nenhuma |
| Duas falhas técnicas | Nenhuma |

---

## 6. Do recibo ao resultado

`build_result` monta o `result.json` a partir do `attempt.json` e, quando existe,
do recibo. Ele copia o início, o fim e o código de saída nativos, calcula a
duração em segundos e ordena os caminhos dos artefatos. Sem recibo, todos esses
campos ficam nulos, que é o caso da tentativa sem início nativo.

O resultado só é gravado pela raiz de artefatos depois de conferir que ele
pertence àquela pasta: mesma condição (ou mesma chave de qualificação) e mesmo
número de tentativa. Sem isso, uma evidência gravada na pasta errada entraria no
CSV como se fosse de outra condição.

---

## 7. Reconstruir o CSV sem reexecutar

`rebuild_runs_dataset` percorre as condições do manifesto bloqueado, lê os
`result.json` preservados e escreve o `pilot-runs.csv` inteiro, com o contrato da
T03. Nenhuma ferramenta é chamada, e os horários vêm da evidência, não do
relógio da máquina, de modo que reconstruir duas vezes dá o mesmo arquivo.

A duração é guardada como número no JSON e como decimal no CSV. A conversão usa
o texto do número (`Decimal(str(valor))`), para não passar pela representação
binária do `float` e perder casas.

---

## 8. Testes

| Classe | Testes | Cobre |
|---|---:|---|
| `TestLayout` | 1 | Pastas da condição e da prova de qualificação |
| `TestWriting` | 6 | Escrita atômica sem sobras, fonte não sobrescrita, projeção substituída, registro humano recusado, falha na renomeação, validação antes de gravar, cópia byte a byte de artefato nativo |
| `TestAttemptEvidence` | 4 | Pasta vazia, pergunta sobre o contêiner só quando necessária, saídas ausentes, registros ilegíveis |
| `TestRecoveryOnDisk` | 1 | As cinco situações no disco, nenhuma delas autorizando a ferramenta |
| `TestSealing` | 2 | Resultado gravado uma vez e recusa de resultado de outra tentativa |
| `TestProjections` | 2 | Reconstrução do CSV a partir de duas tentativas e recusa de resultado na pasta errada |
| `TestRecoveryPlan` | 3 | As oito situações da tabela, o `may_run_tool` e a permissão de segunda tentativa |
| `TestNextAttemptNumber` | 1 | Sete combinações, incluindo a ausência da tentativa 3 |
| `TestBuildResult` | 3 | Resultado com recibo, sem recibo e na segunda tentativa |

O substituto do executor é a classe `Probe`, que registra por qual contêiner
perguntaram e responde se ele está ativo. É com ela que os testes injetam a
interrupção nos limites da Seção 4.4.

---

## 9. Decisões tomadas

| Decisão | Escolha | Base | Motivo |
|---|---|---|---|
| Classificação dos arquivos | Projeções são os oito CSVs e o resumo; `decisions.json` é registro humano; o resto é fonte | Plano (Seção 4.4) | A lista do plano é explícita |
| Regravar fonte idêntica | Aceito, sem erro | Implementação | Permite repetir um comando interrompido sem apagar evidência |
| Máquina de estados pura | Função sobre um retrato do que existe na pasta | Implementação | Permite testar as interrupções sem disco e sem Docker |
| Contêiner ativo antes de selar | O contêiner é consultado antes de qualquer selo | Plano (Seção 4.4) | Um contêiner vivo impede classificar a tentativa |
| Saídas esperadas ausentes com recibo | Selam `invalid` | Interpretação | O plano sela `invalid` para recibo ou saídas com estrutura inválida; um recibo que aponta saída inexistente é evidência inconsistente |
| Resultado preservado ilegível | Interrompe sem gravar nada | Implementação | O resultado é imutável, então não há como selar por cima |
| Correspondência do resultado | Precisa ser da condição e da tentativa da pasta | Implementação | Impede que uma evidência na pasta errada entre no CSV |
| Duração convertida por texto | `Decimal(str(valor))` | Implementação | Evita o erro binário do `float` ao passar do JSON para o CSV |
| Códigos de saída do comando | Ficam fora deste módulo | Plano (Seção 3) e regra do projeto | A tradução para 0, 2, 3 ou 4 é da linha de comando (T23) |

---

## 10. Como verificar

### 10.1. Testes automáticos

```powershell
..\temporal-analysis-venv\Scripts\python -m unittest discover tools/temporal-analysis/tests -v
```

Resultado esperado: `Ran 123 tests` e `OK`, sendo 23 da T04.

### 10.2. Ver a retomada funcionando

```powershell
..\temporal-analysis-venv\Scripts\python -c "import json, tempfile; from pathlib import Path; from temporal_analysis.artifacts import ArtifactsRoot; from temporal_analysis.attempt_recovery import recovery_plan; d = tempfile.mkdtemp(); root = ArtifactsRoot(Path(d)); a = json.loads(Path('tools/temporal-analysis/tests/fixtures/records/attempt-condition.json').read_text(encoding='utf-8')); f = root.condition_attempt(a['condition_id'], 1); root.write_json(root.relative(f / 'attempt.json'), a, 'attempt'); print(root.plan_recovery(f, lambda name: True).action); print(root.plan_recovery(f, lambda name: False).action)"
```

Resultado esperado: `wait-for-container` e depois `seal-failed-technical`.

### 10.3. Prova de que os testes protegem o comportamento (opcional)

| Mutante | Alteração | Resultado esperado |
|---|---|---|
| A | Em `artifacts.py`, trocar `if not self.is_projection(name) and path.exists():` por `if False:` | `FAILED (failures=2)` |
| B | Em `artifacts.py`, trocar `os.replace(temporary, path)` por `path.write_bytes(data)` | `FAILED (failures=2)` |
| C | Em `attempt_recovery.py`, trocar `if evidence.container_is_active:` por `if False:` | `FAILED (failures=3)` |
| D | Em `attempt_recovery.py`, trocar `if len(results) >= MAXIMUM_ATTEMPTS:` por `if False:` | `FAILED (failures=1)`: caso `two technical failures` |

Na implementação, 12 mutantes foram rodados numa cópia do pacote contra a suíte
de 123 testes, e todos foram detectados: além dos quatro acima, escrever o
registro humano, gravar sem validar, perguntar sempre pelo contêiner, ignorar
saídas ausentes, selar resultado de outra tentativa, aceitar resultado na pasta
errada, deixar uma tentativa retomada rodar a ferramenta e não calcular a
duração.

---

## 11. Limitações e próximos passos

- **Quem chama:** nenhum estágio usa estas funções ainda. O `run` (T23) e o
  `report` (T24) passam a usá-las, inclusive para traduzir a ação em código de
  saída.
- **O contêiner:** a verificação é um parâmetro. A consulta real ao Docker, o
  timeout e a remoção do contêiner são da T05.
- **Normalização:** a ação `normalize-outputs` diz que as saídas preservadas
  podem virar resultado, mas quem as converte é o adaptador da trilha (T07 em
  diante).
- **Projeções:** só o `pilot-runs.csv` é reconstruído aqui, porque ele depende
  apenas dos resultados preservados. Os outros sete dependem dos adaptadores e do
  relatório.
- **Sincronização do diretório:** o arquivo é sincronizado antes da renomeação. A
  sincronização da própria pasta não é feita, porque o Windows não a oferece.
- A execução foi testada somente no Python 3.12, no Windows.
