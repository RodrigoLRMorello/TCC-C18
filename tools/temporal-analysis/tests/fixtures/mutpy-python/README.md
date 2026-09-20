# MutPy capability fixture

This fixture records the real T13 qualification of MutPy 0.6.1 on the first
reached Python candidate, `tornadoweb/tornado` at commit
`98fa527474b163b344001b5477c8347e7be2566b`. The Linux OCI image is fixed by
digest in `mutpy-0.6.1-tornado-qualification.json`; it uses Python 3.11.14,
pytest 8.3.5, coverage.py 7.13.4, and the candidate's official `full`
dependencies.

The original complete suite passed with 1,314 tests and 6 skips. Installation,
MutPy syntax compilation, the pytest runner, and the complete native catalog of
27 operators also passed. The qualification nevertheless fails at the
mandatory opportunity-enumeration requirement. MutPy's native `IOD` operator
raises `AttributeError: 'If' object has no attribute 'name'` while visiting
`tornado/platform/asyncio.py`. `iod-asyncio-diagnostic.stderr.log` reproduces
the same error with that file as the only target.

`mutpy_native.py` is a qualification-only probe over MutPy's own registry and
AST mutator. It intentionally has no mutation execution or normalization path.
The failed enumeration means target filtering and the per-mutant format were
not accepted, no MutPy adapter or approved project profile exists, and T14 is
permitted.

The `raw/` directory preserves command receipts, stdout/stderr, the exact full
filter, the isolated diagnostic filter, the native catalog, runtime versions,
and the baseline result. Empty log files are retained because they are outputs
of successful commands, not missing evidence.
