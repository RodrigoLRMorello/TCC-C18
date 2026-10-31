"""Synthetic constructors only; these fixtures never establish qualification."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from xml.etree import ElementTree
from mutation_analysis.oci_executor import NativeExecution
from support.cosmic_ray import dump_record
from support.cosmic_timeout import write_events
from support.runner import write_json
from support.java_mapping import class_bytes
from support.pit import MATH, NEGATE, BOUNDARY, mutation_xml
from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT


def write_database(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as database:
        database.executescript("""
            CREATE TABLE work_items(job_id TEXT);
            CREATE TABLE mutation_specs(job_id TEXT, module_path TEXT, operator_name TEXT,
                operator_args TEXT, occurrence INTEGER, start_pos_row INTEGER, start_pos_col INTEGER,
                end_pos_row INTEGER, end_pos_col INTEGER, definition_name TEXT);
            CREATE TABLE work_results(job_id TEXT, worker_outcome TEXT, test_outcome TEXT, output TEXT, diff TEXT);
        """)
        for work, result in records:
            job, mutation = work["job_id"], work["mutations"][0]
            database.execute("INSERT INTO work_items VALUES (?)", (job,))
            database.execute("INSERT INTO mutation_specs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (
                job, mutation["module_path"], mutation["operator_name"], "{}", mutation["occurrence"],
                *mutation["start_pos"], *mutation["end_pos"], mutation["definition_name"],
            ))
            if result is not None:
                database.execute("INSERT INTO work_results VALUES (?, ?, ?, ?, ?)", (
                    job, result["worker_outcome"].upper(), result["test_outcome"].upper(), result["output"], result["diff"],
                ))
        database.commit()

def database_records(path):
    records = []
    with closing(sqlite3.connect(path)) as database:
        for row in database.execute("SELECT * FROM mutation_specs ORDER BY job_id"):
            job, source, operator, _, occurrence, start_row, start_col, end_row, end_col, definition = row
            pair = dump_record(completed=False)
            pair[0]["job_id"] = job
            pair[0]["mutations"][0].update(module_path=source, operator_name=operator, occurrence=occurrence,
                start_pos=[start_row, start_col], end_pos=[end_row, end_col], definition_name=definition)
            result = database.execute("SELECT worker_outcome,test_outcome,output,diff FROM work_results WHERE job_id=?", (job,)).fetchone()
            if result:
                pair[1] = dict(zip(("worker_outcome", "test_outcome", "output", "diff"), result))
                pair[1]["worker_outcome"] = pair[1]["worker_outcome"].lower()
                pair[1]["test_outcome"] = pair[1]["test_outcome"].lower()
            records.append(pair)
    return records

class SyntheticCosmicExecutor:
    def __init__(self, config):
        self.config, self.calls, self.tested = config, [], []

    def execute(self, **kwargs):
        import tomllib
        directory = kwargs["output_dir"]
        stage = directory.name
        self.calls.append((stage, directory))
        directory.mkdir(parents=True, exist_ok=True)
        stdout = ""
        if stage == "capabilities":
            write_json(directory / "native/output/raw/capabilities.json", {
                "version": self.config.profile.version, "operators": list(self.config.profile.operators),
                "operator_arguments": {operator: [] for operator in self.config.profile.operators},
            })
        elif stage == "operators":
            stdout = "\n".join(self.config.profile.operators) + "\n"
        else:
            settings = tomllib.loads(kwargs["input_files"]["config.toml"].read_text(encoding="utf-8"))["cosmic-ray"]
            records = []
            if stage == "init":
                for occurrence in range(3):
                    for index, operator in enumerate(self.config.profile.operators):
                        pair = dump_record(completed=False)
                        pair[0]["job_id"] = f"job-{occurrence}-{index}"
                        pair[0]["mutations"][0].update(module_path=settings["module-path"],
                                                     operator_name=operator, occurrence=occurrence)
                        records.append(pair)
            else:
                records = database_records(kwargs["input_files"]["session.sqlite"])
            if stage == "exec":
                selection = kwargs["input_files"].get("selection.json")
                selected = set(json.loads(selection.read_text())["job_ids"]) if selection else {pair[0]["job_id"] for pair in records}
                for pair in records:
                    if pair[0]["job_id"] in selected:
                        pair[1] = dump_record(completed=True)[1]
                completed = [pair for pair in records if pair[1] is not None]
                self.tested.extend((settings["module-path"], pair[0]["job_id"]) for pair in completed)
                write_events(directory / "native/output/raw/test-events.jsonl", completed,
                    source=settings["module-path"], timeout=self.config.mutant_timeout_seconds,
                    command=settings["test-command"])
            write_database(directory / "native/output/raw/session.sqlite", records)
            if stage.endswith("dump"):
                stdout = "".join(json.dumps(pair) + "\n" for pair in records)
        (directory / "stdout.log").write_text(stdout, encoding="utf-8")
        (directory / "stderr.log").write_text("", encoding="utf-8")
        write_json(directory / "receipt.json", {
            "state": "completed", "native_exit_code": 0, "timed_out": False, "errors": [],
            "anchor_sha": self.config.anchor_sha, "image_digest": kwargs["image_digest"],
            "argv": list(kwargs["argv"]), "duration_seconds": 0.02,
        })
        return NativeExecution(kwargs["image_digest"], "completed", 0, False, 0.02, directory / "receipt.json")

class SyntheticPitExecutor:
    def __init__(self, config):
        self.config, self.calls = config, []

    def execute(self, **kwargs):
        directory = kwargs["output_dir"]
        self.calls.append(directory)
        directory.mkdir(parents=True, exist_ok=True)
        if kwargs["argv"] == self.config.build_argv:
            for name in ("a/Foo", "a/Foo$Inner", "a/Foobar", "b/Foo"):
                path = directory / f"native/workspace/target/classes/{name}.class"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(class_bytes(name, name.split("/")[-1].split("$")[0] + ".java"))
        else:
            request = json.loads((directory.parent / "request.json").read_text())
            root = ElementTree.Element("mutations", partial="false")
            for name in request["target_classes"]:
                for index, operator in enumerate(self.config.profile.native_operators):
                    record = mutation_xml(name=name, operator=operator, index=index,
                                          status="NOT_STARTED" if request["dry_run"] else "KILLED")
                    record.find("sourceFile").text = name.split(".")[-1].split("$")[0] + ".java"
                    if request["dry_run"]:
                        record.set("numberOfTestsRun", "0")
                    root.append(record)
            xml = directory / "native/output/raw/mutations.xml"
            xml.parent.mkdir(parents=True, exist_ok=True)
            xml.write_bytes(ElementTree.tostring(root))
            (directory / "stdout.log").write_text(f"--- pitest:1.24.0:mutationCoverage\n"
                f">> Generated {len(root)} mutations Killed 1\n", encoding="utf-8")
            mode = "DRY_RUN" if request["dry_run"] else "NORMAL"
            (directory / "stderr.log").write_text(
                f"Running report with ReportOptions[mode={mode}, targetClasses=[{', '.join(request['target_classes'])}], "
                "excludedMethods=[], excludedClasses=[], excludedTestClasses=[], reportDir='/output/raw', "
                f"classPathElements=[/cache/pitest-1.24.0.jar], mutators=[{', '.join(self.config.profile.operators)}], "
                f"numberOfThreads={self.config.workers}, timeoutFactor=1.25, timeoutConstant=4000, "
                "targetTests=[^tests.*$], fullMutationMatrix=false, skipFailingTests=false, outputs=[XML], "
                "excludedGroups=[], includedGroups=[], shouldCreateTimestampedReports=false, "
                "excludedRunners=[], includedTestMethods=[]]", encoding="utf-8")
        write_json(directory / "receipt.json", {
            "state": "completed", "native_exit_code": 0, "timed_out": False, "errors": [],
            "anchor_sha": self.config.anchor_sha, "image_digest": kwargs["image_digest"],
            "argv": list(kwargs["argv"]), "duration_seconds": 0.02,
        })
        return NativeExecution(kwargs["image_digest"], "completed", 0, False, 0.02, directory / "receipt.json")
