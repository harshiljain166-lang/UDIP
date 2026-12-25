from typing import Any

import pandas as pd

from app.data_quality.models import (
    ColumnQualityProfile,
    QualityIssue,
)


def is_missing_value(value: Any) -> bool:
    """Identify standard null, NaN, NaT, empty and whitespace values."""

    if value is None:
        return True

    if isinstance(value, str):
        return value.strip() == ""

    try:
        result = pd.isna(value)
        if isinstance(result, bool):
            return result
        if hasattr(result, "item"):
            return bool(result.item())
    except (TypeError, ValueError):
        pass

    return False


def analyze_missing_values(
    dataframe: pd.DataFrame,
    warning_threshold: float = 5.0,
    critical_threshold: float = 50.0,
) -> dict:
    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if not 0 <= warning_threshold <= 100:
        raise ValueError("Warning threshold must be between 0 and 100.")

    if not 0 <= critical_threshold <= 100:
        raise ValueError("Critical threshold must be between 0 and 100.")

    if warning_threshold > critical_threshold:
        raise ValueError(
            "Warning threshold cannot exceed critical threshold."
        )

    total_rows = len(dataframe)
    total_columns = len(dataframe.columns)
    total_cells = total_rows * total_columns

    profiles = []
    issues = []
    recommendations = []

    total_missing = 0

    for column in dataframe.columns:
        values = dataframe[column]
        missing_mask = values.map(is_missing_value)

        missing_count = int(missing_mask.sum())
        non_null_count = total_rows - missing_count

        missing_percentage = (
            (missing_count / total_rows) * 100
            if total_rows else 0.0
        )

        total_missing += missing_count

        unique_count = int(
            values[~missing_mask].nunique()
        )

        uniqueness_percentage = (
            (unique_count / non_null_count) * 100
            if non_null_count else 0.0
        )

        profile = ColumnQualityProfile(
            column_name=str(column),
            detected_data_type=str(values.dtype),
            total_rows=total_rows,
            non_null_count=non_null_count,
            missing_count=missing_count,
            missing_percentage=round(missing_percentage, 2),
            unique_count=unique_count,
            uniqueness_percentage=round(
                uniqueness_percentage, 2
            ),
            null_values_detected=missing_count > 0,
            constant_column=(
                unique_count == 1 and non_null_count > 0
            ),
        )

        profiles.append(profile)

        if missing_count == 0:
            continue

        if missing_percentage >= critical_threshold:
            severity = "critical"
        elif missing_percentage >= warning_threshold:
            severity = "warning"
        else:
            severity = "info"

        sample_values = (
            values[missing_mask]
            .head(5)
            .map(lambda value: repr(value))
            .tolist()
        )

        issues.append(
            QualityIssue(
                code="MISSING_VALUES",
                title=f"Missing values in column '{column}'",
                description=(
                    f"{missing_count} of {total_rows} records "
                    f"are missing ({missing_percentage:.2f}%)."
                ),
                severity=severity,
                affected_columns=[str(column)],
                affected_rows=missing_count,
                sample_values=sample_values,
                recommendation=(
                    f"Review missing values in '{column}'. "
                    "Determine whether to impute, remove, "
                    "or retain them based on business context."
                ),
            )
        )

        if severity == "critical":
            recommendations.append(
                f"Prioritize investigation of '{column}': "
                f"{missing_percentage:.2f}% of its values are missing."
            )
        elif severity == "warning":
            recommendations.append(
                f"Review missing values in '{column}' "
                f"({missing_percentage:.2f}%)."
            )
        else:
            recommendations.append(
                f"Monitor missing values in '{column}'."
            )

    completeness = (
        ((total_cells - total_missing) / total_cells) * 100
        if total_cells else None
    )

    return {
        "total_rows": total_rows,
        "total_columns": total_columns,
        "total_cells": total_cells,
        "missing_cells": total_missing,
        "completeness_percentage": (
            round(completeness, 2)
            if completeness is not None else None
        ),
        "column_profiles": profiles,
        "issues": issues,
        "recommendations": recommendations,
    }
