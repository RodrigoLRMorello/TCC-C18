import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from mutation_analysis.infrastructure.batch import ec2
from mutation_analysis.infrastructure.batch.common import BatchError
from mutation_analysis.infrastructure.batch.plan import freeze
from support.batch import batch_spec


class BatchEc2Tests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.spec = batch_spec(self.root)
        self.plan = freeze(self.spec, self.root / "frozen")
        self.api = ec2.Ec2(None, "us-east-2")
        self.instance = {"InstanceId": "i-" + "1" * 17, "State": {"Name": "running"},
                         "PublicIpAddress": "192.0.2.10", "Architecture": "x86_64", "RootDeviceType": "ebs",
                         "IamInstanceProfile": {"Arn": "controlled-profile"}, "MetadataOptions": {"HttpTokens": "required"}}

    def test_existing_instance_is_checked_for_stop_and_never_replaced(self):
        with patch.object(self.api, "describe", return_value=self.instance), \
                patch.object(self.api, "call", return_value={"InstanceInitiatedShutdownBehavior": {"Value": "stop"}}) as call:
            self.assertEqual(self.api.instance(self.spec["workers"][0], self.plan, None), self.instance)
        self.assertEqual(call.call_args.args[0], "describe-instance-attribute")

    def test_terminate_behavior_or_missing_role_prevents_dispatch(self):
        with patch.object(self.api, "describe", return_value=self.instance), \
                patch.object(self.api, "call", return_value={"InstanceInitiatedShutdownBehavior": {"Value": "terminate"}}):
            with self.assertRaisesRegex(BatchError, "stop"):
                self.api.instance(self.spec["workers"][0], self.plan, None)
        self.instance.pop("IamInstanceProfile")
        with patch.object(self.api, "describe", return_value=self.instance):
            with self.assertRaisesRegex(BatchError, "instance profile"):
                self.api.instance(self.spec["workers"][0], self.plan, None)

    def test_authenticated_console_fingerprint_is_required_before_trusting_scan(self):
        key = "AAAAC3NzaC1lZDI1NTE5AAAAIFixture"
        scan = f"192.0.2.10 ssh-ed25519 {key}\n".encode()
        with patch.object(self.api, "call", return_value={"Output": "256 SHA256:trustedfingerprint ubuntu"}), \
                patch.object(ec2, "run", side_effect=[scan, b"256 SHA256:trustedfingerprint ubuntu"]):
            path = ec2.host_keys(self.api, self.instance, self.root, None)
        self.assertEqual(path.read_text().split()[0], self.instance["InstanceId"])
        path.unlink()
        with patch.object(self.api, "call", return_value={"Output": "256 SHA256:trustedfingerprint ubuntu"}), \
                patch.object(ec2, "run", side_effect=lambda argv, **kwargs: scan if argv[0] == "ssh-keyscan" else b"256 SHA256:attacker"), \
                patch.object(ec2.time, "sleep"):
            with self.assertRaisesRegex(BatchError, "authenticated"):
                ec2.host_keys(self.api, self.instance, self.root, None)

    def test_new_instance_has_deterministic_token_imdsv2_and_retained_encrypted_ebs(self):
        worker = dict(self.spec["workers"][0])
        worker.pop("instance_id")
        launch = {"ImageId": "ami-controlled", "InstanceType": "m7i-flex.large", "SubnetId": "subnet-controlled",
                  "SecurityGroupIds": ["sg-controlled"], "KeyName": "controlled", "IamInstanceProfile": {"Name": "controlled"},
                  "BlockDeviceMappings": [{"DeviceName": "/dev/sda1", "Ebs": {
                      "Encrypted": True, "DeleteOnTermination": False, "VolumeSize": 60}}]}
        path = self.root / "launch.json"
        path.write_text(json.dumps(launch))
        worker["launch"] = str(path)
        self.plan["workers"][0] = {"id": worker["id"], "launch": launch}
        observed = []
        def call(command, *arguments):
            if command == "describe-instances":
                return {"Reservations": []}
            if command == "describe-images":
                return {"Images": [{"Architecture": "x86_64", "RootDeviceType": "ebs", "RootDeviceName": "/dev/sda1", "FreeTierEligible": True}]}
            if command == "describe-instance-types":
                return {"InstanceTypes": [{"FreeTierEligible": True}]}
            if command == "run-instances":
                observed.append(json.loads(Path(arguments[1].removeprefix("file://")).read_text()))
                return {"Instances": [self.instance]}
            return {"InstanceInitiatedShutdownBehavior": {"Value": "stop"}}
        with patch.object(self.api, "call", side_effect=call), patch.object(self.api, "describe", return_value=self.instance):
            self.api.instance(worker, self.plan, None)
            self.api.instance(worker, self.plan, None)
        self.assertEqual(observed[0]["ClientToken"], observed[1]["ClientToken"])
        self.assertEqual(observed[0]["MetadataOptions"]["HttpTokens"], "required")
        self.assertEqual(observed[0]["InstanceInitiatedShutdownBehavior"], "stop")
        self.assertNotIn("InstanceMarketOptions", observed[0])
        self.assertTrue(observed[0]["NetworkInterfaces"][0]["AssociatePublicIpAddress"])


if __name__ == "__main__":
    unittest.main()
