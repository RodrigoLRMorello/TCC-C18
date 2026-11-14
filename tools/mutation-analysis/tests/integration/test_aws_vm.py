"""Cloud boundaries are mocked; these tests never qualify a real candidate."""

from __future__ import annotations

from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT

import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError
from unittest.mock import patch

from mutation_analysis.infrastructure import launcher as aws_vm
from mutation_analysis.infrastructure import environment as aws_environment


class AwsPhaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.configuration = self.directory / "project.json"
        self.configuration.write_text('{"fixture": true}', encoding="utf-8")
        self.collection = self.directory / "output/demo/decisions/collection.json"
        self.output = self.directory / "output"
        self.root = self.output / "demo"
        self.control = self.directory / "control"
        self.config = SimpleNamespace(project_id="demo", anchor_sha="a" * 40,
                                      workers=1, screening_record="https://example.invalid/fixture")
        self.environment = {"aws": {"instanceId": "fixture-vm"}, "controller_sha256": "source"}
        self.commands = []
        for name, value in (("load_config", self.config), ("read_environment", self.environment),
                            ("controller_digest", "source")):
            mock = patch.object(aws_vm, name, return_value=value)
            mock.start()
            self.addCleanup(mock.stop)
        for name, value in (("read_collection", {"decision": "ready-for-collection"}),
                            ("read_acceptance", {"decision": "accepted"})):
            mocked = patch.object(aws_vm, name, return_value=value)
            mocked.start()
            self.addCleanup(mocked.stop)
        process = patch.object(aws_vm.subprocess, "run", side_effect=self.stage)
        process.start()
        self.addCleanup(process.stop)

    def stage(self, argv, **kwargs):
        self.commands.append(argv)
        kwargs["stdout"].write(b"native fixture log\n")
        if argv[5] == "qualify":
            decision = self.root / "qualification" / "decision.json"
            decision.parent.mkdir(parents=True, exist_ok=True)
            decision.write_text('{"state": "complete"}', encoding="utf-8")
        if argv[5] == "report":
            (self.root / "report.json").write_text('{"mode": "official"}', encoding="utf-8")
        return subprocess.CompletedProcess(argv, 0)

    def prepare_collection(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        self.collection.parent.mkdir(parents=True, exist_ok=True)
        self.collection.write_text('{"mock_collection": true}', encoding="utf-8")
        (self.root / "aws-vm.json").write_text(json.dumps(self.environment), encoding="utf-8")

    def result(self):
        return json.loads((self.control / "result.json").read_text(encoding="utf-8"))

    def execute(self, phase="prepare"):
        return aws_vm.execute_phase(phase, self.configuration, self.output, self.control)

    def test_preparation_preserves_core_order_and_never_runs_development(self):
        self.assertEqual(self.execute(), 0)
        self.assertEqual([argv[5] for argv in self.commands],
                         ["validate", "scopes", "baseline", "qualify"])
        self.assertFalse(any("--mode" in argv for argv in self.commands))
        self.assertEqual(self.result()["state"], "completed")
        self.assertFalse(self.result()["official_collection"])
        self.assertEqual((self.control / "configuration.json").read_bytes(),
                         self.configuration.read_bytes())
        self.assertTrue((self.root / "aws-vm.json").exists())

    def test_collection_reuses_official_gate_and_runs_only_official_stages(self):
        self.prepare_collection()
        with patch.object(aws_vm, "require_run_prerequisites",
                          return_value=({"image_digest": "sha256:fixture"}, {}, {})) as gate:
            self.assertEqual(self.execute("collect"), 0)
        gate.assert_called_once_with(self.config, self.output.resolve(), "official")
        self.assertEqual([argv[5] for argv in self.commands], ["run", "report"])
        self.assertTrue(all(argv[-2:] == ["--mode", "official"] for argv in self.commands))
        self.assertEqual(self.result()["image_digest"], "sha256:fixture")
        self.assertEqual((self.control / "collection-decision.json").read_bytes(),
                         self.collection.read_bytes())

    def test_collection_without_collection_decision_stops_before_run(self):
        self.prepare_collection()
        with patch.object(aws_vm, "require_run_prerequisites",
                          side_effect=ValueError("missing bound collection decision")):
            self.assertEqual(self.execute("collect"), 1)
        self.assertEqual(self.commands, [])
        self.assertEqual(self.result()["state"], "failed")

    def test_automatic_preparation_advances_without_a_collection_decision(self):
        with patch.object(aws_vm, "read_collection", return_value={"decision": "ready-for-collection"}):
            self.assertEqual(self.execute(), 0)
        self.assertEqual(self.result()["collection_decision"], "ready-for-collection")
        self.assertEqual(self.result()["next_step"], "collect; automatic authorization is ready")

    def test_automatic_collection_preserves_decision_and_records_final_acceptance(self):
        self.prepare_collection()
        decision = self.root / "decisions/collection.json"
        decision.parent.mkdir(exist_ok=True)
        decision.write_text('{"decision":"ready-for-collection"}', encoding="utf-8")
        with patch.object(aws_vm, "require_run_prerequisites",
                          return_value=({"image_digest": "sha256:fixture"}, {}, {})), \
             patch.object(aws_vm, "read_acceptance", return_value={"decision": "accepted"}):
            self.assertEqual(self.execute("collect"), 0)
        self.assertEqual(self.result()["candidate_acceptance"], "accepted")
        self.assertEqual((self.control / "collection-decision.json").read_bytes(), decision.read_bytes())

    def test_environment_drift_is_recorded_without_blocking_collection(self):
        self.prepare_collection()
        current = {"aws": {"instanceId": "other"}, "docker": {"MemTotal": 123}}
        with patch.object(aws_vm, "read_environment", return_value=current), \
                patch.object(aws_vm, "require_run_prerequisites",
                             return_value=({"image_digest": "sha256:fixture"}, {}, {})):
            self.assertEqual(self.execute("collect"), 0)
        self.assertEqual([argv[5] for argv in self.commands], ["run", "report"])
        self.assertEqual(json.loads((self.control / "environment.json").read_text()), current)
        self.assertEqual(json.loads((self.root / "aws-vm.json").read_text()), self.environment)

    def test_partial_official_evidence_is_preserved(self):
        self.prepare_collection()
        partial = self.root / "runs" / "3" / "official" / "result.json"
        partial.parent.mkdir(parents=True)
        partial.write_bytes(b"preserve")
        self.assertEqual(self.execute("collect"), 1)
        self.assertEqual(partial.read_bytes(), b"preserve")
        self.assertEqual(self.commands, [])

    def test_existing_preparation_is_not_overwritten(self):
        self.root.mkdir(parents=True, exist_ok=True)
        previous = self.root / "previous.log"
        previous.write_bytes(b"preserve")
        self.assertEqual(self.execute(), 1)
        self.assertEqual(previous.read_bytes(), b"preserve")
        self.assertEqual(self.commands, [])

    def test_failed_stage_keeps_logs_and_stops_next_stage(self):
        def fail(argv, **kwargs):
            kwargs["stdout"].write(b"Docker fixture failure\n")
            return subprocess.CompletedProcess(argv, 125)
        with patch.object(aws_vm.subprocess, "run", side_effect=fail):
            self.assertEqual(self.execute(), 1)
        self.assertEqual(self.result()["stages"][0]["exit_code"], 125)
        self.assertIn(b"failure", (self.control / "validate.log").read_bytes())
        self.assertFalse((self.control / "scopes.log").exists())

    def test_configuration_changed_inside_stage_is_detected(self):
        def change(argv, **kwargs):
            result = self.stage(argv, **kwargs)
            self.configuration.write_bytes(b"changed")
            return result
        with patch.object(aws_vm.subprocess, "run", side_effect=change):
            self.assertEqual(self.execute(), 1)
        self.assertEqual(len(self.commands), 1)
        self.assertIn("changed", self.result()["error"])

    def test_collection_changed_during_final_report_is_detected(self):
        self.prepare_collection()
        def change(argv, **kwargs):
            result = self.stage(argv, **kwargs)
            if argv[5] == "report":
                self.collection.write_bytes(b"changed")
            return result
        with patch.object(aws_vm, "require_run_prerequisites",
                          return_value=({"image_digest": "fixture"}, {}, {})), \
                patch.object(aws_vm.subprocess, "run", side_effect=change):
            self.assertEqual(self.execute("collect"), 1)
        self.assertIn("authorization changed", self.result()["error"])

    def test_interrupted_attempt_is_recorded(self):
        with patch.object(aws_vm.subprocess, "run", side_effect=KeyboardInterrupt):
            self.assertEqual(self.execute(), 130)
        self.assertEqual(self.result()["state"], "interrupted")

    def test_control_directory_cannot_be_reused(self):
        self.control.mkdir()
        with self.assertRaises(FileExistsError):
            self.execute()

    def test_control_cannot_pollute_immutable_output(self):
        for control in (self.output, self.output / "launch", self.directory):
            with self.subTest(control=control), self.assertRaises(ValueError):
                aws_vm.execute_phase("prepare", self.configuration, self.output, control)


class AwsEnvironmentTests(unittest.TestCase):
    def environment(self, *, endpoint="unix:///var/run/docker.sock", context=None, host=None,
                    metadata=None, docker=None, token=b"private-imds-token", lifecycle="on-demand"):
        metadata = metadata if metadata is not None else {
            "region": "us-east-1", "availabilityZone": "us-east-1a",
            "instanceType": "fixture-size", "instanceId": "fixture-id",
            "imageId": "ami-fixture", "architecture": "x86_64",
            "accountId": "do-not-store", "privateIp": "do-not-store",
        }
        docker = docker if docker is not None else {
            "OSType": "linux", "ID": "fixture", "ServerVersion": "fixture",
            "Architecture": "x86_64", "NCPU": 2, "MemTotal": 4096,
            "OperatingSystem": "Ubuntu", "RegistryConfig": "do-not-store",
        }
        values = {"DOCKER_CONTEXT": context} if context else {}
        if host:
            values["DOCKER_HOST"] = host
        self.requests = []
        def read(request, **kwargs):
            self.requests.append((request, kwargs))
            if request.full_url.endswith("/api/token"):
                return io.BytesIO(token)
            if request.full_url.endswith("/dynamic/instance-identity/document"):
                return io.BytesIO(json.dumps(metadata).encode())
            if request.full_url.endswith("/meta-data/instance-life-cycle"):
                return io.BytesIO(lifecycle.encode())
            self.fail("unexpected metadata request")
        opener = SimpleNamespace(open=read)
        def probe(argv, **kwargs):
            output = endpoint if argv[1:3] == ["context", "inspect"] else json.dumps(docker)
            return subprocess.CompletedProcess(argv, 0, output)
        with patch.object(aws_environment.platform, "system", return_value="Linux"), \
                patch.object(aws_environment.platform, "machine", return_value="x86_64"), \
                patch.object(aws_environment.platform, "release", return_value="fixture-kernel"), \
                patch.dict(aws_environment.os.environ, values, clear=True), \
                patch.object(aws_environment, "build_opener", return_value=opener) as factory, \
                patch.object(aws_environment.subprocess, "run", side_effect=probe):
            self.factory = factory
            return aws_environment.read_environment()

    def test_only_operational_metadata_is_saved(self):
        evidence = self.environment()
        self.assertEqual(set(evidence["aws"]), {
            "region", "availabilityZone", "instanceType", "instanceId", "imageId",
            "architecture", "instanceLifeCycle",
        })
        self.assertNotIn("do-not-store", json.dumps(evidence))
        self.assertNotIn("private-imds-token", json.dumps(evidence))

    def test_imdsv2_uses_token_put_authenticated_gets_and_no_proxy(self):
        self.environment()
        self.assertEqual([request.get_method() for request, _ in self.requests], ["PUT", "GET", "GET"])
        request = self.requests[0][0]
        headers = {key.lower(): value for key, value in request.headers.items()}
        self.assertEqual(headers["x-aws-ec2-metadata-token-ttl-seconds"], "60")
        for request, kwargs in self.requests[1:]:
            headers = {key.lower(): value for key, value in request.headers.items()}
            self.assertEqual(headers["x-aws-ec2-metadata-token"], "private-imds-token")
            self.assertEqual(kwargs["timeout"], 5)
        self.assertEqual(self.factory.call_args.args[0].proxies, {})
        self.assertIsInstance(self.factory.call_args.args[1], aws_environment.NoMetadataRedirect)

    def test_metadata_redirect_is_refused(self):
        self.assertIsNone(aws_environment.NoMetadataRedirect().redirect_request(
            None, None, 302, "Found", {}, "https://another-host/",
        ))

    def test_empty_or_malformed_imdsv2_token_stops_before_metadata(self):
        for token in (b"", b"token\n", b"token\t", b"token\x7f", b"\xff"):
            with self.subTest(token=token), self.assertRaises(ValueError):
                self.environment(token=token)
            self.assertEqual(len(self.requests), 1)

    def test_metadata_failure_never_falls_back_to_imdsv1(self):
        with patch.object(aws_environment.platform, "system", return_value="Linux"), \
                patch.object(aws_environment.platform, "machine", return_value="x86_64"), \
                patch.object(aws_environment, "build_opener") as factory, \
                patch.object(aws_environment.subprocess, "run") as docker:
            factory.return_value.open.side_effect = HTTPError(
                aws_environment.IMDS_URL, 403, "Forbidden", None, None,
            )
            with self.assertRaises(HTTPError):
                aws_environment.read_environment()
        self.assertEqual(factory.return_value.open.call_count, 1)
        docker.assert_not_called()

    def test_spot_or_unknown_lifecycle_is_rejected(self):
        for lifecycle in ("spot", "", "unknown"):
            with self.subTest(lifecycle=lifecycle), self.assertRaises(ValueError):
                self.environment(lifecycle=lifecycle)

    def test_remote_docker_context_is_rejected(self):
        with self.assertRaises(ValueError):
            self.environment(endpoint="ssh://another-host")

    def test_docker_context_takes_precedence_over_local_host(self):
        with self.assertRaises(ValueError):
            self.environment(endpoint="tcp://another-host:2376", context="remote",
                             host="unix:///var/run/docker.sock")

    def test_invalid_metadata_and_docker_are_rejected(self):
        with self.assertRaises(ValueError):
            self.environment(metadata={"architecture": "x86_64"})
        with self.assertRaises(ValueError):
            self.environment(docker={"OSType": "windows"})
        with self.assertRaises(ValueError):
            self.environment(docker=[])

    def test_local_windows_host_is_rejected_before_network(self):
        with patch.object(aws_environment.platform, "system", return_value="Windows"), \
                patch.object(aws_environment, "build_opener") as opener, self.assertRaises(ValueError):
            aws_environment.read_environment()
        opener.assert_not_called()

    def test_arm_host_is_rejected_before_network(self):
        with patch.object(aws_environment.platform, "system", return_value="Linux"), \
                patch.object(aws_environment.platform, "machine", return_value="aarch64"), \
                patch.object(aws_environment, "build_opener") as opener, self.assertRaises(ValueError):
            aws_environment.read_environment()
        opener.assert_not_called()


if __name__ == "__main__":
    unittest.main()
