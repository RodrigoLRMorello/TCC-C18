# Fechamento do piloto com duas VMs

O lote `mutation-pilot-2026-10-31` concluiu execução, aceite automático, upload,
limpeza, importação local e restauração de HTTPX e Commons CSV. As duas EC2
foram confirmadas como paradas. A restauração ocorreu localmente em Linux/Docker,
sem reexecutar mutantes e sem reiniciar as VMs.

Este piloto valida a integração do fluxo de execução única com projetos reais.
Usa as âncoras anteriores; não constitui a coleta final com seleção por data de
corte comum, que ainda será implementada.

| Projeto | Execuções independentes | Mutantes em full | Mortos | Sobreviventes | Timeout | Sem cobertura | Escore bruto | Tempo de mutação full |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| HTTPX | 5 | 625 | 433 | 190 | 2 | 0 | 69,50% | 4.184,39 s |
| Commons CSV | 4 | 910 | 857 | 41 | 11 | 1 | 95,33% | 365,40 s |

Todas as condições independentes têm somente `rep-1`. HTTPX executou full e
3/6/9/12 meses; em Commons CSV, 12 meses compartilha a medição de 9 meses por
selecionar os mesmos arquivos. Os perfis congelados têm 20 operadores Python e
11 Java. Os hashes dos manifestos locais correspondem aos recibos de transporte
e aos resultados finais dos workers.

Timeouts permanecem inconclusivos. Commons CSV apresenta uma mudança de
classificação em cada comparação de 6/9/12 meses com full; a janela de 12 meses
reutiliza a de 9 e não representa outra observação independente. Uma execução
não permite estimar estabilidade de classificação ou variabilidade dos tempos.
Os escores usam populações distintas por linguagem e não devem ser agregados.

## Resultados recuperados

- [HTTPX: resumo](../../mutation/mutation-pilot-2026-10-31/httpx/attempt-1/summary.json) e [métricas](../../mutation/mutation-pilot-2026-10-31/httpx/attempt-1/metrics.csv).
- [Commons CSV: resumo](../../mutation/mutation-pilot-2026-10-31/commons-csv/attempt-1/summary.json) e [métricas](../../mutation/mutation-pilot-2026-10-31/commons-csv/attempt-1/metrics.csv).
- Os mesmos diretórios contêm os sete arquivos de cada pacote, incluindo
  evidência nativa e ambiente reproduzível compactados. Os arquivos grandes usam
  Git LFS; nenhuma publicação remota Git/LFS foi realizada neste fechamento.
- Os recibos S3 ficam em `mutation-transfers/mutation-pilot-2026-10-31/`, separados
  dos pacotes imutáveis e do catálogo.

## Comprovação e ocorrências

[validation.json](validation.json) reúne identidades, hashes, resultados,
advertências e tempos. [httpx-restoration.json](httpx-restoration.json) e
[commons-csv-restoration.json](commons-csv-restoration.json) comprovam o uso do
controlador arquivado, o aceite e a evidência inalterada.
[evidence.tar.gz](evidence.tar.gz) preserva logs, scripts da prova, registros
finais dos workers/EC2 e diagnóstico das ocorrências locais.

No Windows, a limpeza temporária de Commons CSV foi bloqueada depois da
publicação do pacote e do catálogo, impedindo a gravação do recibo local. O
pacote foi revalidado e o recibo canônico foi recuperado do S3 e comparado com
seus hashes e totais. Essa recuperação não repetiu a coleta científica.

A primeira restauração de HTTPX foi bloqueada porque o bind mount Windows
expôs arquivos como executáveis. A segunda tentativa usou cópias Linux com os
modos do manifesto. Os bytes originais foram conferidos; nenhuma verificação
foi removida. Ambos os projetos passaram pela restauração completa.

As ocorrências são limitações operacionais da recuperação local observada.
O fechamento não comprova ausência de intervenções em todos os ambientes nem
substitui a validação dos próximos projetos. O código de produção permaneceu
inalterado. O tempo total dos workers inclui preparação, pacote, upload e
limpeza; os valores de full da tabela medem somente a mutação dessa condição.
Os custos efetivamente cobrados pela AWS não foram apurados.

## Próxima etapa

Definir a data de corte comum e implementar a escolha automática do último
commit da branch principal até essa data, com registro e congelamento do SHA.
Depois, atualizar os insumos para as novas âncoras e coletar os repositórios,
incluindo HTTPX e Commons CSV, sob o critério final. Estes pacotes permanecem
preservados com suas âncoras originais.
