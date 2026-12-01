"""Synthetic constructors only; these fixtures never establish qualification."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT


DIGEST = "sha256:" + "a" * 64

class FakeDocker:
    """Docker boundary fixture; never a native OCI proof."""

    def __init__(self, outcome: str = "success") -> None:
        self.outcome = outcome
        self.calls: list[list[str]] = []
        self.containers: dict[str, dict[str, object]] = {}

    def run(self, argv, *, timeout=30):
        argv = list(argv)
        self.calls.append(argv)
        stdout, stderr, code = b"", b"", 0
        if argv[1:3] == ["image", "inspect"]:
            stdout = json.dumps([{"Id": DIGEST, "Os": "linux"}]).encode()
        elif argv[1] == "build":
            if self.outcome == "build-failed":
                code, stderr = 1, b"build failure\n"
            elif self.outcome == "build-timeout":
                raise subprocess.TimeoutExpired(argv, timeout, output=b"build partial\n")
            else:
                Path(argv[argv.index("--iidfile") + 1]).write_text(DIGEST, encoding="utf-8")
        elif argv[1] == "create":
            name = argv[argv.index("--name") + 1]
            mounts = {}
            for index, value in enumerate(argv):
                if value == "--mount":
                    fields = dict(part.split("=", 1) for part in argv[index + 1].split(",") if "=" in part)
                    mounts[fields["dst"]] = Path(fields["src"])
            self.containers[name] = {"argv": argv, "mounts": mounts, "code": 0}
            if self.outcome == "create-failed":
                code, stderr = 1, b"create failed\n"
        elif argv[1] == "start":
            name = argv[-1]
            container = self.containers[name]
            create = container["argv"]
            if create[create.index("--entrypoint") + 1] != "/bin/sh":
                workspace = container["mounts"]["/workspace/repo"]
                output = container["mounts"]["/output"]
                (workspace / "source.py").write_text("changed in copy\n", encoding="utf-8")
                (workspace / "classes").mkdir()
                (workspace / "classes/Example.class").write_bytes(b"class bytes")
                (workspace / "unconfigured").write_bytes(b"must not be captured")
                (output / "raw/result.txt").write_bytes(b"native evidence\n")
                if self.outcome == "timeout":
                    container["code"] = 137
                    raise subprocess.TimeoutExpired(argv, timeout, output=b"partial stdout\n",
                                                    stderr=b"partial stderr\n")
                code = 7 if self.outcome == "nonzero" else 0
                container["code"] = code
                stdout, stderr = b"suite stdout\n", b"suite stderr\n"
        elif argv[1] == "kill":
            pass
        elif argv[1:3] == ["container", "inspect"]:
            if self.outcome == "inspect-failed":
                return subprocess.CompletedProcess(argv, 1, b"", b"inspection failed")
            container = self.containers[argv[-1]]
            create = container["argv"]
            stdout = json.dumps([{
                "Image": DIGEST, "HostConfig": {"NetworkMode": "none", "ReadonlyRootfs": True},
                "Config": {"User": create[create.index("--user") + 1]},
                "State": {"Running": False, "ExitCode": container["code"]},
            }]).encode()
        elif argv[1:3] == ["container", "rm"]:
            self.containers.pop(argv[-1], None)
        else:
            raise AssertionError(argv)
        return subprocess.CompletedProcess(argv, code, stdout, stderr)
