# Commons Text offline test adaptations

Anchor: `5486450b1c004dd4ac8a390e4a59614f58657906`.

The research keeps the fixed 8 GiB workers and Docker's network isolation. Only
three test methods are disabled with JUnit's method-level `@Disabled`:

| Class | Method | Reason |
| --- | --- | --- |
| `TextStringBuilderTest` | `testOutOfMemoryError` | Upstream documents at least 7 GiB; the first allocation precedes its memory-abort handler |
| `StringSubstitutorWithInterpolatorStringLookupTest` | `testDnsLookupAddress` | Resolves the external domain `apache.org` |
| `lookup.UrlStringLookupTest` | `testHttpScheme` | Fetches external Apache and Google HTTPS pages |

`disable-memory-test.patch` and `disable-network-tests.patch` preserve the exact
changes and skip reasons. `original-tests.sha256` and `adapted-tests.sha256`
identify the complete contents of the three files. `prepare-tests` accepts only
the original set or the exact adapted set. It verifies both patches before
writing and verifies the adapted hashes afterwards. Unexpected or partially
adapted files are rejected. All other methods, including `testOutOfMemoryError2`
and `testOutOfMemoryError3`, remain unchanged; no test class is excluded.

## Local name resolution

The previous isolated baseline had 18 errors: 16 needed the container's own
hostname and two needed external DNS/HTTPS. `run-maven` now writes a temporary
hosts file mapping the actual container hostname and `localhost` to loopback.
It sets `JAVA_TOOL_OPTIONS=-Djdk.net.hosts.file=/tmp/commons-text-hosts`, retaining
any existing Java options, so Maven, Surefire and PIT child JVMs use the same
resolver. The [JDK documents this hosts-file mechanism for testing](https://docs.oracle.com/en/java/javase/21/core/java-networking.html).
External hostnames are not mapped, and the controller still enforces
`--network none`. The resolver applies to Maven's `--offline`/`-o` commands;
all frozen baseline, mapping and PIT commands use `--offline`. Image preparation
uses the system resolver so Maven can download dependencies. No test assertion,
production source or controller is changed
to resolve the local hostname. The 16 local lookup tests remain enabled.

This follows the HTTPX recipe's offline-suite approach. HTTPX already provides
a `network` marker; Commons Text does not, so its two external methods require
an explicit, documented patch.

## Execution and reproduction

Image preparation, baseline, mapping compilation and `run-pit` all use
`run-maven`, applying the same patches; offline analysis commands also use the
same local resolver. The controller first
verifies the pristine anchor and runs commands in disposable copies. The
original checkout and source archive remain intact. Every temporal window uses
the same adapted suite and operators; these three exclusions must be disclosed
when interpreting mutation scores and execution times.

The reproduction package captures the complete build context, frozen commands
and image. Earlier attempts remain preserved. This is an authorized
project-specific adaptation, not a general rule to skip failing tests.

Regression check: mount this directory read-only at `/opt/mutation` in the Linux
controller image and run `python -B /opt/mutation/check-test-adaptations.py`.
The checks cover exact method-only changes, idempotency and refusal of divergent
or partially adapted sources.

The [memory-only attempt](../../../../data/experiments/mutation-validation/README.md#arquivo-historico) (`commons-text-memory-test-2026-11-01/README.md`)
preserves the original network failure. The [offline preparation record](../../../../data/experiments/mutation-validation/README.md#arquivo-historico) (`commons-text-offline-2026-11-01/README.md`)
confirms a successful baseline: 1,989 tests, zero failures/errors and six skips.
The [Unicode-reader follow-up](../../../../data/experiments/mutation-validation/README.md#arquivo-historico) (`commons-text-unicode-2026-11-02/README.md`)
preserves the restricted correction and a fresh successful local qualification
with the total 60-second mutant budget. Its baseline recorded 1,989 tests,
zero failures/errors and six skips. The five native enumerations and PIT sample
completed; automatic readiness is bound to that local environment. A new VM
preparation must establish its own readiness before official collection.
