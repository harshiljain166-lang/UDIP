from pathlib import Path
from typing import Any

from app.interpretation.service import interpret_file


SUPPORTED_SCHEMA_FORMATS = {"csv", "excel", "json"}


def normalize_data_type(data_type: str) -> str:
    value = str(data_type).lower()

    if value in {"null", "none"}:
        return "null"
    if value in {"boolean", "bool"}:
        return "boolean"
    if value in {"integer", "int", "int64", "int32"}:
        return "integer"
    if value in {"number", "float", "float64", "float32", "double"}:
        return "number"
    if value in {"string", "str", "object"}:
        return "string"
    if "datetime" in value or "timestamp" in value:
        return "datetime"
    if value in {"array", "list"}:
        return "array"

    return value


def normalize_column(column: dict[str, Any]) -> dict[str, Any]:
    raw_type = column.get("data_type", "unknown")

    return {
        "name": str(column.get("column_name", column.get("name", ""))),
        "data_type": normalize_data_type(raw_type),
        "original_data_type": str(raw_type),
        "nullable": bool(column.get("nullable", False)),
        "missing_values": int(column.get("missing_values", 0)),
        "null_values": int(column.get("null_values", 0)),
        "unique_values": int(column.get("unique_values", 0)),
        "observed_types": column.get("observed_types", {}),
    }


def discover_file_schema(file_path: str | Path) -> dict[str, Any]:
    path = Path(file_path).expanduser()

    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"Source file not found: {path}")

    interpreted = interpret_file(path)
    detection = interpreted["file_detection"]
    result = interpreted["interpretation"]
    file_format = detection["format"]

    if file_format not in SUPPORTED_SCHEMA_FORMATS:
        raise ValueError(
            f"Schema discovery is not supported for {file_format} files."
        )

    datasets = []

    if file_format == "excel":
        for sheet in result.get("sheets", []):
            columns = [
                normalize_column(column)
                for column in sheet.get("schema", [])
            ]

            datasets.append({
                "table_name": sheet["sheet_name"],
                "sheet_name": sheet["sheet_name"],
                "row_count": sheet["metadata"]["row_count"],
                "column_count": len(columns),
                "columns": columns,
            })

    else:
        raw_schema = result.get("schema", [])

        if file_format == "json" and not raw_schema:
            raise ValueError(
                "JSON file does not contain tabular object records."
            )

        columns = [
            normalize_column(column)
            for column in raw_schema
        ]

        metadata = result.get("metadata", {})
        row_count = metadata.get(
            "row_count",
            metadata.get("record_count", 0)
        )

        datasets.append({
            "table_name": path.stem,
            "sheet_name": None,
            "row_count": int(row_count),
            "column_count": len(columns),
            "columns": columns,
        })

    return {
        "filename": path.name,
        "format": file_format,
        "status": "discovered",
        "dataset_count": len(datasets),
        "datasets": datasets,
    }
