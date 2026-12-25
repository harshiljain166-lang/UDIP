from typing import Any

import pandas as pd


SUPPORTED_TYPES = {
    "int", "integer", "float", "double", "numeric",
    "string", "str", "boolean", "bool", "datetime", "date",
}

SUPPORTED_ERROR_MODES = {"coerce", "raise", "ignore"}


def _convert_boolean(value: Any, true_values: list, false_values: list):
    if pd.isna(value):
        return pd.NA

    if isinstance(value, bool):
        return value

    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)

    normalized = str(value).strip().lower()

    true_set = {str(item).strip().lower() for item in true_values}
    false_set = {str(item).strip().lower() for item in false_values}

    if normalized in true_set:
        return True

    if normalized in false_set:
        return False

    raise ValueError(f"Cannot convert {value!r} to boolean.")


def _convert_column(series, target_type, errors, date_format=None,
                    true_values=None, false_values=None):
    original = series.copy(deep=True)
    normalized_type = target_type.lower()

    if normalized_type in {"int", "integer"}:
        converted = pd.to_numeric(original, errors="coerce")
        invalid = original.notna() & converted.isna()

        fractional = converted.notna() & (converted % 1 != 0)
        invalid = invalid | fractional

        if invalid.any() and errors == "raise":
            raise ValueError("Invalid or fractional values found during integer conversion.")

        converted = converted.mask(fractional)

        if errors == "ignore":
            converted = converted.where(~invalid, original)

        if errors != "ignore":
            converted = converted.astype("Int64")

    elif normalized_type in {"float", "double", "numeric"}:
        converted = pd.to_numeric(original, errors="coerce")
        invalid = original.notna() & converted.isna()

        if invalid.any() and errors == "raise":
            raise ValueError("Invalid values found during float conversion.")

        if errors == "ignore":
            converted = converted.where(~invalid, original)
        else:
            converted = converted.astype("Float64")

    elif normalized_type in {"string", "str"}:
        converted = original.astype("string")
        invalid = pd.Series(False, index=original.index)

    elif normalized_type in {"boolean", "bool"}:
        true_values = true_values or ["true", "1", "yes", "y"]
        false_values = false_values or ["false", "0", "no", "n"]

        values = []
        invalid_values = []

        for value in original:
            try:
                values.append(
                    _convert_boolean(value, true_values, false_values)
                )
                invalid_values.append(False)
            except ValueError:
                values.append(pd.NA)
                invalid_values.append(True)

        converted = pd.Series(
            values, index=original.index, dtype="boolean"
        )
        invalid = pd.Series(
            invalid_values, index=original.index
        ) & original.notna()

        if invalid.any() and errors == "raise":
            raise ValueError("Invalid values found during boolean conversion.")

        if errors == "ignore":
            converted = converted.where(~invalid, original)

    elif normalized_type in {"datetime", "date"}:
        converted = pd.to_datetime(
            original,
            errors="coerce",
            format=date_format,
        )
        invalid = original.notna() & converted.isna()

        if invalid.any() and errors == "raise":
            raise ValueError("Invalid values found during datetime conversion.")

        if errors == "ignore":
            converted = converted.where(~invalid, original)

    else:
        raise ValueError(f"Unsupported target type: {target_type}")

    return converted, invalid


def apply_type_conversions(
    dataframe: pd.DataFrame,
    conversions: dict,
    errors: str = "coerce",
    date_formats: dict | None = None,
) -> dict:
    """Convert selected columns and return conversion statistics."""

    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if not isinstance(conversions, dict):
        raise TypeError("conversions must be a dictionary.")

    if errors not in SUPPORTED_ERROR_MODES:
        raise ValueError(f"Unsupported error mode: {errors}")

    original = dataframe.copy(deep=True)
    cleaned = dataframe.copy(deep=True)

    date_formats = date_formats or {}
    operations = []
    issues = []

    for column, specification in conversions.items():
        if column not in cleaned.columns:
            raise ValueError(f"Column not found: {column}")

        if isinstance(specification, str):
            target_type = specification
            date_format = date_formats.get(column)
            true_values = None
            false_values = None
        elif isinstance(specification, dict):
            target_type = specification.get("target")
            date_format = specification.get(
                "format", date_formats.get(column)
            )
            true_values = specification.get("true_values")
            false_values = specification.get("false_values")
        else:
            raise ValueError(
                f"Invalid conversion specification for column: {column}"
            )

        if not target_type:
            raise ValueError(f"Target type missing for column: {column}")

        if target_type.lower() not in SUPPORTED_TYPES:
            raise ValueError(f"Unsupported target type: {target_type}")

        before_dtype = str(cleaned[column].dtype)

        converted, invalid = _convert_column(
            cleaned[column],
            target_type,
            errors,
            date_format,
            true_values,
            false_values,
        )

        cleaned[column] = converted

        invalid_count = int(invalid.sum())
        non_missing_count = int(original[column].notna().sum())
        converted_count = non_missing_count - invalid_count

        operation = {
            "operation_type": "data_type_conversion",
            "column": column,
            "source_type": before_dtype,
            "target_type": target_type,
            "result_type": str(cleaned[column].dtype),
            "error_mode": errors,
            "input_values": non_missing_count,
            "converted_values": converted_count,
            "invalid_values": invalid_count,
            "status": "completed",
        }

        operations.append(operation)

        if invalid_count:
            issues.append({
                "code": "TYPE_CONVERSION_INVALID_VALUES",
                "title": "Invalid values during type conversion",
                "description": (
                    f"{invalid_count} values in '{column}' "
                    "could not be converted."
                ),
                "severity": "warning",
                "affected_columns": [column],
                "affected_rows": invalid_count,
                "recommendation": (
                    "Review invalid values or select an appropriate "
                    "conversion error mode."
                ),
            })

    return {
        "success": True,
        "dataframe": cleaned,
        "operations": operations,
        "issues": issues,
        "summary": {
            "columns_processed": len(operations),
            "total_values_converted": sum(
                item["converted_values"] for item in operations
            ),
            "total_invalid_values": sum(
                item["invalid_values"] for item in operations
            ),
            "before_dtypes": {
                column: str(dtype)
                for column, dtype in original.dtypes.items()
            },
            "after_dtypes": {
                column: str(dtype)
                for column, dtype in cleaned.dtypes.items()
            },
        },
    }
