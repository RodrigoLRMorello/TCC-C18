from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from typing import Any

TESTS_ROOT = Path(__file__).resolve().parent
PACKAGE_ROOT = TESTS_ROOT.parent
sys.path.insert(0, str(PACKAGE_ROOT))
sys.path.insert(0, str(TESTS_ROOT))

from document_cases import (
    Change,
    InvalidCase,
    assert_invalid_cases,
    assert_valid_cases,
    remove_field,
    set_field,
)
from temporal_analysis.json_documents import load_document

JAVA_PROFILE_FIXTURE = TESTS_ROOT / "fixtures" / "profiles" / "java-project-profile.json"
PROFILE_SCHEMA = "project-profile"

# Positions of the tools in the fixture.
COVERAGE, MUTATION, SFL = 0, 1, 2

RELATIVE_PATH_RULE = "must be a relative path"
SLUG_RULE = "must be a slug"
VERSION_RULE = "must be an exact version"
USER_RULE = "must be a container user other than root"
BLANK_TEXT_RULE = "at least one character other than whitespace"
TOOL_TOKENS_RULE = "only '{...}' tokens are {repo}, {output} and {filter}"
BENCHMARK_TOKENS_RULE = "only '{...}' tokens are {repo}, {output}, {filter} and {bug_id}"
MUTATION_ONLY_RULE = "only allowed when track is 'mutation'"


def environment(*path: str | int) -> tuple[str | int, ...]:
    return ("environment", *path)


def benchmark_command(*path: str | int) -> tuple[str | int, ...]:
    return ("benchmark_commands", *path)


def tool(position: int, *path: str | int) -> tuple[str | int, ...]:
    return ("tools", position, *path)


def run_command(*path: str | int) -> tuple[str | int, ...]:
    return tool(COVERAGE, "run_command", *path)


def a_command() -> dict[str, Any]:
    return {
        "argv": ["fixture-command", "extra"],
        "cwd": "repo-root",
        "env": {},
        "timeout_seconds": 60,
        "expected_exit_codes": [0],
        "expected_artifacts": [],
    }


class ProfileTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.profile = json.loads(JAVA_PROFILE_FIXTURE.read_text(encoding="utf-8"))

    def assert_valid(self, cases: list[tuple[str, Change]]) -> None:
        assert_valid_cases(self, self.profile, PROFILE_SCHEMA, cases)

    def assert_invalid(self, cases: list[InvalidCase]) -> None:
        assert_invalid_cases(self, self.profile, PROFILE_SCHEMA, cases)


class TestProfileFixture(ProfileTestCase):
    def test_fixture_is_a_valid_project_profile(self) -> None:
        document = load_document(JAVA_PROFILE_FIXTURE, PROFILE_SCHEMA)

        tracks = [item["track"] for item in document["tools"]]
        self.assertEqual(tracks, ["coverage", "mutation", "sfl"])

    def test_fixture_is_identified_as_fictitious(self) -> None:
        versions = [item["tool_version"] for item in self.profile["tools"]]
        versions += list(self.profile["environment"]["runtime_versions"].values())

        self.assertTrue(self.profile["profile_id"].startswith("fixture-"))
        self.assertTrue(self.profile["repository_url"].startswith("https://example.invalid/"))
        self.assertTrue(all(version.endswith("-fixture") for version in versions))
        self.assertTrue(all(item["evidence_paths"] == [] for item in self.profile["tools"]))


class TestProjectProfile(ProfileTestCase):
    def test_valid_variations_are_accepted(self) -> None:
        self.assert_valid([
            ("python family", lambda d: d.update(language="python", benchmark="bugsinpy")),
            ("user name", set_field(environment("user"), "pilot")),
            ("user name starting with root", set_field(environment("user"), "rootless")),
            ("runtime version with build",
             set_field(environment("runtime_versions", "java"), "17.0.12+7")),
            ("release candidate",
             set_field(environment("runtime_versions", "maven"), "4.0.0-rc-2")),
            ("no excluded paths", set_field(("excluded_paths",), [])),
        ])

    def test_invalid_profiles_report_field_and_reason(self) -> None:
        self.assert_invalid([
            ("missing environment", remove_field(("environment",)),
             "$.environment", "required field is missing"),
            ("unknown root field", set_field(("notes",), "draft"),
             "$.notes", "unknown field"),
            ("profile id with capitals", set_field(("profile_id",), "Fixture_Java"),
             "$.profile_id", SLUG_RULE),
            ("profile id with line break", set_field(("profile_id",), "fixture-java\n"),
             "$.profile_id", SLUG_RULE),
            ("other language", set_field(("language",), "kotlin"),
             "$.language", "is not one of"),
            ("other benchmark", set_field(("benchmark",), "bugs-dot-jar"),
             "$.benchmark", "is not one of"),
            ("family id with space", set_field(("repository_family_id",), "Fixture Java"),
             "$.repository_family_id", "must be an identifier"),
            ("ssh repository URL",
             set_field(("repository_url",), "git@example.invalid:fixture-java.git"),
             "$.repository_url", "must be an https URL"),
            ("http repository URL",
             set_field(("repository_url",), "http://example.invalid/fixture-java.git"),
             "$.repository_url", "must be an https URL"),
            ("no production root", set_field(("production_roots",), []),
             "$.production_roots", "should be non-empty"),
            ("repeated test root", set_field(("test_roots",), ["src/test/java", "src/test/java"]),
             "$.test_roots", "non-unique elements"),
            ("absolute excluded path", set_field(("excluded_paths",), ["/src/generated"]),
             "$.excluded_paths[0]", RELATIVE_PATH_RULE),
        ])

    def test_invalid_environments_report_field_and_reason(self) -> None:
        self.assert_invalid([
            ("environment id not a slug", set_field(environment("environment_id"), "Fixture Env"),
             "$.environment.environment_id", SLUG_RULE),
            ("other runtime", set_field(environment("runtime"), "podman"),
             "$.environment.runtime", "'docker' was expected"),
            ("other locale", set_field(environment("locale"), "en_US.UTF-8"),
             "$.environment.locale", "'C.UTF-8' was expected"),
            ("other timezone", set_field(environment("timezone"), "America/Sao_Paulo"),
             "$.environment.timezone", "'UTC' was expected"),
            ("network enabled", set_field(environment("network"), "bridge"),
             "$.environment.network", "'none' was expected"),
            ("image digest before the build",
             set_field(environment("image_digest"), "sha256:" + "0" * 64),
             "$.environment.image_digest", "recorded only after the image is built"),
            ("absolute recipe path",
             set_field(environment("image_recipe_path"), "/recipes/fixture.Dockerfile"),
             "$.environment.image_recipe_path", RELATIVE_PATH_RULE),
            ("no runtime versions", set_field(environment("runtime_versions"), {}),
             "$.environment.runtime_versions", "should be non-empty"),
            ("latest runtime version", set_field(environment("runtime_versions", "java"), "latest"),
             "$.environment.runtime_versions.java", VERSION_RULE),
            ("root user", set_field(environment("user"), "root"),
             "$.environment.user", USER_RULE),
            ("uid 0", set_field(environment("user"), "0"),
             "$.environment.user", USER_RULE),
            ("uid 0 with group", set_field(environment("user"), "0:1000"),
             "$.environment.user", USER_RULE),
            ("gid 0", set_field(environment("user"), "1000:0"),
             "$.environment.user", USER_RULE),
            ("root group", set_field(environment("user"), "pilot:root"),
             "$.environment.user", USER_RULE),
        ])

    def test_invalid_benchmark_commands_report_field_and_reason(self) -> None:
        self.assert_invalid([
            ("missing patch command", remove_field(benchmark_command("extract_patch_command")),
             "$.benchmark_commands.extract_patch_command", "required field is missing"),
            ("unknown benchmark command",
             set_field(benchmark_command("build_command"), a_command()),
             "$.benchmark_commands.build_command", "unknown field"),
            ("unknown token",
             set_field(benchmark_command("checkout_buggy_command", "argv", 3), "{revision}"),
             "$.benchmark_commands.checkout_buggy_command.argv[3]", BENCHMARK_TOKENS_RULE),
        ])

    def test_bug_id_is_accepted_inside_a_benchmark_argument(self) -> None:
        self.assert_valid([
            ("embedded bug id",
             set_field(benchmark_command("checkout_buggy_command", "argv", 3), "{bug_id}b")),
        ])


class TestToolProfile(ProfileTestCase):
    def test_valid_variations_are_accepted(self) -> None:
        self.assert_valid([
            ("version with build metadata",
             set_field(tool(COVERAGE, "tool_version"), "1.2.3+build.5")),
            ("version starting with a letter", set_field(tool(COVERAGE, "tool_version"), "v1.2.3")),
            ("x inside a segment", set_field(tool(COVERAGE, "tool_version"), "1.0-linux-x64")),
            ("evidence after the proof",
             set_field(tool(COVERAGE, "evidence_paths"), ["evidence/jacoco/report.xml"])),
        ])

    def test_invalid_tools_report_field_and_reason(self) -> None:
        self.assert_invalid([
            ("no tools", set_field(("tools",), []),
             "$.tools", "should be non-empty"),
            ("unknown tool", set_field(tool(COVERAGE, "tool"), "jacoco2"),
             "$.tools[0].tool", "is not one of"),
            ("unknown track", set_field(tool(COVERAGE, "track"), "tests"),
             "$.tools[0].track", "is not one of"),
            ("tool profile id not a slug",
             set_field(tool(COVERAGE, "tool_profile_id"), "fixture.jacoco"),
             "$.tools[0].tool_profile_id", SLUG_RULE),
            ("missing run command", remove_field(tool(COVERAGE, "run_command")),
             "$.tools[0].run_command", "required field is missing"),
            ("unknown tool field", set_field(tool(COVERAGE, "notes"), "draft"),
             "$.tools[0].notes", "unknown field"),
            ("blank native format", set_field(tool(COVERAGE, "native_format"), "  "),
             "$.tools[0].native_format", BLANK_TEXT_RULE),
            ("absolute native schema path",
             set_field(tool(COVERAGE, "native_schema_path"), "/schemas/native.json"),
             "$.tools[0].native_schema_path", RELATIVE_PATH_RULE),
            ("evidence path with parent segment",
             set_field(tool(COVERAGE, "evidence_paths"), ["../report.xml"]),
             "$.tools[0].evidence_paths[0]", RELATIVE_PATH_RULE),
            ("unknown application stage",
             set_field(tool(COVERAGE, "filter_contract", "application_stage"), "report"),
             "$.tools[0].filter_contract.application_stage", "is not one of"),
            ("blank serialization",
             set_field(tool(COVERAGE, "filter_contract", "serialization"), " "),
             "$.tools[0].filter_contract.serialization", BLANK_TEXT_RULE),
            ("missing observability check",
             remove_field(tool(COVERAGE, "filter_contract", "observability_check")),
             "$.tools[0].filter_contract.observability_check", "required field is missing"),
        ])

    def test_versions_that_are_not_exact_are_rejected(self) -> None:
        field = "$.tools[0].tool_version"
        self.assert_invalid([
            (label, set_field(tool(COVERAGE, "tool_version"), version), field, VERSION_RULE)
            for label, version in [
                ("latest", "latest"),
                ("latest in capitals", "LATEST"),
                ("latest with digits", "0.8-latest"),
                ("wildcard segment", "0.8.x"),
                ("snapshot", "0.8.13-SNAPSHOT"),
                ("range", ">=0.8"),
                ("caret range", "^0.8.12"),
                ("star", "0.8.*"),
                ("without digits", "stable"),
                ("with space", "0.8 12"),
                ("empty", ""),
                ("placeholder", "<version>"),
                ("line break", "0.8.12\n"),
            ]
        ])

    def test_mutation_fields_depend_on_the_track(self) -> None:
        self.assert_invalid([
            ("mutation without enumerate command",
             remove_field(tool(MUTATION, "enumerate_command")),
             "$.tools[1].enumerate_command", "required field is missing"),
            ("mutation without operator catalog",
             remove_field(tool(MUTATION, "operator_catalog_path")),
             "$.tools[1].operator_catalog_path", "required field is missing"),
            ("mutation without mutant timeout",
             remove_field(tool(MUTATION, "mutant_timeout_seconds")),
             "$.tools[1].mutant_timeout_seconds", "required field is missing"),
            ("mutation with empty status mapping", set_field(tool(MUTATION, "status_mapping"), {}),
             "$.tools[1].status_mapping", "should be non-empty"),
            ("unknown canonical status",
             set_field(tool(MUTATION, "status_mapping", "FIXTURE_KILLED"), "dead"),
             "$.tools[1].status_mapping.FIXTURE_KILLED", "is not one of"),
            ("zero mutant timeout", set_field(tool(MUTATION, "mutant_timeout_seconds"), 0),
             "$.tools[1].mutant_timeout_seconds", "less than the minimum of 1"),
            ("coverage with status mapping",
             set_field(tool(COVERAGE, "status_mapping"), {"FIXTURE_KILLED": "killed"}),
             "$.tools[0].status_mapping", "is expected to be empty"),
            ("coverage with enumerate command",
             set_field(tool(COVERAGE, "enumerate_command"), a_command()),
             "$.tools[0].enumerate_command", MUTATION_ONLY_RULE),
            ("sfl with operator catalog",
             set_field(tool(SFL, "operator_catalog_path"), "catalogs/operators.json"),
             "$.tools[2].operator_catalog_path", MUTATION_ONLY_RULE),
            ("sfl with mutant timeout", set_field(tool(SFL, "mutant_timeout_seconds"), 30),
             "$.tools[2].mutant_timeout_seconds", MUTATION_ONLY_RULE),
        ])


class TestCommand(ProfileTestCase):
    def test_valid_variations_are_accepted(self) -> None:
        self.assert_valid([
            ("token inside an argument", set_field(run_command("argv", 4), "--output={output}")),
            ("argument with spaces", set_field(run_command("argv", 1), "run all")),
            ("working directory inside the repository",
             set_field(run_command("cwd"), "module/core")),
            ("several expected exit codes",
             set_field(run_command("expected_exit_codes"), [0, 1, 255])),
            ("no environment variables", set_field(run_command("env"), {})),
        ])

    def test_invalid_commands_report_field_and_reason(self) -> None:
        self.assert_invalid([
            ("empty argv", set_field(run_command("argv"), []),
             "$.tools[0].run_command.argv", "should be non-empty"),
            ("empty argument", set_field(run_command("argv", 1), ""),
             "$.tools[0].run_command.argv[1]", TOOL_TOKENS_RULE),
            ("unknown token", set_field(run_command("argv", 1), "{workspace}"),
             "$.tools[0].run_command.argv[1]", TOOL_TOKENS_RULE),
            ("shell variable", set_field(run_command("argv", 1), "${HOME}"),
             "$.tools[0].run_command.argv[1]", TOOL_TOKENS_RULE),
            ("bug id outside benchmark commands", set_field(run_command("argv", 1), "{bug_id}"),
             "$.tools[0].run_command.argv[1]", TOOL_TOKENS_RULE),
            ("unknown command field", set_field(run_command("shell"), True),
             "$.tools[0].run_command.shell", "unknown field"),
            ("missing timeout", remove_field(run_command("timeout_seconds")),
             "$.tools[0].run_command.timeout_seconds", "required field is missing"),
            ("absolute working directory", set_field(run_command("cwd"), "/workspace"),
             "$.tools[0].run_command.cwd", RELATIVE_PATH_RULE),
            ("zero timeout", set_field(run_command("timeout_seconds"), 0),
             "$.tools[0].run_command.timeout_seconds", "less than the minimum of 1"),
            ("fractional timeout", set_field(run_command("timeout_seconds"), 1.5),
             "$.tools[0].run_command.timeout_seconds", "is not of type 'integer'"),
            ("no expected exit code", set_field(run_command("expected_exit_codes"), []),
             "$.tools[0].run_command.expected_exit_codes", "should be non-empty"),
            ("exit code above 255", set_field(run_command("expected_exit_codes"), [256]),
             "$.tools[0].run_command.expected_exit_codes[0]", "greater than the maximum of 255"),
            ("negative exit code", set_field(run_command("expected_exit_codes"), [-1]),
             "$.tools[0].run_command.expected_exit_codes[0]", "less than the minimum of 0"),
            ("repeated exit code", set_field(run_command("expected_exit_codes"), [0, 0]),
             "$.tools[0].run_command.expected_exit_codes", "non-unique elements"),
            ("invalid variable name", set_field(run_command("env"), {"1BAD": "x"}),
             "$.tools[0].run_command.env", "must be an environment variable name"),
            ("variable value that is not text", set_field(run_command("env", "FIXTURE_MODE"), 5),
             "$.tools[0].run_command.env.FIXTURE_MODE", "is not of type 'string'"),
            ("artifact outside the output folder",
             set_field(run_command("expected_artifacts"), ["../report.xml"]),
             "$.tools[0].run_command.expected_artifacts[0]", RELATIVE_PATH_RULE),
            ("repeated artifact",
             set_field(run_command("expected_artifacts"), ["report.xml", "report.xml"]),
             "$.tools[0].run_command.expected_artifacts", "non-unique elements"),
        ])


if __name__ == "__main__":
    unittest.main()
