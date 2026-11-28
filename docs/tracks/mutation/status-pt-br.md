# Estado da trilha de mutação

Conciliação de 02/11/2026. A [recuperação dos primeiros pacotes](../../../data/experiments/mutation-validation/README.md#arquivo-historico) (`campaign-recovery-2026-11-02/README.md`) atualiza os estados de importação e restauração abaixo. O [quadro dos 44 projetos](../../../tools/mutation-analysis/projects/campaign-2026-10-31/environment-status.csv)
retrata o estado naquela data. O [registro da conciliação](../../../data/experiments/mutation-validation/README.md#arquivo-historico) (`state-reconciliation-2026-11-02/README.md`)
preserva consultas AWS, resultados recuperados, regras de classificação e a
fotografia anterior. Os registros de tentativas antigas continuam imutáveis.

## Contrato vigente

O fluxo usa uma execução por condição distinta, perfis fixos de 20 operadores
Python e 11 Java, e decisões automáticas baseadas em evidência nativa.
Java voltou ao timeout nativo do PIT por teste (fator 1,25 e constante de
4.000 ms); Python mantém o timeout por mutante definido na configuração do projeto.
Baseline, construção e limite da etapa nativa têm limites próprios. Perfis,
suítes, âncoras e configurações permanecem congelados por coleta.

A [validação do timeout](../../../data/experiments/mutation-validation/README.md#arquivo-historico) (`mutant-timeout-60s-2026-11-02/README.md`)
preservou 298 testes gerais aprovados, 17 opcionais omitidos, qualificações nativas
Maven/Gradle e a prova histórica do prazo compartilhado entre testes PIT; esse
agente não é mais usado nas novas tentativas Java. Mudanças de controlador ou
configuração exigem nova preparação; não alteram pacotes encerrados.

## Campanha de 44 repositórios

Permanecem os 24 projetos Java e 20 Python aprovados, com âncoras selecionadas no
corte comum `2026-10-31T19:41:33+00:00`. Existem sete configurações com contextos
de construção: HTTPX, Commons CSV, Commons Codec, Commons Text, Jinja, Werkzeug e
FastAPI. Os outros 37 ainda precisam de receitas executáveis e validação.
A [inspeção inicial](../../../tools/mutation-analysis/projects/campaign-2026-10-31/README.md)
preserva os 167 arquivos de construção/CI e os grupos encontrados; a existência
da inspeção ou receita não comprova prontidão.

| Projeto/grupo | Estado conciliado | Próxima etapa |
| --- | --- | --- |
| Jinja | Coleta oficial com 60s concluída e aceita; S3 verificado e limpeza concluída. | Importação e restauração verificadas; evidência inalterada. |
| Werkzeug | Coleta com 60s falhou por registro de falta de memória; diagnóstico arquivado e importado. | Investigar memória antes de definir nova tentativa. |
| Commons CSV e Commons Codec | Coletas anteriores concluídas e aceitas sob seus insumos congelados. | Pacotes importados e restaurações verificadas; evidências inalteradas. |
| HTTPX | Piloto anterior aceito, importado e restaurado. | Preparar e coletar com 60s; o piloto permanece separado da coleção nova. |
| FastAPI | Preparação na VM com 240s concluída: 16 mortos, dois sobreviventes e nenhum timeout na amostra; evidência verificada. | Confirmar o ambiente e os insumos antes de organizar a coleta oficial. |
| Commons Text | Baseline e qualificação locais novas concluídas com 60s; decisão `ready-for-collection`. | Preparar e qualificar novamente na VM com o timeout nativo do PIT antes da coleta. |
| Outros 37 | Sem receita executável validada; pendências específicas detalhadas no quadro. | Preparar por grupo de ambiente antes de inserir em lotes. |

O [lote atual](../../../data/experiments/mutation-validation/README.md#arquivo-historico) (`python-60s-launch-2026-11-02/README.md`)
é `mutation-python-60s-2026-11-02`. O lote anterior,
`mutation-campaign-ready-2026-11-01-a`, terminou com quatro tentativas arquivadas:
Commons CSV/Codec aceitos, Jinja/Werkzeug com pacotes diagnósticos. Os novos
resultados não sobrescrevem essas falhas. A importação e a restauração são conferidas separadamente; consulte o registro
de recuperação para o estado de cada pacote.

A evidência recuperada do FastAPI contém 4.732 testes aprovados, 20 omitidos e
um xfailed; sete verificações nativas executaram 18 mutantes, com 17 mortos e
um timeout. A ausência do contêiner depois do término não era prova de falha.
Essa qualificação de 600s permanece histórica e não valida a configuração de 60s.
A [nova preparação na VM](../../../data/experiments/mutation-validation/README.md#arquivo-historico) (`fastapi-60s-vm-2026-11-02/README.md`)
usa `fastapi-60s-2026-11-02-b` e não inicia coleta oficial.

## Commons Text

As três adaptações autorizadas permanecem: um teste de estresse de memória e
dois métodos dependentes de DNS/HTTPS externos. Os 16 testes de hostname local
continuam habilitados. O controlador mantém `--network none` e Maven offline.
A [baseline anterior](../../../data/experiments/mutation-validation/README.md#arquivo-historico) (`commons-text-offline-2026-11-01/README.md`)
registrou 1.989 testes, 1.983 aprovados, zero falhas/erros e seis omissões.

A [correção restrita](../../../data/experiments/mutation-validation/README.md#arquivo-historico) (`commons-text-unicode-2026-11-02/README.md`)
permite escapes de controle seguros somente em comentários/literais. Escapes
ASCII imprimíveis, CR/LF e escapes em tokens de código continuam bloqueados.
Não foi alterado o código de produção ou ampliada a exclusão de testes.
A nova tentativa usa outro controlador e outra raiz de evidências; a baseline
e a decisão bloqueada anteriores foram preservadas. A baseline nova registrou
1.989 testes, zero falhas/erros e seis omissões. O mapeamento dos 113 arquivos,
as cinco enumerações nativas e a amostra PIT passaram. A decisão automática é
`ready-for-collection` no ambiente local; nenhuma coleta oficial foi iniciada.

## Pendências de ambiente e sequência

1. Qualificar o Werkzeug novamente com timeout configurado de 30 segundos e
   avaliar o [diagnóstico de memória](../../../data/experiments/mutation-validation/README.md#arquivo-historico) (`campaign-recovery-2026-11-02/werkzeug-diagnosis.md`)
   e os inconclusivos antes de uma nova coleta. A preparação do FastAPI com 240
   segundos terminou; confirmar insumos antes da coleta. Timeouts permanecem inconclusivos.
2. Preparar Commons Text na VM e os demais Maven de módulo único e Python de
   construção padrão, mantendo os bloqueios individuais.
3. Preparar também Spring Framework e pandas para medir os casos maiores.
   [Requisitos inspecionados](../../../data/experiments/mutation-validation/README.md#arquivo-historico) (`large-environment-preparation-2026-10-31/README.md`):
   Spring tem 27 módulos Gradle e JDK 25 na CI; pandas exige compilação nativa e
   integração das extensões, imports e serviços da suíte. Nenhum tem baseline
   ou qualificação concluída.
4. Tratar a integração Bazel do Closure Compiler. As decisões de ambiente de
   Ansible (Python >=3.13), Django e Matplotlib (>=3.12) continuam adiadas pelo
   autor. Todos permanecem no corpus.
5. Formar novos lotes somente com candidatos qualificados, usando custos
   observados; verificar importação/restauração antes de usar resultados.
   Publicação Git/LFS e mudanças na monografia continuam separadas.

As âncoras antigas de Chart, Jinja, HTTPX e thefuck não excluem esses projetos:
o critério de atividade foi satisfeito na seleção e não é reaplicado à âncora.
A [validação técnica do fluxo](../../../data/experiments/mutation-validation/tool-validation/README.md)
e o [encerramento do piloto](../../../data/experiments/mutation-validation/README.md#arquivo-historico) (`pilot-2026-10-31/README.md`)
continuam preservados, separados das novas coletas. O custo AWS efetivamente
cobrado não foi apurado nesta conciliação.
