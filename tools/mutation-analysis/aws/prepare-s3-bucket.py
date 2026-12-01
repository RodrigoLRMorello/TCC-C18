"""Prepare the dedicated research bucket with AWS CLI v2; never upload or delete evidence."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


REGION = "us-east-2"
PREFIX = "mutation/"


class AwsError(RuntimeError):
    def __init__(self, operation: str, code: str):
        self.code = code
        super().__init__(f"AWS {operation} failed: {code}")


class AwsCli:
    def __init__(self, profile: str):
        self.profile = profile

    def call(self, service: str, operation: str, payload: dict[str, object]) -> dict[str, object]:
        with tempfile.TemporaryDirectory(prefix="tcc-s3-setup-") as temporary:
            path = Path(temporary) / "input.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            command = ["aws", "--no-cli-pager", "--no-cli-auto-prompt", "--profile", self.profile,
                       "--region", REGION, "--cli-connect-timeout", "15", "--cli-read-timeout", "30",
                       service, operation, "--cli-input-json", f"file://{path.as_posix()}", "--output", "json"]
            result = subprocess.run(command, capture_output=True, check=False, timeout=180,
                                    env={**os.environ, "AWS_RETRY_MODE": "standard", "AWS_MAX_ATTEMPTS": "3"})
        if result.returncode:
            match = re.search(rb"An error occurred \(([A-Za-z0-9]+)\)", result.stderr)
            code = match.group(1).decode("ascii") if match else "check-session-and-permissions"
            raise AwsError(operation, code)
        return json.loads(result.stdout) if result.stdout.strip() else {}


def settings(bucket: str) -> dict[str, dict[str, object]]:
    arn = f"arn:aws:s3:::{bucket}"
    policy = {"Version": "2012-10-17", "Statement": [{
        "Sid": "RequireHttps", "Effect": "Deny", "Principal": "*", "Action": "s3:*",
        "Resource": [arn, arn + "/*"],
        "Condition": {"Bool": {"aws:SecureTransport": "false", "aws:PrincipalIsAWSService": "false"}},
    }]}
    return {
        "public-access-block": {"PublicAccessBlockConfiguration": {
            "BlockPublicAcls": True, "IgnorePublicAcls": True,
            "BlockPublicPolicy": True, "RestrictPublicBuckets": True}},
        "bucket-ownership-controls": {"OwnershipControls": {"Rules": [{"ObjectOwnership": "BucketOwnerEnforced"}]}},
        "bucket-encryption": {"ServerSideEncryptionConfiguration": {"Rules": [{
            "ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}]}},
        "bucket-lifecycle-configuration": {"LifecycleConfiguration": {"Rules": [{
            "ID": "abort-incomplete-multipart", "Status": "Enabled", "Filter": {"Prefix": PREFIX},
            "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": 7}}]}},
        "bucket-policy": {"Policy": json.dumps(policy)},
        "bucket-tagging": {"Tagging": {"TagSet": [
            {"Key": "Project", "Value": "TCC-C18"}, {"Key": "Track", "Value": "mutation"},
            {"Key": "ManagedBy", "Value": "prepare-s3-bucket"}]}},
    }


def prepare_bucket(client: AwsCli) -> dict[str, object]:
    identity = client.call("sts", "get-caller-identity", {})
    account = identity["Account"]
    if not isinstance(account, str) or not re.fullmatch(r"[0-9]{12}", account):
        raise ValueError("STS returned an invalid account identifier")
    bucket = f"tcc-c18-mutation-{account}-{REGION}"
    try:
        client.call("s3api", "create-bucket", {"Bucket": bucket,
                    "CreateBucketConfiguration": {"LocationConstraint": REGION},
                    "ObjectOwnership": "BucketOwnerEnforced"})
    except AwsError as error:
        if error.code != "BucketAlreadyOwnedByYou":
            raise
    target = {"Bucket": bucket, "ExpectedBucketOwner": account}
    desired = settings(bucket)
    for name, payload in desired.items():
        client.call("s3api", "put-" + name, {**target, **payload})

    observed = {name: client.call("s3api", "get-" + name, target) for name in desired}
    location = client.call("s3api", "get-bucket-location", target)
    public_status = client.call("s3api", "get-bucket-policy-status", target)
    if location.get("LocationConstraint") != REGION or public_status["PolicyStatus"]["IsPublic"]:
        raise ValueError("bucket region or public-access status differs from the expected configuration")
    for name, payload in desired.items():
        if name == "bucket-policy":
            valid = json.loads(observed[name]["Policy"]) == json.loads(payload["Policy"])
        elif name == "bucket-encryption":
            rules = observed[name]["ServerSideEncryptionConfiguration"]["Rules"]
            valid = len(rules) == 1 and rules[0]["ApplyServerSideEncryptionByDefault"] == {"SSEAlgorithm": "AES256"}
        elif name == "bucket-lifecycle-configuration":
            valid = observed[name]["Rules"] == payload["LifecycleConfiguration"]["Rules"]
        elif name == "bucket-tagging":
            valid = sorted(observed[name]["TagSet"], key=lambda tag: tag["Key"]) == sorted(
                payload["Tagging"]["TagSet"], key=lambda tag: tag["Key"])
        else:
            key = next(iter(payload))
            valid = observed[name][key] == payload[key]
        if not valid:
            raise ValueError(f"bucket readback differs from requested configuration: {name}")
    return {"schema_version": 1, "state": "configured", "account_id": account,
            "profile": client.profile, "bucket": bucket, "region": REGION,
            "transport_uri": f"s3://{bucket}/{PREFIX.rstrip('/')}",
            "configuration": observed, "location": location, "public_status": public_status}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--output", type=Path, required=True, help="New local readback receipt, without credentials")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output already exists; choose a new configuration receipt")
    try:
        document = prepare_bucket(AwsCli(args.profile))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(document, sort_keys=True, indent=2) + "\n")
        print(f"Bucket configured and read back: {document['transport_uri']}; receipt: {args.output}")
        return 0
    except (AwsError, OSError, ValueError, KeyError, subprocess.TimeoutExpired) as error:
        print(f"blocked: {error}; no bucket or evidence was deleted")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
