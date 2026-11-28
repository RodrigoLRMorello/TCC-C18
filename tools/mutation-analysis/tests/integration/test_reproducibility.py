"""Real Git, full canonical audits and fresh-process restoration at fake image I/O."""

from __future__ import annotations

import csv
import io
import json
import shutil
import subprocess
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from mutation_analysis.cli import main
from mutation_analysis.reproducibility.archive import create_archive, verify_package
from mutation_analysis.reproducibility.catalog import import_package
from mutation_analysis.reproducibility.manifest import PackageError, inventory, json_bytes, tree_sources
from mutation_analysis.reproducibility.package import create_package
from mutation_analysis.reproducibility.restore import restore_package
from support.reproducibility import ImageTransport, package_fixture


class ReproducibilityTests(unittest.TestCase):
    def image_boundary(self):
        transport = ImageTransport()
        stack = ExitStack()
        stack.enter_context(patch("mutation_analysis.reproducibility.package.run_command", side_effect=transport.run))
        stack.enter_context(patch("mutation_analysis.reproducibility.restore.run_command", side_effect=transport.run))
        self.addCleanup(stack.close)
        return transport

    def package(self, complete=True, language="python"):
        parent, workspace, config_path, output, config = package_fixture(self, language, complete=complete)
        transport = self.image_boundary()
        destination = parent / "package"
        create_package(config_path, output, workspace, destination, batch_id="batch-1", attempt_id="attempt-1",
                       kind="official" if complete else "diagnostic")
        return parent, workspace, config_path, output, config, destination, transport

    def test_python_and_java_roundtrip_preserve_native_bytes_and_use_archived_controller(self):
        for language in ("python", "java"):
            with self.subTest(language=language):
                parent, workspace, _, output, config, package, transport = self.package(language=language)
                before = inventory(tree_sources(output / config.project_id))
                manifest = verify_package(package)
                self.assertEqual(manifest["kind"], "official")
                self.assertIn("documentation/protocol-pt-br.md", {
                    item["path"] for item in manifest["archives"]["reproduction.tar.gz"]
                })
                rows = list(csv.DictReader(io.StringIO((package / "metrics.csv").read_text())))
                summary = json.loads((package / "summary.json").read_text())
                self.assertEqual(summary["schema_version"], 3)
                self.assertEqual(len(rows), sum(
                    item["repetition_count"] for item in summary["windows"] if not item["shared_measurement"]
                ))
                self.assertEqual(summary["acceptance"]["state"], "accepted")
                # The capture is read-only.
                self.assertEqual(before, inventory(tree_sources(output / config.project_id)))
                backup = parent / "original"
                workspace.rename(backup)
                receipt = restore_package(package, workspace)
                restored = json.loads(receipt.read_text())
                self.assertEqual(restored["state"], "verified")
                self.assertTrue(restored["evidence_unchanged"])
                self.assertEqual(restored["scientific_acceptance"], "accepted")
                self.assertTrue(transport.loaded)
                self.assertEqual(before, inventory(tree_sources(output / config.project_id)))
                self.assertIn(".reproduction", str(receipt))
                self.assertFalse((workspace / ".reproduction/audit.stderr.log").read_bytes())

    def test_diagnostic_preserves_failure_without_fabricated_official_results(self):
        parent, workspace, _, _, _, package, _ = self.package(complete=False)
        self.assertFalse((package / "summary.json").exists())
        self.assertFalse((package / "metrics.csv").exists())
        self.assertTrue(json.loads((package / "decision.json").read_text())["native_audit"]["reasons"])
        workspace.rename(parent / "original")
        receipt = restore_package(package, workspace)
        self.assertEqual(json.loads(receipt.read_text())["state"], "diagnostic-restored")

    def test_diagnostic_roundtrip_preserves_safe_git_symlink(self):
        parent, workspace, config_path, output, _ = package_fixture(self, complete=False)
        repository = workspace / "repository"
        link = repository / "source-link"
        try:
            link.symlink_to(".")
        except OSError as error:
            self.skipTest(f"symlink creation unavailable: {error}")
        subprocess.run(["git", "-C", str(repository), "add", "source-link"], check=True)
        subprocess.run(["git", "-C", str(repository), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                        "commit", "-m", "Add safe symlink"], check=True, capture_output=True)
        sha = subprocess.check_output(["git", "-C", str(repository), "rev-parse", "HEAD"], text=True).strip()
        config = json.loads(config_path.read_text())
        config["anchor_sha"] = sha
        config_path.write_bytes(json_bytes(config))
        self.image_boundary()
        package = create_package(config_path, output, workspace, parent / "package",
                                 batch_id="batch-1", attempt_id="attempt-1", kind="diagnostic")
        workspace.rename(parent / "original")
        receipt = restore_package(package, workspace)
        self.assertEqual(json.loads(receipt.read_text())["state"], "diagnostic-restored")
        self.assertTrue((workspace / "repository/source-link").is_symlink())
        self.assertEqual((workspace / "repository/source-link").readlink().as_posix(), ".")

    def test_official_requires_completed_status_for_every_declared_control(self):
        parent, workspace, config_path, output, _ = package_fixture(self)
        self.image_boundary()
        controls = (workspace / "prepare-control", workspace / "collect-control")
        for control in controls:
            control.mkdir()
            (control / "status.json").write_bytes(json_bytes({"state": "completed"}))
        status_path = controls[1] / "status.json"
        invalid_statuses = {
            "missing": None,
            "malformed": b"{",
            "not-object": b"[]",
            "missing-state": b"{}",
            "running": json_bytes({"state": "running"}),
            "blocked": json_bytes({"state": "blocked"}),
            "wrong-type": json_bytes({"state": True}),
        }
        for name, content in invalid_statuses.items():
            with self.subTest(status=name):
                status_path.unlink(missing_ok=True)
                if content is not None:
                    status_path.write_bytes(content)
                destination = parent / name
                with self.assertRaises(PackageError):
                    create_package(config_path, output, workspace, destination,
                                   batch_id="batch-1", attempt_id="attempt-1", controls=controls)
                self.assertFalse(destination.exists())
        status_path.write_bytes(json_bytes({"state": "completed"}))
        before = {control.name: inventory(tree_sources(control)) for control in controls}
        package = create_package(config_path, output, workspace, parent / "completed",
                                 batch_id="batch-1", attempt_id="attempt-1", controls=controls)
        self.assertEqual(verify_package(package)["kind"], "official")
        self.assertEqual(before, {control.name: inventory(tree_sources(control)) for control in controls})

    def test_diagnostic_preserves_controls_with_missing_or_malformed_status(self):
        parent, workspace, config_path, output, _ = package_fixture(self, complete=False)
        controls = (workspace / "prepare-control", workspace / "collect-control")
        for control in controls:
            control.mkdir()
            (control / "stdout.log").write_bytes(b"synthetic interrupted control\n")
        (controls[0] / "status.json").write_bytes(b"{")
        before = {control.name: inventory(tree_sources(control)) for control in controls}
        package = create_package(config_path, output, workspace, parent / "diagnostic-controls",
                                 batch_id="batch-1", attempt_id="attempt-1", kind="diagnostic",
                                 controls=controls)
        self.assertEqual(verify_package(package)["kind"], "diagnostic")
        self.assertEqual(before, {control.name: inventory(tree_sources(control)) for control in controls})

    def test_dockerfile_inside_git_repository_restores_without_clone_collision(self):
        parent, workspace, config_path, output, _ = package_fixture(self, complete=False)
        data = json.loads(config_path.read_text())
        data["dockerfile"] = str(workspace / "repository/Dockerfile")
        config_path.write_bytes(json_bytes(data))
        self.image_boundary()
        package = create_package(config_path, output, workspace, parent / "package",
                                 batch_id="batch-1", attempt_id="attempt-1", kind="diagnostic")
        original = (workspace / "repository/Dockerfile").read_bytes()
        workspace.rename(parent / "original")
        receipt = restore_package(package, workspace)
        self.assertEqual(json.loads(receipt.read_text())["state"], "diagnostic-restored")
        self.assertEqual((workspace / "repository/Dockerfile").read_bytes(), original)

    def test_repeated_capture_has_identical_bytes_and_keeps_sources_unchanged(self):
        parent, workspace, config_path, output, config, first, _ = self.package(complete=False)
        before = inventory(tree_sources(output / config.project_id))
        second = create_package(config_path, output, workspace, parent / "second",
                                batch_id="batch-1", attempt_id="attempt-1", kind="diagnostic")
        self.assertEqual({p.name: p.read_bytes() for p in first.iterdir()},
                         {p.name: p.read_bytes() for p in second.iterdir()})
        self.assertEqual(inventory(tree_sources(output / config.project_id)), before)

    def test_overlapping_context_and_credentials_block_before_publication(self):
        parent, workspace, config_path, output, _ = package_fixture(self, complete=False)
        original = config_path.read_bytes()
        config = json.loads(original)
        config["build_context"] = str(workspace / "repository")
        config_path.write_bytes(json_bytes(config))
        with self.assertRaises(PackageError):
            create_package(config_path, output, workspace, parent / "overlap",
                           batch_id="batch-1", attempt_id="attempt-1", kind="diagnostic")
        self.assertFalse((parent / "overlap").exists())
        config_path.write_bytes(original)
        (workspace / "build-context/.env").write_text("synthetic-secret-placeholder", encoding="utf-8")
        with self.assertRaises(PackageError):
            create_package(config_path, output, workspace, parent / "credentials",
                           batch_id="batch-1", attempt_id="attempt-1", kind="diagnostic")
        self.assertFalse((parent / "credentials").exists())

    def test_new_evidence_file_during_capture_blocks_publication(self):
        parent, workspace, config_path, output, config = package_fixture(self, complete=False)

        def append_after_capture(destination, sources):
            records = create_archive(destination, sources)
            if destination.name == "evidence.tar.gz":
                (output / config.project_id / "late.log").write_bytes(b"late writer")
            return records

        with patch("mutation_analysis.reproducibility.package.create_archive", side_effect=append_after_capture):
            with self.assertRaises(PackageError):
                create_package(config_path, output, workspace, parent / "package",
                               batch_id="batch-1", attempt_id="attempt-1", kind="diagnostic")
        self.assertFalse((parent / "package").exists())

    def test_local_import_is_idempotent_sorted_and_conflicting_identity_is_blocked(self):
        parent, _, _, _, _, package, _ = self.package(complete=False)
        catalog = parent / "repository-data"
        imported = import_package(package, catalog)
        project = json.loads((package / "manifest.json").read_bytes())["project_id"]
        self.assertEqual(imported, catalog / project / "batch-1/attempt-1")
        first = (catalog / "catalog.csv").read_bytes()
        self.assertEqual(import_package(package, catalog), imported)
        self.assertEqual((catalog / "catalog.csv").read_bytes(), first)
        alternate = parent / "alternate"
        shutil.copytree(package, alternate)
        manifest = json.loads((alternate / "manifest.json").read_text())
        manifest["environment"]["python"] += " different capture"
        (alternate / "manifest.json").write_bytes(json_bytes(manifest))
        with self.assertRaises(PackageError):
            import_package(alternate, catalog)
        self.assertEqual((catalog / "catalog.csv").read_bytes(), first)
        manifest["attempt_id"] = "attempt-0"
        (alternate / "manifest.json").write_bytes(json_bytes(manifest))
        import_package(alternate, catalog)
        rows = list(csv.DictReader(io.StringIO((catalog / "catalog.csv").read_text())))
        self.assertEqual([row["attempt_id"] for row in rows], ["attempt-0", "attempt-1"])
        self.assertEqual([row["package_path"] for row in rows],
                         [f"{project}/batch-1/attempt-0", f"{project}/batch-1/attempt-1"])

    def test_corruption_extra_files_missing_files_and_malformed_manifest_block(self):
        parent, _, _, _, _, package, _ = self.package(complete=False)
        for mutate in ("corrupt", "extra", "missing", "version", "duplicate", "malformed"):
            with self.subTest(mutate=mutate):
                broken = parent / mutate
                shutil.copytree(package, broken)
                if mutate == "corrupt":
                    (broken / "evidence.tar.gz").write_bytes(b"corrupted")
                elif mutate == "extra":
                    (broken / "extra.log").write_bytes(b"unexpected")
                elif mutate == "missing":
                    (broken / "reproduction.tar.gz").unlink()
                elif mutate == "duplicate":
                    (broken / "manifest.json").write_text('{"schema_version":1,"schema_version":1}', encoding="utf-8")
                else:
                    manifest = json.loads((broken / "manifest.json").read_text())
                    manifest["schema_version" if mutate == "version" else "kind"] = 999 if mutate == "version" else []
                    (broken / "manifest.json").write_bytes(json_bytes(manifest))
                with self.assertRaises((PackageError, OSError)):
                    verify_package(broken)

    def test_official_refuses_partial_attempt_and_unsafe_or_overlapping_layout(self):
        parent, workspace, config_path, output, _ = package_fixture(self, complete=False)
        for root, destination in ((workspace, parent / "official"), (workspace / "inputs", parent / "outside")):
            with self.subTest(root=root):
                with self.assertRaises(PackageError):
                    create_package(config_path, output, root, destination,
                                   batch_id="batch-1", attempt_id="attempt-1")
                self.assertFalse(destination.exists())
        with self.assertRaises(PackageError):
            create_package(config_path, output, workspace, parent / "unsafe",
                           batch_id="../escape", attempt_id="attempt-1", kind="diagnostic")

    def test_restore_refuses_overwrite_wrong_path_or_platform_before_publication(self):
        parent, workspace, _, _, _, package, _ = self.package(complete=False)
        for destination in (workspace, parent / "elsewhere"):
            with self.assertRaises(PackageError):
                restore_package(package, destination)
        manifest = json.loads((package / "manifest.json").read_text())
        manifest["workspace"]["platform"] = "posix" if manifest["workspace"]["platform"] == "nt" else "nt"
        (package / "manifest.json").write_bytes(json_bytes(manifest))
        with self.assertRaises(PackageError):
            restore_package(package, workspace)

    def test_cli_reports_integrity_without_claiming_acceptance(self):
        parent, _, _, _, _, package, _ = self.package(complete=False)
        stream = io.StringIO()
        with redirect_stdout(stream), redirect_stderr(stream):
            self.assertEqual(main(["verify-package", "--package", str(package)]), 0)
            self.assertEqual(main(["import-package", "--package", str(package), "--destination", str(parent / "catalog")]), 0)
        self.assertIn("acceptance is recorded in decision.json", stream.getvalue())

    def test_catalog_does_not_silently_rebind_an_altered_imported_manifest(self):
        parent, _, _, _, _, package, _ = self.package(complete=False)
        catalog = parent / "catalog"
        imported = import_package(package, catalog)
        original_catalog = (catalog / "catalog.csv").read_bytes()
        manifest = json.loads((imported / "manifest.json").read_text())
        manifest["environment"]["python"] += " accidental alteration"
        (imported / "manifest.json").write_bytes(json_bytes(manifest))
        second = parent / "second"
        shutil.copytree(package, second)
        manifest = json.loads((second / "manifest.json").read_text())
        manifest["attempt_id"] = "attempt-2"
        (second / "manifest.json").write_bytes(json_bytes(manifest))
        with self.assertRaises(PackageError):
            import_package(second, catalog)
        self.assertEqual((catalog / "catalog.csv").read_bytes(), original_catalog)

    def test_failed_restore_audit_preserves_workspace_and_blocked_receipt(self):
        parent, workspace, _, _, _, package, _ = self.package(complete=False)
        workspace.rename(parent / "original")
        real_run = subprocess.run

        def fail_audit(argv, **kwargs):
            if "mutation_analysis.reproducibility.restore" in argv:
                return subprocess.CompletedProcess(argv, 1, b"", b"simulated audit rejection")
            return real_run(argv, **kwargs)

        with patch("mutation_analysis.reproducibility.restore.subprocess.run", side_effect=fail_audit):
            with self.assertRaises(PackageError):
                restore_package(package, workspace)
        receipt = json.loads((workspace / ".reproduction/restoration.json").read_text())
        self.assertEqual(receipt["state"], "blocked")
        self.assertTrue((workspace / "repository/.git").is_dir())

    def test_diagnostic_records_unavailable_image_and_package_failure_does_not_publish(self):
        parent, workspace, config_path, output, config = package_fixture(self, complete=False)
        (output / config.project_id / "project.lock.json").write_text(
            json.dumps({"image_digest": "sha256:" + "0" * 64}), encoding="utf-8")
        with patch("mutation_analysis.reproducibility.package.inspect_image", side_effect=PackageError("image unavailable")):
            package = create_package(config_path, output, workspace, parent / "package",
                                     batch_id="batch-1", attempt_id="attempt-1", kind="diagnostic")
        environment = verify_package(package)["environment"]
        self.assertIsNone(environment["image"])
        self.assertIn("image unavailable", environment["image_capture_error"])
        with patch("mutation_analysis.reproducibility.package.create_archive", side_effect=PackageError("disk full")):
            with self.assertRaises(PackageError):
                create_package(config_path, output, workspace, parent / "failed",
                               batch_id="batch-1", attempt_id="attempt-2", kind="diagnostic")
        self.assertFalse((parent / "failed").exists())
