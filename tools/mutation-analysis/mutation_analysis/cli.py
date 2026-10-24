"""Command parsing and exit-code translation for the independent tool."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from mutation_analysis.evidence.artifacts import ImmutableArtifactError, write_json_once
from mutation_analysis.execution.baseline import (
    BaselineBlockedError,
    prepare_baseline,
    require_baseline,
)
from mutation_analysis.configuration.config import ConfigValidationError, load_config
from mutation_analysis.acceptance.models import CorpusBlockedError
from mutation_analysis.acceptance.corpus import consolidate_corpus
from mutation_analysis.adapters.cosmic_ray.models import CosmicRayBlockedError
from mutation_analysis.execution.qualification_entrypoints import qualify_cosmic_ray
from mutation_analysis.history.models import HistoryScopesError
from mutation_analysis.history.scopes import build_temporal_scopes, scopes_document
from mutation_analysis.evidence.paths import PathValidationError, contained_path
from mutation_analysis.adapters.pit.models import PitBlockedError
from mutation_analysis.execution.qualification_entrypoints import qualify_pit
from mutation_analysis.configuration.profiles import ProfileValidationError
from mutation_analysis.reporting.models import ReportBlockedError
from mutation_analysis.reporting.report import generate_report
from mutation_analysis.evidence.run_receipts import RunBlockedError
from mutation_analysis.execution.runner import run_project


_TASKS = {
    "scopes": "M04", "baseline": "M06", "qualify": "M08/M10",
    "run": "M12", "report": "M14", "corpus": "M13",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mutation-analysis")
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("validate", *_TASKS):
        subparser = subparsers.add_parser(command)
        if command == "corpus":
            subparser.add_argument("--configs", type=Path, required=True)
        else:
            subparser.add_argument("--config", type=Path, required=True)
        if command != "validate":
            subparser.add_argument("--output", type=Path, required=True)
        if command in {"run", "report"}:
            subparser.add_argument("--mode", choices=("development", "official"), required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "corpus":
            path = consolidate_corpus(args.configs, args.output)
            print(f"Corpus decisions preserved: {path}; responsible approval is consumed, never generated.")
            return 0
        config = load_config(args.config)
        if args.command == "scopes":
            scopes = build_temporal_scopes(
                config.repository_path, config.anchor_sha, config.production_roots,
                config.excluded_paths, config.language,
            )
            root = contained_path(args.output, config.project_id)
            path = write_json_once(root, "scopes.json", scopes_document(config.project_id, scopes))
            print(f"Git scopes preserved: {path}")
            return 0
        if args.command == "baseline":
            path = prepare_baseline(config, args.output)
            print(f"Baseline completed: {path}; profile selected, not qualified.")
            return 0
        if args.command in {"qualify", "run"}:
            require_baseline(config, args.output)
        if args.command == "qualify" and config.language == "java":
            path = qualify_pit(config, args.output)
            print(f"PIT native checks completed: {path}; corpus/profile qualification remains pending.")
            return 0
        if args.command == "qualify" and config.language == "python":
            path = qualify_cosmic_ray(config, args.output)
            print(f"Cosmic Ray native checks completed: {path}; corpus/profile qualification remains pending.")
            return 0
        if args.command == "run":
            path = run_project(config, args.output, args.mode)
            print(f"Mutation runs preserved: {path}; mode={args.mode}. No research qualification is inferred.")
            return 0
        if args.command == "report":
            path = generate_report(config, args.output, args.mode)
            print(f"Temporal report rebuilt: {path}; mode={args.mode}.")
            if args.mode == "official":
                print(f"Final execution summary rebuilt: {path.with_name('summary.json')}; corpus acceptance is separate.")
            return 0
        if args.command != "validate":
            print(f"blocked: {args.command} requires task {_TASKS[args.command]}", file=sys.stderr)
            return 1
        print(f"Valid configuration: {config.project_id}; profile selected, not qualified.")
        return 0
    except (ConfigValidationError, ProfileValidationError, HistoryScopesError,
            BaselineBlockedError, PitBlockedError, CosmicRayBlockedError, ImmutableArtifactError,
            PathValidationError, RunBlockedError, CorpusBlockedError, ReportBlockedError, OSError) as error:
        print(f"blocked: {error}", file=sys.stderr)
        return 1
