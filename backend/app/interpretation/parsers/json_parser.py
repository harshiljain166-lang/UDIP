import json
from collections import Counter
from pathlib import Path
from typing import Any


def detect_json_type(value: Any) -> str:
    """Identify the JSON-compatible data type."""

    if value is None:
        return "null"

    if isinstance(value, bool):
        return "boolean"

    if isinstance(value, int):
        return "integer"

    if isinstance(value, float):
        return "number"

    if isinstance(value, str):
        return "string"

    if isinstance(value, list):
        return "array"

    if isinstance(value, dict):
        return "object"

    return "unknown"


def flatten_object(
    data: dict,
    parent_key: str = ""
) -> dict:
    """Flatten nested JSON objects using dotted field names."""

    flattened = {}

    for key, value in data.items():
        field_name = (
            f"{parent_key}.{key}"
            if parent_key
            else str(key)
        )

        if isinstance(value, dict):
            flattened.update(
                flatten_object(value, field_name)
            )
        else:
            flattened[field_name] = value

    return flattened


def analyze_structure(data: Any) -> dict:
    """Recursively summarize the structure of JSON data."""

    type_counts = Counter()
    maximum_depth = 0
    total_fields = 0

    def walk(value, depth=0):
        nonlocal maximum_depth, total_fields

        value_type = detect_json_type(value)
        type_counts[value_type] += 1
        maximum_depth = max(maximum_depth, depth)

        if isinstance(value, dict):
            total_fields += len(value)

            for child in value.values():
                walk(child, depth + 1)

        elif isinstance(value, list):
            for child in value:
                walk(child, depth + 1)

    walk(data)

    return {
        "root_type": detect_json_type(data),
        "maximum_depth": maximum_depth,
        "total_fields": total_fields,
        "type_counts": dict(type_counts)
    }


def interpret_json(
    file_path: str | Path,
    preview_rows: int = 10
) -> dict:
    """
    Interpret JSON files, including nested objects and arrays.

    Returns structure information, inferred schema,
    null statistics, duplicate counts and data previews.
    """

    path = Path(file_path)

    if not path.exists() or not path.is_file():
        raise FileNotFoundError(
            f"JSON file not found: {path}"
        )

    if path.suffix.lower() != ".json":
        raise ValueError(
            "The supplied file is not a JSON file."
        )

    if not 1 <= preview_rows <= 100:
        raise ValueError(
            "preview_rows must be between 1 and 100."
        )

    try:
        with path.open(
            "r",
            encoding="utf-8-sig"
        ) as file:
            data = json.load(file)

    except json.JSONDecodeError as error:
        raise ValueError(
            f"Invalid JSON syntax: {error}"
        ) from error

    except UnicodeDecodeError as error:
        raise ValueError(
            "JSON file must use UTF-8 encoding."
        ) from error

    structure = analyze_structure(data)

    # Determine whether JSON contains tabular records.
    if isinstance(data, list) and all(
        isinstance(item, dict) for item in data
    ):
        records = data

    elif isinstance(data, dict):
        records = [data]

    else:
        records = []

    flattened_records = [
        flatten_object(record)
        for record in records
    ]

    # Build a union of fields across all records.
    all_fields = list(dict.fromkeys(
        field
        for record in flattened_records
        for field in record
    ))

    schema = []

    missing_values = {}
    null_values = {}

    for field in all_fields:
        values = [
            record.get(field)
            for record in flattened_records
        ]

        present_values = [
            value for value in values
            if value is not None
        ]

        type_counts = Counter(
            detect_json_type(value)
            for value in present_values
        )

        inferred_types = list(type_counts.keys())

        if not inferred_types:
            inferred_type = "null"
        elif len(inferred_types) == 1:
            inferred_type = inferred_types[0]
        else:
            inferred_type = "mixed"

        missing_count = sum(
            field not in record
            for record in flattened_records
        )

        null_count = sum(
            field in record and record[field] is None
            for record in flattened_records
        )

        missing_values[field] = missing_count
        null_values[field] = null_count

        schema.append({
            "column_name": field,
            "data_type": inferred_type,
            "observed_types": dict(type_counts),
            "nullable": bool(null_count or missing_count),
            "missing_values": missing_count,
            "null_values": null_count,
            "unique_values": len({
                json.dumps(value, sort_keys=True)
                for value in present_values
            })
        })

    # Count duplicate records using canonical JSON.
    serialized_records = [
        json.dumps(record, sort_keys=True, ensure_ascii=False)
        for record in records
    ]

    duplicate_count = (
        len(serialized_records) -
        len(set(serialized_records))
    )

    preview = records[:preview_rows]

    return {
        "filename": path.name,
        "format": "json",
        "status": "interpreted",
        "metadata": {
            "file_size_bytes": path.stat().st_size,
            "root_type": structure["root_type"],
            "record_count": len(records),
            "field_count": len(all_fields),
            "duplicate_records": duplicate_count
        },
        "structure": structure,
        "schema": schema,
        "missing_values": missing_values,
        "null_values": null_values,
        "preview": preview
    }
