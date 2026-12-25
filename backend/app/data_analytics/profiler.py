from typing import Any

import pandas as pd
from pandas.api.types import (
    is_bool_dtype,
    is_datetime64_any_dtype,
    is_numeric_dtype,
)


def _safe_value(value: Any):
    """Convert pandas/numpy values into JSON-compatible Python values."""
    if pd.isna(value):
        return None

    if hasattr(value, "item"):
        value = value.item()

    if isinstance(value, (pd.Timestamp,)):
        return value.isoformat()

    if isinstance(value, (str, int, float, bool)) or value is None:
        return value

    return str(value)


def infer_semantic_type(series: pd.Series) -> str:
    """Infer a practical semantic category from a column."""

    if is_bool_dtype(series.dtype):
        return "boolean"

    if is_datetime64_any_dtype(series.dtype):
        return "datetime"

    if is_numeric_dtype(series.dtype):
        name = str(series.name).lower()

        if any(token in name for token in (
            "id", "_id", "code", "zip", "postal"
        )):
            return "identifier"

        return "numeric"

    non_null = series.dropna()

    if non_null.empty:
        return "empty"

    if non_null.nunique() <= 2:
        return "categorical"

    name = str(series.name).lower()

    if any(token in name for token in (
        "email", "phone", "mobile", "address"
    )):
        return "contact_or_address"

    if non_null.nunique() <= min(50, max(2, len(non_null) // 5)):
        return "categorical"

    return "text"


def _numeric_profile(series: pd.Series) -> dict:
    numeric = pd.to_numeric(series, errors="coerce").dropna()

    if numeric.empty:
        return {}

    description = numeric.describe(
        percentiles=[0.25, 0.50, 0.75]
    )

    return {
        "mean": _safe_value(numeric.mean()),
        "median": _safe_value(numeric.median()),
        "std": _safe_value(numeric.std()),
        "variance": _safe_value(numeric.var()),
        "min": _safe_value(numeric.min()),
        "max": _safe_value(numeric.max()),
        "q1": _safe_value(description.get("25%")),
        "q2": _safe_value(description.get("50%")),
        "q3": _safe_value(description.get("75%")),
        "sum": _safe_value(numeric.sum()),
        "skewness": _safe_value(numeric.skew()),
        "kurtosis": _safe_value(numeric.kurt()),
        "valid_numeric_count": int(len(numeric)),
    }


def _categorical_profile(
    series: pd.Series,
    max_categories: int,
) -> dict:
    counts = series.dropna().astype(str).value_counts()

    frequencies = [
        {
            "value": str(value),
            "count": int(count),
            "percentage": round(
                float(count / max(len(series.dropna()), 1) * 100),
                2,
            ),
        }
        for value, count in counts.head(max_categories).items()
    ]

    return {
        "category_count": int(series.nunique(dropna=True)),
        "top_values": frequencies,
        "truncated": len(counts) > max_categories,
    }


def profile_column(
    series: pd.Series,
    max_categories: int = 20,
) -> dict:
    """Generate a detailed profile for one DataFrame column."""

    total = len(series)
    missing = int(series.isna().sum())
    non_missing = total - missing

    profile = {
        "column_name": str(series.name),
        "data_type": str(series.dtype),
        "semantic_type": infer_semantic_type(series),
        "total_count": total,
        "non_missing_count": non_missing,
        "missing_count": missing,
        "missing_percentage": round(
            missing / total * 100, 2
        ) if total else 0.0,
        "unique_count": int(series.nunique(dropna=True)),
        "unique_percentage": round(
            series.nunique(dropna=True) / non_missing * 100, 2
        ) if non_missing else 0.0,
        "memory_usage_bytes": int(
            series.memory_usage(index=False, deep=True)
        ),
    }

    if is_numeric_dtype(series.dtype) and not is_bool_dtype(series.dtype):
        profile["statistics"] = _numeric_profile(series)

    elif (
        not is_datetime64_any_dtype(series.dtype)
        and not is_bool_dtype(series.dtype)
    ):
        profile["categorical_analysis"] = _categorical_profile(
            series,
            max_categories,
        )

    return profile


def profile_dataframe(
    df: pd.DataFrame,
    max_categories: int = 20,
) -> dict:
    """Generate a complete dataset-level profile."""

    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if not 2 <= max_categories <= 100:
        raise ValueError(
            "max_categories must be between 2 and 100."
        )

    rows, columns = df.shape

    column_profiles = [
        profile_column(
            df[column],
            max_categories=max_categories,
        )
        for column in df.columns
    ]

    numeric_columns = [
        str(column)
        for column in df.columns
        if is_numeric_dtype(df[column].dtype)
        and not is_bool_dtype(df[column].dtype)
    ]

    categorical_columns = [
        item["column_name"]
        for item in column_profiles
        if item["semantic_type"] == "categorical"
    ]

    text_columns = [
        item["column_name"]
        for item in column_profiles
        if item["semantic_type"] == "text"
    ]

    return {
        "overview": {
            "row_count": int(rows),
            "column_count": int(columns),
            "memory_usage_bytes": int(
                df.memory_usage(index=True, deep=True).sum()
            ),
            "duplicate_row_count": int(
                df.duplicated().sum()
            ) if rows else 0,
            "numeric_column_count": len(numeric_columns),
            "categorical_column_count": len(categorical_columns),
            "text_column_count": len(text_columns),
        },
        "columns": column_profiles,
        "column_groups": {
            "numeric": numeric_columns,
            "categorical": categorical_columns,
            "text": text_columns,
        },
    }
