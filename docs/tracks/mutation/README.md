# Experimentos de mutação

[Documentação do TCC-C18](../../README.md)

## Entender o experimento

- [Protocolo de mutação](protocol-pt-br.md) reúne as regras de seleção, janelas temporais, execução e métricas.
- [Perfis de operadores](operator-profiles-pt-br.md) descreve os operadores usados por PIT e Cosmic Ray.
- [Decisões automáticas](automatic-decisions-pt-br.md) explica os critérios de prontidão e aceite científico.

## Executar ou depurar uma coleta

- [README da ferramenta](../../../tools/mutation-analysis/README.md) reúne instalação, comandos e testes.
- [Fluxo de execução](optimized-flow-pt-br.md) descreve as etapas da preparação à importação.
- [Arquitetura da ferramenta](architecture-pt-br.md) explica as responsabilidades dos componentes.
- [Execução em EC2](aws-vm-pt-br.md) e [coordenação em duas VMs](two-vm-coordination-pt-br.md) documentam a execução individual e em lote.
- [Transporte pelo S3](s3-transport-pt-br.md) descreve o envio, os recibos e a importação pelo bucket.

## Acompanhar a campanha

- [Controle dos projetos](controle-projetos-pt-br.md) registra a última observação documentada de cada projeto, incluindo qualificação, coleta, aceite e importação.

## Consultar resultados ou reproduzir uma coleta

- [Análise dos resultados parciais](results-pt-br.md) compara economia de tempo, escore e retenção de mutantes por linguagem, projeto e janela.
- [Apresentação visual dos resultados](results/index.html) resume os dados e as conclusões para discussão com o grupo.
- [Coleção de resultados](../../../data/experiments/mutation/README.md) explica a estrutura dos pacotes. O [catálogo](../../../data/experiments/mutation/catalog.csv) localiza cada tentativa importada e seu pacote.
- [Guia de reprodução e restauração](reproducibility-pt-br.md) explica como verificar e restaurar um pacote.
- [Registros de validação](../../../data/experiments/mutation-validation/README.md) reúnem os registros por projeto e indicam onde recuperar evidências de falhas ou cancelamentos.

## Histórico

- [Conciliação da campanha em 2 de novembro de 2026](status-pt-br.md).
