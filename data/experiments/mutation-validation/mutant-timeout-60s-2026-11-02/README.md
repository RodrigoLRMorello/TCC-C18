# Orçamento total de 60 segundos por mutante

Novas tentativas usam 60 segundos para testar cada mutante, em todos os projetos
e janelas. As quatro configurações Python existentes e os exemplos foram
atualizados. No Java, Maven e Gradle usam o mesmo agente vinculado ao bytecode do
PIT 1.24.0. Seus testes compartilham um prazo monotônico, iniciado no primeiro
teste e renovado somente para o próximo mutante. O timeout continua sendo um
resultado nativo `TIMED_OUT`, tratado como inconclusivo.

## Validação concluída

- Suíte geral em Linux: 315 testes, 298 aprovados, 17 opcionais omitidos e zero
  falhas/erros. Os 45 módulos rodaram em processos isolados; instalação offline,
  distribuição, empacotamento e restauração sintética estão incluídos.
- Duas qualificações nativas: Maven e Gradle aprovados, com baseline completa,
  enumeração e amostra de 40 mutantes usando os operadores disponíveis.
- Prova de tempo real: dois testes de 35 segundos; o primeiro termina e o segundo
  é interrompido pelo prazo restante. A JVM encerra com código nativo 14. Os
  63,78 segundos observados incluem a inicialização do contêiner, da JVM e da
  fixture, além do orçamento de teste de 60 segundos.
- Prova do relógio: após consumir 40 segundos restam 20; ao esgotar 60 ocorre
  timeout; um novo mutante recebe novamente 60 segundos.
- Carga duplicada do agente aprovada. Isso cobre lançadores que repetem opções
  de agentes Java. Ativação estruturada também cobre minions cujo stderr não é
  encaminhado ao relatório.
- Controlador local e cópia Linux com SHA-256 idênticos; JAR reproduzido com bytes
  idênticos a partir das classes compiladas. `git diff --check` passou.

Não se trata de coleta oficial dos 44 repositórios, nem de uma repetição do gate
completo das 16 fixtures nativas. Duas dessas fixtures foram executadas à parte;
as demais permanecem omitidas nesta suíte geral. Nenhuma EC2 foi iniciada.
Baseline e etapas nativas mantêm seus próprios limites. A política não limita
memória: um mutante pode esgotá-la antes do prazo. Suítes saudáveis mais lentas
podem produzir timeouts inconclusivos com o orçamento escolhido.

## Evidência e reprodução

[validation.json](validation.json) contém versões, hashes, contagens e recibos
compactos. [timeout-qualification.tar.gz](timeout-qualification.tar.gz), sob regra
Git LFS, preserva a fonte final testada, os logs gerais, recibos nativos, código
de prova, fontes/binário oficiais do PIT e diagnósticos das tentativas anteriores.

Materializar LFS e extrair o arquivo em diretório temporário. A fonte final está
em `controller-source-v3.tar.gz`; `linux-checks.tar.gz` contém `general-v3/` e
`native-v3/`, incluindo eventos de ativação, XMLs e decisões. Sobrepor a fonte em
um clone separado do commit base `bbf244e97d86b25165828010b559ac94fd661c1c` preserva
os metadados Git necessários à suíte de configuração. Não alterar pacotes ou
snapshots já congelados.

O agente tem classes Java 8 e foi compilado com Temurin 21.0.10, usando a imagem
local `tcc-mutation-native-maven:20261024`. Para reconstruir, com JDK >=9 e Python
>=3.11 disponíveis, executar na raiz do componente:

```sh
javac --release 8 -cp PITEST-1.24.0.jar -d CLASSES mutation_analysis/adapters/pit/timeout/TotalMutantTimeoutAgent.java mutation_analysis/adapters/pit/timeout/TimeOutDecoratedTestSource.java
python -B build-pit-timeout.py --classes CLASSES --destination mutation_analysis/adapters/pit/timeout/mutant-timeout.jar
PYTHONPATH=.:tests python -B -m unittest discover -s tests -v
```

`run-general-tests.py` preserva a execução dos módulos em processos isolados.
As fixtures Maven/Gradle usam `tests.integration.test_native_pit.RealPitTests`,
com `MUTATION_PIT_NATIVE_EVIDENCE` em uma saída nova. Executar o controlador e os
contêineres das fixtures com UID 65532 e caminhos Linux visíveis ao Docker daemon.
`TimeoutProbe.java` exercita os modos `clock`, `load` e `native`; os dois últimos
carregam o JAR com `-javaagent:CAMINHO/mutant-timeout.jar=60`. O modo `native`
deve encerrar com código 14 após começar o segundo teste, sem terminá-lo.

## Diagnósticos preservados

A primeira tentativa nativa usou UID 1000 no controlador e UID 65532 nas fixtures;
foi bloqueada por permissões. A tentativa seguinte mostrou que o agente precisava
de inicialização idempotente e evidência independente do stderr dos minions.
Ambas foram preservadas antes da tentativa final aprovada.

A primeira suíte geral não tinha histórico Git na cópia de teste e falhou no
`setUpClass` da suíte de configuração. A execução final recuperou os metadados do
bundle já existente, sem criar commits, e passou integralmente.
