"""Local contract checks, never native qualification or scientific evidence."""

from __future__ import annotations

from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT

import copy
import io
import json
import os
import re
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest.mock import patch

from mutation_analysis.cli import build_parser, main
from mutation_analysis.config import ConfigValidationError, load_config
from mutation_analysis.profiles import ProfileValidationError, load_profile


PACKAGE_ROOT = COMPONENT
REPOSITORY_ROOT = PACKAGE_ROOT.parents[1]


class ProfileTests(unittest.TestCase):
    def test_entire_ordered_profiles_match_proposal(self) -> None:
        proposal = (REPOSITORY_ROOT / "docs/tracks/mutation/protocol-proposal-pt-br.md").read_text(
            encoding="utf-8"
        )
        java_row = next(line for line in proposal.splitlines() if line.startswith("| Java, PIT"))
        python_row = next(
            line for line in proposal.splitlines()
            if line.startswith("| Python, Cosmic Ray")
        )
        self.assertEqual(
            load_profile("java").operators,
            tuple(re.findall(r"`([A-Z_]+)`", java_row.split("|")[2])),
        )
        self.assertEqual(
            load_profile("python").operators,
            tuple(re.findall(r"`(core/[^`]+)`", python_row.split("|")[2])),
        )
        self.assertEqual(len(load_profile("java").operators), 3)
        self.assertEqual(len(load_profile("python").operators), 10)

    def test_resources_load_from_another_working_directory(self) -> None:
        original = Path.cwd()
        with tempfile.TemporaryDirectory() as directory:
            try:
                os.chdir(directory)
                self.assertEqual(load_profile("java").version, "1.24.0")
                self.assertEqual(load_profile("python").version, "8.7.0")
            finally:
                os.chdir(original)

    def test_unknown_profile_fails(self) -> None:
        with self.assertRaisesRegex(ProfileValidationError, "language"):
            load_profile("ruby")

    def test_changed_packaged_profiles_fail(self) -> None:
        for language in ("java", "python"):
            selected = load_profile(language)
            filename = f"{selected.tool}-{selected.version}-v1.json"
            original = json.loads(
                (PACKAGE_ROOT / "mutation_analysis/profiles" / filename).read_text(
                    encoding="utf-8"
                )
            )
            changes = {
                "version": {**original, "version": "0.0.0"},
                "tool": {**original, "tool": "unknown"},
                "duplicate": {
                    **original,
                    "operators": original["operators"] + [original["operators"][0]],
                },
                "extra": {**original, "operators": original["operators"] + ["EXTRA"]},
                "missing": {**original, "operators": original["operators"][:-1]},
                "order": {**original, "operators": list(reversed(original["operators"]))},
                "unknown-field": {**original, "qualified": True},
                "invalid-id": {**original, "operators": [None]},
                "not-object": [],
            }
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                (root / "profiles").mkdir()
                for name, data in changes.items():
                    with self.subTest(language=language, change=name):
                        (root / "profiles" / filename).write_text(
                            json.dumps(data), encoding="utf-8"
                        )
                        with patch("mutation_analysis.configuration.profiles.files", return_value=root):
                            with self.assertRaises(ProfileValidationError):
                                load_profile(language)

    def test_math_is_preserved_as_a_whole_native_id(self) -> None:
        operators = load_profile("java").operators
        self.assertEqual(operators, ("CONDITIONALS_BOUNDARY", "NEGATE_CONDITIONALS", "MATH"))
        with self.assertRaises(FrozenInstanceError):
            load_profile("java").version = "other"


class ConfigTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.sha = subprocess.run(
            ["git", "-C", str(REPOSITORY_ROOT), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True, encoding="utf-8", timeout=30,
        ).stdout.strip()
        cls.blob_sha = subprocess.run(
            ["git", "-C", str(REPOSITORY_ROOT), "rev-parse", "HEAD:AGENTS.md"],
            check=True, capture_output=True, text=True, encoding="utf-8", timeout=30,
        ).stdout.strip()

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "Dockerfile").write_text("FROM scratch\n", encoding="utf-8")
        self.config_path = self.root / "project.json"
        self.examples = json.loads(
            (PACKAGE_ROOT / "examples/project-config.example.json").read_text(encoding="utf-8")
        )
        self.data = self.fill_example(self.examples[0])

    def fill_example(self, example: dict[str, object]) -> dict[str, object]:
        return {
            **copy.deepcopy(example), "repository_path": str(REPOSITORY_ROOT),
            "anchor_sha": self.sha, "dockerfile": "Dockerfile", "build_context": ".",
        }

    def write(self, data: object) -> Path:
        self.config_path.write_text(json.dumps(data), encoding="utf-8")
        return self.config_path

    def assert_invalid(
        self, field: str, value: object, *, data: dict[str, object] | None = None,
    ) -> None:
        invalid = {**(self.data if data is None else data), field: value}
        with self.assertRaisesRegex(ConfigValidationError, re.escape(field)):
            load_config(self.write(invalid))

    def test_all_filled_examples_validate_without_docker_or_project_commands(self) -> None:
        native_run = subprocess.run

        def only_git(
            argv: list[str], **kwargs: object,
        ) -> subprocess.CompletedProcess[str]:
            self.assertEqual(argv[0], "git")
            self.assertEqual(argv[3:5], ["cat-file", "-t"])
            return native_run(argv, **kwargs)

        for example in self.examples:
            with self.subTest(project=example["project_id"]):
                self.write(self.fill_example(example))
                with patch("subprocess.run", side_effect=only_git):
                    output = io.StringIO()
                    with redirect_stdout(output):
                        self.assertEqual(main(["validate", "--config", str(self.config_path)]), 0)
                    self.assertIn("not qualified", output.getvalue())

    def test_illustrative_examples_are_rejected_until_filled(self) -> None:
        for example in self.examples:
            with self.subTest(project=example["project_id"]):
                with self.assertRaisesRegex(ConfigValidationError, "repository_path"):
                    load_config(self.write(example))
        with self.assertRaisesRegex(ConfigValidationError, "one project JSON object"):
            load_config(PACKAGE_ROOT / "examples/project-config.example.json")

    def test_configuration_is_frozen_and_typed(self) -> None:
        config = load_config(self.write(self.data))
        self.assertIsInstance(config.repository_path, Path)
        self.assertIsInstance(config.baseline_argv, tuple)
        self.assertEqual(config.dockerfile, self.root / "Dockerfile")
        self.assertEqual(config.build_context, self.root)
        self.assertEqual(config.profile, load_profile("python"))
        with self.assertRaises(FrozenInstanceError):
            config.project_id = "changed"

    def test_all_required_fields_are_enforced(self) -> None:
        for example in self.examples:
            data = self.fill_example(example)
            for field in data:
                if field in {"screening_reference", "research_approval", "workers"}:
                    continue
                invalid = dict(data)
                del invalid[field]
                with self.subTest(project=data["project_id"], field=field):
                    with self.assertRaisesRegex(ConfigValidationError, field):
                        load_config(self.write(invalid))

    def test_extra_fields_and_profile_overrides_fail(self) -> None:
        for field in (
            "extra", "profile", "tool_version", "operators", "mutators", "version", "tool",
        ):
            with self.subTest(field=field):
                self.assert_invalid(field, "override")

    def test_research_references_are_optional_and_resolve_before_evidence_exists(self) -> None:
        for example in self.examples:
            data = self.fill_example(example)
            for field in ("screening_reference", "research_approval"):
                self.assertIsNone(getattr(load_config(self.write(data)), field))
                data.pop(field)
                self.assertIsNone(getattr(load_config(self.write(data)), field))
                data[field] = "evidence/research.json"
                self.assertEqual(getattr(load_config(self.write(data)), field), self.root / data[field])
                for value in ("", [], 1, ".", "\x00"):
                    self.assert_invalid(field, value, data=data)

    def test_wrong_language_fields_are_not_accepted(self) -> None:
        self.assert_invalid("build_system", "maven")
        self.assert_invalid("mutant_timeout_seconds", 30, data=self.fill_example(self.examples[1]))

    def test_language_and_project_id(self) -> None:
        for value in ("ruby", "", None, [], "Java"):
            self.assert_invalid("language", value)
        for value in ("../outside", "/absolute", "with_underscore", "", "Upper", "con"):
            self.assert_invalid("project_id", value)

    def test_sha_requires_an_existing_complete_commit(self) -> None:
        for value in ("HEAD", self.sha[:12], "z" * 40, "0" * 40, self.blob_sha, None):
            self.assert_invalid("anchor_sha", value)
        uppercase = {**self.data, "anchor_sha": self.sha.upper()}
        self.assertEqual(load_config(self.write(uppercase)).anchor_sha, self.sha)

    def test_local_paths_must_exist_with_correct_kind(self) -> None:
        for field in ("repository_path", "dockerfile", "build_context"):
            for value in ("missing", "", None):
                self.assert_invalid(field, value)
        self.assert_invalid("repository_path", "Dockerfile")
        self.assert_invalid("build_context", "Dockerfile")
        self.assert_invalid("dockerfile", ".")
        self.assert_invalid("repository_path", str(self.root))

    def test_posix_paths_reject_unsafe_values_and_globs(self) -> None:
        for field in ("production_roots", "excluded_paths"):
            for value in ("src", ["../outside"], ["/absolute"], ["C:/outside"], ["src\\module"],
                          ["src//module"], ["src/./module"], ["src/*.py"], [None], ["src\x00"]):
                self.assert_invalid(field, value)
        self.assert_invalid("production_roots", [])
        self.assert_invalid("excluded_paths", ["."])
        data = {**self.data, "production_roots": ["."], "excluded_paths": []}
        config = load_config(self.write(data))
        self.assertEqual(config.production_roots, (".",))
        self.assertEqual(config.excluded_paths, ())

    def test_argument_vectors_are_required_and_preserved(self) -> None:
        for example in self.examples:
            data = self.fill_example(example)
            fields = ["baseline_argv"]
            if data["language"] == "java":
                fields.extend(["build_argv", "pit_argv"])
            for field in fields:
                for value in ("python -m pytest", [], [""], [1], ["tool\x00"]):
                    self.assert_invalid(field, value, data=data)
        data = {**self.data, "baseline_argv": ["tool", "argument with spaces", "$(literal)"]}
        self.assertEqual(load_config(self.write(data)).baseline_argv, tuple(data["baseline_argv"]))

    def test_java_build_class_paths_and_filter_marker(self) -> None:
        for example in self.examples[1:]:
            data = self.fill_example(example)
            self.assert_invalid("build_system", "ant", data=data)
            for value in ([], ["../classes"], ["classes/*"], "target/classes"):
                self.assert_invalid("class_output_paths", value, data=data)
            for value in (
                ["tool"], ["tool", "{filter}", "{filter}"],
                ["tool", "--wrong", "{filter}"], ["{filter}"],
                ["tool", "--settings={filter}"],
                ["tool", "--settings", "{filter}", "x{filter}"],
            ):
                self.assert_invalid("pit_argv", value, data=data)

    def test_timeouts_are_positive_integers(self) -> None:
        for field in (
            "baseline_timeout_seconds", "mutation_timeout_seconds",
            "mutant_timeout_seconds",
        ):
            for value in (0, -1, True, 1.5, "30", None):
                self.assert_invalid(field, value)

    def test_workers_are_optional_positive_integers_and_do_not_change_baseline(self) -> None:
        data = dict(self.data)
        data.pop("workers")
        config = load_config(self.write(data))
        self.assertEqual(config.workers, 1)
        configured = load_config(self.write({**data, "workers": 2}))
        self.assertEqual(configured.workers, 2)
        self.assertEqual(configured.baseline_argv, config.baseline_argv)
        self.assertEqual(configured.mutation_argv, (*config.baseline_argv, "-x"))
        for value in (0, -1, True, 1.5, "2", None):
            self.assert_invalid("workers", value)

    def test_removed_container_sysctls_is_an_unknown_field_before_native_calls(self) -> None:
        for example in self.examples:
            for value in ({}, {"net.ipv4.ip_unprivileged_port_start": "1024"}, [], None):
                with self.subTest(project=example["project_id"], value=value):
                    with patch("mutation_analysis.configuration.config.subprocess.run") as run:
                        self.assert_invalid(
                            "container_sysctls", value, data=self.fill_example(example),
                        )
                    run.assert_not_called()

    def test_bad_json_duplicate_keys_and_non_objects_fail(self) -> None:
        for content, field in (
            ("{", "config"), ('{"language":"java","language":"python"}', "language"),
            ("[]", "config"), ("null", "config"),
        ):
            self.config_path.write_text(content, encoding="utf-8")
            with self.assertRaisesRegex(ConfigValidationError, field):
                load_config(self.config_path)
        self.config_path.write_bytes(b"\xff")
        with self.assertRaisesRegex(ConfigValidationError, "config"):
            load_config(self.config_path)
        with self.assertRaisesRegex(ConfigValidationError, "config"):
            load_config(self.root / "missing.json")

    def test_git_unavailable_and_timeout_report_the_field(self) -> None:
        for error in (FileNotFoundError("git unavailable"), subprocess.TimeoutExpired("git", 30)):
            with patch("subprocess.run", side_effect=error):
                with self.assertRaisesRegex(ConfigValidationError, "anchor_sha"):
                    load_config(self.write(self.data))

    def test_cli_errors_name_the_field(self) -> None:
        self.write({**self.data, "production_roots": []})
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            self.assertEqual(main(["validate", "--config", str(self.config_path)]), 1)
        self.assertIn("production_roots", stderr.getvalue())

    def test_later_commands_block_without_creating_output(self) -> None:
        self.write(self.data)
        output_path = self.root / "output"
        for command in ("qualify", "run", "report"):
            argv = [command, "--config",
                    str(self.config_path), "--output", str(output_path)]
            if command in {"run", "report"}:
                argv += ["--mode", "development"]
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                self.assertEqual(main(argv), 1)
            self.assertIn("blocked", stderr.getvalue())
            self.assertFalse(output_path.exists())

    def test_help_lists_execution_and_local_package_commands_and_exits_zero(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            with self.assertRaises(SystemExit) as raised:
                build_parser().parse_args(["--help"])
        self.assertEqual(raised.exception.code, 0)
        for command in ("validate", "scopes", "baseline", "qualify", "run", "report", "corpus",
                        "package", "verify-package", "restore", "import-package"):
            self.assertIn(command, output.getvalue())


if __name__ == "__main__":
    unittest.main()
