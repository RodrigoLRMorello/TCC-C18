from __future__ import annotations

from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT
from support.optimized_flow import write_database, database_records, SyntheticCosmicExecutor, SyntheticPitExecutor
import copy
import hashlib
import json
import os
import shlex
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree
from mutation_analysis.baseline import normalized_config, prepare_baseline
from mutation_analysis.config import ProjectConfig
from mutation_analysis.corpus import audit_candidate
from mutation_analysis.cosmic_ray import CosmicRayBlockedError, audit_cosmic_sqlite, execute_cosmic_sessions, qualify_cosmic_ray, read_cosmic_dump
from mutation_analysis.history_scopes import _GitRepository, build_temporal_scopes, scopes_document
from mutation_analysis.oci_executor import DockerOciExecutor, NativeExecution
from mutation_analysis.qualification import FLOW_CONTRACT
from mutation_analysis.pit import qualify_pit
from mutation_analysis.report import ReportBlockedError, build_report, generate_report
from mutation_analysis.runner import RunBlockedError, require_run_prerequisites, run_project
from support.cosmic_ray import dump_record
from support.cosmic_timeout import write_events
from support.oci_executor import DIGEST, FakeDocker
from support.python_mapping import python_fixture
from support.runner import write_json
from support.java_mapping import JavaBuildFixture as BuildMappingTests, class_bytes
from support.pit import MATH, NEGATE, BOUNDARY, mutation_xml


@unittest.skipUnless(os.environ.get("MUTATION_OPTIMIZED_NATIVE_EVIDENCE"), "native optimization evidence not requested")
class NativeOptimizedPythonTests(unittest.TestCase):
    def test_parallel_qualification_and_full_development_preserve_native_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            git, config = python_fixture(Path(temporary))
            config = replace(config, workers=2)
            output = Path(os.environ["MUTATION_OPTIMIZED_NATIVE_EVIDENCE"])
            prepare_baseline(config, output)
            write_json(output / config.project_id / "scopes.json", scopes_document(config.project_id, build_temporal_scopes(
                config.repository_path, config.anchor_sha, config.production_roots, (), "python")))
            qualify_cosmic_ray(config, output)
            lock, _, _ = require_run_prerequisites(config, output, "development")
            self.assertEqual(lock["flow_contract"], FLOW_CONTRACT)
            run_project(config, output, "development")
            report = build_report(config, output, "development")
            self.assertEqual(report["independent_conditions"], ["3", "full"])
            self.assertEqual(git.run("status", "--porcelain"), "")
