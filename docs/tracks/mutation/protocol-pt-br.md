# Protocolo da trilha de mutação

O estudo compara a análise de toda a produção (`full`) com janelas de 3, 6, 9 e
12 meses sobre o mesmo SHA âncora. Java usa PIT 1.24.0; Python usa Cosmic Ray
8.7.0. As ferramentas e seus escores são analisados por linguagem e projeto.

## Seleção e ambiente

O corpus preserva os repositórios aprovados na triagem. O critério de atividade
recente é considerado na seleção dos projetos e não é reaplicado na definição
das âncoras. Um projeto cuja última atualização anteceda os seis meses do corte
continua no estudo; sua versão é escolhida pelo mesmo procedimento dos demais.

A campanha usa uma data e hora de corte comum em UTC. Para cada projeto,
identificar a branch padrão anunciada pelo HEAD remoto, registrar seu topo e
percorrer a cadeia first-parent desse topo. Escolher o primeiro commit cuja
data UTC do committer seja menor ou igual ao corte. Não ordenar todos os commits
de todas as branches por data, nem selecionar versões pela aprovação dos testes.

`batch select-anchors` grava branch, topo observado, corte, SHA escolhido e sua
data em um arquivo imutável. Sem `--cutoff`, captura o instante de início uma
única vez. Na campanha preparada em 31/10/2026, o corte registrado é
`2026-10-31T19:41:33+00:00`. Todos os lotes reutilizam esse corte e os registros
preservados; novos disparos não atualizam silenciosamente a seleção.

A consulta baixa temporariamente apenas metadados de commits, sem árvores,
conteúdo de arquivos ou checkout local, e remove o armazenamento ao terminar.
O método usa as datas registradas no Git; não reconstrói retrospectivamente o
estado do servidor em uma data passada. Âncoras podem ter datas diferentes entre
projetos, pois cada um possui seu próprio ritmo de atualização.

Referências da consulta: [Git ls-remote](https://git-scm.com/docs/git-ls-remote)
para identificar o HEAD simbólico e [Git fetch](https://git-scm.com/docs/git-fetch)
para buscar o histórico com filtro parcial.

`full` contém todos os arquivos de produção elegíveis presentes no SHA âncora.
Cada janela seleciona arquivos inteiros pela modificação mais recente na cadeia
first-parent, usando a data UTC do committer e acompanhando renomeações. O código
executado continua sendo o do SHA âncora. As janelas são aninhadas:
`3 ⊆ 6 ⊆ 9 ⊆ 12 ⊆ full`. Não há filtro de linhas ou de testes por data.

O checkout deve estar limpo e conter o histórico necessário. Raízes de produção,
exclusões, suíte, versões, imagem, comandos, timeouts, operadores e paralelismo
são fixados antes da coleta. A suíte é a suíte padrão do projeto, incluindo suas
exclusões versionadas e adaptações explicitamente documentadas nos insumos.
No Commons Text, a [adaptação documentada](../../../tools/mutation-analysis/projects/commons-text/README.md)
omite um teste de estresse que exige pelo menos 7 GiB e dois testes de DNS/HTTPS
externos. A resolução do hostname local é configurada para a JVM sem abrir a
rede; os 16 testes afetados apenas por esse hostname continuam habilitados.
A mesma suíte adaptada e o mesmo resolvedor devem ser usados na baseline e em
todas as janelas. Patches, hashes e justificativas integram os insumos
reproduzíveis. A exceção não autoriza omitir outros testes com falha.

No Python, o timeout por mutante é definido na configuração do projeto e
aplicado ao comando completo de testes do Cosmic Ray. No Java, Maven e Gradle
usam o limite nativo do PIT por teste: fator 1,25 e constante de 4.000 ms.
Os parâmetros são fixados entre as janelas de cada projeto. Timeouts permanecem
inconclusivos; baseline, construção e etapas nativas mantêm limites separados.
O limite temporal não impede falta de memória. Pacotes e lotes já congelados
preservam seus parâmetros; mudanças exigem preparação e qualificação novas.

Os [perfis de operadores](operator-profiles-pt-br.md) têm uma fonte única em JSON.
Todos os mutantes elegíveis dos operadores selecionados são executados. Não há
limite, sorteio ou seleção por resultado. Operadores sem oportunidades são
registrados sem reprovar o projeto por esse motivo.

## Execução e aceite

1. Validar configuração, triagem individual e escopos temporais.
2. Construir a imagem e executar uma baseline completa.
3. Qualificar tecnicamente a integração nativa por uma amostra determinística.
4. Executar uma coleta oficial por conjunto distinto de arquivos, incluindo
   `full`. Janelas com arquivos idênticos referenciam a mesma medição.
5. Auditar resultados e decidir o aceite automaticamente, sem responsável
   atribuído. Preservar pacote reproduzível antes da limpeza.

Uma única execução foi adotada para viabilizar a coleta de todos os repositórios
no prazo disponível. Ela reduz o trabalho repetido, mas não permite avaliar a
variabilidade dos tempos nem a estabilidade da classificação de cada mutante.
Diferenças entre janelas também podem refletir testes instáveis. Esses limites
devem acompanhar a interpretação dos resultados.

Morto e sobrevivente são observações dessa execução. Timeout ou erro individual
permanece inconclusivo, sem repetição automática para recuperar a classificação.
Não há escore mínimo nem taxa máxima de inconclusivos para aceite. Execução
incompleta, evidência ausente ou incompatível e falha estrutural bloqueiam o
aceite. Uma tentativa interrompida usa outra identidade para uma nova coleta.

## Métricas e reprodução

Registrar gerados, mortos, sobreviventes, sem cobertura, timeout, erro e inválidos, além do tempo decorrido da execução. Equivalência permanece
desconhecida (`null`); sobreviventes não são automaticamente equivalentes ou
defeitos reais. O escore operacional é `mortos / (mortos + sobreviventes + sem
cobertura)`; os demais estados ficam fora do denominador. O escore teórico
`DM / (M - EM)` não é calculado com equivalência presumida.

Comparar identidades estruturais de mutantes entre `full` e cada janela para
quantificar retenção e omissões. A economia observada de tempo é
`(tempo_full - tempo_janela) / tempo_full`, quando o tempo de referência é
positivo. Janelas vazias têm contagens vazias e tempo/escore não medidos.

Guardar fontes e histórico Git, ambiente, configuração, operadores, controlador,
recibos, resultados nativos e relatórios. O hash do controlador e os inventários
identificam os bytes utilizados sem rótulos de revisão do perfil. O
[guia de reprodução](reproducibility-pt-br.md) descreve o pacote e a restauração.
