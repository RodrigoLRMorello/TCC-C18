# Cosmic Ray capability fixture

This fixture records the real T14 qualification of Cosmic Ray 8.7.0 on the
first reached Python candidate, `tornadoweb/tornado` at commit
`98fa527474b163b344001b5477c8347e7be2566b`. It follows the documented MutPy
failure in `raw/mutpy-0.6.1-tornado-qualification.json`. The Linux OCI image
is fixed by digest in `cosmic-ray-8.7.0-tornado-qualification.json`; it uses
Python 3.11.14, pytest 8.3.5, coverage.py 7.13.4, and the candidate's official
`full` dependencies.

Installation, syntax compilation, and the Cosmic Ray baseline over
`tornado.test.escape_test` passed. `cosmic-ray operators` reports 213 native
operators. A real `cosmic-ray init` over the exact filtered file
`tornado/escape.py` created 483 pending mutations without running mutant tests,
so the session supplies native paths, positions, operator names, occurrences,
and file-level filter evidence.

The tool nevertheless fails the mandatory complete-catalog requirement. Its
catalogue contains `core/VariableReplacer` and `core/VariableInserter`, but the
normal session omits them. Declaring both with empty arguments makes the native
initializer fail because `VariableReplacer` requires a caller-supplied
`cause_variable`; there is no native operation to derive an exhaustive,
non-arbitrary parameter set. Supplying identifiers by a text heuristic would
alter the method, so no Cosmic Ray adapter or approved project profile exists
and T15 is permitted.

The fixture preserves raw command receipts, stdout/stderr, the native SQLite
session, the frozen filter configuration, and the copied MutPy failure
reference. Empty logs are retained because they are successful native outputs,
not missing evidence.
