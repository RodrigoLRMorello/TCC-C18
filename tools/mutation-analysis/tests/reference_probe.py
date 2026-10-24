"""Capture deterministic contracts in a separate process for differential checks.

Run the same probe with each package on PYTHONPATH and compare stdout bytes.
The supplied fixture root must be identical between runs and initially empty.
No fields are discarded: fixture paths, Git dates and native durations are fixed.
Synthetic data does not establish native validation or scientific acceptance.
"""

from __future__ import annotations

import dataclasses
import json
import os
import shutil
import stat
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mutation_analysis.corpus import corpus_document
from mutation_analysis.cosmic_ray import materialize_cosmic_adapter, materialize_cosmic_config
from mutation_analysis.cosmic_timeout import observer_digest
from mutation_analysis.history_scopes import build_temporal_scopes, scopes_document
from mutation_analysis.profiles import load_profile
from mutation_analysis.pit import materialize_pit_filter
from mutation_analysis.python_mapping import map_python_sessions
from mutation_analysis.report import generate_report
from mutation_analysis.results import conclusive_consensus, summarize_mutants
from mutation_analysis.runner import _execute_condition, run_project
from support.cosmic_ray import dump_record
from support.history_scopes import GitFixture
from support.pit import mutation_xml
from support.report import ReportFixture
from support.results import ResultsFixture
from support.runner import FixturePitExecutor, RunnerFixture, write_session


def capture(root: Path) -> dict[str, object]:
    """Use controlled fixture roots rather than ignoring variable output fields."""
    counter = 0

    class FixedTemporaryDirectory:
        def __init__(self, *args, **kwargs):
            nonlocal counter
            counter += 1
            self.path = root / f"fixture-{counter}"
            self.path.mkdir()
            self.name = str(self.path)

        def __enter__(self):
            return self.name

        def __exit__(self, *args):
            self.cleanup()

        def cleanup(self):
            def writable_retry(function, path, error_info):
                error = error_info[1]
                if not isinstance(error, PermissionError):
                    raise error
                os.chmod(path, stat.S_IWRITE)
                function(path)

            if self.path.exists():
                shutil.rmtree(self.path, onerror=writable_retry)

    result = {"profiles": {language: dataclasses.asdict(load_profile(language))
                           for language in ("java", "python")},
              "observer_sha256": observer_digest()}
    with patch.object(tempfile, "TemporaryDirectory", FixedTemporaryDirectory):
        helper = ResultsFixture()
        helper.setUp()
        try:
            java = helper.pit(mutation_xml())
            python = helper.cosmic(dump_record("fixed-job", completed=True))
            result["normalization"] = {"java": java, "python": python}
            result["counts"] = {"java": summarize_mutants(java), "python": summarize_mutants(python)}
            runs = [helper.pit(mutation_xml(status=status), repetition=index)
                    for index, status in enumerate(("TIMED_OUT", "KILLED", "MEMORY_ERROR"), 1)]
            result["consensus"] = conclusive_consensus(runs)
        finally:
            helper.doCleanups()

        histories = {}
        for language, extension in (("java", "java"), ("python", "py")):
            with FixedTemporaryDirectory() as directory:
                git = GitFixture(Path(directory))
                git.write(f"old.{extension}", "value = 1\n")
                git.commit("2024-01-01T00:00:00Z")
                git.run("mv", f"old.{extension}", f"renamed.{extension}")
                anchor = git.commit("2026-10-01T00:00:00Z")
                scopes = build_temporal_scopes(git.repository, anchor, (".",), (), language)
                histories[language] = scopes_document("fixture", scopes)
        result["histories"] = histories

        ReportFixture.setUpClass()
        try:
            resources = {}
            with FixedTemporaryDirectory() as directory:
                destination = Path(directory)
                for system in ("maven", "gradle"):
                    for dry_run in (False, True):
                        name = f"{system}-{dry_run}"
                        path = materialize_pit_filter(destination / name, system,
                                                      ("a.Foo", "a.Foo$Inner"), dry_run=dry_run)
                        resources[name] = path.read_bytes().hex()
                session = map_python_sessions(("production/selected.py",), ("production/selected.py",))[0]
                resources["cosmic_config"] = materialize_cosmic_config(
                    ReportFixture.config, session, destination / "config").read_bytes().hex()
                resources["cosmic_adapter"] = materialize_cosmic_adapter(
                    destination / "adapter").read_bytes().hex()
            result["native_resources"] = resources
            reports = {}
            for mode in ("development", "official"):
                helper = ReportFixture()
                helper.setUp()
                try:
                    helper.five_conditions(mode)
                    generate_report(helper.config, helper.output, mode)
                    names = ("report.json", "report.md", "summary.json") if mode == "official" else (
                        "report.json", "report.md")
                    reports[mode] = {name: (helper.root / name).read_bytes().hex() for name in names}
                finally:
                    helper.doCleanups()
            result["reports"] = reports
        finally:
            ReportFixture.tearDownClass()
        flows = {}
        for language in ("java", "python"):
            helper = RunnerFixture()
            helper.setUp()
            try:
                if language == "java":
                    config, lock, scopes, mapping = helper.java()
                    executor = FixturePitExecutor(config)
                else:
                    config, lock, scopes, mapping = helper.config, helper.lock, helper.scopes, {}
                    executor = None

                def execute(config, digest, paths, eligible, directory, **kwargs):
                    return tuple(write_session(directory / f"session-{index:04d}", source)
                                 for index, source in enumerate(sorted(paths), 1))

                with patch.object(sys.modules[run_project.__module__], "require_run_prerequisites",
                                  return_value=(lock, scopes, mapping)), \
                        patch.object(sys.modules[_execute_condition.__module__], "execute_cosmic_sessions",
                                     side_effect=execute), \
                        patch("time.perf_counter_ns", return_value=0):
                    run_project(config, helper.output, "official", executor=executor)
                flows[language] = {path.relative_to(helper.project).as_posix(): path.read_bytes().hex()
                                   for path in sorted((helper.project / "runs").rglob("*"))
                                   if path.is_file() and path.name in {
                                       "input.json", "result.json", "mutants.jsonl", "timing.json", "request.json"}}
            finally:
                helper.doCleanups()
        result["synthetic_official_flows"] = flows
        result["blocked_corpus"] = corpus_document(root / "projects.json", [])
    return result


if __name__ == "__main__":
    fixture_root = Path(sys.argv[1]).resolve()
    fixture_root.mkdir(exist_ok=True)
    if any(fixture_root.iterdir()):
        raise ValueError("Differential fixture root must be empty")
    print(json.dumps(capture(fixture_root), ensure_ascii=False, sort_keys=True, allow_nan=False))
