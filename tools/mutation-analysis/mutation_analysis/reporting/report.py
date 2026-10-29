"""Publish reports and automatic acceptance after the canonical native audit."""

from pathlib import Path

from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.evidence.artifacts import write_report_projection
from mutation_analysis.evidence.paths import contained_path
from mutation_analysis.acceptance.candidate import finalize_candidate
from mutation_analysis.acceptance.decisions import automatic
from mutation_analysis.reporting.document import build_report, _document
from mutation_analysis.reporting.models import ReportBlockedError
from mutation_analysis.reporting.rendering import _markdown
from mutation_analysis.reporting.summary import _final_summary


def generate_report(config: ProjectConfig, output: Path, mode: str) -> Path:
    """Publish replaceable JSON/Markdown after all requested-mode validation succeeds."""
    try:
        document = build_report(config, output, mode)
    except ReportBlockedError:
        if mode == "official" and automatic(config):
            finalize_candidate(config, output, None)
        raise
    markdown = _markdown(document)
    root = contained_path(output, config.project_id)
    path = write_report_projection(root, "report.json", document)
    write_report_projection(root, "report.md", markdown)
    if mode == "official":
        acceptance = finalize_candidate(config, output, document) if automatic(config) else None
        if acceptance is not None and acceptance["decision"] != "accepted":
            raise ReportBlockedError(f"automatic acceptance blocked: {acceptance['reasons']}")
        write_report_projection(root, "summary.json", _final_summary(config, document, acceptance=acceptance))
    return path
