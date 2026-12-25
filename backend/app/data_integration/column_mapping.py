from typing import Any
from app.data_integration.schema_matching import (
    calculate_name_similarity,
    are_types_compatible,
)


def _column_info(column: Any) -> dict:
    if isinstance(column, str):
        return {"name": column, "data_type": "unknown"}
    if not isinstance(column, dict):
        raise TypeError("Columns must be strings or dictionaries.")

    name = column.get("name", column.get("column_name"))
    if not name:
        raise ValueError("Every column must have a name.")

    return {
        "name": str(name),
        "data_type": str(column.get("data_type", "unknown")),
    }


def generate_column_mapping(
    source_columns: list,
    target_columns: list,
    minimum_confidence: float = 0.65,
    explicit_mappings: dict[str, str] | None = None,
) -> list[dict]:
    if not 0 <= minimum_confidence <= 1:
        raise ValueError("minimum_confidence must be between 0 and 1.")

    sources = [_column_info(c) for c in source_columns]
    targets = [_column_info(c) for c in target_columns]

    source_names = [c["name"] for c in sources]
    target_names = [c["name"] for c in targets]

    if len(source_names) != len(set(source_names)):
        raise ValueError("Duplicate source column names are not allowed.")
    if len(target_names) != len(set(target_names)):
        raise ValueError("Duplicate target column names are not allowed.")

    target_by_name = {c["name"]: c for c in targets}
    source_by_name = {c["name"]: c for c in sources}

    explicit_mappings = explicit_mappings or {}
    results = []
    used_sources = set()
    used_targets = set()

    # Explicit mappings always take priority.
    for source_name, target_name in explicit_mappings.items():
        if source_name not in source_by_name:
            raise ValueError(f"Unknown source column: {source_name}")
        if target_name not in target_by_name:
            raise ValueError(f"Unknown target column: {target_name}")
        if source_name in used_sources:
            raise ValueError(f"Source column already mapped: {source_name}")
        if target_name in used_targets:
            raise ValueError(f"Target column already mapped: {target_name}")

        source = source_by_name[source_name]
        target = target_by_name[target_name]
        compatible = are_types_compatible(
            source["data_type"], target["data_type"]
        )

        results.append({
            "source_column": source_name,
            "target_column": target_name,
            "source_type": source["data_type"],
            "target_type": target["data_type"],
            "confidence": 1.0,
            "type_compatible": compatible,
            "method": "explicit",
        })
        used_sources.add(source_name)
        used_targets.add(target_name)

    # Automatically match remaining columns.
    candidates = []

    for source in sources:
        if source["name"] in used_sources:
            continue

        for target in targets:
            if target["name"] in used_targets:
                continue

            similarity = calculate_name_similarity(
                source["name"], target["name"]
            )
            compatible = are_types_compatible(
                source["data_type"], target["data_type"]
            )
            confidence = (similarity * 0.85) + (
                0.15 if compatible else 0
            )

            if confidence >= minimum_confidence:
                candidates.append((
                    confidence,
                    source["name"],
                    target["name"],
                    source["data_type"],
                    target["data_type"],
                    compatible,
                ))

    candidates.sort(key=lambda item: item[0], reverse=True)

    for confidence, source_name, target_name, source_type, target_type, compatible in candidates:
        if source_name in used_sources or target_name in used_targets:
            continue

        results.append({
            "source_column": source_name,
            "target_column": target_name,
            "source_type": source_type,
            "target_type": target_type,
            "confidence": round(confidence, 4),
            "type_compatible": compatible,
            "method": "automatic",
        })
        used_sources.add(source_name)
        used_targets.add(target_name)

    return results


def validate_column_mapping(
    mapping: list[dict],
    source_columns: list,
    target_columns: list,
) -> dict:
    source_names = {_column_info(c)["name"] for c in source_columns}
    target_names = {_column_info(c)["name"] for c in target_columns}

    errors = []
    mapped_sources = []
    mapped_targets = []

    for index, item in enumerate(mapping):
        source = item.get("source_column")
        target = item.get("target_column")

        if source not in source_names:
            errors.append(f"Mapping {index}: unknown source column '{source}'.")
        if target not in target_names:
            errors.append(f"Mapping {index}: unknown target column '{target}'.")
        mapped_sources.append(source)
        mapped_targets.append(target)

    if len(mapped_sources) != len(set(mapped_sources)):
        errors.append("A source column is mapped more than once.")
    if len(mapped_targets) != len(set(mapped_targets)):
        errors.append("A target column is mapped more than once.")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "mapped_count": len(mapping),
        "unmapped_sources": sorted(source_names - set(mapped_sources)),
        "unmapped_targets": sorted(target_names - set(mapped_targets)),
    }
