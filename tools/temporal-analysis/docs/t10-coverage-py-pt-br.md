# T10: Cobertura Python com coverage.py — Guia de Revisão

> **Task:** T10 do [plano de implementação](../../../docs/methodology/temporal-analysis-implementation-plan-pt-br.md)
> (Seções 6.1 e 6.2), com as Seções 4.3 e 5.1 da
> [proposta do piloto](../../../docs/methodology/temporal-analysis-pilot-pt-br.md).
>
> **Situação:** implementada em 21/09/2026. **Fecha a trilha de cobertura.**
>
> **Registro metodológico:** Seção 8 de
> [Metodologia e Progresso da Implementação do Piloto](../../../docs/methodology/temporal-analysis-implementation-progress-pt-br.md).

---

## 1. O que a task pede

A T07 integrou o JaCoCo; a T10 integra o `coverage.py` e, com isso, a trilha de
cobertura passa a ter as duas ferramentas que o piloto precisa. Mas a T10 tem um
segundo papel, que é o mais interessante: ela é a **primeira prova de que o
contrato do adaptador criado na T09 aguenta uma ferramenta de outra natureza**.
O JaCoCo mede classes compiladas; o `coverage.py` mede instruções de arquivos
interpretados, com exclusões escritas no próprio código e com um comportamento
oposto para arquivos nunca executados.

| Critério de aceite do plano | Como foi atendido |
|---|---|
| Suíte completa preservada | Os 7 testes da fixture rodam em todas as execuções, inclusive nas restritas; o relatório JUnit de cada tentativa comprova |
| Exclusões congeladas | A configuração vive na imagem e é passada com `--rcfile` em todo comando; as linhas excluídas entram no inventário e são comparadas a cada execução |
| Filtro afeta coleta | `--include` restringe a coleta, e `coverage debug data` lista o que foi medido; na sonda, um único arquivo |
| Arquivos sem execução reconciliados com o inventário | Um arquivo que a suíte nunca importa some do relatório restrito e vira `validated-zero` com o denominador do inventário |
| Mesmo schema de cobertura | As linhas vão para `coverage-results.csv`, o mesmo contrato do JaCoCo |
| Documenta a semântica Python | Este guia e a Seção 8 do registro metodológico |
| Nenhuma inferência de statement a partir de nome de contador | O denominador vem das listas `executed_lines`/`missing_lines` do relatório, e o adaptador ainda confere se o `summary` concorda com elas |

---

## 2. Arquivos

| Arquivo | Papel |
|---|---|
| `temporal_analysis/coverage_py_adapter.py` | O adaptador: leitura do relatório, inventário, filtro, normalização |
| `tests/python_fixture.py` | O repositório Python de teste, com as datas da fixture Java |
| `tests/fixtures/python-coverage/recipe/` | Imagem, configuração congelada e roteiro de execução |
| `tests/fixtures/python-coverage/native/` | Saídas reais preservadas: referência, sonda e janela de 9 meses |
| `tests/fixtures/python-coverage/coverage-py-json-3.schema.json` | O formato nativo, descrito porque a ferramenta não publica um esquema |
| `tests/test_coverage_py_adapter.py` | 30 testes offline sobre as saídas reais |
| `tests/test_coverage_py_integration.py` | 7 testes com contêineres reais, pelos serviços da T09 |

---

## 3. Três medições que decidiram o desenho

Nada aqui foi decidido por leitura de documentação. Cada comportamento foi medido
na versão fixada (7.16.1) antes de virar código.

### 3.1. `--source` e `--include` juntos anulam o filtro

| Variante | Arquivos medidos |
|---|---|
| `--source=src/fixture --include=recent.py,tiny.py` | **os 5 arquivos do projeto** |
| `--include=recent.py,tiny.py` | apenas `recent.py` |
| `--source=<um arquivo>` | nada: "No data to report" |

Passar as duas opções não é um erro: a ferramenta aceita, ignora a lista e mede
tudo. Uma execução assim pareceria restrita no relatório final e não estaria. O
roteiro usa uma **ou** outra, e o perfil da ferramenta registra isso no contrato
do filtro.

### 3.2. Um arquivo nunca importado some do relatório restrito

Com `--include`, um arquivo da janela que a suíte nunca importa simplesmente não
aparece no relatório. É o oposto do JaCoCo, que lista toda classe recebida.

Essa é exatamente a situação que a proposta prevê: o arquivo conta como zero
**depois** de validar conclusão, filtro, mapeamento e estrutura do relatório. A
constante `REPORT_OMITS_UNEXECUTED` existe desde a T07 para isso, e a T10 é o
primeiro caso em que ela é `True`; o denominador vem do inventário e o resultado
recebe `report_status = validated-zero`.

Foi essa diferença que justificou, na T09, deixar o `report_status` **fora** da
verificação cruzada: na fixture Python, o mesmo arquivo aparece como
`validated-zero` em uma janela restrita e teria outro status em um relatório
construído com `--source`, com contadores idênticos.

### 3.3. A execução de referência precisa das raízes

Com `--source=.` a ferramenta não desce para `src/`, porque essa pasta não é um
pacote, e os arquivos nunca importados desapareceriam do inventário — sem erro
nenhum. A referência recebe, então, as raízes de produção da unidade.

Isso obrigou a acrescentar **um campo** ao contrato do adaptador da T09:

```python
baseline_scope: Callable[[CoverageUnit], str | None]
```

O JaCoCo devolve `None` (o agente instrumenta tudo o que carrega) e o
`coverage.py` devolve as raízes, uma por linha. O fluxo escreve esse arquivo na
pasta da tentativa de referência e o passa no mesmo lugar do filtro. **Nada mais
do fluxo mudou**: os serviços da T09 rodaram a unidade Python sem alteração, o
que era a pergunta em aberto da T09.

---

## 4. A configuração congelada, e uma armadilha silenciosa

O `exp06` do estudo exploratório já tinha mostrado que a configuração do
repositório analisado muda o resultado (o `.coveragerc` do tornado omitia uma
pasta inteira e ligava ramos). Por isso a configuração do piloto vive **na
imagem** e é passada com `--rcfile` em todo comando: o repositório não pode
mudar o que conta como linha executável.

Ao escrever essa configuração, apareceu um defeito silencioso que vale registrar:

```ini
[report]
exclude_lines =
    # pragma: no cover      ← o '#' inicia um comentário do arquivo INI
```

O valor fica **vazio**, o que não restaura o padrão: desliga as exclusões. Na
fixture, `partial.py` passou de 4 para 6 instruções e `excluded_lines` veio
vazio. A correção é escrever o padrão com uma classe de caracteres:

```ini
exclude_lines =
    [#]\s*(pragma|PRAGMA)[:\s]?\s*(no|NO)\s*(cover|COVER)
```

Há dois testes para isso: um lê o arquivo de configuração e outro confere, na
execução real, que `partial.py` tem 4 instruções e duas linhas excluídas.

---

## 5. O adaptador, operação por operação

| Operação | O que faz no `coverage.py` |
|---|---|
| `read_evidence` | Lê os três artefatos declarados: relatório JSON, listagem dos arquivos medidos e relatório JUnit |
| `qualify` | Confere a versão que o relatório declara, verifica que toda a produção foi analisada e monta o inventário |
| `baseline_scope` | As raízes de produção da unidade, uma por linha |
| `probe_target` | O menor arquivo coberto da janela de 3 meses (função compartilhada com o JaCoCo) |
| `map_window` | Um arquivo é sua própria entidade; recusa caminho com `*`, `?`, `[` ou vírgula |
| `check_filter` | Compara byte a byte o filtro registrado com o do mapeamento |
| `mapping_rows` | Uma linha por arquivo, `native_entity` igual a `source_path` |
| `normalize` | Prova a restrição pela listagem de medidos, confere as exclusões e reconcilia com o inventário |

O ponto de maior rigor está na leitura do relatório: o adaptador recalcula sete
contadores a partir das listas de linhas e recusa o relatório se o `summary` não
bater. É a aplicação literal da exigência do plano de não inferir statement a
partir de nome de contador — aqui o `summary` existe, mas só é aceito como
confirmação.

A vírgula na lista de caracteres proibidos não é decorativa: o roteiro junta as
entradas com vírgula para montar a opção, então um caminho com vírgula
silenciosamente viraria dois padrões.

---

## 6. O que o fixture Python exercita

O repositório de teste tem as mesmas datas do Java, então produz as mesmas cinco
janelas (10, 6, 5, 4 e 3 arquivos). Cada arquivo existe por um motivo:

| Arquivo | Janela | Regra que exercita |
|---|---|---|
| `recent.py` | 3 | Menor arquivo coberto: alvo da prova restrita |
| `counter.py` | 3 | Classe com estado, coberta |
| `tiny.py` | 3 | Nunca importado: `validated-zero` na execução restrita |
| `outer.py` | 6 | Classe aninhada e closure — no Java seriam três classes, aqui é um arquivo |
| `partial.py` | 9 | Ramo parcial e bloco excluído pela configuração congelada |
| `helpers.py` | 12 | Duas funções, uma coberta |
| `old.py` | full | Módulo mais antigo, coberto |
| `uncovered.py` | full | Nunca importado |
| `shape.py` | full | `Protocol`: as linhas de classe e de método executam na importação, o corpo não |
| `__init__.py` | full | Zero instruções executáveis: `not-applicable` |
| `generated/stub.py` | — | Raiz excluída pelo perfil: nunca entra em janela, embora um teste o execute |

---

## 7. O que as execuções reais produziram

Sete contêineres, todos com saída 0, entre 3,4 s e 4,1 s:

| Janela | Arquivos | Instruções cobertas / analisadas | `validated-zero` | `not-applicable` |
|---|---|---|---|---|
| `full` | 10 | 33/41 | 2 | 1 |
| 12 | 6 | 26/30 | 1 | 0 |
| 9 | 5 | 23/26 | 1 | 0 |
| 6 | 4 | 20/22 | 1 | 0 |
| 3 | 3 | 10/12 | 1 | 0 |

A verificação cruzada da janela derivada contra cada execução restrita não
encontrou **nenhuma** diferença, nas quatro janelas.

Comparando com a fixture Java (10 arquivos, 24 linhas em `full`): os números
**não são comparáveis entre linguagens**, porque as unidades são diferentes —
linha com instrução no JaCoCo, instrução analisada no `coverage.py`. O piloto
compara janelas dentro de uma mesma unidade, nunca linguagens entre si.

---

## 8. Uma correção no executor de contêineres

A primeira execução da suíte Python falhou de um jeito pouco óbvio: nenhum teste
coletado e um erro no encerramento do pytest, em `tmpfile.truncate()`.

Duas medições explicaram o caso:

| Local | Arquivo temporário desvinculado | Arquivo comum |
|---|---|---|
| `/tmp` (sistema de arquivos somente leitura) | falha | falha |
| pasta montada do hospedeiro | **falha** (`No such file or directory`) | funciona |

Ou seja: com `--read-only` e sem pasta temporária gravável, uma suíte Python não
roda; e apontar o `TMPDIR` para uma pasta montada não resolve, porque o padrão
das bibliotecas padrão — criar e desvincular o arquivo imediatamente — falha
nessas montagens.

O executor passou a montar uma pasta temporária privada:

```text
--tmpfs /tmp:rw,nosuid,size=1g
```

Ela fica em memória, é descartada com o contêiner, não é compartilhada com nada e
é limitada, então não muda resultado nenhum; e sem ela a trilha Python seria
impossível. Há um teste de unidade que confere a opção e um de integração que
escreve em `/tmp` e continua sem conseguir escrever na raiz.

---

## 9. Testes

| Arquivo | Testes | O que cobre |
|---|---|---|
| `tests/test_coverage_py_adapter.py` | 30 | Leitura do relatório e das listagens, inventário, exclusões congeladas, filtros, normalização, zero validado, não aplicável, perfil e receita |
| `tests/test_coverage_py_integration.py` | 7 | Referência, sonda, cinco janelas, suíte completa em cada uma, restrição comprovada, verificação cruzada e retomada sem contêiner |

Os testes offline usam as saídas reais preservadas em
`tests/fixtures/python-coverage/native/`, que vieram das execuções em contêiner —
não há saída sintética fingindo ser da ferramenta.

---

## 10. Decisões tomadas

| Decisão | Alternativa | Por quê |
|---|---|---|
| Imagem com wheels fixadas por hash, inclusive transitivas | Fixar só as versões diretas | Mesmo rigor das somas de verificação dos jars da T07; o `requirements.txt` é o arquivo de dependências do ambiente no manifesto |
| Configuração congelada na imagem | Usar a do repositório | Um repositório não pode decidir o que conta como linha executável no experimento |
| `--include` na execução restrita e `--source` na referência | Uma opção só | Medido: juntas, a restrição é ignorada; e sem `--source` a referência perde arquivos |
| Entidade nativa é o arquivo | Módulo importável | O escopo das janelas é de arquivos, e o relatório é indexado por caminho |
| Recusar `*`, `?`, `[` e vírgula no caminho | Escapar | A ferramenta lê padrões e o roteiro junta com vírgula; um caminho assim viraria outro filtro |
| Descrever o formato nativo em um schema | Deixar sem | O campo do perfil é obrigatório e o formato precisa de referência estável; ele documenta, não valida |
| `pytest` como executor | `unittest` | Escreve relatório JUnit XML, que a trilha já lê; o pacote do piloto continua em `unittest` |

---

## 11. Como verificar

### 11.1. Testes automáticos

```bash
cd tools/temporal-analysis && python -m unittest tests.test_coverage_py_adapter -v
```

```bash
cd tools/temporal-analysis && python -m unittest tests.test_coverage_py_integration -v
```

O segundo precisa de Docker e Git; a primeira execução constrói a imagem
(baixa ~50 MB de wheels fixadas) e as seguintes reaproveitam o cache.

### 11.2. Verificação por mutação

A capacidade de detectar defeitos foi medida com 24 alterações deliberadas no
adaptador, no vocabulário compartilhado e no fluxo — todas detectadas. Duas só
morreram depois de corrigir um teste que aceitava a rejeição pela regra errada
(o mutante era barrado por outra verificação, com o mesmo código de erro) e de
remover uma verificação redundante do adaptador, que repetia o que a
reconciliação já fazia.

Entre as alterações testadas: aceitar relatório de outro formato ou sem ramos,
confiar no `summary` em vez de conferi-lo, deixar as linhas excluídas entrarem no
denominador, aceitar coleta fora do filtro, não comparar as exclusões da
execução, tratar arquivo nunca importado como erro em vez de zero validado,
ignorar as raízes da referência e parar de ler o elemento `<testsuites>` do
pytest.

Mutante em arquivo do próprio pacote exige `PYTHONDONTWRITEBYTECODE=1` e um
`PYTHONPYCACHEPREFIX` limpo.

---

## 12. Limitações e próximos passos

- O roteiro de execução conhece o layout da fixture (pacote em `src/`, suíte em
  `tests/`). O perfil do projeto real precisará do roteiro correspondente.
- Ramos são medidos sempre, porque a configuração congelada liga `branch`. Um
  projeto que não meça ramos daria denominador zero, e o registro fica vazio sem
  mudar o status do arquivo.
- A trilha de cobertura está fechada; as próximas tasks (T11 em diante) começam a
  trilha de mutação, que tem o primeiro adaptador de entidade não trivial.
- As duas ferramentas contam unidades diferentes; qualquer texto que compare
  Java com Python precisa dizer isso explicitamente.

---

## 13. Perguntas para a revisão

1. A configuração congelada liga ramos para as duas linguagens. Se algum
   candidato real tiver suíte que dependa de `# pragma: no branch` ou de
   exclusões próprias, o piloto aceita perder essas exclusões (elas são do
   repositório) ou o protocolo deve prever exceção documentada?
2. A pasta temporária privada no contêiner é uma mudança de isolamento em relação
   ao que a T05 documentou. Concorda com a justificativa, ou prefere registrá-la
   como desvio explícito na proposta?
3. O `coverage.py` omite arquivo nunca importado e o JaCoCo não. O relatório
   final deve destacar essa diferença por linguagem, já que ela muda o
   `report_status` de arquivos com os mesmos contadores?
