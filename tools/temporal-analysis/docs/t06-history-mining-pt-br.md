# T06: Mineração do Histórico e Escopos Temporais — Guia de Revisão

> **Task:** T06 do [plano de implementação](../../../docs/methodology/temporal-analysis-implementation-plan-pt-br.md),
> com as regras da Seção 4 da
> [proposta do piloto](../../../docs/methodology/temporal-analysis-pilot-pt-br.md).
>
> **Situação:** implementada em 16/09/2026.
>
> **Registro metodológico:** Seção 7 de
> [Metodologia e Progresso da Implementação do Piloto](../../../docs/methodology/temporal-analysis-implementation-progress-pt-br.md).

---

## 1. O que a task pede

A pergunta do TCC é se restringir uma ferramenta aos arquivos **modificados
recentemente** muda o que ela mede. Para isso, cada unidade precisa de cinco
listas de arquivos de produção: todos (`full`) e os modificados nos últimos 3, 6,
9 e 12 meses. A T06 constrói essas listas a partir do histórico Git — e é a
única etapa que decide o que é "recente". Se ela errar, todas as 30 condições
medem a coisa errada, sem nenhum sinal de erro.

A analogia é o prontuário de um paciente: para dizer quais exames são "dos
últimos 3 meses", não basta olhar a data impressa no papel (que pode estar
errada); é preciso seguir o prontuário na ordem em que ele foi arquivado, mesmo
quando o paciente mudou de nome.

Os [experimentos exploratórios](../../../docs/methodology/temporal-extraction-experiments-pt-br.md)
já tinham validado o algoritmo em um protótipo (experimento 5). A T06 o
transforma em código do pacote, com as validações que o protótipo não fazia.

| Critério de aceite do plano | Como foi atendido |
|---|---|
| First-parent completo | `git log --first-parent` da âncora até a raiz, e uma checagem de que cada commit é seguido pelo seu primeiro pai e de que o último não tem pai |
| Comparação de raiz e merge | `--diff-merges=first-parent` compara o merge com o pai 1; `log.showRoot=true` compara a raiz com a árvore vazia |
| Datas UTC | Só `%ct` (data do committer, em segundos desde 1970) é lida; `author_date` nunca é pedida ao Git |
| Cutoff inclusivo | `cutoff <= data <= âncora`, com teste exatamente no instante do corte |
| Política de rename e cópia | Renomeação continua a linhagem; cópia inicia uma nova; ambas a 50%, com fontes não modificadas |
| Evidência de menor distância | A evidência de cada janela é a primeira modificação elegível, na ordem do primeiro pai, que cabe no intervalo |
| Rejeição de shallow | `rev-parse --is-shallow-repository`, além de clones parciais, *grafts* e pais ausentes |
| Rejeição de ambiguidade | Empate de origem e detecção de renomeação incompleta reprovam o candidato |
| Nesting e diferenciação | `scope_problems` verifica 3 ⊆ 6 ⊆ 9 ⊆ 12 ⊆ full, janelas não vazias e ao menos uma janela menor que `full` |
| Nenhum `author_date` | Nem o CSV nem a evidência têm campo de autor; um teste usa uma data de autor que mudaria o resultado |

---

## 2. Arquivos

| Arquivo | Papel |
|---|---|
| `temporal_analysis/git_history.py` | Única camada que executa `git`: leitura do histórico, da árvore e das linhas |
| `temporal_analysis/temporal_scopes.py` | Inventário de produção, linhagens, janelas, validação e gravação |
| `temporal_analysis/schemas/history-evidence.schema.json` | Schema novo: como os escopos foram minerados (versão e opções do Git) |
| `temporal_analysis/document_rules.py` | Regra semântica do documento novo |
| `tests/git_fixtures.py` | Constrói repositórios Git determinísticos com `git fast-import` |
| `tests/test_git_history.py` | Testes da camada Git |
| `tests/test_temporal_scopes.py` | Testes das janelas, da proveniência e do schema novo |
| `tests/fixtures/records/history-evidence.json` | Exemplo fictício do documento novo |
| `docs/t06-history-mining-pt-br.md` | Este guia |

---

## 3. O fluxo de `mine_unit`

```text
versão do Git ─► clone completo? ─► âncora é commit? ─► árvore da âncora
      ─► arquivos de produção ─► histórico pelo primeiro pai ─► linhagens
      ─► empates de origem ─► linhas de cada arquivo ─► cortes ─► cinco janelas
```

Cada seta pode parar a mineração com um `HistoryError`, cujo `code` é um slug
pronto para a coluna `failure_code` de `repository-qualification.csv`:

| Código | Quando |
|---|---|
| `git-unavailable` | O executável do Git não existe |
| `unsupported-git` | Git anterior a 2.31, sem `--diff-merges=first-parent` |
| `git-failed` | Qualquer outro erro do Git ou saída inesperada |
| `shallow-history` | O clone é shallow |
| `rewritten-history` | O clone tem arquivo de *grafts* |
| `incomplete-history` | O clone é parcial (busca objetos sob demanda) ou falta um blob |
| `missing-parent` | Um pai de algum commit da linha principal está ausente |
| `invalid-anchor` | A âncora não é o SHA completo, em minúsculas, de um commit |
| `empty-production` | Nenhum arquivo casa com as raízes do perfil |
| `unrepresentable-path` | Um caminho de produção não cabe no tipo `repo-path` dos CSVs |
| `inconsistent-history` | O histórico contradiz a si mesmo (por exemplo, apaga um arquivo que existe depois) |
| `ambiguous-provenance` | Duas origens igualmente parecidas e a escolha muda a linhagem |
| `undemonstrable-provenance` | O Git avisou que pulou parte da detecção de renomeação |

---

## 4. Ler o Git sem se deixar enganar

`git_history.py` é a única parte do pacote que chama o Git, e ela **só lê
objetos**: nunca usa a cópia de trabalho do clone. Isso tem duas consequências
boas: o clone pode ser feito sem *checkout*, e caminhos que o Windows não aceita
(com tabulação ou quebra de linha) não atrapalham.

### 4.1. O comando

```text
git -c log.showRoot=true -c log.showSignature=false
    log --first-parent --diff-merges=first-parent
        --format=%x01commit%x01%H%x01%P%x01%ct
        --raw -z --no-abbrev --no-color --no-ext-diff --no-textconv --no-relative
        -M50% -C50% --find-copies-harder -l0 --no-rename-empty
        --end-of-options <âncora> --
```

Um único processo lê todo o histórico (o tornado inteiro sai em 1,3 s). As
opções que importam para a metodologia:

| Opção | Por quê |
|---|---|
| `--first-parent` | Percorre só a linha principal (Seção 4.1 da proposta) |
| `--diff-merges=first-parent` | Um merge é comparado com o pai 1, então ele "traz" as mudanças do ramo com a data em que entrou na linha principal |
| `log.showRoot=true` | O commit raiz aparece comparado com a árvore vazia |
| `%ct` | Data do committer, em segundos UTC; a data do autor nunca é pedida |
| `-M50% -C50%` | Renomeações e cópias com pelo menos 50% de semelhança |
| `--find-copies-harder` | Arquivos não modificados no commit também podem ser origem de cópia |
| `-l0` | Sem limite: o Git nunca pula a detecção por excesso de arquivos |
| `--no-rename-empty` | Arquivos vazios nunca formam par de renomeação ou cópia (Seção 7.3) |
| `-z` | Caminhos separados por NUL, sem aspas nem escapes |

**Um só limiar.** Uma sondagem mostrou que o Git tem **um único** limiar de
semelhança, compartilhado por renomeação e cópia, e vale o último informado:
`-M90% -C50%` produz exatamente o mesmo resultado de `-M50% -C50%`, enquanto
`-M50% -C90%` derruba as renomeações também. Como as duas opções estão em 50%,
o limiar efetivo é 50% para ambas, como a proposta pede. Consequência para os
testes: alterar só o `-M50%` não muda nada (é um mutante equivalente); o teste
`test_renames_and_copies_need_half_of_the_content` fixa o limiar pelo `-C50%`.

### 4.2. O ambiente do processo

A configuração da máquina não pode mudar o que o Git imprime. Por isso cada
chamada:

- remove as variáveis `GIT_*` herdadas (um `GIT_DIR` esquecido faria o Git ler
  outro repositório);
- ignora a configuração do sistema e a global (`GIT_CONFIG_NOSYSTEM`,
  `GIT_CONFIG_GLOBAL`);
- ignora objetos substituídos (`GIT_NO_REPLACE_OBJECTS`);
- nunca busca objetos na rede (`GIT_NO_LAZY_FETCH`, `GIT_TERMINAL_PROMPT=0`);
- fixa as mensagens em inglês (`LC_ALL=C`), porque duas checagens leem avisos.

Dois testes provam o isolamento: um define `GIT_DIR` apontando para lugar
nenhum; outro cria uma configuração global **quebrada** (`[broken`) e aponta
`HOME` para ela. Nos dois casos a mineração funciona.

### 4.3. O formato `-z`, lido por posição

Com `-z`, a saída é uma sequência de campos separados por NUL. O cabeçalho de
cada commit é um único campo (`\x01commit\x01<sha>\x01<pais>\x01<data>`), e cada
alteração é um campo de metadados seguido de um caminho (ou dois, em renomeações
e cópias). O leitor consome os caminhos **por posição**, logo após os metadados.
Um arquivo chamado `:1 2 3 4 A` ou que começa com os bytes do cabeçalho não
confunde o leitor — há um teste para cada caso.

Caminhos que não são UTF-8 são decodificados com `surrogateescape`, sem perda;
só um caminho **de produção** que não caiba no tipo `repo-path` interrompe a
mineração (`unrepresentable-path`).

### 4.4. Clones que mentem

A sondagem com repositórios reais mostrou por que a checagem precisa ser
explícita:

| Situação | O que o `git log` mostra sem checagem | Proteção |
|---|---|---|
| Clone shallow | O commit da borda aparece **sem pais**, e seu diff sai como "todos os arquivos adicionados" | `rev-parse --is-shallow-repository` |
| Objetos substituídos (`git replace`) | Outro histórico, com outros arquivos | `GIT_NO_REPLACE_OBJECTS=1` |
| *Grafts* | Outro histórico | Arquivo `info/grafts` reprova o clone |
| Clone parcial | O Git buscaria blobs na rede durante a detecção | `remote.*.promisor` ou `extensions.partialclone` reprovam o clone |
| Primeiro pai ausente | O `git log` falha | A mensagem vira `missing-parent` |
| Segundo pai ausente | Nada: o merge ainda tem diff contra o pai 1 | `cat-file --batch-check` em todos os pais |
| Limite de renomeação estourado | Saída normal, código 0, e só um aviso: "only found copies from modified paths" | `-l0` e leitura do aviso no stderr (`undemonstrable-provenance`) |

O caso shallow é o mais perigoso: sem a pergunta explícita, a borda do clone
pareceria o commit raiz, e todos os arquivos ganhariam uma evidência falsa.

---

## 5. O inventário de produção

`production_files` escolhe, na árvore da âncora, os arquivos que:

1. são arquivos regulares (`100644` ou `100755`) — links simbólicos e
   submódulos ficam fora;
2. terminam com `.java` ou `.py`, conforme a linguagem;
3. estão sob alguma raiz de produção do perfil;
4. **não** estão sob uma raiz de testes nem sob um caminho excluído.

Uma raiz pode ser pasta ou arquivo: `is_under("src/a.py", "src")` é verdadeiro,
mas `is_under("srcx/a.py", "src")` não é — a comparação exige a barra.

As raízes de teste são subtraídas mesmo que não estejam em `excluded_paths`.
No tornado, `tornado/test` fica dentro de `tornado`; a proposta diz que testes
"ficam fora", então um perfil que esquecesse de repetir a pasta de testes nas
exclusões não deve contaminar a produção.

As linhas de cada arquivo são contadas **no objeto Git** da âncora
(`cat-file --batch`), não no disco: linhas físicas são as quebras `\n`, mais uma
última linha sem quebra. `\r` sozinho não conta como quebra.

---

## 6. Linhagens

`trace_lineages` percorre o histórico da âncora para a raiz. Ele mantém um mapa
"nome depois deste commit → arquivo da âncora" e, a cada commit, lê o diff:

| Alteração | Efeito na linhagem |
|---|---|
| `A` (adição) | Modificação elegível; a linhagem **termina** aqui |
| `M` ou `T` com conteúdo novo | Modificação elegível; a linhagem continua |
| `M` ou `T` com o mesmo blob | Só permissão ou tipo mudou: **não** conta |
| `R` (renomeação) | Modificação elegível; a linhagem continua no nome antigo |
| `C` (cópia) | Modificação elegível; a linhagem **termina** (a cópia inicia uma nova) |
| `D` (remoção) de um nome acompanhado | Impossível: `inconsistent-history` |

Um detalhe que tem teste próprio: dentro de um mesmo commit, **todas** as
alterações são lidas contra os nomes *depois* do commit, e só então os nomes
mudam. Sem isso, um commit que faz `x → y` e `z → x` trocaria as linhagens.

Ao chegar à raiz, o mapa precisa estar vazio: toda linhagem começa em uma adição
ou cópia. Se sobrar alguém, o histórico é inconsistente.

A linhagem é percorrida **inteira**, mesmo depois de achada a primeira evidência,
porque as datas não são monotônicas. O teste
`test_the_lineage_crosses_a_rename_to_find_older_evidence` mostra o motivo: a
renomeação tem data antiga, fora da janela de 3 meses, mas uma edição anterior,
ainda com o nome antigo, tem data dentro dela. Só uma linhagem que atravessa a
renomeação encontra essa evidência.

---

## 7. Empate de origem

A proposta diz que um "empate de origem ou proveniência não demonstrável
reprova o candidato, sem escolher uma origem arbitrariamente". O Git, porém, só
informa a origem que **ele** escolheu. Como saber se havia outra igualmente
boa?

**O truque:** repetir o diff daquele commit **proibindo** a origem escolhida:

```text
git diff-tree -r ... <pai 1> <commit> -- ':(exclude,literal)<origem escolhida>'
```

Se o Git então reporta o mesmo destino com **a mesma porcentagem** a partir de
outra origem, havia um empate. A semelhança é calculada pelo próprio Git, sem
reimplementar o algoritmo dele.

Nem todo empate importa, e `is_source_tie` separa os casos:

| Escolha do Git | Alternativa com a mesma porcentagem | Empate? | Por quê |
|---|---|---|---|
| Renomeação | Outra renomeação | sim | A linhagem seguiria outro arquivo |
| Renomeação | Cópia | sim | A linhagem terminaria em vez de continuar |
| Cópia | Renomeação | sim | A linhagem continuaria em vez de terminar |
| Cópia | Outra cópia | não | Nos dois casos a linhagem termina no mesmo commit |
| Qualquer | Porcentagem diferente, adição ou nada | não | A origem escolhida era a melhor |

`needs_tie_check` evita chamadas inúteis: uma cópia só pode virar renomeação se
o mesmo commit apagar ou renomear algum arquivo; sem isso, não há o que checar.
No tornado inteiro foram só 3 checagens.

**Arquivos vazios.** Por padrão, o Git trata um `__init__.py` vazio novo como
"cópia" de outro vazio qualquer — um empate garantido em quase todo projeto
Python. Todos os arquivos vazios têm o mesmo conteúdo, então não há proveniência
a demonstrar: com `--no-rename-empty`, um arquivo vazio novo é simplesmente uma
adição. O teste `test_new_empty_files_are_additions_and_not_copies` falha sem
essa opção.

---

## 8. As cinco janelas

### 8.1. Cortes de calendário

`calendar_cutoff` subtrai meses de calendário da data do committer da âncora,
mantendo hora e UTC. Se o dia não existe no mês de destino, usa o último dia
dele:

| Âncora | Meses | Corte |
|---|---:|---|
| 2026-05-31T12:00:00Z | 3 | 2026-02-28T12:00:00Z |
| 2024-05-31T12:00:00Z | 3 | 2024-02-29T12:00:00Z (bissexto) |
| 2026-05-31T12:00:00Z | 6 | 2025-11-30T12:00:00Z |
| 2024-02-29T00:00:00Z | 12 | 2023-02-28T00:00:00Z |

### 8.2. Evidência

Para cada arquivo e janela, `evidence_for` devolve a **primeira** modificação da
linhagem (a de menor distância pelo primeiro pai) cuja data cabe em
`[corte, âncora]`, com os dois limites incluídos. Em `full` não há restrição de
data: a evidência é a modificação mais próxima.

Duas consequências das datas não monotônicas, ambas testadas:

- um arquivo pode ter evidências **diferentes** em janelas diferentes (em `full`,
  a modificação mais próxima; em 3 meses, uma mais distante com data recente);
- uma modificação com data **posterior** à âncora (relógio adiantado) fica fora
  de todas as janelas restritas, porque o intervalo termina na âncora.

### 8.3. Validação

`scope_problems` aplica a Seção 4.2 da proposta e devolve problemas com código:

| Código | Regra |
|---|---|
| `window-not-nested` | 3 ⊆ 6 ⊆ 9 ⊆ 12 ⊆ full |
| `empty-window` | Nenhuma janela restrita pode ser vazia |
| `no-restricted-difference` | Ao menos uma janela restrita é subconjunto próprio de `full` |

Pela construção, o aninhamento sempre vale (um intervalo menor está contido no
maior); a checagem é uma rede de segurança exigida pela proposta. O parâmetro
`within` aplica as mesmas regras à interseção com outro conjunto, que é o que a
mutação vai precisar com o alvo fixo (T13).

A função **devolve** os problemas em vez de levantar erro: quem decide gravar a
reprovação do candidato é o `preflight` (T21).

---

## 9. O que é gravado

`preserve_scopes` grava, na pasta indicada, dois arquivos-fonte (gravados uma
única vez, pela raiz de artefatos da T04):

- **`temporal-scopes.csv`** — uma linha por janela e arquivo, no contrato da
  Seção 7.3 do plano (T03). É o arquivo apontado por `scopes_path` no manifesto
  qualificado.
- **`history-evidence.json`** — como os escopos foram minerados: versão do Git,
  comando completo (sem caminhos do computador), variáveis de isolamento, número
  de commits da linha principal, SHA da raiz, número de checagens de empate,
  raízes do perfil, exclusões que não casaram com nada e, para cada janela, o
  corte, o número de arquivos e o total de linhas.

O segundo documento atende à exigência da proposta de "registrar versão e
opções". Como o plano não define esse formato, ele ganhou um schema próprio
(`history-evidence`, o 18º) e uma regra semântica: caminhos em ordem, exclusões
não casadas contidas nas exclusões, o SHA da âncora presente no comando,
tamanhos que não diminuem ao longo de 3 → 6 → 9 → 12 → full e cortes
estritamente anteriores à âncora e ao corte da janela menor.

Exclusões que não casam com nada **não** reprovam o candidato: o mesmo perfil
vale para a unidade geral e para o defeito do benchmark, em revisões diferentes,
e um arquivo gerado pode não existir na revisão antiga. Elas ficam registradas
para revisão humana.

---

## 10. Testes

### 10.1. Repositórios determinísticos

`tests/git_fixtures.py` monta repositórios com `git fast-import`: cada commit
declara sua árvore **completa** (`deleteall` seguido dos arquivos), com data do
committer, data do autor, modos e pais explícitos. O Git calcula os diffs. O
repositório inteiro sai de um único processo, em décimos de segundo, e aceita
caminhos com espaço, acento, tabulação e quebra de linha — o índice do Git para
Windows recusa alguns deles.

### 10.2. A história rica

A classe `TestMiningARichHistory` é a verificação pedida pelo plano ("fixtures
Git determinísticas com fim de mês, datas não monotônicas, rename, cópia,
remoção, merge e apenas mudança de permissão; comparar conjuntos e SHAs
esperados sem rede"). A âncora é 2026-05-31T12:00:00Z e a linha principal tem 12
commits:

| Distância | Commit | Data do committer | O que exercita |
|---:|---|---|---|
| 0 | `anchor` | 2026-05-31T12:00:00Z | Evidência na própria âncora; mudanças em testes, vendor e gerado são ignoradas |
| 1 | `future` | 2026-07-01 | Data **depois** da âncora: fica fora das janelas restritas |
| 2 | `copy` | 2026-05-01 | Cópia (nova linhagem) e mudança só de permissão |
| 3 | `merge` | 2026-04-01 | Merge: as mudanças do ramo ganham a data do merge |
| 4 | `skewed` | 2025-01-01 | Data fora de ordem, mais próxima que a edição recente |
| 5 | `recent` | 2026-03-10 | Edição recente atrás da data fora de ordem; arquivo readicionado |
| 6 | `boundary` | 2026-02-28T12:00:00Z | Exatamente no corte de 3 meses (incluído) |
| 7 | `module` | 2025-12-01 | Data do **autor** em 2026-05-30, que não pode contar |
| 8 | `outside` | 2025-11-30T11:59:59Z | Um segundo antes do corte de 6 meses |
| 9 | `rename` | 2025-06-15 | Renomeação e remoções |
| 10 | `early` | 2025-03-01 | `__init__.py` vazio novo |
| 11 | `root` | 2024-01-10 | Raiz, com link simbólico, README, testes e vendor |

O commit do ramo lateral (`side`, 2025-02-01) nunca vira evidência. O resultado
esperado é uma tabela arquivo × janela com o rótulo do commit-evidência; o teste
compara conjuntos, SHAs, distâncias e datas. Os tamanhos resultantes são 16, 7,
8, 9 e 10 arquivos para `full`, 3, 6, 9 e 12.

### 10.3. Prova com o repositório real

A implementação foi rodada no clone do tornado usado nos experimentos, na mesma
âncora do experimento 5 (`7ed81566`), com raiz `tornado` e testes em
`tornado/test`. O CSV gerado é **idêntico, byte a byte**, ao do protótipo: 140
linhas, 2.829 commits na linha principal, janelas com 35, 9, 32, 32 e 32
arquivos, 3 checagens de empate e nenhum problema de janela, em 1,3 s.

### 10.4. Suítes e mutação

| Suíte | Testes | Cobre |
|---|---:|---|
| `test_git_history.py` | 29 | Leitura por posição, versões, isolamento, clones incompletos, âncora, detecção de renomeação |
| `test_temporal_scopes.py` | 39 | Cortes, inventário, linhagens, empates, janelas, história rica, proveniência, schema novo |

**Verificação por mutação.** Foram aplicadas 61 alterações deliberadas nos dois
módulos, na regra semântica e no schema novo — por exemplo, tirar
`--first-parent`, aceitar clone shallow, ignorar a data do corte, contar mudança
de permissão, deixar a cópia continuar a linhagem, aceitar empate entre
renomeações. Na primeira rodada, 58 foram detectadas. Os três sobreviventes
levaram a correções:

- **remoção de arquivo da âncora aceita:** o teste falhava pelo motivo errado —
  sem a checagem da remoção, a linhagem ficava sem começo e **outra** regra
  disparava, com o mesmo código. Cada história do teste passou a ter um começo
  válido, e o teste exige a mensagem da regra;
- **linhas somadas na janela errada:** nenhum teste conferia o total de linhas
  por janela, só o número de arquivos. O teste agora exige 154, 80, 90, 100 e
  120 linhas;
- **renomeação nunca checada:** mutante equivalente. O atalho "renomeação sempre
  é checada" era redundante — o commit de uma renomeação sempre contém uma
  renomeação — e foi removido do código.

Depois das correções, as 60 alterações restantes são detectadas.

Uma segunda rodada repetiu as 8 alterações das opções do Git **sem** o teste que
confere o texto do comando, para saber se o comportamento as detecta. Seis são
detectadas pelo comportamento (merge sem diff, limiar de cópia a 90% e a 30%,
sem fontes não modificadas, limite padrão de renomeação, arquivos vazios
pareados). As duas que mexem só no `-M` (90% e 30%) não mudam nada, como a
sondagem da Seção 4.1 previu: o `-C50%` que vem depois redefine o limiar único.
Elas continuam protegidas apenas pelo teste do texto do comando.

---

## 11. Decisões tomadas

| Decisão | Alternativa | Por quê |
|---|---|---|
| Git direto | PyDriller | PyDriller 2.9 não percorre só o primeiro pai, não mostra arquivos de merges e não detecta cópias; a proposta permite PyDriller só se preservar essas regras |
| Um único `git log` | Um `diff-tree` por commit | Milhares de processos a menos; o tornado inteiro em 1,3 s |
| Ler objetos, nunca o disco | Ler o checkout | A contagem de linhas não depende de `core.autocrlf`, e caminhos estranhos não quebram o Windows |
| Empate medido pelo próprio Git | Reimplementar a semelhança | Garante a mesma definição que escolheu a origem |
| Empate só quando envolve renomeação | Toda porcentagem igual | Entre duas cópias a linhagem termina no mesmo commit; reprovar seria rigor sem efeito |
| `--no-rename-empty` | Aceitar o padrão do Git | Arquivo vazio não tem proveniência; o padrão reprovaria quase todo projeto Python |
| Raízes de teste subtraídas da produção | Confiar só em `excluded_paths` | A proposta tira os testes da produção |
| Exclusões sem arquivo apenas registradas | Reprovar | O mesmo perfil vale para revisões diferentes |
| Documento `history-evidence.json` | Registrar no manifesto | O plano não define onde ficam "versão e opções"; um documento validado fica ao lado dos escopos |
| `scope_problems` devolve problemas | Levantar erro | A reprovação do candidato é registrada pelo `preflight` |

---

## 12. Como verificar

### 12.1. Testes automáticos

A partir da raiz do repositório:

```powershell
..\temporal-analysis-venv\Scripts\python -m unittest discover tools/temporal-analysis/tests -v
```

Os testes da T06 precisam só do Git; sem ele, são pulados.

### 12.2. Minerar um repositório de verdade

Salve o trecho abaixo como `minerar.py` fora do repositório, troque o caminho
pelo do clone do tornado usado nos experimentos e rode com o Python do ambiente
virtual:

```python
from pathlib import Path

from temporal_analysis.git_history import GitRepository
from temporal_analysis.temporal_scopes import Roots, evidence_document, mine_unit

scopes = mine_unit(
    GitRepository(Path("CAMINHO/DO/CLONE/tornado")),
    unit_id="python-general",
    anchor_sha="7ed81566532c75a4fb346ed83a94180b4c9d8d23",
    language="python",
    roots=Roots(production=("tornado",), tests=("tornado/test",), excluded=()),
)
print([(window["window"], window["files"]) for window in evidence_document(scopes)["windows"]])
```

A saída esperada é `[('full', 35), ('3', 9), ('6', 32), ('9', 32), ('12', 32)]`.

### 12.3. Ver um clone shallow sendo recusado

Clone o mesmo repositório com `--depth 2` (pelo protocolo `file://`, que
respeita a profundidade) e troque o caminho no trecho acima: a mineração termina
com `HistoryError` de código `shallow-history`.

---

## 13. Limitações e próximos passos

- **Empate por porcentagem inteira.** O Git reporta a semelhança arredondada
  para baixo; duas origens com 86,4% e 86,1% aparecem ambas como 86 e contam
  como empate. É uma interpretação conservadora.
- **Custo sem limite.** Com `-l0`, um commit com milhares de arquivos novos
  compara todos os pares. No teste, 1001 × 1000 arquivos pequenos levam décimos
  de segundo; repositórios muito maiores que os da fila podem demorar.
- **Mensagens do Git.** Duas checagens leem avisos em inglês; `LC_ALL=C` os
  fixa, mas uma versão futura do Git pode mudar o texto.
- **macOS.** Em repositórios com caminhos em Unicode decomposto,
  `core.precomposeUnicode` pode alterar o caminho passado na checagem de empate.
- **Commits com mudanças em massa.** A regra objetiva do plano é mantida; a
  análise de sensibilidade discutida nos experimentos (recomendação 6) continua
  pendente de decisão do grupo.
- **A consolidação do CSV da raiz** (`temporal-scopes.csv` com as quatro
  unidades) pertence ao `prepare` (T22), e a gravação da etapa `history-scopes`
  em `repository-qualification.csv`, ao `preflight` (T21).

**Interpretações a confirmar com o Nicholas:**

1. Git direto em vez de PyDriller (a proposta permite).
2. Raízes de teste subtraídas da produção mesmo fora de `excluded_paths`.
3. Arquivos vazios nunca formam par de renomeação ou cópia.
4. Empate = mesma porcentagem reportada pelo Git, e empate só entre cópias não
   reprova.
5. `full` sem nenhuma restrição de data; modificação posterior à âncora fica
   fora das janelas restritas.
6. Linhas físicas = quebras `\n` mais uma última linha aberta.
7. Links simbólicos, submódulos e mudanças só de tipo ou permissão não são
   produção nem modificação.
8. `history-evidence.json` como registro de "versão e opções".
