# coverage.py Python fixture

This fixture fixes Python 3.12, coverage.py 7.13.4, and pytest 8.3.5 for T10.
The native configuration uses `run.include`, so it changes collection without
changing the pytest invocation: the complete fixture suite runs for baseline
and restricted probes. `selected.py` has one excluded line, `unselected.py`
is never executed, and `empty.py` has no executable lines.

The inventory and normalized CSV rows use coverage.py's native executable,
executed, missing, and excluded line sets. Eligible lines are the union of
executed and missing lines; excluded lines are not in that denominator. The
adapter does not calculate Python statements from a counter name or parse the
source code itself. Branch fields remain empty because this fixed profile does
not enable branch coverage.

The versioned JSON reports are offline parser fixtures, not capability evidence.
The Docker test must finish on a Linux Docker daemon before the pinned recipe,
filter binding, and native report can be treated as validated.
