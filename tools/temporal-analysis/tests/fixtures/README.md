# Test fixtures

Fictitious documents used only by the tests of this package.

They are **not** qualified profiles. Versions (`0.0.0-fixture`), commands
(`fixture-command`, `fixture-benchmark`), URLs (`example.invalid`) and native
tokens are invented, the referenced recipes, schemas and catalogs do not exist,
and no evidence backs them. The implementation plan (task T02) requires that
fictitious scientific examples are identified as fixtures and never presented as
qualified profiles.

Real profiles, with verified versions, commands and evidence, are delivered by
the integration tasks (T07, T10 and T12 to T19).

| File | Document |
|---|---|
| `profiles/java-project-profile.json` | Project profile with one coverage, one mutation and one SFL tool |
| `manifests/manifest-qualified.json` | Qualified manifest written by `../manifest_fixtures.py` |
| `manifests/manifest-locked.json` | Locked manifest with the 30 conditions, written by `../manifest_fixtures.py` |
| `records/attempt-condition.json`, `records/attempt-qualification.json` | Attempt of an official condition and of a qualification proof |
| `records/native-exit.json` | Native exit receipt |
| `records/result-completed.json`, `records/result-without-native-start.json` | Completed result, and a technical failure before the native process started |
| `records/decision-request-environment-correction.json` | Environment correction request without a decision (pending) |
| `records/decision-request-pilot-go.json`, `records/decisions.json` | Go confirmation request and its approval |
| `records/history-evidence.json` | How the temporal scopes of a unit were mined |
| `inventories/*.json` | Coverage, test, entity and ground-truth inventories, operator catalog and mutation opportunities |
| `csv/*.csv` | One canonical example of each of the eight CSV datasets, written by hand |
| `oci/fixture.Dockerfile` | Minimal environment recipe used only by the container tests |

After changing `../manifest_fixtures.py`, rewrite the manifests from the
repository root with `python tools/temporal-analysis/tests/manifest_fixtures.py`.

The Git repositories of the history tests are not stored here: `../git_fixtures.py`
builds them in temporary folders, from snapshots declared in the tests.
