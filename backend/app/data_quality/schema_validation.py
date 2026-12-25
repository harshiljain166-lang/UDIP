from typing import Any

import pandas as pd

from app.data_quality.models import QualityIssue


SUPPORTED_TYPES = {
    "string": {"object", "string"},
    "integer": {"int8", "int16", "int32", "int64", "Int8", "Int16", "Int32", "Int64"},
    "float": {"float16", "float32", "float64"},
    "number": {
        "int8", "int16", "int32", "int64",
        "float16", "float32", "float64",
        "Int8", "Int16", "Int32", "Int64",
    },
    "boolean": {"bool", "boolean"},
    "datetime": {"datetime64[ns]"},
}


def _validate_expected_schema(expected_schema: dict) -> None:
    if not isinstance(expected_schema, dict):
        raise TypeError("Expected schema must be a dictionary.")

    if not expected_schema:
        raise ValueError("Expected schema cannot be empty.")

    for column, definition in expected_schema.items():
        if not isinstance(column, str) or not column.strip():
            raise ValueError("Schema column names must be non-empty strings.")

        if not isinstance(definition, dict):
            raise TypeError(f"Definition for '{column}' must be a dictionary.")

        expected_type = definition.get("type")

        if expected_type not in SUPPORTED_TYPES:
            raise ValueError(
                f"Unsupported expected type '{expected_type}' for '{column}'."
            )

        required = definition.get("required", False)

        if not isinstance(required, bool):
            raise TypeError(f"'required' for '{column}' must be boolean.")


def _type_matches(series: pd.Series, expected_type: str) -> bool:
    dtype = str(series.dtype)

    if expected_type == "string":
        return (
            pd.api.types.is_string_dtype(series.dtype)
            and all(
                isinstance(value, str)
                for value in series.dropna()
            )
        )

    if expected_type == "integer":
        return dtype in SUPPORTED_TYPES["integer"]

    if expected_type == "float":
        return dtype in SUPPORTED_TYPES["float"]

    if expected_type == "number":
        return dtype in SUPPORTED_TYPES["number"]

    if expected_type == "boolean":
        return dtype in SUPPORTED_TYPES["boolean"]

    if expected_type == "datetime":
        return pd.api.types.is_datetime64_any_dtype(series.dtype)

    return False


def validate_schema(
    dataframe: pd.DataFrame,
    expected_schema: dict,
    allow_extra_columns: bool = True,
) -> dict:
    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if not isinstance(allow_extra_columns, bool):
        raise TypeError("allow_extra_columns must be boolean.")

    _validate_expected_schema(expected_schema)

    actual_columns = list(dataframe.columns)
    expected_columns = list(expected_schema.keys())

    missing_columns = [
        column for column in expected_columns
        if column not in actual_columns
    ]

    unexpected_columns = [
        column for column in actual_columns
        if column not in expected_columns
    ]

    type_mismatches = []
    missing_required_values = []
    column_results = []
    issues = []
    recommendations = []

    for column, definition in expected_schema.items():
        expected_type = definition["type"]
        required = definition.get("required", False)

        if column not in actual_columns:
            column_results.append({
                "column": column,
                "status": "missing",
                "expected_type": expected_type,
                "actual_type": None,
            })

            if required:
                issues.append(
                    QualityIssue(
                        code="MISSING_REQUIRED_COLUMN",
                        title=f"Required column '{column}' is missing",
                        description=(
                            f"The dataset does not contain required "
                            f"column '{column}'."
                        ),
                        severity="error",
                        affected_columns=[column],
                        recommendation=(
                            f"Add the required '{column}' column "
                            "before processing this dataset."
                        ),
                    )
                )
            continue

        series = dataframe[column]
        actual_type = str(series.dtype)

        type_valid = _type_matches(series, expected_type)

        null_count = int(series.isna().sum())

        if not type_valid:
            mismatch = {
                "column": column,
                "expected_type": expected_type,
                "actual_type": actual_type,
            }

            type_mismatches.append(mismatch)

            issues.append(
                QualityIssue(
                    code="DATA_TYPE_MISMATCH",
                    title=f"Data type mismatch in '{column}'",
                    description=(
                        f"Expected '{expected_type}', "
                        f"but detected '{actual_type}'."
                    ),
                    severity="error",
                    affected_columns=[column],
                    recommendation=(
                        f"Validate and convert '{column}' "
                        f"to the expected {expected_type} type "
                        "if appropriate."
                    ),
                )
            )

        if required and null_count > 0:
            missing_required_values.append({
                "column": column,
                "missing_count": null_count,
            })

            issues.append(
                QualityIssue(
                    code="NULL_IN_REQUIRED_COLUMN",
                    title=f"Missing values in required column '{column}'",
                    description=(
                        f"Required column '{column}' contains "
                        f"{null_count} null values."
                    ),
                    severity="error",
                    affected_columns=[column],
                    affected_rows=null_count,
                    recommendation=(
                        f"Investigate missing values in required "
                        f"column '{column}'."
                    ),
                )
            )

        column_results.append({
            "column": column,
            "status": "valid" if type_valid else "type_mismatch",
            "expected_type": expected_type,
            "actual_type": actual_type,
            "required": required,
            "missing_values": null_count,
        })

    if missing_columns:
        recommendations.append(
            "Review missing expected columns: "
            + ", ".join(missing_columns)
        )

    if unexpected_columns:
        recommendations.append(
            "Review unexpected columns: "
            + ", ".join(str(column) for column in unexpected_columns)
        )

    if type_mismatches:
        recommendations.append(
            "Review data type mismatches before downstream processing."
        )

    if missing_required_values:
        recommendations.append(
            "Resolve null values in required columns."
        )

    if not allow_extra_columns and unexpected_columns:
        for column in unexpected_columns:
            issues.append(
                QualityIssue(
                    code="UNEXPECTED_COLUMN",
                    title=f"Unexpected column '{column}'",
                    description=(
                        f"Column '{column}' is not part of "
                        "the expected schema."
                    ),
                    severity="warning",
                    affected_columns=[str(column)],
                    recommendation=(
                        f"Confirm whether '{column}' should be "
                        "included in the dataset schema."
                    ),
                )
            )

    required_missing_columns = [
        column
        for column in missing_columns
        if expected_schema[column].get("required", False)
    ]

    is_valid = (
        not required_missing_columns
        and not type_mismatches
        and not missing_required_values
        and (allow_extra_columns or not unexpected_columns)
    )

    return {
        "is_valid": is_valid,
        "total_expected_columns": len(expected_columns),
        "total_actual_columns": len(actual_columns),
        "missing_columns": missing_columns,
        "unexpected_columns": unexpected_columns,
        "type_mismatches": type_mismatches,
        "missing_required_values": missing_required_values,
        "column_results": column_results,
        "issues": issues,
        "recommendations": recommendations,
    }
