# AWS execution

The coordinator uses AWS CLI, SSH/tmux and S3. Start from batch.example.json and
[the project inputs](../projects/README.md). Instance IDs and key paths in the
example are placeholders. Keep local bindings and private keys outside Git.

bootstrap-batch.sh prepares directories, Docker, tmux, Git and AWS CLI on an
Ubuntu worker. The Python coordinator freezes the inputs before dispatch.
prepare-s3-bucket.py prepares a dedicated private bucket with HTTPS requirements
and incomplete-multipart cleanup. It does not upload experiment evidence.

Use an EC2 role limited to the batch object prefixes. No DeleteObject permission
is required by collection. The launcher records preparation, official execution
and automatic acceptance separately from verified archival. See the
[operational guide](../../../docs/tracks/mutation/two-vm-coordination-pt-br.md).
