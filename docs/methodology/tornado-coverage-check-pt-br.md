# Verificação de cobertura do tornado (coverage.py)

> **Situação:** concluída em 07/10/2026, como primeira execução real do fluxo de cobertura
> Python sobre um projeto de produção. Registro complementar à Seção 8 do
> [progresso da implementação](temporal-analysis-implementation-progress-pt-br.md).
> Não é o resultado oficial do piloto (task T25).

## 1. O que foi verificado

- Repositório: [`tornadoweb/tornado`](https://github.com/tornadoweb/tornado), primeiro candidato Python da fila.
- Âncora: `134305f454506cb707dd3b9f208a44623ef8fbc0` (topo da branch `master`, em 06/10/2026), com 2.863 commits na linha principal.
- Ferramenta: coverage.py 7.16.1 com a configuração congelada do piloto.
- Suíte: a suíte oficial do tornado (`tornado.test.runtests`), com 1.440 testes, executada dentro da imagem do perfil `python-tornado`, sem rede e com sistema de arquivos somente leitura.
- Janelas: `full`, 12, 9, 6 e 3 meses, gerenciadas pelo fluxo do piloto (qualificação, consolidação, execução por condição e verificação cruzada).

Foram feitas **quatro execuções completas** do fluxo, para medir a estabilidade dos números.

## 2. Resultados por execução

Cada linha é uma execução completa. "Cobertas" são as linhas executáveis cobertas.

| Janela | Arquivos | Linhas executáveis | run-1 | run-2 | run-3 | run-4 |
|---|---:|---:|---:|---:|---:|---:|
| full | 35 | 9.689 | 8.131 (83,92%) | 8.131 (83,92%) | 8.131 (83,92%) | 8.131 (83,92%) |
| 12m | 33 | 9.688 | 8.130 (83,92%) | 8.130 (83,92%) | 8.130 (83,92%) | 8.130 (83,92%) |
| 9m | 33 | 9.688 | 8.130 (83,92%) | 8.130 (83,92%) | 8.130 (83,92%) | **8.128 (83,90%)** |
| 6m | 23 | 8.316 | 7.035 (84,60%) | 7.035 (84,60%) | 7.035 (84,60%) | 7.035 (84,60%) |
| 3m | 23 | 8.316 | 7.035 (84,60%) | 7.035 (84,60%) | 7.035 (84,60%) | 7.035 (84,60%) |

**Verificação cruzada** (restrita contra derivada da `full`):

| Execução | 12m | 9m | 6m | 3m | Situação da execução |
|---|---|---|---|---|---|
| run-1 | igual | igual | igual | igual | aprovada |
| run-2 | igual | igual | igual | igual | aprovada |
| run-3 | igual | igual | igual | igual | aprovada |
| run-4 | igual | **diferente** | igual | igual | **reprovada** (código de saída 1) |

As 147 linhas de cada execução foram gravadas em `coverage-results.csv`, com a mesma estrutura do contrato do piloto.

## 3. O caso da run-4

Na run-4, a condição **9m** registrou em `tornado/platform/asyncio.py` duas linhas cobertas a menos do que a execução `full` indica para o mesmo arquivo:

- cobertas: 287 na 9m, contra 289 derivadas da `full`;
- linhas afetadas: **234 e 240**, ambas nos ramos `except RuntimeError` de `add_callback`.

Esses ramos só executam quando um callback chega enquanto o loop asyncio está sendo fechado. É uma corrida de tempo dentro da própria suíte do tornado: a mesma linha foi coberta nas outras três execuções da 9m e nas quatro da `full`. Como a janela 9m é restrita, o filtro não altera o que a suíte executa; a diferença vem da variação da suíte.

Nada no fluxo errou: a verificação cruzada detectou a divergência e marcou a condição como inválida, como a proposta exige. Mas o resultado mostra o seguinte:

- um único arquivo de uma execução de quatro basta para reprovar uma condição;
- a regra do piloto não prevê repetição automática de uma condição que falha na verificação cruzada, então a repetição precisaria ser decidida pelo operador, e registrada.

## 4. Diferença em relação à exploração inicial

Antes do fluxo, a mesma suíte foi rodada direto no host, com coverage.py e a mesma configuração. Na janela `full`, o host registrou 8.130 linhas cobertas, contra 8.131 nas execuções em contêiner. A diferença está em duas linhas de `netutil.py` e três de `iostream.py`, código que depende de rede. O contêiner roda com `--network none`, e o host não.

Ou seja, o ambiente de execução altera, por poucas linhas, o que a suíte cobre. Por isso o piloto congela a imagem e a rede.

## 5. Limitações

- **Quatro execuções são pouco para medir a variação.** Elas mostram que a instabilidade existe, mas não estimam sua frequência.
- **A execução run-1 não tem os artefatos brutos.** Ao reorganizar as pastas para as repetições, a pasta de trabalho da primeira execução foi apagada. Os CSVs de `coverage-results` foram preservados (em `out/run-1/`), mas os `coverage.json` e os logs dela se perderam. As execuções run-2 a run-4 têm todos os artefatos.
- **`autoreload.py` é subestimado.** Os testes dele rodam em um processo filho que o coverage.py não acompanha. O arquivo aparece como zero validado em todas as janelas, o que não reflete a cobertura real.
- **Os números não são comparáveis com Java.** As unidades são diferentes (instruções analisadas pelo coverage.py e linhas com instruções pelo JaCoCo).

## 6. Próximos passos sugeridos

1. Repetir a execução algumas dezenas de vezes, para estimar a frequência da corrida em `asyncio.py`.
2. Decidir se a suíte do tornado deve ser executada com um controle de tempo mais estrito, ou se a corrida é aceita como variação e a regra de repetição é explicitada na proposta.
3. Registrar a decisão no protocolo antes de rodar a matriz oficial (T25).

## 7. Reprodução

Os scripts de exploração ficam fora do repositório, em `~/Repositories/pilot-repos/exploration/`:

- `mine_windows.py`: mineração das janelas (passo 1.2);
- `run_flow.py <rótulo>`: fluxo completo (passos 3.x), com saída em `out/<rótulo>/`;
- `repeat.sh`: repete o fluxo para as execuções run-2 a run-4;
- `compare_windows.py`: comparação de arquivo por arquivo da exploração (passo 1.7).

A imagem é construída a partir de [`profiles/python-tornado/`](../../tools/temporal-analysis/profiles/python-tornado/).
