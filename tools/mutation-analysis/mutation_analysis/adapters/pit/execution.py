"""adapters: pit: execution."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from mutation_analysis.evidence.artifacts import write_json_once
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.adapters.pit.mapping import selected_classes
from mutation_analysis.execution.oci_executor import DockerOciExecutor
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.adapters.pit.filters import materialize_pit_filter
from mutation_analysis.adapters.pit.models import PitBlockedError, PitMutation
from mutation_analysis.adapters.pit.parser import parse_pit_xml


def execute_pit(
    config: ProjectConfig, image_digest: str, mapping: Mapping[str, Sequence[str]],
    source_paths: Sequence[str], output_dir: Path, *, dry_run: bool,
    executor: DockerOciExecutor | None = None,
) -> tuple[PitMutation, ...]:
    """Preserve native attempt and audited records, without claiming qualification."""
    if config.language != "java" or config.pit_argv is None:
        raise PitBlockedError("PIT requires a Java configuration")
    classes = selected_classes(mapping, source_paths)
    if not classes:
        return ()
    filter_path = materialize_pit_filter(output_dir, config.build_system, classes, dry_run=dry_run, workers=config.workers)
    argv = tuple("/input/filter" if item == "{filter}" else item for item in config.pit_argv)
    write_json_once(output_dir, "request.json", {
        "anchor_sha": config.anchor_sha, "image_digest": image_digest,
        "argv": list(argv), "target_classes": list(classes), "dry_run": dry_run,
        "profile": {"tool": config.profile.tool, "version": config.profile.version,
                    "operators": list(config.profile.operators), "qualified": False},
        "timeout_factor": 1.25, "timeout_constant_milliseconds": 4000,
        "workers": config.workers, "full_mutation_matrix": False,
    })
    runner = executor or DockerOciExecutor(user=config.container_user)
    native = runner.execute(
        image_digest=image_digest, checkout_path=config.repository_path, argv=argv,
        cwd=".", env={}, timeout=config.mutation_timeout_seconds,
        input_files={"filter": filter_path}, capture_paths=(), output_dir=output_dir / "execution",
    )
    if native.state != "completed" or native.native_exit_code != 0 or native.timed_out:
        raise PitBlockedError(f"PIT command failed or incomplete; evidence: {native.receipt_path}")
    report = contained_path(output_dir, "execution/native/output/raw/mutations.xml")
    return parse_pit_xml(report, mapping, source_paths, dry_run=dry_run)
