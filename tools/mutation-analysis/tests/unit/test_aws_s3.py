"""Actual child-process streaming and AWS error handling without credentials/network."""

import hashlib
import subprocess
import sys
import unittest
from unittest.mock import patch

from mutation_analysis.infrastructure.aws_s3 import AwsS3, S3Error, split_uri


class AwsS3Tests(unittest.TestCase):
    def test_plain_s3_uris_reject_credentials_traversal_and_shell_like_paths(self):
        self.assertEqual(split_uri("s3://research-bucket/path/to/results/"), ("research-bucket", "path/to/results"))
        for uri in ("https://bucket/path", "s3://user:secret@bucket/path", "s3://bucket/../path",
                    "s3://bucket/a//b", "s3://bucket/a?token=secret", "s3://bucket/a#fragment",
                    "s3://bucket/a\\b", "s3://bucket/a\nb", "s3://[invalid/path"):
            with self.subTest(uri=uri), self.assertRaises(S3Error):
                split_uri(uri)

    def test_missing_object_is_distinguished_from_access_denied_and_generic_failures(self):
        client = AwsS3(profile="profile with spaces", region="us-east-2")
        for code in ("404", "NoSuchKey", "NotFound", "AccessDenied", "NoSuchBucket", "ExpiredToken", "Other"):
            error = f"An error occurred ({code}) when calling HeadObject: secret diagnostic".encode()
            with self.subTest(code=code), patch("subprocess.run", return_value=subprocess.CompletedProcess([], 1, stderr=error)) as run:
                if code in {"404", "NoSuchKey", "NotFound"}:
                    self.assertFalse(client.exists("s3://research-bucket/file"))
                else:
                    with self.assertRaises(S3Error) as caught:
                        client.exists("s3://research-bucket/file")
                    self.assertNotIn("secret", str(caught.exception))
                arguments = run.call_args.args[0]
                self.assertIn("profile with spaces", arguments)
                self.assertNotIn("shell", run.call_args.kwargs)
                self.assertEqual(run.call_args.kwargs["env"]["AWS_MAX_ATTEMPTS"], "3")

    def test_missing_cli_and_metadata_timeout_are_actionable(self):
        for error, message in ((FileNotFoundError(), "AWS CLI v2"),
                               (subprocess.TimeoutExpired("aws", 1), "timed out")):
            with self.subTest(error=type(error)), patch("subprocess.run", side_effect=error):
                with self.assertRaisesRegex(S3Error, message):
                    AwsS3().exists("s3://research-bucket/file")

    def test_streaming_hashes_many_blocks_without_a_second_complete_file(self):
        content = b"abcd" * (1024 * 1024)
        command = [sys.executable, "-B", "-c", "import sys; sys.stdout.buffer.write(b'abcd' * (1024 * 1024))"]
        with patch.object(AwsS3, "_command", return_value=command):
            self.assertEqual(AwsS3().digest("s3://research-bucket/file", len(content)),
                             (hashlib.sha256(content).hexdigest(), len(content)))

    def test_stream_limits_timeout_and_stderr_do_not_hang_or_publish(self):
        commands = [
            ([sys.executable, "-B", "-c", "print('excess bytes')"], 1, "exceeds"),
            ([sys.executable, "-B", "-c", "import sys; sys.stderr.write('secret'); sys.exit(1)"], 100, "UnknownError"),
            ([sys.executable, "-B", "-c", "import time; time.sleep(30)"], 100, "timed out"),
        ]
        for command, limit, message in commands:
            timeout = 0.2 if message == "timed out" else 10
            with self.subTest(message=message), patch.object(AwsS3, "_command", return_value=command), \
                    patch("mutation_analysis.infrastructure.aws_s3.TIMEOUT_SECONDS", timeout):
                with self.assertRaisesRegex(S3Error, message) as caught:
                    AwsS3().digest("s3://research-bucket/file", limit)
                self.assertNotIn("secret", str(caught.exception))

    def test_receipt_conditional_create_only_tolerates_existing_object(self):
        for code in ("PreconditionFailed", "412", "AccessDenied"):
            with self.subTest(code=code), patch("subprocess.run", return_value=subprocess.CompletedProcess(
                    [], 1, stderr=f"An error occurred ({code})".encode())) as run:
                if code == "AccessDenied":
                    with self.assertRaises(S3Error):
                        AwsS3().publish_receipt(b"{}", "s3://research-bucket/transfer.json")
                else:
                    AwsS3().publish_receipt(b"{}", "s3://research-bucket/transfer.json")
                self.assertIn("--if-none-match", run.call_args.args[0])
