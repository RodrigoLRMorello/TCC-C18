# Regras do experimento: SFL com janelas temporais (Java, versão 1)

Etapa 0 do plano da frente de SFL (Java). Regras fechadas em 2026-10-25 por Rodrigo; a granularidade por arquivo foi validada com o grupo. Este documento é a referência para as etapas seguintes (inventário, triagem, piloto, execução) e base para a seção de metodologia.

A seção 9 lista o que precisa ser adaptado para o lado Python (BugsInPy).

## 1. Objetivo e fluxo

**Pergunta:** restringir o ranking de SFL às partes do código modificadas recentemente (janelas de 3, 6, 9 e 12 meses) melhora a posição do defeito?

Fluxo por bug:

1. Rodar o SFL (Jaguar2) com a **suíte completa** de testes na versão buggy → **ranking completo**.
2. Construir as janelas **para trás a partir do commit buggy** (a âncora).
3. Para cada janela, manter no ranking **só as linhas dos arquivos modificados dentro da janela**. As demais saem.
4. Calcular a **nova posição do bug** em cada janela e registrar.

As notas não mudam entre janelas: a janela só remove linhas que competem com o bug. Por isso o bug só pode subir, ou sair da lista. O ganho medido é de **esforço de inspeção** (quantas linhas ler), não de tempo de execução, porque o SFL roda inteiro de qualquer forma.

## 2. Escopo (Java)

| Item | Decisão |
|---|---|
| Benchmark | Defects4J v3.0.1 (imagem `defects4j:3.0.1`, tag `6d54320`) |
| Ferramenta de SFL | Jaguar2 **0.0.2** (versão publicada, Maven Central), via listener do surefire |
| Projetos | Só bugs cujo checkout tem `pom.xml` (Maven 2+). Candidatos 100% Maven: Csv 16, Codec 18, Jsoup 93 (fila do grupo), Compress 47, Gson 18, JacksonCore 26, JacksonDatabind 110, JacksonXml 6, Time 26 |
| Ambiente Maven | `maven:3.9.16-eclipse-temurin-11` (Java 11), `TZ=America/Los_Angeles` |
| Via reserva | Jaguar2 por linha de comando (`JaguarTestRunner`, commit `c5465a4`, não publicado), só para projetos sem Maven |
| Validação da via Maven (Csv-1) | Mesmos testes do `defects4j test` (54 casos, 1 falha); espectro idêntico em 115 de 125 linhas à via linha de comando; mesma posição do bug |

**Redução de escopo** (decidida em 2026-11-15): o **Time fica fora do estudo**, na H1 e na H2, por prazo. O escopo analisado passa a ser os outros 8 projetos, com 334 dos 360 bugs (93%). A decisão foi tomada **antes de qualquer resultado do Time**: o projeto não teve clone, inventário nem triagem. Por isso o motivo não depende do comportamento dele, e a exclusão não enviesa a H1 nem a H2. A comunicar ao orientador, porque o escopo de 9 projetos foi combinado com ele.

**Regra de uso:** todos os bugs usam a mesma via. O espectro depende levemente do executor dos testes (no Csv-1, 10 linhas diferiram por um teste entre as duas vias), então misturar vias tornaria os bugs incomparáveis.

**Bug que o Maven não reproduz** (acrescentada em 2026-11-09): quando o Maven não executa os mesmos testes do Defects4J ou não falha nos mesmos, e a diferença não vem de um ajuste que o Defects4J faz no próprio build (exclusões de teste, versões de biblioteca, codificação, arquivos gerados), o bug é **excluído**, com o motivo registrado (status `excluido (execucao)`). Caso conhecido: JacksonCore-25. O teste que revela o bug falha sozinho e no Defects4J, mas passa na suíte completa do Maven, porque o Jackson reaproveita buffers entre testes da mesma JVM e a ordem dos testes muda o caminho do código. O surefire não permite reproduzir a ordem do Defects4J, e escolher uma ordem até o teste falhar seria arbitrário. Equivale ao tornado-3 no Python.

## 3. Bloco A: tempo (âncora e janelas)

| # | Regra | Decisão | Por quê |
|---|---|---|---|
| A1 | Âncora | Data do **commit buggy original** (`revision.id.buggy` do Defects4J), usando a **data do commit** (committer date), em **UTC** | É o "commit mais recente" do bug. A data do commit é quando a mudança entrou no repositório; a do autor pode ser meses antes (20% dos commits do tornado têm as duas diferentes, 87 por mais de 30 dias) |
| A2 | Janelas | 3, 6, 9 e 12 **meses de calendário** para trás da âncora, mais a **completa**. Limites incluídos. Se o dia não existir no mês de destino, usar o último dia do mês (31/05 − 3 meses = 28 ou 29/02) | "3 meses" na monografia significa meses de verdade |
| A3 | Histórico usado | **`git log --first-parent`** até a âncora, seguindo renomeações de arquivo | A data que vale é a da entrada do código na linha principal, e não a do commit dentro de um branch (experimentos 3 e 4: no tornado, um commit de PR de 13/05 só entrou em 22/06) |
| A4 | "Modificação real" de um arquivo | **Conta:** qualquer mudança de conteúdo, inclusive comentários e Javadoc. **Não conta:** mudança só de permissão, só de espaços/indentação, e arquivo apenas movido ou renomeado sem edição | Comentários contam por simplicidade (separar comentário de código exige analisar Java), registrado como limitação. Movimentos não contam: no Csv, o commit `c9aeca5c` ("Moved the directories to match the Maven layout", 09/11/2011) faria todos os arquivos parecerem modificados |

**A5, histórico reescrito** (acrescentada em 2026-11-09): um bug cujo commit com bug cai num dia em que a história do projeto foi reescrita é **excluído**, com o motivo registrado. Nesses commits, a data do commit não indica quando o código entrou no projeto, e as janelas perdem o sentido. Caso conhecido: Jsoup, 2011-07-02, com 433 commits de autores entre 2009-12 e 2011-07 e a mesma data de commit. Nos 8 repositórios analisados, só o Jsoup apresenta isso.

**Janelas do Csv-1** (âncora `0833f45b`, 27/03/2012 00:42:22 UTC):

| Janela | Início (UTC) | Fim (UTC) |
|---|---|---|
| 3 meses | 27/12/2011 00:42:22 | 27/03/2012 00:42:22 |
| 6 meses | 27/09/2011 00:42:22 | 27/03/2012 00:42:22 |
| 9 meses | 27/06/2011 00:42:22 | 27/03/2012 00:42:22 |
| 12 meses | 27/03/2011 00:42:22 | 27/03/2012 00:42:22 |
| Completa | início do projeto | 27/03/2012 00:42:22 |

## 4. Bloco B: o bug

| # | Regra | Decisão | Por quê |
|---|---|---|---|
| B1 | Gabarito | **Por linha:** linhas de código de produção removidas ou alteradas pelo patch, do lado buggy. Os **arquivos do gabarito** são os arquivos dessas linhas | O filtro é por arquivo, mas o ranking do Jaguar2 é por linha: a posição do bug precisa da linha exata |
| B2 | Bug só com linhas adicionadas | **Excluído**, com motivo registrado | O defeito é uma ausência: não existe linha na versão buggy para ranquear |
| B3 | Data do bug | O arquivo do gabarito teve modificação real **entre o início da janela e a âncora**, no histórico até o commit buggy original | As mudanças que o Defects4J faz para isolar o bug e o commit da correção (posterior à âncora) não fazem parte do passado do bug |
| B4 | Bug em vários arquivos | **Estrita:** elegível só se **todos** os arquivos do gabarito estiverem na janela de 3 meses | Leitura literal da regra do professor: todo o trecho com o bug deve estar em todas as janelas |
| B5 | Elegibilidade (regra do professor) | Os arquivos do gabarito têm modificação real na janela de **3 meses** | As janelas são aninhadas (3 ⊂ 6 ⊂ 9 ⊂ 12): estar na de 3 meses equivale a estar em todas |

Bugs não elegíveis **não são apagados**: ficam na tabela de bugs com o motivo. A proporção de bugs elegíveis é um resultado para a H1 (o código com defeito costuma ser recente?).

## 5. Bloco C: ranking e métricas

| # | Regra | Decisão | Por quê |
|---|---|---|---|
| C1 | Posição do bug | A da linha do gabarito **mais bem colocada** | O desenvolvedor lê de cima para baixo e encontra o bug na primeira linha defeituosa |
| C2 | Gabarito sem nota | Se nenhuma linha do gabarito tem nota > 0 (o teste que falha não a executa), registrar **"não ranqueado"** e tirar da análise da H2 | É falha da técnica de SFL, não da janela |
| C3 | Arquivo de cada linha | Contagens do `jaguar2.csv` (por classe); arquivo = pasta das fontes do Defects4J (`defects4j export -p dir.src.classes`) + pacote + classe externa `.java`, conferido contra os arquivos-fonte listados no `jaguar2.xml`. **Uma linha compartilhada por duas classes vira duas entradas no ranking** (uma por classe, como o Jaguar2 ranqueia); o gabarito acerta qualquer uma delas | Classes internas e anônimas (`CSVParser$1`) estão no arquivo da classe externa. As contagens do XML **não** são usadas: ele soma as classes que compartilham uma linha (Csv-16, `CSVParser.java:523`: cef 2 com um único teste falhando) |
| C4 | Fórmulas | **Ochiai, Tarantula e Jaccard**, recalculadas a partir de cef, cnf, cep e cnp com precisão total, arredondadas em **12 casas** antes de comparar | O Jaguar2 só imprime o Ochiai, com 6 casas; arredondar cria empates falsos. As 12 casas evitam diferenças só de ponto flutuante |
| C5 | Empates | Três posições por bug: **otimista** (melhor do grupo empatado), **média** e **pessimista** (pior do grupo) | A regra muda o resultado; a principal será escolhida com o orientador |
| C6 | Denominador do EXAM | **Número de linhas do ranking completo** (linhas com nota > 0), o mesmo em todas as janelas | Vem direto do Jaguar2 e é a lista que o desenvolvedor percorreria. Denominador fixo: o EXAM só melhora se o bug subir. Não é comparável com artigos que dividem pelo programa inteiro (limitação) |
| C7 | Top-n | Top-5, 10, 20 e 30, para cada uma das três posições | Derivado das posições (posição ≤ n) |

Fórmulas (F = total de testes que falham, P = total que passam):

```
Ochiai    = cef / sqrt(F × (cef + cep))
Tarantula = (cef / F) / ((cef / F) + (cep / P))
Jaccard   = cef / (F + cep)
EXAM      = posição do bug / linhas do ranking completo
```

Com um único teste falhando, toda linha suspeita tem cef = 1 e cnf = 0. As três fórmulas ficam funções só do cep e dão **a mesma ordem**. Comparar fórmulas só é informativo em bugs com 2 ou mais testes falhando.

## 6. Registro dos resultados

Dois arquivos CSV.

**Tabela de bugs** (uma linha por bug candidato) → H1:

| Coluna | Conteúdo |
|---|---|
| projeto, bug | Ex.: `Csv`, `1` |
| commit_buggy | `revision.id.buggy` |
| data_ancora | Data do commit buggy (UTC) |
| n_testes_falhando | Testes que disparam o bug (`tests.trigger`) |
| arquivos_gabarito, linhas_gabarito | Ex.: `ExtendedBufferedReader.java`, `58` |
| ultima_modificacao | Por arquivo do gabarito: data da última modificação real até a âncora |
| elegivel | sim / não |
| motivo | Ex.: "arquivo fora da janela de 3 meses", "só linhas adicionadas", "não ranqueado", "build falhou" |

**Tabela de resultados** (uma linha por bug elegível × janela × fórmula) → H2:

| Coluna | Conteúdo |
|---|---|
| projeto, bug | |
| janela | completa, 12, 9, 6, 3 |
| formula | ochiai, tarantula, jaccard |
| linhas_no_ranking | Tamanho da lista nessa janela |
| posicao_otimista, posicao_media, posicao_pessimista | C5 |
| exam_otimista, exam_media, exam_pessimista | C6 |

O Top-n sai das colunas de posição.

## 7. Exemplo: Csv-1

**Elegibilidade.** Gabarito: `ExtendedBufferedReader.java`, linha 58. Commits da linha principal que tocaram o arquivo até a âncora:

| Commit | Data | Mudança | Janela |
|---|---|---|---|
| `16278171` | 17/03/2012 | Javadoc (+12) | 3 meses |
| `8033a710` | 14/03/2012 | Renomeia variáveis (+8 / −8) | 3 meses |
| `afc831bc` | 12/03/2012 | Otimização (+42 / −130) | 3 meses |
| `660f37a2` | 07/03/2012 | `@Override` + Javadoc | 3 meses |
| `516b82b4` | 06/03/2012 | Métodos package-private | 3 meses |
| `e6e80741` | 09/11/2011 | Remove um construtor | 6 meses |
| `c9aeca5c` | 09/11/2011 | Só move pastas (não conta, A4) | — |

→ **Elegível** (o arquivo teve modificação real na janela de 3 meses).

**Ranking completo (Jaguar2, Ochiai).** 125 linhas com nota > 0; linha 58 com cef 1, cep 32, Ochiai 0,174; 102 linhas acima e 5 empatadas.

| Regra | Posição | EXAM (÷ 125) |
|---|---|---|
| Otimista | 103 | 82,4% |
| Média | 105 | 84,0% |
| Pessimista | 107 | 85,6% |

As posições por janela serão calculadas no piloto (Etapa 3).

## 8. Limitações registradas

- **Granularidade por arquivo:** um arquivo modificado mantém todas as suas linhas, inclusive as antigas. O filtro é mais grosso que um filtro por linha.
- **Comentários contam** como modificação real (A4).
- **Versão isolada do Defects4J:** a versão buggy executada não é um commit do histórico (é o commit corrigido com só a correção desfeita). As janelas usam o histórico real até o commit buggy original.
- **Executor dos testes:** o espectro varia levemente com o executor (Maven × linha de comando no Csv-1). Usamos uma via só.
- **Inicialização de classes:** código executado uma única vez por execução (inicialização estática) é atribuído ao teste que estava rodando naquele momento.
- **EXAM:** calculado sobre as linhas com nota > 0, não sobre o programa inteiro (C6).
- **Bug com um teste falhando:** as três fórmulas dão a mesma ordem.
- **Testes dependentes da ordem:** o resultado de um teste pode depender dos testes que rodaram antes na mesma JVM (JacksonCore-25). O bug é excluído quando o teste que o revela muda de resultado; nos demais testes, a ordem do surefire pode deixar o espectro levemente diferente do que o Defects4J produziria.

## 9. Notas para adaptar ao Python (BugsInPy)

Regras que valem igual: A1–A4, B1–B5, C1, C2, C4–C7 e o formato da seção 6. Pontos que mudam:

| Tema | Java (Defects4J) | Python (BugsInPy): o que considerar |
|---|---|---|
| Âncora | `revision.id.buggy`; a versão executada é isolada (não é um commit) | `buggy_commit_id` do `bug.info`. A versão executada **é** esse commit (com o arquivo de teste do commit corrigido), então âncora e código coincidem |
| Gabarito | Patch do Defects4J (`patches/<id>.src.patch`) ou diff entre buggy e fixed | `bug_patch.txt` (direção buggy → fixed, linhas `-`). Só arquivos de produção |
| Espectro | Contagens prontas no `jaguar2.csv` | Plano B (pytest-cov com contexto por teste) precisa produzir as **mesmas quatro contagens** por linha. Decisões já propostas no thefuck-1: juntar as fases setup/run/teardown, ignorar o contexto vazio, agrupar linhas de continuação na primeira linha do comando |
| Unidade do ranking | Linha (JaCoCo) | Comando ("statement") agrupado pela primeira linha. O gabarito deve usar a mesma numeração |
| Arquivo de cada linha | Via `jaguar2.xml` + pasta das fontes | O coverage.py já dá o caminho do arquivo. Excluir pastas de teste |
| Testes quebrados pelo ambiente | O Defects4J já remove | Regra de exclusão proposta no thefuck-1 (falha também no fixed, não é o teste do bug, não executa o arquivo do bug, poucos), registrada por bug |
| Denominador do EXAM (C6) | Linhas com nota > 0 do Jaguar2 | Para ficar igual: comandos com cef > 0 na execução completa (o plano B calcula todos; filtrar pelo mesmo critério) |
| Executor fixo | Maven/surefire em todos os bugs | pytest em todos (já proposto), com versões fixas por bug |
| `--first-parent` | Commons-csv de 2012 tem histórico linear | Projetos do GitHub (tornado, thefuck…) têm merges de PR: a regra A3 faz diferença |

## 10. Pendências

- Escolher com o orientador a regra de empate principal (C5).
- Próxima etapa: **Etapa 1 (inventário)** e **Etapa 2 (triagem de elegibilidade)**, começando por Csv, Codec e Jsoup.
