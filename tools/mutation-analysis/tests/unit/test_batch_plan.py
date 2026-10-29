import json
import os
from pathlib import Path
import tempfile
import unittest

from mutation_analysis.infrastructure.batch.common import BatchError, exclusive_lock
from mutation_analysis.infrastructure.batch.common import run
from mutation_analysis.infrastructure.batch.plan import freeze, https_repository, load_spec
from mutation_analysis.infrastructure.batch.worker import verify_snapshot, cleanup_attempt
from support.batch import batch_spec, unpack


class BatchPlanTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.spec = batch_spec(self.root)

    def test_freeze_assigns_two_queues_without_local_clones_or_credentials(self):
        destination = self.root / "frozen"
        plan = freeze(self.spec, destination)
        self.assertEqual([task["worker_id"] for task in plan["tasks"]], ["worker-1", "worker-2"] * 2)
        self.assertFalse((self.root / "missing-on-PC").exists())
        self.assertNotIn("key.pem", (destination / "batch-plan.json").read_text())
        unpack(destination / "inputs.tar.gz", self.root / "snapshot", destination / "archive-inventory.json")
        verify_snapshot(self.root / "snapshot", plan)
        self.assertFalse(any(path.name == "key.pem" for path in (self.root / "snapshot").rglob("*")))
        self.assertEqual(freeze(self.spec, destination), plan)

    def test_changed_input_requires_new_batch_and_preserves_previous_snapshot(self):
        destination = self.root / "frozen"
        freeze(self.spec, destination)
        original = (destination / "inputs.tar.gz").read_bytes()
        (self.root / "project-0/Dockerfile").write_text("FROM changed\n", encoding="utf-8")
        with self.assertRaisesRegex(BatchError, "new batch_id"):
            freeze(self.spec, destination)
        self.assertEqual((destination / "inputs.tar.gz").read_bytes(), original)

    def test_secret_in_context_and_tampered_archive_are_rejected(self):
        (self.root / "project-0/private.pem").write_text("secret", encoding="utf-8")
        with self.assertRaisesRegex(BatchError, "secret"):
            freeze(self.spec, self.root / "frozen")
        (self.root / "project-0/private.pem").unlink()
        freeze(self.spec, self.root / "frozen")
        with (self.root / "frozen/inputs.tar.gz").open("ab") as stream:
            stream.write(b"tampered")
        with self.assertRaisesRegex(BatchError, "archive changed"):
            freeze(self.spec, self.root / "frozen")

    def test_duplicate_project_instance_or_unapproved_policy_fails(self):
        path = self.root / "batch.json"
        original = json.loads(path.read_text())
        for change in ("project", "instance"):
            data = json.loads(json.dumps(original))
            if change == "project":
                data["tasks"][1] = dict(data["tasks"][0])
            else:
                data["workers"][1]["instance_id"] = data["workers"][0]["instance_id"]
            path.write_text(json.dumps(data))
            with self.assertRaises(BatchError):
                load_spec(path)
        config = self.root / "project-0.json"
        data = json.loads(config.read_text())
        data.pop("decision_policy")
        config.write_text(json.dumps(data))
        with self.assertRaisesRegex(BatchError, "automatic-decisions"):
            freeze(self.spec, self.root / "frozen")

    def test_observation_needs_no_local_key_or_build_input(self):
        (self.root / "key.pem").unlink()
        self.assertEqual(load_spec(self.root / "batch.json", require_local_files=False)["batch_id"], self.spec["batch_id"])
        with self.assertRaises(BatchError):
            load_spec(self.root / "batch.json")

    def test_full_sha_case_and_empty_approval_do_not_add_scientific_rejections(self):
        path = self.root / "project-0.json"
        config = json.loads(path.read_text())
        config.update(anchor_sha="AB" * 20, research_approval=None)
        path.write_text(json.dumps(config))
        destination = self.root / "frozen"
        plan = freeze(self.spec, destination)
        self.assertEqual(plan["tasks"][0]["anchor_sha"], "ab" * 20)
        snapshot = self.root / "snapshot"
        unpack(destination / "inputs.tar.gz", snapshot, destination / "archive-inventory.json")
        self.assertNotIn("research_approval", json.loads((snapshot / "tasks/project-0/inputs/config.json").read_text()))

    def test_clone_urls_reject_credentials_options_and_non_https(self):
        for value in ("ssh://host/repo", "https://user:token@host/repo", "--help", "https://host/repo?secret=x", "https://host/repo\n"):
            with self.subTest(value=value), self.assertRaises(BatchError):
                https_repository(value)

    def test_exclusive_lock_does_not_leave_stale_process_ownership(self):
        path = self.root / "lock"
        with exclusive_lock(path):
            with self.assertRaises(BatchError):
                with exclusive_lock(path):
                    self.fail("lock admitted a concurrent owner")
        with exclusive_lock(path):
            pass

    def test_cleanup_refuses_parent_or_unowned_directories(self):
        work, packages = self.root / "work", self.root / "packages"
        work.mkdir()
        packages.mkdir()
        sentinel = work / "keep.txt"
        sentinel.write_text("keep")
        with self.assertRaises(BatchError):
            cleanup_attempt(work, packages, work, packages)
        self.assertTrue(sentinel.exists())

    @unittest.skipUnless(os.name == "posix", "worker tar extraction requires Linux")
    def test_native_tar_extraction_preserves_frozen_input_inventory(self):
        destination = self.root / "frozen"
        plan = freeze(self.spec, destination)
        snapshot = self.root / "native-tar"
        snapshot.mkdir()
        run(["tar", "--no-same-owner", "-xpzf", str(destination / "inputs.tar.gz"), "-C", str(snapshot)])
        verify_snapshot(snapshot, plan)


if __name__ == "__main__":
    unittest.main()
