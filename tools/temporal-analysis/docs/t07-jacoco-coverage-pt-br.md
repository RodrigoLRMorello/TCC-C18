# T07: Cobertura com JaCoCo na Fixture Java — Guia de Revisão

> **Task:** T07 do [plano de implementação](../../../docs/methodology/temporal-analysis-implementation-plan-pt-br.md)
> (Seções 6.1, 6.2 e 6.5), com as Seções 4.3 e 5.1 da
> [proposta do piloto](../../../docs/methodology/temporal-analysis-pilot-pt-br.md).
>
> **Situação:** implementada em 18/09/2026.
>
> **Registro metodológico:** Seção 8 de
> [Metodologia e Progresso da Implementação do Piloto](../../../docs/methodology/temporal-analysis-implementation-progress-pt-br.md).

---

## 1. O que a task pede

É a primeira vez que o piloto roda uma ferramenta científica de verdade. A
pergunta que a T07 responde é: **dá para restringir a JaCoCo a um conjunto de
arquivos e provar que a restrição aconteceu?** Não basta o relatório final
mostrar só os arquivos da janela — um relatório filtrado depois da execução
"parece" restrito sem ter sido. O plano exige que o filtro aja **na
instrumentação** e que existam evidências nativas disso.

A analogia é uma pesquisa de opinião em um bairro: não vale entrevistar a cidade
inteira e depois apagar as respostas de fora do bairro. É preciso mostrar a
lista de quem foi entrevistado.

| Critério de aceite do plano | Como foi atendido |
|---|---|
| Baseline passa | A linha de base roda a suíte inteira com o agente; o `coverage.sh` para no primeiro erro, e os relatórios da JUnit são conferidos (7 testes, zero falhas) |
| Prova restrita coleta somente o arquivo selecionado | Com o filtro de `Recent.java`, o `execinfo` lista **só** `fixture.Recent`, embora os 7 testes tenham rodado e executado as outras classes |
| Classes internas não duplicam linhas | As linhas vêm do `<sourcefile>`; em `Outer.java`, somar as classes daria 11 linhas cobertas, e o arquivo tem 10 |
| Linha parcial conta como coberta | Em `Partial.java`, a linha 8 tem instruções perdidas e executadas e conta como coberta |
| Arquivo omitido só recebe zero nas condições documentadas | A JaCoCo 0.8.15 lista toda classe que recebe (as sintéticas nunca entram no filtro); por isso, aqui, arquivo ausente invalida a condição em vez de virar zero |
| Artefatos reais preservados | Relatórios, `execinfo`, JUnit, logs e recibo de cada execução ficam na pasta da tentativa; exemplos reais ficam nas fixtures |

---

## 2. Arquivos

| Arquivo | Papel |
|---|---|
| `temporal_analysis/coverage_results.py` | Parte comum às duas ferramentas de cobertura: cruzamento com o inventário e linhas do CSV |
| `temporal_analysis/jacoco_adapter.py` | Parte da JaCoCo: relatório, `execinfo`, mapa de classes, filtro, normalização e prova |
| `tests/java_fixture.py` | Repositório Java fixture, com histórico que põe cada arquivo em uma janela conhecida |
| `tests/fixtures/java-coverage/recipe/java-coverage.Dockerfile` | Receita do ambiente: JDK, JUnit e JaCoCo fixados |
| `tests/fixtures/java-coverage/recipe/coverage.sh` | *Driver* que compila, roda a suíte com o agente e gera os artefatos |
| `tests/fixtures/java-coverage/jacoco-tool-profile.json` | Perfil de ferramenta da JaCoCo (schema `tool-profile` da T02) |
| `tests/fixtures/java-coverage/jacoco-report-1.1.dtd` | DTD oficial do relatório XML, copiado do JAR da JaCoCo |
| `tests/fixtures/java-coverage/native/` | Saídas reais da JaCoCo 0.8.15 sobre a fixture |
| `tests/fixtures/java-coverage/.gitattributes` | Mantém LF na receita e os exemplos nativos byte a byte |
| `tests/git_fixtures.py` (alterado) | Ganhou `export_tree`, que escreve os arquivos de um commit |
| `tests/test_jacoco_adapter.py` | Testes sem Docker, sobre os exemplos nativos |
| `tests/test_jacoco_integration.py` | Testes com Docker e a JaCoCo real |

---

## 3. O ambiente

| Peça | Versão | Como está fixada |
|---|---|---|
| JDK | Temurin 21.0.12+8 | `FROM eclipse-temurin:21-jdk-noble@sha256:4d271cd5…` |
| JaCoCo agent e CLI | 0.8.15 | `ADD --checksum=sha256:…` de cada JAR do Maven Central |
| JUnit Platform Console | 6.1.3 | `ADD --checksum=sha256:…` |

A JaCoCo publica só SHA-1 no Maven Central. Os JARs foram baixados, conferidos
contra esse SHA-1 e só então tiveram o SHA-256 calculado e fixado na receita.
A JUnit publica SHA-256, e o valor calculado coincide. Na construção, o próprio
BuildKit recusa um arquivo cujo SHA-256 não bata.

A imagem foi escolhida pela decisão de 18/09/2026: Temurin 21 (LTS) e um *driver*
com `javac` e o console da JUnit, em vez de Maven. Tudo é resolvido na construção
da imagem; na execução não há rede.

**Duas armadilhas encontradas ao construir:**

1. `ADD` de uma URL cria o arquivo com modo 600 (só o root lê), e
   `--chmod=644` corrige o arquivo, mas **também** aplica 644 às pastas que o
   `ADD` cria sozinho — pastas sem permissão de travessia. O `ls` como usuário
   1000 mostrava `?????????`. As pastas agora são criadas antes, com 755.
2. Com `core.autocrlf=true`, um checkout no Windows transformaria o `coverage.sh`
   em CRLF, e o `/bin/sh` do contêiner quebraria. O `.gitattributes` da pasta
   fixa LF para a receita.

Uma terceira armadilha virou guarda do *driver*: um filtro gravado com CRLF faz a
JaCoCo procurar a classe `fixture.Recent\r`, que não existe. O `coverage.sh`
agora recusa CR no filtro antes de rodar qualquer coisa.

---

## 4. A fixture Java

`tests/java_fixture.py` monta um repositório com `git fast-import` (a mesma
técnica da T06). A âncora é 2026-08-31T12:00:00Z, e cada arquivo existe para
exercitar uma regra:

| Arquivo de produção | Janela | Por quê |
|---|---|---|
| `Recent.java` | 3m | Menor arquivo **coberto** da janela de 3 meses: alvo da prova |
| `Tiny.java` | 3m | Ainda menor, mas nunca executado: a escolha do alvo precisa pulá-lo |
| `Counter.java` | 3m | Maior e coberto |
| `Outer.java` | 6m | Classe interna, lambda e classe anônima **em uma única linha** |
| `Partial.java` | 9m | Condicional com só um lado executado: linha parcial |
| `Helpers.java` | 12m | Segunda classe de nível superior (`Multiplier`) no mesmo arquivo |
| `Old.java`, `Uncovered.java` | só `full` | Arquivo antigo coberto e arquivo nunca executado |
| `Shape.java` | só `full` | Interface sem código |
| `package-info.java` | só `full` | Arquivo que não gera classe |
| `generated/Stub.java` | nenhuma | Caminho excluído pelo perfil, mas compilado e executado pelos testes |

---

## 5. O caminho de uma execução

```text
linha de base ──► relatório completo ──► mapa classe → arquivo ──► inventário de linhas
                                                     │
escopos da T06 ──► alvo da prova (menor coberto de 3m) ─┤
                                                     ▼
                 filtro da janela ──► execução restrita ──► relatório + execinfo
                                                     │
                                                     ▼
                     prova do filtro ──► linhas por arquivo ──► cruzamento com o inventário
```

1. **Linha de base** (`baseline_command`): sem filtro, a JaCoCo instrumenta
   tudo, e o relatório recebe todas as classes compiladas de produção.
2. **Mapa de classes** (`map_classes`): cada classe do relatório é levada a um
   único arquivo do repositório.
3. **Inventário** (`baseline_inventory`): para cada arquivo de produção, as
   linhas executáveis e as cobertas, no formato `coverage-inventory` da T02.
4. **Alvo da prova** (`probe_target`): o menor arquivo coberto da janela de 3
   meses, pelo número de linhas físicas da T06, com empate resolvido pelo
   caminho.
5. **Filtro** (`map_window`): as classes dos arquivos da janela.
6. **Execução restrita** (`restricted_probe_command` ou `run_command`).
7. **Normalização** (`normalize_run`): só depois de provar que o filtro valeu.

---

## 6. Do arquivo às classes

A proposta chama isso de "mapeamento controlado": o escopo é feito de arquivos,
mas a JaCoCo trabalha com classes. A tentação é deduzir as classes do nome do
arquivo (`Helpers.java` → `Helpers` e `Helpers$*`), e a fixture mostra por que
isso erra: `Helpers.java` também declara a classe `Multiplier`, que nenhum
padrão de nome alcançaria.

Por isso o mapa vem do **relatório da linha de base**: cada `<class>` traz o
atributo `sourcefilename`, e o pacote vem do elemento pai. O caminho é
`<raiz de produção>/<pacote>/<arquivo>`, e ele precisa existir no repositório:

| Situação | Resultado |
|---|---|
| Um único caminho existe | A classe pertence a esse arquivo |
| Nenhum caminho existe | `untraceable-class` (por exemplo, pacote diferente da pasta) |
| Dois caminhos existem (duas raízes) | `ambiguous-class` |
| Classe sem `sourcefilename` | `untraceable-class`: compilada sem informação de depuração |
| Classe de caminho excluído (`Stub`) | Rastreada, mas fora do inventário de produção |

**O arquivo de filtro** lista os nomes binários das classes, um por linha, em
ordem e com LF — por exemplo, `fixture.Outer$1`. Um nome com `:`, `*`, `?` ou
espaço é recusado (`unsupported-class-name`): a JVM aceita esses caracteres,
mas a opção `includes` do agente os leria como separador ou curinga, e o filtro
passaria a alcançar outras classes.

Um arquivo sem classe (como `package-info.java`) fica `not-applicable` no
mapeamento. Uma janela sem nenhuma classe não tem filtro possível
(`empty-filter`).

---

## 7. A prova de que o filtro agiu

O `coverage.sh` aplica o filtro em dois lugares:

- **na instrumentação:** as linhas do filtro viram `includes=fixture.A:fixture.B`
  na opção do agente;
- **no relatório:** só os `.class` do filtro vão para `jacococli report
  --classfiles`, para que o relatório também respeite o escopo, como pede a
  Seção 4.3 da proposta.

`normalize_run` então exige três evidências, nesta ordem:

| Verificação | Evidência | Código se falhar |
|---|---|---|
| Nada fora do filtro foi instrumentado | `jacococli execinfo`: toda classe com dados de execução está no filtro | `filter-not-applied` |
| Nada fora do filtro foi relatado | Toda `<class>` do relatório está no filtro | `unexpected-entity` |
| Nada do filtro sumiu | Toda classe do filtro está no relatório | `missing-entity` |

A primeira é a prova que o plano pede ("ausência em relatório filtrado,
isoladamente, não é prova"): na prova com `Recent.java`, os 7 testes rodaram e
executaram `Old`, `Outer` e as demais classes, mas o `execinfo` lista apenas
`fixture/Recent`. Na linha de base, sem filtro, o mesmo `execinfo` tem 519
linhas, incluindo classes da própria JUnit.

A segunda pega um erro sutil de mapeamento: se o mapa esquecesse `Outer$1`, o
arquivo `Outer.java` continuaria na janela e as linhas continuariam batendo;
só a comparação **por classe** percebe a classe a mais.

O `check_filter` completa o quadro: o arquivo de filtro usado precisa ser, byte a
byte, o que o mapeamento materializou — a Seção 6.1 do plano manda usar o filtro
registrado, sem regenerá-lo.

---

## 8. Linhas por arquivo, nunca por classe

`observed_lines` lê as linhas do `<sourcefile>`:

- **linha executável:** tem instruções (`mi + ci > 0`);
- **linha coberta:** ao menos uma instrução executou (`ci > 0`), mesmo que outras
  não tenham — a regra da JaCoCo para linha parcial.

O caso do `Outer.java` mostra por que a soma por classe é errada. A linha 17 tem
código de duas classes:

```java
IntSupplier supplier = new IntSupplier() { public int getAsInt() { return base + 1; } };
```

No relatório real, a linha 17 aparece **uma vez** no `<sourcefile>` (10 linhas
cobertas no arquivo) e **duas vezes** nas classes: `Outer` conta 8 linhas,
`Outer$1` conta 1 e `Outer$Inner` conta 2, somando 11.

Os contadores `LINE` e `BRANCH` do `<sourcefile>` são conferidos contra as
linhas (`inconsistent-counter`). A JaCoCo omite contadores zerados — um arquivo
sem ramificações não tem `BRANCH` —, e a ausência vale como zero.

---

## 9. O cruzamento com o inventário

`reconcile` (em `coverage_results.py`, comum às duas ferramentas) faz o *outer
join* da Seção 6.2 do plano:

| Arquivo da janela | Situação | Resultado |
|---|---|---|
| Sem linhas no inventário | Ausente ou vazio no relatório | `not-applicable` |
| Com linhas | Presente, com as mesmas linhas executáveis | `reported`, mesmo com zero cobertas |
| Com linhas | Presente, com outras linhas executáveis | `denominator-mismatch` |
| Com linhas | Ausente, e a ferramenta omite o que não executou | `validated-zero` |
| Com linhas | Ausente, e a ferramenta não omite | `missing-file` |
| Fora da janela | Presente | `unexpected-entity` |

A condição do "zero validado" é declarada pelo adaptador:
`REPORT_OMITS_UNEXECUTED = False` para a JaCoCo. Isso foi verificado com a
versão fixada, não suposto: `Tiny` e `Uncovered`, nunca executadas, aparecem no
relatório com todas as linhas perdidas, e `Shape`, sem código, aparece como
elemento vazio. Logo, na JaCoCo, um arquivo ausente só pode ser defeito — e
invalida a condição. A T10 vai declarar o comportamento do coverage.py.

A única omissão que a JaCoCo documenta é a de classes **sintéticas**, geradas
pelo compilador sem código-fonte próprio (como o mapa de um `switch` sobre
`enum`). Como o mapa de classes vem do relatório, essas classes nunca entram no
filtro nem na contagem, em nenhuma janela.

---

## 10. O perfil de ferramenta

`jacoco-tool-profile.json` segue o schema `tool-profile` da T02 e passa pelas
regras semânticas (trilha, estágio do filtro, marcadores pendentes):

| Campo | Valor |
|---|---|
| `tool_version` | `0.8.15`; `check_tool_version` aceita o `0.8.15.202606040825` que a CLI imprime |
| `install_command` | `jacococli version`: prova a versão instalada |
| `baseline_command` | `coverage.sh {repo} {output}` |
| `restricted_probe_command`, `run_command` | `coverage.sh {repo} {output} {filter}` |
| `native_format` | `jacoco-xml-1.1` |
| `native_schema_path` | O DTD oficial do relatório (EPL-2.0), sem alteração |
| `filter_contract.application_stage` | `instrumentation` |
| `evidence_paths` | Os exemplos nativos da prova real |

Ele é um perfil **de ferramenta**, não de projeto: o schema da T02 exige que um
perfil de projeto tenha as três trilhas, e PIT e Jaguar chegam nas T12 e T16.

---

## 11. Testes

| Suíte | Testes | Precisa de |
|---|---:|---|
| `test_jacoco_adapter.py` | 42 | Nada: lê os exemplos nativos reais |
| `test_jacoco_integration.py` | 6 | Docker e Git; pulada sem eles |

A suíte de integração faz o caminho da Seção 5 de verdade: constrói a imagem,
monta a fixture, minera os escopos com a T06, roda a linha de base, a prova e a
janela de 9 meses em contêineres sem rede, e preserva cada tentativa pela raiz de
artefatos da T04. Um teste confere que a execução ao vivo **reproduz** o exemplo
nativo guardado: mapa de classes e inventário idênticos.

**Verificação por mutação.** Foram aplicadas 45 alterações deliberadas: 34 no
adaptador, 9 na parte comum e 2 no *driver*. Todas são detectadas. Três pontos
merecem registro:

- **O *driver* defeituoso é pego pela prova, não por sorte.** Um `coverage.sh`
  que ignora o filtro é barrado pelo `execinfo` (`filter-not-applied`); um que
  passa todas as classes ao relatório é barrado pela checagem por classe. Ambos
  só aparecem com a JaCoCo real, na integração.
- **Um sobrevivente virou teste:** nenhum teste repetia um `<sourcefile>`; o
  teste `test_a_source_file_listed_twice_is_refused` foi acrescentado.
- **Uma armadilha do próprio método:** um mutante do mesmo tamanho do original,
  morto em menos de um segundo, deixou para trás o seu *bytecode* (`.pyc`): o
  Python o considera válido quando o arquivo restaurado tem o mesmo tamanho e o
  mesmo segundo de modificação. Um teste passou a falhar sem motivo aparente até
  a causa ser encontrada. Desde então, cada rodada de mutante compila tudo do
  fonte, sem ler nem gravar cache (`PYTHONDONTWRITEBYTECODE` e um
  `PYTHONPYCACHEPREFIX` vazio). A rodada da T07 foi refeita assim, e a da T05
  também, com o mesmo resultado de antes (17 de 17). As rodadas da T02 à T04 não
  corriam esse risco, porque aplicavam cada mutante numa cópia nova do pacote,
  sem cache.

---

## 12. Decisões tomadas

| Decisão | Alternativa | Por quê |
|---|---|---|
| Mapa de classes a partir do relatório da linha de base | Deduzir pelo nome do arquivo | O nome não alcança classes como `Multiplier` |
| Lista explícita de classes no filtro | Curingas (`fixture.Outer*`) | Curinga pode alcançar outro arquivo (`OuterHelper`) |
| Relatório só com os `.class` do filtro | Relatório completo, filtrado depois | A proposta exige que o relatório respeite o escopo |
| Prova por `execinfo` | Ausência no relatório | O plano diz que ausência, sozinha, não prova |
| Linhas do `<sourcefile>` | Soma dos contadores das classes | A soma conta duas vezes linhas compartilhadas |
| Ausência invalida na JaCoCo | Tratar ausência como zero | A versão fixada nunca omite classe recebida |
| `javac` + console da JUnit | Maven | Imagem pequena e nenhuma rede na execução (decisão de 18/09/2026) |
| Checagem independente dos relatórios da JUnit | Confiar só no código de saída | Custa pouco e registra quantos testes rodaram |

---

## 13. Como verificar

### 13.1. Testes automáticos

A partir da raiz do repositório:

```powershell
..\temporal-analysis-venv\Scripts\python -m unittest discover tools/temporal-analysis/tests -v
```

Com Docker no ar, os testes de integração constroem a imagem (a primeira vez
baixa a imagem base e os três JARs) e levam cerca de 30 segundos.

### 13.2. Ver o filtro agindo

Depois da integração, compare dois `execinfo.txt` guardados:

```powershell
Get-Content tools/temporal-analysis/tests/fixtures/java-coverage/native/probe/execinfo.txt
```

A prova lista só `fixture/Recent`. O da linha de base (`native/baseline`) tem 519
linhas.

### 13.3. Prova de que os testes protegem o comportamento

A verificação por mutação está descrita na Seção 11. Para repetir um mutante à
mão, altere uma linha do adaptador (por exemplo, troque `if instrumented:` por
`if False:` em `normalize_run`) e rode os testes sem cache de *bytecode*:

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"; ..\temporal-analysis-venv\Scripts\python -m unittest discover tools/temporal-analysis/tests -p "test_jacoco_adapter.py"
```

O teste `test_instrumentation_beyond_the_filter_is_refused` deve falhar. Depois,
desfaça a alteração.

---

## 14. Limitações e próximos passos

- **Maven ainda não foi exercitado.** Os projetos reais (commons-csv, jsoup,
  codec) usam Maven; o encaixe do agente pelo Surefire e o relatório por
  `jacococli` sobre `target/classes` ficam para o perfil real. O adaptador não
  depende do *build*: ele recebe relatório, `execinfo` e caminhos.
- **`derive-from-full`** (resultado esperado de uma janela a partir de `full`)
  pertence à T09, que faz o cross-check.
- **Inventário de testes** da unidade geral fica com a qualificação (T21) e o
  benchmark (T17): a T07 só confere que a suíte passou.
- **Grupos de relatório** (projetos multi-módulo) são recusados; nenhum
  candidato da fila os exige hoje.
- **Pacote diferente da pasta** torna a classe irrastreável e reprova a
  capacidade, em vez de adivinhar o arquivo.

**Interpretações a confirmar com o Nicholas:**

1. "Menor arquivo coberto" = menor número de linhas físicas (da T06) entre os
   arquivos da janela de 3 meses com ao menos uma linha coberta na linha de
   base; empate pelo caminho.
2. Arquivo de produção sem classe compilada (`package-info.java`) é
   `not-applicable`, e interface sem código é mapeada, mas sem linhas.
3. Relação de mapeamento `direct` para toda classe rastreada pelo relatório.
4. A linha de base instrumenta tudo (sem filtro), e as condições `full` usam a
   lista explícita de todas as classes de produção.
