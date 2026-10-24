# Execução da refatoração de mutação

Início: 24 de outubro de 2026. Plano governante:
[refactoring-plan-pt-br.md](refactoring-plan-pt-br.md).

## Etapa 0: referência

A referência inclui a árvore de trabalho anterior às extrações, não apenas
`HEAD`. Snapshot recuperável, manifesto SHA-256, diff binário e inventário Git:
`qualification-artifacts/refactoring-2026-10-24/`. Esse diretório é ignorado e
não integra os commits. O snapshot contém 73 arquivos de código, testes,
fixtures e documentação; não copia credenciais, caches ou execuções científicas.

Classificação dos changes encontrados:

| Arquivos preexistentes | Classe e destino |
|---|---|
| `mutation_analysis/{results,report,runner,corpus}.py` e testes correspondentes | Funcional necessário: consenso autorizado, preservação da instabilidade bruta, resumo oficial e tolerância absoluta de tempo. Preservar e versionar antes das extrações. |
| `mutation_analysis/{pit,java_mapping}.py` e testes correspondentes | Funcional necessário: compatibilidade Java e exclusões upstream vinculadas à evidência. Preservar e versionar separadamente. |
| `mutation_analysis/{artifacts,cli}.py`, `test_artifacts.py` | Funcional necessário: projeção `summary.json` e comunicação da CLI. Preservar junto ao resumo. |
| `README.md` | Documentação funcional e histórico. Preservar; corrigir exemplos e separar histórico na etapa 7. |
| `docs/tracks/mutation/{aws-vm,optimized-flow,protocol-proposal,status}-pt-br.md` | Documentação preexistente de decisões e operação. Preservar fora dos commits estruturais. |
| `docs/tracks/mutation/evidence-cleanup-2026-10-11.md` | Registro de reprodução e limpeza anterior. Preservar fora dos commits estruturais. |
| `docs/tracks/mutation/refactoring-plan-pt-br.md` | Plano autorizado deste trabalho. Versionar como documentação. |
| `qualification-harnesses/` | Reprodução: scripts, configurações, Dockerfiles e arquivos `source.tar`. Preservar nos caminhos históricos, sem incluir em commits. |
| Exclusão de `aws/werkzeug-config.example.json` e novo `aws/httpx-config.example.json` | Troca preexistente de exemplo operacional. Preservar fora dos commits estruturais; não restaurar Werkzeug. |
| `.gitignore` | Mudança não relacionada: remoção de `.obsidian`. Preservar fora dos commits deste trabalho. |

Imports históricos usados pelos harnesses: `baseline.require_baseline`,
`config.load_config`, `history_scopes.validate_checkout`,
`qualification.FLOW_CONTRACT`, `runner.require_run_prerequisites`,
`oci_executor.DockerOciExecutor`, `research_approval.read_research_approval`,
`artifacts.write_json_once`, `corpus._candidate`, `corpus.corpus_document` e
`corpus.consolidate_corpus`. Fachadas precisam preservar esses acessos.

Recursos executáveis: observador `cosmic_timeout.py`, código do adaptador e
sondagem Cosmic Ray, filtros Maven/Gradle e perfis JSON. Entradas públicas:
`mutation-analysis`, `python -m mutation_analysis` e
`python -m mutation_analysis.aws_vm`.

### Verificação diferencial

`tools/mutation-analysis/tests/reference_probe.py` roda em processos separados,
com cada versão escolhida por `PYTHONPATH`. O diretório das fixtures é idêntico
entre processos; datas Git, durações sintéticas e identidades são controladas.
Não há lista de campos descartados. Comparar os arquivos JSON produzidos por
igualdade de bytes. A captura inclui perfis, hash do observador, escopos Java e
Python com rename, normalização, contagens, consenso, bytes de relatórios nos
dois modos, resumo oficial e bloqueios do corpus sem candidatos.

Fixtures não comprovam validação nativa nem aceitação científica.

### Ambiente de testes

O sandbox Windows rejeitou escrita no TEMP e criação de hard links com
`WinError 5`. Não houve alteração da implementação para contornar a proteção.
As execuções seguintes usam TEMP no diretório novo da refatoração e execução
fora do sandbox. Logs das tentativas malsucedidas permanecem separados.

Como esse TEMP fica dentro do checkout, a fixture que representa um diretório
sem Git inicialmente descobriu o `.git` do repositório pai. O executor dos
testes define `GIT_CEILING_DIRECTORIES` no TEMP para isolar essa descoberta.
O módulo de configuração passou seus 26 testes com esse isolamento, sem
mudança de código, teste ou contrato de validação.

O README omitia `run` e `report` de desenvolvimento na sequência executável.
As duas linhas foram restauradas, mantendo o teste da barreira de autorização
oficial e a verificação de que o relatório de desenvolvimento foi publicado.

Resultados locais: os 17 módulos executaram 248 testes, com 13 opcionais
ignorados. Dezesseis módulos passaram; o módulo de configuração passou na
reexecução com descoberta Git isolada. Os dois testes dos exemplos passaram
após a correção. Logs: `stage-0-suite/`, `config-isolated.log` e
`readme-fixed-tests.log`. As tentativas anteriores não foram sobrescritas.
As capturas diferenciais v1 e v2 coincidiram byte a byte entre snapshot e árvore
atual. A versão v3 também cobre fluxos oficiais sintéticos Java/Python com
relógio fixo, sem descartar campos dos resultados.

## Validação nativa

Registrar os resultados nativos separadamente da suíte sintética. Testes
ignorados não contam como execução nativa. Não iniciar coleta oficial ou
reescrever evidências históricas para concluir esta refatoração.

A prova OCI anterior às extrações usou a imagem local
`sha256:03986f0003ee65f83f4cf1b5dc5c26d53074193fbe8b14b21c4a2bd328817370`.
`docker info` confirmou Linux e um container sem montagens executou Python.
A prova do executor bloqueou na verificação anterior ao comando do candidato:
`docker create` excedeu 30 segundos ao montar diretórios Windows. O recibo está
em `native-reference-oci/success/verification/receipt.json`, dentro do diretório
novo da refatoração. Não há resultados de PIT ou Cosmic Ray nessa tentativa.
Não ampliar timeouts nem relaxar isolamento para obter aprovação da refatoração.

## Etapa 1: instalação e identificação

Descoberta recursiva de subpacotes configurada no setuptools. O módulo
`resources.py` explicita leitura do observador, identificação recursiva e contexto
opcional do checkout. O corpus não infere mais contexto de pesquisa a partir de
`parents[3]` de um pacote instalado. As referências gerais continuam apenas como
contexto, sem conceder aceitação.

Os três testes novos de instalação e recursos passaram. Uma instalação normal,
offline, em venv temporário, executou os entry points, todos os imports e os
perfis fora dos fontes e sem `PYTHONPATH`. Um subpacote somente da cópia de build
comprovou a descoberta recursiva. Alterar código aninhado, nome ou recurso muda
o digest; caches não o alteram. O observador preserva seu hash.

A captura diferencial da etapa 1 coincide byte a byte com a referência v3.
A suíte completa executou 251 testes, com 13 opcionais ignorados. Ela detectou
uma referência restante a `COMPONENT` no lançador AWS. A raiz foi restaurada
como import explícito de `COMPONENT_ROOT`; os 23 testes AWS passaram na
reexecução. Os outros 17 módulos passaram na execução completa. Não houve
alteração de regra científica para corrigir a extração.

A tentativa de instalação Linux por cópia para container, sem bind mounts,
também bloqueou em `docker create`, antes da instalação. Foi interrompida;
instalação Linux e integrações nativas continuam pendentes. Nenhum timeout do
produto foi alterado.

## Etapa 2: configuração, evidências e histórico

Implementações de configuração e perfis ficam em `configuration/`; publicação
imutável, proteção de caminhos e leitores de recibos ficam em `evidence/`.
`history/models.py` contém registros imutáveis, `history/git.py` contém processos
e parsers Git, e `history/scopes.py` calcula inventário, linhagens e janelas.
Os módulos anteriores preservam imports de compatibilidade.

`GitRepository`, `read_run_evidence`, `native_duration`,
`require_native_receipt` e `unique_config_object` fornecem interfaces explícitas.
Corpus e qualificação deixaram de importar leitores privados do orquestrador.
As validações de JSON do relatório continuam separadas: elas têm contratos de
rejeição diferentes e não foram tornadas mais permissivas.

A comparação diferencial da etapa 2 coincide byte a byte com a referência v3.
Os 24 testes de histórico passaram, incluindo cópia, rename, merges, calendário,
datas fora de ordem, objetos ausentes, limites de similaridade e bytes Git.
A suíte completa da etapa 2 passou: 251 testes, 13 opcionais ignorados e nenhum
erro ou falha. Instalação normal e imports de compatibilidade continuam cobertos.

## Etapa 3: adaptadores nativos

PIT separa modelos, mapeamento de classes, filtros, XML, execução e auditoria.
Cosmic Ray separa modelos, mapeamento de sessões, configuração e adaptador,
sondagem de capacidades, dumps/SQLite e execução paralela. A coordenação da
qualificação mantém validação de linguagem em `execution/qualification_entrypoints.py`.
Imports históricos continuam disponíveis nas fachadas.

O observador foi copiado sem alteração para
`adapters/cosmic_ray/timeout_observer.py`. SHA-256 da referência, do recurso novo
e do blob Git anterior: `9684cfa16e6fb20e466d45f2fac866d256d4b7e54b0256360f8e32a4718a98d9`.
Uma regra específica em `.gitattributes` impede conversão de fim de linha nesse
recurso. O teste de instalação verifica esse hash fixo, além de conferir a
leitura do recurso e todos os imports no pacote instalado.

A comparação diferencial da etapa 3 coincide byte a byte com a referência v3.
A verificação estática encontrou 52 módulos sem ciclos, considerando também
imports locais. Dois mocks de mapeamento Java ainda apontavam à fachada;
foram corrigidos para a fronteira consumida pelo código. Os 15 testes de
mapeamento e as duas execuções duplicadas desses testes passaram na reexecução.
Nenhuma asserção foi removida. A prova nativa continua pendente pelo bloqueio
Docker já registrado.

A suíte da etapa 3 executou 251 testes, com 13 opcionais ignorados. Os únicos
erros foram os dois mocks Java, também executados por import duplicado no
módulo otimizado. Todos os casos afetados passaram nas reexecuções registradas;
os demais casos passaram na execução completa. Instalação normal incluiu os
subpacotes e o observador realocado. O probe usa a API de limpeza disponível
no Python 3.11, versão mínima declarada pelo pacote.

## Etapa 4: execução e infraestrutura

Baseline, pré-requisitos, execução de condição, repetições, contratos, seleção
técnica e auditoria técnica têm módulos próprios em `execution/`. `WINDOWS`
possui uma única definição, em `history/models.py`. `DockerOciExecutor` conserva
estado e ciclo de vida; verificações do checkout e captura de arquivos ficam
em `execution/workspace.py`, mantendo os aliases estáticos anteriores.

O lançador EC2 e a leitura de ambiente/IMDSv2 ficam em `infrastructure/`.
`python -m mutation_analysis.aws_vm` continua válido. A extração não executou
operações AWS, não alterou comandos nativos e não mudou repetições ou aliases
de condições equivalentes.

A comparação diferencial da etapa 4 coincide com a referência v3. A análise
estática encontrou 66 módulos sem ciclos. A suíte executou 251 testes, com 13
opcionais ignorados. As falhas se limitaram a destinos antigos de mocks PIT/OCI;
os módulos completos afetados passaram na reexecução: 20 testes PIT e oito OCI.
Os demais módulos passaram na execução completa, incluindo instalação normal.
Os 23 testes AWS também passaram na execução dirigida.

## Etapa 5: resultados, relatórios e aceitação

`results/` separa registros, normalização, estatísticas e consenso. `reporting/`
separa leitura estrita, condições, comparação, resumo, renderização e publicação.
`acceptance/` organiza autorização, auditoria de condições, auditoria individual
e corpus. `audit_condition` atende ambos os modos; `corpus.audit_development`
continua como alias compatível, assim como os imports usados pelos harnesses.

Não houve unificação de leitores com regras de rejeição diferentes. O pacote
`results` preserva o caminho de import anterior. As projeções e a árvore de
evidências mantêm seus formatos e caminhos.

A suíte completa passou na primeira execução da etapa: 251 testes, 13 opcionais
ignorados e nenhuma falha ou erro. A captura diferencial coincide byte a byte
com a referência v3. A análise estática encontrou 85 módulos sem ciclos.

Uma comparação AST complementar avaliou os corpos de 187 funções da referência,
normalizando apenas imports realocados, nomes internos explicitamente renomeados
e docstrings. Não encontrou diferenças de cálculo inesperadas. As três diferenças
intencionais são o inventário recursivo do controlador, a raiz explícita do
contexto de screening e o carregamento do observador como recurso instalável.
Essa análise complementa os testes; não substitui a execução nativa.

## Etapa 6: descoberta, fixtures e testes

Testes foram separados em `unit/`, `integration/` e `regression/`, com
construtores pequenos em `support/`. Imports entre módulos de teste foram
eliminados. Raízes de fixtures, componente e repositório agora são explícitas.
Os 13 testes nativos continuam descobertos e condicionados às variáveis
originais, em módulos `test_native_*.py` próprios.

O inventário anterior tinha 251 execuções e 249 casos distintos: importar
`BuildMappingTests` em outro módulo executava duas vezes seus dois métodos.
Os 249 casos foram preservados; apenas essas duas execuções redundantes saíram.
Dois testes novos verificam ausência de ciclos de produção e independência
dos construtores/testes. Resultado: 251 casos distintos, sem perda de casos.
Inventários antes/depois estão na raiz ignorada da refatoração.

A execução completa encontrou uma chamada residual ao nome antigo da fixture
Java nos testes PIT. Corrigida para `JavaBuildFixture`; os 17 testes desse
módulo passaram na reexecução. Os demais módulos passaram, com os 13 opcionais
ignorados. Não houve ajuste em código científico para corrigir o teste.

O teste nativo de timeout foi adaptado para ler uma execução de desenvolvimento
completa, em vez da amostra de qualificação. Continua exigindo os três estados,
escore e bloqueio oficial sem autorização. Sua execução real está pendente e
será registrada separadamente, sem atribuir sucesso a um teste ignorado.

A captura executada com os pacotes antigo e novo coincide byte a byte:
496.831 bytes, SHA-256
`441b74e827fc821e4321c4e9b1b3b1f5c122a54f325b8b49443f7dcc98fff86b`.

## Etapa 7: documentação ativa e histórico

O README ativo concentra instalação, operação, contratos, artefatos e testes.
O conteúdo anterior foi arquivado integralmente em
`historical-implementation-pt-br.md`, com aviso de contexto histórico e links
relativos corrigidos. Uma comparação automatizada confirmou a preservação do
texto completo, descontando somente o ajuste desses links e o novo prefácio.

`architecture-pt-br.md` apresenta responsabilidades, dependências e mapa de
imports antigos para os novos pacotes. O registro separado
`refactoring-native-validation-pt-br.md` identifica tentativas, impedimentos,
comandos e integrações ainda não executadas. Nenhuma evidência ou harness foi
movido, excluído ou incluído nos commits.

Os dois testes dos exemplos README passaram: parsing de todos os comandos e
modos, e execução da sequência com fronteiras Docker/qualificação sintéticas.
Foram conferidos os links locais do README e dos cinco documentos da
refatoração, incluindo o arquivo histórico: nenhum destino ausente.

No replay somente de leitura, as versões antiga e nova geraram a mesma saída
de comparação de 9.852 bytes. Commons CSV teve relatório oficial validado,
projeções com hashes iguais e auditoria completa sem razões de bloqueio.
HTTPX bloqueou igualmente ao validar o commit âncora: seu caminho de entrada
não é um repositório Git válido. Não se contornou essa verificação.

Manifestos antes/depois conferiram 5.775 arquivos originais de evidência:
igualdade integral, SHA-256 do manifesto
`bf08296aa72dfdba6929133c2c11fc7603f9c973a0f078c613a266cd16cc9dbb`.
Relatórios, resumos, decisões, SQLite e recibos históricos não foram regravados.
Esse replay não constitui nova coleta nem novo aceite científico.

## Etapa 8: matriz final e fechamento

A última mudança funcional de produção foi validada pela suíte completa da
etapa 5, sem falhas. A matriz final após reorganização e documentação descobriu
251 casos distintos: 56 unitários, 123 de integração e 72 de regressão.
Treze integrações nativas ficaram explicitamente ignoradas na suíte padrão.

O lote final encontrou uma falha em 23 testes AWS: o teste de alteração da
aprovação recebeu `WinError 5` na substituição de `control/status.tmp` por
`control/status.json`, antes da mensagem esperada. O módulo completo passou
na reexecução, sem alteração de código: 23 testes, nenhum erro ou falha.
Não se confirmou a causa externa específica. O corpo do coordenador permanece
equivalente à referência na comparação AST. O log original não foi substituído
nem ocultado; o resultado local consolidado é **passou após reexecução do módulo**.
Todos os demais módulos passaram no lote final, incluindo os 23 testes de
relatórios e os três de instalação/recursos.

| Verificação | Comando ou registro local | Resultado |
|---|---|---|
| Matriz completa por módulos isolados | `python qualification-artifacts/refactoring-2026-10-24/verify.py final-suite` | 251 casos, 13 ignorados; falha Windows original preservada. |
| Reexecução AWS | `python -m unittest discover -s tools/mutation-analysis/tests/integration -p test_aws_vm.py -t tools/mutation-analysis/tests -v` | 23 passaram; `final-aws-rerun.log`. |
| Exemplos README | Mesmo comando de descoberta em `tests/regression`, com `-p test_report.py -k readme` | Dois passaram; também passaram no lote final. |
| Dependências | `check-architecture.py` na raiz ignorada da refatoração | 85 módulos sem ciclos, incluindo imports locais. |
| Corpos de funções | `compare-functions.py` na mesma raiz | 187 funções; três mudanças explícitas de recursos, nenhuma diferença inesperada. |
| Probe antigo/novo | `tests/reference_probe.py`, processos e `PYTHONPATH` separados | Bytes idênticos à referência v3; nenhum campo omitido. |
| Instalação Windows | `tests/integration/test_installation.py` | Instalação normal offline, imports e entry points fora do checkout passaram. |
| Observador executável | Hash do arquivo e do blob Git | Bytes e SHA-256 históricos preservados. |
| Histórico e links | `final-audit.py` na raiz ignorada | README anterior integral e nenhum destino local ausente. |
| Evidência científica | Manifestos antes/depois e replay em raiz nova | 5.775 arquivos intactos; Commons CSV equivalente; HTTPX bloqueado igualmente. |
| OCI real e instalação Linux | Registro nativo separado | Pendente; criação de contêiner não concluiu. |

Os comandos Python locais usaram `PYTHONPATH=tools/mutation-analysis` absoluto,
TEMP/TMP próprios e `GIT_CEILING_DIRECTORIES` conforme descrito na etapa 0.
Saídas e scripts auxiliares ficam em
`qualification-artifacts/refactoring-2026-10-24/`; não integram os commits.
`final-validation.json` consolida as verificações sem apagar a falha bruta.

A nova prova OCI também falhou em `docker create` após 30 segundos, antes de
executar o candidato. A tentativa e o timeout de limpeza permanecem nos recibos;
a inspeção posterior confirmou ausência do contêiner temporário. Nenhum limite,
isolamento ou regra científica foi relaxado. Detalhes e comandos futuros estão
em [validações nativas](refactoring-native-validation-pt-br.md).

O intervalo de commits foi auditado por allowlist: somente código/testes da
ferramenta, documentação delimitada e a regra de bytes do observador em
`.gitattributes`. `git diff --check` passou. Nenhuma execução científica,
credencial, cache, harness ou `source.tar` foi incluído. Os changes preexistentes
classificados na etapa 0 continuam preservados fora destes commits: documentação
operacional, registro de limpeza, troca do exemplo AWS, `.gitignore` e harnesses.
Não houve limpeza global, movimentação de evidências ou push.

Migração estrutural e validação local encerradas. A liberação nativa segue
pendente; o replay HTTPX exige insumos Git válidos sem regravar os originais.
Nenhuma destas verificações concede novo aceite científico.

## Complemento: opção A e fechamento nativo

Em 24/10/2026, o usuário autorizou a validação local obrigatória e, depois de
constatada a ausência dos bundles M08/M09, a geração de novas referências
nativas reproduzíveis. Também autorizou explicitamente o controlador Linux
com acesso ao socket Docker, após o bloqueio da revisão automática para essa
montagem. Código e dados foram congelados por tentativa em raízes novas.

Corrigiram-se duas chamadas antigas ao construtor Java e o modo executável da
fixture OCI. A investigação identificou `noexec` no `/tmp` da VM Docker; uma
sondagem confirmou execução no volume Linux próprio, sem alterar as verificações
ou os limites nativos. As consultas informativas que expiraram foram mantidas
nos logs; a prontidão passou a inspecionar as próprias imagens Linux em cache,
preservando a validação canônica de imagens/contêineres em cada execução.

O novo `validate-native.py` exige todos os casos, sem skips. A preparação isolada
não concede aprovação. A matriz agora inclui instalação Linux offline fora do
checkout, totalizando 14 casos nativos. O gate integral da tentativa Linux 7
passou: 14 executados, zero skips, zero falhas e zero erros, em 959,186 segundos.

A suíte padrão final passou sem falhas: 258 descobertos, com os 14 nativos
roteados para o gate. Assim, foram validados 244 casos não nativos e 14 nativos,
258 distintos no total. Os seis testes do gate passaram. A auditoria AST
confirmou todos os 13 casos nativos anteriores e suas asserções preservados.
As fontes de produção permaneceram inalteradas neste complemento.

O checkout HTTPX foi restaurado no commit congelado a partir dos objetos Git
remanescentes. O TAR foi reproduzido byte a byte com o EOL original; o checkout
LF está limpo. Nenhum arquivo existente foi substituído. Os replays HTTPX e
Commons CSV validaram relatórios e auditorias nas duas versões, com igualdade
de bytes na comparação. Os 5.775 arquivos científicos conservam seus hashes.

Fontes, recibos, logs, manifestos e falhas anteriores estão em
`qualification-artifacts/native-validation-2026-10-24/`, fora dos commits.
`linux-attempt-7/validation.json` comprova o gate e `closure.json` consolida a
auditoria. Comandos, limites e distinção entre referências novas e bundles
históricos constam no [guia de validação nativa](native-validation-pt-br.md).

Validação técnica local/nativa encerrada. As novas referências não recuperam
os bundles históricos ausentes nem concedem novo aceite científico aos projetos.
