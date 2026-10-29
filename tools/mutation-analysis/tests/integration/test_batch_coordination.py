from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import tempfile
import threading
import subprocess
import unittest
from unittest.mock import patch

from mutation_analysis.infrastructure.batch import dispatch, monitor
from mutation_analysis.infrastructure.batch.common import BatchError
from mutation_analysis.infrastructure.batch.plan import freeze
from mutation_analysis.infrastructure.batch.progress import Progress, control_uri, publish_once
from mutation_analysis.reproducibility.manifest import json_bytes
from support.batch import batch_spec
from support.s3 import MemoryS3


class BatchCoordinationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.spec = batch_spec(self.root)
        self.store = MemoryS3()
        self.plan = freeze(self.spec, self.root / "frozen")
        self.store.objects[control_uri(self.plan) + "/batch-plan.json"] = json_bytes(self.plan)

    def test_dispatch_really_runs_two_independent_calls_concurrently(self):
        barrier = threading.Barrier(2)
        def acknowledge(spec, plan, worker, directory, profile):
            barrier.wait(timeout=5)
            return {"worker_id": worker["id"], "state": "acknowledged"}
        with patch.object(dispatch, "AwsS3", return_value=self.store), \
                patch.object(dispatch, "dispatch_worker", side_effect=acknowledge):
            result = dispatch.start(self.spec, self.root / "frozen")
        self.assertEqual([worker["state"] for worker in result["workers"]], ["acknowledged"] * 2)

    def test_one_dispatch_failure_does_not_cancel_the_other_worker(self):
        def acknowledge(spec, plan, worker, directory, profile):
            if worker["id"] == "worker-1":
                raise BatchError("controlled dispatch failure")
            return {"worker_id": worker["id"], "state": "acknowledged"}
        with patch.object(dispatch, "AwsS3", return_value=self.store), \
                patch.object(dispatch, "dispatch_worker", side_effect=acknowledge):
            result = dispatch.start(self.spec, self.root / "frozen")
        self.assertEqual([worker["state"] for worker in result["workers"]], ["dispatch-failed", "acknowledged"])

    def test_duplicate_start_with_stale_signal_never_relaunches(self):
        uri = control_uri(self.plan, "worker-1")
        self.store.objects[uri + "/status.json"] = json_bytes({
            "batch_id": self.plan["batch_id"], "worker_id": "worker-1", "state": "running",
            "updated_at_utc": "2000-01-01T00:00:00+00:00"})
        with patch.object(dispatch, "AwsS3", return_value=self.store), patch.object(dispatch, "Ec2") as ec2:
            result = dispatch.dispatch_worker(self.spec, self.plan, self.spec["workers"][0], self.root / "frozen", None)
        self.assertEqual(result["state"], "already-dispatched")
        ec2.assert_not_called()

    def test_existing_conflicting_batch_plan_never_dispatches(self):
        self.store.objects[control_uri(self.plan) + "/batch-plan.json"] = b"{}"
        with patch.object(dispatch, "AwsS3", return_value=self.store), patch.object(dispatch, "dispatch_worker") as run:
            with self.assertRaises(BatchError):
                dispatch.start(self.spec, self.root / "frozen")
        run.assert_not_called()

    @unittest.skipUnless(os.name == "posix", "remote dispatch scripts require Linux shells")
    def test_actual_dispatch_scripts_parse_and_wait_for_matching_worker_acknowledgement(self):
        instance = {"InstanceId": "i-" + "1" * 17, "PublicIpAddress": "192.0.2.10"}
        scripts = []
        def shell(script, log):
            result = subprocess.run(["sh", "-n"], input=script.encode(), capture_output=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            scripts.append(script)
            if "tmux new-session" in script:
                self.store.objects[control_uri(self.plan, "worker-1") + "/status.json"] = json_bytes({
                    "batch_id": self.plan["batch_id"], "worker_id": "worker-1", "state": "running",
                    "instance_id": instance["InstanceId"],
                })
        with patch.object(dispatch, "AwsS3", return_value=self.store), patch.object(dispatch, "Ec2") as api, \
                patch.object(dispatch, "host_keys", return_value=self.root / "hosts"), patch.object(dispatch, "Remote") as remote:
            api.return_value.instance.return_value = instance
            remote.return_value.shell.side_effect = shell
            result = dispatch.dispatch_worker(self.spec, self.plan, self.spec["workers"][0], self.root / "frozen", None)
        self.assertEqual(result["state"], "acknowledged")
        self.assertEqual(len(scripts), 3)

    def test_heartbeat_is_bounded_and_stays_outside_native_evidence(self):
        directory = self.root / "operational"
        directory.mkdir()
        log = self.root / "long.log"
        log.write_bytes(b"a" * 100000)
        progress = Progress(self.plan, "worker-1", directory, self.store)
        progress.update(log=log, stage="collect")
        progress.publish()
        self.assertEqual(len(self.store.objects[progress.uri + "/log-tail.txt"]), 65536)
        document = json.loads(self.store.objects[progress.uri + "/status.json"])
        self.assertEqual(document["stage"], "collect")
        self.assertIn("updated_at_utc", document)

    def test_stale_is_observational_and_acceptance_is_separate_from_archive(self):
        result = {"project_id": "project-0", "attempt_id": "attempt-1", "execution_state": "completed",
                  "scientific_acceptance": "accepted", "archive_state": "failed"}
        self.store.objects[control_uri(self.plan, "worker-1") + "/status.json"] = json_bytes({
            "batch_id": self.plan["batch_id"], "worker_id": "worker-1", "state": "running", "results": [result],
            "updated_at_utc": (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat(),
        })
        with patch.object(monitor, "AwsS3", return_value=self.store):
            document = monitor.status(self.spec)
        self.assertTrue(document["workers"][0]["stale"])
        self.assertEqual(document["counts"]["accepted"], 1)
        self.assertEqual(document["counts"]["archived"], 0)

    def test_fetch_only_confirmed_uris_in_order_and_no_parallel_imports(self):
        for task in self.plan["tasks"][:2]:
            uri = f"{self.plan['destination']}/{self.plan['batch_id']}/{task['project_id']}/{task['attempt_id']}/transfer.json"
            self.store.objects[uri] = b"validated by the canonical importer"
        calls = []
        def imported(uri, destination, **kwargs):
            calls.append(uri)
            return destination / str(len(calls))
        with patch.object(monitor, "AwsS3", return_value=self.store), \
                patch.object(monitor, "import_s3_package", side_effect=imported):
            result = monitor.fetch(self.spec, self.root / "collection")
        self.assertEqual(len(calls), 2)
        self.assertIn("/project-0/", calls[0])
        self.assertIn("/project-1/", calls[1])
        self.assertEqual(len(result["pending"]), 2)


if __name__ == "__main__":
    unittest.main()
