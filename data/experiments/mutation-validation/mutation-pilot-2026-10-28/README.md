# Two-VM pilot recovery

Both official packages were imported from S3 and restored on Linux at their
original absolute workspace paths. Each audit ran with the archived controller
and returned `verified`, `accepted` and `evidence_unchanged=true`.

- [HTTPX restoration](httpx-restoration.json)
- [Commons CSV restoration](commons-csv-restoration.json)
- [Validation summary](validation.json)
- [HTTPX scientific package](../../mutation/mutation-pilot-2026-10-28/httpx/attempt-1/README.md)
- [Commons CSV scientific package](../../mutation/mutation-pilot-2026-10-28/commons-csv/attempt-1/README.md)

These receipts are outside the sealed packages and do not replace their
scientific decisions or native evidence. The validation summary binds the
package manifests, restoration receipts and technical test result by SHA-256.
