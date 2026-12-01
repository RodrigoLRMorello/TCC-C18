# Projeto JacksonXml (jackson-dataformat-xml): SFL com janelas temporais (Java)

Documento do projeto, escrito em 2026-11-10 a partir das tabelas consolidadas (`results/java-*.csv`), no formato dos outros projetos, porém mais curto: o projeto tem 6 bugs no Defects4J, e só um chega à análise. As regras citadas (A, B, C) estão em `sfl-experiment-rules-pt-br.md`.

## 1. Resumo

| | |
|---|---|
| Bugs no Defects4J v3.0.1 | 6 |
| Só linhas adicionadas (B2) | 1 (JacksonXml-6) |
| Com gabarito (candidatos) | 5 |
| Elegíveis (gabarito na janela de 3 meses) | 1 (20%) |
| **Analisados** | **1** (JacksonXml-1) |
| Testes executados | 138 (F=3, P=135) |
| Testes excluídos por nós | Nenhum |
| Tempo de preparação | 61 s |

**O projeto conta sobretudo para a H1:** 1 dos 5 candidatos é elegível, a menor fração entre os projetos Java até aqui (Codec: 44%). Na H2, o único bug já está no topo do ranking, e a janela não muda a posição.

**Por que o projeto foi mantido.** Ele faz parte do escopo fixado antes dos resultados (os 9 projetos Maven em todos os bugs). Tirá-lo por ter poucos elegíveis seria um critério de exclusão tirado do próprio resultado da H1.

## 2. Configuração

Vale tudo o que está em `csv-project-pt-br.md` e `codec-project-pt-br.md` (seção 2). O JacksonXml não precisou de nenhum ajuste novo no `prepare-bug-java.py`:

| Item | Valor |
|---|---|
| Projeto-pai | `jackson-parent` 2.7 |
| Java | 1.7 (do `maven-build.xml` do Defects4J; o pom guarda o nível numa propriedade, e a coluna `java_pom` fica vazia) |
| JUnit | 4.12 |
| Arquivo gerado | `PackageVersion.java`, posto de lado como no JacksonCore |
| Exclusões e `PROJECT_ALIGNMENT` | Nenhuma |
| Pasta das fontes | `src/main/java` |
| Clone do histórico | `repos/jackson-dataformat-xml` |

## 3. Problemas encontrados

Nenhum. A preparação passou na primeira tentativa, com as verificações de sempre: mesmos testes e mesmas falhas no Defects4J e no Maven, e totais do Jaguar2 iguais aos do Maven.

## 4. Como reproduzir

Pré-requisitos: Docker aberto, as duas imagens, volume `sfl-d4j-work`, clone em `experiments/sfl/repos/jackson-dataformat-xml` (feito com `-c core.autocrlf=false`). Comandos no Git Bash.

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/inventory && python collect-inventory-java.py --project JacksonXml --repo ../repos/jackson-dataformat-xml
```

```bash
cd /c/Users/rodmo/Documents/TCC/experiments/sfl/tool && python prepare-bug-java.py --project JacksonXml --bug 1 > ../logs/prepare-jacksonxml-1.txt 2>&1; echo "prepare: exit $?" && python run-bug-java.py --project JacksonXml --bug 1 --jaguar-xml ../bugs/jacksonxml-1/maven-jaguar/jaguar2.xml --repo ../repos/jackson-dataformat-xml > /dev/null 2>&1; echo "run: exit $?"; python consolidate-results-java.py --projects Csv Codec Jsoup Compress JacksonCore JacksonXml
```

Esperado: `exit 0` nas duas etapas.

## 5. Os bugs

Idade: dias entre a última modificação real do arquivo do gabarito e o commit com bug. Datas em UTC.

| Bug | Commit com bug | Gabarito | Idade (dias) | Menor janela | Situação |
|---|---|---|---|---|---|
| 1 | 2016-01-07 | `FromXmlParser` (4) | 13,9 | 3 meses | Analisado |
| 2 | 2016-06-10 | `XmlTokenStream` (1) | 169,0 | 6 meses | Fora |
| 3 | 2016-08-18 | `FromXmlParser` (2) | 118,8 | 6 meses | Fora |
| 4 | 2016-11-15 | `XmlSerializerProvider` (1) | 170,2 | 6 meses | Fora |
| 5 | 2018-05-21 | `XmlSerializerProvider` (1) | 307,8 | 12 meses | Fora |
| 6 | 2018-12-06 | | | | Só linhas adicionadas (B2) |

Três dos 4 não elegíveis cabem na janela de 6 meses (119 a 170 dias).

**Comentários (A4):** a última modificação de `FromXmlParser.java` antes do JacksonXml-1 (`98d8c277`, 2015-12-24) altera código, e não só comentários.

**História reescrita (A5):** não se aplica. Nenhum dos 3.141 commits do clone tem data de autor mais de 30 dias antes da data de commit; 22 têm as duas datas diferentes.

## 6. Resultados

| Janela | Linhas no ranking | Posição (otimista / média / pessimista) | EXAM (média) |
|---|---|---|---|
| Completa | 395 | 1 / 2,5 / 4 | 0,6% |
| 12 meses | 295 | igual | igual |
| 9 meses | 264 | igual | igual |
| 6 meses | 234 | igual | igual |
| 3 meses | 206 (52%) | igual | igual |

As três fórmulas dão a mesma posição. O bug tem F=3, mas as 4 linhas do gabarito (550 a 553) são executadas pelos mesmos 2 testes que falham e por nenhum que passa.

**O topo do ranking é só o gabarito.** As 4 primeiras linhas, empatadas, são exatamente as 4 linhas do defeito; nenhuma outra tem a mesma nota. A posição média 2,5 vem da regra de empate (C5), que divide o empate mesmo quando todas as linhas empatadas são do gabarito. Quem inspeciona o ranking encontra o defeito na primeira linha. **Ponto para a escolha da regra de empate com o orientador.**

**O que sai na janela de 3 meses:** 189 das 395 linhas, de 10 arquivos parados havia mais de 3 meses. Os maiores são `XmlBeanDeserializerModifier` (35 linhas, última modificação em 2013-08), `WrapperHandlingDeserializer` (31), `XmlFactory` (30) e `JacksonXmlAnnotationIntrospector` (28). Os dois arquivos com mais linhas, `FromXmlParser` (97) e `XmlTokenStream` (88), foram modificados duas semanas antes do bug e ficam em todas as janelas.

## 7. Leitura

É o padrão já visto no JacksonCore-14 e 20: a janela corta quase metade do ranking, mas o defeito já estava no topo, então não há o que ganhar em posição. Para a H2, o projeto acrescenta um bug que não muda de posição.

## 8. Limitações específicas

- **Um único bug analisado:** o projeto não sustenta nenhuma leitura própria na H2.
- **Bug do benchmark com só linhas adicionadas (B2):** 1 dos 6.
- **Maven em vez do processo padronizado do Defects4J:** verificado (mesmos 138 testes e mesmas 3 falhas).

## 9. Arquivos

| O quê | Onde (em `experiments/sfl/`) |
|---|---|
| Entradas do inventário | `inventory/jacksonxml-query.csv`, `jacksonxml-git.csv`, `patches/JacksonXml/` |
| Inventário, histórico e triagem | `inventory/jacksonxml-inventory.csv`, `jacksonxml-file-history.csv`, `jacksonxml-triage.csv` |
| Preparação | `bugs/jacksonxml-1/` |
| Log | `logs/prepare-jacksonxml-1.txt` |
| Resultado | `results/jacksonxml-1-results.csv`, `-ranking.csv`, `-status.json` |
| Tabelas consolidadas | `results/java-bugs.csv`, `java-results.csv` |
