"""Guard the dependency boundaries established by the refactoring."""

from __future__ import annotations

import ast
import unittest

from support.paths import COMPONENT, TEST_ROOT


class ArchitectureTests(unittest.TestCase):
    def test_production_imports_have_no_cycles_including_local_imports(self):
        root = COMPONENT / "mutation_analysis"
        modules = {}
        for path in root.rglob("*.py"):
            parts = path.relative_to(root).with_suffix("").parts
            if parts[-1] == "__init__":
                parts = parts[:-1]
            modules[".".join(("mutation_analysis", *parts))] = path
        edges = {name: set() for name in modules}
        for name, path in modules.items():
            for node in ast.walk(ast.parse(path.read_bytes())):
                if isinstance(node, ast.ImportFrom) and node.module:
                    targets = [node.module, *(node.module + "." + item.name for item in node.names)]
                elif isinstance(node, ast.Import):
                    targets = [item.name for item in node.names]
                else:
                    continue
                edges[name].update(target for target in targets if target in modules and target != name)
        visited, active = set(), []

        def visit(name):
            self.assertNotIn(name, active, "Import cycle: " + " -> ".join([*active, name]))
            if name in visited:
                return
            active.append(name)
            for target in sorted(edges[name]):
                visit(target)
            active.pop()
            visited.add(name)

        for name in sorted(modules):
            visit(name)

    def test_constructors_and_tests_do_not_depend_on_other_test_modules(self):
        for path in TEST_ROOT.rglob("*.py"):
            if "fixtures" in path.relative_to(TEST_ROOT).parts:
                continue
            for node in ast.walk(ast.parse(path.read_bytes())):
                if isinstance(node, ast.ImportFrom):
                    targets = [node.module or ""]
                elif isinstance(node, ast.Import):
                    targets = [item.name for item in node.names]
                else:
                    continue
                for target in targets:
                    self.assertFalse(any(part.startswith("test_") for part in target.split(".")),
                                     f"Test-module dependency in {path}: {target}")
            if path.parent.name == "support":
                self.assertFalse(any(isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
                                     for node in ast.walk(ast.parse(path.read_bytes()))), str(path))
