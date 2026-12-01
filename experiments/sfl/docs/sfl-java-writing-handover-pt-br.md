# Handover para a escrita: frente de SFL, lado Java

Documento de passagem para apoiar a escrita da monografia. Resume o que foi feito na frente de SFL em Java até 2026-11-15: decisões, implementação, validações, resultados dos oito primeiros projetos (commons-csv, commons-codec, Jsoup, commons-compress, jackson-core, jackson-dataformat-xml, jackson-databind e gson) e pendências. É autocontido: quem for ajudar na escrita não tem acesso aos arquivos do laboratório. O lado Python tem um documento irmão, com a mesma estrutura (`sfl-python-writing-handover-pt-br.md`).

---

## 0. Instruções para o assistente de escrita

- **Quem escreve:** Rodrigo Leal Reis Morello, responsável pela frente de SFL. O texto é dele: ajude a estruturar, revisar e redigir, sem inventar resultados.
- **Língua e registro:** português do Brasil, registro de monografia de graduação (Projeto de Formatura, Engenharia de Computação, Escola Politécnica da USP, PCS). Frases diretas e termos técnicos definidos na primeira vez em que aparecem.
- **Números:** use só os deste documento. Os resultados são de **oito projetos (commons-csv, commons-codec, Jsoup, commons-compress, jackson-core, jackson-dataformat-xml, jackson-databind e gson), com 103 bugs analisados**, que formam o escopo final (o Time saiu por prazo, seção 3.2): servem para descrever o comportamento observado, não para concluir. Não generalize para "Java" nem para "o trabalho" o que vale só para esses projetos. O JacksonDatabind pesa muito no conjunto (29 dos 103 bugs e 64% das linhas dos rankings), e os projetos se comportam de modo bem diferente, então sempre confira o resultado por projeto na seção 6.4.
- **Não afirme** que a hipótese foi confirmada ou refutada.
- **Termos:**
  - "commit com bug" para buggy commit;
  - "gabarito" para as linhas reais do defeito (ground truth);
  - "ranking" para a lista ordenada por suspeição;
  - "janela" para a janela temporal;
  - "execução completa" para o ranking sem filtro;
  - "linha" é a unidade do ranking no Java (no Python, a unidade é o "comando").
- **Comum com o Python:** a pergunta, as hipóteses, o fluxo combinado com o orientador e as regras dos blocos A, B e C são os mesmos nos dois lados (seções 1 a 3). O que muda está nas seções 3.4 em diante.

---

## 1. Contexto do trabalho

- **Título:** Avaliação temporal de repositórios de software para tarefas automatizadas de teste e depuração.
- **Grupo C18:** Nicholas Sasaki Ogata, Rodrigo Leal Reis Morello, Vitor Thompson Borges. Orientador: Prof. Dr. Higor Amario de Souza (PCS, Poli-USP), 2026.
- **Hipótese geral:** restringir a análise ao código modificado em janelas temporais recentes (3, 6, 9 e 12 meses) reduz o volume analisado sem perda relevante de qualidade.
- **Três frentes**, uma por integrante: localização de defeitos baseada em espectro (SFL), cobertura de testes e teste de mutação, cada uma em Java e em Python. Este documento cobre **SFL em Java**.

### 1.1 A pergunta e as hipóteses

> Se o ranking de SFL for restrito às partes do código modificadas recentemente, o defeito aparece mais acima na lista?

| | Pergunta | Medida |
|---|---|---|
| **H1** | O código com defeito costuma ser recente? | Fração dos bugs cujos arquivos do gabarito foram modificados nos 3 meses anteriores ao commit com bug |
| **H2** | Nos bugs em que o defeito é recente, a janela melhora a posição do defeito no ranking? | Posição do defeito e tamanho do ranking, execução completa × cada janela |

### 1.2 O fluxo, combinado com o orientador (outubro de 2026)

1. Rodar o SFL **uma vez, com a suíte inteira**, na versão com bug. O commit com bug é o ponto mais recente da história.
2. Aplicar o filtro de cada janela ao ranking: ficam as partes modificadas na janela, saem as demais.
3. Ver a nova posição do defeito.

As notas de suspeição **não mudam** entre janelas; a janela só remove linhas que competem com o defeito. Logo, o defeito só pode subir ou ficar igual, e o ganho medido é de **esforço de inspeção**, não de tempo de execução.

**Regra de elegibilidade do orientador:** o bug só entra na comparação se o trecho com defeito estiver em **todas** as janelas; como elas são aninhadas (3 ⊂ 6 ⊂ 9 ⊂ 12), basta estar na de 3 meses.

---

## 2. Conceitos usados (para conferir com os Aspectos Conceituais)

Os conceitos de SFL (espectro, contagens ef/ep/nf/np, fórmulas Ochiai, Tarantula e Jaccard, empates, EXAM, Top-n) estão na seção 2 do handover do Python e valem aqui sem mudança. Fórmulas, com F e P = totais de testes que falham e que passam:

```
Ochiai    = ef / sqrt(F × (ef + ep))
Tarantula = (ef / F) / ((ef / F) + (ep / P))
Jaccard   = ef / (F + ep)
```

Específicos do Java:

- **Defects4J:** benchmark de defeitos reais em Java, na versão 3.0.1 (17 projetos, 854 bugs ativos). Para cada bug, guarda o commit com bug e o corrigido, os testes que revelam o defeito, o patch da correção e um processo de construção próprio.
- **Versão com bug "isolada":** o Defects4J não usa o commit com bug original. Ele parte do commit **corrigido** e desfaz **só a correção**, de modo que as duas versões diferem apenas nas linhas do conserto. Essa versão não existe no histórico do projeto.
- **JaCoCo:** biblioteca de cobertura de código para Java. Um "agente" acompanha a execução e marca as linhas executadas.
- **Jaguar2:** ferramenta de SFL para Java (grupo SAEG, USP), que usa o JaCoCo para registrar, para cada caso de teste, as linhas executadas, e calcula as contagens.
- **Maven:** ferramenta de construção de projetos Java. O plugin **surefire** é o que executa os testes; o Jaguar2 se acopla a ele como "listener" (é avisado do início e do fim de cada teste).

---

## 3. Metodologia (decisões e justificativas)

### 3.1 Regras comuns (blocos A, B e C)

As regras foram fechadas em 2026-10-25, primeiro para o Java. São as mesmas do Python (tabelas completas na seção 3 do handover do Python). A regra A5 foi acrescentada em 2026-11-09, ao processar o Jsoup. Resumo:

| # | Regra | Decisão |
|---|---|---|
| A1 | Âncora | Data do commit com bug (committer date), em UTC |
| A2 | Janelas | 3, 6, 9 e 12 meses de calendário para trás, mais a completa; limites incluídos |
| A3 | Histórico | Linha principal (`--first-parent`), seguindo renomeações |
| A4 | Modificação real | Qualquer mudança de conteúdo, inclusive comentários; não contam permissão, só espaços e arquivo apenas movido |
| A5 | Histórico reescrito | Bug cujo commit com bug cai num dia em que a história do projeto foi reescrita é **excluído**, com motivo registrado: nesses commits, a data do commit não indica quando o código entrou no projeto. Caso conhecido: Jsoup, 2011-07-02 (433 commits, com datas de autor de 2009-12 a 2011-07, têm a mesma data de commit). Nos 13 repositórios analisados até agora (8 Java e 5 Python), só o Jsoup apresenta isso |
| — | Granularidade | **Por arquivo** (decisão do grupo): fica na janela toda linha cujo arquivo teve modificação real na janela |
| B1 | Gabarito | Por linha: linhas de produção removidas ou alteradas pela correção, na numeração da versão com bug |
| B2 | Só linhas adicionadas | Excluído (o defeito é uma ausência; não há linha para ranquear) |
| B3 | Data do bug | Histórico até o commit com bug original (a correção, posterior, não conta) |
| B4 | Vários arquivos | Elegível só se **todos** os arquivos do gabarito estiverem na janela de 3 meses |
| B5 | Elegibilidade | Arquivos do gabarito com modificação real na janela de 3 meses |
| C1 | Posição do bug | A da linha do gabarito mais bem colocada |
| C2 | Gabarito sem nota | "Não ranqueado": sai da H2 |
| C3 | Arquivo de cada linha | Ver 3.4 |
| C4 | Fórmulas | As três, recalculadas pelas contagens, arredondadas em 12 casas |
| C5 | Empates | Três posições: otimista, média e pessimista (a principal será escolhida com o orientador) |
| C6 | EXAM | Posição ÷ tamanho do ranking completo (linhas com nota > 0), o mesmo em todas as janelas |
| C7 | Top-n | 5, 10, 20 e 30 |

### 3.2 Escolha da ferramenta: Jaguar2 via Maven

| Opção avaliada | Situação | Decisão |
|---|---|---|
| Jaguar original (interface de linha de comando, 2018) | Sem atualizações desde 2021 | Não usado |
| Jaguar2, commit de desenvolvimento `c5465a4` (out/2025), executor por linha de comando | Funciona com o processo de construção do Defects4J, mas **não tem versão publicada** | Usado na primeira validação (Csv-1); fica como reserva |
| **Jaguar2 0.0.2** (versão publicada, Maven Central), listener do surefire | Só funciona em projetos Maven | **Escolhido** (grupo e orientador, outubro de 2026) |

Consequência da escolha: só entram bugs cujo checkout tem `pom.xml`. No Defects4J v3.0.1, **583 dos 854 bugs (68%)** atendem a isso; 9 projetos são Maven em todos os bugs (Compress, Csv, Codec, Gson, JacksonCore, JacksonDatabind, JacksonXml, Jsoup, Time), 5 em parte (Math, Lang, Cli, Collections, JxPath: os bugs mais antigos usam Maven 1 e Ant) e 3 não usam Maven (Closure, Mockito e Chart).

**Escopo adotado (novembro de 2026):** os 9 projetos Maven em todos os bugs, **360 bugs** ao todo. Assim, nenhum bug sai do estudo por causa da ferramenta de construção dentro de um projeto escolhido.

**Redução de escopo (2026-11-15):** o **Time** ficou fora do estudo, na H1 e na H2, **por prazo**. O escopo analisado é de 8 projetos, com 334 dos 360 bugs (93%). A decisão foi tomada antes de qualquer resultado do Time: o projeto não teve clone, inventário nem triagem. Por isso o motivo não depende do comportamento dele, e a exclusão não enviesa as hipóteses. É diferente do JacksonXml, mantido mesmo com um só elegível, porque tirá-lo depois de ver o funil seria um critério tirado do resultado (seção 6.10).

| Projeto | Bugs | Situação |
|---|---|---|
| Csv | 16 | Concluído |
| Codec | 18 | Concluído |
| Jsoup | 93 | Concluído |
| Compress | 47 | Concluído |
| JacksonDatabind | 110 | Concluído |
| JacksonCore | 26 | Concluído |
| JacksonXml | 6 | Concluído |
| Time | 26 | **Fora do estudo** (decisão de 2026-11-15, por prazo, antes de qualquer resultado) |
| Gson | 18 | Concluído (o código fica no módulo `gson/`) |

**Por que o Defects4J usa Ant e nós usamos Maven:** o Defects4J padroniza todos os projetos num processo de construção Ant próprio, gerado uma vez por commit, executado sem internet e com as bibliotecas guardadas no próprio benchmark. É isso que garante que qualquer bug rode igual em qualquer máquina. A via Maven abandona essa padronização e usa o processo de construção original do projeto (o `pom.xml` da época do bug). Por isso, cada bug passa por uma verificação: o Maven precisa executar exatamente os mesmos testes e falhar nos mesmos que o Defects4J.

### 3.3 Por que a versão isolada do Defects4J pede cuidados

- **Patch "invertido":** o patch do Defects4J transforma a versão corrigida na versão com bug. As linhas com defeito são as marcadas com `+` (num patch comum, seriam as `-`). O BugsInPy usa a direção inversa.
- **Datas:** como a versão com bug não é um commit do histórico, a âncora e o histórico dos arquivos vêm do **commit com bug original** registrado no Defects4J.
- **Testes quebrados:** o próprio Defects4J remove do código os testes que falham também na versão corrigida ou que são instáveis. Ao contrário do Python, não foi preciso uma regra própria de exclusão. Quando a classe inteira não roda no executor dele, o Defects4J só deixa de executá-la: no JacksonCore, três classes JUnit 4 parametrizadas (`@RunWith(Parameterized)`) ficam de fora assim, e a via Maven as exclui também.
- **Ajustes do Defects4J que o pom não tem:** a via Maven repete cada um, para que os mesmos testes rodem nos dois lados (seção 4.2). Csv e Jsoup não precisaram de ajuste desse tipo.

  | Projeto | O que o Defects4J faz e o pom não faz |
  |---|---|
  | Codec | Exclui a classe de teste `PhoneticEngineTest` e coloca o `commons-lang3` 3.8.1 no classpath (as versões antigas dão erro no Java 11) |
  | Compress | Deixa de fora testes com `Abstract` no nome e `SevenZNativeHeapTest`; seus padrões de nome não pegam `*Tests.java`, que o surefire roda; compila os fontes como ISO-8859-1 |
  | JacksonCore | Não roda as três classes parametrizadas citadas acima; grava no checkout o `PackageVersion.java`, que o Maven gera de novo a partir de um modelo (`PackageVersion.java.in`) |
  | Gson | Monta e testa só o módulo `gson/`; do Gson-2 em diante, a raiz tem um pom agregador |
  | JacksonXml e JacksonDatabind | Gravam o `PackageVersion.java`, como no JacksonCore. No databind, o Defects4J também guarda os jars `-SNAPSHOT` com que montou os bugs mais recentes, versões de desenvolvimento que os repositórios públicos já não têm |

### 3.4 Regras próprias do Java

| Tema | Decisão e justificativa |
|---|---|
| Unidade do ranking | **Linha**, por classe, como o JaCoCo e o Jaguar2 medem |
| Contagens | Lidas do `jaguar2.csv` (uma entrada por classe e linha). O Jaguar2 só imprime o Ochiai, com 6 casas; as três fórmulas são recalculadas a partir das contagens |
| Linha compartilhada por duas classes | Vira **duas entradas** no ranking, como o Jaguar2 ranqueia. Ex.: Csv-16, `CSVParser.java:523` (`return new Iterator<CSVRecord>() {`) pertence à classe `CSVParser` e à classe anônima criada nela. O gabarito acerta qualquer uma das entradas |
| Arquivo de cada linha | Pasta das fontes informada pelo Defects4J + pacote + classe externa `.java` (classes internas e anônimas pertencem ao arquivo da classe externa), conferido contra os arquivos listados pelo Jaguar2 |
| Versão do Java | Java 11 (exigência do Defects4J). Poms antigos que pedem Java 1.4 ou 1.5 são compilados como 1.6, o mínimo do Java 11; os demais níveis (1.6, 1.7) são mantidos |
| JUnit | O do próprio projeto; o Jaguar2 não traz o seu. Nos poms com JUnit 3.8 (Codec-2, 8, 9 e 10; Compress-2, 4, 6 e 8; Gson-1, 2, 3, 7 e 10), usa-se o 4.12 **só na cópia com o Jaguar2**, porque o listener é do JUnit 4, que também executa testes do JUnit 3. Quando o pom do módulo não declara a versão, vale a do processo de construção do Defects4J (Gson-7 e 10, com o 3.8.2 no pom agregador). Os totais de testes e de falhas são conferidos contra a execução com o JUnit original |
| Módulo Maven | O Maven roda na pasta acima de `src/main/java`, a do módulo que o Defects4J monta (Gson: `gson/`). Na raiz, um pom agregador executaria também os testes de outros módulos. O inventário aceita o `pom.xml` na raiz ou um nível abaixo (o Gson-1 só tem `gson/pom.xml`) |
| Classes cujo nome começa com `$` | O arquivo de cada classe é o da classe externa: o menor prefixo do nome, cortado antes de um `$`, que é um arquivo-fonte. No Gson, `$Gson$Types` e `$Gson$Preconditions` são classes de primeiro nível |
| Codificação dos fontes | UTF-8, menos no Compress: poms antigos do Codec declaram ISO-8859-1, mas os fontes estão em UTF-8; no Compress, o Defects4J compila como ISO-8859-1, e há fontes de teste antigos que não são UTF-8 válido |
| Testes pulados | Testes que desistem por uma suposição (`Assume`) aparecem como executados no Defects4J e como pulados no Maven, que não os distingue de um `@Ignore`. Ficam fora da comparação com o Defects4J (Compress-47, um teste) |
| Testes com o mesmo nome | A conferência do Jaguar2 conta execuções, e não nomes, porque há casos repetidos (`LongPathTest::testArchive`, 25 vezes no Compress) |

### 3.5 Etapas do pipeline (iguais às do Python)

| Etapa | O que faz | Saída |
|---|---|---|
| 0 | Fixar as regras antes de qualquer resultado | Documento de regras |
| 1 | **Inventário:** metadados do Defects4J, datas pelo `git`, gabarito a partir do patch (linhas `+`), "só adição" (B2) e presença de `pom.xml` | Uma linha por bug |
| 2 | **Triagem:** histórico dos arquivos do gabarito e menor janela que contém a última modificação real | Elegível ou não, com idade em dias |
| 3 | **Piloto** em um bug (Csv-1) | Ranking e posição por janela |
| 4–5 | **Preparação por bug, automatizada:** checkout das duas versões, reprodução no Defects4J, Maven com o pom original (deve repetir o Defects4J), pom editado com o Jaguar2, Maven de novo, conferência dos totais | Ranking do Jaguar2 |
| 6 | **Ranking e janelas por bug:** contagens, três fórmulas, três regras de empate, última modificação real de cada arquivo, filtro de cada janela, posição e EXAM | Resultados por janela × fórmula + tabela de auditoria |
| 7 | **Consolidação:** tabela de bugs (H1) e de resultados (H2), no mesmo formato do Python | Dois CSV |
| 8 | Replicar para os demais projetos | Codec, Jsoup, Compress, JacksonCore, JacksonXml, JacksonDatabind e Gson concluídos; o Time saiu do escopo por prazo (seção 3.2) |

---

## 4. Implementação

### 4.1 Ambiente

- **Docker**, com duas imagens: `defects4j:3.0.1` (construída a partir do Dockerfile oficial do Defects4J, com a versão fixada na tag v3.0.1, porque o arquivo oficial baixa a versão em desenvolvimento) e `maven:3.9.16-eclipse-temurin-11` (Maven 3.9.16, Java 11).
- Volume Docker `sfl-d4j-work` para as versões de cada bug e as dependências do Maven.
- Clone de cada repositório no laboratório (commons-csv, commons-codec, jsoup, commons-compress, jackson-core, jackson-dataformat-xml, jackson-databind, gson), para o histórico. No Csv, foi conferido que o clone dá as mesmas datas que o repositório guardado pelo Defects4J (10 arquivos de gabarito, todos idênticos). A cada coleta, o script confere que os commits com bug existem no clone.
- Fuso horário `America/Los_Angeles` nos testes (exigência do Defects4J).
- Locale `C.UTF-8` no contêiner do Defects4J (sem ele, o Java 11 lê os fontes como ASCII e os testes com acentos do Codec não compilam).

### 4.2 O pom editado (o que o Jaguar2 exige)

Em cada bug, numa **cópia** da versão com bug:
1. quatro dependências do Jaguar2 0.0.2 (o listener, o leitor de cobertura do JaCoCo e os exportadores CSV e XML);
2. o plugin do JaCoCo 0.8.7 (a versão usada pelo Jaguar2 0.0.2), com a meta `prepare-agent`, que liga o agente nos testes;
3. no surefire: o listener do Jaguar2 e a pasta das classes de produção (só elas entram no ranking).

A edição entende a estrutura do pom: quando o surefire já está configurado (do Csv-4 em diante), o listener é acrescentado à configuração existente. Opções fixas do Maven em todos os bugs: surefire 2.22.2 (suporta o listener), perfil JaCoCo do projeto-pai desligado (do Csv-12 em diante, o pai ativa uma versão própria e antiga do JaCoCo, e dois agentes ao mesmo tempo corromperiam a cobertura), duas verificações de publicação desligadas (licenças e compatibilidade de API), que não afetam os testes, e codificação UTF-8.

**Ajustes acrescentados com Codec, Jsoup, Compress, JacksonCore, JacksonDatabind e Gson.** São de dois tipos, conforme o momento em que entram:

| Quando | Ajuste | Onde foi preciso |
|---|---|---|
| Antes da execução de referência (o pom original, sem Jaguar2) | Nível do Java escrito direto na configuração do compilador, 1.5 ou menos, passa a 1.6 (a opção de linha de comando não o alcança) | Jsoup: 15 dos 26 elegíveis |
| Antes da execução de referência | Exclusão de `PhoneticEngineTest` e `commons-lang3` 3.8.1, para repetir o que o Defects4J faz (seção 3.3) | Codec: exclusão em todos; biblioteca nos bugs 15, 16 e 18 |
| Antes da execução de referência | Exclusão de `*Abstract*Test`, `*Tests` e `SevenZNativeHeapTest`; codificação ISO-8859-1 (seção 3.3) | Compress: todos |
| Antes da execução de referência | Exclusão das três classes parametrizadas que o Defects4J não roda (seção 3.3) | JacksonCore: as classes só existem nos bugs 22 e 24 |
| Antes da execução de referência | O `PackageVersion.java` gravado pelo Defects4J é posto de lado (renomeado), porque o Maven o gera de novo e acusaria classe duplicada | JacksonCore, JacksonXml e JacksonDatabind: todos |
| Antes da execução de referência | Projeto-pai `jackson-base` de desenvolvimento (`-SNAPSHOT`), que não existe mais em repositório nenhum, trocado pela última versão publicada antes do commit com bug | JacksonCore-24 (2.10.0-SNAPSHOT → 2.9.8); JacksonDatabind-96 (2.9.6-SNAPSHOT → 2.9.5) e 108 (2.10.0-SNAPSHOT → 2.9.8) |
| Antes da execução de referência | Quando o pai é trocado, as dependências do pom recebem as versões que o processo de construção do Defects4J usou, porque eram definidas pelo pai. Jars `-SNAPSHOT` vêm da pasta `lib` do próprio benchmark, instalados no repositório local do Maven | JacksonDatabind-96 (`jackson-core` 2.9.6, e não o 2.9.5 do pai substituto) e 108 (`jackson-core` e `jackson-annotations` 2.10.0-SNAPSHOT) |
| Antes da execução de referência | Plugin Cobertura retirado do pom: ele está ligado à fase `clean` e depende do `tools.jar`, que o Java 11 não tem. É uma ferramenta de cobertura, sem efeito nos testes, e o Defects4J não a usa | Gson-1 |
| Só na cópia com o Jaguar2 | JUnit 3.8 passa a 4.12 | Codec-2, 8, 9 e 10; Compress-2, 4, 6 e 8; Gson-1, 2, 3, 7 e 10 |
| Só na cópia com o Jaguar2 | `cglib` e `groovy` trocados por `cglib-nodep` e `groovy-all`, nas mesmas versões, com o ASM reempacotado dentro do jar. As versões comuns põem o ASM 3 no classpath dos testes, e o JaCoCo do Jaguar2 precisa do ASM 9 para analisar a cobertura no fim da suíte | JacksonDatabind-8, 9 e 12 |
| Só na cópia com o Jaguar2 | surefire 2.22.2 escrito no pom (poms antigos fixam o 2.4.3 de um jeito que a linha de comando não alcança, e o pom do Jsoup não fixa versão) | Todos os bugs |

No Jsoup, por isso, a execução de referência usa o surefire padrão do Maven (3.5.4) e a execução com o Jaguar2 usa o 2.22.2; os totais de testes coincidem em todos os bugs.

### 4.3 Componentes

| Script | Função | Etapa |
|---|---|---|
| `collect-inventory-java.py` | Um comando por projeto: coleta as entradas no Docker e roda inventário, histórico e triagem; aceita o `pom.xml` num módulo | 1–2 |
| `build-bug-inventory.py` | Inventário a partir do `defects4j query`, das datas do `git` e dos patches; aplica B2 e A5 | 1 |
| `collect-file-history.py` | Histórico dos arquivos do gabarito pela linha principal, no host, porque o `git` da imagem do Defects4J é antigo e não mede commits de merge (o mesmo script usado no Python) | 2 |
| `triage-eligibility.py` | Triagem (o mesmo script usado no Python) | 2 |
| `prepare-bug-java.py` | Preparação de um bug, no Docker (sete passos, com verificações), no módulo Maven do bug | 4–5 |
| `run-bug-java.py` | Lê o ranking do Jaguar2 e entrega à ferramenta do Python as contagens; grava os mesmos arquivos do Python | 6 |
| `sfltool` (do Python) | Fórmulas, empates, métricas e janelas: **o mesmo código** nos dois lados | 6 |
| `consolidate-results-java.py` | Consolidação, reaproveitando a do Python; os bugs excluídos na execução ficam numa lista com o motivo | 7 |

Verificações automáticas: reprodução no Defects4J (falha exatamente nos testes do benchmark; corrigida passa), Maven igual ao Defects4J (mesmos testes executados e mesmas falhas), totais do Jaguar2 iguais aos do Maven, contagens possíveis (ef ≤ F, ef + nf = F, ep + np = P), arquivos do ranking existentes, histórico do clone igual ao da triagem, janelas aninhadas.

### 4.4 Problemas encontrados (material para a discussão)

| Problema | Efeito | Tratamento |
|---|---|---|
| **O `jaguar2.xml` soma as contagens de classes que compartilham uma linha** | No Csv-16, ef = 2 com um único teste falhando (impossível) | Contagens lidas do `jaguar2.csv`, que é correto (seção 3.4) |
| **O JaCoCo não marca linhas que lançam exceção** | No Csv-4, a linha do defeito lança a exceção (`NullPointerException`); como as marcações do JaCoCo ficam depois das instruções, a linha aparece como não executada pelo teste que falha. A linha onde o erro estoura é justamente a que fica invisível | Bug registrado como "não ranqueado" (C2). Limitação da ferramenta de cobertura |
| **Código executado uma única vez por execução** (inicializadores estáticos) | No Csv-12, a linha do gabarito (`public static final CSVFormat EXCEL = …`) roda uma só vez, quando a classe é carregada, e não foi atribuída ao teste que falha (ef = 0) | "Não ranqueado" (C2) |
| **Linhas só com `}`** | Não têm código executável; nunca entram no ranking (Csv-8 linhas 670–671, Csv-16 linha 571) | Sem efeito quando outra linha do gabarito é ranqueada (C1) |
| **Linhas sem código executável além de `}`** | No Jsoup-74, a única linha do gabarito é `else {`, sem marcação do JaCoCo | "Não ranqueado" (C2) |
| **Tabelas e campos estáticos também no Codec e no Jsoup** | Codec-16 (linha de uma tabela `static final byte[]`) e Jsoup-25 (`private static final String[] preserveWhitespaceTags`) | "Não ranqueado" (C2) |
| **Exceção também no Jsoup** | Jsoup-89: `Attribute.java:88` lança `NullPointerException` | "Não ranqueado" (C2) |
| **História reescrita no Jsoup** | 433 commits com a mesma data de commit (2011-07-02). 12 bugs apareciam como elegíveis com idade 0,0, e nenhuma janela removia nada neles: a H1 ficaria inflada (38 elegíveis de 61, em vez de 26 de 49) e a H2, diluída | Regra A5: os 12 bugs saem, com motivo registrado |
| **Poms de épocas diferentes** | Java 1.4 e 1.5, JUnit 3.8, surefire 2.4.3 ou já configurado, perfil JaCoCo do pai | Tratados pela edição estrutural e pelas opções fixas (4.2) |
| **Locale e codificação** | O `defects4j test` não compila o Codec-2 sem locale (`unmappable character for encoding US-ASCII`); o Maven não compila os testes com os poms que declaram ISO-8859-1 | `LC_ALL=C.UTF-8` e UTF-8 forçado no Maven |
| **`commons-lang3` antigo no Java 11** | `NullPointerException` em `isJavaVersionAtLeast`: `DigestUtilsTest.testSha224` falha só no Maven (Codec-15 e 16) | Versão 3.8.1, como o Defects4J |
| **Exclusão de testes feita só pelo Defects4J** | 8 testes a mais no Maven (Codec-18), de `PhoneticEngineTest` | Mesma exclusão no pom |
| **Erro do nosso script:** nomes de teste com espaço ou parênteses | O leitor da lista de testes do Defects4J recusava nomes de testes parametrizados; aparecia teste "a mais" no Maven (Codec-15) | Leitor corrigido |
| **Mensagem final do surefire muda entre versões** | Com o surefire 3.5.4, testes que falham eram tratados como erro de construção (Jsoup) | Detecção pelo resumo `Tests run:`, sem depender do texto |
| **Exceção também no Compress e no JacksonCore** | Compress-12 e 32: a linha do gabarito lança a exceção que o teste espera. JacksonCore-1: o gabarito são dois `if` cuja linha seguinte lança a exceção; o JaCoCo não marca o bloco inteiro, e o `if` está nele | "Não ranqueado" (C2) |
| **Gabarito com linhas acessórias** | JacksonCore-2: a correção quase só adiciona linhas (chamadas a uma verificação nova). As únicas linhas que ela remove são uma limpeza num caminho que o teste não percorre, e a regra B1 faz delas o gabarito | "Não ranqueado" (C2). Não é limitação do JaCoCo: é um efeito da regra B quando a correção é quase toda de omissão |
| **Teste dependente da ordem** | JacksonCore-25: o teste que revela o bug falha sozinho e no Defects4J, mas passa na suíte completa do Maven. O Jackson reaproveita buffers entre testes da mesma JVM, e a ordem dos testes muda o caminho do código. O surefire não permite reproduzir a ordem do Defects4J | Bug excluído, com motivo registrado (regra "Bug que o Maven não reproduz"; status `excluido (execucao)`). Equivale ao tornado-3 no Python |
| **Exclusões e codificação do Compress** | Teste "a mais" que falha só no Maven (Compress-21, `ArchiveReadTests`), 5 testes a mais (Compress-47), erro de compilação `unmappable character (0xB1)` (Compress-8) | Mesmas exclusões e codificação do Defects4J (seção 3.3) |
| **Erro do nosso script:** testes com o mesmo nome | A conferência contava nomes distintos, e o Jaguar2 parecia contar testes a mais (Compress-21) | A conferência passa a contar execuções. Os 52 bugs já preparados de Csv, Codec e Jsoup deram os mesmos totais |
| **Arquivo gerado e classes parametrizadas no JacksonCore** | `duplicate class: PackageVersion` no Maven; 208 testes a mais no JacksonCore-22 e 40 no JacksonCore-24 | Seções 3.3 e 4.2 |
| **Projeto-pai que não existe mais** | O Maven não monta o JacksonCore-24 (`jackson-base:2.10.0-SNAPSHOT`) | Pai 2.9.8 (seção 4.2) |
| **ASM antigo no classpath dos testes** | JacksonDatabind-8: os testes rodam, mas o `jaguar2.xml` sai vazio. No fim da suíte, a análise do JaCoCo falha com `IncompatibleClassChangeError`, porque o ASM 3 do `cglib` e do `groovy` aparece antes do ASM 9 | Versões das mesmas bibliotecas com o ASM reempacotado, só na cópia com o Jaguar2 (seção 4.2). Totais iguais aos da referência nos bugs 8, 9 e 12 |
| **Pai `-SNAPSHOT` que define versões de bibliotecas** | JacksonDatabind-108: o Maven não monta o build; JacksonDatabind-96: com o pai trocado, um teste a mais falha, porque o `jackson-core` muda de 2.9.6 para 2.9.5 | Versões das bibliotecas iguais às do Defects4J, com os jars `-SNAPSHOT` do próprio benchmark (seção 4.2). O JacksonCore-24 foi refeito com a regra nova e deu os mesmos totais |
| **Docker Desktop fechado** | No primeiro lote do JacksonDatabind, os 32 bugs falharam no passo 1 (`failed to connect to the docker API`) | Lote refeito com o Docker aberto. Nenhum bug chegou a rodar, então nada foi afetado |
| **Linha de declaração de classe no gabarito** | JacksonDatabind-26: a única linha do gabarito é `implements BeanProperty` (a correção acrescenta `java.io.Serializable`), sem código executável | "Não ranqueado" (C2) |
| **Gabarito acessório também no JacksonDatabind** | JacksonDatabind-81: o teste falha na serialização, cuja correção só adiciona linhas; o gabarito são `if` alterados na desserialização, que o teste não executa | "Não ranqueado" (C2) |
| **Pom em módulo (Gson)** | O Gson-1 sairia do inventário como "sem pom.xml"; nos outros bugs, o Maven rodaria o agregador da raiz | Inventário com o pom num módulo; Maven no módulo `gson/` |
| **Plugin de 2010 que o Java 11 não carrega** | O Maven não monta o Gson-1 (`Could not find artifact com.sun:tools:jar`): o Cobertura está ligado à fase `clean` | Plugin retirado antes da referência |
| **JUnit sem versão no pom do módulo** | Gson-7 e 10: os testes rodam, mas o Jaguar2 não gera o `jaguar2.xml`. O JUnit 3.8.2 vem do agregador, o script não o trocava, e o executor do JUnit 3 ignora o listener | Versão efetiva lida do processo de construção do Defects4J |
| **Erro do nosso script:** classes com `$` no início do nome | O ranking do Gson-2 e 3 falha (`.../internal/.java is not a source file`) | Classe externa pelo menor prefixo que é arquivo-fonte. O ranking de quatro bugs de outros projetos, refeito, saiu idêntico |
| **Gabarito de uma linha em branco** | Gson-1: o único `+` do patch do Defects4J é uma linha em branco, sobra do recorte da correção, que no resto só acrescenta código. O mesmo ocorre no JacksonDatabind-77, não elegível; nenhum outro patch tem `+` em branco | "Não ranqueado" (C2). Decisão do grupo (2026-11-15): manter a regra B1 como está. A alternativa seria tratar os dois como B2 |
| **Espectro depende levemente do executor dos testes** | No Csv-1, a versão publicada (Maven) e a de desenvolvimento (linha de comando) coincidem em 115 de 125 linhas; nas 10 restantes (o construtor de `CSVFormat`) diferem em um teste que passa. Foram descartadas como causa a ordem das classes de teste, a compilação (bytes idênticos) e a versão do Jaguar2 (diferença só no nome das sessões); restam o executor (surefire × JUnit direto), a versão do JaCoCo (0.8.7 × 0.8.11) e a compilação do Java 11 | Uma via só (Maven) em todos os bugs |

---

## 5. Validação

| # | Verificação | Resultado |
|---|---|---|
| 1 | Reprodução dos bugs no Defects4J | Os 130 bugs preparados (8 do Csv, 7 do Codec, 38 do Jsoup, 27 do Compress, 11 do JacksonCore, 1 do JacksonXml, 32 do JacksonDatabind e 6 do Gson; no Jsoup, os 26 elegíveis e os 12 que saíram depois pela regra A5): a versão com bug falha exatamente nos testes do benchmark; a corrigida passa |
| 2 | Maven igual ao Defects4J | 129 dos 130: mesmos testes executados e mesmas falhas (nos elegíveis, 54 a 2.148 testes). A exceção é o JacksonCore-25, excluído (seção 4.4) |
| 3 | Totais do Jaguar2 iguais aos do Maven | Os 129 |
| 4 | Fórmulas do grupo contra o Ochiai do próprio Jaguar2 (Csv-1) | Idêntico nas 125 linhas; mesma posição do bug (103 / 105 / 107) |
| 5 | Versão publicada (Maven) × versão de desenvolvimento (linha de comando), Csv-1 | 115 de 125 linhas idênticas; mesma posição do bug (seção 4.4) |
| 6 | Edição automática do pom × edição manual (Csv-1) | Equivalentes |
| 7 | Histórico do clone × repositório do Defects4J | Mesmas datas nos 10 arquivos de gabarito |
| 8 | Cálculo das janelas | O mesmo código do Python, validado lá contra uma implementação independente |
| 9 | Coleta do histórico no host × no contêiner (Csv) | A triagem sai idêntica |
| 10 | Gabarito do Jsoup | As 255 linhas dos 61 bugs com gabarito (antes da regra A5) foram conferidas aplicando cada patch à versão corrigida |

O Csv-1 foi preparado pelo caminho manual do piloto; os outros 129 bugs, pelo script, que grava os totais de cada verificação. Os problemas de construção da seção 4.4 foram pegos por essas verificações: nenhum virou resultado errado em silêncio.

---

## 6. Resultados

Oito projetos concluídos, que formam o escopo final (o Time saiu por prazo, seção 3.2). As seções 6.1 a 6.4 trazem o conjunto, na mesma organização do handover do Python; as seções 6.5 a 6.12, cada projeto. Salvo indicação, posição é a **posição média** (empates divididos) e a fórmula é o Ochiai.

### 6.1 Funil de bugs (H1)

| Projeto | Bugs | Só adição (B2) | História reescrita (A5) | Candidatos | Elegíveis | Elegíveis / candidatos | Não ranqueados (C2) | Excluídos na execução | Analisados |
|---|---|---|---|---|---|---|---|---|---|
| Csv | 16 | 7 | 0 | 9 | 8 | 89% | 2 | 0 | 6 |
| Codec | 18 | 2 | 0 | 16 | 7 | 44% | 1 | 0 | 6 |
| Jsoup | 93 | 32 | 12 | 49 | 26 | 53% | 3 | 0 | 23 |
| Compress | 47 | 12 | 0 | 35 | 27 | 77% | 2 | 0 | 25 |
| JacksonCore | 26 | 10 | 0 | 16 | 11 | 69% | 2 | 1 | 8 |
| JacksonXml | 6 | 1 | 0 | 5 | 1 | 20% | 0 | 0 | 1 |
| JacksonDatabind | 110 | 39 | 0 | 71 | 32 | 45% | 3 | 0 | 29 |
| Gson | 18 | 8 | 0 | 10 | 6 | 60% | 1 | 0 | 5 |
| **Total** | **334** | **111 (33%)** | **12** | **211** | **118** | **56%** | **14** | **1** | **103** |

**Menor janela que contém o gabarito, nos 211 candidatos:**

| Janela | Candidatos nessa janela | Acumulado |
|---|---|---|
| 3 meses | 118 | 118 (56%) |
| 6 meses | 32 | 150 (71%) |
| 9 meses | 22 | 172 (82%) |
| 12 meses | 12 | 184 (87%) |
| Só a completa | 27 | 211 (100%) |

**Idade do gabarito** (dias entre a última modificação real dos arquivos do gabarito e o commit com bug): nos 118 elegíveis, a mediana é 9,5 dias e o máximo, 90,2; 31 têm menos de 1 dia, 22 deles com idade 0,0. Nos 93 candidatos não elegíveis, a idade é de 96,8 dias ou mais. O Gson é o único projeto sem nenhum elegível com menos de 1 dia (mediana de 36,5 dias).

**No JacksonDatabind, os elegíveis rareiam com o tempo:** 19 de 32 candidatos até 2016-08, 12 de 27 entre 2016-08 e 2018-05, e 1 de 12 depois disso. É o único projeto com bugs suficientes para mostrar essa tendência.

**Cuidado ao interpretar:** idade baixa pode inflar a H1 e depende de como o benchmark escolhe o commit com bug. A idade 0,0 tem causas diferentes:
- o próprio commit com bug modificou o arquivo: Csv-4, Csv-8, Codec-2, Codec-16, Compress-4, Compress-45, JacksonCore-6, 10 e 12, JacksonDatabind-38, 52, 55 e 83;
- a última modificação veio pouco antes: Codec-18 (56 minutos), Compress-2 (9 minutos), Compress-43 (35 minutos), JacksonCore-2 (11 segundos) e JacksonDatabind-108 (31 minutos);
- nos quatro casos do Jsoup (32, 37, 45 e 89), a causa não foi conferida.

**Ponto a discutir com o orientador.**

**Os 14 não ranqueados (12% dos elegíveis):**

| Causa | Bugs |
|---|---|
| Linha que lança exceção (o JaCoCo não marca o bloco que termina numa exceção) | Csv-4, Jsoup-89, Compress-12, Compress-32, JacksonCore-1 e JacksonDatabind-66 |
| Código executado uma só vez, ao carregar a classe | Csv-12, Codec-16 e Jsoup-25 |
| Linha sem código executável (`else {`, declaração de classe) | Jsoup-74 e JacksonDatabind-26 |
| Gabarito só com linhas acessórias: a parte da correção pela qual o teste passa só adiciona linhas, e as linhas que ela remove ou altera ficam num caminho que o teste não percorre | JacksonCore-2 e JacksonDatabind-81 |
| Gabarito de uma só linha, em branco: sobra do recorte do patch do Defects4J, numa correção que só acrescenta código | Gson-1 |

Onze dos 14 vêm do JaCoCo; os outros três, da regra B1 (no Gson-1, por decisão do grupo de não descartar linhas em branco do gabarito). Além deles, o JacksonCore-25 foi **excluído na execução**, porque o Maven não reproduz o bug (teste dependente da ordem, seção 4.4).

### 6.2 Características dos 103 bugs analisados

| | Csv (6) | Codec (6) | Jsoup (23) | Compress (25) | JacksonCore (8) | JacksonXml (1) | JacksonDatabind (29) | Gson (5) | Total (103) |
|---|---|---|---|---|---|---|---|---|---|
| Ranking completo, em linhas: mínimo, mediana e máximo | 28, 110,5 e 157 | 15, 65 e 84 | 6, 741 e 1.093 | 6, 181 e 813 | 22, 173 e 1.001 | 395 | 42, 1.884 e 3.191 | 121, 460 e 507 | 6, 507 e 3.191 |
| Soma das linhas dos rankings | 632 | 348 | 16.274 | 5.332 | 2.749 | 395 | 49.400 | 1.868 | 76.998 |

O JacksonDatabind tem 64% das linhas de todos os rankings, e o Jsoup, 21%.

- **Testes que falham (F):**
  - 1 teste em 77 bugs e 2 em 14;
  - 3 em 6 (Jsoup-63, JacksonXml-1, JacksonDatabind-18, 38 e 63, Gson-7), 4 em 1 (JacksonCore-10) e 6 em 1 (Csv-14);
  - 8 em 2 (Compress-21 e JacksonCore-24), 10 em 1 (Compress-4) e 12 em 1 (JacksonCore-22).
- **Testes executados nos elegíveis:** 54 a 293 no Csv; 224 a 842 no Codec; 324 a 669 no Jsoup; 84 a 899 no Compress; 206 a 580 no JacksonCore; 138 no JacksonXml; 1.244 a 2.148 no JacksonDatabind; 720 a 1.018 no Gson.

### 6.3 Execução completa × janela de 3 meses (posição média, 103 bugs)

| | Ochiai, completa | Ochiai, 3 m | Tarantula, completa | Tarantula, 3 m | Jaccard, completa | Jaccard, 3 m |
|---|---|---|---|---|---|---|
| Posição mediana | 14,5 | 11 | 14,5 | 11 | 14,5 | 12,5 |
| Top-1 | 10 | 12 | 10 | 12 | 10 | 12 |
| Top-5 | 31 | 37 | 27 | 34 | 29 | 36 |
| Top-10 | 46 | 50 | 47 | 50 | 45 | 49 |
| Top-20 | 61 | 65 | 60 | 63 | 60 | 63 |
| Top-30 | 71 | 75 | 71 | 76 | 70 | 75 |
| EXAM mediano | 4,2% | 3,6% | 4,0% | 3,6% | 4,2% | 3,6% |
| EXAM médio | 14,7% | 11,5% | 14,9% | 11,7% | 14,7% | 11,5% |

Por projeto (Ochiai):

| | Csv | Codec | Jsoup | Compress | JacksonCore | JacksonXml | JacksonDatabind | Gson |
|---|---|---|---|---|---|---|---|---|
| Posição mediana | 14,5 → 13 | 13,5 → 13,5 | 14,5 → 8,5 | 21,5 → 11 | 6,5 → 3,75 | 2,5 → 2,5 | 17,5 → 14 | 28 → 21 |
| Top-1 | 2 → 2 | 0 → 1 | 1 → 1 | 3 → 3 | 2 → 3 | 0 → 0 | 1 → 1 | 1 → 1 |
| Top-5 | 2 → 2 | 1 → 2 | 7 → 8 | 10 → 10 | 3 → 5 | 1 → 1 | 6 → 8 | 1 → 1 |
| Top-10 | 2 → 2 | 3 → 3 | 11 → 12 | 11 → 11 | 5 → 5 | 1 → 1 | 12 → 14 | 1 → 2 |
| Top-20 | 5 → 5 | 4 → 4 | 16 → 18 | 12 → 13 | 6 → 7 | 1 → 1 | 15 → 15 | 2 → 2 |
| Top-30 | 5 → 5 | 4 → 4 | 17 → 18 | 17 → 17 | 7 → 7 | 1 → 1 | 17 → 19 | 3 → 4 |
| EXAM mediano | 9,8% → 8,7% | 30,4% → 17,4% | 2,7% → 2,1% | 18,3% → 16,4% | 2,9% → 2,7% | 0,6% → 0,6% | 1,6% → 1,6% | 6,7% → 4,2% |
| EXAM médio | 21,1% → 20,7% | 33,3% → 23,4% | 8,7% → 5,9% | 24,8% → 23,2% | 16,1% → 7,9% | 0,6% → 0,6% | 6,7% → 3,5% | 8,5% → 7,7% |

(Completa → 3 meses.) O EXAM depende do tamanho do ranking (é o denominador): os valores baixos do Jsoup e do JacksonDatabind refletem rankings grandes, e não dá para comparar projetos por ele.

**A mediana engana em projetos com poucos bugs que sobem.** No Compress, ela cai de 21,5 para 11 por causa de um único bug (Compress-28, de 22,5 para 10,5), que atravessa o meio da lista; só 4 dos 25 sobem.

**A regra de empate média pode esconder um defeito no topo.** No JacksonXml-1, as 4 primeiras linhas do ranking são exatamente as 4 linhas do gabarito, empatadas; a posição média sai 2,5, embora quem inspeciona encontre o defeito na primeira linha.

**Fórmulas:** dão posições diferentes em 17 dos 103 bugs, todos com F ≥ 2:
- Jsoup-42, 43, 61 e 63;
- Compress-4, 21, 31 e 41;
- JacksonCore-10, 22 e 24;
- JacksonDatabind-18, 38, 63, 68 e 73;
- Gson-7.

Em 13 deles, o Ochiai fica igual ou melhor que as outras duas. **Nos outros 4, o Tarantula fica à frente:** JacksonCore-22 (F = 12; 7º contra 127º), JacksonDatabind-38 (2,5º contra 4,5º), JacksonDatabind-68 (1º contra 2º) e Gson-7 (8º contra 10,5º). No JacksonCore-22, cada linha do gabarito é executada só por parte dos testes que falham, e o Ochiai desconta os testes que falham sem passar pela linha (seção 6.9). Nos 77 bugs com F = 1, a ordem é idêntica por construção. Nos outros 9 bugs com F ≥ 2, as três coincidem: Csv-14, Codec-2, Codec-18, Jsoup-27, Jsoup-64, Compress-40, JacksonCore-20, JacksonXml-1 e Gson-3.

### 6.4 Efeito das janelas (H2)

| Janela | Total: linhas mantidas | Total: bugs que sobem | Csv | Codec | Jsoup | Compress | JacksonCore | JacksonXml | JacksonDatabind | Gson |
|---|---|---|---|---|---|---|---|---|---|---|
| 12 meses | 92,9% | 21 | 98,9%; 0 | 88,5%; 2 | 95,0%; 4 | 97,5%; 2 | 87,6%; 1 | 74,7%; 0 | 92,1%; 11 | 93,8%; 1 |
| 9 meses | 88,4% | 25 | 92,7%; 1 | 88,5%; 2 | 91,9%; 5 | 96,8%; 2 | 85,9%; 1 | 66,8%; 0 | 86,9%; 12 | 79,7%; 2 |
| 6 meses | 79,6% | 30 | 84,3%; 1 | 88,5%; 2 | 86,7%; 6 | 93,9%; 2 | 81,2%; 3 | 59,2%; 0 | 75,8%; 14 | 77,4%; 2 |
| 3 meses | 63,9% | 40 | 83,7%; 1 | 88,5%; 2 | 66,6%; 9 | 86,2%; 4 | 65,0%; 4 | 52,2%; 0 | 59,9%; 17 | 72,3%; 3 |

(Em cada projeto: linhas mantidas; bugs que sobem com o Ochiai. A fração total de linhas mantidas reflete principalmente o JacksonDatabind, que tem 64% das linhas.)

**A contagem depende pouco da fórmula e da regra de empate:**

| Janela | Ochiai | Tarantula | Jaccard |
|---|---|---|---|
| 12 meses | 21 | 20 | 21 |
| 9 meses | 25 | 24 | 25 |
| 6 meses | 30 | 30 | 31 |
| 3 meses | 40 | 40 | 41 |

Com o Ochiai, na janela de 3 meses, sobem 37 bugs na regra otimista, 40 na média e 40 na pessimista.

**Os 40 bugs que sobem na janela de 3 meses:**

| Bug | Posição, completa → 3 m | Linhas no ranking, completa → 3 m |
|---|---|---|
| Csv-16 | 16,5 → 13,5 | 142 → 62 |
| Codec-2 | 54 → 33 | 82 → 61 |
| Codec-18 | 6 → 1 | 15 → 5 |
| Jsoup-23 | 31,5 → 18,5 | 662 → 439 |
| Jsoup-32 | 14,5 → 7 | 603 → 296 |
| Jsoup-37 | 20 → 18 | 621 → 407 |
| Jsoup-45 | 209,5 → 61,5 | 741 → 328 |
| Jsoup-51 | 311,5 → 84 | 578 → 224 |
| Jsoup-63 | 26,5 → 16,5 | 911 → 866 |
| Jsoup-66 | 40 → 39 | 1.018 → 552 |
| Jsoup-77 | 15,5 → 13,5 | 563 → 466 |
| Jsoup-88 | 10 → 4 | 605 → 444 |
| Compress-17 | 85 → 52 | 135 → 79 |
| Compress-28 | 22,5 → 10,5 | 240 → 135 |
| Compress-35 | 70 → 47 | 273 → 208 |
| Compress-43 | 149 → 133 | 813 → 649 |
| JacksonCore-6 | 29 → 15 | 39 → 25 |
| JacksonCore-8 | 7 → 1 | 22 → 16 |
| JacksonCore-12 | 6 → 3 | 262 → 135 |
| JacksonCore-22 | 127 → 118 | 1.001 → 717 |
| JacksonDatabind-8 | 8 → 4 | 1.062 → 926 |
| JacksonDatabind-12 | 214 → 36 | 2.097 → 92 |
| JacksonDatabind-18 | 73 → 33 | 1.747 → 1.445 |
| JacksonDatabind-22 | 117 → 62 | 1.022 → 771 |
| JacksonDatabind-27 | 47 → 44 | 2.781 → 1.927 |
| JacksonDatabind-33 | 318,5 → 123,5 | 951 → 487 |
| JacksonDatabind-34 | 10 → 9 | 1.767 → 1.627 |
| JacksonDatabind-37 | 42,5 → 29,5 | 2.693 → 2.391 |
| JacksonDatabind-52 | 105,5 → 96 | 2.632 → 2.315 |
| JacksonDatabind-53 | 29 → 22 | 2.741 → 1.321 |
| JacksonDatabind-63 | 43 → 41 | 3.191 → 2.237 |
| JacksonDatabind-67 | 107 → 58,5 | 1.884 → 1.168 |
| JacksonDatabind-73 | 2.023 → 782 | 2.770 → 1.183 |
| JacksonDatabind-82 | 17,5 → 9,5 | 2.741 → 1.170 |
| JacksonDatabind-83 | 82 → 30 | 1.572 → 658 |
| JacksonDatabind-87 | 7 → 5,5 | 585 → 184 |
| JacksonDatabind-96 | 17,5 → 2,5 | 1.761 → 693 |
| Gson-3 | 34 → 21 | 504 → 315 |
| Gson-7 | 10,5 → 7,5 | 507 → 403 |
| Gson-10 | 47 → 43 | 460 → 368 |

**Leitura:**
- O defeito sobe em 40 dos 103 bugs e fica na mesma posição nos outros 63. Nenhum piora, porque a janela só remove concorrentes.
- **O efeito varia muito por projeto.** Na janela de 3 meses, sobem 17 de 29 no JacksonDatabind (59%), 3 de 5 no Gson e 9 de 23 no Jsoup (39%), mas só 4 de 25 no Compress (16%) e 1 de 6 no Csv. A fração de linhas mantidas vai de 52,2% (JacksonXml) e 59,9% (JacksonDatabind) a 88,5% (Codec).
- **A janela pode cortar muito sem efeito.** No Compress, ela não remove nada em 14 dos 25 bugs. No JacksonXml-1, ela corta 48% do ranking, mas o defeito já estava no topo.
- **O ganho não é proporcional às linhas removidas.** O JacksonDatabind-93 perde 84% do ranking e o Jsoup-42, 568 linhas, sem mudar de posição, porque elas estavam abaixo do defeito. O JacksonCore-8 perde 6 linhas e vai de 7º a 1º.
- **Grandes ganhos de posição podem não tornar o defeito fácil de achar.** O JacksonDatabind-73 vai de 2.023º para 782º.

### 6.5 commons-csv

#### Funil

| Etapa | Bugs | Saem | Motivo |
|---|---|---|---|
| Bugs do Csv no Defects4J | 16 | | |
| Com gabarito (candidatos) | 9 | 7 | Correção só adiciona código (B2): 44% dos bugs |
| Elegíveis | 8 | 1 | Csv-13: um dos dois arquivos do gabarito (`CSVPrinter.java`) teve a última modificação real 16 dias antes do início da janela de 3 meses (menor janela: 6 meses) |
| Ranqueados | 6 | 2 | Csv-4 (linha que lança exceção) e Csv-12 (inicializador estático): seção 4.4 |

**Leitura para a H1:** 8 dos 9 candidatos (89%) têm o defeito em arquivos modificados nos 3 meses anteriores.

**Cuidado ao interpretar:** a idade do gabarito (dias entre a última modificação real dos arquivos e o commit com bug) dos 8 elegíveis é 0,0 (Csv-4 e Csv-8), 0,5 (Csv-14), 3,1, 9,5, 17,2, 21,1 e 50,5 dias. Nos Csv-4 e Csv-8, **o próprio commit com bug** modificou o arquivo (no Csv-4, pela mensagem do commit, documentação; no Csv-8, a visibilidade de um construtor). Como no Python, idade zero pode inflar a H1 e depende de como o benchmark escolhe o commit com bug. **Ponto a discutir com o orientador.**

#### Características dos 6 bugs ranqueados

- **Testes que falham (F):** 1 em 5 bugs; 6 no Csv-14.
- **Testes executados:** de 54 (Csv-1, 2012) a 293 (Csv-16, 2018).
- **Ranking completo** (linhas com nota > 0): 28 a 157 linhas (mediana 110,5).
- **Uma linha compartilhada por duas classes:** só no Csv-16.

#### Execução completa (antes das janelas)

Posição média do defeito: Csv-1 105; Csv-8 1; Csv-11 12,5; Csv-14 17,5; Csv-15 1; Csv-16 16,5.
- Mediana da posição: 14,5; EXAM mediano: 9,8% (média 21,1%).
- Top-1: 2 bugs; Top-5: 2; Top-10: 2; Top-20: 5; Top-30: 5 (de 6).
- **As três fórmulas dão exatamente as mesmas posições** nos 6 bugs. Em 5 deles só um teste falha (ordem idêntica por construção). No Csv-14 (6 testes falhando), 91 das 96 linhas do ranking, inclusive a do defeito, são executadas pelos 6 testes que falham; com ef igual, a ordem volta a depender só de ep.
- **Csv-1, defeito em 105º de 125:** a linha do defeito está num método chamado a cada caractere lido, executada por 32 dos 53 testes que passam; o topo do ranking é o método que o teste usa para ler o contador (onde o erro aparece, não onde nasce). Exemplo didático de defeito em código muito executado.

#### Efeito das janelas

**Linhas mantidas no ranking**, soma sobre os 6 bugs (632 linhas na execução completa):

| Janela | Linhas mantidas | Bugs que sobem (as três fórmulas) |
|---|---|---|
| 12 meses | 98,9% | 0 |
| 9 meses | 92,7% | 1 |
| 6 meses | 84,3% | 1 |
| 3 meses | 83,7% | 1 |

Por bug, na janela de 3 meses:

| Bug | Linhas: completa → 3 meses | Posição (otimista / média / pessimista), completa | 3 meses |
|---|---|---|---|
| Csv-1 | 125 → 125 (100%) | 103 / 105 / 107 | igual |
| Csv-8 | 28 → 28 (100%) | 1 | igual |
| Csv-11 | 157 → 138 (88%) | 8 / 12,5 / 17 | igual (as linhas removidas estavam abaixo do defeito) |
| Csv-14 | 96 → 94 (98%) | 16 / 17,5 / 19 | igual |
| Csv-15 | 84 → 82 (98%) | 1 | igual |
| **Csv-16** | **142 → 62 (44%)** | **16 / 16,5 / 17** | **13 / 13,5 / 14** (9 meses: 14 / 14,5 / 15) |

**Leitura:**
- O efeito é pequeno no conjunto: o defeito sobe em 1 de 6 bugs; em 2, já estava em 1º.
- Csv-1 é o caso extremo do projeto em desenvolvimento intenso: os 7 arquivos do ranking foram modificados entre 10 dias e algumas horas antes do bug, e nenhuma janela remove nada.
- Csv-16 (2018, projeto mais maduro) mostra o efeito esperado: quatro arquivos sem modificação real havia cerca de 9 meses saem a partir da janela de 9 meses, outro sai na de 6, o ranking cai a 44% e o defeito sobe 3 posições.
- O padrão é o mesmo do luigi no Python: com granularidade por arquivo, os arquivos com defeito e os que concentram o código executado costumam ser os mais modificados, ficam em todas as janelas, e as linhas removidas tendem a estar abaixo do defeito.

### 6.6 commons-codec

**Funil:** 18 bugs; 2 só com adição (B2); 16 candidatos; 7 elegíveis (44%); Codec-16 não ranqueado; 6 analisados. Os 7 elegíveis têm idade de até 2,8 dias, e os 9 não elegíveis, de 139,6 dias ou mais: não há caso intermediário.

| Bug | Completa | 12 m | 9 m | 6 m | 3 m | Linhas, completa → 3 m | EXAM, completa → 3 m |
|---|---|---|---|---|---|---|---|
| Codec-2 | 54 | **33** | 33 | 33 | 33 | 82 → 61 | 65,9% → 40,2% |
| Codec-8 | 9,5 | 9,5 | 9,5 | 9,5 | 9,5 | 68 → 68 | 14,0% → 14,0% |
| Codec-9 | 17,5 | 17,5 | 17,5 | 17,5 | 17,5 | 84 → 84 | 20,8% → 20,8% |
| Codec-10 | 31,5 | 31,5 | 31,5 | 31,5 | 31,5 | 62 → 62 | 50,8% → 50,8% |
| Codec-15 | 3 | 3 | 3 | 3 | 3 | 37 → 28 | 8,1% → 8,1% |
| Codec-18 | 6 | **1** | 1 | 1 | 1 | 15 → 5 | 40,0% → 6,7% |

**Leitura:**
- As quatro janelas dão o mesmo resultado (88,5% das linhas): os arquivos que saem estão parados há mais de 12 meses.
- Nos Codec-8, 9 e 10, o ranking só tem os arquivos do gabarito, que estão na janela por definição, então ela não remove nada. O filtro por arquivo não separa linhas dentro do mesmo arquivo.
- **Codec-2: o ganho depende da regra A4.** O `Base64OutputStream.java` teve um commit no dia do bug, mas ele só trocou espaços em comentários. Como mudança só de espaços não conta, a última modificação real é de 2008-06-21 e o arquivo sai de todas as janelas. Se o commit contasse, o defeito não subiria.
- **Codec-16: a elegibilidade vem de um comentário.** O commit com bug só muda referências no Javadoc de `Base32.java`. Como comentários contam (A4), o bug é elegível; sem isso, seriam 6 elegíveis. O bug não foi ranqueado, então só a H1 é afetada.
- **Codec-10: empate de 60 linhas.** O método é uma sequência linear de `replaceAll`, e 60 das 62 linhas têm a mesma nota. A posição é 2, 31,5 ou 61, conforme a regra de empate. Isso pesa na escolha da regra principal e na ideia de análise por bloco.
- **Codec-18: a janela desfaz um empate.** As 10 linhas de `CharSequenceUtils.java` empatam com o defeito; sem elas, a posição média vai de 6 para 1. Pela regra otimista, o defeito já estava em 1º, e por isso o Codec sobe 1 bug nessa regra e 2 nas demais.

### 6.7 Jsoup

**Funil:** 93 bugs; 32 só com adição (B2, 34%); 12 com história reescrita (A5); 49 candidatos; 26 elegíveis (53%); 3 não ranqueados (Jsoup-25, 74 e 89); 23 analisados. Nos 26 elegíveis, a idade tem mediana de 8,1 dias, com máximo de 90,2; 7 têm menos de 1 dia. Os 23 não elegíveis têm idade de 97,7 dias ou mais.

| Bug | Completa | 12 m | 9 m | 6 m | 3 m | Linhas, completa → 3 m | EXAM, completa → 3 m |
|---|---|---|---|---|---|---|---|
| 23 | 31,5 | 31,5 | **26,5** | **18,5** | 18,5 | 662 → 439 | 4,8% → 2,8% |
| 27 | 3,5 | 3,5 | 3,5 | 3,5 | 3,5 | 6 → 6 | 58,3% → 58,3% |
| 32 | 14,5 | **8** | 8 | **7** | 7 | 603 → 296 | 2,4% → 1,2% |
| 37 | 20 | **19** | **18** | 18 | 18 | 621 → 407 | 3,2% → 2,9% |
| 41 | 8,5 | 8,5 | 8,5 | 8,5 | 8,5 | 804 → 414 | 1,1% → 1,1% |
| 42 | 2,5 | 2,5 | 2,5 | 2,5 | 2,5 | 1.009 → 441 | 0,2% → 0,2% |
| 43 | 16,5 | 16,5 | 16,5 | 16,5 | 16,5 | 793 → 493 | 2,1% → 2,1% |
| 45 | 209,5 | 209,5 | 209,5 | 209,5 | **61,5** | 741 → 328 | 28,3% → 8,3% |
| 46 | 2 | 2 | 2 | 2 | 2 | 1.028 → 532 | 0,2% → 0,2% |
| 47 | 6 | 6 | 6 | 6 | 6 | 839 → 491 | 0,7% → 0,7% |
| 48 | 1,5 | 1,5 | 1,5 | 1,5 | 1,5 | 40 → 36 | 3,8% → 3,8% |
| 51 | 311,5 | **251,5** | **205** | **84** | 84 | 578 → 224 | 53,9% → 14,5% |
| 57 | 6 | 6 | 6 | 6 | 6 | 745 → 682 | 0,8% → 0,8% |
| 61 | 4,5 | 4,5 | 4,5 | 4,5 | 4,5 | 839 → 618 | 0,5% → 0,5% |
| 63 | 26,5 | **17,5** | 17,5 | **16,5** | 16,5 | 911 → 866 | 2,9% → 1,8% |
| 64 | 20 | 20 | 20 | 20 | 20 | 735 → 672 | 2,7% → 2,7% |
| 66 | 40 | 40 | 40 | 40 | **39** | 1.018 → 552 | 3,9% → 3,8% |
| 68 | 1 | 1 | 1 | 1 | 1 | 546 → 299 | 0,2% → 0,2% |
| 70 | 121 | 121 | 121 | 121 | 121 | 703 → 538 | 17,2% → 17,2% |
| 73 | 2,5 | 2,5 | 2,5 | 2,5 | 2,5 | 1.093 → 890 | 0,2% → 0,2% |
| 75 | 65 | 65 | 65 | 65 | 65 | 792 → 706 | 8,2% → 8,2% |
| 77 | 15,5 | 15,5 | 15,5 | 15,5 | **13,5** | 563 → 466 | 2,8% → 2,4% |
| 88 | 10 | 10 | 10 | **4** | 4 | 605 → 444 | 1,7% → 0,7% |

(Em negrito, as janelas em que a posição muda.)

**As fórmulas diferem em 4 bugs** (posição média; completa → 3 meses, um só valor quando a janela não muda a posição):

| Bug | F | Ochiai | Tarantula | Jaccard |
|---|---|---|---|---|
| 42 | 2 | 2,5 | 8 | 2,5 |
| 43 | 2 | 16,5 | 22,5 | 22,5 |
| 61 | 2 | 4,5 | 14,5 | 14,5 |
| 63 | 3 | 26,5 → 16,5 | 34,5 → 24,5 | 33,5 → 23,5 |

**Leitura:**
- **Por que o efeito é maior aqui.** Os rankings são grandes (mediana de 741 linhas), e o código se concentra em arquivos que mudam em ritmos diferentes: parte do parser fica parada por meses enquanto outra é modificada. A janela de 3 meses remove arquivos inteiros: no Jsoup-45, saem 413 de 741 linhas, das quais 259 de `HtmlTreeBuilderState`; no Jsoup-51, 354 de 578.
- **A posição mediana depende da fórmula na janela de 3 meses:** vai de 14,5 para 8,5 com o Ochiai e para 13,5 com Tarantula e Jaccard.
- **Jsoup-25: elegibilidade por comentários.** Segundo uma verificação automática simples (linhas que começam com `*`, `/*` ou `//`), todas as modificações do arquivo na janela são só de comentário. Nos outros 25 elegíveis, pelo menos uma modificação altera código. O bug não foi ranqueado, então só a H1 é afetada.

### 6.8 commons-compress

**Funil:**
- 47 bugs; 12 só com adição (B2, 26%); 35 candidatos;
- 27 elegíveis (77%, a maior fração depois do Csv); 2 não ranqueados (Compress-12 e 32, linhas que lançam exceção); 25 analisados.
- Idade dos elegíveis: mediana de 12,6 dias, máximo de 78,7; 5 têm menos de 1 dia. Os 8 não elegíveis têm idade de 97,1 dias ou mais.

**Configuração própria** (seções 3.3 e 4.2): exclusões e codificação ISO-8859-1 do Defects4J; Java 1.4 compilado como 1.6 em 4 elegíveis e 1.5 como 1.6 em 13; JUnit 3.8.2 trocado por 4.12 nos bugs 2, 4, 6 e 8.

| Bug | Completa | 12 m | 9 m | 6 m | 3 m | Linhas, completa → 3 m | EXAM, completa → 3 m |
|---|---|---|---|---|---|---|---|
| 2 | 21,5 | 21,5 | 21,5 | 21,5 | 21,5 | 179 → 179 | 12,0% → 12,0% |
| 4 | 264 | 264 | 264 | 264 | 264 | 523 → 523 | 50,5% → 50,5% |
| 6 | 3,5 | 3,5 | 3,5 | 3,5 | 3,5 | 14 → 14 | 25,0% → 25,0% |
| 8 | 3,5 | 3,5 | 3,5 | 3,5 | 3,5 | 6 → 6 | 58,3% → 58,3% |
| 9 | 28 | 28 | 28 | 28 | 28 | 219 → 219 | 12,8% → 12,8% |
| 14 | 144,5 | 144,5 | 144,5 | 144,5 | 144,5 | 181 → 178 | 79,8% → 79,8% |
| 15 | 1 | 1 | 1 | 1 | 1 | 38 → 38 | 2,6% → 2,6% |
| 17 | 85 | 85 | 85 | 85 | **52** | 135 → 79 | 63,0% → 38,5% |
| 20 | 48,5 | 48,5 | 48,5 | 48,5 | 48,5 | 188 → 164 | 25,8% → 25,8% |
| 21 | 41,5 | 41,5 | 41,5 | 41,5 | 41,5 | 756 → 743 | 5,5% → 5,5% |
| 24 | 1,5 | 1,5 | 1,5 | 1,5 | 1,5 | 15 → 15 | 10,0% → 10,0% |
| 27 | 1,5 | 1,5 | 1,5 | 1,5 | 1,5 | 25 → 25 | 6,0% → 6,0% |
| 28 | 22,5 | 22,5 | 22,5 | 22,5 | **10,5** | 240 → 135 | 9,4% → 4,4% |
| 31 | 1 | 1 | 1 | 1 | 1 | 221 → 186 | 0,5% → 0,5% |
| 35 | 70 | **62** | **61** | 61 | **47** | 273 → 208 | 25,6% → 17,2% |
| 37 | 22,5 | 22,5 | 22,5 | 22,5 | 22,5 | 237 → 237 | 9,5% → 9,5% |
| 38 | 109 | 109 | 109 | 109 | 109 | 237 → 237 | 46,0% → 46,0% |
| 39 | 6 | 6 | 6 | 6 | 6 | 11 → 11 | 54,5% → 54,5% |
| 40 | 11 | 11 | 11 | 11 | 11 | 22 → 22 | 50,0% → 50,0% |
| 41 | 3 | 3 | 3 | 3 | 3 | 459 → 240 | 0,7% → 0,7% |
| 42 | 1 | 1 | 1 | 1 | 1 | 347 → 319 | 0,3% → 0,3% |
| 43 | 149 | **146** | 146 | 146 | **133** | 813 → 649 | 18,3% → 16,4% |
| 45 | 22,5 | 22,5 | 22,5 | 22,5 | 22,5 | 77 → 77 | 29,2% → 29,2% |
| 46 | 3,5 | 3,5 | 3,5 | 3,5 | 3,5 | 16 → 16 | 21,9% → 21,9% |
| 47 | 2,5 | 2,5 | 2,5 | 2,5 | 2,5 | 100 → 76 | 2,5% → 2,5% |

**As fórmulas diferem em 4 bugs** (posição média; completa → 3 meses, um só valor quando a janela não muda a posição):

| Bug | F | Ochiai | Tarantula | Jaccard |
|---|---|---|---|---|
| 4 | 10 | 264 | 380 | 267,5 |
| 21 | 8 | 41,5 | 73 | 41,5 |
| 31 | 2 | 1 | 4,5 | 1 |
| 41 | 2 | 3 | 10 → 3 | 10 → 3 |

**Leitura:**
- **Em 14 dos 25 bugs, a janela de 3 meses não remove nada:** todos os arquivos do ranking foram modificados no período. No Compress-8 e no Compress-39 (6 e 11 linhas), o ranking só tem o arquivo do gabarito, que está na janela por definição.
- **O efeito aparece na janela de 3 meses.** Em 17 e 28, a posição só muda nela: os arquivos que saem foram modificados entre 3 e 6 meses antes do bug.
- **O ganho não é proporcional às linhas removidas.** O Compress-41 perde 219 linhas e o defeito continua em 3º com o Ochiai. Com Tarantula e Jaccard, ele sobe de 10º para 6º na janela de 6 meses e para 3º na de 3. O Compress-28 perde 105 linhas e sobe 12 posições.
- **Comentários (A4):** nenhum elegível depende só de commits de comentário.

### 6.9 jackson-core

**Funil:**
- 26 bugs; 10 só com adição (B2, 38%); 16 candidatos; 11 elegíveis (69%).
- Saem depois da triagem: JacksonCore-1 e 2 (não ranqueados) e JacksonCore-25 (excluído na execução, seção 4.4). Ficam 8 analisados.
- Idade dos elegíveis: mediana de 24,8 dias, máximo de 83,2; 5 têm menos de 1 dia. Os 5 não elegíveis têm idade de 150,9 dias ou mais.

**Configuração própria** (seções 3.3 e 4.2): exclusão das três classes parametrizadas que o Defects4J não roda, arquivo gerado posto de lado, projeto-pai trocado no JacksonCore-24. Java 1.6 em todos; JUnit 4.8.2, 4.11 ou 4.12, sem troca.

| Bug | Completa | 12 m | 9 m | 6 m | 3 m | Linhas, completa → 3 m | EXAM, completa → 3 m |
|---|---|---|---|---|---|---|---|
| 6 | 29 | 29 | 29 | **15** | 15 | 39 → 25 | 74,4% → 38,5% |
| 8 | 7 | 7 | 7 | **1** | 1 | 22 → 16 | 31,8% → 4,5% |
| 10 | 12,5 | 12,5 | 12,5 | 12,5 | 12,5 | 687 → 509 | 1,8% → 1,8% |
| 12 | 6 | 6 | 6 | 6 | **3** | 262 → 135 | 2,3% → 1,1% |
| 14 | 1 | 1 | 1 | 1 | 1 | 28 → 12 | 3,6% → 3,6% |
| 20 | 1 | 1 | 1 | 1 | 1 | 84 → 48 | 1,2% → 1,2% |
| 22 | 127 | **125** | **122** | 122 | **118** | 1.001 → 717 | 12,7% → 11,8% |
| 24 | 4,5 | 4,5 | 4,5 | 4,5 | 4,5 | 626 → 326 | 0,7% → 0,7% |

**As fórmulas diferem em 3 bugs:**

| Bug | F | Ochiai | Tarantula | Jaccard |
|---|---|---|---|---|
| 10 | 4 | 12,5 | 25,5 | 12,5 |
| 22 | 12 | 127 → 118 | 7 | 123 → 114 |
| 24 | 8 | 4,5 | 9 | 4,5 |

**Leitura:**
- **A janela corta linhas em todos os 8 bugs,** de 26% (JacksonCore-10) a 57% (JacksonCore-14) do ranking; no total, a janela de 3 meses mantém 65,0%. Só 4 sobem: nos outros, as linhas que saem estavam atrás do defeito ou ele já era o 1º.
- **O efeito aparece cedo em dois bugs.** No JacksonCore-6 e no JacksonCore-8, a posição muda na janela de 6 meses e não muda mais: os arquivos que saem (`NumberInput` e `BufferRecycler`) foram modificados entre 6 e 9 meses antes do bug.
- **JacksonCore-6: a janela tira concorrentes de cima de um empate.** O defeito empata com 20 linhas (posição entre 19 e 39), e 18 linhas ficam à frente. A janela tira 14 dessas 18, todas de `NumberInput`, e o empate passa a ocupar as posições de 5 a 25. Em rankings pequenos assim, o EXAM muda muito: 74,4% → 38,5%.
- **JacksonCore-22: um bug com vários modos de falhar.** Cada linha do gabarito é executada só por parte dos 12 testes que falham. A linha 417 é executada por 2 deles e por nenhum teste que passa: o Tarantula dá a nota máxima (1,0) e o Ochiai, 0,41, porque desconta os 10 testes que falham sem passar por ela. É o caso de maior diferença entre as fórmulas nos oito projetos; o Tarantula também fica à frente, por margem pequena, no JacksonDatabind-38 e 68 e no Gson-7.
- **JacksonCore-2: gabarito acessório.** A correção acrescenta chamadas a uma verificação nova em vários pontos e, de passagem, remove um `if` num caminho de fim de arquivo. Pela regra B1, só esse `if` vira gabarito, e o teste que falha não passa por ele. Mostra um limite da regra B quando a correção é quase toda de omissão (ligado à B2).
- **Comentários (A4):** nenhum elegível depende só de commits de comentário. A verificação precisa comparar com o primeiro pai nos commits de merge: sem isso, dois casos (JacksonCore-14 e 24) pareciam só de comentário, e não são.

### 6.10 jackson-dataformat-xml

**Funil:** 6 bugs; 1 só com adição (B2, JacksonXml-6); 5 candidatos; 1 elegível (20%, a menor fração entre os projetos Java); 1 analisado. Os 4 não elegíveis têm idade de 118,8 a 307,8 dias, e 3 deles cabem na janela de 6 meses.

**O projeto foi mantido no estudo**, apesar de ter só um bug na H2. Ele faz parte do escopo fixado antes dos resultados (os 9 projetos Maven em todos os bugs), e tirá-lo por ter poucos elegíveis seria um critério de exclusão tirado do próprio resultado da H1.

**Configuração:** nenhum ajuste novo. Pai `jackson-parent` 2.7, Java 1.7, JUnit 4.12, `PackageVersion.java` posto de lado como no JacksonCore.

| Janela | Linhas no ranking | Posição (otimista / média / pessimista) | EXAM (média) |
|---|---|---|---|
| Completa | 395 | 1 / 2,5 / 4 | 0,6% |
| 12 meses | 295 | igual | igual |
| 9 meses | 264 | igual | igual |
| 6 meses | 234 | igual | igual |
| 3 meses | 206 (52%) | igual | igual |

**Leitura:**
- **O topo do ranking é só o gabarito.** As 4 primeiras linhas, empatadas, são exatamente as 4 linhas do defeito (`FromXmlParser.java`, 550 a 553); nenhuma outra tem a mesma nota. A posição média 2,5 vem da regra de empate, que divide o empate mesmo quando todas as linhas empatadas são do gabarito. Quem inspeciona encontra o defeito na primeira linha. **Ponto para a escolha da regra de empate com o orientador.**
- **As três fórmulas coincidem:** são 3 testes falhando, mas as 4 linhas do gabarito são executadas pelos mesmos 2 deles e por nenhum teste que passa.
- **A janela corta quase metade do ranking sem efeito:** saem 189 linhas de 10 arquivos parados havia mais de 3 meses. Os dois arquivos com mais linhas (`FromXmlParser` e `XmlTokenStream`) foram modificados duas semanas antes do bug e ficam em todas as janelas.

### 6.11 jackson-databind

**Funil:**
- 110 bugs; 39 só com adição (B2, 35%); 71 candidatos; 32 elegíveis (45%).
- 3 não ranqueados (JacksonDatabind-26, 66 e 81, seção 6.1); 29 analisados.
- Idade dos elegíveis: mediana de 12,2 dias, máximo de 83,9; 7 têm menos de 1 dia. Os 39 não elegíveis têm idade de 96,8 dias ou mais.

**Configuração própria** (seção 4.2):
- `cglib` e `groovy` com o ASM reempacotado na execução com o Jaguar2 (bugs 8, 9 e 12);
- pai trocado e versões das bibliotecas do Defects4J nos bugs 96 e 108;
- `PackageVersion.java` posto de lado;
- Java 1.6 ou 1.7 e JUnit 4.8.2, 4.11 ou 4.12, sem troca.

São os maiores rankings do estudo: mediana de 1.884 linhas, máximo de 3.191. Cada bug leva de 4 a 26 minutos para ser preparado; a suíte tem de 1.244 a 2.148 testes.

| Bug | Completa | 12 m | 9 m | 6 m | 3 m | Linhas, completa → 3 m | EXAM, completa → 3 m |
|---|---|---|---|---|---|---|---|
| 8 | 8 | 8 | 8 | 8 | **4** | 1.062 → 926 | 0,8% → 0,4% |
| 9 | 7 | 7 | 7 | 7 | 7 | 138 → 105 | 5,1% → 5,1% |
| 12 | 214 | **179** | **172** | **55** | **36** | 2.097 → 92 | 10,2% → 1,7% |
| 18 | 73 | **63** | **59** | **55** | **33** | 1.747 → 1.445 | 4,2% → 1,9% |
| 22 | 117 | **75** | 75 | **62** | 62 | 1.022 → 771 | 11,4% → 6,1% |
| 24 | 25,5 | 25,5 | 25,5 | 25,5 | 25,5 | 254 → 233 | 10,0% → 10,0% |
| 27 | 47 | 47 | 47 | 47 | **44** | 2.781 → 1.927 | 1,7% → 1,6% |
| 31 | 6,5 | 6,5 | 6,5 | 6,5 | 6,5 | 53 → 53 | 12,3% → 12,3% |
| 33 | 318,5 | **293,5** | **291,5** | **234,5** | **123,5** | 951 → 487 | 33,5% → 13,0% |
| 34 | 10 | **9** | 9 | 9 | 9 | 1.767 → 1.627 | 0,6% → 0,5% |
| 37 | 42,5 | 42,5 | 42,5 | **41,5** | **29,5** | 2.693 → 2.391 | 1,6% → 1,1% |
| 38 | 4,5 | 4,5 | 4,5 | 4,5 | 4,5 | 2.366 → 1.942 | 0,2% → 0,2% |
| 41 | 2 | 2 | 2 | 2 | 2 | 124 → 108 | 1,6% → 1,6% |
| 45 | 1 | 1 | 1 | 1 | 1 | 2.029 → 1.177 | 0,0% → 0,0% |
| 52 | 105,5 | **104,5** | 104,5 | **100,5** | **96** | 2.632 → 2.315 | 4,0% → 3,6% |
| 53 | 29 | **28** | 28 | **25** | **22** | 2.741 → 1.321 | 1,1% → 0,8% |
| 54 | 14 | 14 | 14 | 14 | 14 | 2.020 → 1.761 | 0,7% → 0,7% |
| 55 | 7 | 7 | 7 | 7 | 7 | 1.386 → 143 | 0,5% → 0,5% |
| 63 | 43 | 43 | 43 | 43 | **41** | 3.191 → 2.237 | 1,3% → 1,3% |
| 64 | 36,5 | 36,5 | 36,5 | 36,5 | 36,5 | 2.121 → 1.295 | 1,7% → 1,7% |
| 67 | 107 | **88,5** | **87,5** | **85,5** | **58,5** | 1.884 → 1.168 | 5,7% → 3,1% |
| 68 | 2 | 2 | 2 | 2 | 2 | 2.552 → 1.752 | 0,1% → 0,1% |
| 73 | 2.023 | **1.813** | **1.792** | **1.584** | **782** | 2.770 → 1.183 | 73,0% → 28,2% |
| 82 | 17,5 | 17,5 | 17,5 | **16,5** | **9,5** | 2.741 → 1.170 | 0,6% → 0,3% |
| 83 | 82 | **57** | **45** | **30** | 30 | 1.572 → 658 | 5,2% → 1,9% |
| 87 | 7 | 7 | **6,5** | **5,5** | 5,5 | 585 → 184 | 1,2% → 0,9% |
| 93 | 2,5 | 2,5 | 2,5 | 2,5 | 2,5 | 2.318 → 372 | 0,1% → 0,1% |
| 96 | 17,5 | **13** | **10,5** | **5,5** | **2,5** | 1.761 → 693 | 1,0% → 0,1% |
| 108 | 1,5 | 1,5 | 1,5 | 1,5 | 1,5 | 42 → 34 | 3,6% → 3,6% |

**As fórmulas diferem em 5 bugs:**

| Bug | F | Ochiai | Tarantula | Jaccard |
|---|---|---|---|---|
| 18 | 3 | 73 → 33 | 75 → 34,5 | 73 → 33 |
| 38 | 3 | 4,5 | 2,5 | 4,5 |
| 63 | 3 | 43 → 41 | 68 → 65 | 67 → 64 |
| 68 | 2 | 2 | 1 | 2 |
| 73 | 2 | 2.023 → 782 | 2.090 → 803 | 2.090 → 803 |

**Leitura:**
- **É o projeto com o maior efeito:** 17 dos 29 bugs sobem na janela de 3 meses, e o ranking mantém 59,9% das linhas. Só no JacksonDatabind-31 a janela não remove nada.
- **Por quê.** Cada teste passa por muitos arquivos de infraestrutura (introspecção de anotações, coleta de propriedades, fábricas de serializadores), que aparecem em quase todo ranking com notas altas e mudam em ritmos diferentes. Quando estão parados, a janela os remove em bloco: `POJOPropertiesCollector` e `AnnotatedClass` saem de vários bugs com quase 200 linhas cada.
- **O efeito aparece já nas janelas grandes.** Em 11 dos 17 bugs que sobem, a posição muda na janela de 12 meses, e na maioria continua subindo nas menores. No Compress, ao contrário, o efeito ficava quase todo na janela de 3 meses.
- **Ganho e corte não andam juntos.** O JacksonDatabind-12 perde 96% do ranking e vai de 214º para 36º; o 93 perde 84% e o 55, 90%, sem mudar de posição. O 8 perde 13% e cai de 8º para 4º.
- **O JacksonDatabind-73 sai do fundo do ranking** (EXAM 73% → 28%), mas continua em 782º: a janela melhora muito o EXAM sem tornar o defeito fácil de achar.
- **Comentários (A4):** nenhum elegível depende só de commits de comentário.
- **História reescrita (A5):** não se aplica. Só 8 dos 14.314 commits têm data de autor mais de 30 dias antes da data de commit (uma série de 2014-01 e dois *backports* de 2020).

### 6.12 gson

**Funil:** 18 bugs; 8 só com adição (B2, 44%); 10 candidatos; 6 elegíveis (60%); Gson-1 não ranqueado (gabarito de uma linha em branco, seção 6.1); 5 analisados. Idade dos elegíveis: mediana de 36,5 dias, máximo de 60,1; **nenhum tem menos de 1 dia**. Os 4 não elegíveis têm idade de 110,2 dias ou mais.

**Configuração própria** (seções 3.4 e 4.2): Maven no módulo `gson/`; Cobertura retirado do Gson-1; JUnit 3.8.2 trocado por 4.12 na execução com o Jaguar2 nos bugs 1, 2, 3, 7 e 10; Java 1.5 compilado como 1.6 nos bugs 1 e 2. Cada bug leva de 1 a 2 minutos; a suíte tem de 720 a 1.018 testes.

| Bug | Completa | 12 m | 9 m | 6 m | 3 m | Linhas, completa → 3 m | EXAM, completa → 3 m |
|---|---|---|---|---|---|---|---|
| 2 | 1 | 1 | 1 | 1 | 1 | 276 → 143 | 0,4% → 0,4% |
| 3 | 34 | 34 | **21** | 21 | 21 | 504 → 315 | 6,7% → 4,2% |
| 7 | 10,5 | 10,5 | 10,5 | 10,5 | **7,5** | 507 → 403 | 2,1% → 1,5% |
| 10 | 47 | **43** | 43 | 43 | 43 | 460 → 368 | 10,2% → 9,3% |
| 13 | 28 | 28 | 28 | 28 | 28 | 121 → 121 | 23,1% → 23,1% |

**Leitura:**
- **3 dos 5 bugs sobem**, e o ranking mantém 72,3% das linhas na janela de 3 meses.
- **O `JsonReader` decide os dois primeiros casos.** É um dos dois maiores arquivos dos rankings. No Gson-2 e no Gson-3, ele estava parado havia 9 a 12 meses e sai a partir da janela de 9 meses: no Gson-3, isso leva o defeito de 34º a 21º; no Gson-2, o defeito já era o 1º.
- **Gson-13: a janela não remove nada.** Todos os arquivos do ranking foram modificados nos 3 meses anteriores.
- **Fórmulas:** só diferem no Gson-7 (F = 3), em que o Tarantula fica à frente (8º contra 10,5º na execução completa; 7º contra 7,5º na de 3 meses).
- **Comentários (A4): o Gson-3 depende deles.** A única modificação do arquivo do gabarito nos 3 meses anteriores é a correção de um erro de digitação no Javadoc ("subytpes" → "subtypes", 2015-09-27); a modificação de código anterior é de 2013-05. Sem a regra A4, o bug sairia da H1 e da H2, e ele é um dos 3 que sobem. É o caso mais forte da regra até aqui.
- **História reescrita (A5):** não se aplica (os commits com data de autor distante são de 2020 e 2021, depois dos bugs).

---

## 7. Limitações e ameaças à validade

- **Granularidade por arquivo:** filtro grosso; arquivos ativos ficam em quase todas as janelas. No Compress, a janela de 3 meses não remove nada em 14 dos 25 bugs.
- **Comentários contam como modificação real** (A4):
  - No Csv-4, a modificação mais recente do arquivo do defeito parece ser só de documentação (pela mensagem do commit); houve modificações no dia anterior.
  - No Csv-16, um commit que só apaga comentários em 10 arquivos (`431f8236`, 2017-08-15) é a última modificação real de 4 arquivos do ranking; sem ele, os quatro sairiam já na janela de 12 meses.
  - A regra também decide a elegibilidade de Codec-16 e Jsoup-25 (só comentários) e, ao descontar espaços, o ganho do Codec-2 (seção 6.6).
  - No Gson-3, a elegibilidade e o ganho de posição (34º → 21º) dependem de um commit que só corrige um erro de digitação no Javadoc (seção 6.12).
  - No Compress, no JacksonCore, no JacksonXml e no JacksonDatabind, nenhum elegível depende só de comentário.
  - O efeito da regra nos arquivos que **saem** das janelas não foi conferido bug a bug.
- **História reescrita** (A5): 12 bugs do Jsoup saem porque a data do commit não é confiável. A alternativa, não testada, seria usar a data do autor nesses commits.
- **Bugs só com linhas adicionadas** saem (B2): 111 dos 334 (33%); 44% do Csv, 11% do Codec, 34% do Jsoup, 26% do Compress, 38% do JacksonCore, 17% do JacksonXml, 35% do JacksonDatabind e 44% do Gson. Parte da literatura trata esses "defeitos de omissão" marcando uma linha vizinha como gabarito; a conferir na revisão bibliográfica. Quando a correção é **quase** toda de omissão, a regra B1 pode ainda escolher linhas sem relação com a falha (JacksonCore-2 e JacksonDatabind-81, seção 6.1).
- **Gabarito de uma linha em branco:** no Gson-1 e no JacksonDatabind-77, o único `+` do patch do Defects4J é uma linha em branco, numa correção que só acrescenta código. Por decisão do grupo, a regra B1 foi mantida: o Gson-1 conta como elegível na H1 e sai da H2 como não ranqueado; o JacksonDatabind-77 conta como candidato não elegível. Tratá-los como B2 mudaria o funil em 2 bugs.
- **Limitações do JaCoCo:** linhas que lançam exceção e código executado uma única vez (inicializadores estáticos) não são atribuídos ao teste que falha; linhas sem código executável (`}`, `else {`, declaração de classe) não têm marcação. Onze dos 118 elegíveis (9%) ficaram sem posição por isso (seção 6.1).
- **Testes dependentes da ordem:** o resultado de um teste pode depender dos que rodaram antes na mesma JVM. O JacksonCore-25 saiu por isso. Nos demais bugs, os totais de testes e de falhas coincidem com o Defects4J, mas a ordem do surefire pode deixar o espectro levemente diferente.
- **Versão isolada do Defects4J:** o código executado não é um commit do histórico; as datas vêm do commit original.
- **Processo de construção original (Maven) em vez do padronizado pelo Defects4J:** verificado por bug (mesmos testes e mesmas falhas), mas o ambiente não é o do benchmark. O espectro varia levemente com o executor dos testes (seção 4.4).
- **Mudanças em relação ao pom original** (totais de testes e de falhas conferidos em cada bug):
  - Java 1.4 e 1.5 compilados como 1.6;
  - JUnit 3.8 trocado por 4.12 na execução com o Jaguar2 (Codec-2, 8, 9 e 10; Compress-2, 4, 6 e 8; Gson-1, 2, 3, 7 e 10);
  - plugin Cobertura retirado do pom do Gson-1;
  - `cglib` e `groovy` trocados pelas versões com o ASM reempacotado na execução com o Jaguar2 (JacksonDatabind-8, 9 e 12);
  - `commons-lang3` trocado por 3.8.1 (Codec-15, 16 e 18, como no Defects4J);
  - surefire diferente entre a referência e a execução com o Jaguar2 no Jsoup (3.5.4 e 2.22.2);
  - projeto-pai `-SNAPSHOT` trocado pela última versão publicada (JacksonCore-24, JacksonDatabind-96 e 108), com as versões de bibliotecas do Defects4J no databind. Plugins e configurações do pai podem diferir.
- **EXAM** dividido pelo ranking completo, não pelo programa inteiro (C6).
- **Um teste falhando** em 77 dos 103 bugs: nesses, as fórmulas não se distinguem.
- **Idade baixa do gabarito:** 31 dos 118 elegíveis têm menos de 1 dia, 22 deles com idade 0,0 (seção 6.1).
- **Validade externa:** oito projetos, 103 bugs analisados; o Time, nono projeto do escopo inicial, saiu por prazo (seção 3.2). O JacksonDatabind domina as linhas (64%) e o Jsoup tem a segunda maior parte (21%); o JacksonXml entra com 1 bug, o Gson com 5 e o JacksonCore com 8.

---

## 8. Situação e pendências (2026-11-15)

| Item | Situação |
|---|---|
| Regras (comuns e do Java) | Fechadas (versão 1). A A5 e a regra "Bug que o Maven não reproduz" (exclusão com motivo, status `excluido (execucao)`) foram acrescentadas em 2026-11-09 |
| Pipeline Java, etapas 0 a 7 | Pronto e executado em Csv, Codec, Jsoup, Compress, JacksonCore, JacksonXml, JacksonDatabind e Gson |
| Time (26 bugs) | **Fora do estudo** por prazo (decisão de 2026-11-15, antes de qualquer resultado). A comunicar ao orientador. Se for retomado, os scripts já tratam o `pom.xml` em módulo |
| Regra de empate principal (C5) | A decidir com o orientador. O número de bugs que sobem muda pouco (37, 40 e 40), mas a posição de um bug pode mudar muito (Codec-10: 2, 31,5 ou 61; JacksonCore-6: 19, 29 ou 39). No JacksonXml-1, a regra média dá 2,5 a um defeito que está na primeira linha |
| Bugs só com linhas adicionadas (B2) | Manter a exclusão ou adotar a convenção de "linha vizinha": a decidir com o orientador (33% dos bugs até aqui). Mostrar também o JacksonCore-2 e o JacksonDatabind-81, em que a correção é quase toda de omissão |
| Gabarito de uma linha em branco (Gson-1, JacksonDatabind-77) | Regra B1 mantida por decisão do grupo (2026-11-15). Apresentar ao orientador a alternativa de tratá-los como B2 |
| História reescrita (A5) | A confirmar com o orientador: excluir os 12 bugs do Jsoup ou testar a data do autor |
| Comentários contam como modificação (A4) | A confirmar com o orientador, mostrando Csv-16, Codec-2, Codec-16, Jsoup-25 e, principalmente, Gson-3 (elegível e sobe só por causa de uma correção de Javadoc) |
| Bugs não ranqueados (C2) | A apresentar ao orientador: 14 dos 118 elegíveis, 11 por limitação do JaCoCo, 2 por gabarito acessório e 1 por gabarito de linha em branco |
| Bug excluído por depender da ordem dos testes | A confirmar com o orientador (JacksonCore-25) |
| Bibliotecas e pais trocados no JacksonDatabind | A apresentar ao orientador: ASM reempacotado (bugs 8, 9 e 12); pai e versões do Defects4J (96 e 108) |
| Bugs com dois ou mais testes falhando | A apresentar ao orientador: 26 dos 103; só neles as fórmulas podem diferir, e em 4 o Tarantula fica à frente do Ochiai |
| Idade zero do gabarito | A discutir com o orientador (comum com o Python) |
| Peso do JacksonDatabind nos totais | 64% das linhas: decidir como apresentar os totais (soma, média por projeto ou ambos) |
| Csv-1 na tabela consolidada | Preparado pelo caminho manual do piloto, sem o resumo do script: a coluna de testes executados fica vazia em `java-bugs.csv` (são 54 testes) |
| Coluna `java_pom` nos projetos Jackson | Mostra `${javac.src.version}` ou fica vazia, porque o pom guarda o nível numa propriedade. Não afeta a execução |
| Causa da diferença Maven × linha de comando (10 linhas do Csv-1) | Não investigada até o fim; não muda a posição do defeito |
| Análise por bloco | Não iniciada (comum com o Python) |

---

## 9. Estrutura sugerida para o texto

Mesma divisão do handover do Python; o conteúdo do Java entra ao lado do Python em cada capítulo.

| Capítulo | O que entra do lado Java | Seções deste documento |
|---|---|---|
| Aspectos Conceituais | Defects4J e a versão isolada; JaCoCo e cobertura por teste; Jaguar2 | 2 |
| Tecnologias Utilizadas | Defects4J, Docker, Maven e surefire, JaCoCo, Jaguar2 (versões e por que a publicada) | 3.2, 4.1, 4.2 |
| Metodologia | Regras comuns; escolha do Jaguar2 via Maven e o que ela exclui; cuidados com a versão isolada; regras próprias do Java | 3 |
| Projeto e Implementação | Pipeline, edição do pom, componentes, problemas e soluções | 3.5, 4 |
| Testes e Avaliação | Validações; resultados dos oito projetos (funil, posições, janelas), em conjunto e por projeto; comparação com o lado Python; ameaças à validade | 5, 6, 7 |
| Considerações Finais | Conclusões com cautela; limitações do JaCoCo e testes dependentes da ordem como achados; trabalhos futuros (defeitos de omissão, granularidade por linha, bloco) | 7, 8 |

Ordem de escrita sugerida: a Metodologia pode ser escrita uma vez para os dois lados (as regras são comuns), com subseções para o que é próprio de cada linguagem.
