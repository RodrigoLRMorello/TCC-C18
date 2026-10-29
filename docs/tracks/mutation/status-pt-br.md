# Estado atual da trilha de mutação

**Piloto encerrado e restaurado em 29/10/2026:** HTTPX/Python e Commons
CSV/Java concluíram coleta oficial, aceite automático, arquivamento S3 e
limpeza. Os dois pacotes foram importados na coleção do projeto e restaurados
em Linux com auditoria do controlador preservado: `verified`, `accepted` e
`evidence_unchanged=true`. HTTPX tem 15 repetições oficiais; Commons CSV tem 12,
com a janela 12 compartilhando 9. Seus inconclusivos e divergências toleradas
continuam preservados. Ver [resultado, limites e limpeza da branch](two-vm-pilot-validation-2026-10-29.md).

**Preparação do piloto em 28/10/2026:** insumos concretos de HTTPX e Commons
CSV montados, fontes conferidas contra Git e Dockerfiles independentes de
imagens locais anteriores. Configurações, perfis e prévia de distribuição
foram verificados localmente. A autenticação AWS foi confirmada, com Free plan
ativo e US$193,57 de créditos na consulta. AMI, rede, chave EC2, bucket e cota
foram inventariados. O usuário escolheu duas `m7i-flex.large` de 8 GiB com
discos gp3 de 60 GiB. As duas EC2 e o profile IAM foram provisionados; SSH
autenticado e UID/GID `1000:1000` foram conferidos. O piloto foi disparado;
ambos os workers confirmaram início e avançaram para `prepare/qualify`, com
heartbeat atualizado.
Essas eram as últimas etapas observadas na preparação. O encerramento e a
restauração foram confirmados posteriormente, conforme o registro acima.
Ver [registro da preparação](two-vm-pilot-preparation-2026-10-28.md).

**Coordenação em 28/10/2026:** implementados `batch start`, `status`, `logs` e
`fetch`, com duas filas fixas, worker sequencial, pacote/S3, limpeza restrita
após confirmação e solicitação de parada preservando EBS. O
[guia operacional](two-vm-coordination-pt-br.md) descreve configuração e falhas.
A [validação técnica](two-vm-coordination-validation-2026-10-28.md) usa fixtures;
o piloto real foi iniciado posteriormente, conforme o registro acima. A prova
completa de duas EC2 foi concluída posteriormente para o par do piloto.

**Coordenação de duas VMs — especificação de 25/10/2026:** proposta documentada
com disparo AWS CLI/SSH, listas fixas independentes, acompanhamento no S3 e
importação serial dos pacotes. A implementação posterior está registrada acima.
Ver [especificação](two-vm-coordination-spec-pt-br.md).

**Prova remota Git LFS em 25/10/2026:** quatro objetos, totalizando 68.245.217
bytes, foram enviados e recuperados em cache separado inicialmente vazio.
SHA-256, tamanhos e os dois pacotes completos passaram na verificação.
Não houve commit, alteração de referências ou do índice. A recuperação por
clone comum depende da publicação dos ponteiros e metadados em commit.
O [registro da prova](lfs-live-validation-2026-10-25.md) detalha esse limite.

**Prova real S3 em 25/10/2026:** aprovados pacote diagnóstico pequeno e pacote
Python de fixture nativa com multipart de nove partes. Envio e importação
idempotentes, releitura SHA-256 e proteção condicional do recibo foram
verificados na AWS. Foram preservados 14 objetos, sem nova coleta científica.
O [registro da prova](s3-live-validation-2026-10-25.md) reúne evidências e limites.

**Bucket em 25/10/2026:** criado o bucket dedicado em `us-east-2`, com
configurações privadas, SSE-S3, HTTPS e lifecycle de multipart incompleto
relidos da AWS. A listagem confirmou que está vazio. O
[registro da preparação](s3-bucket-2026-10-25.md) preserva destino e recibos.
A prova do transporte foi concluída posteriormente, conforme o registro acima.

**Transporte em 25/10/2026:** implementados envio S3 com releitura SHA-256,
recibo condicional e importação remota reutilizando o importador local.
Os arquivos compactados da coleção usam Git LFS e os documentos preservam
seus bytes entre plataformas. O [guia de transporte](s3-transport-pt-br.md)
registra decisões, comandos e limites. A suíte Linux passou com 293 aprovações
e 19 casos ignorados; a prova real de Git LFS passou localmente no Windows.
O [registro](s3-transport-validation-2026-10-25.md) distingue esses resultados
da prova real no S3 registrada acima. Provisionamento, lote de duas VMs e limpeza
continuam posteriores.

**Atualização de 25/10/2026:** implementada a política fixa
`automatic-decisions-v1`, com prontidão e aceite automáticos sem responsável
atribuído. A suíte padrão registrou 276 aprovações e 18 casos opcionais ignorados;
duas provas nativas automáticas passaram, uma Java/PIT e outra Python/Cosmic Ray,
incluindo pacote, importação e restauração. O
[registro de validação](automatic-decisions-validation-2026-10-25.md) preserva
evidências e limites separadamente das coletas históricas abaixo.
O [guia atual](automatic-decisions-pt-br.md)
descreve os critérios e os pacotes schema 2. O transporte posterior está
registrado acima. Nenhum candidato real foi coletado por essa implementação.

**Verificado em 12 de outubro de 2026.** Este registro consolida a frente
independente em `tools/mutation-analysis/`. O piloto integrado em
`tools/temporal-analysis/` permanece histórico.

## Implementação e qualificação

| Camada | Estado comprovado | Limite |
|---|---|---|
| M01–M15 | Configuração, persistência, escopos Git, Docker, baseline, integração PIT/Cosmic Ray, normalização, execução por condição, corpus e relatórios implementados. | Testes locais e fixtures não qualificam candidatos reais. |
| Java/PIT 1.24.0 | Commons CSV possui coleta oficial aceita após auditoria nativa, sob `conclusive-consensus-v1`. | Aceitação por consenso conclusivo; as repetições não são estritamente estáveis. |
| Python/Cosmic Ray 8.7.0 | HTTPX possui coleta oficial aceita na configuração autorizada. | A aceitação vale para a suíte sem testes `network` e para a imagem com correção do HTTPcore; não comprova a suíte original integral. |
| Corpus | HTTPX e Commons CSV aceitos individualmente. | As decisões individuais em raízes distintas não substituem uma consolidação conjunta do corpus. |

## Commons CSV: aceitação por consenso conclusivo

Decisão explícita do responsável em 12 de outubro de 2026: implementar a opção 2
e aceitar o resultado existente. O relatório oficial foi reprocessado sem novas
execuções de mutantes. A auditoria do candidato reconciliou as 12 execuções com
XMLs, recibos, configuração, baseline, escopos e autorização originais. Os hashes
dos arquivos das execuções foram comparados antes e depois; nada foi alterado.

Evidência: [decisão de aceitação](../../../qualification-artifacts/mutation-m16/commons-csv-official-2026-10-11/output/commons-csv/consensus-acceptance.json),
[relatório](../../../qualification-artifacts/mutation-m16/commons-csv-official-2026-10-11/output/commons-csv/report.md)
e [resumo](../../../qualification-artifacts/mutation-m16/commons-csv-official-2026-10-11/output/commons-csv/summary.json).
SHA: `33a8b59e82c49b10add9c40c771836a4d54788a9`.

| Janela | Gerados | Mortos observados | Sobreviventes observados | Inconclusivos | Conflitos |
|---|---:|---:|---:|---:|---:|
| `full` | 524 | 491 | 26 | 7 | 0 |
| `3` | 524 | 490 | 26 | 8 | 0 |
| `6` | 524 | 490 | 26 | 8 | 0 |
| `9` | 524 | 491 | 26 | 7 | 0 |
| `12` | 524 | 491 | 26 | 7 | 0 |

`12` referencia `9`, sem novas repetições. As três durações reais de cada
condição distinta permanecem no relatório. Estados originais `unstable` e o
encerramento histórico com falha não foram reescritos; a aceitação posterior está
no artefato separado. A estabilidade estrita permanece falsa. A decisão é
retrospectiva e não demonstra redução de mutantes: todas as janelas geraram 524.
Timeout/erro sem observação conclusiva fica fora do escore; não é convertido em
morto nem sobrevivente. A regra completa consta no protocolo.

## HTTPX: coleta oficial preservada

A evidência preservada está em
[`httpx-official-equivalent-2026-10-10-200925`](../../../qualification-artifacts/mutation-m16/httpx-official-equivalent-2026-10-10-200925/).
O SHA âncora é `b5addb64f0161ff6bfe94c124ef76f6a1fba5254`.

| Janela | Mutantes | Mortos | Sobreviventes | Escore | Mediana de tempo |
|---|---:|---:|---:|---:|---:|
| `full` | 285 | 224 | 61 | 0,785965 | 3.710,08 s |
| `3` | 7 | 7 | 0 | 1,000000 | 149,32 s |
| `6` | 21 | 19 | 2 | 0,904762 | 321,39 s |
| `9` | 23 | 21 | 2 | 0,913043 | 384,31 s |
| `12` | 118 | 95 | 23 | 0,805085 | 1.176,51 s |

Cada janela possui três repetições oficiais completas, estáveis e sem timeout.
O relatório preservado está em
[`report.json`](../../../qualification-artifacts/mutation-m16/httpx-official-equivalent-2026-10-10-200925/output/httpx/report.json).

## Aceitação após ajuste de tolerância

A auditoria original bloqueou o candidato por uma diferença de arredondamento
na soma dos tempos nativos. O responsável autorizou tolerância numérica absoluta
de um microssegundo. A revalidação usa `rel_tol=0` e `abs_tol=1e-6`, continua
bloqueando valores ausentes, não finitos, negativos ou diferenças maiores e não
altera os artefatos originais.

A decisão preservada em
[`candidate-validation.json`](../../../qualification-artifacts/mutation-m16/httpx-official-equivalent-2026-10-10-200925/revalidation-2026-10-11-one-microsecond/candidate-validation.json)
registra `decision=accepted`, nenhuma razão de bloqueio e
`preserved_evidence_unchanged=true`.

## Limites da aprovação

A coleta autorizada exclui cinco testes marcados como `network` e aplica na
imagem a correção de encerramento de iteradores do HTTPcore. A aprovação não
afirma que a suíte original completa passou sem essas exceções. O conjunto
Python aceito também não torna o corpus Java/Python completo.

As demais execuções e evidências preliminares foram removidas. O histórico
resumido e o escopo da limpeza estão em
[`evidence-cleanup-2026-10-11.md`](evidence-cleanup-2026-10-11.md).
