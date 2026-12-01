# Agent context: SFL front, luigi-3 session (2026-10-18)

Machine-oriented record. Read together with `thefuck-1-agent-context.md` (Python, first bug; working agreement) and `csv-1-agent-context.md` (Java). Human guide: `luigi-3-runbook-pt-br.md`. Thesis text: `luigi-3-methodology-pt-br.md`.

## Working agreement (unchanged)

- Rodrigo writes the code. The agent is tutor/reviewer: explain the goal before commands, one command at a time for new steps, batches only for repeated steps (he asked for this). He can paste multi-line blocks; teach `&&` chains when a failure must stop the rest.
- Answer in pt-BR. Never commit or push. Check official docs before giving install commands.
- He reacts badly to skipped steps and to unexplained transformations: when a step has several moving parts, state the final goal first (see "Why each transformation" below).

## Context

- Higor meeting (week of 2026-10-06) asked for (1) one full SFL run per bug with the buggy commit as the most recent point, then filtering the ranking by code modified in each window and looking at the bug position; (2) a second Python project; (3) a check of the "block" idea: if a sequential block contains the bug, the whole block may count as found.
- Window details agreed with Rodrigo on 2026-10-12: line-level via `git blame` at the buggy commit, with **`-w` only** (whitespace ignored; moves and copies count as modifications, so no `-M`/`-C`). A faulty line last modified before the window is filtered out with everything else, and that is the H1 case to record. Bug outside window: rule still to define (Top-n false; EXAM undefined or 100%). Report the share of bugs outside each window.

## Selection

httpie rejected:

| Bug | Reason |
|---|---|
| 1 | Pins pytest 3.2.1 (pytest-cov contexts need >= 3.6, pytest-json-report newer); parametrized test |
| 2 | Fix only adds code; the only removed line is a comment |
| 3 | Pure addition |
| 4 | Test hits httpbin.org over the internet |
| 5 | Bug commit 2012-04-16, project 7 weeks old (first commit 2012-02-25): every window equals full |

The agent made two wrong claims along the way, both corrected in chat:
- httpie-2 has "1 removed line" (it was a comment);
- luigi "doesn't pin pytest" (the file is UTF-16, so grep failed to read it).

The unused clone `experiments/sfl/bugs/httpie-5/buggy` (httpie at master) can be deleted.

luigi candidates screened: 3, 7, 13, 20. **luigi-3 chosen.**

## Bug metadata (BugsInPy luigi/3)

| Field | Value |
|---|---|
| Repository | https://github.com/spotify/luigi (first commit 2011-11-17; 2,003 first-parent commits to the bug) |
| python_version | 3.8.3 (ran on 3.8.20, image `python:3.8`) |
| buggy | a0f1db01ddab5b4b2bda3fbe58bad09a6d94a7b4 (2019-01-17, merge of eadf7ab8 + abf89a78) |
| fixed | 3a0bfbff69addfb3be1107adab3d4914bcae3e4b (2019-01-17), direct child of buggy |
| Diff buggy → fixed | luigi/parameter.py (2 changed lines); test/parameter_test.py (+7 lines: new class TestSerializeTupleParameter) |
| run_test.sh | `pytest test/parameter_test.py::TestSerializeTupleParameter::testSerialize` (not parametrized) |
| Ground truth | luigi/parameter.py {1117 `except ValueError:`, 1118 `return literal_eval(x)`} |
| Failure | `TypeError: 'int' object is not iterable` at line 1116 (`tuple(tuple(x) for x in json.loads(...))` on "[1, 2, 3]") |

`buggy` vs `fixed` differ only in luigi/parameter.py (recursive diff excluding .git).

## Environment

- Lab: `C:\Users\rodmo\Documents\TCC\experiments\sfl\bugs\luigi-3\` (original clones, slow Windows bind mount).
- **Docker volume `sfl-py-work`** mounted at `/work`. It holds `/work/luigi-3/{buggy,fixed}` (copied with `tar --exclude=venv --exclude=luigi.egg-info`, .git included), venvs rebuilt there, and all results.
- Container: `MSYS_NO_PATHCONV=1 docker run --rm -it -v sfl-py-work:/work -v "C:/Users/rodmo/Documents/TCC/experiments/sfl:/lab" -w /work python:3.8 bash`.
- requirements.txt from BugsInPy is UTF-16 with BOM and CRLF, 158 packages: a pip freeze of the BugsInPy authors' Windows environment across projects. Cleaned with `iconv -f UTF-16 -t UTF-8 | tr -d '\r'` and by removing `-e git+...luigi@a0f1db01`, `pywin32==227` and `requests-async==0.5.0` (fails to build on 3.8; unused by luigi). Result: 155 packages in `bugs/luigi-3/requirements.txt`.
- Benchmark pins that matter: pytest 5.4.3, pytest-cov 2.9.0, coverage 5.1, tornado 5.0, mock 4.0.2, numpy 1.18.4, typing-extensions 3.7.4.2, pytest-sugar 0.9.3 (always pass `-p no:sugar`).
- Run settings: `LUIGI_CONFIG_PATH=test/testconfig/luigi.cfg`. The project's own CI in 2019 used nose with a "core" attribute filter (tox.ini) that pytest cannot read.

## Full suite and exclusions

Raw run: `pytest test -q -p no:sugar -p no:cacheprovider --continue-on-collection-errors --deselect test/server_test.py::UNIXServerTest -rfE`.

| | buggy | fixed |
|---|---|---|
| Result | 41 failed, 1433 passed, 25 skipped, 5 deselected, 10 errors | 40 failed, 1434 passed, 25 skipped, 5 deselected, 10 errors |
| Time on the volume | ~2 min | ~2 min |

- `comm -3` of the sorted FAILED/ERROR lists → only `test/parameter_test.py::TestSerializeTupleParameter::testSerialize`.
- Env-broken: 40 failing tests plus 10 uncollectable files. Missing modules: azure, boto3, moto ×2, sqlalchemy ×2, elasticsearch, hypothesis, mysql, requests_kerberos.
- Groups: server_test `_ServerTest`/`_INETServerTest` 11; Datadog 11; postgres/mysqldb/webhdfs/sge 11; range_test 3 (RangeByMinutes); notifications_test 2; customized_run_test 1; `parameter_test::TestParamWithDefaultFromConfig::testWithNamespaceCli` 1.
- `server_test.py::UNIXServerTest` (5 tests) leaves a UNIX-socket server alive: pytest prints the summary but the process never exits (it was killed after 50 min by `timeout`). Deselecting the class fixes it; deselecting the whole file would also drop 44 passing tests.
- **Flaky:** `test/worker_test.py::WorkerEmailTest::test_connection_error` (`AssertionError: 4 != 2`) failed in 2 of 3 full buggy runs with pytest-cov, and never on fixed (2 runs with coverage), never without coverage, never alone or with worker_test.py only. It is timing-dependent; coverage makes the suite ~60% slower.
- `exclude-args.txt` (built with awk: FAILED → `--deselect <nodeid>`, ERROR → `--ignore=<file>`, plus the UNIXServerTest deselect and the flaky deselect) has 52 lines in `/work/luigi-3/`. **The lab copy has 51 lines** (copied before the flaky line was added); recopy it.
- Final (via `PYTEST_ADDOPTS="$(tr '\n' ' ' < exclude-args.txt)"`): buggy 1 failed / 1432 passed / 25 skipped / 46 deselected; fixed 0 failed.
- Excluded share: 46 tests + 10 files, ~3% (thefuck-1: 0.06%).

Proposed changes to the exclusion rule (pending group/advisor):
1. Condition "does not execute the faulty FILE" becomes "does not execute the faulty LINES". parameter.py is executed by almost every luigi test; plan B data shows that only 7 tests reach lines 1114–1118.
2. The "few tests (1%)" limit becomes: report the excluded % per bug, threshold TBD.
3. New flaky rule: on buggy, only the benchmark's test(s) should fail. Any other failure is re-run; if intermittent, exclude it in both versions (Defects4J does the same).

## CharmFL v1.9.3 on luigi-3 (run by the user; matched the agent's dry runs)

- Extra pins: `pytest-json-report==1.5.0 pytest-metadata==1.11.0 pyan3==1.1.1 networkx plotly IPython==7.34.0 pandas==1.1.5 configparser`.
  - IPython 8.x needs `typing_extensions.TypeAlias`, which typing-extensions 3.7.4.2 lacks.
  - pandas 1.1.5 keeps numpy 1.18.4.
- `.coveragerc`: `[run] source = luigi` plus `dynamic_context = test_function`. Without `source`, coverage measures temp files created and deleted by tests (`/tmp/TestPySparkTask.../spark_test.py`), and CharmFL's AST step crashes with FileNotFoundError.
- Run: `python /lab/CharmFL/src/main/python/main.py -d /work/luigi-3/buggy -fl` (~3.5 min). Test result: 1 failed, 1433 passed, 25 skipped, 45 deselected (that run had 51 exclusions; the flaky test passed).
- Lines (Wong2 = ef − ep): 1114 and 1116 → ef 1, ep 6, Ochiai 0.38; **1117 → ef 1, ep 5, Ochiai 0.41**; 1118 → ef 0, ep 5, Ochiai 0. Tarantula is 1.0 for 1114, 1116 and 1117 because of 2-decimal rounding (exact 0.99583 / 0.99583 / 0.99652).
- Rank: Ochiai 1117 at 1st alone of 4,760 statements (17 with Ochiai > 0). Tarantula best 1 / avg 2 / worst 3.
- 2,482 discard events over 23 distinct test names, all **inherited test methods** (mixins/base classes such as `FileSystemTargetTestMixin.test_gzip` and `_ServerTest.test_ping`). The coverage `test_function` context uses the defining class; the pytest report uses the subclass. This is the second CharmFL failure mode, after parametrized tests in thefuck-1.

## Plan B collection

- **Trap:** CharmFL's `.coveragerc` (`dynamic_context = test_function`) overrides pytest-cov's `--cov-context=test`. The first collection came out with function-level labels such as `parameter_test.TestSerializeTupleParameter.testSerialize`, and the user's snippet failed with IndexError. Fix: `mv .coveragerc .coveragerc-charmfl` before collecting. CharmFL and plan B configs must not share a project folder.
- Command: `pytest test -q -p no:sugar -p no:cacheprovider --cov=luigi --cov-context=test --cov-report= --json-report --json-report-file=/work/luigi-3/pb-outcomes.json`, then `coverage json --show-contexts -o /work/luigi-3/pb-coverage.json`. Result: 1 failed, 1432 passed, 25 skipped, 46 deselected (~2.5 min). pytest-json-report counts 12 skipped instead of 25 (it counts skips differently); failed and passed match.
- Labels: `test/parameter_test.py::TestParametersHashability::test_tuple|run`. File keys are relative (`luigi/parameter.py`).
- Lines 1114 and 1116 have 7 tests: testSerialize (failing), ParameterTest::test_tuple_serialize_parse, TestParametersHashability::test_tuple, ::test_tuple_dict, ::test_tuple_nested, TestParamWithDefaultFromConfig::testTupleConfig, ::testTupleWithNamespaceCli. Line 1117 has 6 (without test_tuple_serialize_parse). Line 1118 has 5 (without testSerialize). These match CharmFL's counts, so the inherited-test discards did not touch the bug lines.
- Project totals: 96 files; 13,081 statements; 8,461 executed; **4,352 executed by >= 1 test** (the proposed EXAM denominator); 4,109 import-only.

## Block idea evidence

- 1114 and 1116 have identical spectra (a block). 1117 and 1118 are adjacent but split by the exception. 1116 and 1117 differ by one passing test that returns before the except.
- This is the same pattern as thefuck-1 (failing case stops at line 15). Proposal: define blocks by spectrum (adjacent statements in the same function with identical test sets) rather than by control flow.

## Why each transformation (the explanation that worked with him)

The goal is a clean spectrum (per line: which tests executed it, which failed) so that the ranking, and then the window comparison, can be trusted. Each step serves that goal:
- buggy/fixed reproduction;
- benchmark versions;
- excluding env-broken tests (false suspects);
- excluding the hanging class (otherwise no data is written);
- excluding the flaky test (luck-dependent F);
- the volume (speed);
- CharmFL (tool evidence);
- plan B (exact spectrum).

Check: on buggy only the bug test fails; on fixed nothing fails.

## Next steps

1. Recopy `exclude-args.txt` to the lab.
2. Explain `git blame` in detail (he asked), then compute luigi-3 windows: anchor = buggy commit a0f1db01 (committer date 2019-01-17), first-parent history, `git blame -w` of luigi/*.py at the anchor; check where 1117 and 1118 fall. The .git folder is in both the lab clone and the volume copy, and git works inside the volume because files are root-owned there.
3. The user writes counts, formulas, ranking and metrics on `pb-coverage.json` + `pb-outcomes.json` (toy example first). The adapter must merge phases, drop empty labels and fold continuation lines.
4. Block analysis (line vs spectrum-block ranking).
5. Optional Claude Doc summary of luigi-3 for the group/advisor (not created yet).
