# Plano de refatoração da trilha de mutação

Data: 24 de outubro de 2026. Estado: etapas 0–8 executadas para migração e
auditoria local/nativa. A opção A encerrou a validação técnica: 14 casos nativos
passaram sem skips; os replays HTTPX e Commons CSV coincidem entre versões.
Os bundles M08/M09 ausentes foram substituídos, com autorização, por referências
nativas novas e reproduzíveis; não são apresentados como evidência recuperada.
Resultados: [registro da execução](refactoring-progress-pt-br.md) e
[validações nativas](refactoring-native-validation-pt-br.md).

O responsável escolheu uma reorganização ampla, priorizando legibilidade,
manutenção e organização, com preservação do comportamento e dos resultados.
Este plano governa a migração de `tools/mutation-analysis/`; não redefine o
protocolo científico nem autoriza novas coletas oficiais.

## 1. Objetivo, alcance e limites

Organizar o pacote em responsabilidades reconhecíveis, reduzir arquivos e
funções extensos, esclarecer dependências e manter uma suíte de testes útil.
Classes serão utilizadas para componentes com estado ou ciclo de vida; cálculos
e transformações continuarão como funções quando isso for mais legível.

Incluído:

- Código, testes, empacotamento e exemplos da frente independente.
- Documentação operacional, arquitetura e decisões relacionadas à migração.
- Classificação dos Git changes e commits pequenos, explicitamente delimitados.
- Remoção de código ou testes comprovadamente redundantes, com registro da
  responsabilidade preservada e do teste que a cobre.

Fora deste trabalho:

- Recuperação das evidências do Werkzeug.
- Provisionamento das duas VMs, S3 e automação dos lotes.
- Alteração de autorizações, critérios de aceite ou decisões metodológicas.
- Redução de repetições, operadores, testes dos projetos ou população de mutantes.
- Migração dos formatos e da árvore de artefatos científicos existentes.
- Exclusão ou regravação de evidências, harnesses históricos ou insumos de reprodução.
- Reformulação das outras trilhas, do site ou do piloto histórico.

## 2. Referência que deve ser preservada

A referência é o comportamento atual da árvore de trabalho, incluindo as
mudanças funcionais já existentes. Não usar somente `HEAD`: há alterações de
consenso, resumo oficial, tolerância de tempo e compatibilidade Java ainda não
commitadas. Cada mudança deve ser classificada antes da migração.

Na última verificação completa registrada nesta conversa, a suíte executou
248 testes, com uma falha, um erro e 13 testes opcionais ignorados. Os dois
problemas estavam na relação entre exemplos operacionais do README e seus
testes. Essa execução antecede este plano e deve ser repetida na etapa 0.

Contratos invariantes:

| Área | Comportamento preservado |
|---|---|
| Entradas | Comandos, argumentos e validações de configuração existentes; versões e ordem literal dos perfis PIT/Cosmic Ray. |
| História | SHA âncora, histórico completo pelo primeiro pai, UTC, meses de calendário, linhagens e conjuntos aninhados. |
| Suíte | Código e suíte declarados permanecem disponíveis; exclusões upstream e exceções existentes mantêm seus vínculos. |
| Execução | Docker Linux, imagem congelada, isolamento, tratamento de falhas e timeouts, sem retomada de tentativas parciais. |
| Medições | Uma repetição de desenvolvimento; três repetições oficiais por condição distinta não vazia; referências para escopos iguais. |
| Resultados | Identidades, normalização, contagens, denominadores, valores desconhecidos, consenso e estabilidade estrita. |
| Tempo | Tempo decorrido separado do esforço nativo; tolerância absoluta de um microssegundo e tolerância relativa zero na reconciliação aplicável. |
| Persistência | Evidências imutáveis, formatos, caminhos relativos, referências e projeções substituíveis atuais. |
| Aceite | Separação entre preparação técnica, autorização de coleta, relatório e auditoria do candidato/corpus. |

Os formatos antigos não serão silenciosamente corrigidos ou convertidos durante
a refatoração. Uma contradição funcional descoberta vira correção separada,
com caso de regressão, justificativa e decisão quando afetar a metodologia.

## 3. Organização pretendida

Estrutura de responsabilidades, a ser concretizada sem criar arquivos vazios
ou classes que apenas repassem chamadas:

```text
tools/mutation-analysis/
  README.md
  pyproject.toml
  aws/
  examples/
  mutation_analysis/
    __init__.py
    __main__.py
    cli.py
    configuration/       # configuração, perfis e validação de entradas
    history/             # Git, inventário, linhagens, janelas e seus modelos
    evidence/            # leitura, publicação imutável, caminhos e recibos
    execution/           # baseline, qualificação, condições e executor OCI
    adapters/
      pit/               # filtros Maven/Gradle, XML e auditoria PIT
      cosmic_ray/        # configuração, sessões, dumps, SQLite e recursos nativos
    results/             # registros, normalização, estatísticas e consenso
    reporting/           # validação das condições, comparação, resumo e renderização
    acceptance/          # autorização, auditoria individual e corpus
    infrastructure/      # identidade EC2 e lançamento das fases
    profiles/            # recursos JSON existentes, inicialmente preservados
  tests/
    unit/
    integration/
    regression/
    support/
    fixtures/
```

Os módulos antigos consumidos por comandos, harnesses ou terceiros poderão
permanecer como fachadas curtas de importação. A implementação terá uma única
fonte; as fachadas não duplicarão algoritmos nem esconderão ciclos. Os imports
internos serão migrados para as responsabilidades novas.

Regras de dependência:

- CLI e lançamento EC2 coordenam casos de uso; não calculam métricas.
- Cálculos de resultados e comparações não executam processos externos.
- Adaptadores concentram detalhes de PIT e Cosmic Ray.
- Acesso ao Git e ao Docker fica em fronteiras explícitas e testáveis.
- Auditoria compartilha leitores e regras canônicas, sem importar auxiliares
  privados do orquestrador de execução.
- Modelos e erros compartilhados pertencem ao domínio correspondente.
- Imports locais não devem ser usados apenas para disfarçar dependências circulares.

Arquivos com mais de aproximadamente 300–400 linhas ou funções com muitas
responsabilidades recebem revisão. O tamanho é um sinal, não um limite que
justifique fragmentação artificial. Comentários explicam decisões e invariantes;
histórico de execução e narrativas extensas ficam na documentação.

## 4. Etapas e critérios de aceite

### Etapa 0 — Congelar a referência e estabelecer uma suíte verde

1. Inventariar alterações rastreadas e não rastreadas, imports externos,
   comandos, recursos empacotados e arquivos usados pelos harnesses.
2. Preservar um snapshot recuperável do código atual e seu diff, separado das
   evidências científicas e sem incluir credenciais ou caches.
3. Classificar os Git changes como funcional necessário, documentação,
   reprodução, transitório ou mudança não relacionada.
4. Reexecutar os testes e corrigir os dois problemas documentados do README.
   Preservar a verificação do fluxo e das barreiras de autorização; não apagar
   asserções apenas para obter sucesso.
5. Capturar resultados de referência determinísticos para Java e Python:
   escopos, identidades, normalização, consenso, relatórios e decisões.

Aceite: suíte padrão sem falhas ou erros, testes nativos pendentes identificados
separadamente, referência reproduzível e alterações preexistentes classificadas.

### Etapa 1 — Instalação, recursos e identificação do código

1. Configurar a descoberta de subpacotes e os recursos em `pyproject.toml`.
   Atualmente apenas `mutation_analysis` está listado explicitamente.
2. Testar instalação normal em ambiente temporário, fora da árvore do código.
   Validar os entry points, o módulo CLI, os perfis e os recursos nativos sem
   depender do diretório de trabalho ou de `PYTHONPATH` do checkout.
3. Tornar o inventário do controlador recursivo e determinístico, incluindo os
   subpacotes e recursos executáveis. O `controller_digest()` atual usa globs
   da raiz e não identifica código movido para subdiretórios.
4. Extrair raízes e recursos de forma explícita. Revisar usos de `__file__`,
   `parents[n]`, arquivos vizinhos e descoberta implícita da raiz do repositório.

Aceite: instalar e importar todos os componentes sem dependências ausentes;
alterar um módulo aninhado muda a identificação do controlador; caches não a
alteram; o empacotamento inclui todos os recursos necessários.

### Etapa 2 — Extrair evidências e acesso ao histórico Git

1. Separar leitura/validação de JSON, duração e recibos da execução.
2. Separar o acesso ao Git e seus parsers do cálculo das janelas e linhagens.
3. Manter os modelos e a ordenação determinística; preservar os casos de
   renomeação, cópia, merges, datas fora de ordem, modos e bytes LF/CRLF.
4. Substituir imports privados entre módulos por interfaces pequenas e explícitas.

Aceite: mesmas seleções, datas de corte, evidências de linhagem e bloqueios;
mesma publicação imutável e proteção de caminhos.

### Etapa 3 — Separar os adaptadores nativos

1. PIT: separar modelos, filtros Maven/Gradle, parser XML, execução e auditoria.
2. Cosmic Ray: separar configuração/recursos, execução de sessões e auditoria
   de dumps/SQLite; preservar falhas e política de paralelismo.
3. Manter conteúdo dos comandos e arquivos nativos produzidos, incluindo
   argumentos de operadores e observação de timeout.
4. Congelar inicialmente os bytes do observador de timeout. Seu hash atual é
   calculado a partir do próprio arquivo, e esse código é copiado ao contêiner.
   Se for realocado, preservar o conteúdo exato como recurso instalável e
   apontar o carregamento para ele. Não refatorar seu conteúdo nesta etapa.

Aceite: mesmos filtros, comandos, identidades, registros normalizados e eventos;
o observador empacotado tem os bytes esperados e funciona no contêiner.

### Etapa 4 — Reorganizar baseline, qualificação e execução

1. Separar pré-requisitos, execução de uma condição e coordenação das repetições.
2. Manter o executor OCI como fronteira com estado/ciclo de vida, extraindo
   verificações e captura de arquivos quando houver responsabilidade distinta.
3. Consolidar a definição das janelas e das constantes compartilhadas.
4. Preservar isolamento, falhas, interrupções, saídas novas e grupos equivalentes.

Aceite: fluxo completo sintético Java/Python produz o mesmo contrato de saída;
falhas interrompem as mesmas etapas e preservam as evidências esperadas.

### Etapa 5 — Separar resultados, relatórios e aceitação

1. Separar registros/normalização/consenso das validações e da apresentação.
2. Separar leitura de condições, comparação temporal, resumo e renderização.
3. Renomear internamente a auditoria que atende ambos os modos para refletir
   sua responsabilidade; preservar imports utilizados por harnesses existentes.
4. Organizar autorização, auditoria do candidato e consolidação do corpus.
5. Remover duplicações somente depois de demonstrar equivalência dos validadores,
   inclusive rejeição de dados inválidos. Não tornar um leitor mais permissivo
   para unificá-lo com outro.

Aceite: resultados de referência equivalentes, mesmos critérios de bloqueio,
mesmos campos/escores e evidências antigas intactas.

### Etapa 6 — Reorganizar testes e reduzir o que é redundante

1. Separar testes unitários, integração e regressão; compartilhar construtores
   pequenos de fixtures em `support/`, sem dependências entre classes de teste.
2. Migrar mocks para fronteiras externas, reduzindo asserções sobre nomes
   privados, disposição interna ou frases incidentais.
3. Manter testes executáveis dos exemplos CLI e das regras documentadas.
4. Para cada remoção, registrar o comportamento já coberto e o teste substituto.
5. Ajustar a descoberta para incluir subdiretórios e reportar explicitamente
   testes nativos não executados. Não reduzir a suíte upstream dos candidatos.

Aceite: nenhuma regressão relevante perde cobertura; os testes ativos passam;
comandos de descoberta continuam encontrando todos os grupos pretendidos.

### Etapa 7 — Documentação e organização do repositório

1. Enxugar o README da ferramenta para instalação, operação, arquitetura,
   artefatos, interpretação e comandos de verificação.
2. Mover o histórico de implementação para documentação histórica identificada,
   corrigindo os links relativos. Não apagar justificativas científicas.
3. Separar decisões e justificativas de estado operacional; reconciliar referências
   antigas a estabilidade, coleta e aceitação com os limites atuais.
4. Documentar o mapa antigo → novo e como executar testes locais e nativos.
5. Classificar restos de execução sem excluir insumos necessários à reprodução.
   Não reorganizar evidências antigas nem implementar seu arquivamento neste lote.

Aceite: um leitor novo encontra o fluxo ativo e os testes sem percorrer o
histórico; os links relevantes funcionam e o histórico permanece consultável.

### Etapa 8 — Validação final e fechamento dos Git changes

1. Executar a matriz da seção 5 após a última alteração funcional.
2. Auditar o diff e a lista de arquivos a commitar, sem usar inclusão indiscriminada.
3. Separar correções da referência, mudanças estruturais e documentação em
   commits pequenos, em inglês e no padrão Conventional Commits.
4. Descartar apenas o que foi classificado e preservado quando necessário.
   Não usar limpeza global de arquivos não rastreados.
5. Conferir o intervalo de commits: nenhuma evidência científica, credencial,
   cache ou insumo volumoso foi incluído incidentalmente.

Aceite: árvore de trabalho limpa quanto às mudanças deste trabalho; qualquer
item preservado fora dos commits fica identificado. Nenhum push é incluído
automaticamente no fechamento.

## 5. Matriz mínima de testes automatizados

| Camada | Casos obrigatórios | Evidência de sucesso |
|---|---|---|
| Configuração/instalação | Campos inválidos, perfis exatos, imports antigos necessários, entry points, recursos e execução fora do checkout. | Pacote instalado passa os testes de fumaça sem depender dos fontes locais. |
| História Git | Primeiro pai, corte inclusivo, UTC, calendário, cópia/rename/merge, histórico incompleto e bytes/modes. | Mesmo conjunto e evidência para cada janela; mesmos bloqueios. |
| Evidência | JSON inválido/duplicado, caminhos perigosos, publicação concorrente, imutabilidade e falhas de I/O. | Nenhuma alteração ou escape; erros preservados. |
| PIT | Maven e Gradle, classes internas, XML, operadores, exclusões originais e filtros efetivos. | Mesmos comandos, identidades, estados e auditorias. |
| Cosmic Ray | Dumps e SQLite, operadores, arquivo selecionado, jobs pendentes/duplicados, timeout real versus texto e sessões paralelas. | Mesmos registros e rejeições; observador e recursos completos. |
| Resultados | Mortos/sobreviventes, uncovered, inválidos, erros, vazios e denominador zero. | Contagens, escore e valores nulos idênticos. |
| Consenso | Três contextos independentes, identidades iguais, recuperação com um ou mais apoios, conflitos, inconclusivos e divergências não suportadas. | Mesma classificação e apoio; observações originais intactas. |
| Fluxo | CLI → escopos → baseline → qualificação → execução → relatório → corpus, nos dois modos e ecossistemas. | Sucesso e bloqueios esperados; mesmas condições canônicas/referências. |
| Relatório/aceite | Publicação apenas após validação, falha preserva projeção anterior, resumo não concede aceite e corpus mantém barreiras atuais. | Mesmo documento lógico e nenhuma promoção indevida. |
| Identificação | Mudança em subpacote/recurso, exclusão de caches, mudança de ambiente entre fases e hash do observador. | Mudanças reais detectadas, recursos preservados e drift bloqueado. |

Camadas de execução:

1. Unitários e integração sintética em cada etapa, sem infraestrutura AWS.
2. Suíte completa antes de fechar cada migração importante.
3. Comparação diferencial da referência antiga e da nova, em processos isolados,
   para evitar colisões de imports entre versões.
4. Integração nativa pequena com Docker Linux: PIT Maven, PIT Gradle e Cosmic Ray,
   usando as mesmas imagens, operadores e configurações de referência.
5. Fumaça de empacotamento/instalação e execução em Windows e Linux.
6. Reprocessamento somente de leitura de evidências completas disponíveis,
   quando seus insumos e caminhos puderem ser restaurados sem regravar os originais.
   O pacote incompleto do Werkzeug não serve como aprovação desse teste.

A suíte padrão deve ficar totalmente verde. Testes nativos opcionais ignorados
não contam como validação nativa. Se a infraestrutura necessária faltar, registrar
o impedimento e manter a liberação nativa pendente; não substituir sua evidência
por fixtures nem iniciar coletas caras para contornar o problema.

## 6. Comparação dos resultados e hashes

- A migração deve manter formato, campos, ordenação e serialização quando o
  mesmo dado determinístico é processado. Testar igualdade de bytes nesses casos.
- Para testes com diretórios temporários ou relógios, declarar antecipadamente
  os campos variáveis e controlá-los por injeção de relógio/raiz. Não remover
  campos indiscriminadamente para fazer a comparação passar.
- Identidades, estados, contagens, escore, seleção e decisões não entram em uma
  lista genérica de campos ignorados.
- Uma nova execução real terá novas durações e pode apresentar instabilidade
  nativa. Conferir o contrato de medição e a política vigente; não exigir tempo
  de parede idêntico nem modificar resultados para forçar equivalência.
- Mover o código altera legitimamente a identificação do controlador. Novas
  execuções precisam registrar o código novo e passar pelos pré-requisitos
  existentes; não apresentar o hash novo como se fosse o controlador histórico.
- Evidências e hashes históricos permanecem intactos. Mudanças no leitor não
  autorizam reescrita de recibos, decisões ou aprovações antigas.

## 7. Estratégia de commits e reversão

Sequência sugerida: correção da referência → empacotamento → evidências/história
→ adaptadores → execução → resultados/aceitação → testes/documentação.
Cada commit deve ter verificações pertinentes concluídas e escopo revisável.

Se uma extração mudar saídas ou bloqueios, interromper a próxima migração,
localizar a diferença com o teste diferencial e corrigir ou reverter somente
o commit da extração. Não misturar ajustes científicos à correção estrutural.

Antes de mover arquivos de entrada referenciados por configuração congelada,
comprovar que eles não participam de uma evidência preservada. Quando participam,
manter a localização histórica e documentar a fronteira com a organização nova.

## 8. Definição de conclusão

- Estrutura por responsabilidade e dependências compreensíveis, sem ciclos.
- CLI, contratos científicos e artefatos externos preservados.
- Referência e implementação nova concordam nos testes diferenciais.
- Suíte padrão verde, testes necessários mantidos e integrações nativas verificadas
  antes de declarar o fluxo nativo validado.
- Pacote instalado inclui subpacotes, perfis e recursos executáveis.
- README curto, mapa de arquitetura, decisões e histórico separados.
- Código removido tem motivo; comentários restantes explicam o necessário.
- Commits delimitados e revisados; evidências e insumos preservados.
- Relatório final identifica comandos, resultados, limitações e pendências.

Testes demonstram os contratos cobertos e reduzem o risco da migração; não
comprovam estabilidade universal de ferramentas externas. A conclusão deve
distinguir preservação do comportamento, validação nativa e aceite científico.

## Referências internas

- [Fluxo operacional atual](optimized-flow-pt-br.md).
- [Protocolo e decisões metodológicas](protocol-proposal-pt-br.md).
- [Estado registrado da trilha](status-pt-br.md).
- [Ferramenta independente](../../../tools/mutation-analysis/README.md).
- [Padrões de código](../../../.agents/skills/project-coding-standards/SKILL.md).
