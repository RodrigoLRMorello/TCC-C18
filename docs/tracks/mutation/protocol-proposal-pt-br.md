# Proposta inicial de protocolo para a trilha de mutação

**Estado:** proposta de pesquisa com perfis iniciais de operadores escolhidos,
mas ainda sem qualificação dos perfis ou prova ponta a ponta em candidatos reais.
As provas nativas de implementação em fixtures não constituem essa qualificação.

**Estado operacional verificado em 6 de outubro de 2026:** consulte o [registro atual](status-pt-br.md). Há provas nativas de implementação em fixtures e baseline/escopos reais do Werkzeug; sua tentativa de qualificação terminou bloqueada. M16 e qualificação científica permanecem incompletas.

**Data:** 27 de setembro de 2026.

**Revisão metodológica:** 29 de setembro de 2026.

**Base desta branch:** `origin/main` em `822fbfee2cb7985879a5cd518cdc13feed62fbb8`.

O trabalho inacabado do piloto anterior foi preservado na branch
`feat/pilot-workflow`, commit `11e57b5b80256bf3ddb7e33dca575591fcb9e604`
(`git show 11e57b5`). A proposta e as evidências daquela branch são históricas:
suas tentativas de MutPy e Cosmic Ray não qualificam uma configuração para este
protocolo. Este documento não importa o pacote antigo nem converte testes locais
ou catálogos exploratórios em validação científica.

## 1. Decisões já fechadas

| Aspecto | Diretriz |
|---|---|
| Ferramentas | PIT 1.24.0 para Java e Cosmic Ray 8.7.0 para Python como versões de partida; não misturar ferramentas dentro da comparação de um projeto. |
| Operadores | Usar os perfis nativos iniciais da seção 2, um para Java e outro para Python. Qualificá-los separadamente, sem exigir operadores ou famílias iguais entre linguagens. Congelar cada perfil antes das medições oficiais e mantê-lo igual em `full` e em todas as janelas do mesmo projeto. |
| Código elegível | Todos os arquivos de produção presentes no SHA âncora são elegíveis em `full`; não escolher um arquivo ou alvo pequeno por conveniência. As janelas restringem esses arquivos pelo histórico temporal definido abaixo. |
| Execução | Docker Linux por projeto, com ambiente e perfil congelados. Comparar `full`, 3, 6, 9 e 12 meses sobre o mesmo SHA, os mesmos testes disponíveis e o mesmo ambiente/perfil da ferramenta. Não retirar testes para favorecer uma janela. |
| Interpretação | Análise descritiva de ganhos de custo e perdas de informação ou resultados, sem limiar universal para declarar uma janela ideal. Comparar `full` e janelas dentro de cada projeto; relatar Java e Python separadamente, sem comparação direta dos escores brutos entre ferramentas. |
| Mutantes equivalentes | `EM` permanece desconhecido. Não classificar sobreviventes automaticamente como equivalentes nem corrigir o escore por uma estimativa sem evidência. |
| Repetições | Três repetições independentes por condição nas medições oficiais, com tempos brutos, mediana e dispersão; uma execução basta para verificações de desenvolvimento. Como formato operacional desta proposta, apresentar mínimo, máximo e amplitude (`máximo - mínimo`) junto da mediana. |

Por decisão do responsável, a versão inicial não oferece ajustes `sysctl`
do contêiner. Esse suporte será reconsiderado somente se uma execução real
demonstrar sua necessidade para um projeto, mediante nova decisão explícita.

**Decisão de 11 de outubro de 2026 — suíte padrão original:** "suíte completa"
significa a suíte padrão configurada pelo projeto no SHA âncora, incluindo
suas exclusões originais. Essas exclusões não podem variar entre `full` e as
janelas. Uma exclusão de testes no PIT só é aceita quando corresponde à
configuração original versionada e às opções efetivas de uma baseline completa,
na mesma imagem e no mesmo SHA. Exclusões adicionais continuam bloqueadas.
O primeiro suporte operacional cobre exclusões explícitas do Surefire no POM
raiz Maven, com nomes literais de arquivos `.java` e prefixo opcional `**/`.
Exige log Maven `-X` na baseline; herança, expressões e configurações sem essa
comprovação permanecem bloqueadas. Essa decisão não autoriza exclusões de
produção, operadores ou métodos, nem reduz testes conforme a janela.

O recorte reaproveita o contrato temporal já definido para o piloto anterior:
mesma árvore no SHA âncora, histórico Git completo pelo primeiro ancestral
(`first-parent`), `committer_date` em UTC, limites inclusivos em meses de
calendário e linhagem de renomeações preservada. Cada janela inclui arquivos de
produção presentes nessa árvore cuja linhagem tem modificação dentro do limite
correspondente. Assim, `3 ⊆ 6 ⊆ 9 ⊆ 12 ⊆ full`; arquivos removidos antes do SHA
âncora não entram no universo. Os filtros devem derivar do inventário e do
histórico, sem inferência a partir de um relatório incompleto da ferramenta.

**Esclarecimento autorizado em 3 de outubro de 2026:** no reaproveitamento
seletivo do extrator T06, arquivos vazios não são pareados como renomeações
ou cópias (`--no-rename-empty`); adições vazias iniciam nova linhagem.
Cópias iniciam a linhagem no destino sem herdar a origem, portanto empate
entre duas origens de cópia não altera a linhagem temporal e não reprova.
Empate de mesma porcentagem Git que envolva renomeação, inclusive entre
renomeação e cópia, continua bloqueando. O diff é conferido novamente sem a
origem escolhida, usando as mesmas opções de similaridade. A política vale
para todos os candidatos e preserva o inventário integral de produção.
A adoção dessas regras não qualifica ferramentas, perfis ou candidatos.

## 2. Perfis nativos por linguagem

Java e Python terão perfis de operadores definidos separadamente. O estudo não
exige que PIT e Cosmic Ray apliquem a mesma transformação. Categorias como
relacional ou aritmética podem organizar a apresentação, mas não tornam os
mutantes nem os escores das duas ferramentas diretamente equivalentes. PIT
modifica bytecode Java, enquanto Cosmic Ray modifica a árvore sintática Python
([PIT](https://pitest.org/quickstart/mutators/);
[Cosmic Ray](https://cosmic-ray.readthedocs.io/en/latest/how-tos/operators.html)).

Para a primeira versão, foi escolhido um conjunto pequeno de operações comuns
em código de produção: comparações, condições e aritmética. Estes são os
identificadores a verificar nas versões fixadas:

| Linguagem e ferramenta | Operadores selecionados | Exemplos e alcance |
|---|---|---|
| Java, PIT 1.24.0 | `CONDITIONALS_BOUNDARY`, `NEGATE_CONDITIONALS`, `MATH` | `x < y` → `x <= y`; `x == y` → `x != y`; `a + b` → `a - b`. `MATH` também alcança outras operações aritméticas e algumas operações binárias de inteiros definidas pelo PIT; não representa apenas `+` e `-`. |
| Python, Cosmic Ray 8.7.0 | `core/ReplaceComparisonOperator_Lt_LtE`, `core/ReplaceComparisonOperator_LtE_Lt`, `core/ReplaceComparisonOperator_Gt_GtE`, `core/ReplaceComparisonOperator_GtE_Gt`, `core/ReplaceComparisonOperator_Eq_NotEq`, `core/ReplaceComparisonOperator_NotEq_Eq`, `core/ReplaceAndWithOr`, `core/ReplaceOrWithAnd`, `core/ReplaceBinaryOperator_Add_Sub`, `core/ReplaceBinaryOperator_Sub_Add` | Trocas `<` ↔ `<=`, `>` ↔ `>=`, `==` ↔ `!=`, `and` ↔ `or` e `+` ↔ `-`; cada sentido é um operador nativo separado. |

Essas listas são uma decisão de seleção, não uma prova de que os operadores
funcionam nos repositórios do estudo. A implementação deve registrar para cada
operador a versão, o identificador confirmado pela ferramenta, exemplo
antes/depois, oportunidade de mutação, execução e status observados, além de
filtros, parâmetros exigidos e limitações. Se algum operador não puder ser
qualificado, registrar o bloqueio e submeter uma revisão explícita do perfil;
não substituir ou remover um operador silenciosamente.
Não adotar implicitamente o conjunto padrão nem inventar parâmetros para
ampliar o catálogo. A documentação online `latest` não substitui a prova nativa
das versões fixadas. A lista qualificada de cada linguagem será congelada antes
das medições oficiais e não mudará entre `full` e as janelas do mesmo projeto.

**Decisão operacional de 3 de outubro de 2026:** a inspeção nativa de Cosmic
Ray 8.7.0 encontrou 213 IDs instalados e confirmou que `init` rejeita `[{}]`
para operadores sem argumentos, incluindo automaticamente todos os operadores
instalados sem argumentos. O responsável autorizou manter 8.7.0 e usar um
adaptador explícito que restringe o registro de provedores aos dez IDs antes
de `init`. O catálogo instalado precisa conter os dez; o catálogo adaptado,
o TOML e os dumps precisam restringir-se à lista escolhida. O TOML registra
essa lista em `[mutation-analysis].selected-operators` e deixa a tabela
nativa de parametrizações vazia. O adaptador conserva as implementações
nativas, não inventa argumentos e não filtra sessões depois da geração.
Essa decisão não qualifica o perfil nem resolve a normalização de status de M11.

**Decisão inicial para M11–M12, de 3 de outubro de 2026 (substituída abaixo):** o responsável
autorizou manter o contrato atual de Cosmic Ray 8.7.0 e o bloqueio oficial de
timeout/status, sem estender o adaptador nem trocar a ferramenta. O resultado
nativo `normal/killed` pode representar timeout ou falha; o texto `"timeout"`
também pode ser stdout de uma falha e não é um discriminador seguro.
Desenvolvimento preserva esse par e registra a limitação; não fornece uma
contagem separada comprovada de timeouts de mutante em Python. Nenhum desses
resultados é comparável oficialmente. O responsável também autorizou
`run --mode development` após checks nativos completos e compatíveis com o
ambiente congelado, mesmo com `profile.qualified=false`. `official` continua
exigindo perfil qualificado e, em Python, permanece bloqueado pela limitação
de status. Essa autorização não qualifica fixtures, perfis ou candidatos.

**Decisão posterior de 3 de outubro de 2026:** o responsável escolheu estender
o adaptador de Cosmic Ray 8.7.0 com evidência estruturada de timeout por mutante.
Mantêm-se versão, dez operadores, distribuidor local, suíte e execuções nativas.
O observador registra o `TimeoutExpired` real de `Popen.communicate`, o código
de saída e o `job_id`, sem substituir a execução, o encerramento do grupo de
processos ou os resultados nativos. `test-events.jsonl` é auditado contra
SQLite/dump e a configuração congelada. `normal/killed` com timeout observado
vira `canonical_status=timeout`; sem timeout, a saída não zero vira `killed`.
Timeout fica fora do denominador do escore. Texto de stdout nunca decide essa
classificação. Versão do contrato e digest do observador acompanham a decisão
de qualificação. Sessões antigas, ausentes ou inconsistentes permanecem
bloqueadas e exigem nova execução; não recebem recibos reconstruídos.
Essa extensão permite resolver o bloqueio específico de status para sessões
com evidência válida, mantendo a exigência de qualificação de pesquisa para
`official`. Provas em fixtures não qualificam perfis ou candidatos.

**Decisão para destravar M16, de 3 de outubro de 2026:** o responsável
autorizou uma task prévia de recepção do vínculo individual de triagem e da
aprovação explícita de pesquisa. Escolheu ampliar `PROJECT.json` com
`screening_reference` e `research_approval`, mantendo a lista de projetos.
A aprovação externa identifica responsável e data com fuso e vincula
projeto, SHA, imagem, configuração, suíte, perfil e registro individual de
triagem à evidência nativa revisada. Digests verificam os bytes referenciados;
não constituem qualificação por si mesmos. O programa apenas consome a
decisão do responsável, exige auditorias nativas completas e preserva a
aprovação nos inputs oficiais, sem editar locks ou decisões nativas. M13
somente aceita um candidato após essa aprovação e prova completa de
desenvolvimento. A aprovação declarativa não substitui execução real, e
aprovações sintéticas dos testes ficam em diretórios temporários. Os perfis
reais continuam sem qualificação; M16 continua dependente de candidatos
Java e Python indicados pelo responsável.

Todas as ocorrências elegíveis dos operadores selecionados entram na execução da
respectiva ferramenta. Ela pode registrar uma ocorrência como não coberta ou
excluída sem executar testes sobre ela; esses casos permanecem nas contagens,
com o status nativo preservado. A seleção de operadores não depende de uma
correspondência entre Java e Python.

**Revisão autorizada em 6 de outubro de 2026:** o
[fluxo otimizado](optimized-flow-pt-br.md) substitui a exigência operacional de
qualificação integral seguida de desenvolvimento integral antes da coleta.
O novo contrato separa amostra técnica, autorização de coleta e aceitação após
execuções oficiais completas e estáveis. Mantém operadores, produção elegível,
suíte disponível e evidência estruturada de timeout. Acrescenta interrupção na
primeira falha por mutante, paralelismo isolado com recursos congelados,
referências explícitas para conjuntos idênticos e medição de tempo decorrido.
As decisões datadas acima documentam a evolução; seus requisitos substituídos
não se aplicam aos novos artefatos `mutation-flow-v2`.

## 3. Medidas propostas

Registrar por condição o total de mutantes gerados, mortos, sobreviventes, não
cobertos, com timeout, inválidos, com erro e excluídos, sempre com a semântica
nativa e sua normalização explícita. Essas contagens e o escore bruto abrangem
todas as ocorrências dos operadores selecionados no perfil da linguagem. O escore
bruto é
`mortos / (mortos + sobreviventes + não cobertos)`; se o denominador for zero,
o escore é indefinido. Timeout, inválido, erro e excluído ficam separados e fora
do denominador. `EM` desconhecido acompanha o resultado, sem ser substituído por
zero comprovado. Classificar como não coberto exige evidência nativa; status
desconhecido falha na normalização. Um timeout do comando torna a condição
incompleta e não produz escore oficial.

A fórmula teórica `ms = DM / (M - EM)`, com `DM` mortos, `M` gerados e `EM`
equivalentes, permanece como referência. Como `EM` é desconhecido, esse valor
ajustado não é calculável neste protocolo; o escore bruto acima não presume
`EM = 0`.

Para medir perda de informação, comparar por identidade estável os mutantes de
`full` que eram mortos ou sobreviventes e que permanecem no escopo de cada
janela. Relatar a fração abrangida em cada grupo e mudanças de status para o
mesmo mutante. Abrangência de mutantes não mede diretamente preservação de
defeitos reais, e sobrevivência não confirma uma lacuna de teste sem análise
adicional. Mutantes novos, ausentes ou não mapeáveis devem aparecer como tais,
sem igualdade forçada entre relatórios. Essa comparação temporal usa os
mutantes do mesmo projeto e perfil; não exige parear mutantes Java e Python.

Medir tempo de parede da ferramenta com relógio monotônico, separando preparo
do ambiente, descoberta/geração e execução quando os recibos permitirem. Registrar
timeout por mutante e timeout do comando como eventos distintos. CPU e memória
podem ser observadas, mas não são métricas obrigatórias desta proposta. Nas
medições oficiais, preservar as três durações e apresentar mediana, mínimo,
máximo e amplitude por condição; a comparação descritiva explicará ganhos de
tempo junto com a quantidade e o estado dos mutantes perdidos em cada janela.
Todo o tempo de geração e execução dos operadores selecionados entra na medida.
### Decisão de 12 de outubro de 2026: consenso conclusivo

**Atualização operacional de 25 de outubro de 2026:** a autorização de novas
coletas e o aceite podem ser emitidos automaticamente pela política fixa
`automatic-decisions-v1`, sem atribuição de responsável. Essa mudança preserva
integralmente o consenso descrito nesta seção, sem mínimo de escore ou limites
novos de conflitos/inconclusivos. Prontidão, aceite e arquivamento continuam
distintos. O [guia de decisões automáticas](automatic-decisions-pt-br.md)
documenta inputs, artefatos e compatibilidade histórica.

O responsável autorizou aproveitar a coleta do Commons CSV sem repetir o PIT,
adotando a opção 2: `conclusive-consensus-v1`. Esta decisão substitui o bloqueio
automático de toda a condição quando há divergência de status. As três execuções
originais, seus estados nativos, recibos e tempos permanecem preservados.

Exigir três repetições completas com as mesmas identidades estruturais e o
mesmo contexto congelado. Se o único estado conclusivo observado for `killed`,
consolidar como morto; se for `survived`, consolidar como sobrevivente, mesmo
quando as outras observações forem timeout ou erro. Registrar o número de
observações que apoiam a classificação e todas as evidências originais.
Quando aparecem morto e sobrevivente para a mesma identidade, registrar conflito
e excluir somente esse mutante do escore, sem escolher um dos dois resultados.
Quando aparecem apenas timeout/erro, manter o caso inconclusivo e fora do escore.
Estados uniformes de falta de cobertura, invalidade ou exclusão mantêm a
normalização já estabelecida; falta de cobertura continua no denominador.
Outras divergências não previstas e populações diferentes continuam bloqueadas.

A aceitação é da população consolidada, não uma declaração de estabilidade:
`stable=false` e os resultados originais `unstable` permanecem visíveis.
O relatório e a auditoria do corpus usam a mesma regra, preservam as três
durações e não simulam economia de execuções já realizadas. Não compartilhar
observações entre janelas distintas para resolver inconclusivos. A janela de
12 meses continua referenciando 9 meses somente quando os escopos são iguais.

Esta política vale para Java e Python após a normalização nativa comprovada.
Não substitui baseline, qualificação técnica, autorização de coleta nem auditoria
dos resultados contra XML/SQLite/recibos. A classificação é observacional;
recuperações apoiadas por uma única repetição e conflitos devem aparecer como
limitações. Como foi adotada após observar os dados do Commons CSV, documentar
essa natureza retrospectiva ao apresentar os resultados da pesquisa.

## 4. Decisão e qualificação pendente

A exigência anterior de usar somente a interseção semântica entre PIT e Cosmic
Ray foi substituída pela definição de perfis nativos independentes. A restrição
anterior a uma única família de trocas de fronteira também deixa de definir o
perfil da primeira versão. Os perfis selecionados na seção 2 incluem fronteiras,
outras comparações e aritmética, além de condições ou lógica. Nenhum operador
desses perfis foi qualificado nesta branch.

A conclusão principal será sobre o efeito das janelas temporais dentro de cada
projeto e de seu perfil fixo. Os resultados de Java e Python poderão ser
discutidos em conjunto como padrões observados, sem atribuir a diferenças entre
escores brutos uma superioridade de linguagem, ferramenta ou janela. O alcance
das conclusões sobre mutação dependerá dos operadores efetivamente qualificados
em cada perfil.

A geração, execução e normalização nativas têm provas de implementação em
fixtures Java/Python; a rastreabilidade temporal e a detecção de instabilidade
estão implementadas. Isso não substitui a qualificação em candidatos reais.
No fluxo revisado, antes da coleta ainda faltam validação técnica real e
autorização individual vinculada a SHA, imagem, suíte, perfil e triagem. O aceite
final do corpus depende da coleta completa e estável, posteriormente auditada.
A tentativa Werkzeug com
timeout de 600 segundos terminou bloqueada; consulte o [estado atual](status-pt-br.md).

A [especificação geral](../../research/full-specification.md) já descreve a
frente independente PIT/Cosmic Ray e mantém MutPy como histórico. Este protocolo
não reativa o piloto integrado nem autoriza coleta oficial.
