# Agent context: SFL front, thefuck-1 session (2026-10-03)

Machine-oriented record of what was done, what was found and what is still open. Human-oriented guide: `thefuck-1-runbook-pt-br.md`. Thesis text: `thefuck-1-methodology-pt-br.md`.

## Working agreement (read first)

- Project: USP Poli capstone (Grupo C18). Question: does restricting testing/debugging tools to recently changed code (3/6/9/12-month windows) keep quality at lower cost?
- Owner of this front: Rodrigo (SFL: Ochiai, Tarantula, Jaccard). The group writes its own code. The agent acts as tutor/reviewer: explain the goal before commands, give one command at a time while he executes, do not write modules for him (short illustrative snippets are fine), review his code.
- Speak Portuguese (pt-BR) to the user. Code, file names and this file are in English.
- Never `git commit` or `git push` in the TCC repository.
- Check the official docs before giving install commands for Defects4J, BugsInPy, Jaguar or CharmFL.
- The AI-built pilot on branch `feat/temporal-extractor` (tasks T01–T10) is reference only.

## Environment facts

| Item | Value |
|---|---|
| Host | Windows 11, Git Bash as the user's shell; WSL Ubuntu installed but not used here |
| Docker | Docker Desktop 29.8; image `python:3.7` (Python 3.7.17, includes gcc and git) |
| Host Python | 3.12 only. Python 3.7 is NOT installed on Windows (by decision) |
| Host git | system `core.autocrlf=true` → every lab clone uses `-c core.autocrlf=false` |
| Lab root | `C:\Users\rodmo\Documents\TCC\experiments\sfl\` (not versioned), mounted as `/lab` |
| TCC repo | `C:\Users\rodmo\Documents\TCC\repo\TCC-C18` (untouched in this session) |

Lab layout:

```
sfl/
  BugsInPy/                 clone of soarsmu/BugsInPy (metadata only; scripts not used)
  CharmFL/                  clone of InteractiveFaultLocalization/CharmFL, branch main = 8b56a56 = tag v1.9.3
  docs/                     this documentation
  bugs/thefuck-1/
    requirements.txt        BugsInPy requirements minus the "-e git+...thefuck@..." line
    charmfl-stdout.txt      stdout of the CharmFL v1.9.3 run
    buggy/                  thefuck @ 2ced7a7 + tests/rules/test_pip_unknown_command.py from 444908c; Linux venv "venv"; .coveragerc; CharmFL outputs
    fixed/                  thefuck @ 444908c; Linux venv "venv"
```

Container command (from Git Bash; swap `buggy`/`fixed`):

```bash
MSYS_NO_PATHCONV=1 docker run --rm -it -v "C:/Users/rodmo/Documents/TCC/experiments/sfl:/lab" -w /lab/bugs/thefuck-1/buggy python:3.7 bash
```

Inside: `source venv/bin/activate`. Do not run git inside the container (root vs host owner → "dubious ownership").

## Bug metadata (BugsInPy thefuck/1)

| Field | Value |
|---|---|
| Repository | https://github.com/nvbn/thefuck |
| python_version | 3.7.0 (ran on 3.7.17) |
| buggy_commit_id | 2ced7a7f33ae0bec3ffc7a43ce95330bdf6cfcb9 (committer date 2020-01-13) |
| fixed_commit_id | 444908ce1c17767ef4aaf9e0b4950497914f7f63 (2020-03-01), direct child of buggy |
| test_file | tests/rules/test_pip_unknown_command.py |
| run_test.sh | `pytest tests/rules/test_pip_unknown_command.py::test_get_new_command` |
| Fix | 2 regex lines in thefuck/rules/pip_unknown_command.py: `([a-z]+)` → `([^"]+)` |
| Ground truth | thefuck/rules/pip_unknown_command.py lines {15, 17} (buggy side, statement first lines) |
| Faulty test case | `test_get_new_command[pip un+install thefuck-un+install-uninstall-pip uninstall thefuck]` (parametrized) |

`buggy` vs `fixed` differ only in `thefuck/rules/pip_unknown_command.py` (recursive diff excluding `.git`).

## Reproduction procedure (manual equivalent of bugsinpy-checkout + compile)

1. `git clone -c core.autocrlf=false <url> bugs/thefuck-1/buggy`; `git checkout <buggy>`; `git checkout <fixed> -- <test_file>`.
2. `git clone -c core.autocrlf=false <url> bugs/thefuck-1/fixed`; `git checkout <fixed>` (valid because fixed's parent is buggy).
3. `grep -v '^-e ' BugsInPy/projects/thefuck/bugs/1/requirements.txt > bugs/thefuck-1/requirements.txt`. The `-e git+` line installs a second copy of thefuck into `venv/src` at the buggy commit. That would shadow the fixed code, and CharmFL drops paths containing `venv/`.
4. In each version: `python -m venv venv`, activate, `pip install -r /lab/bugs/thefuck-1/requirements.txt`, `pip install -e . --no-deps`, then verify `thefuck.__file__` points into the version's own folder.

`bugsinpy-checkout` was read but not used. It clones into `<workdir>/<project>`, its "fixed" is the buggy HEAD plus copied files (not a commit), and its clone inherits the host's autocrlf. `bugsinpy-compile` uses whatever `python3` is on PATH and names the venv `env`.

## Results

| Run | buggy | fixed |
|---|---|---|
| run_test.sh | 1 failed (IndexError, traceback at line 16), 1 passed | 2 passed |
| `pytest tests -q` | 2 failed, 1652 passed, 62 skipped (413 s) | 1 failed, 1653 passed, 62 skipped (420 s) |

The extra failure is `tests/rules/test_go_unknown_command.py::test_get_new_command`: `FileNotFoundError: 'go'`, because `thefuck/rules/go_unknown_command.py` calls `subprocess.Popen('go')`. It fails on both versions, so it is classified as broken by environment and deselected via `PYTEST_ADDOPTS="--deselect tests/rules/test_go_unknown_command.py::test_get_new_command"` (verified: 2 passed, 1 deselected).

The same suite takes ~14–16 s when the files live in the container filesystem instead of the Windows bind mount.

## CharmFL findings

Invocation: `python /lab/CharmFL/src/main/python/main.py -d /lab/bugs/thefuck-1/buggy -fl`.

Hard requirements found in the source:
- `<project>/venv/bin/coverage` (`main.py` lines 45–49);
- `.coveragerc` with `dynamic_context = test_function`;
- tests in `<root>/tests` or `<root>/test` only (`testing/Test_Utils.py` lines 19–22);
- runs the whole folder via `coverage run -m pytest --json-report`;
- drops measured files whose path contains `test/`, `tests/` or `venv/` (`cov/Line_Coverage.py` lines 35–39);
- scores rounded to 2 decimals (`faultloc/Metrics.py`);
- no Jaccard;
- output in `<project>/CharmFL/results.json`.

Dependency pins needed to keep pytest 5.4.2: `coverage==7.2.7 pytest-json-report==1.5.0 pytest-metadata==1.11.0 pyan3==1.1.1` plus networkx, plotly, IPython, pandas, numpy, configparser. Unpinned, pytest-metadata 3.0 upgrades pytest to 7.4.4.

### v1.9.3 (run by the user in the lab; matched the agent's two dry runs)

- Tests: 1 failed, 1652 passed, 62 skipped, 1 deselected.
- **0 of 1,880 statements have Ochiai > 0**; lines 15 and 17 have `och 0.0, tar 0.0, wong2 0.0`; line 9 has `wong2 -1.0`.
- Root cause, `faultloc/Spectra.py` line 25: `counted_tests = [t for t in test_result if str(t).endswith(test)]`.
  - The coverage context is the function name (`tests.rules.test_pip_unknown_command.test_get_new_command`).
  - Report names end with `[params]`, so parametrized cases never match and are dropped (line 30 prints `AAAA...`; 10,612 drops in the dry run).
  - The only failing case is parametrized, so every line gets ef = 0.
- 1,442 of 1,653 executed thefuck test cases (87%) are parametrized.
- Deeper limit: coverage's `test_function` context merges all cases of one function, so per-case attribution is impossible regardless of name matching.

### Experimental branch (agent dry run only; the user chose not to run it)

- `origin/new_algorithm_for_experiment`, commit `5cf565e` (2024-04-22): "fix: parameterized tests are counted to spectra + find tests in pandas subfolder". Not in main or tag v1.9.3. Needs `scipy` (1.7.3). Adds `utils/Ranks.py` (scipy `rankdata` average ranks, Tarantula only) and `CharmFL/promoted_results.json`.
- The fix matches `endswith(test) or (startswith(test) and endswith("]"))` and counts every match. That is an approximation: every case of a function is credited to every line the function touched in any case, with a prefix over-match risk.
- Result: 10 of 1,880 statements with Ochiai > 0. Top: pip_unknown_command lines 15, 16, 17, 19 tied (Ochiai 0.71 = 1/sqrt(2), Tarantula 1.0 = rounded 0.9994). Next: utils.py 133–136, Ochiai ~0.08. Bug rank: best 1 / average 2.5 / worst 4.
- The approximation is visible: the failing case stops at lines 15–16, yet lines 17 and 19 get ef = 1. Line 19 is a false positive. Exact per-case coverage is expected to tie only 15–16 (worst rank 2). This is inferred, not measured yet.

### Line numbering note

The raw coverage data (`CoverageData.contexts_by_lineno`) on Python 3.7 lists continuation line 16 separately from line 15. Coverage reports normalize to the statement's first line; the raw data does not. Proposed: normalize to statement first lines so the ground truth {15, 17} matches the ranking.

### Tie policy

The rank is the order in which a developer inspects lines; inside a group of equal scores the order is arbitrary. Three policies were explained to the user (2026-10-03):

| Policy | Ranks for a tie at 2nd | Assumption about the developer |
|---|---|---|
| Standard competition ("1224") | 1, 2, 2, 4 | inspects the faulty line first in the tie (optimistic, best case) |
| Modified competition ("1334") | 1, 3, 3, 4 | inspects it last (pessimistic, worst case) |
| Fractional / average | 1, 2.5, 2.5, 4 | random order (expected value) |

Experimental branch: lines 15, 16, 17, 19 are tied at ranks 1–4 → bug rank 1 / 2.5 / 4, EXAM 0.05% / 0.13% / 0.21% of 1,880 lines.

Why it matters for the thesis: windows remove lines, some of which may be tied with the bug. Under worst case, removing 30 of 50 tied lines moves the bug from 50 to 20. Under "1224" the bug is already at 1, so the same gain is invisible. "1224" was the policy suggested before this session.

Proposal: compute all three ranks per bug and let the group and advisor pick the headline one. Do not claim which policy the literature prefers until it is checked in the review.

## Test runners in BugsInPy (first command of each run_test.sh)

All 501 bugs: pytest family 375 (~75%: `pytest` 356, `py.test` 10, `python3 -m pytest` 9), `python -m unittest` 122 (~24%), tox 4.

Group list: thefuck 32 / luigi 33 / httpie 5 → pytest; tornado 16 / scrapy 40 / black 23 → unittest; cookiecutter 4 → tox.

## Plan B: feasibility spike and open design decisions

Overview doc for the group and advisor: Claude Doc "SFL — Plano B: visão geral" (https://claude.ai/code/artifact/8e89a2bf-56ba-45e6-91f1-b18ae4c50556). It covers the pipeline diagram, 5 modules (~300 lines), reused tools, and hours (Python 23–37 h, +unittest 4–10 h, +Java 10–20 h → 37–67 h). Main risk: per-bug environment.

### Spike (agent's scratch container only; the user still has to redo it in the lab)

```bash
pip install pytest-cov==4.1.0 coverage==7.2.7 pytest-json-report==1.5.0 pytest-metadata==1.11.0
pytest tests -q --cov=thefuck --cov-context=test --cov-report= --json-report --json-report-file=outcomes.json -p no:cacheprovider
coverage json --show-contexts -o coverage.json
```

- pytest-cov 4.1.0 is the last release for Python 3.7 (requires pytest >= 4.6, coverage >= 5.2.1). pytest stays 5.4.2.
- Context label = `<pytest nodeid incl. [params]>|<setup|run|teardown>`, matching pytest-json-report `nodeid` exactly (plus the phase suffix).
- pip_unknown_command.py: line 15 → both cases; lines 17 and 19 → only the passing `instatl` case. This confirms exact attribution (the experimental CharmFL credited 17 and 19 to the failing case).
- Full suite with per-case contexts: 9 s on the container filesystem. The result is 1 failed, 1652 passed, 62 skipped, 1 deselected.
- coverage.json per file: `executed_lines`, `missing_lines`, `excluded_lines`, `summary`, `contexts` (line → list of labels). `executed_lines` is statement-normalized (no 16); `contexts` is raw and also has continuation lines.
- Counts: 194 files; 3,272 statements; 2,802 executed; 1,485 executed by at least one test case; 1,317 import-only (empty label only); 19 setup-only. Marks: run 34,057 / setup 1,737 / empty 1,426. 531 context lines not in `executed_lines`. The failing case's setup executes `thefuck/conf.py:15`.

### Open design decisions (proposals, pending group/advisor)

| # | Question | thefuck-1 evidence | Proposal |
|---|---|---|---|
| 1 | Phases: does a line executed only in a case's setup/teardown count for that case? | Failing case's setup runs conf.py:15; 19 setup-only lines | Merge setup + run + teardown per nodeid |
| 2 | Empty context (code run at import/collection, no test active) | Lines 1, 2, 3, 6, 7, 14 of pip_unknown_command.py; 1,317 of 2,802 executed statements | Ignore the empty label (ef = ep = 0); never credit it to all tests |
| 3 | Continuation lines | Line 16 carries the same two cases as 15; 531 such lines | Fold the labels into the statement's first line |
| 4 | Rankable set and EXAM denominator | Bug at 2nd → 0.06% / 0.07% / 0.13% for 3,272 / 2,802 / 1,485 lines | Statements executed by >= 1 test case; denominator from full, also for windows |
| 5 | Tie policy | Experimental branch: 1 / 2.5 / 4 | Compute all three; advisor picks the headline |
| 6 | unittest projects (tornado, scrapy, black) | 24% of BugsInPy bugs | pytest for all, validated per project against the official run_test.sh on buggy and fixed; native adapter as fallback |

## Decisions

| Decision | Status |
|---|---|
| Manual checkout instead of bugsinpy-checkout/compile | adopted |
| Docker (`python:<version>` images) run from Git Bash; files on the Windows lab folder | adopted |
| Clone with `-c core.autocrlf=false` | adopted |
| Drop the `-e git+` line; `pip install -e . --no-deps` | adopted |
| Tests failing on fixed = broken by environment; deselect in both versions if not the bug test, not executing the faulty file, and few (threshold TBD); record per bug | proposed, pending group/advisor |
| Plan B: per-case coverage (pytest-cov `--cov-context=test`, verified in docs and in the spike) + own counts/formulas; CharmFL kept as evidence | proposed, pending |
| Plan B design decisions 1–4 (phases, empty context, continuation lines, rankable set / EXAM denominator) | proposed, pending (see table above) |
| Single pytest pipeline for unittest projects, validated per project (buggy/fixed results vs official runner), native runner as fallback | proposed, pending |
| Tie policy (best "1224" vs average vs worst) | open; "1224" was the previous choice and is the most optimistic; proposal: compute all three (see "Tie policy") |
| Normalize lines to statement first line | proposed, pending |

Earlier decisions that still hold: the whole suite always runs; windows filter lines after collection (they only remove competitors); EXAM denominator = rankable lines of full; round scores to 12 decimals before ranking; bug position = best-ranked faulty line.

## Open items and next steps

1. The user reviews and shares the Claude Docs "SFL — achados do thefuck-1" (https://claude.ai/code/artifact/7f4d3bd1-9855-4635-93e0-a90669b46d18) and "SFL — Plano B: visão geral" with the group and Prof. Higor. Both are private until he shares them.
2. Plan B on thefuck-1: the user redoes the spike commands in the lab and records them in the runbook (section 12.1 of `thefuck-1-runbook-pt-br.md`).
3. The user writes the counts + three formulas, validated on the toy example (4 lines × 3 tests, bug at L3; Ochiai L1≈0.58, L2≈0.71, L3=1.0, L4=0; EXAM 1/4). Then ranking, window filter, Top-n, EXAM.
4. Performance: run suites on the container filesystem (copy-in or a volume) instead of the bind mount.
5. Candidate replication with a better-presented project: httpie (pytest, 5 bugs, Python 3.7.3, tests/ at root). Its BugsInPy failing tests look non-parametrized, so CharmFL v1.9.3 may score them. Not verified.
6. **Done 2026-10-04, see `csv-1-agent-context.md`:** Csv-1 reproduced in Docker; Jaguar2 (master `c5465a4`) works, exact per-test spectrum, no plan B for Java. Original note: Java side: Defects4J Csv-1 (needs Linux; Defects4J 3.0.1 requires Java 11, git, svn, perl, cpanm, TZ=America/Los_Angeles). **Jaguar has NOT been tested yet** (the user flagged this). Same order as Python: first a time-boxed test of Jaguar on Csv-1, checking whether the ranking finds the bug and whether test cases are dropped or approximated. If Jaguar works, the Java adapter only converts its output into the common spectrum format. Per-test coverage (GZoltar, or JaCoCo test by test) only if Jaguar fails. Check the official Jaguar docs before giving install commands.
