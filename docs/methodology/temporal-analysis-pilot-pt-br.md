# Proposta do Piloto de Análise Temporal

## 1. Pergunta e objetivo do piloto

Este documento define um piloto mínimo para responder à seguinte pergunta:

> É possível selecionar as unidades, criar os escopos temporais, aplicar esses
> escopos às ferramentas, executar as seis combinações de linguagem e trilha,
> normalizar os resultados e validar sua rastreabilidade de ponta a ponta?

O piloto valida o método e a integração entre repositórios, ferramentas e
resultados. Ele não confirma a hipótese da pesquisa nem antecipa a
infraestrutura do experimento principal.

O fluxo será considerado validado somente se executar cobertura, mutação e
localização de falhas baseada em espectro (SFL) em Java e Python, com filtros
temporais reais, resultados rastreáveis e regras objetivas de validação.

A implementação será incremental: primeiro um fluxo completo pequeno para
verificar os contratos, depois sua extensão às seis combinações e cinco janelas.
Essas entregas intermediárias não reduzem o escopo de aceite do piloto. As tasks,
suas dependências e critérios de aceite estão no
[plano de implementação](temporal-analysis-implementation-plan-pt-br.md#10-tasks-de-implementação).

---

## 2. Escopo e limites

O piloto inclui:

- uma família de repositório Java e uma Python;
- dois snapshots gerais, usados para cobertura e mutação;
- dois defeitos de benchmark, usados para SFL;
- as janelas `full`, 3, 6, 9 e 12 meses;
- 30 condições reais de execução;
- execução isolada em contêineres OCI sem privilégios;
- preservação dos artefatos nativos e de seus caminhos de origem;
- normalização em oito datasets CSV;
- verificações cruzadas entre cada execução restrita e o resultado derivado de
  `full`;
- uma decisão final de `go` ou `no-go`.

O piloto não inclui:

- confirmação ou rejeição da hipótese de pesquisa;
- escolha da janela temporal ideal;
- margens de perda de qualidade ou redução mínima de carga de trabalho;
- inferência estatística ou repetições para medir variabilidade;
- comparação agregada entre Java e Python;
- ajuste do score de mutação por mutantes equivalentes;
- escolha automática de janela;
- execução em lote sobre o corpus principal;
- execução concorrente, scheduler, banco de dados ou workers distribuídos;
- medição obrigatória de CPU ou memória;
- dashboard ou publicação dos resultados.

A duração será registrada apenas como informação descritiva. As contagens de
linhas executáveis, mutantes e entidades ranqueadas serão os proxies determinísticos de
custo.

---

## 3. Unidades e seleção determinística

### 3.1. Unidades experimentais

O piloto usa duas famílias de repositórios e quatro unidades:

| Linguagem | Unidade geral | Unidade de benchmark | Trilhas |
|---|---|---|---|
| Java | Snapshot congelado do repositório selecionado | Defeito do Defects4J pertencente ao mesmo repositório | Cobertura e mutação no snapshot; SFL no defeito |
| Python | Snapshot congelado do repositório selecionado | Defeito do BugsInPy pertencente ao mesmo repositório | Cobertura e mutação no snapshot; SFL no defeito |

Uma família só pode ser selecionada quando a unidade geral e um defeito de
benchmark da mesma família passarem pela verificação inicial, denominada
`preflight`.

As quatro unidades produzem 30 condições reais, executadas sequencialmente:

```text
2 unidades gerais x 2 trilhas x 5 janelas = 20 condições
2 defeitos de benchmark x 1 trilha x 5 janelas = 10 condições
```

Cada condição corresponde a uma unidade, trilha, ferramenta, janela e
configuração congelada. Ela recebe um ID legível formado por linguagem, papel da
unidade, trilha, ferramenta e janela. Uma execução é identificada por esse ID e
pelo número da tentativa, `1` ou `2`; não são calculados IDs criptográficos.

### 3.2. Filas de candidatos

As filas são processadas na ordem crescente de posição:

| Posição | Família Java | Repositório | Benchmark |
|---:|---|---|---|
| 1 | `Csv` | `apache/commons-csv` | Defects4J |
| 2 | `Jsoup` | `jhy/jsoup` | Defects4J |
| 3 | `Codec` | `apache/commons-codec` | Defects4J |

| Posição | Família Python | Repositório | Benchmark |
|---:|---|---|---|
| 1 | `tornado` | `tornadoweb/tornado` | BugsInPy |
| 2 | `luigi` | `spotify/luigi` | BugsInPy |
| 3 | `scrapy` | `scrapy/scrapy` | BugsInPy |

A ordem não pode ser pulada, alterada ou ampliada automaticamente. O primeiro
candidato de cada linguagem cuja unidade geral e cujo defeito passarem por toda
a qualificação será selecionado.

Para cada candidato:

1. revalidar idade, atividade, linguagem, testes, build e participação no
   benchmark;
2. resolver o SHA completo do topo da branch padrão no início do `preflight`;
3. inventariar produção e testes, minerar o histórico, construir os cinco
   escopos e qualificar cobertura e mutação no snapshot geral;
4. ordenar os defeitos ativos e não descontinuados do mesmo projeto pela tupla:
   prioridade `0` para exatamente um arquivo de produção modificado e `1` nos
   demais casos; total de linhas de produção adicionadas mais removidas;
   quantidade de testes acionadores; ID numérico do defeito;
5. qualificar os defeitos nessa ordem até a primeira aprovação completa de SFL;
6. verificar o histórico, os cinco escopos e o mapeamento do defeito;
7. selecionar a família somente após a aprovação das duas unidades, incluindo
   a viabilidade do alvo de mutação e dos filtros de todas as janelas.

O `preflight` usa as mesmas funções de mineração, inventário, seleção de alvo e
mapeamento que serão usadas pelo restante do fluxo. Ele preserva seus resultados
por candidato. `prepare` valida e consolida os resultados do candidato aprovado;
não descobre requisitos novos nem seleciona outro alvo ou família. Uma divergência
nessa consolidação é erro de integridade, não motivo para escolher silenciosamente
outro candidato.

Qualificação de capacidade e execução experimental possuem finalidades distintas.
O `preflight` executa o baseline completo necessário de cobertura e SFL e provas
pequenas de filtragem e mutação, descritas no plano. Ele verifica estaticamente os
cinco mapeamentos, mas não executa antecipadamente a matriz de 30 condições.
As provas ficam em `raw/preflight/`, separadas das condições oficiais. `run`
executa cada condição oficial uma vez, salvo a repetição técnica permitida.
Portanto, há invocações de qualificação adicionais às 30 condições. Retomar um
comando não repete uma prova de qualificação que já terminou validamente.

Se uma etapa falhar, devem ser preservados comando, versões e logs. Uma pessoa
deve aprovar qualquer correção de ambiente antes de sua aplicação. É permitida
no máximo uma correção por etapa, e ela não pode mudar o código de produção, o
comportamento ou a suíte original de testes. Depois da falha final de um defeito,
tenta-se o próximo defeito ordenado; depois da falha da unidade geral ou do
esgotamento dos defeitos, tenta-se a próxima família. Se todos os candidatos de
uma linguagem falharem, o piloto para até uma alteração humana do protocolo.

### 3.3. Requisitos de qualificação

A unidade geral deve:

- compilar ou ser preparada no ambiente fixado;
- passar pela suíte original completa por meio do adaptador de cobertura;
- produzir cobertura legível por máquina;
- permitir um alvo determinístico de mutação e a seleção explícita de
  operadores;
- materializar filtros reais para os cinco escopos e comprovar a restrição em
  uma prova pequena, conforme o contrato do adaptador.

O defeito de benchmark deve:

- reproduzir o comportamento esperado na revisão defeituosa;
- executar a suíte completa fornecida pelo benchmark;
- registrar os IDs exatos dos testes que falham e passam;
- confirmar o comportamento esperado na revisão corrigida;
- produzir o espectro exigido pelo coletor declarado;
- mapear o patch de produção para linhas executáveis usadas como local conhecido
  do defeito, ou `ground truth`;
- materializar os cinco filtros reais e comprovar a restrição em uma prova
  pequena; as cinco execuções oficiais serão verificadas em `run` e `report`.

Jaguar é o coletor obrigatório para Java e CharmFL para Python. Se a ferramenta
declarada não produzir o espectro exigido, o defeito falha na qualificação.
Os mesmos testes congelados são usados nas cinco janelas.

### 3.4. Mutação Python

A ferramenta de mutação Python é resolvida integralmente no `preflight`:

1. testar MutPy;
2. se qualquer requisito obrigatório falhar, testar Cosmic Ray;
3. se qualquer requisito obrigatório falhar, testar mutmut;
4. aceitar a primeira ferramenta que cumprir todo o contrato;
5. reprovar a unidade geral e avançar para a próxima família se as três falharem;
   bloquear a trilha somente após esgotar a fila da linguagem.

O contrato exige instalação, análise sintática, execução do pytest, seleção
explícita de operadores e alvo, filtro sem arquivos de produção não relacionados,
execução completa e resultado determinístico por mutante com caminho, linha,
operador e status. Não se misturam resultados de ferramentas diferentes.

---

## 4. Janelas temporais e escopo das ferramentas

### 4.1. Histórico e datas

Para cada unidade, o histórico alcançável a partir da âncora é percorrido pelo
primeiro pai até o commit raiz. Commits comuns são comparados com seu único pai,
merges com o primeiro pai e o commit raiz com a árvore vazia. Um histórico
shallow ou com pai ausente é rejeitado.

Somente `committer_date` em UTC participa do cálculo. `author_date` não é
armazenado nos dados próprios do piloto nem usado na seleção; metadados Git
originais permanecem nos clones preservados. O percurso não pode parar antecipadamente porque as datas
dos commits podem não ser monotônicas.

Renomeações preservam a linhagem do caminho até o arquivo da âncora. Uma cópia
inicia uma nova linhagem no commit da cópia. Arquivos removidos da árvore da
âncora não entram no escopo.

Produção é o conjunto de arquivos rastreados `.java` ou `.py` incluídos pelas
raízes e exclusões explícitas do perfil do projeto. Testes, dependências
vendorizadas e arquivos gerados ficam fora. Uma modificação elegível é adição,
alteração de conteúdo ou renomeação de arquivo dessa linhagem; mudança apenas de
permissão não conta. Usar Git com detecção de renomeação/cópia a 50%, incluindo
fontes de cópia não modificadas, e registrar versão e opções. Empate de origem
ou proveniência não demonstrável reprova o candidato, sem escolher uma origem
arbitrariamente. PyDriller pode coordenar a leitura, mas deve preservar essas
regras e a evidência do diff contra o primeiro pai.

Para Python, uma pré-análise nativa do coverage.py na versão fixada pode provar,
antes da construção final dos escopos, que um arquivo candidato possui zero
linhas executáveis. Somente nesse caso o caminho pode ser acrescentado às
exclusões explícitas do perfil. A decisão usa exclusivamente a união nativa de
linhas executadas e ausentes, não o resultado coberto da suíte, e preserva o
relatório de análise, a lista candidata anterior e a exclusão resultante. Uma
omissão no relatório ou qualquer divergência de caminho reprova essa exclusão.
Depois da decisão, os escopos Git são reconstruídos com o perfil final; a regra
não remove arquivos por convenção de nome nem cria dependência da cobertura
observada durante as condições experimentais.

Para cada arquivo e janela, a evidência é o commit elegível de menor distância
ao longo do primeiro pai que satisfaça as datas daquela janela. Para `full`,
usar a modificação elegível de menor distância, sem cutoff. A linhagem é
percorrida por completo mesmo que a evidência já tenha sido encontrada.

### 4.2. Construção das janelas

Todas as janelas usam o mesmo SHA, dependências e suíte de testes:

- `full`: todos os arquivos de produção elegíveis na âncora;
- 3, 6, 9 e 12 meses: arquivos com modificação elegível entre o cutoff e a
  âncora, inclusive.

O cutoff é obtido subtraindo meses de calendário da `committer_date` âncora. Se
o dia não existir no mês de destino, usa-se o último dia desse mês, mantendo
horário e UTC.

Antes de executar ferramentas, validar:

```text
3 meses ⊆ 6 meses ⊆ 9 meses ⊆ 12 meses ⊆ full
```

Os escopos restritos não podem ser vazios. Deve existir ao menos uma janela
restrita cujo conjunto de arquivos seja subconjunto próprio de `full`; janelas
restritas iguais entre si são permitidas. Em mutação, a mesma regra se aplica à
interseção com o alvo fixo. O filtro temporal seleciona arquivos de produção, sem reescrever
nem excluir fisicamente o código-fonte.

### 4.3. Mapeamento controlado

O arquivo de produção é a unidade canônica do escopo. Esta é a opção B do
protocolo: como as ferramentas usam
classes, módulos, métodos ou linhas, cada adaptador traduz o escopo para
entidades nativas por um mapeamento controlado.

Por exemplo, `src/main/java/A.java` pode mapear para `A.class` e suas classes
internas, desde que cada classe seja rastreável somente a esse arquivo. Um
módulo Python pode mapear diretamente ao caminho `.py`. Expansões de pacote que
incluam um arquivo de produção fora do escopo são rejeitadas.

Para cada condição:

- todo arquivo aplicável deve mapear para pelo menos uma entidade nativa;
- toda entidade deve retornar sem ambiguidade a um arquivo selecionado;
- a configuração exata do filtro deve ser materializada antes da execução;
- o adaptador deve usar esse mesmo arquivo, sem regenerá-lo;
- as entidades observadas no relatório devem ser reconciliadas com o mapeamento.

Resultados derivados de `full` nunca substituem uma execução restrita real.

Em cobertura e SFL, o filtro restringe instrumentação/coleta; em mutação,
restringe a geração e execução dos mutantes. Filtrar apenas a apresentação do
relatório não comprova a restrição. A configuração do relatório também deve
respeitar o escopo para permitir a reconciliação. O restante do programa continua
disponível e pode executar normalmente como dependência dos testes.

---

## 5. Protocolos das trilhas

### 5.1. Cobertura

JaCoCo é usado em Java e coverage.py em Python. Para cada snapshot geral e
janela:

1. aplicar o mapeamento e o filtro congelados;
2. executar a suíte original completa;
3. preservar relatório e logs nativos;
4. reconciliar o relatório com um inventário prévio dos arquivos elegíveis;
5. normalizar uma linha por arquivo.

A unidade de cobertura é a linha executável do arquivo-fonte. Em JaCoCo, uma
linha com ao menos uma instrução executada conta como coberta, inclusive quando
a cobertura da linha for parcial; classes devem conter informação de depuração.
O denominador e os números de linha vêm da análise nativa. Em coverage.py,
usar as linhas executáveis, executadas e ausentes reconhecidas pela ferramenta,
com exclusões congeladas. Não converter instruções de bytecode em statements.

Cada par `(source_path, line_number)` é contado uma única vez. Para Java, usar
o agregado nativo por arquivo ou a união dos conjuntos de linhas, nunca somar
contadores das classes internas. O inventário inclui números de linhas elegíveis
e cobertas do baseline, permitindo verificar oportunidades de mutação. O CSV
público continua agregado por arquivo; o detalhe por linha permanece interno.
As semânticas por linguagem ficam registradas no resumo, sem comparação
agregada entre ecossistemas.

Referências: [contadores do JaCoCo](https://www.jacoco.org/jacoco/trunk/doc/counters.html)
e [funcionamento do coverage.py](https://coverage.readthedocs.io/en/latest/howitworks.html).

Um arquivo elegível omitido pelo relatório pode receber contadores cobertos
iguais a zero somente quando a ferramenta terminar com sucesso, o filtro e o
mapeamento forem válidos, o relatório for estruturalmente válido e a versão
fixada da ferramenta puder omitir entidades nunca executadas. Entidades
inesperadas, mapeamentos ambíguos e divergências de denominadores invalidam a
condição.

Para linhas executáveis:

```text
missed_lines = eligible_lines - covered_lines
line_coverage = covered_lines / eligible_lines
```

O denominador agregado de linhas executáveis deve ser positivo. Branches são
preservados quando a ferramenta os fornecer, mas não são obrigatórios para
aprovar o piloto.

### 5.2. Mutação

PIT é usado em Java. Em Python, usa-se a primeira ferramenta aprovada entre
MutPy, Cosmic Ray e mutmut.

O piloto usa uma única estratégia: uma fatia limitada de produção. O alvo é
selecionado durante a qualificação e consolidado em `prepare`.

O conjunto de operadores contém **todas as famílias nativas da ferramenta
selecionada**, e todos os operadores nativos dessas famílias disponíveis na
versão fixada. Enumerar e congelar esse catálogo antes da execução; não usar
implicitamente o conjunto padrão da ferramenta. `operator_family` preserva a
taxonomia nativa e não presume equivalência entre ferramentas ou linguagens.
Quando a ferramenta não agrupar operadores em famílias, cada operador constitui
uma família identificada pelo seu próprio nome nativo.

Uma família sem oportunidade em linha coberta no snapshot fica registrada como
`not-applicable`, com motivo e evidência da enumeração. Ela permanece no catálogo
e na configuração, mas não obriga acrescentar arquivo ao alvo. Deve haver ao
menos uma oportunidade coberta no grupo de 3 meses e outra fora desse grupo.

Seleção do alvo:

1. considerar arquivos de produção presentes em `full`;
2. manter apenas arquivos cobertos e com oportunidade para um operador
   permitido;
3. agrupar cada arquivo pela primeira janela em que aparece, na ordem
   `3,6,9,12,full`; `full` é o grupo de arquivos ausentes em 12 meses;
4. exigir um arquivo presente em 3 meses;
5. exigir um arquivo ausente em 3 meses, para diferenciar ao menos duas janelas;
6. ordenar os caminhos lexicograficamente;
7. escolher o menor caminho do grupo de 3 meses;
8. escolher o menor caminho do grupo mais antigo não vazio;
9. acrescentar, em ordem lexical, apenas arquivos que cubram alguma família ainda
   sem oportunidade no alvo, até representar todas as famílias que possuem
   oportunidade em linha coberta no snapshot;
10. parar assim que os requisitos forem satisfeitos;
11. rejeitar a família se o alvo não puder ser construído.

Todos os operadores nativos declarados das famílias permitidas e todos os
mutantes elegíveis do alvo são executados. Não há quantidade fixa, percentual
ou amostragem de mutantes.

Para a janela `w`, o escopo efetivo é `alvo_fixo ∩ arquivos(w)`; em `full`, é
todo o alvo fixo. Arquivos da janela fora do alvo são `not-applicable` para
mutação. Uma oportunidade é uma transformação elegível identificada pelo
enumerador nativo, com arquivo, linha, operador e identidade estrutural; uma
heurística baseada somente no texto do arquivo não é suficiente. O perfil deve
comprovar enumeração sem executar os testes de cada mutante; quando isso não for
possível, a ferramenta falha no contrato. Para selecionar o alvo, considerar
somente oportunidades em linhas cobertas pelo baseline congelado.

A fatia limita arquivos, mas não garante uma duração máxima pequena. Executar
todos os mutantes elegíveis da fatia, inclusive os não cobertos que a ferramenta
enumerar. Distinguir timeout por mutante, normalizado como `timeout`, de timeout
do comando inteiro, que impede sua conclusão e gera `failed-technical`.

Cada mutante preserva caminho, linha, operador nativo, família de operador,
chave nativa e status nativo. Sua identidade entre janelas é `(language,
anchor_sha, source_path, line_number, operator_native, native_mutant_key)`;
status, janela e tentativa nunca participam dela. O status é comparado após
identificar o mesmo mutante. Os status canônicos são `killed`,
`survived`, `uncovered`, `timeout`, `invalid`, `error` e `excluded`. Status
nativos desconhecidos invalidam o resultado.

O score bruto é:

```text
score_numerator = killed
score_denominator = killed + survived + uncovered
mutation_score = score_numerator / score_denominator
```

`timeout`, `invalid`, `error` e `excluded` são relatados, mas ficam fora do
denominador. Denominador zero invalida a condição. Não há revisão nem ajuste por
mutantes equivalentes.

### 5.3. Localização de falhas baseada em espectro

Jaguar coleta o espectro Java e CharmFL coleta o espectro Python. Uma
calculadora compartilhada aplica Ochiai, Tarantula e Jaccard sobre as contagens:

- `ef`: testes que falham e cobrem a entidade;
- `ep`: testes que passam e cobrem a entidade;
- `nf`: testes que falham e não cobrem a entidade;
- `np`: testes que passam e não cobrem a entidade.

```text
Ochiai = ef / sqrt((ef + nf) * (ef + ep))
Tarantula = (ef / (ef + nf)) /
            ((ef / (ef + nf)) + (ep / (ep + np)))
Jaccard = ef / (ef + ep + nf)
```

Uma entidade não coberta recebe score zero. Outro denominador inválido bloqueia
a condição.

As linhas executáveis do resultado `full`, incluindo as não cobertas, formam
o universo fixo. Todas são ranqueáveis; uma linha em escopo com score zero
continua no ranking. Entidades fora de uma janela continuam no dataset,
marcadas como fora do escopo e sem contagens, score ou posição.

O `ground truth` é o conjunto de todas as linhas executáveis removidas ou
substituídas do lado defeituoso do diff de produção entre revisão defeituosa e
corrigida. Usar os números e caminhos da revisão defeituosa, sem linhas de
contexto e sem linhas de testes. Adições puras não recebem uma linha vizinha
inventada: se não restar nenhuma linha executável do lado defeituoso, rejeitar
esse defeito e avançar na fila. Mudanças com mapeamento ambíguo também reprovam.

A âncora temporal do benchmark é o commit upstream defeituoso indicado e
verificado pelo adaptador. Preservar o SHA corrigido, a revisão do benchmark e
a relação entre checkout e upstream. Os arquivos de produção executados devem
coincidir com os arquivos dessa âncora; adaptações oficiais de testes/build do
benchmark são registradas separadamente. Sem histórico completo ou essa
correspondência de produção, o defeito não é qualificado.

Congelar os IDs coletados dos casos de teste, incluindo parâmetros, e sua
classificação `passed`, `failed` ou `skipped`. Executar toda a suíte; casos
`skipped` permanecem registrados, mas não entram nas contagens. Erro de coleta,
preparação ou teardown reprova a qualificação. Deve existir ao menos um teste
aprovado e um reprovado na revisão defeituosa. Nas cinco janelas, exigir os
mesmos IDs e classificações. Na corrigida, exigir aprovação dos casos executados
e os mesmos skips documentados; nenhuma nova falha é aceita.

Scores iguais recebem `competition rank`, por exemplo `1, 1, 3`. A ordenação
por caminho e linha serve apenas para serialização e não desfaz empates. Top-5,
Top-10, Top-20 e Top-30 incluem todo grupo empatado que cruza o limite.

O valor canônico do score é calculado com precisão decimal de 40 dígitos e
arredondado por half-even a 12 casas antes da comparação e do ranking. Assim,
empates e cross-checks usam a mesma precisão que o CSV persistido.

O EXAM usa denominador fixo:

```text
EXAM = melhor posição do ground truth / quantidade de entidades ranqueáveis em full
```

Se nenhuma entidade de ground truth estiver em escopo, posição e EXAM do resumo
são não aplicáveis e todos os indicadores de localização Top-n são falsos;
essas entidades continuam como falsos negativos na matriz de confusão.

Para cada Top-n, TP, FP, TN e FN são calculados no universo `full`. O ground
truth define os positivos reais; uma entidade em escopo com posição menor ou
igual a n define um positivo previsto. Um ground truth fora do escopo é falso
negativo. Precisão, recall e F1 com denominador zero ficam não aplicáveis, nunca
recebem zero arbitrário.

---

## 6. Métricas mantidas

| Trilha | Métricas do piloto |
|---|---|
| Cobertura | Arquivos e linhas no escopo; linhas executáveis elegíveis, cobertas e não cobertas; cobertura por linhas; branches quando disponíveis |
| Mutação | Gerados, mortos, sobreviventes, sem cobertura, timeout, inválidos e erro; numerador, denominador e score bruto |
| SFL | Ochiai, Tarantula e Jaccard; posição do ground truth; Top-5, Top-10, Top-20 e Top-30; EXAM; TP, FP, TN, FN, precisão, recall e F1 |
| Custo | Duração descritiva; linhas executáveis no escopo; mutantes gerados e executados quando comprováveis; entidades ranqueadas |

As métricas são avaliadas por linguagem e trilha. O piloto não define margem de
qualidade nem percentual mínimo de redução.

---

## 7. Validação e decisão final

### 7.1. Integridade obrigatória

Devem ser validados:

- conteúdo e estrutura do manifesto;
- identidade dos snapshots, benchmarks, imagens e ferramentas;
- ausência de `author_date` nos dados próprios do piloto;
- aninhamento das janelas;
- completude dos mapeamentos e uso do arquivo de filtro registrado na condição;
- inexistência de arquivos de produção fora do escopo;
- fórmulas, denominadores, enums, chaves e ordenação dos oito CSVs;
- rastreabilidade de cada linha de resultado até a condição, tentativa e
  artefato nativo preservado;
- uma execução OCI sem privilégios e sem rede para cada condição;
- completude das cinco janelas nas seis combinações de linguagem e trilha.

### 7.2. Verificação cruzada

Para cada par válido de execução real (`full`, janela restrita), derivar a
janela de `full` apenas para comparação. A validação da trilha exige seus quatro
cross-checks, mesmo que um relatório parcial consiga verificar apenas alguns.

Cobertura exige igualdade de:

- conjunto de arquivos;
- contadores elegíveis, cobertos e não cobertos por arquivo;
- percentuais recalculados.

Mutação exige igualdade de:

- conjunto de identidades estruturais de mutantes pertencentes ao escopo;
- arquivo, linha, operador e chave nativa por identidade;
- status canônico por identidade.

SFL exige igualdade de:

- `ef`, `ep`, `nf` e `np` por entidade;
- scores canônicos;
- ranking recalculado no escopo;
- Top-n e EXAM.

Qualquer diferença invalida a condição. Uma exceção exige análise humana,
alteração formal do protocolo e nova execução afetada.

### 7.3. Tentativa e falha

O primeiro resultado válido é o oficial. Uma única repetição é permitida quando
a primeira tentativa falhar por infraestrutura, interrupção da ferramenta ou
timeout. Uma segunda falha técnica bloqueia a condição. Resultado desfavorável
ou válido não pode ser repetido para obter outro resultado. Uma anomalia para o
fluxo até decisão humana. A primeira falha técnica para a execução; a repetição
é solicitada explicitamente pelo operador, nunca automática. Mudança de
configuração após o bloqueio exige uma nova raiz de piloto e nova qualificação;
não reutilizar tentativas oficiais sob condições alteradas.

### 7.4. `go` e `no-go`

As seis trilhas obrigatórias são:

```text
Java   + cobertura
Python + cobertura
Java   + mutação
Python + mutação
Java   + SFL
Python + SFL
```

Uma trilha é `validated` quando suas cinco condições, mapeamentos, artefatos,
normalizações, verificações cruzadas e regras de integridade são válidos.
Ela é `blocked` quando os caminhos previstos de qualificação ou execução forem
esgotados, e `invalid` quando evidência obrigatória não puder ser validada.

O experimento principal recebe `go` somente quando as 30 condições e as seis
trilhas forem `validated` e a decisão final for confirmada por uma pessoa.
Qualquer condição ou trilha ausente, `blocked` ou `invalid` impõe `no-go`.
Remover uma linguagem ou trilha não transforma o resultado em `go`; isso exige
uma alteração formal da pesquisa.

O relatório deve poder ser emitido em qualquer etapa, inclusive sem manifesto
final ou sem resultados oficiais. Ele mostra a etapa alcançada, evidência
disponível, condições não executadas e o motivo do `no-go`. Ausência de dados não
é contagem zero nem aprovação. Se todas as regras técnicas passarem mas faltar
a confirmação humana, registrar `technical_readiness=true` e `no-go` por
`human-confirmation-pending`. A confirmação libera somente o `go` já sustentado
pelas evidências; ela não dispensa regras inválidas.

---

## 8. Limitações

O piloto usa apenas uma família por linguagem e um defeito de benchmark por
família. Portanto, seus valores de cobertura, mutação, SFL e duração não são
representativos do corpus principal nem permitem comparar ecossistemas.

Uma execução por condição verifica integração e rastreabilidade, mas não mede
variabilidade de tempo. A fatia de mutação limita o custo e não representa todo
o repositório. O score bruto pode incluir mutantes equivalentes. Os cutoffs
Top-n e as fórmulas de SFL validam os cálculos, mas dois defeitos não demonstram
efetividade geral.

O resultado do piloto autoriza apenas a continuidade do método validado. As
margens do experimento principal, repetições, escala do corpus, automação da
janela e infraestrutura de execução em lote devem ser definidas depois do
`go`.

Para manter a implementação mínima, os manifestos são armazenados em JSON e o
piloto não calcula hashes próprios para manifestos, CSVs, filtros, inventários,
mapeamentos ou resultados. A integridade é verificada pela estrutura, pelas
referências entre os arquivos e pela política de não sobrescrever fontes de
evidência. CSVs consolidados e resumo podem ser reconstruídos dessas fontes,
como definido no plano. Permanecem
apenas identificadores externos necessários para reproduzir o ambiente: SHAs Git
dos commits e digests das imagens OCI. Essa simplificação não oferece detecção
criptográfica de alterações manuais nos artefatos depois de produzidos.
