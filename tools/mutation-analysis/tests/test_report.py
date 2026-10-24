from __future__ import annotations

import copy
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from mutation_analysis.baseline import normalized_config
from mutation_analysis.cli import build_parser, main
from mutation_analysis.report import ReportBlockedError, _condition, build_report, duration_summary, generate_report
from mutation_analysis.results import INSTABILITY_REASON, summarize_mutants, write_mutants
from test_oci_executor import DIGEST, FakeDocker
from test_python_mapping import python_fixture
from test_runner import write_session


def write_json(path: Path, data: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


class ReportTests(unittest.TestCase):
    """Synthetic normalized results and native placeholders; no qualification."""

    @classmethod
    def setUpClass(cls):
        cls.checkout = tempfile.TemporaryDirectory()
        cls.git, cls.config = python_fixture(Path(cls.checkout.name))

    @classmethod
    def tearDownClass(cls):
        cls.checkout.cleanup()

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.output = Path(temporary.name) / "output"
        self.root = self.output / self.config.project_id
        self.sources = ["production/selected.py", "production/support.py"]
        self.profile = {"tool": self.config.profile.tool, "version": self.config.profile.version,
                        "operators": list(self.config.profile.operators), "qualified": False}
        self.lock = {"config": normalized_config(self.config), "anchor_sha": self.config.anchor_sha,
                     "image_digest": DIGEST, "profile": self.profile, "state": "baseline-completed",
                     "baseline_argv": list(self.config.baseline_argv)}
        write_json(self.root / "project.lock.json", self.lock)
        self.scopes = {"project_id": self.config.project_id, "anchor_sha": self.config.anchor_sha,
                       "windows": {window: {"files": [{"source_path": source} for source in
                                                        (self.sources if window == "full" else self.sources[:1])]}
                                   for window in ("full", "3", "6", "9", "12")}}
        write_json(self.root / "scopes.json", self.scopes)

    def attempt(self, window="full", mode="development", repetition=1, duration=10.0,
                state="complete", mutations=None):
        prefix = f"runs/{window}/{mode}/rep-{repetition}"
        paths = self.sources if window == "full" else self.sources[:1]
        if state == "empty-scope":
            paths, mutations, duration = [], [], None
            self.scopes["windows"][window]["files"] = []
            write_json(self.root / "scopes.json", self.scopes)
        if mutations is None:
            mutations = [("one", "killed", paths[0]), ("two", "survived", paths[0]),
                         ("three", "killed", paths[-1]), ("four", "timeout", paths[0])]
        evidence = f"{prefix}/native/synthetic-dump.log"
        native = self.root / evidence
        native.parent.mkdir(parents=True, exist_ok=True)
        native.write_text("Synthetic boundary fixture, not native evidence.\n", encoding="utf-8")
        events = f"{prefix}/native/synthetic-events.jsonl"
        (self.root / events).write_text("Synthetic observer placeholder.\n", encoding="utf-8")
        records = [{"project_id": self.config.project_id, "anchor_sha": self.config.anchor_sha,
                    "window": window, "repetition": repetition, "source_path": source,
                    "line_number": 1, "operator_native": self.config.profile.operators[0],
                    "native_mutant_key": key, "canonical_status": status,
                    "native_status": {"worker_outcome": "normal", "test_outcome": "survived" if status == "survived" else "killed"},
                    "native_evidence_path": evidence, "timeout_evidence_path": events}
                   for key, status, source in mutations]
        condition_input = {"project_id": self.config.project_id, "anchor_sha": self.config.anchor_sha,
                           "mode": mode, "window": window, "repetition": repetition,
                           "source_paths": paths, "config": self.lock["config"], "image_digest": DIGEST,
                           "profile": {**self.profile, "qualified": mode == "official"},
                           "baseline_argv": list(self.config.baseline_argv),
                           "qualification_decision_path": "qualification/decision.json"}
        result = {"project_id": self.config.project_id, "anchor_sha": self.config.anchor_sha,
                  "mode": mode, "window": window, "repetition": repetition, "state": state,
                  "reason": None if state in {"complete", "empty-scope"} else "synthetic failure",
                  "duration_seconds": duration, "tool_version": self.config.profile.version,
                  "status_limitations": [], "official_comparable": mode == "official" and state == "complete",
                  "input_path": f"{prefix}/input.json", "mutants_path": f"{prefix}/mutants.jsonl",
                  **summarize_mutants(records, state=state)}
        if state == "incomplete":
            result["counts"] = None
        directory = self.root / prefix
        write_json(directory / "input.json", condition_input)
        write_json(directory / "result.json", result)
        write_mutants(directory, records)
        return directory

    def edit(self, directory, filename, **changes):
        path = directory / filename
        data = json.loads(path.read_text(encoding="utf-8"))
        write_json(path, {**data, **changes})

    def five_conditions(self, mode="development", *, empty=None):
        for window in ("full", "3", "6", "9", "12"):
            repetitions = (1, 2, 3) if mode == "official" and window != empty else (1,)
            for repetition in repetitions:
                mutations = None if window == "full" else [
                    ("one", "survived", self.sources[0]), ("two", "survived", self.sources[0]),
                    ("four", "timeout", self.sources[0]), ("new", "killed", self.sources[0]),
                ]
                durations = (30, 10, 20) if window == "full" else (5, 8, 9)
                self.attempt(window, mode, repetition, durations[repetition - 1],
                             "empty-scope" if window == empty else "complete", mutations)

    def test_known_identities_intersections_absence_new_mutants_and_status_changes(self):
        self.five_conditions()
        data = build_report(self.config, self.output, "development")
        self.assertEqual(data["language"], "python")
        self.assertEqual(data["label"], "não oficial")
        full, window = data["conditions"][:2]
        self.assertEqual(full["counts"]["generated"], 4)
        self.assertEqual(full["raw_score"], 2 / 3)
        self.assertEqual(window["raw_score"], 1 / 3)
        comparison = window["comparison"]
        killed = comparison["groups"]["killed"]
        self.assertEqual(killed["present_identities"], ["one"])
        self.assertEqual(killed["absent_identities"], ["three"])
        self.assertEqual(killed["non_mappable_identities"], [])
        self.assertEqual(killed["retained_fraction"], 0.5)
        self.assertEqual(comparison["groups"]["survived"]["retained_fraction"], 1)
        self.assertEqual(comparison["new_identities"], ["new"])
        self.assertEqual(len(comparison["status_changes"]), 1)
        self.assertEqual(comparison["status_changes"][0]["full_status"], "killed")
        self.assertEqual(comparison["status_changes"][0]["window_status"], "survived")
        self.assertEqual(comparison["time_saved_seconds"], 25)
        self.assertEqual(comparison["time_saved_fraction"], 25 / 30)

    def test_zero_denominator_no_survivors_and_empty_scope_stay_undefined(self):
        self.five_conditions(empty="3")
        directory = self.root / "runs/6/development/rep-1"
        # Change only this synthetic fixture, never production run evidence.
        (directory / "mutants.jsonl").unlink()
        self.attempt(window="6", mutations=[("four", "timeout", self.sources[0])])
        data = build_report(self.config, self.output, "development")
        empty, timeout = data["conditions"][1:3]
        self.assertEqual(empty["state"], "empty-scope")
        self.assertIsNone(empty["raw_score"])
        self.assertIsNone(empty["comparison"]["time_saved_seconds"])
        self.assertEqual(empty["comparison"]["groups"]["killed"]["absent_count"], 2)
        self.assertIsNone(timeout["raw_score"])
        self.assertIsNone(timeout["equivalent_mutants"])

    def test_official_uses_stable_medians_with_one_empty_marker(self):
        self.five_conditions("official", empty="3")
        data = build_report(self.config, self.output, "official")
        self.assertEqual(data["label"], "official")
        self.assertEqual(len(data["conditions"][1]["repetitions"]), 1)
        comparison = data["conditions"][2]["comparison"]
        self.assertEqual(comparison["time_saved_seconds"], 12)
        self.assertEqual(comparison["time_saved_fraction"], 0.6)

    def test_failed_window_is_non_mappable_never_absent_or_saved_time(self):
        self.five_conditions()
        directory = self.root / "runs/3/development/rep-1"
        self.edit(directory, "result.json", state="incomplete", reason="command timeout",
                  counts=None, raw_score=None, duration_seconds=None)
        data = build_report(self.config, self.output, "development")
        comparison = data["conditions"][1]["comparison"]
        self.assertFalse(comparison["comparable"])
        self.assertEqual(comparison["groups"]["killed"]["non_mappable_identities"], ["one", "three"])
        self.assertIsNone(comparison["groups"]["killed"]["absent_count"])
        self.assertIsNone(comparison["time_saved_seconds"])
        self.assertIsNone(comparison["status_changes"])
        full = self.root / "runs/full/development/rep-1"
        self.edit(full, "result.json", state="incomplete", reason="failed native run", counts=None, raw_score=None)
        self.assertIsNone(build_report(self.config, self.output, "development")["conditions"][1]
                          ["comparison"]["groups"]["killed"]["full_count"])

    def test_rebuilding_is_byte_identical_and_preserves_every_immutable_file(self):
        self.five_conditions()
        before = {path.relative_to(self.root): path.read_bytes() for path in self.root.rglob("*") if path.is_file()}
        generate_report(self.config, self.output, "development")
        first = [(self.root / name).read_bytes() for name in ("report.json", "report.md")]
        generate_report(self.config, self.output, "development")
        self.assertEqual(first, [(self.root / name).read_bytes() for name in ("report.json", "report.md")])
        self.assertTrue(all((self.root / name).read_bytes() == content for name, content in before.items()))
        markdown = first[1].decode("utf-8")
        self.assertIn("não oficial", markdown)
        self.assertIn("runs/full/development/rep-1/result.json", markdown)
        self.assertIn("absent=1", markdown)

    def test_final_json_summary_requires_complete_official_report(self):
        with self.assertRaises(ReportBlockedError):
            generate_report(self.config, self.output, "official")
        self.assertFalse((self.root / "summary.json").exists())
        self.five_conditions("development")
        generate_report(self.config, self.output, "development")
        self.assertFalse((self.root / "summary.json").exists())
        self.five_conditions("official")
        generate_report(self.config, self.output, "official")
        summary = json.loads((self.root / "summary.json").read_text())
        self.assertEqual(summary["execution_state"], "complete")
        self.assertEqual(summary["acceptance"]["state"], "not-evaluated")
        self.assertEqual(summary["mode"], "official")
        self.assertEqual(summary["execution"]["independent_condition_count"], 5)
        self.assertEqual(summary["execution"]["completed_repetition_count"], 15)
        self.assertEqual(summary["execution"]["conditions_duration_seconds"], 148)
        self.assertEqual([item["window"] for item in summary["windows"]], ["full", "3", "6", "9", "12"])
        full, recent = summary["windows"][:2]
        self.assertEqual(full["timing_seconds"]["median_seconds"], 20)
        self.assertEqual(full["timing_seconds"]["range_seconds"], 20)
        self.assertEqual(full["counts"]["generated"], 4)
        self.assertIsNone(full["comparison_with_full"])
        self.assertTrue(recent["stable"])
        comparison = recent["comparison_with_full"]
        self.assertEqual(comparison["time_saved_fraction"], 0.6)
        self.assertEqual(comparison["full_mutants_in_scope"]["killed"]["present_count"], 1)
        self.assertEqual(comparison["full_mutants_in_scope"]["survived"]["full_count"], 1)
        self.assertEqual(comparison["status_change_count"], 1)
        self.assertEqual(comparison["new_mutant_count"], 1)
        self.assertNotIn("present_identities", json.dumps(summary))
        self.assertNotIn("native_evidence_paths", json.dumps(summary))

    def test_final_summary_preserves_undefined_metrics_for_empty_scopes(self):
        self.five_conditions("official", empty="3")
        generate_report(self.config, self.output, "official")
        summary = json.loads((self.root / "summary.json").read_text())
        empty = summary["windows"][1]
        self.assertEqual(empty["state"], "empty-scope")
        self.assertEqual(empty["selected_file_count"], 0)
        self.assertIsNone(empty["raw_score"])
        self.assertIsNone(empty["stable"])
        self.assertIsNone(empty["timing_seconds"]["median_seconds"])
        self.assertIsNone(empty["comparison_with_full"]["time_saved_seconds"])
        self.assertEqual(summary["execution"]["completed_repetition_count"], 12)

    def test_final_summary_is_not_published_when_detailed_report_publication_fails(self):
        from mutation_analysis.artifacts import write_report_projection

        self.five_conditions("official")

        def publish(root, name, content):
            if name == "report.md":
                raise OSError("synthetic publication failure")
            return write_report_projection(root, name, content)

        with patch("mutation_analysis.reporting.report.write_report_projection", side_effect=publish):
            with self.assertRaises(OSError):
                generate_report(self.config, self.output, "official")
        self.assertFalse((self.root / "summary.json").exists())

    def test_blocked_partial_unstable_or_corrupted_runs_never_publish_final_summary(self):
        self.five_conditions("official")
        directory = self.root / "runs/3/official/rep-1"
        path = directory / "result.json"
        original = path.read_bytes()
        data = json.loads(original)
        for state in ("blocked", "incomplete", "unstable"):
            with self.subTest(state=state):
                write_json(path, {**data, "state": state, "reason": "synthetic failure",
                                  **({"counts": None, "raw_score": None} if state == "incomplete" else {})})
                with self.assertRaises(ReportBlockedError):
                    generate_report(self.config, self.output, "official")
                self.assertFalse((self.root / "summary.json").exists())
        path.write_bytes(original)
        mutations = directory / "mutants.jsonl"
        records = [json.loads(line) for line in mutations.read_text().splitlines()]
        # Tamper only with temporary synthetic evidence to exercise the stability gate.
        mutations.write_text("\n".join(json.dumps({**item, "native_status": {"changed": True}})
                                       for item in records) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ReportBlockedError, "unstable"):
            generate_report(self.config, self.output, "official")
        self.assertFalse((self.root / "summary.json").exists())
        mutations.write_text("broken", encoding="utf-8")
        with self.assertRaises(ReportBlockedError):
            generate_report(self.config, self.output, "official")
        self.assertFalse((self.root / "summary.json").exists())
        path.unlink()
        with self.assertRaises(ReportBlockedError):
            generate_report(self.config, self.output, "official")
        self.assertFalse((self.root / "summary.json").exists())

    def test_final_summary_rebuild_is_deterministic_and_keeps_evidence_and_modes_separate(self):
        self.five_conditions("official")
        self.five_conditions("development")
        before = {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()}
        generate_report(self.config, self.output, "official")
        path = self.root / "summary.json"
        original = path.read_bytes()
        generate_report(self.config, self.output, "official")
        self.assertEqual(path.read_bytes(), original)
        generate_report(self.config, self.output, "development")
        self.assertEqual(path.read_bytes(), original)
        (self.root / "runs/full/official/rep-1/result.json").write_text("broken", encoding="utf-8")
        with self.assertRaises(ReportBlockedError):
            generate_report(self.config, self.output, "official")
        self.assertEqual(path.read_bytes(), original)
        before.pop(self.root / "runs/full/official/rep-1/result.json")
        self.assertTrue(all(path.read_bytes() == content for path, content in before.items()))

    def test_mode_isolation_replacing_projection_never_changes_other_runs(self):
        self.five_conditions("development")
        self.five_conditions("official")
        generate_report(self.config, self.output, "development")
        development = (self.root / "report.json").read_bytes()
        generate_report(self.config, self.output, "official")
        self.assertEqual(json.loads((self.root / "report.json").read_text())["mode"], "official")
        # Corrupt only synthetic official input. Development must remain readable.
        (self.root / "runs/full/official/rep-1/result.json").write_text("broken", encoding="utf-8")
        generate_report(self.config, self.output, "development")
        self.assertEqual((self.root / "report.json").read_bytes(), development)
        with self.assertRaises(ReportBlockedError):
            generate_report(self.config, self.output, "official")
        self.assertEqual((self.root / "report.json").read_bytes(), development)

    def test_cli_reports_fixture_and_missing_evidence_blocks_without_projection(self):
        config_path = self.root.parent / "PROJECT.json"
        write_json(config_path, {key: value for key, value in normalized_config(self.config).items() if value is not None})
        argv = ["report", "--config", str(config_path), "--output", str(self.output), "--mode", "development"]
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main(argv), 1)
        self.assertFalse((self.root / "report.json").exists())
        self.five_conditions()
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(argv), 0)
        self.assertTrue((self.root / "report.md").is_file())

    def test_java_report_stays_a_single_project_with_pit_profile(self):
        self.config = replace(self.config, language="java", build_system="maven",
                              build_argv=("mvn", "test-compile"), class_output_paths=("target/classes",),
                              pit_argv=("mvn", "--settings", "{filter}", "mutationCoverage"),
                              mutant_timeout_seconds=None)
        self.sources = ["production/Selected.java", "production/Support.java"]
        self.profile = {"tool": self.config.profile.tool, "version": self.config.profile.version,
                        "operators": list(self.config.profile.operators), "qualified": False}
        self.lock.update(config=normalized_config(self.config), profile=self.profile)
        write_json(self.root / "project.lock.json", self.lock)
        for window in self.scopes["windows"]:
            self.scopes["windows"][window]["files"] = [
                {"source_path": source} for source in (self.sources if window == "full" else self.sources[:1])]
        write_json(self.root / "scopes.json", self.scopes)
        self.five_conditions()
        data = build_report(self.config, self.output, "development")
        self.assertEqual(data["language"], "java")
        self.assertEqual(data["tool_version"], "1.24.0")
        self.assertEqual(data["conditions"][0]["counts"]["generated"], 4)
        self.five_conditions("official")
        generate_report(self.config, self.output, "official")
        summary = json.loads((self.root / "summary.json").read_text())
        self.assertEqual(summary["language"], "java")
        self.assertEqual(summary["tool"], {"name": "pit", "version": "1.24.0"})

    def test_three_raw_durations_median_minimum_maximum_range_and_origin(self):
        for repetition, duration in enumerate((30, 10, 20), 1):
            self.attempt(mode="official", repetition=repetition, duration=duration)
        condition, records = _condition(self.config, self.root, self.lock, "official", "full")
        self.assertTrue(condition["stable"])
        self.assertEqual(condition["timing"], {"raw_seconds": [30, 10, 20], "median_seconds": 20,
                                             "minimum_seconds": 10, "maximum_seconds": 30, "range_seconds": 20})
        self.assertEqual(condition["repetitions"][1]["result_path"], "runs/full/official/rep-2/result.json")
        self.assertEqual(len(records), 4)

    def test_official_projection_checks_preserved_responsible_approval_snapshot(self):
        from test_research_approval import write_approval

        self.config = replace(self.config, screening_reference=self.output.parent / "screening.csv",
                              research_approval=self.output.parent / "approval.json")
        self.config.screening_reference.write_text("synthetic individual row\n", encoding="utf-8")
        self.lock["config"] = normalized_config(self.config)
        write_json(self.root / "project.lock.json", self.lock)
        write_json(self.root / "qualification/decision.json", {"synthetic": True})
        approval = write_approval(self.config, self.root, self.lock)
        self.five_conditions("official")
        for path in self.root.glob("runs/*/official/rep-*/input.json"):
            write_json(path, {**json.loads(path.read_text()), "research_approval": approval})
        generate_report(self.config, self.output, "official")
        previous = (self.root / "report.json").read_bytes()
        write_json(self.config.research_approval, {**approval, "responsible": "Different synthetic reviewer"})
        with self.assertRaisesRegex(ReportBlockedError, "responsible research approval"):
            generate_report(self.config, self.output, "official")
        self.assertEqual((self.root / "report.json").read_bytes(), previous)

    def test_one_duration_has_no_three_repetition_statistics(self):
        self.assertEqual(duration_summary([9])["median_seconds"], None)
        self.assertEqual(duration_summary([])["raw_seconds"], [])
        for value in (True, -1, float("nan"), float("inf"), None):
            with self.subTest(value=value), self.assertRaises(ReportBlockedError):
                duration_summary([value])

    def test_tampered_counts_score_context_version_environment_and_paths_block(self):
        directory = self.attempt()
        original = json.loads((directory / "result.json").read_text())
        for changes in ({"counts": {**original["counts"], "generated": 99}}, {"raw_score": 1.0},
                        {"equivalent_mutants": 0}, {"repetition": True}, {"anchor_sha": "b" * 40},
                        {"window": "3"}, {"mode": "official"}, {"tool_version": "other"},
                        {"input_path": "../input.json"}, {"duration_seconds": -1}):
            write_json(directory / "result.json", {**original, **changes})
            with self.subTest(changes=changes), self.assertRaises(ReportBlockedError):
                _condition(self.config, self.root, self.lock, "development", "full")
        write_json(directory / "result.json", original)
        partial = {key: value for key, value in original.items() if key != "raw_score"}
        write_json(directory / "result.json", partial)
        with self.assertRaisesRegex(ReportBlockedError, "partial result"):
            _condition(self.config, self.root, self.lock, "development", "full")
        write_json(directory / "result.json", original)
        self.edit(directory, "input.json", image_digest="sha256:" + "f" * 64)
        with self.assertRaises(ReportBlockedError):
            _condition(self.config, self.root, self.lock, "development", "full")

    def test_missing_native_evidence_duplicate_partial_unknown_mutants_block(self):
        directory = self.attempt()
        path = directory / "mutants.jsonl"
        original = path.read_text()
        first = json.loads(original.splitlines()[0])
        partial = copy.deepcopy(first)
        del partial["native_mutant_key"]
        for content in (original + original.splitlines()[0] + "\n", json.dumps(partial),
                        json.dumps({**first, "canonical_status": "unknown"}), "null", "{bad}"):
            path.write_text(content, encoding="utf-8")
            with self.subTest(content=content[:40]), self.assertRaises(ValueError):
                _condition(self.config, self.root, self.lock, "development", "full")
        path.write_text(original, encoding="utf-8")
        (directory / "native/synthetic-dump.log").unlink()
        with self.assertRaises(ReportBlockedError):
            _condition(self.config, self.root, self.lock, "development", "full")

    def test_official_refuses_bad_states_missing_repetition_or_changed_status(self):
        for state, window in zip(("blocked", "incomplete", "unstable"), ("3", "6", "9")):
            self.attempt(window=window, mode="official", state=state)
            with self.subTest(state=state), self.assertRaises(ReportBlockedError):
                _condition(self.config, self.root, self.lock, "official", window)
        self.attempt(mode="official")
        with self.assertRaisesRegex(ReportBlockedError, "three repetitions"):
            _condition(self.config, self.root, self.lock, "official", "full")
        self.attempt(mode="official", repetition=2, mutations=[("one", "survived", "production/selected.py")])
        self.attempt(mode="official", repetition=3)
        with self.assertRaisesRegex(ReportBlockedError, "identical mutant identities"):
            _condition(self.config, self.root, self.lock, "official", "full")

    def test_official_reconciles_preserved_instability_without_rewriting_attempts(self):
        self.five_conditions("official")
        for repetition in (1, 2, 3):
            directory = self.root / f"runs/full/official/rep-{repetition}"
            path = directory / "mutants.jsonl"
            records = [json.loads(line) for line in path.read_text().splitlines()]
            if repetition == 1:
                next(item for item in records if item["native_mutant_key"] == "one").update(canonical_status="timeout")
                path.write_text("\n".join(json.dumps(item) for item in records) + "\n", encoding="utf-8")
            self.edit(directory, "result.json", state="unstable", reason=INSTABILITY_REASON,
                      official_comparable=False, **summarize_mutants(records, state="unstable"))
        snapshots = {p: p.read_bytes() for p in (self.root / "runs").rglob("*") if p.is_file()}
        report = build_report(self.config, self.output, "official")
        condition = report["conditions"][0]
        self.assertEqual(condition["state"], "complete")
        self.assertFalse(condition["stable"])
        self.assertEqual(condition["counts"]["killed"], 2)
        self.assertEqual(condition["consensus"]["recovered_count"], 1)
        self.assertEqual(next(item for item in condition["consensus"]["mutants"]
                              if item["native_mutant_key"] == "one")["support_count"], 2)
        self.assertEqual(condition["timing"]["raw_seconds"], [30.0, 10.0, 20.0])
        self.assertTrue(all(path.read_bytes() == content for path, content in snapshots.items()))

    def test_readme_operation_examples_match_all_cli_commands_and_modes(self):
        readme = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")
        guide = readme.split("## Reproduce one project", 1)[1].split("## Historical M01", 1)[0]
        commands = [line.split()[1:] for line in guide.splitlines() if line.startswith("mutation-analysis ")]
        parsed = [build_parser().parse_args(command) for command in commands]
        self.assertEqual({item.command for item in parsed},
                         {"validate", "scopes", "baseline", "qualify", "run", "report", "corpus"})
        self.assertEqual({item.mode for item in parsed if item.command == "report"},
                         {"development", "official"})
        self.assertEqual(len(commands), 9)

    def test_readme_command_sequence_runs_with_synthetic_docker_and_qualification_boundaries(self):
        config_path = self.root.parent / "PROJECT.json"
        write_json(config_path, {key: value for key, value in normalized_config(self.config).items() if value is not None})
        project_list = config_path.parent / "PROJECT-LIST.json"
        project_list.write_text(json.dumps([str(config_path)]), encoding="utf-8")
        output = self.output.parent / "sequence"
        project = output / self.config.project_id

        def qualification(config, destination):
            # Synthetic prerequisite writer, never native or research qualification.
            scopes = json.loads((project / "scopes.json").read_text())
            checks = []
            for index, source in enumerate(scopes["production_files"], 1):
                relative = f"qualification/native/sessions/session-{index:04d}"
                native = project / relative
                check = write_session(native, source["source_path"])
                for stage in ("operators", "init", "initial-dump", "exec", "final-dump"):
                    write_json(native / stage / "receipt.json", {
                        "state": "completed", "native_exit_code": 0, "timed_out": False, "errors": [],
                        "anchor_sha": config.anchor_sha, "image_digest": DIGEST, "duration_seconds": 1.0,
                    })
                checks.append({**check, "native_evidence_directory": relative})
            profile = self.profile
            write_json(project / "qualification/profile.json", profile)
            write_json(project / "qualification/decision.json", {
                "state": "complete", "reason": None, "anchor_sha": config.anchor_sha,
                "image_digest": DIGEST, "tool_version": config.profile.version, "profile": profile,
                "native_checks": checks, "timeout_observer_contract": checks[0]["timeout_observer_contract"],
                "timeout_observer_sha256": checks[0]["timeout_observer_sha256"],
            })
            return project / "qualification/decision.json"

        def execute(config, digest, paths, eligible, directory, **kwargs):
            return tuple(write_session(directory / f"session-{index:04d}", source)
                         for index, source in enumerate(sorted(paths), 1))

        readme = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")
        guide = readme.split("## Reproduce one project", 1)[1].split("## Historical M01", 1)[0]
        commands = [line.split()[1:] for line in guide.splitlines() if line.startswith("mutation-analysis ")]
        replacements = {"PROJECT.json": str(config_path), "PROJECT-LIST.json": str(project_list), "OUTPUT": str(output)}
        with patch("mutation_analysis.oci_executor.DockerOciExecutor._run", side_effect=FakeDocker().run), \
                patch("mutation_analysis.cli.qualify_cosmic_ray", side_effect=qualification), \
                patch("mutation_analysis.execution.conditions.execute_cosmic_sessions", side_effect=execute):
            for command in commands:
                arguments = [replacements.get(item, item) for item in command]
                expected = 1 if command[0] == "corpus" or "official" in command else 0
                with self.subTest(command=command), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                    self.assertEqual(main(arguments), expected)
        self.assertFalse(json.loads((project / "qualification/profile.json").read_text())["qualified"])
        self.assertFalse(json.loads((output / "corpus/mutation-corpus.json").read_text())["official_batch_ready"])
        self.assertEqual(json.loads((project / "report.json").read_text())["mode"], "development")

    def test_general_mutation_spec_has_no_active_legacy_tool_gate_or_em_review(self):
        specification = Path(__file__).parents[3] / "docs/research/full-specification.md"
        text = specification.read_text(encoding="utf-8")
        mutation = text.split("### 2.4.2. Tools", 1)[1].split("# 3. Project Stage Specification", 1)[0]
        self.assertIn("PIT 1.24.0", mutation)
        self.assertIn("Cosmic Ray 8.7.0", mutation)
        self.assertIn("MutPy belongs to", mutation)
        self.assertIn("is not an active tool or fallback", mutation)
        for obsolete in ("and MutPy for the Python", "stratified manual-review",
                         "review evidence must be used", "freeze\nwhether and how"):
            self.assertNotIn(obsolete, mutation)
        self.assertIn("integrated `go`/`no-go` gate does not govern the independent mutation", text)
