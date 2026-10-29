"""infrastructure: launcher."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from mutation_analysis.evidence.artifacts import write_immutable_bytes, write_json_once
from mutation_analysis.configuration.config import load_config
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.execution.contracts import FLOW_CONTRACT
from mutation_analysis.history.models import WINDOWS
from mutation_analysis.execution.prerequisites import require_run_prerequisites
from mutation_analysis.resources import COMPONENT_ROOT as COMPONENT, controller_digest
from mutation_analysis.infrastructure.environment import read_environment
from mutation_analysis.acceptance.decisions import (
    COLLECTION_PATH, automatic, read_acceptance, read_collection,
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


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
            authorization_path = root / COLLECTION_PATH if automatic(config) else config.research_approval
            approval = authorization_path.read_bytes()
            authorization_name = "collection-decision.json" if automatic(config) else "collection-approval.json"
            write_immutable_bytes(control, authorization_name, approval)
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
            if approval is not None and authorization_path.read_bytes() != approval:
                kind = "authorization" if automatic(config) else "approval"
                raise ValueError(f"collection {kind} changed during execution")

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
            if automatic(config):
                state["collection_decision"] = read_collection(config, root)["decision"]
                state["next_step"] = "collect; automatic authorization is ready"
            else:
                state["next_step"] = "review evidence and supply bound collection approval"
        else:
            state["report"] = str(root / "report.json")
            if automatic(config):
                report = json.loads((root / "report.json").read_text(encoding="utf-8"))
                state["candidate_acceptance"] = read_acceptance(config, root, report)["decision"]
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
