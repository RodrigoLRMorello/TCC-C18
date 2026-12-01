# Validação do procedimento de localização de falhas baseada em espectro com um defeito do BugsInPy

> Texto em registro de monografia, redigido a partir da sessão de 2026-10-03. Os números citados vêm das execuções descritas no guia técnico (`thefuck-1-runbook-pt-br.md`). Trechos marcados como **[pendente]** dependem de decisão do grupo e do orientador.

## 1. Objetivo da etapa

Antes de aplicar as janelas temporais à localização de falhas baseada em espectro (SFL), foi necessário validar o procedimento completo em um defeito real da linguagem Python. A validação tinha três objetivos:
1. confirmar que o defeito pode ser reproduzido de forma controlada;
2. estabelecer o conjunto de linhas defeituosas (*ground truth*) contra o qual os rankings serão avaliados;
3. verificar se uma ferramenta de SFL disponível para Python, o CharmFL, produz rankings adequados ao estudo.

## 2. Seleção do defeito

O defeito escolhido é o de número 1 do projeto thefuck, no benchmark BugsInPy. A escolha seguiu três critérios.

Primeiro, a compatibilidade com o CharmFL. A ferramenta exige que os testes estejam em um diretório `tests` ou `test` na raiz do projeto e sejam executados pelo pytest. O tornado, inicialmente previsto, mantém seus testes dentro do pacote e usa o executor `unittest`, o que o tornava incompatível com a ferramenta.

Segundo, a simplicidade da correção. Ela altera apenas duas expressões regulares de um único arquivo de produção, o que torna inequívoca a determinação do *ground truth*.

Terceiro, a ausência de dependências de serviços externos para a execução da suíte.

O defeito consiste no uso da expressão regular `([a-z]+)` para extrair o nome de um comando desconhecido da mensagem de erro do gerenciador de pacotes pip. Essa expressão não reconhece nomes que contenham caracteres diferentes de letras minúsculas, como `un+install`. Nesse caso, a extração retorna uma lista vazia e o acesso ao primeiro elemento provoca uma exceção.

## 3. Reprodução do defeito

O ambiente de execução foi isolado em contêineres Docker baseados na imagem oficial do Python 3.7. Essa é a versão registrada pelo benchmark para o defeito (3.7.0; foi utilizada a 3.7.17). As bibliotecas foram instaladas nas versões fixadas pelo BugsInPy, incluindo o pytest 5.4.2. O uso de contêineres atendeu a dois requisitos. O primeiro é evitar que diferenças de sistema operacional produzam falhas de teste alheias ao defeito, o que contaminaria o espectro. O segundo é permitir que o mesmo procedimento seja repetido para defeitos que exigem outras versões do interpretador.

As duas versões do programa foram montadas manualmente a partir dos metadados do benchmark, em vez dos scripts automáticos que o acompanham. Isso tornou explícita cada etapa da reprodução:
- a **versão defeituosa** combina o código de produção do commit com defeito com o arquivo de teste do commit corrigido, já que o caso de teste que revela o defeito foi introduzido junto com a correção;
- a **versão corrigida** corresponde ao commit da correção.

Duas verificações de consistência foram feitas. O commit corrigido é descendente direto do commit com defeito. E as duas versões diferem apenas no arquivo corrigido.

Uma terceira precaução se mostrou necessária. A lista de dependências do benchmark inclui uma instrução que instala uma segunda cópia do próprio projeto, sempre na versão defeituosa. Essa instrução foi removida, e o projeto foi instalado a partir do próprio diretório de cada versão. Assim, o código testado e medido é sempre o da versão em análise.

O critério de reprodução adotado foi que o teste indicado pelo benchmark falhe na versão defeituosa e passe na corrigida. O teste é parametrizado em dois casos. Na versão defeituosa, o caso com o comando `un+install` falhou com a exceção prevista e o outro passou. Na versão corrigida, ambos passaram. A suíte completa, com 1.716 testes, também foi executada nas duas versões, com os resultados da Tabela 1.

**Tabela 1 — Execução da suíte completa do thefuck-1.**

| Versão | Falharam | Passaram | Pulados |
|---|---|---|---|
| Defeituosa | 2 | 1.652 | 62 |
| Corrigida | 1 | 1.653 | 62 |

## 4. Determinação do *ground truth*

O *ground truth* foi definido como as linhas de código de produção removidas ou alteradas pelo patch de correção, contadas do lado da versão defeituosa. Para o thefuck-1, são as linhas 15 e 17 do arquivo `thefuck/rules/pip_unknown_command.py`.

A linha 16 é a continuação do comando iniciado na linha 15 e não foi incluída. Ocorre que o rastreamento da exceção aponta essa linha 16 como local do erro, porque a operação de indexação está escrita nela. Isso mostra que o número de linha do rastreamento não deve ser usado como *ground truth*. O critério adotado é que o *ground truth* use a mesma numeração empregada pela ferramenta de SFL. **[pendente]** Propõe-se agrupar cada comando de várias linhas pela sua primeira linha, como fazem os relatórios do coverage.py.

## 5. Tratamento de testes quebrados por ambiente

A segunda falha observada na versão defeituosa ocorre num teste de outra regra do thefuck, que executa o programa externo `go`, ausente no contêiner. Como esse teste também falha na versão corrigida, sua falha não decorre do defeito. Em SFL, todo teste que falha é interpretado como evidência do defeito. A permanência desse teste aumentaria o número de testes que falham e atribuiria suspeição a linhas sem relação com o defeito.

**[pendente]** Propõe-se a regra a seguir. Um teste que falha na versão corrigida é considerado quebrado por ambiente e pode ser excluído da execução nas duas versões, desde que satisfaça três condições:
1. não seja o teste que revela o defeito;
2. não execute o arquivo defeituoso;
3. o conjunto de testes excluídos seja pequeno em relação à suíte, segundo limite a definir.

Quando alguma condição não for satisfeita, a dependência deve ser instalada no ambiente ou o defeito descartado. Em todos os casos, os testes excluídos e o motivo são registrados.

No thefuck-1, o único teste excluído satisfaz as três condições e representa 0,06% da suíte. A exclusão não introduz viés na comparação entre a execução completa e as janelas temporais, porque todas as condições experimentais utilizam o mesmo conjunto de testes.

## 6. Avaliação da ferramenta CharmFL

O CharmFL é distribuído como plugin do ambiente PyCharm, mas delega o cálculo a um módulo em Python que pode ser executado por linha de comando. Esse módulo foi usado diretamente, na versão 1.9.3, a mais recente publicada.

A ferramenta executou a suíte, com o mesmo resultado da Tabela 1 após a exclusão descrita na Seção 5, e gerou o arquivo de resultados. Porém, **atribuiu suspeição nula a todas as 1.880 linhas analisadas**, inclusive às linhas defeituosas. O ranking resultante não permite localizar o defeito.

A análise do código-fonte da ferramenta identificou a causa. O espectro é construído pela junção de duas fontes:
- os dados de cobertura, nos quais cada execução é identificada pelo nome da função de teste;
- o relatório de resultados, no qual cada caso de um teste parametrizado é identificado pelo nome da função seguido dos seus parâmetros.

A junção é feita por comparação textual do final dos nomes. Por isso, os casos parametrizados nunca são associados à cobertura e são descartados sem aviso. No thefuck, 1.442 dos 1.653 casos executados (87%) são parametrizados, inclusive o único caso que falha. Com isso, nenhuma linha recebeu contribuição de teste que falha.

Há ainda uma limitação mais profunda. A forma de registro de cobertura exigida pela ferramenta associa todos os casos de uma mesma função a um único identificador, o que impede saber qual caso executou cada linha.

Os autores da ferramenta mantêm, em ramificação não publicada como versão, uma correção para o descarte de casos parametrizados. A correção foi verificada em execução de conferência em ambiente isolado, nas mesmas condições. Ela coloca as linhas defeituosas no topo do ranking, mas atribui cada caso a todas as linhas executadas por qualquer caso da mesma função.

No thefuck-1, isso fez duas linhas nunca alcançadas pelo caso que falha empatarem com a linha defeituosa, uma delas sem relação com o defeito. A posição do defeito ficou entre a primeira e a quarta, conforme a regra de desempate. Essa ramificação também mantém o arredondamento dos escores em duas casas decimais, ordena apenas por uma fórmula e não implementa o coeficiente de Jaccard.

**Tabela 2 — Comparação entre as alternativas para obtenção do espectro.**

| Critério | CharmFL 1.9.3 | Ramificação experimental | Cobertura por caso (proposta) |
|---|---|---|---|
| Linhas com escore de Ochiai positivo | 0 de 1.880 | 10 de 1.880 | a medir |
| Posição do defeito (melhor, média, pior) | indefinida | 1; 2,5; 4 | prevista: 1; 1,5; 2 |
| Tratamento de casos parametrizados | descartados | atribuição aproximada | atribuição exata |
| Fórmulas | Ochiai e Tarantula | Ochiai e Tarantula | Ochiai, Tarantula e Jaccard |
| Precisão dos escores | duas casas decimais | duas casas decimais | completa |
| Projetos com executor `unittest` | não suportados | não suportados | suportados, com validação por projeto |

### 6.1 Tratamento de empates no ranking

A posição de uma linha no ranking representa a ordem em que o desenvolvedor a inspecionaria. Quando várias linhas recebem exatamente o mesmo escore, a ordem entre elas é arbitrária, e é necessária uma regra de desempate para atribuir posições. Três regras foram consideradas:
- a **regra de competição** atribui a todas as linhas empatadas a melhor posição do grupo, o que equivale a supor que o desenvolvedor inspeciona primeiro a linha defeituosa;
- a **regra de pior caso** atribui a pior posição do grupo, supondo que a linha defeituosa é inspecionada por último;
- a **regra da média** atribui a média das posições ocupadas pelo grupo, o que corresponde ao valor esperado sob uma ordem de inspeção aleatória.

Na ramificação experimental do CharmFL, quatro linhas empataram no topo do ranking, entre elas as duas linhas defeituosas. A posição do defeito foi 1, 2,5 ou 4, conforme a regra (Tabela 2a). A diferença cresce com o tamanho do grupo empatado. Num empate de cinquenta linhas no topo, o mesmo defeito estaria entre os cinco primeiros pela regra de competição e fora dos trinta primeiros pela regra de pior caso.

**Tabela 2a — Posição do defeito na ramificação experimental, por regra de desempate.**

| Regra de desempate | Posição do defeito | EXAM (de 1.880 linhas) |
|---|---|---|
| Competição (melhor caso) | 1 | 0,05% |
| Média | 2,5 | 0,13% |
| Pior caso | 4 | 0,21% |

A escolha da regra é relevante para a hipótese deste trabalho. A restrição por janelas temporais remove linhas do ranking, e parte delas pode estar empatada com o defeito. Pela regra de pior caso, essa remoção melhora a posição do defeito de forma mensurável. Pela regra de competição, o defeito já ocupa a melhor posição do grupo, e o mesmo ganho permanece invisível. A regra pode, portanto, ocultar ou ampliar o efeito que se pretende medir.

**[pendente]** Propõe-se calcular as três posições para cada defeito e definir, com o orientador, qual delas será a medida principal. A regra usada com mais frequência na literatura de SFL deve ser confirmada na revisão bibliográfica antes de constar do texto final.

### 6.2 Verificação da cobertura por caso de teste e regras de construção do espectro

A alternativa proposta registra a cobertura separadamente para cada caso de teste, inclusive para cada conjunto de parâmetros de um teste parametrizado. Para isso, usa a marcação de contexto por teste do pytest-cov, em que cada linha executada recebe o identificador do caso e a fase de execução. A viabilidade foi verificada em execução de conferência no thefuck-1, nas versões de bibliotecas do benchmark.

Na linha 15, a primeira linha defeituosa, ficaram registrados os dois casos do teste revelador: o que falha e o que passa. As linhas 17 e 19 ficaram associadas apenas ao caso que passa. Esse é o comportamento esperado, porque o caso que falha interrompe a execução na linha 15. A atribuição é, portanto, exata, e a linha 19, que a ramificação experimental do CharmFL empatava com o defeito, deixa de concorrer com ele. A suíte completa com essa marcação foi executada em cerca de nove segundos.

A verificação também evidenciou quatro situações que exigem regras explícitas na construção do espectro. **[pendente]** As regras propostas são:

1. **Fases de execução.** Cada caso é marcado separadamente na preparação (por exemplo, a criação de *fixtures*), na execução propriamente dita e na finalização. No thefuck-1, a preparação do caso que falha executa uma linha de código de produção, e outras dezenove linhas só são executadas em preparações. Propõe-se considerar as três fases como execução do caso: todo esse código é executado em função dele, e desconsiderar a preparação ocultaria defeitos localizados no código que ela utiliza.
2. **Código executado fora de testes.** Durante a importação dos módulos, que antecede a execução dos testes, declarações como importações e definições de funções são executadas sem caso ativo e recebem marcação vazia. No thefuck-1, isso ocorre com 1.317 dos 2.802 comandos executados. Propõe-se ignorar essa marcação. Atribuí-la a todos os casos conferiria suspeição a linhas sem relação com o defeito.
3. **Linhas de continuação.** As marcações de contexto incluem linhas de continuação de comandos de várias linhas, como a linha 16 do arquivo defeituoso, embora a lista de comandos executados as agrupe pela primeira linha. Propõe-se somar as marcações de cada continuação às do comando correspondente. Assim, cada comando aparece uma única vez no ranking e com a mesma numeração do *ground truth*.
4. **Conjunto ranqueável e denominador do EXAM.** O valor do EXAM depende do número de linhas consideradas. Com o defeito na segunda posição, o EXAM do thefuck-1 seria de 0,06% sobre todos os 3.272 comandos dos arquivos medidos e de 0,07% sobre os 2.802 comandos executados. Sobre os 1.485 comandos executados por ao menos um caso de teste, seria de 0,13%. Propõe-se adotar este último conjunto. Os demais comandos têm suspeição nula, ocupam empatados o fim do ranking e apenas reduziriam artificialmente o EXAM. O denominador é sempre o da execução completa, inclusive nas condições com janela temporal.

Uma quinta questão é a escolha do executor de testes nos projetos que adotam o `unittest`, discutida na Seção 7.

## 7. Decisões e justificativas

**Tabela 3 — Decisões tomadas nesta etapa.**

| Decisão | Justificativa | Situação |
|---|---|---|
| Isolar a execução em contêineres com a versão do Python registrada pelo benchmark | Evitar falhas de teste causadas pelo sistema operacional e permitir versões distintas do interpretador por defeito | adotada |
| Montar as versões manualmente a partir dos metadados | Tornar explícita a combinação de código defeituoso com o teste da correção e controlar a estrutura dos diretórios | adotada |
| Instalar o projeto a partir do diretório de cada versão | Garantir que o código testado e medido seja o da versão em análise | adotada |
| Excluir testes quebrados por ambiente, sob condições | Evitar falhas alheias ao defeito no espectro sem perder informação sobre o arquivo defeituoso | proposta |
| Obter o espectro por cobertura por caso de teste, com cálculo próprio das fórmulas | A ferramenta disponível descarta ou aproxima a contribuição de casos parametrizados, predominantes nos projetos avaliados | proposta |
| Usar um procedimento único baseado no pytest, validado por projeto | Cerca de 75% dos defeitos do BugsInPy usam pytest e 24% usam `unittest`; o pytest também executa testes escritos para `unittest` | proposta |
| Agrupar linhas pelo início do comando | Fazer o *ground truth* e o ranking usarem a mesma numeração | proposta |
| Calcular as posições pelas regras de competição, média e pior caso | Empates alteram a posição do defeito (1; 2,5 ou 4 no exemplo), e a regra de competição pode ocultar o ganho das janelas temporais | proposta; medida principal em aberto |
| Considerar as fases de preparação, execução e finalização como execução do caso | Todo esse código é executado em função do caso; ignorar a preparação ocultaria defeitos no código que ela usa | proposta |
| Ignorar a marcação de código executado fora de testes | A marcação não identifica caso algum; atribuí-la a todos os casos geraria suspeição espúria | proposta |
| Ranquear apenas comandos executados por ao menos um caso de teste e usar esse conjunto, da execução completa, como denominador do EXAM | Comandos com suspeição nula reduziriam artificialmente o EXAM (0,07% contra 0,13% no exemplo) | proposta |

## 8. Limitações

- A validação usou um único defeito, cujo teste revelador é parametrizado. Em defeitos cujo teste revelador não é parametrizado, o CharmFL 1.9.3 pode produzir escores não nulos. Ainda assim, ele continuaria descartando os casos parametrizados que passam, o que distorce o espectro.
- O resultado da ramificação experimental foi obtido em execução de conferência e deve ser reexecutado pelo grupo antes de compor a versão final do texto.
- A atribuição exata da cobertura por caso foi verificada em execução de conferência e deve ser reexecutada pelo grupo. A posição do defeito nessa alternativa ainda depende da implementação das contagens e do ranking.
- O desempenho foi afetado pelo compartilhamento de arquivos entre o sistema hospedeiro e o contêiner: aproximadamente sete minutos por execução da suíte, contra cerca de quinze segundos com os arquivos dentro do contêiner. Isso não altera resultados, mas deve ser tratado antes da execução em lote.

## 9. Próximos passos

1. Implementar a obtenção do espectro por cobertura por caso de teste, com as regras da Seção 6.2, e confirmar a posição prevista do defeito no thefuck-1.
2. Implementar as contagens, as três fórmulas e as métricas (Top-n e EXAM), validadas em exemplo de verificação manual.
3. Aplicar o mesmo procedimento a um defeito Java (Defects4J). Antes de qualquer implementação própria, avaliar a ferramenta Jaguar, prevista para Java, do mesmo modo que o CharmFL foi avaliado.
4. Aplicar o procedimento a um projeto com executor `unittest`.
