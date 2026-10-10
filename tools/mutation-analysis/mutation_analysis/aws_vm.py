"""Run the existing preparation and official flow on an AWS EC2 Linux VM."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from mutation_analysis.artifacts import write_immutable_bytes, write_json_once
from mutation_analysis.config import load_config
from mutation_analysis.paths import contained_path
from mutation_analysis.qualification import FLOW_CONTRACT, WINDOWS
from mutation_analysis.runner import require_run_prerequisites


IMDS_URL = "http://169.254.169.254/latest"
COMPONENT = Path(__file__).resolve().parents[1]


class NoMetadataRedirect(HTTPRedirectHandler):
    """Keep the short-lived IMDSv2 token on the fixed link-local endpoint."""

    def redirect_request(
        self, request: Request, response: object, code: int, message: str,
        headers: object, new_url: str,
    ) -> None:
        return None


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def controller_digest() -> str:
    """Identify runtime source and profiles, including uncommitted changes."""
    digest = hashlib.sha256()
    package = COMPONENT / "mutation_analysis"
    for path in sorted([*package.glob("*.py"), *package.glob("profiles/*.json")]):
        digest.update(path.relative_to(COMPONENT).as_posix().encode("utf-8") + b"\0")
        digest.update(path.read_bytes() + b"\0")
    return digest.hexdigest()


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


def execute_phase(phase: str, config_path: Path, output: Path, control: Path) -> int:
    """Preserve one launch; reuse the core's scientific and native gates."""
    config_path, output, control = config_path.resolve(), output.resolve(), control.resolve()
    if phase not in {"prepare", "collect"}:
        raise ValueError("phase must be prepare or collect")
    # Keep launcher projections outside immutable native evidence.
    if control == output or output in control.parents or control in output.parents:
        raise ValueError("control and output must be separate directories")
    control.mkdir(parents=True, exist_ok=False)
    state: dict[str, object] = {
        "state": "running", "stage": "preflight", "phase": phase,
        "pid": os.getpid(), "started_at_utc": utc_now(), "stages": [],
        "config": str(config_path), "output": str(output),
        "flow_contract": FLOW_CONTRACT, "official_collection": phase == "collect",
        "candidate_acceptance": "not-evaluated; run corpus separately",
    }

    def publish() -> None:
        temporary = control / "status.tmp"
        temporary.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        temporary.replace(control / "status.json")

    publish()
    return_code = 1
    try:
        configuration = config_path.read_bytes()
        source_digest = controller_digest()
        config = load_config(config_path)
        root = contained_path(output, config.project_id)
        if FLOW_CONTRACT != "mutation-flow-v2":
            raise ValueError("expected mutation-flow-v2")
        if phase == "prepare" and root.exists() and any(root.iterdir()):
            raise ValueError("preparation requires a fresh project output")
        if phase == "collect" and any(
            (root / "runs" / window / "official").exists() for window in WINDOWS
        ):
            raise ValueError("official evidence exists; partial attempts cannot be resumed")
        environment = read_environment()
        write_json_once(control, "environment.json", environment)
        if phase == "collect":
            prepared = json.loads((root / "aws-vm.json").read_text(encoding="utf-8"))
            if prepared != environment:
                raise ValueError("VM, Docker or controller differs from preparation")
            lock, _, _ = require_run_prerequisites(config, output, "official")
            state["image_digest"] = lock["image_digest"]
            approval = config.research_approval.read_bytes()
            write_immutable_bytes(control, "collection-approval.json", approval)
            stages = ("run", "report")
        else:
            approval = None
            write_json_once(root, "aws-vm.json", environment)
            stages = ("validate", "scopes", "baseline", "qualify")
        write_immutable_bytes(control, "configuration.json", configuration)
        state.update(project_id=config.project_id, anchor_sha=config.anchor_sha,
                     workers=config.workers, config_sha256=hashlib.sha256(configuration).hexdigest())
        process_environment = dict(os.environ)
        process_environment.update(PYTHONPATH=str(COMPONENT), PYTHONUNBUFFERED="1",
                                   PYTHONDONTWRITEBYTECODE="1")

        def check_inputs() -> None:
            if config_path.read_bytes() != configuration or controller_digest() != source_digest:
                raise ValueError("configuration or controller changed during execution")
            if approval is not None and config.research_approval.read_bytes() != approval:
                raise ValueError("collection approval changed during execution")

        for stage in stages:
            check_inputs()
            state["stage"] = stage
            publish()
            argv = [sys.executable, "-B", "-u", "-m", "mutation_analysis", stage,
                    "--config", str(config_path)]
            if stage != "validate":
                argv.extend(("--output", str(output)))
            if phase == "collect":
                argv.extend(("--mode", "official"))
            started = utc_now()
            with (control / f"{stage}.log").open("xb") as log:
                process = subprocess.run(argv, cwd=COMPONENT, env=process_environment,
                                         stdout=log, stderr=subprocess.STDOUT, check=False)
            state["stages"].append({
                "stage": stage, "argv": argv, "started_at_utc": started,
                "completed_at_utc": utc_now(), "exit_code": process.returncode,
            })
            publish()
            if process.returncode:
                raise RuntimeError(f"{stage} failed with exit code {process.returncode}; see {stage}.log")
            check_inputs()
        if phase == "prepare":
            decision = json.loads((root / "qualification/decision.json").read_text(encoding="utf-8"))
            if decision["state"] != "complete":
                raise ValueError("technical qualification is incomplete")
            state["next_step"] = "review evidence and supply bound collection approval"
        else:
            state["report"] = str(root / "report.json")
        state.update(state="completed", stage="finished")
        return_code = 0
    except KeyboardInterrupt:
        state.update(state="interrupted", error="execution interrupted; preserve this attempt")
        return_code = 130
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.SubprocessError) as error:
        state.update(state="failed", error=str(error))
    state.update(exit_code=return_code, completed_at_utc=utc_now(),
                 disk_free_bytes=shutil.disk_usage(control).free)
    publish()
    write_json_once(control, "result.json", state)
    return return_code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("prepare", "collect"), required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--control", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        return execute_phase(args.phase, args.config, args.output, args.control)
    except (OSError, ValueError) as error:
        print(f"AWS launch blocked: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
