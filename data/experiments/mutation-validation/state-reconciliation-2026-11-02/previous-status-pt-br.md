# Estado da trilha de mutação

O fluxo final usa uma execução por condição distinta, perfis fixos com 20
operadores Python e 11 Java e aceite automático baseado em evidência nativa.
Os guias descrevem somente esse fluxo. Resultados de pilotos não integram a
coleção final; a pesquisa será coletada novamente com os insumos finais.

Novas tentativas têm orçamento total fixo de 60 segundos por mutante em Java e
Python. O [registro dessa mudança](../../../data/experiments/mutation-validation/mutant-timeout-60s-2026-11-02/README.md)
reúne 298 testes gerais aprovados, 17 opcionais omitidos, duas qualificações
nativas Maven/Gradle e a prova de prazo compartilhado entre testes. A mudança
exige preparação e qualificação novas; não modifica lotes ou pacotes congelados.

A validação técnica foi concluída: 278 testes gerais, 16 testes nativos e um
teste local de Git LFS passaram, sem falhas. As provas nativas incluem pacote,
importação e restauração de Java e Python com evidências inalteradas. O
[registro de validação](../../../data/experiments/mutation-validation/flow-validation/README.md)
reúne inventário, logs e recibos compactados. São fixtures, não resultados
científicos dos projetos selecionados.

O [piloto com projetos reais de 31/10](../../../data/experiments/mutation-validation/pilot-2026-10-31/README.md)
também foi encerrado: HTTPX e Commons CSV foram importados do S3 e restaurados
com o controlador arquivado e evidências inalteradas. As duas EC2 estão paradas.
O registro documenta as ocorrências de limpeza e permissões no Windows e a
recuperação realizada. Esse piloto mantém as âncoras anteriores.

A [seleção automática de âncoras](../../../data/experiments/mutation-validation/anchor-selection-2026-10-31/README.md)
foi implementada. O corte comum é `2026-10-31T19:41:33+00:00`; a consulta Git
real manteve o SHA de HTTPX e selecionou um SHA novo de Commons CSV. A suíte
Linux terminou com 287 casos aprovados, 17 opcionais omitidos e zero falhas.
O registro preserva fonte testada, logs e escolhas. Nenhuma nova coleta foi
disparada; os insumos de construção ainda precisam acompanhar as novas âncoras.

A [preparação inicial dos 44 projetos](../../../tools/mutation-analysis/projects/campaign-2026-10-31/README.md)
está registrada: 24 Java, 20 Python, 44 âncoras no mesmo corte e 167 arquivos de
construção/CI conferidos pelos hashes Git. Os grupos são 12 Maven de módulo único,
5 Maven multimódulo, 6 Gradle, 1 Bazel e 20 Python, seis com indicação de build
nativo. Há modelos de lote completo e do primeiro grupo, ainda não executáveis.
A inspeção inicial não realizou build, baseline ou qualificação.

A [preparação local dos seis primeiros ambientes](../../../data/experiments/mutation-validation/first-environments-2026-10-31/README.md)
criou as receitas e os insumos congelados nas âncoras escolhidas. O controlador
foi corrigido para ler nomes históricos do Git sem impor as restrições dos
caminhos de artefatos; as proteções de gravação foram preservadas. A suíte Linux
passou com 289 testes aprovados, 17 opcionais omitidos e nenhuma falha. O caso
real do Jinja passou pelos escopos, pela baseline com 911 testes aprovados e pela
qualificação com uma amostra de 20 mutantes. Sua evidência nativa foi recuperada,
compactada em Git LFS e conferida, incluindo 64 bancos SQLite. A baseline do
Commons CSV também terminou, seguida de sua qualificação. Werkzeug concluiu a
baseline e a qualificação. A fila encerrou com três projetos qualificados e três
bloqueios: exclusão Surefire no Codec, timeout Git no FastAPI e heap no Commons
Text. As seis evidências foram recuperadas e compactadas em Git LFS, com checksums
conferidos e 184 bancos SQLite verificados. Não houve disparo de EC2 nem coleta
oficial nesta etapa.

As [correções de compatibilidade](../../../data/experiments/mutation-validation/preparation-compatibility-2026-10-31/README.md)
reconhecem o formato original de exclusão do Codec e ampliam para 300 segundos
o limite de consulta Git. A suíte do controlador corrigido passou com 291 testes
aprovados, 17 opcionais omitidos e nenhuma falha. Uma tentativa nova, attempt-4,
está verificando Codec e FastAPI sem modificar a evidência anterior.

Os [requisitos dos ambientes maiores](../../../data/experiments/mutation-validation/large-environment-preparation-2026-10-31/README.md)
também avançaram: Spring tem 27 módulos Gradle e usa JDK 25 na CI padrão; pandas
requer compilação nativa e seu ambiente de testes inclui Pixi e serviços locais.
Foram preservados 11 manifests/scripts adicionais; build e qualificação desses
dois projetos seguem pendentes.

O [lote dos quatro projetos aptos](../../../data/experiments/mutation-validation/campaign-launch-2026-11-01/README.md)
foi preparado e congelado para as duas VMs: Commons CSV, Jinja, Commons Codec e
Werkzeug. A nova tentativa do Codec concluiu a qualificação; FastAPI passou pelos
escopos, mas um teste falhou porque Git não estava instalado na imagem. A receita
foi corrigida e attempt-5 está repetindo a verificação local, preservando a suíte.
O login AWS foi renovado e o lote mutation-campaign-ready-2026-11-01-a foi
disparado nas duas instâncias existentes. Ambos os workers confirmaram o pacote
e estão preparando Commons CSV e Jinja; Commons Codec e Werkzeug estão nas
respectivas filas. A permissão S3 do papel foi ampliada somente para os objetos
do lote e a listagem do bucket de pesquisa. A confirmação e os incidentes de
disparo estão no registro vinculado acima. A execução local mais recente do
FastAPI não foi encontrada; sua conclusão continua pendente.

A [primeira adaptação do Commons Text](../../../data/experiments/mutation-validation/commons-text-memory-test-2026-11-01/README.md)
desativou somente o teste de estresse autorizado, sem aumentar a memória.
Os quatro testes do patch passaram, e a suíte da construção terminou com
1.989 testes registrados, zero falhas, zero erros e quatro omissões. A baseline
independente encontrou outro bloqueio: 18 erros em testes de DNS/HTTPS, pois a
execução do controlador não tem rede. A qualificação não começou. Os insumos,
recibos e logs foram recuperados, compactados sob regra Git LFS e conferidos.

A [adaptação offline seguinte](../../../data/experiments/mutation-validation/commons-text-offline-2026-11-01/README.md)
omite somente os dois métodos externos e configura a resolução do hostname
local para preservar os outros 16 testes. Os sete testes de regressão passaram;
a baseline offline concluiu com 1.989 testes registrados, zero falhas, zero erros
e seis omissões. Os 16 testes de hostname passaram. A qualificação foi bloqueada
porque o leitor de pacotes Java rejeita literais Unicode de controle em
`StringEscapeUtils.java`. Os insumos e recibos foram recuperados, compactados
sob regra Git LFS e conferidos. O lote já iniciado nas VMs não foi alterado.

Próximas etapas:

1. Concluir a tentativa local do FastAPI com Git instalado; os resultados de
   attempt-4 já foram recuperados, incluindo a qualificação concluída do Codec.
   Acompanhar o lote dos quatro projetos já disparado nas VMs e recuperar seus
   pacotes quando concluídos.
   Tratar a compatibilidade do leitor Java com os literais Unicode do Commons
   Text e repetir a qualificação com o controlador corrigido em uma tentativa
   nova. A baseline offline está aprovada; o projeto continua sem prontidão.
2. Preparar também Spring Framework e pandas para observar custos maiores;
   executar a coleta dos projetos prontos com novas identidades de lote.
   HTTPX e Commons CSV também precisam dessa coleta para a pesquisa final.
3. Organizar os demais repositórios em lotes usando os tempos observados. Projetos
   maiores podem exigir mais tempo; o piloto pequeno não garante o prazo deles.
4. Conferir importação/restauração dos novos pacotes e publicar os resultados
   verificados e seus objetos LFS mediante autorização. O custo efetivamente
   cobrado pela AWS ainda não foi apurado.

Closure Compiler exige integração Bazel ainda não suportada. As versões mínimas
de Python variam (Ansible >=3.13, Django/Matplotlib >=3.12); a decisão dos ambientes
desses três projetos foi adiada, mantendo-os no corpus. As âncoras de Chart,
Jinja, HTTPX e thefuck são anteriores aos seis meses que antecedem o corte.
O critério de atividade foi satisfeito na seleção e não será reaplicado à
escolha das âncoras. Os 44 projetos permanecem na campanha.

Os insumos reutilizáveis ficam em `tools/mutation-analysis/projects/`. A
revisão da monografia foi adiada a pedido do usuário. Publicação Git/LFS e
recuperação por clone são etapas posteriores à autorização de publicação.
