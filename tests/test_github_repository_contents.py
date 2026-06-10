from __future__ import annotations

import base64
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from repository_validation.github_repository_contents import (
    get_blob_content,
    get_file_content,
    get_raw_file_content,
)


class TestGithubRepositoryContents(unittest.TestCase):
    @mock.patch("repository_validation.github_repository_contents.subprocess.run")
    def test_get_file_content_keeps_contents_request_as_get(self, subprocess_run: mock.Mock) -> None:
        encoded = base64.b64encode(b"def test_value():\n    assert True\n").decode("ascii")
        subprocess_run.return_value = mock.Mock(
            returncode=0,
            stdout=json.dumps({"content": encoded, "encoding": "base64"}),
            stderr="",
        )

        content = get_file_content("example", "repo", "tests/test_api.py", "main")

        self.assertIn("def test_value", content)
        command = subprocess_run.call_args.args[0]
        self.assertEqual(command[:4], ["gh", "api", "--method", "GET"])
        self.assertIn("-f", command)
        self.assertIn("ref=main", command)

    @mock.patch("repository_validation.github_repository_contents.subprocess.run")
    def test_get_blob_content_downloads_by_sha(self, subprocess_run: mock.Mock) -> None:
        encoded = base64.b64encode(b"@Test\nvoid value() {}\n").decode("ascii")
        subprocess_run.return_value = mock.Mock(
            returncode=0,
            stdout=json.dumps({"content": encoded, "encoding": "base64"}),
            stderr="",
        )

        content = get_blob_content("example", "repo", "abc123")

        self.assertIn("@Test", content)
        command = subprocess_run.call_args.args[0]
        self.assertEqual(command, ["gh", "api", "repos/example/repo/git/blobs/abc123"])

    @mock.patch("repository_validation.github_repository_contents.urlopen")
    def test_get_raw_file_content_uses_raw_github_url(self, urlopen_mock: mock.Mock) -> None:
        response = mock.Mock()
        response.__enter__ = mock.Mock(return_value=io.BytesIO(b"def test_value():\n    pass\n"))
        response.__exit__ = mock.Mock(return_value=None)
        urlopen_mock.return_value = response

        content = get_raw_file_content("example", "repo", "tests/test_api.py", "feature/test")

        self.assertIn("def test_value", content)
        request = urlopen_mock.call_args.args[0]
        self.assertEqual(
            request.full_url,
            "https://raw.githubusercontent.com/example/repo/feature%2Ftest/tests/test_api.py",
        )


if __name__ == "__main__":
    unittest.main()
