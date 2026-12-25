
import math
from typing import Any

import numpy as np
import pandas as pd


def _json_safe(value: Any):
    """Convert pandas and NumPy values into JSON-safe Python values."""
    if value is None:
        return None

    if isinstance(value, pd.Timestamp):
        return value.isoformat()

    if isinstance(value, pd.Timedelta):
        return str(value)

    if isinstance(value, np.generic):
        value = value.item()

    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        return value

    if isinstance(value, (str, int, bool)):
        return value

    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass

    return str(value)


def _percentage(numerator: int, denominator: int):
    if denominator == 0:
        return 0.0
    return round((numerator / denominator) * 100, 2)


def _base_profile(series: pd.Series) -> dict:
    total = len(series)
    non_null = int(series.notna().sum())
    missing = total - non_null
    unique = int(series.nunique(dropna=True))

    return {
        "column_name": str(series.name),
        "data_type": str(series.dtype),
        "total_count": total,
        "non_null_count": non_null,
        "missing_count": missing,
        "missing_percentage": _percentage(missing, total),
        "unique_count": unique,
        "uniqueness_percentage": _percentage(unique, non_null),
    }


def _mode_values(series: pd.Series, limit: int = 5) -> list:
    if series.empty:
        return []

    modes = series.mode(dropna=True)
    return [_json_safe(value) for value in modes.head(limit).tolist()]


def _numeric_profile(series: pd.Series) -> dict:
    numeric = pd.to_numeric(series, errors="coerce")
    numeric = numeric.replace([np.inf, -np.inf], np.nan).dropna()

    result = {
        "profile_type": "numeric",
        "valid_numeric_count": int(len(numeric)),
        "minimum": None,
        "maximum": None,
        "range": None,
        "mean": None,
        "median": None,
        "mode": [],
        "mode_frequency": None,
        "standard_deviation": None,
        "variance": None,
        "skewness": None,
        "kurtosis": None,
        "percentiles": {
            "25": None,
            "50": None,
            "75": None,
            "90": None,
            "95": None,
            "99": None,
        },
    }

    if numeric.empty:
        return result

    minimum = numeric.min()
    maximum = numeric.max()
    modes = numeric.mode()

    result.update({
        "minimum": _json_safe(minimum),
        "maximum": _json_safe(maximum),
        "range": _json_safe(maximum - minimum),
        "mean": _json_safe(numeric.mean()),
        "median": _json_safe(numeric.median()),
        "mode": [_json_safe(value) for value in modes.head(5).tolist()],
        "mode_frequency": int(numeric.value_counts().max()),
        "standard_deviation": _json_safe(numeric.std()),
        "variance": _json_safe(numeric.var()),
        "skewness": _json_safe(numeric.skew()),
        "kurtosis": _json_safe(numeric.kurt()),
        "percentiles": {
            str(int(percentile * 100)): _json_safe(
                numeric.quantile(percentile)
            )
            for percentile in (0.25, 0.50, 0.75, 0.90, 0.95, 0.99)
        },
    })

    return result


def _categorical_profile(series: pd.Series, top_n: int = 10) -> dict:
    values = series.dropna()
    frequencies = values.value_counts(dropna=True)
    total = int(len(values))

    top_values = []
    for value, count in frequencies.head(top_n).items():
        top_values.append({
            "value": _json_safe(value),
            "count": int(count),
            "percentage": _percentage(int(count), total),
        })

    return {
        "profile_type": "categorical",
        "mode": _mode_values(values),
        "mode_frequency": (
            int(frequencies.max()) if not frequencies.empty else None
        ),
        "top_values": top_values,
        "category_count": int(len(frequencies)),
        "cardinality": int(values.nunique()),
        "high_cardinality": (
            len(frequencies) > 50
            and len(frequencies) / max(total, 1) > 0.5
        ),
    }


def _datetime_profile(series: pd.Series) -> dict:
    values = pd.to_datetime(series, errors="coerce").dropna()

    result = {
        "profile_type": "datetime",
        "minimum": None,
        "maximum": None,
        "date_range_days": None,
        "mode": [],
    }

    if values.empty:
        return result

    minimum = values.min()
    maximum = values.max()

    result.update({
        "minimum": _json_safe(minimum),
        "maximum": _json_safe(maximum),
        "date_range_days": _json_safe(
            (maximum - minimum).total_seconds() / 86400
        ),
        "mode": _mode_values(values),
    })

    return result


def _boolean_profile(series: pd.Series) -> dict:
    values = series.dropna()
    true_count = int((values == True).sum())
    false_count = int((values == False).sum())
    total = len(values)

    return {
        "profile_type": "boolean",
        "true_count": true_count,
        "false_count": false_count,
        "true_percentage": _percentage(true_count, total),
        "false_percentage": _percentage(false_count, total),
    }


def _is_boolean_column(series: pd.Series) -> bool:
    """Detect native Boolean columns and object columns containing booleans."""
    if pd.api.types.is_bool_dtype(series.dtype):
        return True

    values = series.dropna()

    if values.empty:
        return False

    return all(
        isinstance(value, (bool, np.bool_))
        for value in values
    )


def profile_column(series: pd.Series, top_n: int = 10) -> dict:
    """Generate a statistical profile for one DataFrame column."""
    result = _base_profile(series)

    if _is_boolean_column(series):
        details = _boolean_profile(series)

    elif pd.api.types.is_datetime64_any_dtype(series.dtype):
        details = _datetime_profile(series)

    elif pd.api.types.is_numeric_dtype(series.dtype):
        details = _numeric_profile(series)

    else:
        details = _categorical_profile(series, top_n=top_n)

    result.update(details)
    return result


def profile_dataframe(
    dataframe: pd.DataFrame,
    top_n: int = 10,
) -> dict:
    """
    Generate column-level statistical profiles and dataset-level metadata.
    The original DataFrame is never modified.
    """
    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if top_n < 1:
        raise ValueError("top_n must be at least 1.")

    profiles = [
        profile_column(dataframe[column], top_n=top_n)
        for column in dataframe.columns
    ]

    numeric_columns = sum(
        1 for item in profiles if item["profile_type"] == "numeric"
    )
    categorical_columns = sum(
        1 for item in profiles if item["profile_type"] == "categorical"
    )
    datetime_columns = sum(
        1 for item in profiles if item["profile_type"] == "datetime"
    )
    boolean_columns = sum(
        1 for item in profiles if item["profile_type"] == "boolean"
    )

    return {
        "success": True,
        "profiling_version": "1.0",
        "dataset": {
            "total_rows": int(len(dataframe)),
            "total_columns": int(len(dataframe.columns)),
            "total_cells": int(dataframe.size),
            "numeric_columns": numeric_columns,
            "categorical_columns": categorical_columns,
            "datetime_columns": datetime_columns,
            "boolean_columns": boolean_columns,
            "empty_dataset": dataframe.empty,
        },
        "column_profiles": profiles,
    }
