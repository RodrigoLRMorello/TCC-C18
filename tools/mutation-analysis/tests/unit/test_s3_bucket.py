"""Bucket preparation uses fake AWS responses; no account or credentials required."""

import copy
import json
import runpy
import unittest

from support.paths import COMPONENT


SCRIPT = runpy.run_path(str(COMPONENT / "aws/prepare-s3-bucket.py"))


class BucketCli:
    profile = "synthetic-profile"

    def __init__(self, create_error=None, corrupt=None):
        self.calls = []
        self.documents = {}
        self.create_error = create_error
        self.corrupt = corrupt

    def call(self, service, operation, payload):
        self.calls.append((service, operation, copy.deepcopy(payload)))
        if service == "sts":
            return {"Account": "111111111111"}
        if operation == "create-bucket":
            if self.create_error:
                raise SCRIPT["AwsError"](operation, self.create_error)
            return {}
        if operation.startswith("put-"):
            self.documents[operation[4:]] = {key: value for key, value in payload.items()
                                             if key not in {"Bucket", "ExpectedBucketOwner"}}
            return {}
        name = operation[4:]
        if name == "bucket-location":
            return {"LocationConstraint": "us-east-2"}
        if name == "bucket-policy-status":
            return {"PolicyStatus": {"IsPublic": False}}
        document = copy.deepcopy(self.documents[name])
        if name == "bucket-lifecycle-configuration":
            document = document["LifecycleConfiguration"]
        if name == "bucket-tagging":
            document = document["Tagging"]
        if name == "bucket-encryption":
            document["ServerSideEncryptionConfiguration"]["Rules"][0]["BucketKeyEnabled"] = False
        if name == self.corrupt:
            document["PublicAccessBlockConfiguration"]["BlockPublicPolicy"] = False
        return document


class S3BucketTests(unittest.TestCase):
    def test_create_and_readback_use_region_account_owner_and_private_settings(self):
        client = BucketCli()
        result = SCRIPT["prepare_bucket"](client)
        self.assertEqual(result["state"], "configured")
        self.assertEqual(result["transport_uri"], "s3://tcc-c18-mutation-111111111111-us-east-2/mutation")
        for _, operation, payload in client.calls:
            if operation == "create-bucket":
                self.assertEqual(payload["CreateBucketConfiguration"], {"LocationConstraint": "us-east-2"})
                self.assertEqual(payload["ObjectOwnership"], "BucketOwnerEnforced")
            elif operation != "get-caller-identity":
                self.assertEqual(payload["ExpectedBucketOwner"], "111111111111")
        self.assertTrue(all(result["configuration"]["public-access-block"]["PublicAccessBlockConfiguration"].values()))

    def test_existing_owned_bucket_is_configured_but_other_create_errors_stop(self):
        self.assertEqual(SCRIPT["prepare_bucket"](BucketCli("BucketAlreadyOwnedByYou"))["state"], "configured")
        for code in ("BucketAlreadyExists", "AccessDenied", "ExpiredToken"):
            client = BucketCli(code)
            with self.subTest(code=code), self.assertRaises(SCRIPT["AwsError"]):
                SCRIPT["prepare_bucket"](client)
            self.assertFalse(any(operation.startswith("put-") for _, operation, _ in client.calls))

    def test_readback_drift_prevents_success(self):
        with self.assertRaisesRegex(ValueError, "readback differs"):
            SCRIPT["prepare_bucket"](BucketCli(corrupt="public-access-block"))

    def test_policy_denies_http_without_granting_access_and_lifecycle_never_expires_objects(self):
        settings = SCRIPT["settings"]("synthetic-bucket")
        statement = json.loads(settings["bucket-policy"]["Policy"])["Statement"][0]
        self.assertEqual(statement["Effect"], "Deny")
        self.assertEqual(statement["Resource"], ["arn:aws:s3:::synthetic-bucket", "arn:aws:s3:::synthetic-bucket/*"])
        self.assertEqual(statement["Condition"]["Bool"], {"aws:SecureTransport": "false", "aws:PrincipalIsAWSService": "false"})
        rules = settings["bucket-lifecycle-configuration"]["LifecycleConfiguration"]["Rules"]
        self.assertEqual(len(rules), 1)
        self.assertEqual(rules[0]["AbortIncompleteMultipartUpload"]["DaysAfterInitiation"], 7)
        self.assertNotIn("Expiration", rules[0])
        self.assertNotIn("Transitions", rules[0])
