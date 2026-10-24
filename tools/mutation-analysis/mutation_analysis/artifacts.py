"""Compatibility imports for existing consumers."""

from mutation_analysis.evidence.artifacts import (
    ImmutableArtifactError,
    _REPORTS,
    _serialize_json,
    _publish,
    write_immutable_bytes,
    write_json_once,
    write_file_once,
    write_report_projection,
)
