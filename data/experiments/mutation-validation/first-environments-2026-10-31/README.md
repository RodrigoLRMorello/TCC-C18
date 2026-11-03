# Preparação local dos primeiros seis ambientes

As receitas de Commons CSV, Jinja, Commons Codec, Werkzeug, Commons Text e
FastAPI foram criadas nas âncoras da campanha. Cada contexto contém a fonte
compactada e sua origem/hash. Python também guarda as dependências congeladas;
Java preserva o POM original, acrescentando a integração com o PIT. As fontes
grandes usam Git LFS. Os detalhes ficam no [guia dos insumos](../../../../tools/mutation-analysis/projects/README.md).

Esta etapa verifica ambientes. A coleta oficial e o aceite científico serão
avaliados nos novos lotes das VMs. A preparação local não iniciou EC2.

## Estado registrado

A tentativa local attempt-3 terminou com código 1: três qualificações concluídas
e três bloqueios. [completed-preparation.json](completed-preparation.json)
consolida os seis projetos e os checksums dos arquivos recuperados. Todos os
resultados e diagnósticos dessa tentativa estão compactados no projeto. A
[verificação das correções](../preparation-compatibility-2026-10-31/README.md)
registra uma tentativa nova de Commons Codec e FastAPI, ainda em acompanhamento.

A fotografia intermediária está em [validation.json](validation.json). A
[tabela dos 44 ambientes](../../../../tools/mutation-analysis/projects/campaign-2026-10-31/environment-status.csv)
registra o resultado da tentativa encerrada. As seis saídas foram recuperadas,
compactadas e conferidas; a tentativa nova é acompanhada no registro de
compatibilidade vinculado acima.

| Projeto | Verificação concluída nesta etapa | Pendência |
|---|---|---|
| Jinja | Escopos, baseline com 911 testes aprovados e qualificação com amostra de 20 mutantes. | Coleta oficial futura. |
| Commons CSV | Baseline e qualificação concluídas; evidência recuperada. | Coleta oficial futura. |
| Commons Codec | Baseline concluída; qualificação bloqueada pelo padrão Surefire. | Correção implementada; nova tentativa local iniciada. |
| Werkzeug | Baseline e qualificação concluídas; evidência recuperada. | Coleta oficial futura. |
| FastAPI | Dependências congeladas; consulta Git excedeu 30 segundos antes da baseline. | Timeout ampliado; nova tentativa local iniciada. |
| Commons Text | Receita criada; build exploratório interrompido por falta de heap. | Conferir no ambiente de 8 GiB previsto. |

Os builds exploratórios são diagnósticos de preparação. Seus tempos incluem
download, compilação, testes e aquecimento do PIT; não são tempos da coleta de
mutação. O aquecimento usa uma classe e um teste pequenos em dry-run. Os comandos
da coleta continuam selecionando o escopo e a suíte pelo controlador.

O [teste de memória do Commons Text](https://github.com/apache/commons-text/blob/5486450b1c004dd4ac8a390e4a59614f58657906/src/test/java/org/apache/commons/text/TextStringBuilderTest.java)
aloca um vetor de 1 GiB antes do bloco que trata a memória insuficiente. Com o
Docker local limitado a 4 GiB, o heap da JVM não comportou essa alocação. O log
termina com Java heap space e suíte incompleta; a contagem parcial de zero falhas
não representa uma baseline aprovada. A suíte e a receita foram preservadas
para verificar o comportamento no ambiente de 8 GiB já previsto. Ajustar o heap
local explicitamente é outra alternativa, caso essa conferência seja antecipada.

## Correção do histórico e validação do controlador

O histórico do Jinja contém um arquivo auxiliar com dois-pontos no nome,
removido antes da âncora. O parser Git aplicava a regra de nomes portáveis dos
artefatos a todo o histórico e interrompia a mineração. Agora ele lê o nome
literal, mantendo a rejeição de caminhos absolutos, travessia, controles e UTF-8
inválido. A gravação de artefatos continua usando a validação portável anterior.
Nenhum arquivo auxiliar foi materializado para contornar o problema.

O teste de regressão reproduz a falha antes da correção e verifica os escopos e
a proteção de gravação depois dela. Os 26 testes de histórico passaram. A suíte
completa em Linux terminou com **289 aprovados, 17 opcionais omitidos, nenhuma
falha ou erro**. As omissões são 16 casos nativos opcionais e um caso Git LFS,
indisponível na imagem do controlador. Esta execução não repetiu o gate completo
dessas 16 fixtures nativas; a fila local usa os seis projetos reais.

A primeira baseline local do Jinja encontrou um erro de permissão em os.utime:
o controlador rodava como root e os testes como UID 1000. A nova fila usa UID
1000 para preparar os arquivos e executar o controlador, como nos workers. A
baseline completa passou, preservando o teste. O diagnóstico anterior permanece
compactado para explicar a diferença de ambiente.

## Arquivos e conferência

| Arquivo | Conteúdo |
|---|---|
| [inputs.json](inputs.json) | SHA-256 de 40 arquivos: seis contextos/configurações, seleção, triagem e perfis. |
| [validation.json](validation.json) | Escopo, hash do controlador, verificações e fotografia da fila. |
| [archive-manifest.json](archive-manifest.json) | Inventário e hashes dos 17 membros compactados. |
| [controller-checks.tar.gz](controller-checks.tar.gz) | Fonte/testes do controlador, logs concluídos, verificador de insumos e diagnósticos. |
| [jinja-qualification.json](jinja-qualification.json) | Resumo legível da qualificação concluída e checksum do arquivo recuperado. |
| [jinja-qualification.tar.gz](jinja-qualification.tar.gz) | Saída nativa completa do Jinja e configuração congelada, compactadas em Git LFS. |
| [completed-preparation.json](completed-preparation.json) | Estado final dos seis projetos, arquivos recuperados e conferência de integridade. |

Os arquivos PROJECT-qualification.tar.gz dos demais projetos guardam suas
saídas, configuração e logs, incluindo as falhas. Os seis arquivos usam Git LFS
e somam aproximadamente 4,2 MB: 2.621 arquivos preservados, com 184 bancos SQLite
conferidos. A primeira validation.json é a fotografia intermediária da execução;
o resumo final está em completed-preparation.json.

O arquivo compactado separa controller/, regression/, inputs/, completed-native/,
dependency-resolution/, native-preparation/, exploratory-builds/ e diagnostics/.
Os arquivos PROJECT-qualification.tar.gz preservam separadamente as saídas de
cada projeto, com seus recibos e resultados nativos, incluindo os bloqueios.

O arquivo do Jinja reúne 749 arquivos em aproximadamente 1,1 MB. Seu checksum
foi comparado com o arquivo de origem e os 64 bancos SQLite passaram pela
verificação de integridade. A qualificação executou uma amostra de 20 mutantes
em sete arquivos de produção; esses dados demonstram a integração técnica e
ficam separados dos resultados da futura coleta oficial.

Depois de materializar as fontes com git lfs pull, extrair o arquivo compactado
em um diretório temporário ignorado e executar na raiz do projeto:

```powershell
python CAMINHO-EXTRAIDO/inputs/check-inputs.py . data/experiments/mutation-validation/first-environments-2026-10-31/inputs.json
```

O verificador compara os 40 hashes, a ligação das seis fontes às âncoras e os POMs
originais após retirar apenas o plugin adicionado. A conferência foi executada
sem rede. Os 19 blobs de construção/CI inspecionados anteriormente também foram
comparados com as fontes baixadas, sem divergências.

A imagem do FastAPI recebeu Git em uma etapa posterior. Para reproduzir os 40
hashes desta etapa histórica, restaurar o Dockerfile anterior em um clone
separado; as duas receitas estão preservadas no
[registro da alteração](../campaign-launch-2026-11-01/README.md).

controller/source.tar.gz preserva os bytes testados. Para repetir os testes,
usar um clone separado no commit base bbf244e, sobrepor esse arquivo na raiz do
clone e, em Linux com Python >=3.11 e Git, executar no componente:

```sh
PYTHONPATH=.:tests python -B -m unittest discover -s tests -v
```

## Acompanhamento da fila local

A fila abaixo encerrou. Seus arquivos foram recuperados e verificados. A nova
tentativa dos dois projetos corrigidos usa tcc-first-env-native-4, conforme o
registro de compatibilidade vinculado acima.

```powershell
docker logs --tail 40 tcc-first-env-native-3
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' tcc-first-env-native-3
```

Enquanto o estado for running, o código de saída é provisório. O estado de cada
projeto fica nos recibos e em native-results.json.

O helper executa clones completos no volume Linux, checkout fixado, scopes,
baseline e qualify, em sequência. Uma falha fica registrada e os outros projetos
continuam. As saídas estão no volume tcc-first-environments-20261031, sob
attempt-3/output/PROJECT; attempt-3/native-results.json lista os comandos e suas
durações. O controlador testado está em controller-checkout-2 no mesmo volume.
O helper local usado para esta verificação fica em
qualification-artifacts/first-environments-2026-10-31/run-native.py e foi preservado
em native-preparation/run-native.py no arquivo compactado. Ele espera o clone do
projeto montado em /project, PREPARATION_ROOT em um volume Linux gravável pelo
UID 1000 e CONTROLLER_SOURCE apontando para o componente testado. A execução
dos lotes oficiais continua usando o coordenador versionado do projeto.

As evidências da tentativa encerrada foram recuperadas; o volume permanece
preservado para a nova verificação e a conferência dos insumos. O modelo de primeiro lote
continua pendente: sua configuração de infraestrutura usa placeholders e a
prontidão depende das baselines e qualificações. Os 44 projetos permanecem no
corpus. As escolhas de ambiente de Ansible, Django e Matplotlib seguem adiadas.
