# Ferramenta de SFL (Python, plano B)

Etapa 3a do plano da frente de SFL em Python. Transforma a cobertura por caso de teste num ranking de comandos suspeitos e mede a posição do bug na execução completa e em cada janela temporal (3, 6, 9 e 12 meses), seguindo `docs/sfl-experiment-rules-python-pt-br.md` (regras P) e `docs/sfl-experiment-rules-pt-br.md` (regras A, B e C, comuns com o Java).

Só usa a biblioteca padrão do Python (3.8 ou mais novo) e o `git`. O pandas é usado apenas num teste opcional.

## Fluxo

```
contêiner do bug (Linux, venv do bug)          máquina (Git Bash)
──────────────────────────────────────          ─────────────────────────────────────────
collect-coverage.sh  ──►  coverage.json   ──►   run-bug.py  ──►  <projeto>-<bug>-results.csv
                          outcomes.json         (+ inventário,   <projeto>-<bug>-ranking.csv
                                                 triagem e clone)
```

## Módulos

| # | Arquivo | O que faz | Regras |
|---|---|---|---|
| 1 | `collect-coverage.sh` | Roda o pytest com cobertura por caso, aplica a lista de exclusão e exporta os dois JSON. Para com erro se houver `.coveragerc` (configuração do CharmFL) na pasta | P6, P7 |
| 2 | `sfltool/spectrum.py` | Lê os dois JSON e monta, para cada comando, o conjunto de casos que passam e que falham que o executaram | P7, P8, P10 |
| 3 | `sfltool/formulas.py` | Contagens ef, ep, nf, np; Ochiai, Tarantula e Jaccard; arredondamento a 12 casas | C4, P9 |
| 4 | `sfltool/ranking.py` | Posições otimista, média e pessimista | C5 |
| 5 | `sfltool/metrics.py` | Gabarito convertido para comandos, posição do bug, EXAM | C1, C2, C6, P8 |
| 6 | `sfltool/windows.py` | Última modificação real de cada arquivo (`git log --first-parent --diff-merges=first-parent --follow -w`) e janelas de calendário | A1–A4 |
| 8 | `run-bug.py` | Junta tudo para um bug e grava os dois CSV | §6 das regras |

O módulo 7 (análise por bloco) fica para depois do piloto.

## Preparação de um bug (etapas 4–5): `prepare-bug.py`

Faz, dentro do Docker, tudo o que foi feito à mão no luigi-3, e grava os resultados em `experiments/sfl/bugs/<projeto>-<bug>/`. Use a imagem da versão do Python do bug (o script confere):

```bash
MSYS_NO_PATHCONV=1 docker run --rm -v sfl-py-work:/work \
    -v "C:/Users/rodmo/Documents/TCC/experiments/sfl:/lab" python:3.8 \
    python /lab/tool/prepare-bug.py --project luigi --bug 7
```

| Passo | O que faz |
|---|---|
| 1 | Exporta as versões com bug e corrigida **dos clones locais** (`repos/`), com `git archive`, sem clonar de novo; a versão com bug recebe os arquivos de teste da corrigida |
| 2 | Limpa o `requirements.txt` (P3) e cria um venv por versão no volume |
| 3 | Testes do benchmark: falham na versão com bug e passam na corrigida |
| 4 | Suíte inteira nas duas versões: o que falha na corrigida vai para a exclusão; falhas extras na versão com bug são repetidas (constantes = outro teste que revela o bug; intermitentes = instáveis, excluídas) |
| 5 | Regra P6 (opção C): lista os testes excluídos que executam o gabarito e guarda a cobertura de todos os excluídos (`p6-coverage.json`). Com `--strict-p6`, para (opção A) |
| 6 | Confere que nada falha na versão corrigida com as exclusões |
| 7 | Coleta; falhas que só aparecem com cobertura são tratadas como instáveis, e a coleta é repetida (até 2 vezes) |
| 8 | Copia `pb-coverage.json`, `pb-outcomes.json`, `exclude-args.txt`, as suítes, o log e o `prepare-summary.json` |

As configurações de cada projeto (pacote, pasta de testes, variáveis, exclusões fixas, linhas a remover do `requirements`) estão em `projects.json`. A variável `SFL_PYTEST_OPTS`, em `env`, leva opções do pytest a todas as execuções do projeto (no tornado, para rodar os mesmos testes do `tornado.test.runtests`). Outros campos: `requirements_add`, dependências de teste do projeto que o BugsInPy omite (no scrapy, `pytest-twisted`); `ignore_list`, a lista do projeto de arquivos de teste a não rodar (no scrapy, `tests/py3-ignores.txt`), da qual o arquivo do teste do benchmark sempre sai; `excluded_bugs`, bugs tirados da execução, com o motivo; `requirements_pin`, versões por bug que substituem as do BugsInPy (no fastapi 9 e 11); `install: "pth"`, para projetos que não instalam em modo editável (fastapi); `pip_no_deps`, para instalar a lista do BugsInPy sem resolver dependências (sanic); `python_override` e `requirements_add_bug`, versão de Python e pacotes extras por bug (sanic-5, que roda na imagem `python:3.7`); e, em `env`, `SFL_CLEAN_FILES`, arquivos apagados antes de cada execução do pytest (no fastapi, `test.db`). Sem `--projects`, a consolidação usa todos os projetos do `projects.json`; um bug sem testes excluídos não tem `p6-coverage.json`, e a sensibilidade sai igual ao resultado principal. O venv de cada versão guarda a lista de requisitos com que foi montado e é refeito quando ela muda. Os cinco projetos (luigi, tornado, scrapy, fastapi e sanic) estão validados. Códigos de saída: 0 ok, 1 erro, 2 bug não reproduzido, 3 P6 (só com `--strict-p6`), 4 suíte não terminou.

A coleta usa sempre um arquivo de configuração do coverage **próprio**, que só deixa de fora as pastas de teste: luigi, tornado e scrapy têm `.coveragerc` (omissões, `branch`, modo paralelo), e o do CharmFL anula a marcação por teste.

## Consolidação (etapa 7): `consolidate-results.py`

Junta todos os bugs nas duas tabelas da §6 das regras, com as mesmas colunas do Java e colunas extras do Python no fim:

```bash
python consolidate-results.py            # luigi, tornado e scrapy
```

| Arquivo (em `results/`) | Uma linha por | Para |
|---|---|---|
| `python-bugs.csv` | Bug do inventário (inclusive os excluídos) | H1 |
| `python-results.csv` | Bug analisado × janela × fórmula | H2 |
| `python-results-sensibilidade.csv` | O mesmo, com os excluídos como aprovados | Robustez da P6 |

Na tabela de bugs, `elegivel` é o resultado da triagem (a medida da H1) e não muda por problemas no pipeline. A situação de cada bug fica na coluna `status`: `analisado`, `nao ranqueado (C2)`, `preparado sem ranking`, `pendente`, `excluido (inventario)`, `excluido (triagem)` ou `excluido (execucao)` (bugs listados em `excluded_bugs` no `projects.json`), com o motivo em `motivo`. Para saber se um bug foi ranqueado, a consolidação lê o `<projeto>-<bug>-status.json` que o `run-bug.py` grava.

## Uso

**Coleta**, dentro do contêiner do bug, na raiz da versão com bug, com o venv ativado e as configurações de teste do projeto exportadas (no luigi, `LUIGI_CONFIG_PATH=test/testconfig/luigi.cfg`):

```bash
bash /lab/tool/collect-coverage.sh luigi test /work/luigi-3/exclude-args.txt /work/luigi-3
```

Argumentos: pacote de produção, pasta dos testes (`test` no luigi, `tornado/test` no tornado, `tests` no scrapy), lista de exclusão e pasta de saída.

**Ranking e janelas**, na máquina, na pasta `tool`:

```bash
python run-bug.py --project luigi --bug 3 \
    --coverage ../bugs/luigi-3/pb-coverage.json --outcomes ../bugs/luigi-3/pb-outcomes.json \
    --repo ../repos/luigi
```

Saída em `experiments/sfl/results/`:
- `luigi-3-results.csv`: uma linha por janela × fórmula, no formato da §6 das regras;
- `luigi-3-ranking.csv`: tabela de auditoria com todos os comandos do ranking completo (contagens, notas, janela do arquivo, se é gabarito).

Com `--sensitivity ../bugs/<bug>/p6-coverage.json`, grava também `<projeto>-<bug>-results-sensibilidade.csv`: o mesmo cálculo contando os testes excluídos como aprovados (regra P6, opção C). Comparar os dois arquivos mostra se a exclusão muda a posição do bug.

Códigos de saída: 0 ok; 1 erro; 2 bug não ranqueado (C2); 3 bug não elegível (use `--force` para rodar mesmo assim).

**Testes e validações:**

```bash
python -m unittest discover -s tests -t .
python validate-against-jaguar.py ../bugs/csv-1/jaguar2.csv
python validate-against-charmfl.py ../results/luigi-3-ranking.csv ../bugs/luigi-3/charmfl-results.json
```

## Validação (ensaio de 2026-10-25)

| # | Verificação | Resultado |
|---|---|---|
| 1 | Exemplo de brinquedo (4 comandos × 3 testes), empates, divisões por zero, montagem do espectro, sensibilidade da P6, janelas: 27 testes automáticos | 27 passam |
| 1b | Cálculo das janelas igual ao do script de triagem (pandas `DateOffset`), em 115 âncoras × 4 janelas | Igual em todos |
| 2 | Fórmulas contra o Jaguar2 (Csv-1, Java): Ochiai calculado a partir das contagens do Jaguar2 | Idêntico nas 125 linhas; posição do bug 103 / 105 / 107, a mesma registrada nas regras do Java |
| 3 | Espectro contra o CharmFL (luigi-3) | As 4 linhas do ranking com nota mais alta, incluindo a 1117 do bug, idênticas. As diferenças nas demais vêm dos defeitos do CharmFL: código do `setUp`/`tearDown` atribuído ao teste anterior (15 linhas com `ef = 0` no CharmFL) e, provavelmente, testes herdados descartados (5 testes que passam a menos em 13 linhas) |
| 5 | Invariantes, verificados a cada execução: `ef ≤ F`, `ep ≤ P`, janelas aninhadas, nenhum teste da cobertura fora do relatório, nenhum resultado `error` | Ok no luigi-3 |
| 7 | Reprodutibilidade: nova coleta com o `collect-coverage.sh` no volume `sfl-py-work` (2 min 31 s) e nova execução do `run-bug.py` | Mesmo resultado dos testes (1 falha, 1.432 passam, 46 excluídos); os dois CSV saem byte a byte idênticos aos da coleta de 2026-10-18 |

## Resultado do luigi-3 (ensaio)

F = 1 caso que falha, P = 1.432 que passam. Ranking completo: **33 comandos** com ef > 0.

| Janela | Comandos no ranking | Posição do bug (três regras, três fórmulas) | EXAM |
|---|---|---|---|
| completa | 33 | 1 | 1/33 = 3,0% |
| 12, 9, 6 e 3 meses | 24 | 1 | 1/33 = 3,0% |

`task_register.py`, sem modificação real nos 12 meses anteriores, sai de todas as janelas (−9 comandos). `parameter.py` e `task.py` ficam em todas. O bug já estava em 1º, então a janela só reduz as linhas a inspecionar, e não a posição.

---

## Lado Java (Defects4J + Jaguar2 0.0.2 via Maven)

O espectro vem pronto do Jaguar2. Os módulos `formulas`, `ranking`, `metrics` e `windows` são os mesmos do Python, e os arquivos de saída têm o mesmo formato. Regras: `docs/sfl-experiment-rules-pt-br.md`. Resumo para a escrita: `docs/sfl-java-writing-handover-pt-br.md`.

**Pré-requisitos:** Docker Desktop aberto; imagens `defects4j:3.0.1` (construída do Dockerfile oficial fixado na tag v3.0.1, ver `docs/csv-1-runbook-pt-br.md`) e `maven:3.9.16-eclipse-temurin-11`; volume `sfl-d4j-work`; clone do projeto em `repos/` com `-c core.autocrlf=false` (`repos/commons-csv` para o Csv).

| Etapa | Comando (na pasta indicada) | Saída |
|---|---|---|
| 1 e 2. Inventário e triagem | em `inventory/`: `python collect-inventory-java.py --project Csv --repo ../repos/commons-csv` (entradas pelo Docker, histórico no host, medindo merges; o `pom.xml` pode estar na raiz ou num módulo, um nível abaixo, como no Gson-1) | `inventory/csv-inventory.csv`, `csv-file-history.csv`, `csv-triage.csv` |
| 4–5. Preparação | em `tool/`: `python prepare-bug-java.py --project Csv --bug 16` | `bugs/csv-16/` |
| 6. Ranking e janelas | em `tool/`: `python run-bug-java.py --project Csv --bug 16 --jaguar-xml ../bugs/csv-16/maven-jaguar/jaguar2.xml --repo ../repos/commons-csv` (a pasta das fontes vem do `prepare-summary.json`; `--src-dir` só para bugs preparados à mão) | `results/csv-16-{results,ranking}.csv`, `-status.json` |
| 7. Consolidação | em `tool/`: `python consolidate-results-java.py --projects Csv Codec Jsoup Compress JacksonCore JacksonXml JacksonDatabind Gson` | `results/java-bugs.csv`, `results/java-results.csv` |

**`prepare-bug-java.py`** (um bug: ~1 minuto nos projetos pequenos, 4 a 26 minutos no JacksonDatabind; o Docker Desktop precisa estar aberto): checkout das duas versões no volume; `defects4j test` nas duas (a versão com bug falha exatamente nos testes do inventário, a corrigida passa); `defects4j export -p dir.src.classes`; o Maven roda no módulo dessa pasta, a pasta acima de `src/main/java` (no Gson, `gson/`, e não a raiz, que tem um pom agregador; o módulo fica em `modulo_maven` no `prepare-summary.json`); Maven com o pom original, que precisa executar os mesmos testes e falhar nos mesmos que o Defects4J; edição do pom numa cópia (4 dependências do Jaguar2 0.0.2, `jacoco-maven-plugin` 0.8.7 com `prepare-agent`, listener e `jaguar2.classesDirs` no surefire, encaixados na configuração existente); Maven com o Jaguar2; totais do `jaguar2.xml` iguais aos do Maven. Opções fixas do Maven: `-Dcommons.surefire.version=2.22.2 -P !jacoco -Drat.skip=true -Danimal.sniffer.skip=true -Dcommons.encoding=UTF-8 -Dproject.build.sourceEncoding=UTF-8`, e Java 1.6 só quando o pom pede 1.5 ou menos. O pom com o Jaguar2 também fixa o surefire 2.22.2, troca JUnit 3 por 4.12 (quando o pom do módulo não declara a versão, vale a do `maven-build.xml` do Defects4J: Gson-7 e 10, com o 3.8.2 no agregador) e troca bibliotecas de teste que trazem o ASM 3 pela mesma versão com o ASM reempacotado dentro (`REPACKAGED_FOR_LISTENER`: `cglib` → `cglib-nodep`, `groovy` → `groovy-all`; JacksonDatabind-8, 9 e 12). Sem isso, o JaCoCo do Jaguar2, que precisa do ASM 9, falha ao analisar a cobertura no fim da suíte (`IncompatibleClassChangeError`), e o `jaguar2.xml` sai vazio. Ajustes que o Defects4J faz para um projeto e o pom não faz (exclusões de teste, versões de biblioteca, codificação dos fontes, versão do projeto-pai) ficam em `PROJECT_ALIGNMENT`, aplicados antes da referência e salvos em `maven/pom.baseline.xml`; hoje Codec, Compress, JacksonCore, JacksonDatabind e Gson têm. No Gson, `remove_plugins` tira o plugin Cobertura do pom do Gson-1, que o liga à fase `clean` e depende do `tools.jar`, ausente no Java 11. No JacksonCore, são as três classes `Parameterized` que o Defects4J lista como quebradas e o pai `jackson-base` 2.10.0-SNAPSHOT (não existe mais) trocado por 2.9.8 no bug 24. No JacksonDatabind, os pais 2.9.6-SNAPSHOT (bug 96) e 2.10.0-SNAPSHOT (bug 108), trocados por 2.9.5 e 2.9.8. **Versões do Defects4J (`d4j_build_versions`):** o script lê os jars do `maven-build.xml` que o Defects4J gerou para o bug. Os `-SNAPSHOT` são copiados de `framework/projects/<Projeto>/lib` e instalados no repositório do volume (`maven-install-plugin` 2.5.2, log em `logs/install-<artefato>.log`) e sempre fixados no pom. Quando o pai é trocado, todas as dependências do pom recebem as versões do Defects4J, porque eram definidas pelo pai (JacksonDatabind-96: `jackson-core` 2.9.6, não o 2.9.5 do pai substituto). Cada troca aparece em `ajustes_pom_baseline` como "versao do Defects4J". Fontes que o Defects4J grava no checkout e que o Maven gera de novo a partir de um modelo `*.java.in` (Jackson: `PackageVersion.java`) são renomeados para `.java.d4j` antes do Maven e listados em `gerados_pelo_maven` no `prepare-summary.json`. Testes pulados pelo Maven ficam fora da comparação com o Defects4J (um teste com `Assume` aparece como executado lá), e a conferência do Jaguar2 conta execuções, porque pode haver casos com o mesmo nome. Códigos de saída: 0 ok, 1 erro, 2 bug não reproduzido no Defects4J, 4 Maven diferente do Defects4J, 5 totais do Jaguar2 diferentes.

**`run-bug-java.py`:** as contagens vêm do `jaguar2.csv` (uma entrada por classe e linha). O `jaguar2.xml` só fornece F, P e a lista de arquivos-fonte, porque **ele soma as contagens das classes que compartilham uma linha** (Csv-16, `CSVParser.java:523`: ef 2 com um único teste falhando). Uma linha compartilhada vira duas entradas no ranking. A tabela de ranking ganha a coluna `classe`. O arquivo de cada classe é o da classe externa: o menor prefixo do nome, cortado antes de um `$`, que é um arquivo-fonte do XML (`CSVParser$1` → `CSVParser.java`; no Gson, `$Gson$Preconditions` → `$Gson$Preconditions.java`, porque o nome começa com `$`). Códigos de saída iguais aos do `run-bug.py`.

**`consolidate-results-java.py`:** bugs tirados depois da preparação ficam em `EXCLUDED_BUGS`, com o motivo, e saem com status `excluido (execucao)`; é o equivalente Java do `excluded_bugs` do `projects.json`. Hoje só o JacksonCore-25, cujo teste revelador depende da ordem dos testes (regra "Bug que o Maven não reproduz", §2 de `docs/sfl-experiment-rules-pt-br.md`).

**Resultado do Csv (2026-10-30):** 16 bugs, 9 candidatos, 8 elegíveis, 6 analisados. Não ranqueados (C2): Csv-4 (a linha do defeito lança exceção, e o JaCoCo não marca linhas que lançam exceção) e Csv-12 (inicializador estático). Na janela de 3 meses, o defeito sobe em 1 dos 6 bugs (Csv-16: posição média 16,5 → 13,5, ranking 142 → 62 linhas).
