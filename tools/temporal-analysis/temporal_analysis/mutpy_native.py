"""Qualification-only native capability probe for MutPy 0.6.1.

The probe reads MutPy's operator registry and attempts opportunity enumeration
through MutPy's own AST mutator.  It deliberately provides no execution or
normalization path: those capabilities remain unavailable unless every T13
requirement passes.
"""

from __future__ import annotations

import argparse
import ast
import importlib
import json
import sys
from pathlib import Path
from typing import Any


MUTPY_VERSION = "0.6.1"
FORMAT_VERSION = 1


class NativeProbeError(RuntimeError):
    """Raised when native MutPy state conflicts with the qualification probe."""


def main(argv: list[str] | None = None) -> int:
    """Run one qualification-only native capability probe."""
    repository_root = str(Path.cwd())
    if repository_root not in sys.path:
        sys.path.insert(0, repository_root)
    parser = _build_parser()
    arguments = parser.parse_args(argv)
    try:
        _require_mutpy_version()
        if arguments.operation == "catalog":
            _write_json(arguments.output, _catalog_document())
        else:
            targets = _load_targets(arguments.filter)
            _write_json(arguments.catalog_output, _catalog_document())
            _write_json(arguments.output, _enumeration_document(targets))
    except NativeProbeError as error:
        parser.error(str(error))
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Qualification probe for MutPy 0.6.1"
    )
    subparsers = parser.add_subparsers(dest="operation", required=True)

    catalog = subparsers.add_parser("catalog")
    catalog.add_argument("--output", type=Path, required=True)

    enumerate_parser = subparsers.add_parser("enumerate")
    enumerate_parser.add_argument("--filter", type=Path, required=True)
    enumerate_parser.add_argument("--catalog-output", type=Path, required=True)
    enumerate_parser.add_argument("--output", type=Path, required=True)
    return parser


def _require_mutpy_version() -> None:
    import mutpy

    if mutpy.__version__ != MUTPY_VERSION:
        raise NativeProbeError(
            f"probe requires MutPy {MUTPY_VERSION}, found {mutpy.__version__}"
        )


def _native_operators() -> tuple[tuple[type[Any], str], ...]:
    from mutpy import operators, utils

    standard = (
        (operator, "standard")
        for operator in utils.sort_operators(operators.standard_operators)
    )
    experimental = (
        (operator, "experimental")
        for operator in utils.sort_operators(operators.experimental_operators)
    )
    combined = tuple((*standard, *experimental))
    names = tuple(operator.name() for operator, _ in combined)
    if len(combined) != 27 or len(set(names)) != len(names):
        raise NativeProbeError(
            "MutPy native operator registry differs from the fixed catalog"
        )
    return combined


def _catalog_document() -> dict[str, object]:
    return {
        "format_version": FORMAT_VERSION,
        "tool": "mutpy",
        "tool_version": MUTPY_VERSION,
        "operators": [
            {
                "family": operator.name(),
                "kind": kind,
                "long_name": operator.long_name(),
                "operator": operator.name(),
            }
            for operator, kind in _native_operators()
        ],
    }


def _load_targets(filter_path: Path) -> tuple[dict[str, str], ...]:
    try:
        document = json.loads(filter_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise NativeProbeError(f"filter is not valid JSON: {filter_path}") from error
    if not isinstance(document, dict) or set(document) != {
        "targets",
        "tool",
        "tool_version",
    }:
        raise NativeProbeError("filter has an unexpected structure")
    if document["tool"] != "mutpy" or document["tool_version"] != MUTPY_VERSION:
        raise NativeProbeError("filter does not match MutPy 0.6.1")
    raw_targets = document["targets"]
    if not isinstance(raw_targets, list) or not raw_targets:
        raise NativeProbeError("filter must select at least one target")
    targets: list[dict[str, str]] = []
    for target in raw_targets:
        if (
            not isinstance(target, dict)
            or set(target) != {"module", "source_path"}
            or not isinstance(target["module"], str)
            or not target["module"]
            or not isinstance(target["source_path"], str)
            or not target["source_path"]
        ):
            raise NativeProbeError("filter target has an unexpected structure")
        targets.append(
            {"module": target["module"], "source_path": target["source_path"]}
        )
    ordered = tuple(
        sorted(targets, key=lambda item: (item["source_path"], item["module"]))
    )
    if tuple(targets) != ordered:
        raise NativeProbeError(
            "filter targets must use deterministic source/module order"
        )
    if len({target["module"] for target in targets}) != len(targets):
        raise NativeProbeError("filter modules must be unique")
    if len({target["source_path"] for target in targets}) != len(targets):
        raise NativeProbeError("filter source paths must be unique")
    return ordered


def _enumeration_document(
    targets: tuple[dict[str, str], ...],
) -> dict[str, object]:
    from mutpy import controller

    target_by_module = {target["module"]: target for target in targets}
    loader = ExactTargetLoader(tuple(target_by_module))
    operators = {operator for operator, _ in _native_operators()}
    mutator = controller.FirstOrderMutator(operators, percentage=100)
    records: list[dict[str, object]] = []
    for module, to_mutate in loader.load():
        target = _target_for_module(module, target_by_module)
        target_ast = _target_ast(module)
        paths = _ast_paths(target_ast)
        for mutations, _ in mutator.mutate(
            target_ast, to_mutate, module=module
        ):
            if len(mutations) != 1:
                raise NativeProbeError(
                    "first-order enumeration emitted a composite mutation"
                )
            records.append(_mutation_record(mutations[0], target, paths))
    _require_unique_identities(records)
    records.sort(key=_record_sort_key)
    return {
        "format_version": FORMAT_VERSION,
        "mode": "enumeration",
        "mutations": records,
        "targets": list(targets),
        "tool": "mutpy",
        "tool_version": MUTPY_VERSION,
    }


class ExactTargetLoader:
    """Load only declared modules, without recursive package expansion."""

    def __init__(self, names: tuple[str, ...]) -> None:
        self.names = names

    def load(
        self,
        without_modules: list[object] | None = None,
        exclude_c_extensions: bool = True,
    ) -> list[tuple[object, None]]:
        del exclude_c_extensions
        excluded = set(without_modules or ())
        modules: list[tuple[object, None]] = []
        for name in self.names:
            try:
                module = importlib.import_module(name)
            except ImportError as error:
                raise NativeProbeError(
                    f"cannot import selected target module {name}"
                ) from error
            if module not in excluded:
                modules.append((module, None))
        return modules


def _target_ast(module: Any) -> ast.AST:
    from mutpy import utils

    try:
        with open(module.__file__, encoding="utf-8") as source:
            return utils.create_ast(source.read())
    except (OSError, UnicodeError, SyntaxError) as error:
        raise NativeProbeError(
            f"cannot parse target module {module.__name__}"
        ) from error


def _target_for_module(
    module: Any,
    target_by_module: dict[str, dict[str, str]],
) -> dict[str, str]:
    target = target_by_module.get(module.__name__)
    if target is None:
        raise NativeProbeError(
            f"MutPy loaded an unselected module: {module.__name__}"
        )
    try:
        loaded_path = (
            Path(module.__file__)
            .resolve()
            .relative_to(Path.cwd().resolve())
            .as_posix()
        )
    except (AttributeError, ValueError) as error:
        raise NativeProbeError(
            f"target module is outside the repository: {module.__name__}"
        ) from error
    if loaded_path != target["source_path"]:
        raise NativeProbeError(
            "target module path disagrees with the filter: "
            f"{module.__name__} -> {loaded_path}"
        )
    return target


def _ast_paths(root: ast.AST) -> dict[int, str]:
    paths: dict[int, str] = {}

    def visit(node: ast.AST, path: str) -> None:
        existing = paths.get(id(node))
        if existing is not None and existing != path:
            raise NativeProbeError(
                "AST node appears at more than one structural path"
            )
        paths[id(node)] = path
        for field, value in ast.iter_fields(node):
            if isinstance(value, ast.AST):
                visit(value, f"{path}.{field}")
            elif isinstance(value, list):
                for index, item in enumerate(value):
                    if isinstance(item, ast.AST):
                        visit(item, f"{path}.{field}[{index}]")

    visit(root, "Module")
    return paths


def _mutation_record(
    mutation: Any,
    target: dict[str, str],
    paths: dict[int, str],
) -> dict[str, object]:
    ast_path = paths.get(id(mutation.node))
    if ast_path is None:
        raise NativeProbeError(
            "MutPy mutation node is absent from the original target AST"
        )
    operator = mutation.operator.name()
    visitor = mutation.visitor
    if not isinstance(visitor, str) or not visitor:
        raise NativeProbeError(
            "MutPy mutation does not identify its native visitor"
        )
    line_number = getattr(mutation.node, "lineno", None)
    if not isinstance(line_number, int) or line_number < 1:
        raise NativeProbeError(
            "MutPy mutation does not identify a positive source line"
        )
    native_key = json.dumps(
        {"ast_path": ast_path, "operator": operator, "visitor": visitor},
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    )
    return {
        "ast_path": ast_path,
        "line_number": line_number,
        "module": target["module"],
        "native_mutant_key": native_key,
        "operator": operator,
        "source_path": target["source_path"],
        "visitor": visitor,
    }


def _require_unique_identities(records: list[dict[str, object]]) -> None:
    identities = {
        (
            record["source_path"],
            record["line_number"],
            record["operator"],
            record["native_mutant_key"],
        )
        for record in records
    }
    if len(identities) != len(records):
        raise NativeProbeError(
            "MutPy emitted duplicate structural mutation identities"
        )


def _record_sort_key(
    record: dict[str, object],
) -> tuple[str, int, str, str]:
    return (
        str(record["source_path"]),
        int(record["line_number"]),
        str(record["operator"]),
        str(record["native_mutant_key"]),
    )


def _write_json(path: Path, document: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    sys.exit(main())
