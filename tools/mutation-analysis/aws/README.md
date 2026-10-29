# AWS preparation scripts

For the two-worker coordinator, see the
[batch guide](../../../docs/tracks/mutation/two-vm-coordination-pt-br.md).
Concrete HTTPX/Commons CSV inputs are in
[`pilot-2026-10-28/`](pilot-2026-10-28/README.md). Its pending draft is not
launch-ready until real AWS bindings and an SSH key path are supplied.
`batch.example.json` selects existing instances; alternatively each worker may
reference a filled `worker-launch.example.json`. Values are placeholders.
`bootstrap-batch.sh` prepares worker directories, requires AWS CLI v2 with
conditional writes and grants only the exact host shutdown command through
sudo. Initial Docker installation delegates to `bootstrap-vm.sh`; the dispatcher
reconnects before execution. Neither script stores operator credentials. The
scripts in this directory delegate to the packaged recipes under
`mutation_analysis/infrastructure/batch/`, which also work after installation.

`bootstrap-vm.sh` installs host tools on a fresh Ubuntu EC2 instance. It does
not run experiments. `prepare-s3-bucket.py` prepares only the dedicated research
bucket, using AWS CLI v2 and a previously authenticated profile.

From the project root:

```sh
python -B tools/mutation-analysis/aws/prepare-s3-bucket.py --profile tcc --output qualification-artifacts/s3-bucket-2026-10-25/bucket.json
```

The bucket name is `tcc-c18-mutation-<account-id>-us-east-2`, derived from STS.
The transport prefix is `mutation/`. Preparation sets public access blocking,
bucket-owner-enforced ownership, SSE-S3, HTTPS enforcement, project tags and
abortion of incomplete multipart uploads under the prefix after seven days.
It does not expire completed objects, enable paid log destinations, attach IAM
policies, upload packages, launch instances or delete resources.

Every bucket configuration operation checks the expected owning account.
An existing bucket with the same name owned by that account is reconciled to
these settings; a name owned elsewhere or another AWS error stops preparation.
Do not use this dedicated name for unrelated storage. A partially configured
bucket is retained on failure and the same command can be retried with a new
receipt path. An existing local receipt is never overwritten.

The script reads configuration back from AWS and writes its receipt only after
the checks pass. Authentication, IAM permissions and account availability must
already permit the calls. AWS CLI errors are reported without raw credential
diagnostics. No AWS login or account-plan change is automatic.

Preparation and reconfiguration use AWS API requests. Subsequent storage,
requests and downloads have their own usage costs; see the official
[S3 pricing](https://aws.amazon.com/s3/pricing/). CloudTrail data events, access
logging and CloudWatch request monitoring may be added separately after their
scope and costs are selected.

See the [transport contract](../../../docs/tracks/mutation/s3-transport-pt-br.md).
