# Projeto JacksonDatabind (jackson-databind): SFL com janelas temporais (Java)

Documento do projeto, escrito em 2026-11-15 a partir das tabelas consolidadas (`results/java-*.csv`), no mesmo formato de `compress-project-pt-br.md` e `jacksoncore-project-pt-br.md`. Registra como o projeto foi configurado, o que deu errado, como reproduzir e o que resultou. As regras citadas (A, B, C) estão em `sfl-experiment-rules-pt-br.md`.

## 1. Resumo

| | |
|---|---|
| Bugs no Defects4J v3.0.1 | 110 (numerados de 1 a 112) |
| Só linhas adicionadas (B2) | 39 |
| Com gabarito (candidatos) | 71 |
| Elegíveis (gabarito na janela de 3 meses) | 32 (45%) |
| **Analisados** | **29** |
| Fora depois da triagem | JacksonDatabind-26, 66 e 81 (não ranqueados, C2) |
| Testes executados por bug | 1.244 a 2.148 |
| Testes excluídos por nós | Nenhum |
| Tempo de preparação por bug | 4 a 26 minutos nos bugs cronometrados; a execução com o Jaguar2 leva até 12 minutos |

**Na janela de 3 meses (Ochiai, posição média), 17 dos 29 bugs sobem e o ranking mantém 59,9% das linhas.** É o projeto Java com mais bugs que sobem e com o maior corte de linhas até aqui. Os ganhos vão de 1 a 1.241 posições; o JacksonDatabind-12 vai de 214º a 36º, e o JacksonDatabind-96, de 17,5º a 2,5º. Nenhum bug piora, porque a janela só remove concorrentes.

**Cuidado com o peso nos totais:** os rankings do databind são grandes (mediana de 1.884 linhas, máximo de 3.191). Somados, têm 49.400 linhas, mais que os outros seis projetos Java juntos (25.730).

## 2. Configuração

Vale tudo o que está em `csv-project-pt-br.md` e `codec-project-pt-br.md` (seção 2): as mesmas imagens, Jaguar2 0.0.2, JaCoCo 0.8.7 e surefire 2.22.2 no pom com o Jaguar2. O que é próprio do JacksonDatabind:

| Item | Valor | Por quê |
|---|---|---|
| Arquivo gerado (`PackageVersion.java`) | Posto de lado antes do Maven, como no JacksonCore | O Defects4J grava no checkout o arquivo que o Maven gera de novo a partir de `PackageVersion.java.in` |
| Bibliotecas com ASM 3 (`REPACKAGED_FOR_LISTENER`) | `cglib` 2.2.2 vira `cglib-nodep` 2.2.2, e `groovy` 1.7.9 vira `groovy-all` 1.7.9, **só na cópia com o Jaguar2** (bugs 8, 9 e 12) | São as mesmas versões, com o ASM reempacotado dentro do jar. O `cglib` e o `groovy` comuns põem o ASM 3 no classpath dos testes, e o JaCoCo do Jaguar2 precisa do ASM 9 quando analisa a cobertura, no fim da suíte |
| Projeto-pai (`PROJECT_ALIGNMENT`) | `jackson-base` 2.9.6-SNAPSHOT vira 2.9.5 (bug 96); 2.10.0-SNAPSHOT vira 2.9.8 (bug 108) | As versões de desenvolvimento não existem mais em repositório nenhum; a substituta é a última publicada antes de cada bug |
| Versões das bibliotecas quando o pai é trocado (`d4j_build_versions`) | As dependências do pom recebem as versões do `maven-build.xml` do Defects4J: no bug 96, `jackson-core` 2.9.6 e `jackson-annotations` 2.9.0; no 108, os dois em 2.10.0-SNAPSHOT; nos dois, `jsr-275` 0.9.1 | No databind, o pai define as versões do `jackson-core` e do `jackson-annotations`. Com o pai trocado, o Maven usaria as versões do pai substituto (no bug 96, o core 2.9.5, com um teste a mais falhando) |
| Jars `-SNAPSHOT` | Os que o Defects4J guarda em `framework/projects/JacksonDatabind/lib` são instalados no repositório local do Maven, com as mesmas coordenadas (bug 108: `jackson-core-2.10.0-20190518.180547-60.jar`) | Os repositórios públicos não guardam versões de desenvolvimento; o benchmark guarda as que usou |
| Nível do Java | 1.6 até o bug 45 e nos bugs 53 e 55; 1.7 no 52 e do 54 em diante. Sem ajuste | O Java 11 compila os dois |
| JUnit | 4.8.2 no bug 12, 4.11 nos outros até o 33 e 4.12 do 34 em diante. Sem troca | Já são JUnit 4 |
| Pasta das fontes | `src/main/java` em todos | |
| Clone do histórico | `repos/jackson-databind` (14.314 commits) | Os commits com bug existem no clone (conferido a cada coleta) |

**Como os poms mudam ao longo do tempo (bugs elegíveis):**

| Bugs | Projeto-pai | Bibliotecas de teste que geram bytecode |
|---|---|---|
| 12 | `jackson-parent` 2.4 | `cglib` 2.2.2, `groovy` 1.7.9, `hibernate-cglib-repack` 2.1_3 |
| 8, 9 | `jackson-parent` 2.5 | Idem |
| 18, 22 | `jackson-parent` 2.5.1 | Nenhuma |
| 24, 26, 27, 31, 33 | `jackson-parent` 2.6.1 | PowerMock 1.6.2 |
| 34, 37, 38, 41, 45, 53, 55 | `jackson-parent` 2.7 | PowerMock 1.6.3 |
| 52 | `jackson-parent` 2.8-rc1b | PowerMock 1.6.5 |
| 54, 63, 64, 66, 67, 68, 73, 82, 83, 87, 93 | `jackson-parent` 2.8 | PowerMock 1.6.5 |
| 81 | `jackson-bom` 2.9.0.pr3 | PowerMock 1.6.5 |
| 96 | `jackson-base` 2.9.6-SNAPSHOT (usado: 2.9.5) | PowerMock 1.7.3 |
| 108 | `jackson-base` 2.10.0-SNAPSHOT (usado: 2.9.8) | PowerMock 1.7.4 |

O PowerMock usa o Javassist, e não o ASM, por isso não conflita com o Jaguar2.

## 3. Problemas encontrados

| # | Sintoma | Causa | Solução | Efeito |
|---|---|---|---|---|
| 1 | `jaguar2.xml` e `jaguar2.csv` vazios (JacksonDatabind-8); os testes rodam normalmente | No fim da suíte, a análise do JaCoCo falha com `IncompatibleClassChangeError: class org.jacoco.core.internal.flow.ClassProbesVisitor has interface org.objectweb.asm.ClassVisitor as super class`. O ASM 3 do `cglib` e do `groovy` (em que `ClassVisitor` é uma interface) aparece antes do ASM 9 do JaCoCo (em que é uma classe) | Na cópia com o Jaguar2, versões das mesmas bibliotecas com o ASM reempacotado (seção 2) | Bugs 8, 9 e 12: mesmos totais de testes e de falhas da execução de referência |
| 2 | O Maven não monta o build (JacksonDatabind-108) | Pai `jackson-base:2.10.0-SNAPSHOT` não existe mais | Pai 2.9.8, com o `jackson-core` e o `jackson-annotations` nos jars `-SNAPSHOT` do Defects4J | Mesmos testes e falhas |
| 3 | Um teste a mais falha no Maven (JacksonDatabind-96, `TestJDKSerialization::testObjectMapper`) | Com o pai trocado por 2.9.5, o Maven usou o `jackson-core` 2.9.5; o Defects4J usa o 2.9.6 | Com o pai trocado, as versões das bibliotecas passam a ser as do Defects4J | Mesmos testes e falhas. O JacksonCore-24, que também troca o pai, foi refeito e deu os mesmos totais |
| 4 | Os 32 bugs falham no primeiro lote, todos no passo 1 | O Docker Desktop estava fechado (`failed to connect to the docker API`) | Lote refeito com o Docker aberto | Nenhum: nenhum bug chegou a rodar |
| 5 | JacksonDatabind-26 não ranqueado | A linha do gabarito é `implements BeanProperty`, na declaração da classe (a correção acrescenta `java.io.Serializable`). A linha não tem código executável | C2 | 1 bug sem posição |
| 6 | JacksonDatabind-66 não ranqueado | A linha 316 (`_delegate.deserialize(...)`) lança uma exceção que o próprio método captura, e o JaCoCo não marca o bloco que termina numa exceção | C2 | 1 bug sem posição |
| 7 | JacksonDatabind-81 não ranqueado | Mesmo padrão do JacksonCore-2. O teste falha na serialização (`PropertyBuilder.buildWriter`), e a parte da correção nesse caminho só adiciona linhas. O gabarito fica com os três `if` alterados no refinamento de tipos da **desserialização**, que o teste não chega a executar | C2 | 1 bug sem posição |

Os problemas 1 a 3 foram pegos pelas verificações do `prepare-bug-java.py`: nenhum virou resultado errado em silêncio.

## 4. Como reproduzir

Pré-requisitos: **Docker Desktop aberto**, as duas imagens, volume `sfl-d4j-work`, clone em `experiments/sfl/repos/jackson-databind` (feito com `-c core.autocrlf=false`). Comandos no Git Bash. O lote de preparação leva horas: o computador não pode hibernar no meio.

**Inventário e triagem** (etapas 1 e 2):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/inventory && python collect-inventory-java.py --project JacksonDatabind --repo ../repos/jackson-databind
```

**Preparação** (etapas 4 e 5). A lista é a dos elegíveis:

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && for b in 8 9 12 18 22 24 26 27 31 33 34 37 38 41 45 52 53 54 55 63 64 66 67 68 73 81 82 83 87 93 96 108; do python prepare-bug-java.py --project JacksonDatabind --bug $b > ../logs/prepare-jacksondatabind-$b.txt 2>&1; echo "JacksonDatabind-$b: exit $?"; done
```

Esperado: `exit 0` em todos.

**Ranking, janelas e consolidação** (etapas 6 e 7):

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && for b in 8 9 12 18 22 24 26 27 31 33 34 37 38 41 45 52 53 54 55 63 64 66 67 68 73 81 82 83 87 93 96 108; do python run-bug-java.py --project JacksonDatabind --bug $b --jaguar-xml ../bugs/jacksondatabind-$b/maven-jaguar/jaguar2.xml --repo ../repos/jackson-databind > /dev/null 2>&1; echo "JacksonDatabind-$b: exit $?"; done; python consolidate-results-java.py --projects Csv Codec Jsoup Compress JacksonCore JacksonXml JacksonDatabind
```

Esperado: `exit 0` em todos, menos os bugs 26, 66 e 81, com `exit 2` (C2).

## 5. Os bugs

**Fora antes da triagem. Só linhas adicionadas (B2), 39 bugs (35%):** 1, 2, 4, 5, 7, 13, 19, 20, 21, 23, 29, 30, 32, 36, 39, 40, 42, 44, 47, 48, 49, 50, 51, 58, 59, 61, 62, 74, 78, 80, 84, 86, 88, 92, 94, 99, 104, 106 e 109.

**Os 71 candidatos.** Idade: dias entre a última modificação real do arquivo do gabarito e o commit com bug; com mais de um arquivo, vale o mais antigo. Gabarito: arquivos e número de linhas. F: testes que falham na execução com o Jaguar2. Datas em UTC.

| Bug | Commit com bug | Gabarito | Idade (dias) | F | Executados | Situação |
|---|---|---|---|---|---|---|
| 3 | 2014-06-03 | `StringArrayDeserializer` (2) | 96,8 | | | Fora (cabe na de 6) |
| 6 | 2014-10-03 | `StdDateFormat` (4) | 188,2 | | | Fora (cabe na de 9) |
| 8 | 2015-01-02 | `CreatorCollector` (1) | 9,1 | 1 | 1.327 | Analisado |
| 9 | 2015-01-19 | `StdKeySerializer` (1) | 26,2 | 1 | 1.329 | Analisado |
| 10 | 2015-02-17 | `AnyGetterWriter`, `BeanSerializerFactory` (3) | 120,7 | | | Fora (cabe na de 6) |
| 11 | 2015-02-27 | `TypeFactory` (2) | 99,9 | | | Fora (cabe na de 6) |
| 12 | 2015-02-17 | `MapDeserializer` (1) | 83,9 | 1 | 1.244 | Analisado |
| 14 | 2015-04-02 | `ObjectReader` (1) | 108,7 | | | Fora (cabe na de 6) |
| 15 | 2015-04-02 | 4 arquivos de serialização (8) | 104,6 | | | Fora (cabe na de 6) |
| 16 | 2015-04-27 | `AnnotationMap` (1) | 244,3 | | | Fora (cabe na de 9) |
| 17 | 2015-05-08 | `ObjectMapper` (1) | 191,7 | | | Fora (cabe na de 9) |
| 18 | 2015-05-21 | `MappingIterator` (16) | 0,3 | 3 | 1.411 | Analisado |
| 22 | 2015-06-25 | `BasicSerializerFactory`, `BeanSerializerFactory` (17) | 14,9 | 1 | 1.432 | Analisado |
| 24 | 2015-08-07 | `BaseSettings` (2) | 55,9 | 1 | 1.453 | Analisado |
| 25 | 2015-08-07 | 4 arquivos de desserialização (4) | 1.035,2 | | | Fora (só na completa) |
| 26 | 2015-08-14 | `BeanPropertyWriter` (1) | 48,9 | 1 | 1.455 | Não ranqueado (C2) |
| 27 | 2015-09-11 | `BeanDeserializer` (1) | 72,1 | 1 | 1.456 | Analisado |
| 28 | 2015-09-23 | `JsonNodeDeserializer` (4) | 121,7 | | | Fora (cabe na de 6) |
| 31 | 2015-10-28 | `TokenBuffer` (18) | 17,9 | 1 | 1.470 | Analisado |
| 33 | 2015-11-20 | `JacksonAnnotationIntrospector` (1) | 63,7 | 1 | 1.474 | Analisado |
| 34 | 2015-12-12 | `NumberSerializer` (1) | 2,8 | 1 | 1.508 | Analisado |
| 35 | 2015-12-08 | `AsWrapperTypeDeserializer` (4) | 355,3 | | | Fora (cabe na de 12) |
| 37 | 2016-01-16 | `SimpleType` (1) | 0,9 | 1 | 1.517 | Analisado |
| 38 | 2016-01-28 | `CollectionType`, `MapType`, `SimpleType` (4) | 0,0 | 3 | 1.521 | Analisado |
| 41 | 2016-02-02 | `TypeFactory` (2) | 4,2 | 1 | 1.526 | Analisado |
| 43 | 2016-03-07 | `ObjectIdValueProperty` (2) | 339,9 | | | Fora (cabe na de 12) |
| 45 | 2016-03-09 | `DateTimeSerializerBase` (1) | 37,7 | 1 | 1.532 | Analisado |
| 46 | 2016-04-05 | `ReferenceType` (1) | 341,8 | | | Fora (cabe na de 12) |
| 52 | 2016-06-22 | `BeanDeserializerBase` (1) | 0,0 | 1 | 1.611 | Analisado |
| 53 | 2016-06-28 | `TypeFactory` (21) | 75,2 | 1 | 1.554 | Analisado |
| 54 | 2016-07-13 | `PropertyBuilder` (2) | 24,1 | 1 | 1.614 | Analisado |
| 55 | 2016-08-12 | `StdKeySerializers` (1) | 0,0 | 1 | 1.559 | Analisado |
| 56 | 2016-08-16 | `FromStringDeserializer` (2) | 188,0 | | | Fora (cabe na de 9) |
| 57 | 2016-09-01 | `ObjectReader` (1) | 158,0 | | | Fora (cabe na de 6) |
| 60 | 2016-09-28 | `JsonValueSerializer` (1) | 160,0 | | | Fora (cabe na de 6) |
| 63 | 2016-10-05 | `JsonMappingException` (2) | 22,5 | 3 | 1.651 | Analisado |
| 64 | 2016-10-14 | `PropertyBuilder` (2) | 34,9 | 1 | 1.651 | Analisado |
| 66 | 2016-11-02 | `StdKeyDeserializer` (1) | 8,2 | 1 | 1.668 | Não ranqueado (C2) |
| 67 | 2016-11-03 | `BasicDeserializerFactory` (2) | 40,0 | 1 | 1.669 | Analisado |
| 68 | 2016-11-11 | `BeanDeserializerBase` (34) | 37,3 | 2 | 1.671 | Analisado |
| 69 | 2016-11-18 | `CreatorCollector` (6) | 201,1 | | | Fora (cabe na de 9) |
| 70 | 2017-01-09 | `BeanPropertyMap` (1) | 237,7 | | | Fora (cabe na de 9) |
| 71 | 2017-01-09 | `StdKeyDeserializer` (1) | 300,6 | | | Fora (cabe na de 12) |
| 72 | 2017-01-25 | `InnerClassProperty` (1) | 630,4 | | | Fora (só na completa) |
| 73 | 2017-01-26 | `POJOPropertiesCollector`, `POJOPropertyBuilder` (2) | 9,5 | 2 | 1.688 | Analisado |
| 75 | 2017-03-08 | `EnumSerializer` (5) | 290,5 | | | Fora (cabe na de 12) |
| 76 | 2017-03-26 | `BuilderBasedDeserializer` (21) | 257,1 | | | Fora (cabe na de 9) |
| 77 | 2017-04-13 | `BeanDeserializerFactory` (1) | 217,6 | | | Fora (cabe na de 9) |
| 79 | 2017-04-18 | `JacksonAnnotationIntrospector`, `BeanSerializerBase` (5) | 494,4 | | | Fora (só na completa) |
| 81 | 2017-04-28 | `JacksonAnnotationIntrospector` (3) | 9,3 | 1 | 1.977 | Não ranqueado (C2) |
| 82 | 2017-05-04 | `BeanDeserializerFactory` (1) | 7,7 | 1 | 1.721 | Analisado |
| 83 | 2017-05-19 | `FromStringDeserializer` (2) | 0,0 | 1 | 1.722 | Analisado |
| 85 | 2017-06-09 | `DateTimeSerializerBase` (11) | 401,0 | | | Fora (só na completa) |
| 87 | 2017-06-13 | `StdDateFormat` (7) | 2,0 | 1 | 1.726 | Analisado |
| 90 | 2017-10-19 | `ValueInstantiator` (1) | 379,0 | | | Fora (só na completa) |
| 91 | 2017-10-24 | `DeserializerCache` (1) | 383,5 | | | Fora (só na completa) |
| 93 | 2017-12-24 | `SubTypeValidator` (2) | 4,4 | 1 | 1.756 | Analisado |
| 95 | 2018-02-23 | `TypeFactory`, `TypeParser` (4) | 157,0 | | | Fora (cabe na de 6) |
| 96 | 2018-05-24 | `BasicDeserializerFactory` (1) | 19,9 | 1 | 2.127 | Analisado |
| 97 | 2018-05-25 | `POJONode` (1) | 764,7 | | | Fora (só na completa) |
| 98 | 2018-06-01 | `ExternalTypeHandler` (1) | 548,9 | | | Fora (só na completa) |
| 100 | 2018-08-15 | `TreeTraversingParser` (9) | 522,6 | | | Fora (só na completa) |
| 101 | 2018-08-16 | `BeanDeserializer` (1) | 146,7 | | | Fora (cabe na de 6) |
| 102 | 2018-08-29 | `DateTimeSerializerBase` (3) | 405,2 | | | Fora (só na completa) |
| 103 | 2018-08-31 | 15 arquivos (24) | 693,0 | | | Fora (só na completa) |
| 105 | 2018-11-23 | `JdkDeserializers` (1) | 1.783,6 | | | Fora (só na completa) |
| 107 | 2019-01-18 | `TypeDeserializerBase` (1) | 548,2 | | | Fora (só na completa) |
| 108 | 2019-01-23 | `ObjectReader` (1) | 0,0 | 1 | 2.148 | Analisado |
| 110 | 2019-03-01 | `JavaUtilCollectionsDeserializers` (1) | 407,9 | | | Fora (só na completa) |
| 111 | 2019-04-16 | 7 arquivos de propriedades (9) | 802,1 | | | Fora (só na completa) |
| 112 | 2019-05-08 | `StringCollectionDeserializer` (1) | 822,9 | | | Fora (só na completa) |

Nos 32 elegíveis, a idade tem mediana de 12,2 dias, com máximo de 83,9; 7 têm menos de 1 dia. Os 39 não elegíveis têm idade de 96,8 dias ou mais.

**Os elegíveis rareiam com o tempo.** Até o bug 55 (2016-08), 19 dos 32 candidatos são elegíveis (59%); do 56 ao 96, 12 de 27 (44%). Do bug 97 em diante (2018-05 a 2019-05), só 1 dos 12 é (o 108), e 10 deles só cabem na execução completa. A partir de 2018, as correções caem em arquivos que estavam parados havia mais de um ano.

**Idade 0,0 tem causas diferentes.** No JacksonDatabind-38, 52, 55 e 83, o próprio commit com bug modificou o arquivo do gabarito. No 108, a última modificação veio 31 minutos antes; no 18 (0,3), quase 7 horas antes; no 37 (0,9), quase 23 horas antes.

**História reescrita (A5):** não se aplica. Só 8 dos 14.314 commits têm data de autor mais de 30 dias antes da data de commit: 6 de uma mesma série de 2014-01 (31 a 32 dias, implementação de referências adiantadas) e 2 *backports* de 2020, depois de todos os bugs.

## 6. Resultados

### Posição do bug por janela (Ochiai, posição média)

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

(Em negrito, as janelas em que a posição muda.)

### Efeito por janela (soma dos 29 bugs, 49.400 linhas na execução completa)

| Janela | Linhas mantidas | Sobem (as três fórmulas) |
|---|---|---|
| 12 meses | 92,1% | 11 |
| 9 meses | 86,9% | 12 |
| 6 meses | 75,8% | 14 |
| 3 meses | 59,9% | 17 |

Na janela de 3 meses, a fração de linhas mantidas por bug vai de 4% (JacksonDatabind-12) a 100% (JacksonDatabind-31, o único em que a janela não remove nada), com mediana de 69%. Com o Ochiai, sobem 16 bugs na regra de empate otimista e 17 na média e na pessimista.

### Execução completa × 3 meses (posição média)

| | Ochiai, completa | Ochiai, 3 m | Tarantula, completa | Tarantula, 3 m | Jaccard, completa | Jaccard, 3 m |
|---|---|---|---|---|---|---|
| Posição mediana | 17,5 | 14 | 17,5 | 14 | 17,5 | 14 |
| Top-1 | 1 | 1 | 2 | 2 | 1 | 1 |
| Top-5 | 6 | 8 | 6 | 8 | 6 | 8 |
| Top-10 | 12 | 14 | 12 | 14 | 12 | 14 |
| Top-20 | 15 | 15 | 15 | 15 | 15 | 15 |
| Top-30 | 17 | 19 | 17 | 19 | 17 | 19 |
| EXAM mediano | 1,6% | 1,6% | 1,7% | 1,6% | 1,7% | 1,6% |
| EXAM médio | 6,7% | 3,5% | 6,8% | 3,6% | 6,8% | 3,6% |

O EXAM é baixo porque os rankings são grandes (é o denominador): não dá para comparar com o de outros projetos.

### Fórmulas

As fórmulas dão posições diferentes em 5 bugs, todos com F ≥ 2. Nos bugs 38 e 68, o Tarantula fica à frente; nos outros 3, o Ochiai fica igual ou melhor.

| Bug | F | Ochiai | Tarantula | Jaccard |
|---|---|---|---|---|
| 18 | 3 | 73 → 33 | 75 → 34,5 | 73 → 33 |
| 38 | 3 | 4,5 | 2,5 | 4,5 |
| 63 | 3 | 43 → 41 | 68 → 65 | 67 → 64 |
| 68 | 2 | 2 | 1 | 2 |
| 73 | 2 | 2.023 → 782 | 2.090 → 803 | 2.090 → 803 |

(Completa → 3 meses; um só valor quando a janela não muda a posição.) F nos 29 analisados: 24 bugs com 1 teste, 2 com 2 e 3 com 3. Todos os bugs com F ≥ 2 têm alguma diferença entre as fórmulas.

### Sensibilidade à exclusão de testes

Não se aplica: nenhuma exclusão de teste.

## 7. Leitura

**O que sai na janela de 3 meses (bugs que sobem):**

| Bug | O que mais sai | Linhas que saem |
|---|---|---|
| JacksonDatabind-8 | `OptionalHandlerFactory` (28), `BasicClassIntrospector` (20), `AnnotationMap` (14) | 136 de 1.062 |
| JacksonDatabind-12 | `BasicDeserializerFactory` (200), `POJOPropertiesCollector` (197), `AnnotatedClass` (177) | 2.005 de 2.097 |
| JacksonDatabind-18 | `JsonMappingException` (49), `StdValueInstantiator` (34), `BasicClassIntrospector` (28) | 302 de 1.747 |
| JacksonDatabind-22 | `SimpleModule` (38), `SerializerCache` (32), `SimpleSerializers` (27) | 251 de 1.022 |
| JacksonDatabind-27 | `POJOPropertiesCollector` (189), `AnnotatedClass` (153), `BasicBeanDescription` (73) | 854 de 2.781 |
| JacksonDatabind-33 | `BeanSerializerFactory` (83), `SerializerCache` (29), `BasicBeanDescription` (27) | 464 de 951 |
| JacksonDatabind-34 | `MemberKey` (22), `BeanSerializerBuilder` (20), `SerializerCache` (19) | 140 de 1.767 |
| JacksonDatabind-37 | `SettableBeanProperty` (43), `DeserializationConfig` (28), `BeanDeserializerBuilder` (26) | 302 de 2.693 |
| JacksonDatabind-52 | `SettableBeanProperty` (46), `TypeBindings` (39), `AnnotationMap` (33) | 317 de 2.632 |
| JacksonDatabind-53 | `POJOPropertiesCollector` (206), `POJOPropertyBuilder` (184), `ClassUtil` (121) | 1.420 de 2.741 |
| JacksonDatabind-63 | `AnnotatedClass` (184), `BeanSerializerBase` (76), `BeanPropertyMap` (62) | 954 de 3.191 |
| JacksonDatabind-67 | `AnnotatedClass` (168), `TypeBindings` (52), `CreatorCollector` (40) | 716 de 1.884 |
| JacksonDatabind-73 | `BeanDeserializerFactory` (135), `JacksonAnnotationIntrospector` (132), `BasicBeanDescription` (81) | 1.587 de 2.770 |
| JacksonDatabind-82 | `POJOPropertiesCollector` (204), `BeanSerializerFactory` (143), `SerializerProvider` (76) | 1.571 de 2.741 |
| JacksonDatabind-83 | `POJOPropertiesCollector` (176), `DeserializerCache` (59), `DeserializationContext` (45) | 914 de 1.572 |
| JacksonDatabind-87 | `ObjectReader` (67), `DeserializerCache` (54), `DeserializationContext` (29) | 401 de 585 |
| JacksonDatabind-96 | `POJOPropertyBuilder` (246), `BeanDeserializerFactory` (93), `AnnotatedCreatorCollector` (82) | 1.068 de 1.761 |

**Por que o efeito é o maior até aqui.** O databind é grande, e cada teste passa por muitos arquivos de infraestrutura (introspecção de anotações, coleta de propriedades, fábricas de serializadores). Esses arquivos aparecem em quase todo ranking, com notas altas, e mudam em ritmos diferentes. Quando estão parados, a janela os remove em bloco: `POJOPropertiesCollector` e `AnnotatedClass` saem de vários bugs com quase 200 linhas cada.

**O efeito aparece em janelas diferentes.** Em 11 dos 17 bugs que sobem, a posição já muda na janela de 12 meses (12, 18, 22, 33, 34, 52, 53, 67, 73, 83 e 96), e na maioria continua subindo nas janelas menores. O 87 começa a subir na de 9 meses; o 37 e o 82, na de 6; o 8, o 27 e o 63, só na de 3. É diferente do Compress, em que o efeito ficava quase todo na janela de 3 meses.

**O ganho não é proporcional às linhas removidas.** O JacksonDatabind-12 perde 96% do ranking (2.005 linhas) e sobe de 214º para 36º. O JacksonDatabind-93 perde 84% (1.946 linhas) e o JacksonDatabind-55, 90% (1.243), sem mudar de posição: as linhas removidas estavam todas atrás do defeito. O JacksonDatabind-8 perde 13% e cai pela metade, de 8º para 4º.

**JacksonDatabind-73: o defeito sai do fundo do ranking.** Na execução completa, ele está em 2.023º de 2.770 (EXAM 73%); na janela de 3 meses, em 782º. Ainda é uma posição ruim para quem inspeciona: a janela melhora muito o EXAM sem tornar o defeito fácil de achar.

**Comentários contam como modificação real (A4).** Nenhum elegível depende só de commits de comentário: em todos, pelo menos uma modificação do arquivo do gabarito na janela de 3 meses altera código (mesma verificação do JacksonCore, com o diff contra o primeiro pai e ignorando espaços). O efeito da regra A4 nos arquivos que **saem** das janelas não foi conferido bug a bug.

Isso é observação sobre um projeto: a comparação com os demais fica para a análise conjunta.

## 8. Limitações específicas

- **Só linhas adicionadas (B2):** 39 dos 110 bugs (35%).
- **Gabarito com linhas acessórias (JacksonDatabind-81):** como no JacksonCore-2, a parte da correção pela qual o teste passa só adiciona linhas (seção 3, item 7).
- **Limitações do JaCoCo:** JacksonDatabind-26 (linha de declaração de classe) e 66 (bloco que termina em exceção), seção 3.
- **Bibliotecas trocadas na execução com o Jaguar2 (bugs 8, 9 e 12):** `cglib-nodep` e `groovy-all` no lugar de `cglib` e `groovy`, nas mesmas versões. O espectro vem dessas bibliotecas, e não das originais; os totais de testes e de falhas coincidem com a referência.
- **Pai trocado nos bugs 96 e 108:** o build usa o `jackson-base` publicado mais próximo, com as versões de bibliotecas do Defects4J. Plugins e configurações do pai podem diferir, sem efeito nos testes executados nem nas falhas.
- **Maven em vez do processo padronizado do Defects4J:** verificado em cada bug (mesmos testes e mesmas falhas).
- **Peso nos totais:** os rankings do databind somam 49.400 linhas, mais que os outros seis projetos juntos. Na análise conjunta, a fração de linhas mantidas passa a refletir principalmente o databind.
- **Idade baixa do gabarito:** 7 dos 32 elegíveis têm menos de 1 dia. A escolha do commit com bug pelo benchmark pode favorecer a H1. A discutir com o orientador.

## 9. Arquivos

| O quê | Onde (em `experiments/sfl/`) |
|---|---|
| Entradas do inventário | `inventory/jacksondatabind-query.csv`, `jacksondatabind-git.csv`, `patches/JacksonDatabind/` |
| Inventário, histórico e triagem | `inventory/jacksondatabind-inventory.csv`, `jacksondatabind-file-history.csv`, `jacksondatabind-triage.csv` |
| Scripts | `inventory/collect-inventory-java.py`, `build-bug-inventory.py`; `tool/prepare-bug-java.py`, `run-bug-java.py`, `consolidate-results-java.py` |
| Preparação por bug | `bugs/jacksondatabind-<n>/` (`prepare-summary.json`, `logs/`, `maven/`, `maven-baseline-reports/`, `maven-jaguar/`) |
| Log do lote | `logs/prepare-jacksondatabind-<n>.txt` |
| Resultado por bug | `results/jacksondatabind-<n>-results.csv`, `-ranking.csv`, `-status.json` |
| Tabelas consolidadas | `results/java-bugs.csv`, `java-results.csv` |
