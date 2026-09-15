# Metodologia e Progresso da Implementação do Piloto

> **Situação:** em andamento. A etapa de arquitetura da ferramenta (task T01)
> foi concluída em 14/09/2026, e a etapa de manifestos e perfis de projeto (task
> T02), em 15/09/2026; as demais etapas estão pendentes.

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

**Situação:** pendente (task T03).

Conteúdo previsto: contratos dos oito conjuntos de dados em CSV que registram a
qualificação, os escopos temporais, os mapeamentos, as execuções, os resultados
das três trilhas e a validação.

## 5. Registro e retomada das execuções

**Situação:** pendente (task T04).

Conteúdo previsto: preservação dos artefatos produzidos pelas ferramentas,
controle das tentativas de execução e retomada após interrupções.

## 6. Execução isolada em contêineres

**Situação:** pendente (task T05).

Conteúdo previsto: execução dos comandos em contêineres OCI, com usuário sem
privilégios, rede desabilitada e ambiente identificado por digest.

## 7. Extração temporal

**Situação:** pendente (task T06).

Conteúdo previsto: mineração do histórico pela linha principal e construção dos
escopos `full`, 3, 6, 9 e 12 meses. Os
[experimentos exploratórios](temporal-extraction-experiments-pt-br.md) já
fundamentam várias decisões desta etapa.

## 8. Cobertura de testes

**Situação:** pendente (tasks T07, T09 e T10).

Conteúdo previsto: integração do JaCoCo e do coverage.py, com execução restrita
a cada janela e comparação com o resultado derivado da execução completa.

## 9. Testes de mutação

**Situação:** pendente (tasks T11 a T15).

Conteúdo previsto: seleção do alvo de mutação, integração do PIT e qualificação
da ferramenta de mutação para Python.

## 10. Localização de falhas baseada em espectro

**Situação:** pendente (tasks T16 a T20).

Conteúdo previsto: reprodução de defeitos do Defects4J e do BugsInPy, coleta de
espectro com Jaguar e CharmFL e cálculo das métricas.

## 11. Fluxo integrado e relatório

**Situação:** pendente (tasks T08 e T21 a T24).

Conteúdo previsto: integração dos quatro estágios, verificações cruzadas e
emissão do resumo e da decisão de continuidade.

## 12. Execução do piloto e resultados

**Situação:** pendente (task T25).

Conteúdo previsto: execução das 30 condições nas filas reais e registro dos
resultados e da decisão final.
