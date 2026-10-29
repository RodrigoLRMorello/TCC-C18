"""Apply only the two iterator-cleanup hunks authorized for the diagnostic image."""

import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path

HEAD_SHA = "d6d35b7e64b47e318abbf249672faaed7f8907a5"
ALLOWED_FILES = {"httpcore/_async/http11.py", "httpcore/_sync/http11.py"}


def main() -> None:
    root = Path(__file__).resolve().parent
    snapshot = json.loads((root / "upstream-httpcore-1119.json").read_text(encoding="utf-8-sig"))
    if snapshot["pull_request"]["head"]["sha"] != HEAD_SHA:
        raise ValueError("unexpected upstream patch SHA")
    if importlib.metadata.version("httpcore") != "1.0.9":
        raise ValueError("expected the original httpcore 1.0.9 dependency")
    installed = Path(importlib.util.find_spec("httpcore").origin).parent.parent
    manifest = {"diagnostic_only": True, "upstream_head_sha": HEAD_SHA, "files": []}
    changes = []
    for entry in snapshot["files"]:
        name = entry["filename"]
        if name not in ALLOWED_FILES:
            continue
        lines = entry["patch"].splitlines(keepends=True)
        if sum(line.startswith("@@") for line in lines) != 1:
            raise ValueError(f"expected one cleanup hunk for {name}")
        old = "".join(line[1:] for line in lines if line.startswith((" ", "-")))
        new = "".join(line[1:] for line in lines if line.startswith((" ", "+")))
        # API patch strings may omit the final newline of the last context line.
        if not old.endswith("\n"):
            old += "\n"
        if not new.endswith("\n"):
            new += "\n"
        path = installed / name
        original = path.read_bytes()
        source = original.decode("utf-8")
        if source.count(old) != 1:
            raise ValueError(f"original cleanup hunk does not match uniquely: {name}")
        updated = source.replace(old, new, 1).encode("utf-8")
        changes.append((path, updated))
        manifest["files"].append({
            "path": name, "before_sha256": hashlib.sha256(original).hexdigest(),
            "after_sha256": hashlib.sha256(updated).hexdigest(),
        })
    if {entry["path"] for entry in manifest["files"]} != ALLOWED_FILES:
        raise ValueError("missing authorized cleanup patch")
    for path, updated in changes:
        path.write_bytes(updated)
    (root / "applied-patch.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8",
    )
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
