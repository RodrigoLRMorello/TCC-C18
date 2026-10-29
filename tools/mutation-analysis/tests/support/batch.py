"""Minimal operator inputs; targets are deliberately absent from the local PC."""

import json
from pathlib import Path

from mutation_analysis.infrastructure.batch.plan import load_spec
from mutation_analysis.reproducibility.archive import check_archive
from mutation_analysis.reproducibility.manifest import read_json


def unpack(archive: Path, destination: Path, inventory_path: Path) -> None:
    destination.mkdir(parents=True, exist_ok=False)
    check_archive(archive, read_json(inventory_path)["records"], destination)


def batch_spec(root: Path, count: int = 4) -> dict:
    (root / "key.pem").write_text("not-a-real-SSH-key", encoding="utf-8")
    tasks = []
    for index in range(count):
        project = f"project-{index}"
        context = root / project
        context.mkdir()
        (context / "Dockerfile").write_text("FROM scratch\n", encoding="utf-8")
        (context / "screening.csv").write_text("url\nhttps://example.invalid/repository\n", encoding="utf-8")
        config = {"project_id": project, "anchor_sha": "a" * 40, "language": "python" if index % 2 == 0 else "java",
                  "decision_policy": "automatic-decisions-v1", "screening_record": "https://example.invalid/repository",
                  "build_context": project, "dockerfile": project + "/Dockerfile",
                  "screening_reference": project + "/screening.csv", "repository_path": "missing-on-PC"}
        (root / f"{project}.json").write_text(json.dumps(config), encoding="utf-8")
        tasks.append({"project_id": project, "attempt_id": "attempt-1", "config": f"{project}.json",
                      "repository_url": "https://example.invalid/repository"})
    document = {"schema_version": 1, "batch_id": "controlled-batch", "region": "us-east-2",
                "destination": "s3://research-bucket/mutation", "control_destination": "s3://research-bucket/mutation-control",
                "workers": [{"id": f"worker-{index}", "instance_id": "i-" + str(index) * 17, "ssh_key": "key.pem"}
                            for index in (1, 2)], "tasks": tasks}
    (root / "batch.json").write_text(json.dumps(document), encoding="utf-8")
    return load_spec(root / "batch.json")
