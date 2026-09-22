# Metodologia e Progresso da Implementação do Piloto

> **Situação:** em andamento. Foram concluídas as etapas de arquitetura da
> ferramenta (task T01), em 14/09/2026; de manifestos e perfis de projeto
> (task T02), formato dos dados (task T03), registro e retomada das execuções
> (task T04) e execução isolada em contêineres (task T05), em 15/09/2026; de
> extração temporal (task T06), em 16/09/2026; e a integração do JaCoCo, primeira
> parte da etapa de cobertura (task T07), em 18/09/2026. As demais etapas estão
> pendentes.

Este documento registra, de forma incremental, a implementação da ferramenta que
executa o piloto de análise temporal. A intenção é mantê-lo como um documento
vivo ao longo do TCC, acrescentando cada etapa implementada, as decisões tomadas
e suas justificativas, para que o conteúdo possa ser aproveitado na redação da
monografia.

## 1. Propósito do documento

Este documento complementa a documentação metodológica do piloto com o registro
do que foi efetivamente implementado. Para cada etapa, ele descreve:

- o objetivo da etapa no fluxo do piloto;
- o que foi construído;
- as ferramentas e os componentes utilizados;
- as decisões tomadas e suas justificativas;
- os dados produzidos, quando houver;
- as limitações conhecidas.

O documento se relaciona com os demais materiais do projeto da seguinte forma:

| Documento | Papel |
|---|---|
| [Proposta do piloto](temporal-analysis-pilot-pt-br.md) | Define o que o piloto faz e suas regras metodológicas |
| [Plano de implementação](temporal-analysis-implementation-plan-pt-br.md) | Define como a ferramenta deve ser construída, em 25 tasks |
| [Experimentos exploratórios da extração temporal](temporal-extraction-experiments-pt-br.md) | Reúne resultados que orientam decisões de implementação |
| [Guias técnicos](../../tools/temporal-analysis/docs/) | Explicam o código de cada task, para revisão |
| Este documento | Registra o que foi implementado, em linguagem voltada à monografia |

Detalhes de código não fazem parte deste documento e estão nos guias técnicos.

---

## 2. Arquitetura da ferramenta

**Situação:** concluída em 14/09/2026 (task T01).

### 2.1. Objetivo da etapa

O objetivo desta etapa foi estabelecer a estrutura da ferramenta computacional
responsável por executar o piloto. Em vez de implementar diretamente cada
trilha de análise, o trabalho começou pela definição da interface comum na qual
os componentes seguintes serão integrados: a mineração do histórico, a
construção das janelas temporais, os adaptadores das ferramentas de cobertura,
mutação e localização de falhas, e a geração do relatório final. Essa estrutura
também fixa as convenções de instalação, execução e sinalização de resultados
adotadas pelo grupo.

### 2.2. Descrição da ferramenta

A ferramenta, denominada `temporal-analysis`, é um programa de linha de comando
escrito em Python e distribuído como um pacote independente, localizado em
`tools/temporal-analysis/`. Ela é separada da ferramenta auxiliar de triagem de
repositórios, pois as duas têm responsabilidades distintas: a triagem apoiou a
construção do conjunto de repositórios, enquanto a nova ferramenta executa o
fluxo experimental do piloto.

O piloto é organizado em quatro estágios, executados em sequência:

| Estágio | Função no piloto | Principais saídas |
|---|---|---|
| Qualificação (`preflight`) | Seleciona, nas filas de candidatos, as famílias de repositórios e os defeitos de benchmark capazes de executar as três trilhas, e prepara os ambientes de execução | Manifesto qualificado e registro da qualificação |
| Preparação (`prepare`) | Consolida as evidências da qualificação, os escopos temporais e os filtros das ferramentas, e define as 30 condições experimentais | Manifesto final, escopos temporais e mapeamentos |
| Execução (`run`) | Executa cada condição, em sequência, em contêineres isolados, e normaliza os resultados | Resultados de cobertura, mutação e localização de falhas |
| Relatório (`report`) | Valida as evidências, realiza as verificações cruzadas e emite a decisão de continuidade (`go` ou `no-go`) | Resultados da validação e resumo do piloto |

Todos os estágios recebem explicitamente o caminho do manifesto que descreve o
piloto e o diretório em que os artefatos são armazenados. O estágio de execução
admite, ainda, a repetição de uma única condição, permitida apenas após uma
primeira falha técnica.

### 2.3. Sinalização dos resultados

Para que a execução do piloto possa ser encadeada e interrompida de forma
controlada, a ferramenta comunica o resultado de cada estágio por códigos de
saída padronizados, definidos no plano de implementação:

| Código | Significado |
|---|---|
| `0` | Sucesso; no relatório, apenas uma decisão `go` |
| `2` | Entrada inválida ou falha terminal |
| `3` | Decisão humana pendente |
| `4` | Primeira falha técnica, com repetição permitida |

Essa padronização impede que uma execução incompleta seja interpretada como
sucesso e permite interromper o fluxo sempre que uma decisão humana for
necessária.

### 2.4. O que foi implementado

Nesta etapa, foram implementados:

- o pacote Python instalável que disponibiliza o comando `temporal-analysis`;
- a interface com os quatro estágios e seus parâmetros obrigatórios;
- uma ajuda integrada que documenta os parâmetros e os códigos de saída sem
  depender de Docker, de acesso à rede ou de manifestos;
- a rejeição de parâmetros inválidos com o código `2`;
- o comportamento provisório dos estágios: cada um informa que ainda não foi
  implementado, indica a task responsável por sua implementação e termina sem
  sinalizar sucesso;
- sete testes automatizados que verificam a ajuda, a rejeição de parâmetros
  inválidos, o comportamento dos estágios não implementados e os valores dos
  códigos de saída.

A instalação foi verificada em um ambiente Python limpo, sem dependências além
do próprio pacote.

### 2.5. Ferramentas e componentes utilizados

- `Python` como linguagem de implementação, com versão mínima 3.10;
- `argparse`, da biblioteca padrão, para a interface de linha de comando;
- `unittest`, da biblioteca padrão, para os testes automatizados;
- `setuptools` para a construção e a instalação do pacote.

### 2.6. Decisões e justificativas

| Decisão | Justificativa |
|---|---|
| Pacote separado da ferramenta de triagem | Separação de responsabilidades entre a construção do conjunto de dados e o fluxo experimental, conforme o plano de implementação |
| Versão mínima do Python 3.10 | Compatibilidade com a ferramenta de triagem e com os ambientes de desenvolvimento do grupo |
| Framework de testes `unittest` | Padrão já adotado na ferramenta de triagem, sem dependências adicionais |
| Nenhuma dependência externa nesta etapa | A interface utiliza apenas a biblioteca padrão, o que simplifica a instalação |
| Estágios não implementados terminam com o código `2` | Garante que nenhuma execução incompleta seja registrada como bem-sucedida |
| Validação do conteúdo dos manifestos adiada | Pertence à etapa de manifestos e perfis de projeto (task T02) |

### 2.7. Dados produzidos

Esta etapa não produz dados experimentais. Ela estabelece a estrutura sobre a
qual os dados passam a ser produzidos nas etapas seguintes.

### 2.8. Limitações

- Nenhum estágio executa o piloto até esta etapa.
- A compatibilidade com o Python 3.10 foi verificada apenas quanto à sintaxe; a
  execução foi testada no Python 3.12.
- As instruções de instalação para Linux e macOS não foram testadas.

### 2.9. Referências

- Task T01 do [plano de implementação](temporal-analysis-implementation-plan-pt-br.md)
  (Seções 1.1, 3 e 10).
- [Guia técnico da T01](../../tools/temporal-analysis/docs/t01-command-line-pt-br.md).

---

## 3. Manifestos e perfis de projeto

**Situação:** concluída em 15/09/2026 (task T02), em cinco sessões de trabalho.
Parte da nomenclatura cobre lacunas do plano de implementação e ainda será
confirmada pelo grupo.

### 3.1. Objetivo da etapa

O objetivo desta etapa é definir, de forma verificável por programa, o formato de
cada documento trocado entre os estágios do piloto: os manifestos preliminar,
qualificado e bloqueado, os perfis de projeto e de ferramenta e os registros das
execuções. Como cada estágio parte das saídas do anterior, um campo ausente ou
incorreto comprometeria todas as etapas seguintes. A validação formal desses
documentos permite interromper o piloto antes da execução das ferramentas, com a
indicação do campo e do motivo de cada inconsistência.

### 3.2. Descrição da abordagem

Os formatos são especificados em JSON Schema (Draft 2020-12), um padrão aberto
para descrever a estrutura e os valores admissíveis de documentos JSON. Cada
documento do piloto tem um schema próprio, e as definições comuns a mais de um
documento, como a regra de caminhos relativos, são declaradas uma única vez e
reutilizadas.

A validação foi organizada em três níveis:

| Nível | Verifica | Situação |
|---|---|---|
| Leitura | O documento é JSON válido, codificado em UTF-8 sem BOM, sem chaves repetidas e sem valores numéricos fora do padrão (`NaN` e `Infinity`) | Implementado |
| Estrutura | O documento obedece ao seu schema; todos os problemas são relatados de uma só vez, em ordem determinística, cada um com o campo e o motivo | Implementado para os 16 documentos do piloto |
| Semântica | Correspondências entre linguagem, trilha, ferramenta e benchmark, unicidade, ordenação, referências entre objetos e documentos, ordem dos perfis e das condições, preservação do manifesto qualificado, datas reais e marcadores não resolvidos | Implementado |

### 3.3. O que foi implementado

Na primeira sessão, foram implementados:

- a leitura dos documentos JSON com as restrições descritas;
- a validação estrutural, com o relatório de todos os problemas encontrados;
- a definição comum de caminho relativo, conforme as regras de caminhos do plano
  de implementação;
- o schema do manifesto preliminar, que fixa a versão do schema, a versão das
  filas de candidatos, os limiares da triagem (idade superior a 24 meses, no
  máximo 6 meses desde o último commit e ao menos 100 testes coletados) e a
  lista dos seis perfis de projeto;
- o exemplo estrutural do manifesto preliminar;
- onze testes automatizados, que incluem vinte variações inválidas do manifesto
  preliminar.

Na segunda sessão, foram implementados os schemas dos perfis de projeto e de
ferramenta, que descrevem cada família candidata e cada ferramenta das três
trilhas. Esses schemas fixam:

- as raízes de produção e de testes e os caminhos excluídos da produção;
- o ambiente de execução em contêiner Docker, com locale `C.UTF-8`, fuso `UTC`,
  rede desabilitada e usuário sem privilégios de administrador;
- versões exatas de runtimes e ferramentas, sem `latest`, intervalos de versão ou
  versões móveis;
- os comandos de cada ferramenta, executados como lista de argumentos, sem shell,
  com prazo máximo, códigos de saída e artefatos esperados declarados;
- os campos exclusivos da trilha de mutação, como o catálogo de operadores e o
  tempo limite por mutante;
- os comandos do benchmark de defeitos, de listagem, checkout das versões
  defeituosa e corrigida, extração do patch, coleta e execução dos testes.

Para os testes, foi criado um perfil de projeto fictício, identificado como tal
em seu conteúdo, de modo que não possa ser confundido com um perfil qualificado.
Os perfis reais serão produzidos nas etapas de integração das ferramentas, com
versões e comandos verificados.

Na terceira sessão, foram especificados os manifestos qualificado e bloqueado. O
qualificado registra as quatro unidades selecionadas, com repositório, SHA e data
de âncora, os ambientes identificados pelo digest da imagem construída, os perfis
de ferramenta resolvidos e as evidências preparadas de cada unidade. Os campos
próprios do defeito de benchmark só são aceitos nessa unidade. O bloqueado
preserva todos esses campos com as mesmas definições e acrescenta a versão do
contrato dos dados, a organização dos artefatos e as 30 condições experimentais.

Na quarta sessão, foram especificados os documentos que registram a execução e as
evidências:

- o registro da tentativa, gravado antes da execução, que identifica uma condição
  oficial ou uma prova de qualificação;
- o recibo do processo nativo e o resultado da tentativa, cujos campos de tempo e
  de saída ficam nulos quando não há evidência recuperável, e cujo status
  `completed` exige início, fim, duração, código de saída e artefatos;
- os inventários de linhas de cobertura, de testes, de entidades e de linhas
  defeituosas (ground truth), o catálogo de operadores de mutação e o inventário
  de oportunidades de mutação;
- a solicitação de decisão humana e o registro das decisões.

Na quinta sessão, foram implementadas as regras semânticas, que complementam os
schemas com verificações que dependem de mais de um campo ou documento:

- a correspondência entre linguagem, ferramenta, trilha, benchmark e estágio de
  aplicação do filtro, incluindo a ordem de tentativa das ferramentas de mutação
  para Python;
- a unicidade dos identificadores e a ordenação dos conjuntos de caminhos e
  linhas;
- as referências entre unidades, ambientes, perfis de ferramenta, condições,
  mapeamentos e inventários;
- a ordem fixa dos seis perfis de projeto e das 30 condições;
- a preservação, no manifesto bloqueado, de todos os campos do qualificado;
- a validade das datas e a ausência de marcadores não resolvidos, como `TODO`.

Para os testes, foram criados documentos fictícios identificados como tais: um
exemplo válido de cada documento, sem valores que possam ser confundidos com dados
reais. Os manifestos de exemplo são gerados por programa, e um teste garante que
os arquivos continuam iguais ao gerador.

A etapa conta com 67 testes automatizados, que exercitam 248 variações inválidas e
18 variações válidas dos documentos, além dos 18 documentos de exemplo. A
capacidade dos testes de detectar defeitos foi verificada com 27 alterações
deliberadas no código, nos schemas e nas regras, no mesmo princípio do teste de
mutação, e todas foram detectadas.

### 3.4. Ferramentas e componentes utilizados

- `JSON Schema`, Draft 2020-12, para a especificação dos formatos;
- biblioteca `jsonschema`, versão 4.26.0, para a validação estrutural;
- biblioteca `referencing`, versão 0.37.0, para a resolução das referências
  entre schemas;
- módulo `json`, da biblioteca padrão do Python, para a leitura dos documentos.

### 3.5. Decisões e justificativas

| Decisão | Justificativa |
|---|---|
| Especificação dos formatos em JSON Schema | Padrão aberto que documenta e valida os formatos ao mesmo tempo |
| Uso de uma biblioteca de validação em vez de implementação própria | Reduz o código a manter e garante aderência ao padrão |
| Versões das bibliotecas fixadas | Validação e mensagens idênticas em todos os ambientes do grupo |
| Recusa de chaves repetidas | O leitor padrão do Python manteria apenas o último valor, sem aviso, o que poderia alterar um manifesto silenciosamente |
| Relato de todos os problemas em ordem determinística | Permite corrigir um documento em uma única revisão e torna as mensagens reproduzíveis |
| Limiares da triagem fixados no schema | Garante que todos os candidatos sejam avaliados com os mesmos critérios |
| Isolamento do ambiente declarado no perfil e conferido pelo schema (rede desabilitada, fuso, locale e usuário sem privilégios) | Impede que um perfil descreva um ambiente diferente do exigido pelo protocolo antes de qualquer execução |
| Versões exatas obrigatórias | Uma versão móvel, como `latest`, poderia mudar entre execuções e comprometer a reprodutibilidade |
| Comandos como lista de argumentos, com um conjunto fechado de marcadores substituíveis | Elimina a interpretação por shell e torna explícito o que é preenchido durante a execução |
| Identificador do defeito como único marcador adicional nos comandos do benchmark | O defeito só é conhecido durante a qualificação; a decisão cobre uma lacuna do plano e ainda será confirmada pelo grupo |
| Perfis fictícios restritos aos testes e identificados em seu conteúdo | Evita que dados inventados sejam tomados como perfis qualificados |
| Manifesto bloqueado construído sobre as mesmas definições do qualificado | Uma regra de unidade ou de ambiente não pode divergir entre os dois manifestos, e a proveniência é verificada campo a campo |
| Campos de evidência nulos quando não há evidência recuperável | Distingue ausência de evidência de valor zero e permite registrar uma falha anterior ao processo nativo |
| Regras semânticas separadas dos schemas | Os schemas descrevem cada documento isoladamente; as regras que comparam campos, documentos ou caminhos em disco ficam em funções próprias e testáveis |
| Nomes de campos definidos onde o plano descreve apenas o conteúdo | Os estágios precisam de nomes estáveis; as escolhas seguem o vocabulário do plano e ainda serão confirmadas pelo grupo |

### 3.6. Dados produzidos

Esta etapa não produz dados experimentais. Ela define os formatos dos documentos
que registram as decisões e as execuções do piloto.

### 3.7. Limitações conhecidas

- Os estágios do piloto ainda não utilizam os schemas e as regras; a integração
  ocorre nas etapas de fluxo integrado.
- A existência dos arquivos citados pelos documentos, como receitas de imagem,
  catálogos e inventários, e sua permanência dentro da raiz de artefatos só serão
  verificadas quando os estágios lerem esses arquivos.
- Números como `1.0` são aceitos onde se espera o inteiro `1`, pois o padrão JSON
  Schema os considera equivalentes.
- A detecção de marcadores não resolvidos reconhece apenas marcas conhecidas.
- Parte da nomenclatura dos comandos do benchmark, do recibo de execução, da
  solicitação de decisão e da chave das provas de qualificação cobre lacunas do
  plano e ainda precisa ser confirmada pelo grupo.
- A execução foi testada somente no Python 3.12.

### 3.8. Referências

- Task T02 do [plano de implementação](temporal-analysis-implementation-plan-pt-br.md)
  (Seções 2.1, 4.1 a 4.4, 6.2 a 6.4 e 7).
- [Guia técnico da T02](../../tools/temporal-analysis/docs/t02-json-schemas-pt-br.md).

## 4. Formato dos dados

**Situação:** concluída em 15/09/2026 (task T03). Parte da nomenclatura cobre
lacunas do plano de implementação e ainda será confirmada pelo grupo.

### 4.1. Objetivo da etapa

Os resultados do piloto são publicados em oito conjuntos de dados em formato CSV,
que registram a qualificação dos candidatos, os escopos temporais, o mapeamento
entre arquivos e entidades das ferramentas, as execuções, os resultados das três
trilhas e a validação final. Esses arquivos são a evidência que sustenta as
conclusões do trabalho, e o objetivo desta etapa é garantir que todos sejam
escritos e lidos exatamente com o formato definido no plano de implementação,
sem depender da disciplina de cada adaptador.

### 4.2. Descrição da abordagem

Cada conjunto de dados é descrito por um contrato declarativo: a lista de colunas
na ordem exata do cabeçalho, o tipo de cada uma, quando cada valor pode ficar
vazio, a chave que identifica um registro e a ordem dos registros no arquivo. Um
único componente escreve, lê e valida qualquer um dos oito conjuntos a partir
desses contratos.

As regras de serialização são as do plano: codificação UTF-8 sem marca de ordem
de bytes, vírgula como separador, quebra de linha LF, aspas conforme a RFC 4180,
booleanos em minúsculas, timestamps em UTC, decimais finitos com no máximo doze
casas arredondadas por half-even e sem zeros finais, e valor nulo representado
pelo campo vazio.

Os tipos compartilhados com os documentos JSON da etapa anterior, como caminhos
relativos, SHAs do Git, digests de imagem e identificadores, são reaproveitados
da mesma definição, de modo que uma regra exista em um único lugar.

Além do formato, o contrato verifica três níveis de consistência:

| Nível | Verifica |
|---|---|
| Célula | Tipo, enumeração, faixa numérica e obrigatoriedade |
| Linha | Regras que dependem de mais de uma coluna, como contadores que precisam somar, campos exigidos por um status e a correspondência entre unidade, trilha, ferramenta, janela e identificador da condição |
| Arquivo | Cabeçalho exato, unicidade da chave e ordem dos registros |

### 4.3. O que foi implementado

Foram implementados os oito contratos, com 138 colunas no total, e as regras de
preenchimento condicional de cada um, entre elas: o motivo da falha existir
apenas em registros com falha; o corte temporal existir apenas nas janelas
restritas; a ausência de entidade nativa ser representável em um mapeamento que
falhou; a duração existir apenas quando o início e o fim da execução são
conhecidos; os contadores de cobertura somarem corretamente; o status derivado da
cobertura implicar mutante não coberto; e, na localização de falhas, as contagens
existirem apenas dentro do escopo, com os indicadores de Top-n correspondendo à
posição e o EXAM correspondendo à razão entre seus dois campos.

Para cada conjunto de dados foi escrito à mão um arquivo de exemplo fictício, que
os testes leem e reescrevem para confirmar que a serialização produz exatamente
aquele texto. A etapa conta com 26 testes automatizados, e a capacidade de
detectar defeitos foi verificada com 15 alterações deliberadas no código, todas
detectadas.

### 4.4. Ferramentas e componentes utilizados

- módulos `csv`, `decimal` e `datetime`, da biblioteca padrão do Python;
- as definições de tipos já criadas na etapa de manifestos e perfis.

### 4.5. Decisões e justificativas

| Decisão | Justificativa |
|---|---|
| Contratos declarativos com um único motor de escrita e leitura | Evita que cada adaptador implemente o formato de novo e concentra as regras em um lugar revisável |
| Reaproveitamento dos tipos dos documentos JSON | Uma regra de caminho ou de identificador vale para todos os formatos do piloto |
| Ordenação aplicada na escrita | A saída é determinística, independentemente da ordem em que os registros foram produzidos |
| Decimais representados com precisão decimal, recusando números de ponto flutuante | Evita erros de representação binária em evidência persistida |
| Regras de linha aplicadas apenas a linhas com células válidas | Um erro de formato não gera uma cascata de mensagens derivadas |
| Nulos normalizados na comparação de chaves | Permite que as seis linhas de status por trilha coexistam antes de haver unidades selecionadas |

### 4.6. Dados produzidos

Esta etapa não produz dados experimentais. Ela define e verifica o formato dos
conjuntos de dados que serão publicados quando o piloto for executado.

### 4.7. Limitações conhecidas

- A gravação em disco com garantia de atomicidade e a reconstrução dos conjuntos
  de dados pertencem à etapa seguinte.
- O contrato confere as identidades escritas nas tabelas, mas não recalcula as
  métricas de cobertura, mutação e localização de falhas a partir dos contadores;
  esse recálculo pertence às etapas das trilhas e do relatório.
- A consistência entre arquivos diferentes, como a correspondência entre uma
  condição e o manifesto final, é verificada nas etapas de preparação e relatório.
- A execução foi testada somente no Python 3.12.

### 4.8. Referências

- Task T03 do [plano de implementação](temporal-analysis-implementation-plan-pt-br.md)
  (Seções 7 e 10).
- [Guia técnico da T03](../../tools/temporal-analysis/docs/t03-csv-contracts-pt-br.md).

## 5. Registro e retomada das execuções

**Situação:** concluída em 15/09/2026 (task T04).

### 5.1. Objetivo da etapa

As execuções das ferramentas do piloto são longas e podem ser interrompidas por
falha de máquina, por interrupção do operador ou por tempo limite. O objetivo
desta etapa é garantir que uma interrupção nunca provoque a repetição de uma
execução já concluída, que nenhuma evidência seja sobrescrita e que um arquivo
jamais fique gravado pela metade.

### 5.2. Descrição da abordagem

Todos os arquivos do piloto ficam em uma única raiz de artefatos, com a estrutura
definida no plano: uma pasta por condição experimental, com uma subpasta por
tentativa, e uma árvore separada para as provas de qualificação. Cada tentativa
guarda o registro escrito antes da execução, o recibo do processo nativo, o
resultado, os registros de saída e os artefatos produzidos pela ferramenta.

Os arquivos são separados em três classes:

| Classe | Conteúdo | Regra |
|---|---|---|
| Fonte | Manifestos, perfis copiados, inventários, filtros, registros de tentativa e resultado, recibos e artefatos nativos | Gravados uma única vez; regravar o mesmo conteúdo é permitido, alterá-lo não |
| Projeção | Os oito conjuntos de dados e o resumo do piloto | Podem ser reconstruídos integralmente a partir das fontes |
| Registro humano | O arquivo de decisões | Nunca é escrito por um comando |

A gravação é atômica: o conteúdo é escrito em um arquivo temporário da mesma
pasta, forçado para o disco e renomeado sobre o destino. Assim, uma interrupção
durante a gravação deixa o arquivo anterior intacto.

A retomada é tratada por uma função que recebe o que a pasta da tentativa
preservou e devolve a única ação permitida, conforme a tabela do plano: reutilizar
o resultado existente, esperar enquanto o contêiner ainda estiver ativo,
normalizar as saídas preservadas quando houver recibo completo, selar a tentativa
como falha técnica quando não houver evidência recuperável, ou selar como inválida
quando a evidência for inconsistente. Nenhuma dessas ações autoriza executar a
ferramenta novamente.

### 5.3. O que foi implementado

- a estrutura da raiz de artefatos e os caminhos das tentativas e das provas de
  qualificação;
- a gravação atômica, com validação de cada documento antes de ir para o disco;
- a recusa de sobrescrever evidência e de escrever o registro humano de decisões;
- a leitura das evidências de uma tentativa, incluindo a consulta ao contêiner
  pelo nome registrado, feita apenas quando ainda não existe resultado;
- a máquina de estados da retomada e a regra de numeração das tentativas, que
  admite uma segunda tentativa apenas após falha técnica e nunca uma terceira;
- a montagem do resultado a partir do recibo, preservando início, fim, código de
  saída e duração observados;
- a reconstrução do conjunto de dados das execuções a partir dos resultados
  preservados, sem executar nenhuma ferramenta.

A etapa conta com 23 testes automatizados, que injetam interrupções nos limites
descritos pelo plano usando um substituto do executor. A capacidade de detectar
defeitos foi verificada com 12 alterações deliberadas no código, todas
detectadas.

### 5.4. Ferramentas e componentes utilizados

- módulos `os`, `tempfile` e `json`, da biblioteca padrão do Python;
- os schemas e as regras das etapas de manifestos e de formato dos dados.

### 5.5. Decisões e justificativas

| Decisão | Justificativa |
|---|---|
| Separação explícita entre fonte, projeção e registro humano | Torna verificável a regra de que evidência não se altera e de que os conjuntos de dados podem ser reconstruídos |
| Regravação idêntica permitida | Um comando repetido após interrupção confirma o que já existe, em vez de falhar ou apagar |
| Máquina de estados como função pura | Permite testar todas as formas de interrupção sem depender de execução real |
| Consulta ao contêiner antes de qualquer selo | Evita classificar como falha uma execução que ainda está em andamento |
| Verificação de que o resultado pertence à tentativa | Impede que uma evidência gravada na pasta errada seja publicada como se fosse de outra condição |
| Tradução para códigos de saída mantida fora desta etapa | A decisão de interromper o fluxo pertence à interface de linha de comando |

### 5.6. Dados produzidos

Esta etapa não produz dados experimentais. Ela define como a evidência é
preservada e como o piloto se recupera de uma interrupção.

### 5.7. Limitações conhecidas

- A consulta real ao contêiner, o tempo limite e a remoção do contêiner
  pertencem à etapa de execução isolada.
- A conversão das saídas nativas em resultados normalizados pertence aos
  adaptadores de cada trilha.
- Apenas o conjunto de dados das execuções é reconstruído nesta etapa; os demais
  dependem dos adaptadores e do relatório.
- A sincronização em disco é aplicada ao arquivo, e não à pasta, porque o sistema
  operacional utilizado não oferece essa operação.

### 5.8. Referências

- Task T04 do [plano de implementação](temporal-analysis-implementation-plan-pt-br.md)
  (Seções 4.1, 4.3, 4.4 e 10).
- [Guia técnico da T04](../../tools/temporal-analysis/docs/t04-artifacts-and-recovery-pt-br.md).

## 6. Execução isolada em contêineres

**Situação:** concluída em 15/09/2026 (task T05).

### 6.1. Objetivo da etapa

As condições experimentais do piloto medem o tempo de execução e a saída de
ferramentas científicas. Se duas condições rodarem com versões diferentes de
bibliotecas, com fuso horário distinto ou com acesso à rede em momentos
distintos, a diferença observada entre elas deixa de medir a janela temporal e
passa a medir o ambiente. O objetivo desta etapa é eliminar essa fonte de
variação: todo comando do piloto é executado dentro de um ambiente congelado,
igual para todas as condições, sem acesso à rede e sem privilégios.

### 6.2. Descrição da abordagem

Cada ambiente necessário é construído como uma imagem de contêiner a partir de
uma receita versionada no repositório. A imagem construída é identificada pelo
seu digest, e é esse digest — não o nome da imagem — que é registrado no
manifesto travado e utilizado por todas as execuções.

A execução de um comando obedece às restrições definidas pelo plano:

| Restrição | Forma de aplicação |
|---|---|
| Processo sem privilégios | O contêiner é criado com o usuário declarado no manifesto, sem privilégios administrativos |
| Fuso e locale fixos | As variáveis de ambiente correspondentes são definidas antes das variáveis da ferramenta |
| Rede desabilitada | O contêiner é criado sem interface de rede; nenhuma conexão pode ser estabelecida a partir dele |
| Escrita restrita | O sistema de arquivos da imagem é somente leitura; apenas a cópia do repositório e a pasta da tentativa são graváveis |
| Ausência de credenciais | Somente três montagens existem, e o arquivo de filtro é montado como somente leitura |
| Comando sem interpretador implícito | O comando declarado é passado como vetor de argumentos, sem interpretação por shell |
| Limite de tempo | O tempo limite declarado no manifesto é aplicado à duração do comando nativo |
| Remoção do contêiner | A remoção ocorre em todos os caminhos de saída, inclusive em caso de falha |

O repositório do projeto analisado nunca é utilizado diretamente: é criada uma
cópia descartável, montada no contêiner e descartada ao final, de modo que
alterações feitas por uma ferramenta não afetem a condição seguinte.

A duração da execução não é medida pelo relógio do piloto, mas obtida dos
instantes de início e término registrados pelo próprio ambiente de execução.
Dessa forma, a duração corresponde ao processo nativo e exclui a construção da
imagem, a criação do contêiner, a coleta dos artefatos e a validação, conforme
exigido pelo plano.

Ao final da execução, os registros de saída são preservados e, quando o processo
nativo efetivamente executou, é gravado um recibo com o comando efetivo, os
instantes de início e término, o código de saída e os caminhos dos artefatos
produzidos. O recibo é validado antes de ser gravado e é a evidência a partir da
qual a etapa anterior constrói o resultado da tentativa. Quando o processo não
chega a iniciar, não há recibo, e a distinção entre "a ferramenta executou e
falhou" e "a ferramenta não executou" é preservada.

### 6.3. O que foi implementado

- a construção registrada de imagens a partir de receitas versionadas, com
  leitura do digest da imagem construída;
- a execução de um comando por digest, com usuário sem privilégios, fuso e
  locale fixos, rede desabilitada e sistema de arquivos da imagem somente
  leitura;
- a cópia descartável do repositório e a substituição dos marcadores do comando
  pelos três caminhos existentes dentro do contêiner;
- a aplicação do tempo limite, com encerramento forçado do contêiner e registro
  da ocorrência;
- a coleta dos artefatos produzidos, a preservação dos registros de saída e a
  gravação do recibo validado;
- a remoção do contêiner em todos os caminhos de saída e a consulta ao contêiner
  de uma tentativa, utilizada pela retomada.

A etapa conta com 35 testes automatizados, divididos em duas suítes: uma que
substitui o ambiente de execução para provocar situações difíceis de reproduzir,
como a falha ao iniciar o contêiner, e outra que executa contra o ambiente real
e observa o isolamento efetivamente obtido. A segunda suíte é ignorada quando
não há ambiente de execução disponível na máquina. A capacidade de detectar
defeitos foi verificada com 17 alterações deliberadas no código, todas
detectadas.

### 6.4. Ferramentas e componentes utilizados

- Docker 29.8.0 como ambiente de execução de contêineres;
- imagem `busybox` 1.37 como base das receitas utilizadas nos testes;
- módulos `subprocess`, `shutil` e `tempfile`, da biblioteca padrão do Python;
- os schemas e a raiz de artefatos das etapas anteriores.

### 6.5. Decisões e justificativas

| Decisão | Justificativa |
|---|---|
| Identificação do ambiente pelo digest da imagem | Uma reconstrução posterior da imagem não altera o ambiente de nenhuma tentativa já registrada |
| Instantes obtidos do ambiente de execução | A duração exigida pelo plano exclui preparação e coleta, o que a medição externa não garante |
| Criação e execução do contêiner em passos separados | O nome do contêiner passa a existir antes da execução, o que permite à retomada verificar se a tentativa ainda está ativa |
| Restrições lidas do manifesto, e não fixadas no código | A qualificação pode utilizar rede durante a construção registrada sem exigir um caminho de execução distinto |
| Criação da pasta de saída pelo piloto | Uma pasta criada pelo ambiente de execução pertenceria ao usuário administrador, impedindo a escrita pelo processo sem privilégios |
| Imagem mínima nas receitas de teste | Os testes do executor não dependem das ferramentas científicas, que chegam com as etapas de integração |

### 6.6. Dados produzidos

Esta etapa não produz dados experimentais. Ela produz, para cada tentativa
executada, o recibo do processo nativo e os registros de saída, que são as
evidências utilizadas pelas etapas seguintes.

### 6.7. Limitações conhecidas

- O digest de uma imagem não é reproduzível a partir da receita: construções
  sucessivas da mesma receita produzem sistemas de arquivos idênticos, mas
  identificadores distintos, porque o registro da construção integra a
  configuração resumida no identificador. A reprodução do piloto em outra
  máquina apoia-se, portanto, na receita versionada e nas camadas do sistema de
  arquivos, e não no identificador da imagem.
- A verificação de divergência entre o contêiner efetivamente criado e o
  ambiente declarado no manifesto pertence à etapa de execução do fluxo
  integrado.
- Não são aplicados limites de memória ou de processador, por não serem exigidos
  pelo plano e por alterarem a medida de tempo observada; o fato fica registrado
  como fator não controlado.
- As receitas dos ambientes reais das duas trilhas são entregues pelas etapas de
  integração das ferramentas.

### 6.8. Referências

- Task T05 do [plano de implementação](temporal-analysis-implementation-plan-pt-br.md)
  (Seção 5).
- [Guia técnico da T05](../../tools/temporal-analysis/docs/t05-container-execution-pt-br.md).

## 7. Extração temporal

**Situação:** concluída em 16/09/2026 (task T06).

### 7.1. Objetivo da etapa

A hipótese do trabalho compara ferramentas executadas sobre todo o código de
produção com as mesmas ferramentas restritas ao código modificado recentemente.
Esta etapa define, para cada unidade experimental, quais arquivos de produção
pertencem a cada escopo: todos os arquivos (`full`) e os arquivos com
modificação elegível nos últimos 3, 6, 9 e 12 meses. Como todas as condições
experimentais dependem desses conjuntos, um erro nesta etapa comprometeria o
experimento sem produzir nenhuma falha visível; por isso, as regras da proposta
foram implementadas com verificação explícita de cada suposição sobre o
histórico.

### 7.2. Descrição da abordagem

O histórico de cada unidade é lido diretamente do Git, a partir do commit
âncora, seguindo apenas o primeiro pai até o commit raiz. Cada commit é
comparado com seu primeiro pai; o commit raiz é comparado com a árvore vazia.
Dessa forma, as alterações incorporadas por um merge são atribuídas ao merge,
com a data em que entraram na linha principal, e não aos commits do ramo
lateral. Apenas a data do committer, em UTC, participa do cálculo.

O conjunto de produção é formado pelos arquivos regulares da âncora com a
extensão da linguagem, contidos nas raízes de produção do perfil do projeto, e
fora das raízes de teste e dos caminhos excluídos. Links simbólicos e
submódulos não são considerados arquivos de produção. O tamanho de cada arquivo
é medido em linhas físicas, contadas no objeto armazenado pelo Git.

Para cada arquivo de produção, o histórico é percorrido por completo,
acompanhando a linhagem do arquivo:

| Alteração no commit | Efeito |
|---|---|
| Adição | Modificação elegível; a linhagem começa neste commit |
| Alteração de conteúdo | Modificação elegível; a linhagem continua |
| Alteração apenas de permissão | Não é modificação elegível |
| Renomeação | Modificação elegível; a linhagem continua no nome anterior |
| Cópia | Modificação elegível; uma nova linhagem começa neste commit |

Renomeações e cópias são detectadas pelo Git com limiar de 50% de semelhança,
considerando também arquivos não modificados como origem de cópia e sem limite
para o número de comparações. Arquivos vazios não formam pares de renomeação ou
cópia, pois não possuem conteúdo que demonstre proveniência.

Quando o Git escolhe a origem de uma renomeação ou cópia, a escolha é
verificada: o mesmo commit é comparado novamente, proibindo a origem escolhida.
Se outra origem apresentar a mesma semelhança e a troca alterar a linhagem, o
candidato é reprovado por proveniência ambígua, conforme a proposta. Um empate
entre duas origens de cópia não altera o resultado, pois em ambos os casos a
linhagem começa no mesmo commit, e por isso não reprova o candidato.

Os cortes das janelas são obtidos subtraindo meses de calendário da data da
âncora; quando o dia não existe no mês de destino, usa-se o último dia desse
mês. A evidência de um arquivo em uma janela é a modificação elegível mais
próxima da âncora, ao longo do primeiro pai, cuja data esteja entre o corte e a
âncora, inclusive. Na janela `full` não há restrição de data. Como as datas dos
commits podem não ser monótonas, um mesmo arquivo pode ter evidências
diferentes em janelas diferentes.

Por fim, os escopos são validados: 3 ⊆ 6 ⊆ 9 ⊆ 12 ⊆ `full`, nenhuma janela
restrita vazia e ao menos uma janela restrita diferente de `full`.

### 7.3. O que foi implementado

- a leitura do histórico pela linha principal em uma única invocação do Git,
  isolada da configuração da máquina e de objetos substituídos;
- a recusa de clones incompletos ou reescritos: clones rasos, clones parciais,
  históricos com enxertos e commits com pai ausente;
- a recusa de âncoras que não sejam o SHA completo de um commit;
- o inventário de produção a partir das raízes e exclusões do perfil;
- o acompanhamento das linhagens, com renomeações, cópias, remoções e
  alterações apenas de permissão;
- a verificação de empate de origem e a recusa de detecção de renomeação
  incompleta;
- os cortes de calendário, a seleção da evidência e a validação dos escopos;
- a gravação dos escopos no contrato de dados da etapa de formato dos dados e de
  um documento de evidência com a versão e as opções do Git.

A etapa conta com 68 testes automatizados, que constroem repositórios Git
determinísticos com fim de mês, datas fora de ordem, renomeação, cópia,
remoção, merge, alteração apenas de permissão e data do autor divergente da data
do committer, e comparam os conjuntos e os commits esperados sem acesso à rede.
A capacidade de detectar defeitos foi verificada com 61 alterações deliberadas
no código: 60 foram detectadas, após o reforço de dois testes, e a restante
revelou um trecho redundante, que foi removido. Uma segunda verificação,
restrita ao comportamento, mostrou que alterar apenas o limiar de renomeação não
muda o resultado, porque o Git utiliza um único limiar para renomeações e
cópias, definido pela última opção informada; essa opção permanece protegida
apenas pela verificação do texto do comando registrado.

A implementação também foi aplicada ao repositório tornado, na mesma âncora do
quinto experimento exploratório, e produziu um arquivo idêntico, byte a byte,
ao do protótipo: 2.829 commits na linha principal, 35 arquivos de produção e
janelas com 35, 9, 32, 32 e 32 arquivos, em 1,3 segundo.

### 7.4. Ferramentas e componentes utilizados

- Git 2.43.0, com versão mínima 2.31, que introduziu a comparação de merges com
  o primeiro pai;
- módulos `subprocess` e `calendar`, da biblioteca padrão do Python;
- o contrato `temporal-scopes` da etapa de formato dos dados e a raiz de
  artefatos da etapa de registro das execuções.

### 7.5. Decisões e justificativas

| Decisão | Justificativa |
|---|---|
| Leitura direta do Git em vez do PyDriller | O PyDriller 2.9 não percorre apenas o primeiro pai, não apresenta os arquivos alterados por merges e não detecta cópias, como mostraram os experimentos; a proposta admite o PyDriller apenas se essas regras forem preservadas |
| Leitura dos objetos Git, e não da cópia de trabalho | A contagem de linhas independe da conversão de fim de linha do sistema operacional |
| Verificação de empate usando o próprio Git | A semelhança verificada é a mesma que determinou a origem escolhida |
| Empate apenas quando envolve renomeação | Entre duas cópias, a linhagem começa no mesmo commit, qualquer que seja a origem |
| Arquivos vazios fora da detecção de renomeação | Todos os arquivos vazios são idênticos; considerá-los reprovaria quase todo projeto Python por empate |
| Raízes de teste retiradas da produção | A proposta exclui os testes do conjunto de produção |
| Exclusões sem correspondência apenas registradas | O mesmo perfil é aplicado a revisões diferentes da mesma família |
| Registro da versão e das opções do Git em documento próprio | A proposta exige esse registro, e o plano não define o formato |

### 7.6. Dados produzidos

Esta etapa não produziu dados do piloto. Para cada unidade, ela produz o
arquivo de escopos, com uma linha por janela e arquivo de produção, e o
documento de evidência da mineração. O resultado obtido com o tornado reproduz
o do quinto experimento exploratório.

### 7.7. Limitações conhecidas

- O Git informa a semelhança em porcentagem inteira; origens com semelhanças
  distintas, mas com a mesma porcentagem inteira, são tratadas como empate.
- Sem limite de comparações, commits com milhares de arquivos novos podem tornar
  a leitura lenta em repositórios maiores que os da fila de candidatos.
- Duas verificações dependem do texto das mensagens do Git, fixadas em inglês;
  uma versão futura pode alterá-las.
- Commits com alterações em massa, como reorganização de importações, continuam
  contando como modificação elegível, conforme a regra objetiva da proposta; a
  análise de sensibilidade discutida nos experimentos permanece pendente de
  decisão do grupo.
- A consolidação dos escopos das quatro unidades e o registro da etapa na
  qualificação dos candidatos pertencem às etapas de preparação e de
  qualificação.

### 7.8. Referências

- Task T06 do [plano de implementação](temporal-analysis-implementation-plan-pt-br.md)
  e Seção 4 da [proposta do piloto](temporal-analysis-pilot-pt-br.md).
- [Experimentos exploratórios de extração temporal](temporal-extraction-experiments-pt-br.md).
- [Guia técnico da T06](../../tools/temporal-analysis/docs/t06-history-mining-pt-br.md).

## 8. Cobertura de testes

**Situação:** concluída. A integração do JaCoCo foi concluída em 18/09/2026
(task T07) e a do coverage.py em 21/09/2026 (task T10); o primeiro fluxo
completo com cobertura Java, registrado na Seção 11, foi validado em 21/09/2026
(task T09). As duas ferramentas da trilha de cobertura estão integradas e
comprovadas em execuções reais.

### 8.1. Objetivo da etapa

A trilha de cobertura mede, para cada janela, que proporção das linhas
executáveis dos arquivos do escopo é exercitada pela suíte original de testes.
Para que a comparação entre janelas seja válida, a restrição ao escopo precisa
acontecer durante a coleta, e não apenas na apresentação do relatório: uma
execução completa filtrada depois produziria números aparentemente restritos sem
que a ferramenta tivesse sido restringida. O objetivo da primeira parte desta
etapa foi integrar o JaCoCo, ferramenta de cobertura da trilha Java, e comprovar
em uma execução real que a restrição acontece e pode ser demonstrada.

A segunda parte integrou o coverage.py, ferramenta da trilha Python. O objetivo
não foi repetir o trabalho em outra linguagem, mas verificar se o mesmo contrato
de dados suporta uma ferramenta com semântica diferente: o JaCoCo mede classes
compiladas e o coverage.py mede instruções de arquivos interpretados, com
exclusões declaradas no próprio código-fonte e com um comportamento distinto
para arquivos que a suíte nunca importa.

### 8.2. Descrição da abordagem

A integração foi feita sobre um repositório Java pequeno, construído para os
testes com histórico Git determinístico. Cada arquivo de produção desse
repositório exercita uma regra do protocolo, como classes internas, linhas
parcialmente cobertas, arquivos sem código executável e arquivos excluídos pelo
perfil do projeto.

O JaCoCo instrumenta classes, enquanto o escopo das janelas é formado por
arquivos-fonte. A tradução entre os dois é obtida do relatório da execução de
referência, que registra, para cada classe, o arquivo-fonte de origem. Assim,
classes que não seguem o nome do arquivo, como uma segunda classe declarada no
mesmo arquivo, são atribuídas corretamente. Uma classe que não possa ser
atribuída a exatamente um arquivo do repositório reprova a capacidade, em vez de
ser associada por aproximação.

Para cada janela, o filtro lista explicitamente as classes dos arquivos do
escopo. Esse filtro é aplicado em dois pontos: na instrumentação, pelo agente do
JaCoCo, e na geração do relatório, que recebe apenas as classes filtradas. A
restrição é então comprovada por três evidências: os dados de execução contêm
apenas classes do filtro, o relatório lista exatamente as classes do filtro e o
arquivo de filtro utilizado é idêntico ao materializado pelo mapeamento.

As linhas são contadas por arquivo-fonte, e não por classe. Uma linha que
contém código de duas classes, como a declaração de uma classe anônima, aparece
uma única vez no arquivo, mas seria contada duas vezes na soma das classes. Uma
linha com ao menos uma instrução executada conta como coberta, inclusive quando
a cobertura da linha é parcial. O resultado de cada execução é reconciliado com
o inventário de linhas da execução de referência: um arquivo sem linhas
executáveis é marcado como não aplicável, e uma divergência no número de linhas
executáveis invalida a condição.

A proposta admite contar como zero um arquivo omitido pelo relatório apenas
quando a versão fixada da ferramenta omite entidades nunca executadas. Verificou-se
que a versão utilizada do JaCoCo lista toda classe recebida, inclusive as nunca
executadas e as sem código; por isso, para o JaCoCo, a ausência de um arquivo no
relatório invalida a condição.

No coverage.py a entidade nativa é o próprio arquivo, de modo que o mapeamento é
direto e o filtro é a lista de arquivos da janela. O denominador vem da análise
que a ferramenta faz de cada arquivo, que informa quais instruções existem,
quais foram executadas e quais a configuração excluiu; nenhum número é inferido
do nome de um contador, e o adaptador ainda confere se o resumo do relatório
concorda com as listas que ele resume.

Três comportamentos da versão fixada foram medidos na fixture e determinaram o
desenho. Primeiro, um arquivo que a suíte nunca importa é omitido do relatório
de uma execução restrita, ao contrário do JaCoCo; esse é exatamente o caso em
que a proposta admite o zero validado, obtido pela reconciliação com o
inventário. Segundo, a execução de referência precisa receber as raízes de
produção da unidade para analisar também os arquivos que a suíte nunca importa;
sem isso o inventário perderia esses arquivos silenciosamente. Terceiro, quando
as duas opções são passadas juntas, a opção de raízes prevalece e a lista de
arquivos é ignorada, o que anularia a restrição sem qualquer mensagem de erro;
por isso o roteiro de execução usa uma ou outra, nunca as duas.

As exclusões são congeladas na imagem, e não lidas do repositório analisado: o
roteiro sempre aponta para o arquivo de configuração da imagem, de modo que um
repositório não possa alterar o que conta como linha executável. As linhas
excluídas de cada arquivo são registradas no inventário e comparadas a cada
execução restrita; uma divergência invalida a condição. Ao escrever essa
configuração descobriu-se um efeito silencioso: o caractere de comentário do
formato de configuração consome o padrão de exclusão quando ele inicia a linha,
o que esvaziaria a lista e desligaria as exclusões sem erro. O padrão é escrito
com uma classe de caracteres para evitá-lo, e há teste que verifica tanto o
arquivo de configuração quanto o número de linhas excluídas na execução real.

### 8.3. O que foi implementado

- o ambiente de execução do repositório de teste, com o JDK, o executor de
  testes e o JaCoCo fixados por digest e por somas de verificação;
- o perfil de ferramenta do JaCoCo, com os comandos de referência, de prova
  restrita e de execução, e com as evidências da prova real;
- o mapeamento de arquivos para classes, a materialização do filtro de cada
  janela e a escolha do arquivo da prova restrita;
- a leitura estrutural do relatório e dos dados de execução do JaCoCo;
- a comprovação da restrição, a contagem de linhas por arquivo e a
  reconciliação com o inventário;
- as linhas dos conjuntos de dados de mapeamento e de resultados de cobertura.

A etapa conta com 48 testes automatizados: 42 sobre saídas reais do JaCoCo
preservadas no repositório, sem necessidade de contêiner, e 6 que executam o
JaCoCo em contêiner sobre o repositório de teste. Na prova restrita, todos os
testes da suíte foram executados, mas apenas a classe do arquivo selecionado foi
instrumentada, conforme registrado pelos dados de execução. A capacidade de
detectar defeitos foi verificada com 45 alterações deliberadas, todas
detectadas; duas delas, no roteiro que executa o JaCoCo, simulam um filtro
ignorado e um relatório não restrito, e só são percebidas pelas evidências
nativas da execução real.

Da integração do coverage.py foram implementados:

- um segundo repositório de teste, em Python, com as mesmas datas do primeiro,
  de modo que as duas linguagens produzam as mesmas cinco janelas;
- o ambiente de execução com o interpretador fixado por digest e todas as
  bibliotecas fixadas por soma de verificação, incluindo as transitivas;
- a configuração congelada das exclusões e o roteiro que aplica o filtro na
  coleta e preserva a listagem dos arquivos efetivamente medidos;
- o perfil da ferramenta, o inventário de instruções e exclusões, o mapeamento
  direto de arquivo para entidade e o normalizador;
- a descrição da estrutura do relatório nativo, que a ferramenta não publica,
  como documento de referência do formato.

Essa parte conta com 37 testes automatizados: 30 sobre saídas reais preservadas
no repositório e 7 que executam a ferramenta em contêineres reais, cobrindo a
execução de referência, a prova restrita, as cinco janelas, a comparação com o
resultado derivado da janela completa e a retomada. A capacidade de detectar
defeitos foi verificada com 24 alterações deliberadas, todas detectadas; duas
delas só foram detectadas após corrigir um teste que aceitava a rejeição pela
regra errada e após remover uma verificação redundante do adaptador.

A integração exigiu uma correção no executor em contêiner: com o sistema de
arquivos somente leitura, e sem uma pasta temporária gravável, uma suíte Python
não executa, porque o executor de testes cria arquivos temporários. Verificou-se
também que as pastas montadas do hospedeiro não substituem essa necessidade, já
que o padrão usado pelas bibliotecas padrão, criar e imediatamente desvincular o
arquivo, falha nelas. O executor passou a fornecer uma pasta temporária privada,
em memória, descartada com o contêiner.

### 8.4. Ferramentas e componentes utilizados

- JaCoCo 0.8.15, agente e interface de linha de comando;
- Eclipse Temurin 21.0.12, como JDK;
- JUnit Platform Console 6.1.3, como executor de testes;
- coverage.py 7.16.1 e pytest 9.1.1, sobre Python 3.12.14;
- os escopos da etapa de extração temporal, o executor em contêiner, a raiz de
  artefatos e os serviços do fluxo das etapas anteriores.

### 8.5. Decisões e justificativas

| Decisão | Justificativa |
|---|---|
| Mapeamento obtido do relatório de referência | O nome do arquivo não identifica todas as classes que ele declara |
| Filtro com lista explícita de classes | Padrões com curinga podem alcançar classes de outros arquivos |
| Relatório gerado apenas com as classes filtradas | A proposta exige que o relatório também respeite o escopo |
| Comprovação pelos dados de execução | A ausência em um relatório filtrado, isoladamente, não comprova a restrição |
| Contagem de linhas por arquivo-fonte | A soma por classe contaria duas vezes linhas compartilhadas |
| Arquivo ausente do relatório invalida a condição | A versão fixada do JaCoCo nunca omite uma classe recebida |
| Compilação direta e executor de testes em linha de comando no repositório de teste | Ambiente pequeno, sem acesso à rede durante a execução |
| Arquivo ausente do relatório do coverage.py conta como zero validado | A versão fixada omite o arquivo que a suíte nunca importa, situação que a proposta prevê |
| Execução de referência com as raízes da unidade e execução restrita com a lista de arquivos | São opções distintas da ferramenta, e passá-las juntas anula a restrição |
| Exclusões congeladas na imagem | O repositório analisado não pode alterar o que conta como linha executável |
| Estrutura do relatório do coverage.py descrita no repositório | A ferramenta não publica um esquema, e o formato precisa de um documento de referência |
| Pasta temporária privada no contêiner | Sem ela uma suíte Python não executa com sistema de arquivos somente leitura, e as pastas montadas não servem para arquivos temporários desvinculados |

### 8.6. Dados produzidos

Esta etapa não produziu dados do piloto. As saídas reais das duas ferramentas
sobre os repositórios de teste foram preservadas como exemplos nativos e
evidência dos perfis correspondentes.

Como verificação, as cinco janelas de cada repositório de teste foram medidas em
execuções reais. No repositório Java, a janela completa tem 10 arquivos e 24
linhas executáveis, com 19 cobertas, e a janela de 3 meses tem 3 arquivos e 7
linhas, com 5 cobertas. No repositório Python, com a mesma estrutura de janelas,
a janela completa tem 10 arquivos e 41 instruções, com 33 cobertas, e a de 3
meses tem 3 arquivos e 12 instruções, com 10 cobertas. Os números não são
comparáveis entre linguagens, porque as unidades contadas são diferentes, e não
sustentam conclusão alguma: os repositórios são artificiais e existem para
exercitar casos difíceis de mapeamento.

### 8.7. Limitações conhecidas

- A integração com projetos compilados por Maven, caso dos candidatos Java da
  fila, será exercitada no perfil real do projeto selecionado.
- O roteiro de execução do repositório Python conhece o layout desse
  repositório, como a pasta do pacote; o perfil do projeto real precisará de um
  roteiro correspondente.
- Classes cujo pacote não corresponde à pasta do arquivo-fonte não podem ser
  atribuídas e reprovam a capacidade.
- As duas ferramentas contam unidades diferentes, linhas com instruções e
  instruções analisadas, de modo que os percentuais não são comparáveis entre as
  linguagens; o piloto compara janelas dentro de uma mesma unidade.

### 8.8. Referências

- Tasks T07 e T10 do [plano de implementação](temporal-analysis-implementation-plan-pt-br.md)
  e Seções 4.3 e 5.1 da [proposta do piloto](temporal-analysis-pilot-pt-br.md).
- [Guia técnico da T07](../../tools/temporal-analysis/docs/t07-jacoco-coverage-pt-br.md).
- [Guia técnico da T10](../../tools/temporal-analysis/docs/t10-coverage-py-pt-br.md).

## 9. Testes de mutação

**Situação:** pendente (tasks T11 a T15).

Conteúdo previsto: seleção do alvo de mutação, integração do PIT e qualificação
da ferramenta de mutação para Python.

## 10. Localização de falhas baseada em espectro

**Situação:** pendente (tasks T16 a T20).

Conteúdo previsto: reprodução de defeitos do Defects4J e do BugsInPy, coleta de
espectro com Jaguar e CharmFL e cálculo das métricas.

## 11. Fluxo integrado e relatório

**Situação:** em andamento. O núcleo do diagnóstico offline foi concluído em
21/09/2026 (task T08) e o primeiro fluxo completo, da qualificação ao resumo, foi
validado na mesma data com a trilha de cobertura Java (task T09); a integração
dos quatro estágios (tasks T21 a T23) e as verificações cruzadas com o relatório
final (task T24) estão pendentes.

### 11.1. Objetivo da etapa

O piloto pode parar em qualquer ponto: um candidato pode ser reprovado na
qualificação, uma ferramenta pode falhar, uma condição pode ser interrompida.
Mesmo assim, é preciso haver um documento que explique o que foi obtido, o que
falta e por quê, sem executar nada novamente. O objetivo desta primeira parte foi
construir esse diagnóstico, de forma que ele funcione em qualquer etapa, não
dependa de rede nem de contêineres e não confunda ausência de dado com medida
igual a zero.

A segunda parte teve um objetivo diferente e complementar: verificar, com uma
ferramenta real e antes de escrever os demais adaptadores, se as peças
construídas isoladamente se encaixam. Mineração do histórico, execução isolada,
adaptador de cobertura e relatório haviam sido validados cada um por seus
próprios testes; faltava exercitar o caminho inteiro — minerar as cinco janelas
de uma unidade, materializar cinco filtros, executar cinco contêineres,
normalizar cada execução, comparar cada janela restrita com a visão derivada da
janela completa e produzir o resumo. Um defeito de integração descoberto nesse
ponto custa uma correção; descoberto depois de mais três adaptadores, custa
quatro.

### 11.2. Descrição da abordagem

O relatório descobre a etapa alcançada procurando, na raiz de artefatos, o
manifesto mais avançado existente: bloqueado, qualificado ou preliminar. O
manifesto encontrado é validado pelos schemas e pelas regras semânticas; um
manifesto inválido é registrado como tal e não é utilizado como evidência.

Em seguida, o relatório aplica o catálogo de regras definido pelo plano. Cada
regra produz uma linha do conjunto de dados de validação, com um de quatro
estados: válida, inválida, bloqueada ou não aplicável. O estado bloqueado é o
que distingue ausência de erro: uma regra sem entrada não é aprovada nem
reprovada, apenas registra que não pôde ser aplicada. As regras cujas entradas
pertencem a etapas ainda não implementadas permanecem bloqueadas com o motivo
escrito, de modo que o catálogo esteja completo desde o início.

As verificações que o núcleo já aplica são a estrutura do manifesto, a
existência de todos os caminhos que ele referencia, a conformidade de cada
conjunto de dados presente com seu contrato e suas chaves, o aninhamento e a
diferenciação das janelas, a completude de cada condição, a compatibilidade do
código de saída preservado com o declarado na condição, a completude do
mapeamento, o uso do filtro registrado e o recálculo dos percentuais de
cobertura a partir dos contadores.

Para cada uma das 30 condições, o relatório informa se existe um resultado
completo preservado, se a última tentativa falhou ou se a condição nunca foi
executada, e aponta o caminho relativo da evidência correspondente. As seis
combinações obrigatórias de linguagem e trilha aparecem sempre, mesmo quando
nenhuma unidade foi selecionada; uma combinação não executada é registrada como
bloqueada, e não como inválida.

A decisão final é conservadora: o experimento principal só recebe `go` quando
nenhuma regra está inválida ou bloqueada, as 30 condições são válidas, as seis
trilhas estão validadas e existe confirmação humana registrada. Qualquer outra
situação produz `no-go`, com um motivo identificável, derivado da primeira regra
quebrada. A confirmação humana é lida de um registro que nenhum comando escreve
e nunca transforma evidência incompleta em aprovação.

O resumo é gravado no formato fixo de seis seções definido pelo plano: decisão,
matriz das seis combinações, condições, resultados por janela, validações e
falhas, e limites. Ele é escrito em português, por ser o documento destinado à
leitura humana e ao aproveitamento na monografia, enquanto os identificadores
dos conjuntos de dados permanecem como registrados. Todo caminho citado no
resumo é relativo à raiz e aponta para um arquivo existente.

O fluxo completo foi organizado como um conjunto de serviços, e não como um
programa de demonstração: são as mesmas funções que os comandos da interface de
linha de comando invocarão, o que evita que exista um caminho experimental ao
lado do caminho oficial. São quatro serviços. A qualificação executa a medição da
unidade inteira, constrói o inventário de arquivos e linhas elegíveis que servirá
de denominador para todas as janelas e, em seguida, executa uma prova restrita a
um único arquivo; essa prova exige que a medição restrita reproduza exatamente os
contadores que a medição completa obteve para aquele arquivo, já que restringir a
instrumentação não pode alterar o que a suíte executa. A consolidação preserva os
escopos da unidade, materializa um arquivo de filtro por janela, registra o
mapeamento entre arquivos e entidades nativas e produz as cinco condições. A
execução aplica, para cada condição, a única ação que o estado da pasta permite,
e normaliza a saída nativa. O relatório é o diagnóstico offline já descrito.

O acesso à ferramenta acontece por um contrato de adaptador declarado como um
conjunto de funções, sem hierarquia de classes, conforme o plano determina. O
coordenador não importa nenhum módulo de ferramenta: ele recebe a instância
correspondente à trilha e à linguagem da unidade. Esse desenho é o que permitirá
acrescentar as demais ferramentas sem reescrever o fluxo.

A comparação entre a janela restrita e a visão derivada da janela completa segue
os três itens exigidos pela proposta: conjunto de arquivos, contadores por
arquivo e percentuais recalculados. A situação do arquivo no relatório não entra
na comparação, porque uma ferramenta que omite do relatório um arquivo nunca
executado informa os mesmos contadores sob outra situação, e reprovar por isso
criaria uma exigência que a proposta não faz. A visão derivada existe apenas em
memória e nunca substitui uma execução restrita real.

A retomada segue a tabela de recuperação do plano. Um resultado já selado nunca
faz a ferramenta executar de novo: as linhas dos conjuntos de dados são
reconstruídas a partir dos artefatos nativos preservados, e não de um arquivo de
dados anterior, porque esses conjuntos são projeções e as fontes são os artefatos.
Uma tentativa interrompida com recibo e saídas completas é normalizada e selada
sem nova execução; uma tentativa sem recibo é selada como falha técnica, único
caso que autoriza uma segunda tentativa; um contêiner ainda ativo ou um resultado
ilegível interrompem o fluxo para decisão humana.

### 11.3. O que foi implementado

- a descoberta da etapa alcançada e a validação do manifesto correspondente;
- a aplicação do catálogo de regras, com registro explícito das que não puderam
  ser aplicadas;
- a classificação das 30 condições e das seis combinações obrigatórias;
- o recálculo dos percentuais de cobertura e a agregação por unidade e janela,
  excluindo resultados marcados como inválidos;
- a decisão conservadora, com motivo e próxima ação permitida;
- a gravação das duas projeções: o conjunto de dados de validação e o resumo.

A etapa conta com 27 testes automatizados, que constroem raízes de artefatos em
pastas temporárias e cobrem raiz vazia, manifesto malformado, qualificação
interrompida, conjunto de dados vazio, resultado inválido, segunda tentativa,
código de saída inesperado, janelas que quebram as regras, mapeamento fora da
janela, filtro divergente e confirmação humana aprovada, recusada e ausente. A
capacidade de detectar defeitos foi verificada com 30 alterações deliberadas no
código: 29 foram detectadas, após o reforço de três testes, e a restante revelou
uma verificação redundante, que foi removida.

Do fluxo completo foram implementados:

- os quatro serviços descritos acima, com o contrato de adaptador por funções e a
  instância correspondente ao JaCoCo;
- a comparação entre cada janela restrita e a visão derivada da janela completa;
- a classificação das falhas de uma tentativa, distinguindo falha técnica, falha
  de ferramenta e evidência inválida, já que apenas a primeira autoriza repetir;
- a retomada completa, sem nova execução da ferramenta.

Essa parte conta com 30 testes automatizados: 23 executam o fluxo inteiro contra
um contêiner simulado, que deriva cada execução do relatório nativo preservado da
fixture, e 7 executam o fluxo real, em contêineres, sobre a fixture Java. O
simulado permite exercitar os caminhos de falha que a ferramenta real não produz
espontaneamente; o real é a prova da ferramenta e é ignorado quando não há
ambiente de contêiner disponível. A capacidade de detectar defeitos foi
verificada com 26 alterações deliberadas, todas detectadas; duas delas apenas
após substituir uma verificação redundante da prova restrita pela comparação de
contadores descrita acima e após o teste do resumo passar a conferir os valores
de cobertura apresentados.

A execução do fluxo completo também revelou um defeito no diagnóstico offline:
uma condição de uma trilha ainda não implementada era reprovada por falta de
mapeamento, quando o correto era bloqueá-la por ausência de entrada, como já
ocorria na regra vizinha. A regra passou a distinguir a condição sem nenhuma
linha de mapeamento, que fica bloqueada, da condição parcialmente mapeada, que
continua inválida. Uma condição jamais mapeada segue impedindo a decisão
favorável, porque nunca terá resultado válido.

### 11.4. Ferramentas e componentes utilizados

- os schemas e regras semânticas dos documentos, os oito contratos de dados, a
  raiz de artefatos e as regras de janelas das etapas anteriores;
- o executor de contêineres, a mineração de histórico e o adaptador do JaCoCo das
  etapas anteriores, com a fixture Java determinística e sua imagem fixada por
  digest;
- biblioteca padrão do Python; o diagnóstico e o resumo não dependem de rede nem
  de contêiner, e as execuções reais dependem apenas de um runtime OCI local.

### 11.5. Decisões e justificativas

| Decisão | Justificativa |
|---|---|
| Catálogo completo desde o início, com regras bloqueadas | O documento mostra o que falta e sustenta a decisão conservadora |
| Motivo da decisão derivado da primeira regra quebrada | Produz um identificador estável, comparável entre execuções |
| Distinção entre bloqueado e inválido na decisão final | Falta de evidência e evidência incorreta exigem ações diferentes |
| Resumo em português | É o documento lido por pessoas e aproveitado na monografia |
| Caminhos verificados pela convenção dos nomes de campo | Novos campos de caminho passam a ser verificados sem alterar o relatório |
| Leitura dos resultados pelo conjunto de dados de execuções | Essa projeção já é reconstruída a partir das fontes preservadas |
| Fluxo implementado como serviços, e não como demonstração | Os comandos usarão as mesmas funções; não existe caminho experimental paralelo |
| Contrato de adaptador declarado por funções | Atende à exigência do plano de não impor hierarquia de classes e isola o coordenador das ferramentas |
| Prova restrita compara contadores com a medição completa | Verificar apenas o arquivo reportado era redundante; a comparação de contadores é a evidência de que a restrição funcionou |
| Situação do arquivo fora da verificação cruzada | A proposta exige arquivos, contadores e percentuais; a situação difere legitimamente entre ferramentas |
| Renormalização na retomada | Os conjuntos de dados são projeções; as fontes são os artefatos nativos preservados |
| Suíte com falha classificada como falha de ferramenta | Apenas a falha técnica autoriza repetição; repetir uma suíte que falha não muda o resultado |

### 11.6. Dados produzidos

O diagnóstico produz, a cada execução, o conjunto de dados de validação e o
resumo do piloto, ambos reconstruíveis a partir das fontes preservadas.

A validação do fluxo completo produziu os primeiros resultados de cobertura do
projeto, sobre a fixture Java: a janela completa tem 10 arquivos e 24 linhas
elegíveis, com 19 cobertas, enquanto a janela de 3 meses tem 3 arquivos e 7
linhas elegíveis, com 5 cobertas; as janelas de 6, 9 e 12 meses ficam entre esses
extremos. Cada janela restrita coincidiu exatamente com a visão derivada da
janela completa. Esses números ilustram a pergunta da pesquisa, mas não a
respondem: a fixture é artificial e foi construída para exercitar casos difíceis
de mapeamento, e o piloto real usa repositórios de produção.

### 11.7. Limitações conhecidas

- Os agregados de mutação e de localização de falhas dependem das etapas
  correspondentes; até lá, o resumo informa que não são calculáveis e por quê.
- O catálogo completo de regras e o registro das verificações cruzadas como
  linhas de validação pertencem à etapa final do relatório; a comparação já é
  executada pelo fluxo, mas ainda não vira regra registrada.
- O fluxo foi validado com uma unidade e uma trilha; a generalização para as
  quatro unidades e as 30 condições pertence às tasks de integração.
- A segunda tentativa não é acionada automaticamente, por exigência da proposta:
  ela é solicitada pelo operador.
- A interface de linha de comando ainda não invoca o diagnóstico nem os serviços
  do fluxo.
- Enquanto houver regras bloqueadas por etapas pendentes, a prontidão técnica
  não pode ser verdadeira; esse é o comportamento conservador pretendido.

## 12. Execução do piloto e resultados

**Situação:** pendente (task T25).

Conteúdo previsto: execução das 30 condições nas filas reais e registro dos
resultados e da decisão final.
