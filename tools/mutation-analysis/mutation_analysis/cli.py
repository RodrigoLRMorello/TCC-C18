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
from mutation_analysis.acceptance.decisions import automatic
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
from mutation_analysis.reproducibility.archive import verify_package
from mutation_analysis.reproducibility.catalog import import_package
from mutation_analysis.reproducibility.manifest import PackageError, read_json
from mutation_analysis.reproducibility.package import create_package
from mutation_analysis.reproducibility.restore import restore_package
from mutation_analysis.infrastructure.package_transport import import_s3_package, upload_package
from mutation_analysis.infrastructure.batch import cli as batch_cli


_TASKS = {
    "scopes": "M04", "baseline": "M06", "qualify": "M08/M10",
    "run": "M12", "report": "M14", "corpus": "M13",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mutation-analysis")
    subparsers = parser.add_subparsers(dest="command", required=True)
    batch_cli.add_parser(subparsers)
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
    package = subparsers.add_parser("package", help="Seal stopped evidence and reproduction inputs")
    for flag in ("config", "output", "workspace", "destination"):
        package.add_argument(f"--{flag}", type=Path, required=True)
    package.add_argument("--batch-id", required=True)
    package.add_argument("--attempt-id", required=True)
    package.add_argument("--kind", choices=("official", "diagnostic"), default="official")
    package.add_argument("--control", type=Path, action="append", default=[])
    for command in ("verify-package", "restore", "import-package"):
        subparser = subparsers.add_parser(command)
        subparser.add_argument("--package", type=Path, required=True)
        if command != "verify-package":
            subparser.add_argument("--destination", type=Path, required=True)
    upload = subparsers.add_parser("upload-package", help="Upload and verify a sealed package using AWS CLI v2")
    upload.add_argument("--package", type=Path, required=True)
    upload.add_argument("--destination", required=True, help="s3://bucket/optional-prefix")
    upload.add_argument("--receipt", type=Path, required=True, help="Local receipt outside the sealed package")
    remote_import = subparsers.add_parser("import-s3-package", help="Download a confirmed S3 package and import locally")
    remote_import.add_argument("--source", required=True, help="S3 URI of transfer.json")
    remote_import.add_argument("--destination", type=Path, required=True)
    for subparser in (upload, remote_import):
        subparser.add_argument("--profile")
        subparser.add_argument("--region")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "batch":
            return batch_cli.execute(args)
        if args.command == "upload-package":
            uri = upload_package(args.package, args.destination, args.receipt, profile=args.profile, region=args.region)
            print(f"S3 package readback verified: {uri}; local receipt: {args.receipt}.")
            return 0
        if args.command == "import-s3-package":
            path = import_s3_package(args.source, args.destination, profile=args.profile, region=args.region)
            print(f"S3 package verified and imported: {path}; catalog and separate transport receipt preserved.")
            return 0
        if args.command == "package":
            path = create_package(args.config, args.output, args.workspace, args.destination,
                                  batch_id=args.batch_id, attempt_id=args.attempt_id,
                                  kind=args.kind, controls=tuple(args.control))
            state = read_json(path / "decision.json")["scientific_acceptance"]
            print(f"Research package preserved: {path}; scientific acceptance: {state}.")
            return 0
        if args.command == "verify-package":
            manifest = verify_package(args.package)
            if manifest["schema_version"] == 2:
                print("Package byte integrity verified; acceptance is recorded in decision.json; native audit requires restoration.")
            else:
                print("Package byte integrity verified; native audit requires restoration; scientific acceptance not evaluated.")
            return 0
        if args.command == "restore":
            print(f"Restoration receipt: {restore_package(args.package, args.destination)}")
            return 0
        if args.command == "import-package":
            print(f"Local package imported and catalog updated: {import_package(args.package, args.destination)}")
            return 0
        if args.command == "corpus":
            path = consolidate_corpus(args.configs, args.output)
            print(f"Corpus decisions preserved: {path}; individual decisions and language coverage recorded.")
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
            next_step = "automatic collection decision recorded" if automatic(config) else "corpus/profile qualification remains pending"
            print(f"PIT native checks completed: {path}; {next_step}.")
            return 0
        if args.command == "qualify" and config.language == "python":
            path = qualify_cosmic_ray(config, args.output)
            next_step = "automatic collection decision recorded" if automatic(config) else "corpus/profile qualification remains pending"
            print(f"Cosmic Ray native checks completed: {path}; {next_step}.")
            return 0
        if args.command == "run":
            path = run_project(config, args.output, args.mode)
            print(f"Mutation runs preserved: {path}; mode={args.mode}. No research qualification is inferred.")
            return 0
        if args.command == "report":
            path = generate_report(config, args.output, args.mode)
            print(f"Temporal report rebuilt: {path}; mode={args.mode}.")
            if args.mode == "official":
                state = "automatic acceptance recorded" if automatic(config) else "corpus acceptance is separate"
                print(f"Final execution summary rebuilt: {path.with_name('summary.json')}; {state}.")
            return 0
        if args.command != "validate":
            print(f"blocked: {args.command} requires task {_TASKS[args.command]}", file=sys.stderr)
            return 1
        print(f"Valid configuration: {config.project_id}; profile selected, not qualified.")
        return 0
    except (ConfigValidationError, ProfileValidationError, HistoryScopesError,
            BaselineBlockedError, PitBlockedError, CosmicRayBlockedError, ImmutableArtifactError,
            PathValidationError, RunBlockedError, CorpusBlockedError, ReportBlockedError, PackageError, OSError) as error:
        print(f"blocked: {error}", file=sys.stderr)
        return 1
