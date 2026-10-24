"""infrastructure: environment."""

from __future__ import annotations

import json
import os
import platform
import subprocess
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from mutation_analysis.resources import controller_digest


IMDS_URL = "http://169.254.169.254/latest"


class NoMetadataRedirect(HTTPRedirectHandler):
    """Keep the short-lived IMDSv2 token on the fixed link-local endpoint."""

    def redirect_request(
        self, request: Request, response: object, code: int, message: str,
        headers: object, new_url: str,
    ) -> None:
        return None


def read_environment() -> dict[str, object]:
    """Use IMDSv2; retain operational fields without tokens or IAM credentials."""
    if platform.system() != "Linux" or platform.machine() not in {"x86_64", "amd64"}:
        raise ValueError("AWS execution requires an x86-64 Linux VM")
    opener = build_opener(ProxyHandler({}), NoMetadataRedirect())
    request = Request(f"{IMDS_URL}/api/token", method="PUT", headers={
        "X-aws-ec2-metadata-token-ttl-seconds": "60",
    })
    with opener.open(request, timeout=5) as response:
        token = response.read().decode("ascii")
    if not token or any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in token):
        raise ValueError("EC2 IMDSv2 returned an invalid token")
    headers = {"X-aws-ec2-metadata-token": token}
    request = Request(f"{IMDS_URL}/dynamic/instance-identity/document", headers=headers)
    with opener.open(request, timeout=5) as response:
        metadata = json.load(response)
    fields = (
        "region", "availabilityZone", "instanceType", "instanceId", "imageId", "architecture",
    )
    if not isinstance(metadata, dict) or any(
        not isinstance(metadata.get(key), str) or not metadata[key] for key in fields
    ) or metadata["architecture"] != "x86_64":
        raise ValueError("EC2 IMDS returned missing or invalid instance metadata")
    request = Request(f"{IMDS_URL}/meta-data/instance-life-cycle", headers=headers)
    with opener.open(request, timeout=5) as response:
        lifecycle = response.read().decode("ascii").strip()
    if lifecycle != "on-demand":
        raise ValueError("AWS collection requires an On-Demand instance")
    endpoint = os.environ.get("DOCKER_HOST")
    context = os.environ.get("DOCKER_CONTEXT")
    if context or not endpoint:
        command = ["docker", "context", "inspect"]
        if context:
            command.append(context)
        endpoint = subprocess.run(
            [*command, "--format", '{{(index .Endpoints "docker").Host}}'],
            check=True, capture_output=True, text=True, timeout=30,
        ).stdout.strip()
    if not endpoint.startswith("unix:///") or endpoint == "unix:///":
        raise ValueError("Docker must use a local Unix socket on the EC2 VM")
    probe = subprocess.run(
        ["docker", "info", "--format", "{{json .}}"],
        check=True, capture_output=True, text=True, timeout=30,
    )
    docker = json.loads(probe.stdout)
    if not isinstance(docker, dict) or docker.get("OSType") != "linux":
        raise ValueError("Docker Linux is unavailable")
    return {
        "aws": {**{key: metadata[key] for key in fields}, "instanceLifeCycle": lifecycle},
        "system": {"kernel": platform.release(), "machine": platform.machine(),
                   "python": platform.python_version(), "cpu_count": os.cpu_count()},
        "docker": {key: docker[key] for key in (
            "ID", "ServerVersion", "Architecture", "NCPU", "MemTotal", "OperatingSystem",
        )},
        "controller_sha256": controller_digest(),
    }
