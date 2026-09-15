# Metodologia e Progresso da Implementação do Piloto

> **Situação:** em andamento. A etapa de arquitetura da ferramenta (task T01)
> foi concluída em 14/09/2026; as demais etapas estão pendentes.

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

**Situação:** pendente (task T02).

Conteúdo previsto: contratos dos manifestos preliminar, qualificado e bloqueado,
e dos perfis de projeto e de ferramenta, que descrevem as unidades
experimentais, os ambientes e os comandos de cada ferramenta.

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
