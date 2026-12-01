"""Explicit EC2 launches and authenticated SSH; no account-plan or IAM mutations."""

from __future__ import annotations

import base64
import hashlib
import ipaddress
import json
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import time

from mutation_analysis.infrastructure.aws_s3 import AwsS3
from mutation_analysis.infrastructure.batch.common import BatchError, run
from mutation_analysis.infrastructure.batch.plan import LAUNCH_FIELDS
from mutation_analysis.reproducibility.manifest import json_bytes


class Ec2:
    def __init__(self, profile: str | None, region: str):
        self.client = AwsS3(profile=profile, region=region, timeout_seconds=120)

    def call(self, *arguments: str) -> dict:
        argv = self.client._command(["ec2", *arguments, "--output", "json"])
        try:
            result = subprocess.run(argv, env=self.client._environment(), capture_output=True, timeout=180, check=False)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise BatchError("EC2 AWS CLI unavailable or timed out") from error
        if result.returncode:
            raise BatchError("EC2 AWS CLI failed; check permissions, eligibility, quota and region")
        try:
            return json.loads(result.stdout) if result.stdout.strip() else {}
        except ValueError as error:
            raise BatchError("invalid EC2 CLI response") from error

    def describe(self, instance_id: str) -> dict:
        response = self.call("describe-instances", "--instance-ids", instance_id)
        return response["Reservations"][0]["Instances"][0]

    def instance(self, worker: dict, plan: dict, binding: dict | None) -> dict:
        instance_id = binding["instance_id"] if binding else worker.get("instance_id")
        if instance_id is None:
            matches = self.call("describe-instances", "--filters",
                                f"Name=tag:TccBatch,Values={plan['batch_id']}",
                                f"Name=tag:TccWorker,Values={worker['id']}",
                                "Name=instance-state-name,Values=pending,running,stopping,stopped")
            instances = [item for reservation in matches["Reservations"] for item in reservation["Instances"]]
            if len(instances) > 1:
                raise BatchError("multiple instances already assigned to this worker; inspect before starting")
            if instances:
                instance_id = instances[0]["InstanceId"]
        if instance_id is None:
            launch = dict(next(item for item in plan["workers"] if item["id"] == worker["id"])["launch"])
            if set(launch) != LAUNCH_FIELDS:
                raise BatchError("launch JSON must explicitly supply AMI, type, subnet, security groups, key, profile and EBS mappings")
            image = self.call("describe-images", "--image-ids", launch["ImageId"])["Images"][0]
            kind = self.call("describe-instance-types", "--instance-types", launch["InstanceType"])["InstanceTypes"][0]
            if (image.get("Architecture") != "x86_64" or image.get("RootDeviceType") != "ebs"
                    or not image.get("FreeTierEligible") or not kind.get("FreeTierEligible")):
                raise BatchError("launch requires a Free Tier eligible x86-64 EBS AMI and instance type")
            for mapping in launch["BlockDeviceMappings"]:
                volume = mapping.get("Ebs", {})
                if (not volume.get("Encrypted") or volume.get("DeleteOnTermination") is not False
                        or type(volume.get("VolumeSize")) is not int or volume["VolumeSize"] < 1):
                    raise BatchError("EBS mappings require encryption, explicit size and DeleteOnTermination=false")
            if not any(mapping["DeviceName"] == image["RootDeviceName"] for mapping in launch["BlockDeviceMappings"]):
                raise BatchError("launch must explicitly configure the root EBS device")
            tags = [{"Key": "Project", "Value": "TCC-C18"}, {"Key": "TccBatch", "Value": plan["batch_id"]},
                    {"Key": "TccWorker", "Value": worker["id"]}]
            launch.update(MinCount=1, MaxCount=1, InstanceInitiatedShutdownBehavior="stop",
                          MetadataOptions={"HttpTokens": "required", "HttpPutResponseHopLimit": 1},
                          TagSpecifications=[{"ResourceType": kind, "Tags": tags} for kind in ("instance", "volume")],
                          ClientToken=hashlib.sha256(json_bytes([plan, worker["id"]])).hexdigest())
            launch["NetworkInterfaces"] = [{"DeviceIndex": 0, "AssociatePublicIpAddress": True,
                                             "SubnetId": launch.pop("SubnetId"),
                                             "Groups": launch.pop("SecurityGroupIds")}]
            if launch["InstanceType"].startswith(("t3.", "t3a.")):
                launch["CreditSpecification"] = {"CpuCredits": "standard"}
            with tempfile.TemporaryDirectory(prefix="batch-launch-") as name:
                path = Path(name) / "launch.json"
                path.write_bytes(json_bytes(launch))
                instance_id = self.call("run-instances", "--cli-input-json", "file://" + str(path.absolute()))["Instances"][0]["InstanceId"]
        instance = self.describe(instance_id)
        if instance["State"]["Name"] == "stopped":
            self.call("start-instances", "--instance-ids", instance_id)
        for _ in range(60):
            instance = self.describe(instance_id)
            if instance["State"]["Name"] == "running" and instance.get("PublicIpAddress"):
                break
            if instance["State"]["Name"] in {"shutting-down", "terminated"}:
                raise BatchError("assigned EC2 instance is terminating")
            time.sleep(5)
        else:
            raise BatchError("EC2 instance did not become reachable; preserve and inspect its state")
        if (instance.get("Architecture") != "x86_64" or instance.get("RootDeviceType") != "ebs"
                or instance.get("InstanceLifecycle") or not instance.get("IamInstanceProfile")
                or instance.get("MetadataOptions", {}).get("HttpTokens") != "required"):
            raise BatchError("worker needs On-Demand x86-64, EBS, instance profile and required IMDSv2")
        behavior = self.call("describe-instance-attribute", "--instance-id", instance_id,
                             "--attribute", "instanceInitiatedShutdownBehavior")
        if behavior["InstanceInitiatedShutdownBehavior"]["Value"] != "stop":
            raise BatchError("instance-initiated shutdown must be configured as stop")
        return instance


def host_keys(ec2: Ec2, instance: dict, directory: Path, supplied: str | None) -> Path:
    """Pin an Ed25519 key to fingerprints from the authenticated EC2 console API."""
    if supplied:
        return Path(supplied)
    path = directory / f"{instance['InstanceId']}.known-hosts"
    if path.exists():
        return path
    address = str(ipaddress.ip_address(instance["PublicIpAddress"]))
    for _ in range(30):
        output = ec2.call("get-console-output", "--instance-id", instance["InstanceId"], "--latest").get("Output", "")
        # CLI versions may return the API's base64 field or already decoded text.
        if "SHA256:" not in output:
            try:
                output = base64.b64decode(output, validate=True).decode("utf-8", errors="replace")
            except (ValueError, UnicodeError):
                output = ""
        fingerprints = set(re.findall(r"SHA256:[A-Za-z0-9+/]+", output))
        try:
            scan = run(["ssh-keyscan", "-T", "10", "-t", "ed25519", address], timeout=15)
            with tempfile.TemporaryDirectory(prefix="batch-host-key-") as name:
                scanned = Path(name) / "keys"
                scanned.write_bytes(scan)
                observed = run(["ssh-keygen", "-l", "-f", str(scanned), "-E", "sha256"], timeout=15).decode()
            key_fingerprints = set(re.findall(r"SHA256:[A-Za-z0-9+/]+", observed))
            if key_fingerprints and key_fingerprints.issubset(fingerprints):
                lines = [line.split() for line in scan.decode().splitlines() if line and not line.startswith("#")]
                path.write_text("".join(f"{instance['InstanceId']} {parts[1]} {parts[2]}\n" for parts in lines), encoding="utf-8")
                return path
        except BatchError:
            pass
        time.sleep(5)
    raise BatchError("SSH host key could not be authenticated against EC2 console fingerprints")


class Remote:
    def __init__(self, worker: dict, instance: dict, known_hosts: Path):
        self.address = str(ipaddress.ip_address(instance["PublicIpAddress"]))
        self.options = ["-i", worker["ssh_key"], "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
                        "-o", "ConnectTimeout=15", "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=3",
                        "-o", f"UserKnownHostsFile={known_hosts}", "-o", f"HostKeyAlias={instance['InstanceId']}"]

    def shell(self, script: str, log: Path) -> None:
        run(["ssh", *self.options, "ubuntu@" + self.address, "sh -c " + shlex.quote(script)], log=log, timeout=1800)

    def copy(self, source: Path, destination: str, log: Path) -> None:
        # Destination is constructed only from fixed paths and validated identifiers.
        run(["scp", *self.options, str(source), "ubuntu@" + self.address + ":" + destination], log=log, timeout=3600)
