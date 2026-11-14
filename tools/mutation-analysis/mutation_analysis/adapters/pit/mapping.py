"""Map captured Java class metadata to canonical sources without executing bytecode."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from mutation_analysis.evidence.artifacts import write_json_once
from mutation_analysis.execution.baseline import require_baseline
from mutation_analysis.configuration.config import ProjectConfig
from mutation_analysis.history.models import TemporalScopes
from mutation_analysis.history.git import GitRepository as _GitRepository, validate_checkout
from mutation_analysis.history.scopes import build_temporal_scopes
from mutation_analysis.execution.oci_executor import DockerOciExecutor
from mutation_analysis.evidence.paths import contained_path, is_relative_posix_path


class JavaMappingError(ValueError):
    """Class evidence cannot establish an unambiguous canonical source."""


@dataclass(frozen=True)
class ClassMetadata:
    binary_class_name: str
    source_file: str
    major_version: int


class _Reader:
    def __init__(self, data: bytes) -> None:
        self.data = data
        self.offset = 0

    def take(self, size: int) -> bytes:
        end = self.offset + size
        if end > len(self.data):
            raise JavaMappingError(f"truncated class file at byte {self.offset}")
        value = self.data[self.offset:end]
        self.offset = end
        return value

    def integer(self, size: int = 2) -> int:
        return int.from_bytes(self.take(size), "big")


def _modified_utf8(data: bytes) -> str:
    # JVM strings encode UTF-16 code units, including surrogate pairs and C0 80 NUL.
    units = bytearray()
    index = 0
    while index < len(data):
        first = data[index]
        if 1 <= first <= 0x7F:
            value, width = first, 1
        elif 0xC0 <= first <= 0xDF:
            width = 2
            if index + width > len(data) or data[index + 1] & 0xC0 != 0x80:
                raise JavaMappingError("invalid modified UTF-8 constant")
            value = ((first & 0x1F) << 6) | (data[index + 1] & 0x3F)
            if value < 0x80 and data[index:index + width] != b"\xc0\x80":
                raise JavaMappingError("overlong modified UTF-8 constant")
        elif 0xE0 <= first <= 0xEF:
            width = 3
            if index + width > len(data) or any(
                byte & 0xC0 != 0x80 for byte in data[index + 1:index + width]
            ):
                raise JavaMappingError("invalid modified UTF-8 constant")
            value = ((first & 0x0F) << 12) | ((data[index + 1] & 0x3F) << 6)
            value |= data[index + 2] & 0x3F
            if value < 0x800:
                raise JavaMappingError("overlong modified UTF-8 constant")
        else:
            raise JavaMappingError("unsupported modified UTF-8 constant")
        units.extend(value.to_bytes(2, "big"))
        index += width
    return units.decode("utf-16-be", errors="surrogatepass")


def validate_binary_name(name: str) -> None:
    """Reject PIT glob syntax and text injection; retain inner/anonymous class names."""
    if not isinstance(name, str) or not name or any(
        not part or not all(character.isalnum() or character in "_$-" for character in part)
        for part in name.split(".")
    ):
        raise JavaMappingError(f"unsafe binary class name: {name!r}")


def parse_class_metadata(data: bytes) -> ClassMetadata:
    """Read constant pool, this_class and SourceFile; reject unknown/truncated formats."""
    reader = _Reader(data)
    if reader.integer(4) != 0xCAFEBABE:
        raise JavaMappingError("invalid class file magic")
    minor, major = reader.integer(), reader.integer()
    if not 45 <= major <= 69 or (major >= 56 and minor not in {0, 65535}):
        raise JavaMappingError(f"unsupported class file version: {major}.{minor}")
    count = reader.integer()
    if count < 2:
        raise JavaMappingError("invalid constant pool count")
    pool: list[tuple[int, object] | None] = [None] * count
    sizes = {3: 4, 4: 4, 5: 8, 6: 8, 7: 2, 8: 2, 9: 4, 10: 4,
             11: 4, 12: 4, 15: 3, 16: 2, 17: 4, 18: 4, 19: 2, 20: 2}
    index = 1
    while index < count:
        tag = reader.integer(1)
        if tag == 1:
            value: object = _modified_utf8(reader.take(reader.integer()))
        elif tag in sizes:
            raw = reader.take(sizes[tag])
            value = int.from_bytes(raw, "big") if tag == 7 else raw
        else:
            raise JavaMappingError(f"unknown constant pool tag: {tag}")
        pool[index] = (tag, value)
        index += 2 if tag in {5, 6} else 1
        if index > count:
            raise JavaMappingError("long/double constant lacks its reserved pool slot")

    def constant(position: int, tag: int) -> object:
        if not 0 < position < count or pool[position] is None:
            raise JavaMappingError("invalid constant pool reference")
        entry = pool[position]
        if entry[0] != tag:
            raise JavaMappingError("constant pool reference has wrong tag")
        return entry[1]

    def attributes() -> list[tuple[str, bytes]]:
        values = []
        for _ in range(reader.integer()):
            name = str(constant(reader.integer(), 1))
            values.append((name, reader.take(reader.integer(4))))
        return values

    reader.integer()  # access_flags
    name_index = int(constant(reader.integer(), 7))
    internal_name = str(constant(name_index, 1))
    if "." in internal_name or any(not part for part in internal_name.split("/")):
        raise JavaMappingError("invalid internal class name")
    name = internal_name.replace("/", ".")
    validate_binary_name(name)
    reader.integer()  # super_class
    reader.take(reader.integer() * 2)  # interfaces
    for _ in range(2):  # fields and methods
        for _ in range(reader.integer()):
            reader.integer()
            constant(reader.integer(), 1)
            constant(reader.integer(), 1)
            attributes()
    sources = [value for key, value in attributes() if key == "SourceFile"]
    if len(sources) != 1 or len(sources[0]) != 2:
        raise JavaMappingError("class requires exactly one two-byte SourceFile attribute")
    source = str(constant(int.from_bytes(sources[0], "big"), 1))
    if not is_relative_posix_path(source) or "/" in source or not source.endswith(".java"):
        raise JavaMappingError("SourceFile must be a safe Java basename")
    if reader.offset != len(data):
        raise JavaMappingError("class file has trailing bytes")
    return ClassMetadata(name, source, major)


def _source_package(content: bytes) -> str:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise JavaMappingError("source package verification requires UTF-8") from error
    unicode_escape = r"\\u+([0-9a-fA-F]{4})"
    # Java expands Unicode escapes before lexing. Only these printable values
    # are known not to introduce lexical delimiters; the later check still
    # rejects them outside comments and literals. Other printable ASCII and
    # CR/LF remain blocked before masking.
    safe_printable = {0x20, 0x21, 0x41, 0x7E}
    if any((0x20 <= int(match.group(1), 16) < 0x7F and int(match.group(1), 16) not in safe_printable)
           or int(match.group(1), 16) in {0x0A, 0x0D}
           for match in re.finditer(unicode_escape, text)):
        raise JavaMappingError("Unicode-escaped Java source needs explicit package verification")
    # Remove comments and literals before recognizing a package declaration.
    text = re.sub(r'/\*.*?\*/|//[^\r\n]*|"""(?:\\.|(?!""")[^\\])*"""|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'',
                  " ", text, flags=re.DOTALL)
    if re.search(unicode_escape, text):
        raise JavaMappingError("Unicode-escaped Java source needs explicit package verification")
    declarations = re.findall(r"\bpackage\s+([\w$]+(?:\s*\.\s*[\w$]+)*)\s*;", text)
    if len(declarations) > 1 or (not declarations and re.search(r"\bpackage\b", text)):
        raise JavaMappingError("source package declaration cannot be verified")
    return re.sub(r"\s+", "", declarations[0]) if declarations else ""


def map_java_classes(
    sources: Mapping[str, bytes], capture_root: Path, class_output_paths: Sequence[str],
) -> dict[str, tuple[str, ...]]:
    """Require every captured class to have one source with matching package/SourceFile."""
    candidates: dict[tuple[str, str], list[str]] = {}
    for path, content in sorted(sources.items()):
        if not is_relative_posix_path(path) or not path.endswith(".java"):
            raise JavaMappingError(f"unsafe canonical Java source: {path}")
        candidates.setdefault((_source_package(content), Path(path).name), []).append(path)
    mapping: dict[str, list[str]] = {path: [] for path in sorted(sources)}
    seen: set[str] = set()
    files: set[Path] = set()
    if not class_output_paths:
        raise JavaMappingError("class_output_paths must not be empty")
    for directory in class_output_paths:
        root = contained_path(capture_root, directory)
        if not root.is_dir():
            raise JavaMappingError(f"captured class directory is missing: {directory}")
        for path in root.rglob("*"):
            contained_path(capture_root, path.relative_to(capture_root).as_posix())
            if path.is_file() and path.suffix == ".class":
                files.add(path)
    if sources and not files:
        raise JavaMappingError("class output contains no class files")
    for path in sorted(files):
        metadata = parse_class_metadata(path.read_bytes())
        package = metadata.binary_class_name.rpartition(".")[0]
        matches = candidates.get((package, metadata.source_file), [])
        if len(matches) != 1:
            raise JavaMappingError(
                f"class {metadata.binary_class_name}: expected one verified source, found {matches}"
            )
        if metadata.binary_class_name in seen:
            raise JavaMappingError(f"duplicate binary class: {metadata.binary_class_name}")
        seen.add(metadata.binary_class_name)
        mapping[matches[0]].append(metadata.binary_class_name)
    return {path: tuple(sorted(names)) for path, names in mapping.items()}


def selected_classes(mapping: Mapping[str, Sequence[str]], source_paths: Sequence[str]) -> tuple[str, ...]:
    """An empty source scope returns no targets; never substitute a broad glob."""
    classes = []
    for path in sorted(set(source_paths)):
        if path not in mapping or not mapping[path]:
            raise JavaMappingError(f"selected source has no verified compiled class: {path}")
        classes.extend(mapping[path])
    for name in classes:
        validate_binary_name(name)
    return tuple(sorted(set(classes)))


def build_java_mapping(
    config: ProjectConfig, output: Path, *, executor: DockerOciExecutor | None = None,
    scopes: TemporalScopes | None = None,
) -> dict[str, tuple[str, ...]]:
    """Build through M05 in the frozen baseline image, then preserve the audited map."""
    if config.language != "java":
        raise JavaMappingError("Java mapping requires a Java configuration")
    lock = require_baseline(config, output)
    actual = build_temporal_scopes(
        config.repository_path, config.anchor_sha, config.production_roots,
        config.excluded_paths, config.language,
    )
    if scopes is not None and scopes != actual:
        raise JavaMappingError("supplied scopes differ from canonical Git scopes")
    root = contained_path(output, config.project_id)
    build_root = root / "qualification/native/build"
    runner = executor or DockerOciExecutor(user=config.container_user)
    result = runner.execute(
        image_digest=lock["image_digest"], checkout_path=config.repository_path,
        argv=config.build_argv, cwd=".", env={}, timeout=config.baseline_timeout_seconds,
        input_files={}, capture_paths=config.class_output_paths, output_dir=build_root,
    )
    if result.state != "completed" or result.native_exit_code != 0 or result.timed_out:
        raise JavaMappingError(f"Java build failed or incomplete; evidence: {result.receipt_path}")
    validate_checkout(config.repository_path, config.anchor_sha)
    git = _GitRepository(config.repository_path)
    sources = {path: git.file_bytes(config.anchor_sha, path) for path in actual.source_paths("full")}
    mapping = map_java_classes(sources, build_root / "native/workspace", config.class_output_paths)
    write_json_once(root, "qualification/native/java-mapping.json", {
        "anchor_sha": config.anchor_sha, "image_digest": lock["image_digest"],
        "build_receipt_path": "qualification/native/build/receipt.json",
        "source_classes": {path: list(names) for path, names in mapping.items()},
    })
    return mapping
