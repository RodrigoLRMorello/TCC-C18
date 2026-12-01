# Execução em EC2

O lançador `python -m mutation_analysis.aws_vm` possui duas fases. `prepare`
valida configuração, escopos, baseline e qualificação técnica. Com triagem
individual válida, registra prontidão automática. `collect` verifica o ambiente
preparado, executa uma coleta oficial por condição distinta e gera relatório e
aceite automático.

```sh
python -m mutation_analysis.aws_vm --phase prepare --config PROJECT.json --output OUTPUT --control PREPARE-CONTROL
python -m mutation_analysis.aws_vm --phase collect --config PROJECT.json --output OUTPUT --control COLLECT-CONTROL
```

Cada control é um diretório novo e externo à saída científica. Os logs e recibos
registram etapas e códigos de saída. Não repetir collect sobre uma tentativa
parcial. Usar outra identidade de tentativa e conservar o diagnóstico pertinente.

O host deve ser Linux x86-64 On-Demand, com IMDSv2 e Docker Linux local. Usar um
usuário de contêiner compatível com o dono dos diretórios do host para permitir
limpeza dos artefatos. Congelar versões, comandos, SHA, operadores, timeouts e
paralelismo. O lançador rejeita mudança de configuração ou ambiente durante a
execução. Execução técnica, aceite e arquivamento permanecem resultados distintos.

O [coordenador de duas VMs](two-vm-coordination-pt-br.md) prepara o snapshot,
clona os alvos remotamente, chama essas fases e transporta os pacotes. A função
IAM precisa de acesso somente aos prefixos do lote; não precisa de exclusão de
objetos. Chaves e credenciais não integram os pacotes ou o Git.
