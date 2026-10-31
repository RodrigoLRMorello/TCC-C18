"""Real core/package/import flow with native Docker/tool and AWS boundaries replaced."""

import json
import platform
from pathlib import Path
import unittest
from unittest.mock import patch

from mutation_analysis.configuration.config import load_config
from mutation_analysis.execution.baseline import prepare_baseline
from mutation_analysis.execution.oci_executor import DockerOciExecutor
from mutation_analysis.execution.qualification_entrypoints import qualify_cosmic_ray, qualify_pit
from mutation_analysis.execution.runner import run_project
from mutation_analysis.history.scopes import build_temporal_scopes, scopes_document
from mutation_analysis.infrastructure.batch import monitor, worker
from mutation_analysis.infrastructure.batch.common import BatchError, run
from mutation_analysis.infrastructure.batch.plan import freeze
from mutation_analysis.infrastructure.batch.progress import Progress, control_uri
from mutation_analysis.infrastructure.package_transport import import_s3_package
from mutation_analysis.reporting.report import generate_report
from mutation_analysis.reproducibility.archive import verify_package
from mutation_analysis.reproducibility.manifest import PackageError, json_bytes, read_json
from support.oci_executor import FakeDocker
from support.batch import batch_spec, unpack
from support.optimized_flow import SyntheticCosmicExecutor, SyntheticPitExecutor
from support.reproducibility import ImageTransport, package_fixture
from support.s3 import MemoryS3


@unittest.skipUnless(platform.system() == "Linux", "batch worker execution and cleanup require Linux")
class BatchWorkerTests(unittest.TestCase):
    def setup_case(self, language="python", *, anchors=False):
        parent, _, config_path, _, seed = package_fixture(self, language, complete=False)
        self.root = parent
        operator = parent / "operator"
        operator.mkdir()
        self.spec = batch_spec(operator, count=1)
        config = json.loads(config_path.read_text())
        config["project_id"] = "project-0"
        (operator / "project-0.json").write_text(json.dumps(config), encoding="utf-8")
        frozen = parent / "frozen"
        selection = None
        if anchors:
            selection = operator / "anchor-selection.json"
            selection.write_bytes(json_bytes({"schema_version": 1,
                "cutoff_utc": "2026-10-31T00:00:00+00:00", "selected_at_utc": "2026-10-31T00:00:00+00:00",
                "repositories": [{"project_id": "project-0", "repository_url": self.spec["tasks"][0]["repository_url"],
                    "branch": "refs/heads/main", "observed_head_sha": seed.anchor_sha, "anchor_sha": seed.anchor_sha,
                    "anchor_committer_date_utc": "2026-01-01T00:00:00+00:00"}]}))
        self.plan = freeze(self.spec, frozen, anchors=selection)
        self.snapshot = parent / "snapshot"
        unpack(frozen / "inputs.tar.gz", self.snapshot, frozen / "archive-inventory.json")
        self.task = self.plan["tasks"][0]
        self.state = parent / "state"
        self.state.mkdir()
        self.store = MemoryS3()
        self.progress = Progress(self.plan, "worker-1", self.state, self.store)
        self.work = parent / "work"
        self.packages = parent / "packages"
        self.work.mkdir()
        self.packages.mkdir()
        self.seed = seed

    def phase(self, phase, config_path, output, control):
        control.mkdir()
        config = load_config(config_path)
        native = SyntheticCosmicExecutor(config) if config.language == "python" else SyntheticPitExecutor(config)
        if phase == "prepare":
            executor = DockerOciExecutor()
            with patch.object(executor, "_run", side_effect=FakeDocker().run):
                prepare_baseline(config, output, executor=executor)
            project = output / config.project_id
            (project / "scopes.json").write_bytes(json_bytes(scopes_document(config.project_id, build_temporal_scopes(
                config.repository_path, config.anchor_sha, config.production_roots, (), config.language))))
            qualify = qualify_cosmic_ray if config.language == "python" else qualify_pit
            qualify(config, output, executor=native)
        else:
            run_project(config, output, "official", executor=native)
            generate_report(config, output, "official")
        (control / "status.json").write_bytes(json_bytes({"state": "completed"}))
        return 0

    def infrastructure(self, argv, **kwargs):
        if argv[:3] == ["docker", "image", "ls"]:
            # The shared fixture image must never be removed.
            from support.reproducibility import DIGEST
            return (DIGEST + "\n").encode()
        if argv[:4] == ["git", "-c", "core.autocrlf=false", "clone"]:
            argv = [*argv[:-2], str(self.seed.repository_path), argv[-1]]
        return run(argv, **kwargs)

    def execute(self, phase=None, upload_error=False):
        image = ImageTransport()
        with patch.object(worker, "execute_phase", side_effect=phase or self.phase), \
                patch.object(worker, "run", side_effect=self.infrastructure), \
                patch("mutation_analysis.reproducibility.package.run_command", side_effect=image.run), \
                patch("mutation_analysis.infrastructure.package_transport.AwsS3", return_value=self.store), \
                patch.object(worker.time, "sleep"):
            if upload_error:
                with patch.object(worker, "upload_package", side_effect=PackageError("controlled unavailable S3")) as upload:
                    result = worker.execute_task(self.plan, self.task, self.snapshot, self.state, self.progress,
                                                 work_root=self.work, package_root=self.packages)
                self.assertEqual(upload.call_count, 4)
                return result
            return worker.execute_task(self.plan, self.task, self.snapshot, self.state, self.progress,
                                       work_root=self.work, package_root=self.packages)

    def test_python_full_flow_keeps_acceptance_imports_twice_and_cleans_only_after_readback(self):
        self.setup_case(anchors=True)
        sentinel = self.work / "unrelated.txt"
        sentinel.write_text("keep")
        outcome = self.execute()
        self.assertEqual(outcome["scientific_acceptance"], "accepted", outcome)
        self.assertEqual(outcome["archive_state"], "verified")
        self.assertEqual(outcome["cleanup_state"], "completed")
        self.assertTrue(sentinel.exists())
        self.assertFalse((self.work / "controlled-batch/project-0/attempt-1").exists())
        destination = self.root / "collection"
        with patch("mutation_analysis.infrastructure.package_transport.AwsS3", return_value=self.store):
            first = import_s3_package(outcome["transfer_uri"], destination)
            catalog = (destination / "catalog.csv").read_bytes()
            second = import_s3_package(outcome["transfer_uri"], destination)
        self.assertEqual(first, second)
        self.assertEqual(catalog, (destination / "catalog.csv").read_bytes())
        self.assertEqual(verify_package(first)["kind"], "official")
        self.assertIn("workspace/dispatch-control/anchor-selection.json", {
            item["path"] for item in verify_package(first)["archives"]["reproduction.tar.gz"]
        })
        self.assertIn("workspace/dispatch-control/documentation/protocol-pt-br.md", {
            item["path"] for item in verify_package(first)["archives"]["reproduction.tar.gz"]
        })

    def test_java_uses_same_worker_package_and_automatic_decisions(self):
        self.setup_case("java")
        outcome = self.execute()
        self.assertEqual(outcome["scientific_acceptance"], "accepted", outcome)
        self.assertEqual(outcome["cleanup_state"], "completed")

    def test_upload_failure_keeps_complete_package_and_workspace_without_repeating_science(self):
        self.setup_case()
        phases = []
        def phase(*arguments):
            phases.append(arguments[0])
            return self.phase(*arguments)
        outcome = self.execute(phase, upload_error=True)
        self.assertEqual(phases, ["prepare", "collect"])
        self.assertEqual(outcome["archive_state"], "failed", outcome)
        self.assertEqual(outcome["scientific_acceptance"], "accepted")
        self.assertTrue((self.work / "controlled-batch/project-0/attempt-1/repository").is_dir())
        self.assertEqual(verify_package(self.packages / "controlled-batch/project-0/attempt-1")["kind"], "official")

    def test_failed_collection_archives_diagnostic_without_fabricated_acceptance(self):
        self.setup_case()
        def phase(name, config_path, output, control):
            if name == "prepare":
                return self.phase(name, config_path, output, control)
            control.mkdir()
            (control / "status.json").write_bytes(json_bytes({"state": "failed"}))
            return 1
        outcome = self.execute(phase)
        self.assertEqual(outcome["execution_state"], "failed")
        self.assertEqual(outcome["scientific_acceptance"], "not-evaluated")
        self.assertEqual(outcome["archive_state"], "verified")
        self.assertEqual(outcome["package_kind"], "diagnostic")

    def test_failed_clone_retains_inputs_and_cannot_claim_archival(self):
        self.setup_case()
        with patch.object(worker, "run", side_effect=BatchError("controlled clone failure")), \
                patch.object(worker, "execute_phase") as phase:
            outcome = worker.execute_task(self.plan, self.task, self.snapshot, self.state, self.progress,
                                          work_root=self.work, package_root=self.packages)
        phase.assert_not_called()
        self.assertEqual(outcome["archive_state"], "failed")
        self.assertTrue((self.work / "controlled-batch/project-0/attempt-1").exists())

    def test_owned_image_cleanup_never_forces_shared_or_tagged_images(self):
        image = "sha256:" + "1" * 64
        with patch.object(worker, "run", return_value=b'[{"RepoTags": ["shared:base"]}]') as command:
            self.assertEqual(worker.remove_owned_image(image, {image}), "retained-preexisting")
            command.assert_not_called()
            self.assertEqual(worker.remove_owned_image(image, set()), "retained-tagged")
            self.assertEqual(command.call_count, 1)
        with patch.object(worker, "run", side_effect=[b'[{"RepoTags": null}]', b""]) as command:
            self.assertEqual(worker.remove_owned_image(image, set()), "removed")
            self.assertNotIn("--force", command.call_args.args[0])

    def test_worker_stops_after_queue_and_duplicate_invocation_never_stops_an_active_host(self):
        self.setup_case()
        state = self.root / "worker-state"
        instance_id = "i-" + "1" * 17
        self.store.objects[control_uri(self.plan) + "/batch-plan.json"] = json_bytes(self.plan)
        self.store.objects[control_uri(self.plan, "worker-1") + "/binding.json"] = json_bytes({"instance_id": instance_id})
        outcome = {"project_id": "project-0", "attempt_id": "attempt-1", "archive_state": "verified",
                   "scientific_acceptance": "accepted", "execution_state": "completed", "cleanup_state": "completed"}
        with patch.object(worker.platform, "system", return_value="Linux"), \
                patch.object(worker.platform, "machine", return_value="x86_64"), \
                patch.object(worker, "STATE_ROOT", state), patch.object(worker, "WORK_ROOT", self.work), \
                patch.object(worker, "AwsS3", return_value=self.store), \
                patch.object(worker, "read_environment", return_value={"aws": {"instanceId": instance_id}}), \
                patch.object(worker, "execute_task", return_value=outcome) as task, \
                patch.object(worker, "run") as shutdown:
            self.assertEqual(worker.run_worker(self.snapshot, "worker-1"), 0)
            with self.assertRaisesRegex(BatchError, "already started"):
                worker.run_worker(self.snapshot, "worker-1")
        task.assert_called_once()
        shutdown.assert_called_once_with(["sudo", "-n", "/usr/sbin/shutdown", "-h", "now"], timeout=30)
        self.assertEqual(read_json(state / "controlled-batch/worker-1/result.json")["state"], "finished")

    def test_worker_pauses_before_next_task_when_archival_failed(self):
        self.setup_case()
        self.plan["tasks"].append({**self.task, "project_id": "project-1"})
        (self.snapshot / "batch-plan.json").write_bytes(json_bytes(self.plan))
        state = self.root / "worker-state"
        instance_id = "i-" + "1" * 17
        self.store.objects[control_uri(self.plan) + "/batch-plan.json"] = json_bytes(self.plan)
        self.store.objects[control_uri(self.plan, "worker-1") + "/binding.json"] = json_bytes({"instance_id": instance_id})
        outcome = {"project_id": "project-0", "attempt_id": "attempt-1", "archive_state": "failed"}
        with patch.object(worker.platform, "system", return_value="Linux"), \
                patch.object(worker.platform, "machine", return_value="x86_64"), \
                patch.object(worker, "STATE_ROOT", state), patch.object(worker, "WORK_ROOT", self.work), \
                patch.object(worker, "AwsS3", return_value=self.store), \
                patch.object(worker, "read_environment", return_value={"aws": {"instanceId": instance_id}}), \
                patch.object(worker, "execute_task", return_value=outcome) as task, patch.object(worker, "run"):
            self.assertEqual(worker.run_worker(self.snapshot, "worker-1"), 1)
        task.assert_called_once()
        self.assertEqual(read_json(state / "controlled-batch/worker-1/result.json")["state"], "paused")

    def test_known_missing_data_write_permission_blocks_before_scientific_execution(self):
        self.setup_case()
        instance_id = "i-" + "1" * 17
        self.store.objects[control_uri(self.plan) + "/batch-plan.json"] = json_bytes(self.plan)
        self.store.objects[control_uri(self.plan, "worker-1") + "/binding.json"] = json_bytes({"instance_id": instance_id})
        with patch.object(worker.platform, "system", return_value="Linux"), \
                patch.object(worker.platform, "machine", return_value="x86_64"), \
                patch.object(worker, "STATE_ROOT", self.root / "worker-state"), \
                patch.object(worker, "AwsS3", return_value=self.store), \
                patch.object(worker, "read_environment", return_value={"aws": {"instanceId": instance_id}}), \
                patch.object(self.store, "publish_receipt", side_effect=PackageError("controlled AccessDenied")), \
                patch.object(worker, "execute_task") as task:
            with self.assertRaisesRegex(PackageError, "AccessDenied"):
                worker.run_worker(self.snapshot, "worker-1")
        task.assert_not_called()

    def test_archived_diagnostic_with_retained_workspace_does_not_block_remaining_queue(self):
        self.setup_case()
        self.plan["tasks"].append({**self.task, "project_id": "project-1"})
        (self.snapshot / "batch-plan.json").write_bytes(json_bytes(self.plan))
        instance_id = "i-" + "1" * 17
        self.store.objects[control_uri(self.plan) + "/batch-plan.json"] = json_bytes(self.plan)
        self.store.objects[control_uri(self.plan, "worker-1") + "/binding.json"] = json_bytes({"instance_id": instance_id})
        outcome = {"execution_state": "failed", "scientific_acceptance": "not-evaluated",
                   "archive_state": "verified", "cleanup_state": "retained-incomplete-capture"}
        with patch.object(worker.platform, "system", return_value="Linux"), \
                patch.object(worker.platform, "machine", return_value="x86_64"), \
                patch.object(worker, "STATE_ROOT", self.root / "worker-state"), patch.object(worker, "WORK_ROOT", self.work), \
                patch.object(worker, "AwsS3", return_value=self.store), \
                patch.object(worker, "read_environment", return_value={"aws": {"instanceId": instance_id}}), \
                patch.object(worker, "execute_task", return_value=outcome) as task, patch.object(worker, "run"):
            self.assertEqual(worker.run_worker(self.snapshot, "worker-1"), 0)
        self.assertEqual(task.call_count, 2)


if __name__ == "__main__":
    unittest.main()
