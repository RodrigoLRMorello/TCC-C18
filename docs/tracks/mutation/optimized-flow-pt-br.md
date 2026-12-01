# Fluxo de execução

A trilha independente fica em `tools/mutation-analysis/`. O contrato registrado
nos artefatos é `mutation-flow`.

1. Fixar SHA, suíte, escopos, imagem, timeouts, operadores e número de workers.
2. Executar `validate`, `scopes`, `baseline` e `qualify`. A baseline completa é
   reaproveitada enquanto suas entradas e evidências permanecerem iguais.
3. Executar `run --mode official`: uma execução por conjunto distinto de
   arquivos. Não é necessário executar `development` antes da coleta oficial.
4. Executar `report --mode official` e auditar o aceite automático. `corpus`
   reúne a situação dos candidatos sem executar as ferramentas.
5. Gerar e conferir o pacote, enviar ao S3, confirmar a integridade e limpar
   apenas os recursos pertencentes à tentativa. Importar e restaurar para auditoria.

A qualificação Python executa uma oportunidade por operador disponível; Java
executa os arquivos representativos da amostra. Se um operador disponível não
tiver mutante executado na amostra Java, a qualificação tenta outros arquivos
enumerados para esse operador, em ordem decrescente de oportunidades e, em caso
de empate, por caminho. As tentativas e seus resultados são auditados; esgotar
os candidatos sem execução mantém o bloqueio. A coleta oficial executa todos
os mutantes elegíveis. Cada mutante permanece isolado. O comando de mutação
mantém os testes do baseline e pode interromper no primeiro teste que o mata.

Janelas iguais usam `reference.json`, com a janela canônica e os arquivos
selecionados. Não geram outra execução nem duplicam totais. Janela vazia não
executa ferramenta e não recebe duração ou escore fictício.

`summary.json` apresenta contagens, escore, duração e comparação com full.
`report.json` mantém os detalhes e referências; `metrics.csv` tem uma linha por
execução canônica. A duração é observada uma vez, sem estimativa de dispersão.

Ver [protocolo](protocol-pt-br.md), [aceite](automatic-decisions-pt-br.md) e
[reprodução](reproducibility-pt-br.md).
