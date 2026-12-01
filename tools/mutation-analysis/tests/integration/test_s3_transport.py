"""Sealed packages cross a fake S3 boundary and the real verifier/importer."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from mutation_analysis.cli import main
from mutation_analysis.infrastructure.aws_s3 import S3Error
from mutation_analysis.infrastructure.package_transport import import_s3_package, upload_package
from mutation_analysis.reproducibility.archive import verify_package
from mutation_analysis.reproducibility.manifest import inventory, json_bytes, tree_sources
from mutation_analysis.reproducibility.package import create_package
from support.reproducibility import ImageTransport, package_fixture
from support.s3 import MemoryS3


class S3TransportTests(unittest.TestCase):
    def package(self, *, language="python", complete=False):
        parent, workspace, config_path, output, _ = package_fixture(
            self, language, complete=complete)
        image = ImageTransport()
        package = parent / "package"
        with patch("mutation_analysis.reproducibility.package.run_command", side_effect=image.run):
            create_package(config_path, output, workspace, package, batch_id="batch-1", attempt_id="attempt-1",
                           kind="official" if complete else "diagnostic")
        self.store = MemoryS3()
        self.client = self.enterContext(patch("mutation_analysis.infrastructure.package_transport.AwsS3",
                                              return_value=self.store))
        self.package_path, self.parent = package, parent
        self.receipt = parent / "controls/s3.json"
        return package

    def upload(self):
        return upload_package(self.package_path, "s3://research-bucket/mutation", self.receipt,
                              profile="research", region="us-east-2")

    def test_java_and_python_automatic_packages_keep_acceptance_and_all_bytes(self):
        for language in ("java", "python"):
            with self.subTest(language=language):
                package = self.package(language=language, complete=True)
                before = inventory(tree_sources(package))
                uri = self.upload()
                imported = import_s3_package(uri, self.parent / "collection")
                self.assertEqual(inventory(tree_sources(imported)), before)
                self.assertEqual(inventory(tree_sources(package)), before)
                manifest = verify_package(imported)
                self.assertEqual(manifest["schema_version"], 3)
                self.assertEqual(json.loads((imported / "decision.json").read_text())["scientific_acceptance"], "accepted")
                project = manifest["project_id"]
                self.assertEqual(uri, f"s3://research-bucket/mutation/batch-1/{project}/attempt-1/transfer.json")
                self.assertEqual(imported, self.parent / "collection" / project / "batch-1/attempt-1")
                receipt = self.parent / "collection-transfers" / project / "batch-1/attempt-1/s3.json"
                self.assertEqual(receipt.read_bytes(), self.receipt.read_bytes())
                self.assertNotIn("responsible", receipt.read_text())

    def test_diagnostic_roundtrip_cli_and_idempotent_transport(self):
        package = self.package()
        output = io.StringIO()
        arguments = ["upload-package", "--package", str(package), "--destination", "s3://research-bucket/mutation",
                     "--receipt", str(self.receipt), "--profile", "research", "--region", "us-east-2"]
        with redirect_stdout(output):
            self.assertEqual(main(arguments), 0)
        self.client.assert_called_with(profile="research", region="us-east-2")
        uri = next(uri for uri in self.store.objects if uri.endswith("/transfer.json"))
        count = len(self.store.uploads)
        self.assertEqual(self.upload(), uri)
        self.assertEqual(len(self.store.uploads), count)
        with redirect_stdout(output):
            for _ in range(2):
                self.assertEqual(main(["import-s3-package", "--source", uri, "--destination", str(self.parent / "collection")]), 0)
        imported = next((self.parent / "collection").glob("*/*/*/manifest.json")).parent
        self.assertEqual(verify_package(imported)["kind"], "diagnostic")
        self.assertFalse((imported / "summary.json").exists())
        self.assertEqual(len((self.parent / "collection/catalog.csv").read_text().splitlines()), 2)

    def test_interrupted_upload_has_no_confirmation_and_retry_only_sends_missing_files(self):
        self.package()
        self.store.fail_after = 2
        with self.assertRaisesRegex(S3Error, "interrupted"):
            self.upload()
        self.assertEqual(len(self.store.objects), 2)
        self.assertFalse(self.receipt.exists())
        self.assertFalse(any(uri.endswith("/transfer.json") for uri in self.store.objects))
        self.store.fail_after = None
        self.upload()
        self.assertEqual(len(self.store.uploads), len(set(self.store.uploads)))

    def test_corrupt_readback_never_issues_confirmation_or_removes_source(self):
        package = self.package()
        before = inventory(tree_sources(package))
        with patch.object(self.store, "digest", return_value=("0" * 64, 1)):
            with self.assertRaisesRegex(S3Error, "bytes differ"):
                self.upload()
        self.assertFalse(self.receipt.exists())
        self.assertFalse(any(uri.endswith("/transfer.json") for uri in self.store.objects))
        self.assertEqual(before, inventory(tree_sources(package)))

    def test_corrupt_remote_files_and_manifest_are_not_imported_or_overwritten(self):
        self.package()
        uri = self.upload()
        document = json.loads(self.receipt.read_bytes())
        for name in ("manifest.json", "evidence.tar.gz"):
            with self.subTest(file=name):
                remote = f"{document['package_uri']}/{name}"
                original = self.store.objects[remote]
                self.store.objects[remote] = b"corrupted"
                with self.assertRaises(S3Error):
                    import_s3_package(uri, self.parent / "collection")
                with self.assertRaises(S3Error):
                    self.upload()
                self.assertEqual(self.store.objects[remote], b"corrupted")
                self.assertFalse((self.parent / "collection/catalog.csv").exists())
                self.store.objects[remote] = original

    def test_identity_conflict_does_not_upload_new_content(self):
        package = self.package()
        self.upload()
        count = len(self.store.uploads)
        (package / "README.md").write_bytes(b"different but sealed package\n")
        manifest_path = package / "manifest.json"
        manifest = json.loads(manifest_path.read_bytes())
        sources = tree_sources(package)
        sources.pop("manifest.json")
        manifest["files"] = inventory(sources)
        manifest_path.write_bytes(json_bytes(manifest))
        with self.assertRaises(S3Error):
            upload_package(package, "s3://research-bucket/mutation", self.parent / "other-receipt.json")
        self.assertEqual(len(self.store.uploads), count)

    def test_receipt_conflict_at_publication_leaves_no_local_confirmation(self):
        self.package()
        publish = self.store.publish_receipt

        def concurrent_writer(content, uri):
            document = json.loads(content)
            document["package_bytes"] += 1
            publish(json_bytes(document), uri)

        with patch.object(self.store, "publish_receipt", side_effect=concurrent_writer):
            with self.assertRaisesRegex(S3Error, "concurrent"):
                self.upload()
        self.assertFalse(self.receipt.exists())

    def test_missing_or_malformed_confirmation_cannot_import(self):
        self.package()
        uri = self.upload()
        valid = self.store.objects.pop(uri)
        for invalid in (None, b"{", b"[]", json_bytes({"state": "verified"}), valid.replace(b'"schema_version": 1', b'"schema_version": true')):
            with self.subTest(receipt=invalid):
                if invalid is not None:
                    self.store.objects[uri] = invalid
                with self.assertRaises(S3Error):
                    import_s3_package(uri, self.parent / "collection")
                self.assertFalse((self.parent / "collection/catalog.csv").exists())

    def test_receipt_totals_or_location_mismatch_is_rejected(self):
        self.package()
        uri = self.upload()
        valid = json.loads(self.store.objects[uri])
        for key, value in (("package_bytes", valid["package_bytes"] + 1), ("file_count", 200),
                           ("project_id", "another-project"), ("package_uri", "s3://another-bucket/package")):
            with self.subTest(field=key):
                self.store.objects[uri] = json_bytes({**valid, key: value})
                with self.assertRaises(S3Error):
                    import_s3_package(uri, self.parent / "collection")

    def test_local_receipt_conflicts_and_receipts_inside_package_fail_before_network(self):
        package = self.package()
        with self.assertRaisesRegex(S3Error, "outside"):
            upload_package(package, "s3://research-bucket", package / "transfer.json")
        self.receipt.parent.mkdir()
        self.receipt.write_bytes(b"existing evidence")
        with self.assertRaisesRegex(S3Error, "already exists"):
            self.upload()
        self.assertFalse(self.store.objects)
        self.assertEqual(self.receipt.read_bytes(), b"existing evidence")

    def test_cli_reports_transport_failure_without_traceback(self):
        self.package()
        output = io.StringIO()
        with redirect_stderr(output):
            code = main(["import-s3-package", "--source", "https://not-s3.invalid", "--destination", str(self.parent / "collection")])
        self.assertEqual(code, 1)
        self.assertIn("blocked:", output.getvalue())
