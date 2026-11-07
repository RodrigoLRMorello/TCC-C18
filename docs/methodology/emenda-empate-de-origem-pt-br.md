# Emenda à Seção 4.1: empate de origem que não altera janelas

> **Situação:** emenda aplicada à implementação do piloto em 04/11/2026, para permitir a rodada de
> cobertura em repositórios em que a regra original bloqueia a mineração sem efeito sobre o resultado.
> Aguarda registro formal do orientador.

## 1. Texto original

A Seção 4.1 da [proposta do piloto](../methodology/temporal-analysis-pilot-pt-br.md) determina:
"Empate de origem ou proveniência não demonstrável reprova o candidato, sem escolher uma origem
arbitrariamente."

## 2. Texto emendado

Um empate de origem reprova o candidato somente quando a escolha entre as origens empatadas **altera a
janela de algum arquivo da linhagem**. Se, para todas as janelas, o arquivo pertence ou não pertence à
janela independentemente da origem escolhida, o empate não afeta nenhum escopo e o candidato segue.

## 3. Por que a emenda preserva o objetivo da regra

A regra existe para que o resultado não dependa de uma escolha arbitrária. A emenda mantém essa
garantia, e o critério de reprovação passa a ser o efeito da escolha sobre os escopos, e não a mera
existência de empate. Um empate que não move nenhum arquivo entre janelas não pode alterar nenhuma
medição.

## 4. Como é verificado

Para cada empate, por arquivo da linhagem:

- a data da modificação mais recente sob a origem escolhida;
- a data da modificação mais recente sob a origem alternativa, com o histórico de `git log
  --first-parent` da origem alternativa antes do commit do empate;
- o próprio commit do empate conta com sua data, por ser uma renomeação elegível.

Há mudança de janela quando algum corte (3, 6, 9 ou 12 meses) separa as duas datas mais recentes. Se a
origem alternativa não tem histórico para comparar, conta como mudança, pois não pode ser demonstrada
inócua.

Implementação: `tie_changes_windows` em `tools/temporal-analysis/temporal_analysis/temporal_scopes.py`.
Testes: `TestTieWindows` em `tools/temporal-analysis/tests/test_temporal_scopes.py`.

## 5. Efeito na rodada

A emenda reduz os bloqueios por empate. Em cada repositório afetado, o registro deve indicar quantos
empates foram verificados e quantos alteraram alguma janela.

## 6. Limitações

- O histórico da origem alternativa vem de `git log` dos commits que tocam o caminho, sem o critério de
  conteúdo da detecção de cópias, o que pode superestimar modificações.
- A emenda vale para todos os repositórios da rodada, sem exceção, para manter a comparabilidade.
