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
statements, mutantes e entidades ranqueadas serão os proxies determinísticos de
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
3. qualificar cobertura e mutação no snapshot geral;
4. ordenar os defeitos ativos e não descontinuados do mesmo projeto por:
   um arquivo de produção modificado, menos linhas de produção modificadas,
   menos testes acionadores e ID numérico do defeito;
5. qualificar os defeitos nessa ordem até a primeira aprovação completa de SFL;
6. selecionar a família somente após a aprovação das duas unidades.

Se uma etapa falhar, devem ser preservados comando, versões e logs. Uma pessoa
deve aprovar qualquer correção de ambiente antes de sua aplicação. É permitida
no máximo uma correção por etapa, e ela não pode mudar o código de produção, o
comportamento ou a suíte original de testes. Depois da falha final, o fluxo segue
para o próximo candidato. Se todos os candidatos de uma linguagem falharem, o
piloto para até uma alteração humana do protocolo.

### 3.3. Requisitos de qualificação

A unidade geral deve:

- compilar ou ser preparada no ambiente fixado;
- passar pela suíte original completa por meio do adaptador de cobertura;
- produzir cobertura legível por máquina;
- permitir um alvo determinístico de mutação e a seleção explícita de
  operadores;
- aplicar todos os cinco escopos como filtros reais da ferramenta.

O defeito de benchmark deve:

- reproduzir o comportamento esperado na revisão defeituosa;
- executar a suíte completa fornecida pelo benchmark;
- registrar os IDs exatos dos testes que falham e passam;
- confirmar o comportamento esperado na revisão corrigida;
- produzir o espectro exigido pelo coletor declarado;
- mapear o patch de produção para linhas executáveis usadas como local conhecido
  do defeito, ou `ground truth`;
- aplicar todos os cinco escopos como filtros reais.

Jaguar é o coletor obrigatório para Java e CharmFL para Python. Se a ferramenta
declarada não produzir o espectro exigido, o defeito falha na qualificação.
Os mesmos testes congelados são usados nas cinco janelas.

### 3.4. Mutação Python

A ferramenta de mutação Python é resolvida integralmente no `preflight`:

1. testar MutPy;
2. se qualquer requisito obrigatório falhar, testar Cosmic Ray;
3. se qualquer requisito obrigatório falhar, testar mutmut;
4. aceitar a primeira ferramenta que cumprir todo o contrato;
5. bloquear a trilha se as três falharem.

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

Somente `committer_date` em UTC participa do cálculo. `author_date` nunca é
armazenado nem usado. O percurso não pode parar antecipadamente porque as datas
dos commits podem não ser monotônicas.

Renomeações preservam a linhagem do caminho até o arquivo da âncora. Uma cópia
inicia uma nova linhagem no commit da cópia. Arquivos removidos da árvore da
âncora não entram no escopo.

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

Os escopos restritos não podem ser vazios nem produzir cinco condições
indistinguíveis. O filtro temporal seleciona arquivos de produção, sem reescrever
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

Um arquivo elegível omitido pelo relatório pode receber contadores cobertos
iguais a zero somente quando a ferramenta terminar com sucesso, o filtro e o
mapeamento forem válidos, o relatório for estruturalmente válido e a versão
fixada da ferramenta puder omitir entidades nunca executadas. Entidades
inesperadas, mapeamentos ambíguos e divergências de denominadores invalidam a
condição.

Para statements:

```text
missed_statements = eligible_statements - covered_statements
statement_coverage = covered_statements / eligible_statements
```

O denominador agregado de statements deve ser positivo. Branches são
preservados quando a ferramenta os fornecer, mas não são obrigatórios para
aprovar o piloto.

### 5.2. Mutação

PIT é usado em Java. Em Python, usa-se a primeira ferramenta aprovada entre
MutPy, Cosmic Ray e mutmut.

O piloto usa uma única estratégia: uma fatia limitada de produção. O alvo é
selecionado durante a preparação pelo seguinte algoritmo:

1. considerar arquivos de produção presentes em `full`;
2. manter apenas arquivos cobertos e com oportunidade para um operador
   permitido;
3. agrupar cada arquivo pela primeira janela em que aparece;
4. exigir um arquivo presente em 3 meses;
5. exigir um arquivo ausente em 3 meses, para diferenciar ao menos duas janelas;
6. ordenar os caminhos lexicograficamente;
7. escolher o menor caminho do grupo de 3 meses;
8. escolher o menor caminho do grupo mais antigo não vazio;
9. acrescentar, em ordem lexical, apenas os arquivos necessários para que cada
   família de operadores suportada tenha uma oportunidade;
10. parar assim que os requisitos forem satisfeitos;
11. rejeitar a família se o alvo não puder ser construído.

Todos os operadores nativos declarados das famílias permitidas e todos os
mutantes elegíveis do alvo são executados. Não há quantidade fixa, percentual
ou amostragem de mutantes.

Cada mutante preserva caminho, linha, operador nativo, família de operador,
chave nativa e status nativo. Esses campos formam sua identidade estrutural para
comparação entre janelas. Os status canônicos são `killed`,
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

As linhas executáveis do resultado `full` formam o universo fixo. Entidades
fora de uma janela continuam no dataset, marcadas como fora do escopo e sem
contagens, score ou posição. Uma linha alterada pelo patch corrigido define o
`ground truth`. Se nenhuma linha executável do patch puder ser mapeada, o
defeito falha na qualificação.

Scores iguais recebem `competition rank`, por exemplo `1, 1, 3`. A ordenação
por caminho e linha serve apenas para serialização e não desfaz empates. Top-5,
Top-10, Top-20 e Top-30 incluem todo grupo empatado que cruza o limite.

O EXAM usa denominador fixo:

```text
EXAM = melhor posição do ground truth / quantidade de entidades ranqueáveis em full
```

Para cada Top-n, TP, FP, TN e FN são calculados no universo `full`. O ground
truth define os positivos reais; uma entidade em escopo com posição menor ou
igual a n define um positivo previsto. Um ground truth fora do escopo é falso
negativo. Precisão, recall e F1 com denominador zero ficam não aplicáveis, nunca
recebem zero arbitrário.

---

## 6. Métricas mantidas

| Trilha | Métricas do piloto |
|---|---|
| Cobertura | Arquivos e linhas no escopo; statements elegíveis, cobertos e não cobertos; cobertura de statements; branches quando disponíveis |
| Mutação | Gerados, mortos, sobreviventes, sem cobertura, timeout, inválidos e erro; numerador, denominador e score bruto |
| SFL | Ochiai, Tarantula e Jaccard; posição do ground truth; Top-5, Top-10, Top-20 e Top-30; EXAM; TP, FP, TN, FN, precisão, recall e F1 |
| Custo | Duração descritiva; statements processados; mutantes executados; entidades ranqueadas |

As métricas são avaliadas por linguagem e trilha. O piloto não define margem de
qualidade nem percentual mínimo de redução.

---

## 7. Validação e decisão final

### 7.1. Integridade obrigatória

Devem ser validados:

- conteúdo e estrutura do manifesto;
- identidade dos snapshots, benchmarks, imagens e ferramentas;
- ausência de `author_date`;
- aninhamento das janelas;
- completude dos mapeamentos e uso do arquivo de filtro registrado na condição;
- inexistência de arquivos de produção fora do escopo;
- fórmulas, denominadores, enums, chaves e ordenação dos oito CSVs;
- rastreabilidade de cada linha de resultado até a condição, tentativa e
  artefato nativo preservado;
- uma execução OCI sem privilégios e sem rede para cada condição;
- completude das cinco janelas nas seis combinações de linguagem e trilha.

### 7.2. Verificação cruzada

Após validar as cinco execuções reais de uma trilha, as quatro janelas
restritas são derivadas do resultado `full` apenas para comparação.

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
fluxo até decisão humana.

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
referências entre os arquivos e pela política de não sobrescrita. Permanecem
apenas identificadores externos necessários para reproduzir o ambiente: SHAs Git
dos commits e digests das imagens OCI. Essa simplificação não oferece detecção
criptográfica de alterações manuais nos artefatos depois de produzidos.
