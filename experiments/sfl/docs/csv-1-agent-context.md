# Agent context: SFL front, Csv-1 session (2026-10-04)

Machine-oriented record of what was done, what was found and what is still open on the Java side. Human-oriented guide: `csv-1-runbook-pt-br.md`. Thesis text: `csv-1-methodology-pt-br.md`. Python counterpart: `thefuck-1-agent-context.md` (read its "Working agreement" first; it still applies).

## Working agreement (summary)

- Tutor/reviewer role, pt-BR to the user, one command at a time, explain the goal before each step, never `git commit`/`git push` in the TCC repo, check official docs before install commands.
- **Style feedback from this session:** the user found the Java explanations confusing at first. What worked afterwards: per step, a fixed shape: where we are (numbered map with status), what the step does, why (with the Python parallel), the command with a parts table, what to expect. Answer his literal question first. Keep side findings short or in docs.

## Environment facts

| Item | Value |
|---|---|
| Docker | Docker Desktop 29.8.0, 12 CPUs, ~7.6 GiB for the VM |
| Image | `defects4j:3.0.1`, ID `ad1ba2ff8415`, 5.48 GB, built 2026-10-04 (~10 min: apt 115 s, cpanm 310 s / 45 modules, init.sh 169 s) |
| Recipe | `experiments/sfl/docker/defects4j/Dockerfile` = official v3.0.1 Dockerfile + one edit: comment + `git clone --branch v3.0.1` (official clones master; master is 7 commits ahead of v3.0.1, incl. `Project/Codec.pm`, `init.sh`, `Project.pm`) |
| Base | `ubuntu:20.04@sha256:8feb4d8ca5354def3d8fce243717141ce31e2c428701f6682bd2fafe15388214`; OpenJDK 11; TZ America/Los_Angeles (Maven printed `-07:00`) |
| Defects4J | v3.0.1, tag commit `6d54320e0db5a357f9ab38a8e4d2e5aead7e1c09` |
| Not pinned | apt package versions, CPAN module versions (e.g. Perl-Tidy-20260826). The built image ID is what freezes the environment |
| Volume | `sfl-d4j-work`, mounted at `/work` |
| Build log | `experiments/sfl/docker/defects4j-build.log` |

Container command (Git Bash):

```bash
MSYS_NO_PATHCONV=1 docker run --rm -it -v sfl-d4j-work:/work -v "C:/Users/rodmo/Documents/TCC/experiments/sfl:/lab" -w /work defects4j:3.0.1 bash
```

Volume layout: `/work/csv-1/{buggy,fixed}`, `/work/csv-1/buggy-{tests-all,cp-test,dir-bin-classes}.txt`, `/work/csv-1/buggy-jaguar2-run.log`, `/work/csv-1/buggy-jacoco.exec`, `/work/tools/{jaguar2,m2,jaguar2-runtime,jacocoagent-0.8.11.jar,jaguar2-build.log}`.

Copied to Windows: `experiments/sfl/bugs/csv-1/` (`jaguar2.csv`, `jaguar2.xml`, `buggy-jaguar2-run.log`, `buggy-tests-all.txt`, `buggy-cp-test.txt`, `buggy-dir-bin-classes.txt`, `jaguar2-build.log`).

Reading the volume from the host shell without touching it: `MSYS_NO_PATHCONV=1 docker run --rm -v sfl-d4j-work:/work:ro defects4j:3.0.1 <cmd>`.

## Bug metadata (Defects4J Csv-1)

| Field | Value |
|---|---|
| Project | commons-csv (16 active bugs in v3.0.1) |
| revision.id.fixed | `de1838ea067f3fbc4c7c21b9eeae077c739ecb73` (2012-03-27 00:49:17 +0000) |
| revision.id.buggy (upstream) | `0833f45bffd40f44ba6f294d84e9bac8a9ba0a37` (date not queried yet) |
| Report | CSV-75 |
| Trigger test | `org.apache.commons.csv.CSVParserTest::testGetLineNumberWithCR` (assert at line 510; input `"a\rb\rc"` with `withLineSeparator("\r")`) |
| Modified class | `org.apache.commons.csv.ExtendedBufferedReader` |
| Ground truth | `ExtendedBufferedReader.java` line **58** (modified line; buggy `if (current == '\n') {`, fixed `if (current == '\r' \|\| (current == '\n' && lastChar != '\r')) {`) |

Buggy/fixed diff (`diff -r --exclude=.git`): only line 58 plus `.defects4j.config` (`vid=1b` vs `vid=1f`).

How Defects4J builds `1b` (read in `framework/core/Project.pm`, `checkout_vid`): checkout fixed revision, run post-checkout hook, `fix_tests("1f")` (removes broken/flaky tests by editing test sources), tag fixed, apply `patches/1.src.patch` (reverts only the fix), tag buggy, also tag the pre-fix revision. Buggy code ≠ upstream `0833f45b`.

**Correction (2026-10-04):** I first told the user the checkout dir has no project history. Wrong: `git log` in `/work/csv-1/buggy` shows 4 `D4J_Csv_1_*` commits on top of `de1838ea CSV-75 ...` and the upstream release tags. The full repo is also at `/defects4j/project_repos/commons-csv.git`.

## Reproduction results

| Run | buggy | fixed |
|---|---|---|
| `defects4j test` | 1 failing (`testGetLineNumberWithCR`), 1.7 s | 0 failing, 2.5 s |
| `all_tests` lines | 54 | 54 |

No environment-broken tests (Defects4J already removed them at checkout).

## Jaguar2 facts (read from source, saeg/jaguar2)

- Release 0.0.2 (tag `6d7e142`, 2023-11-13, on Maven Central as `br.usp.each.saeg:jaguar2-*`) has only `JaguarJUnitRunListener` (Maven Surefire). `JaguarTestRunner` (CLI, commit `be895c5`, 2025-10-20) and `JaguarJUnitResultFormatter` (Ant, `379c223`, 2025-10-22) exist only on master. Used: master `c5465a4e946ea88b9e44baf3d14d2e4f39b1c8f8` (2025-10-23, version 0.0.3-SNAPSHOT).
- Original Jaguar (`saeg/jaguar`): CLI release `jaguar-cli-0.0.1` (2018-04-24, `jaguar.jar` + `jacocoagent.jar`), last push 2021-09-21. Not tested.
- `Jaguar.testStarted` → `controller.dump(true)` (or `reset()` if `-Djaguar2.noDump=true`); `testFinished` → `save(name, failed)` stores a per-test `ExecutionDataStore`; `testRunFinished` → analyze + export. Coverage is exact per test case.
- Heuristic hardcoded: `new Ochiai()` in both the listener and the formatter.
- Exporters loaded via `ServiceLoader` (all on the classpath run). `CsvExporter` writes `target/jaguar2.csv` relative to the CWD: `class,line,cef,cnf,cep,cnp,susp` (`%f`, 6 decimals), only lines with susp > 0. `XmlExporter` writes `target/jaguar2.xml`: `<tests fail pass>` + per sourcefile `<line nr cef cep susp>` (susp > 0 only).
- `jaguar2.classesDirs` system property (`File.pathSeparator`-separated) limits the analyzed classes.
- JaCoCo 0.8.11 `NoneOutput.writeExecutionData(reset)` does nothing, so with agent `output=none` and the default dump mode, coverage is never reset between tests (silent accumulation). Keep file output (`destfile=`), or use `noDump=true`.
- Ant formatter: `startTestSuite` → `testRunStarted`, `endTestSuite` → `testRunFinished` (export with a non-appending `FileWriter`). With several test classes it likely rewrites the CSV per class. Inferred from code, not tested.
- Ignored tests (`@Ignore`) never reach `testStarted`, so they are not counted.
- CI builds on JDK 6–22. Built here with the image's Java 11: `./mvnw --batch-mode --no-transfer-progress -Dmaven.repo.local=/work/tools/m2 install` → BUILD SUCCESS, 28 modules, 1:32.
- The CLI example `jaguar2-example-cli-junit4-jacoco` runs with `failOnError=false`. Its `jaguar2.csv` was checked (e.g. `IntArray,17,2,0,3,0,0.632456` = 2/sqrt(10)).

## Jaguar2 run on Csv-1 buggy

Runtime jars in `/work/tools/jaguar2-runtime/` (11): asm 9.6 ×3, jaguar2-{api,commons,core,csv-exporter,jacoco-provider,junit4,xml-exporter}-0.0.3-SNAPSHOT, org.jacoco.core-0.8.11. JUnit 4.13.2 and hamcrest from the example were deliberately excluded. Agent: `/work/tools/jacocoagent-0.8.11.jar` (= `org.jacoco.agent-0.8.11-runtime.jar` from `/work/tools/m2`).

`cp.test` lists `junit-4.10.jar` first (it also has 3.8.1, 4.11, 4.12 and `junit-4.12-hamcrest-1.3`), so tests run on JUnit 4.10, the same as `defects4j test`. `dir.bin.classes` = `target/classes`. `tests.all` = 5 classes (CSVFormatTest, CSVLexerTest, CSVParserTest, CSVPrinterTest, ExtendedBufferedReaderTest).

```bash
cd /work/csv-1/buggy && time java -javaagent:/work/tools/jacocoagent-0.8.11.jar=destfile=/work/csv-1/buggy-jacoco.exec -Djaguar2.classesDirs=target/classes -cp "$(cat /work/csv-1/buggy-cp-test.txt):/work/tools/jaguar2-runtime/*" br.usp.each.saeg.jaguar2.junit.JaguarTestRunner $(cat /work/csv-1/buggy-tests-all.txt)
```

Output: 54 run, 1 failure (same test, `java.lang.AssertionError: expected:<1> but was:<0>` at `CSVParserTest.java:510`, `BlockJUnit4ClassRunner`), 1 ignored (`I`), 1.6 s wall. XML: `<tests fail="1" pass="53">`.

**Correction:** I had guessed JUnit 3 style from the `junit.framework.AssertionFailedError` in `defects4j info`. The tests are JUnit 4. The info message probably comes from the Ant JUnit adapter (not verified in Defects4J code).

## Ranking

- 125 suspicious lines in 7 classes (CSVLexer 28, CSVFormat 27, CSVParser 24, Lexer 21, ExtendedBufferedReader 14, Token 7, CSVRecord 4). All 125 have cef = 1, cnf = 0.
- Top: `CSVParser:249` (`return lexer.getLineNumber();`, cep 2, 0.577350); `CSVFormat:367` (`withLineSeparator`, cep 5, 0.408248); `CSVParser:107-108` (cep 11); `Lexer:60` (cep 15); `ExtendedBufferedReader:159` (cep 16); `CSVFormat:150-158` (cep 20).
- Bug line 58: cef 1, cep 32, Ochiai 0.174078 (= 1/sqrt(33)). 102 higher, 5 tied (EBR 57, 58, 61, 62 in `read()`, 76 in `readAgain()`). Rank: best 103 / average 105 / worst 107 of 125. Not in any Top-n. Line 59 (`lineCounter++`) has cef = 0 (the failing input only has `\r`), so it is absent.
- With F = 1 and cnf = 0 for every line, Ochiai = 1/sqrt(1+cep), Tarantula = 1/(1+cep/P) and Jaccard = 1/(1+cep) are all strictly decreasing in cep, so the three rankings are identical. Verified with awk on the CSV: Tarantula 0.623529, Jaccard 0.030303, same 103/105/107.
- Interpretation: SFL ranks the symptom (the getter the failing test calls, rarely used elsewhere) above the cause (a line on the hot path of every read).
- EXAM is not computable yet: Jaguar2 exports only susp > 0 lines, so the denominator (rankable / executable lines of full) is missing. Candidate source: `jacococli report` on `buggy-jacoco.exec` + `target/classes`, or JaCoCo's analyzer.

## Decisions

| Decision | Status |
|---|---|
| Docker (not WSL) for Defects4J; official Dockerfile pinned to v3.0.1 | adopted |
| Work in a named volume; `/lab` only for exporting results | adopted |
| Jaguar2 instead of the original Jaguar | adopted by the user for today; to validate with Prof. Higor on 2026-10-06 |
| Jaguar2 built from master `c5465a4` (no release has the CLI runner) | adopted, to record in the methodology |
| `JaguarTestRunner` (CLI) rather than the Ant formatter | adopted (formatter likely rewrites per class) |
| Defects4J `cp.test` first; Jaguar2 jars appended without its JUnit/hamcrest | adopted |
| Java side needs no plan B; adapter only converts `jaguar2.csv` (counts) to the common format; Tarantula/Jaccard computed from counts | proposed |
| Compute best/average/worst ranks | same proposal as thefuck-1 |

## Open items and next steps

1. Tuesday 2026-10-06 with Prof. Higor: Jaguar2 vs original Jaguar; unreleased commit (ask about a 0.0.3 release); "1 failing test → identical rankings for the three formulas" and its effect on bug selection.
2. EXAM denominator for Java (see Ranking). Align with thefuck-1 open decision 4 (rankable set = lines executed by ≥ 1 test of full).
3. Windows for Csv-1: `defects4j query -p Csv -q "revision.id.buggy,revision.date.buggy,revision.id.fixed,revision.date.fixed"` for the anchor date, then a first-parent `git log` on the upstream history.
4. Java adapter: `jaguar2.csv` → common spectrum format (class → source path mapping needed: CSV has `org/apache/commons/csv/ExtendedBufferedReader`, without `.java` or the source root `src/main/java`).
5. Next Defects4J bugs in the group queue: Csv (others), Jsoup, Codec. The `Codec.pm` change on master after v3.0.1 may matter for Codec.
