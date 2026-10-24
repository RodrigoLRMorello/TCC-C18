"""Compatibility imports for existing consumers."""

from mutation_analysis.adapters.pit.mapping import (
    JavaMappingError,
    ClassMetadata,
    _Reader,
    _modified_utf8,
    validate_binary_name,
    parse_class_metadata,
    _source_package,
    map_java_classes,
    selected_classes,
    build_java_mapping,
)
