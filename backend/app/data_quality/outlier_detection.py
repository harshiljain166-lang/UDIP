import math
from typing import Any

import numpy as np
import pandas as pd


def _safe(value: Any):
    if value is None:
        return None

    if isinstance(value, np.generic):
        value = value.item()

    if isinstance(value, (float, np.floating)):
        return float(value) if math.isfinite(float(value)) else None

    if isinstance(value, (int, np.integer)):
        return int(value)

    return value


def _numeric_values(series: pd.Series):
    numeric = pd.to_numeric(series, errors="coerce")
    numeric = numeric.replace([np.inf, -np.inf], np.nan)

    return numeric.dropna()


def detect_outliers(
    series: pd.Series,
    method: str = "iqr",
    threshold: float = 1.5,
    z_threshold: float = 3.0,
    sample_limit: int = 10,
) -> dict:
    """
    Detect outliers in a numeric Series.

    Positions are zero-based positional indexes, not DataFrame index labels.
    The input Series is never modified.
    """
    if not isinstance(series, pd.Series):
        raise TypeError("Input must be a pandas Series.")

    if method not in ("iqr", "zscore", "both"):
        raise ValueError("method must be iqr, zscore, or both.")

    if threshold <= 0:
        raise ValueError("IQR threshold must be greater than zero.")

    if z_threshold <= 0:
        raise ValueError("Z-score threshold must be greater than zero.")

    if sample_limit < 1:
        raise ValueError("sample_limit must be at least 1.")

    numeric = _numeric_values(series)

    # Preserve the original positional locations.
    valid_positions = [
        position
        for position, value in enumerate(series.tolist())
        if pd.notna(value)
        and isinstance(value, (int, float, np.integer, np.floating))
        and math.isfinite(float(value))
    ]

    # Use pandas conversion positions as a safe fallback for numeric strings.
    if len(valid_positions) != len(numeric):
        valid_positions = [
            position
            for position, value in enumerate(
                pd.to_numeric(series, errors="coerce").tolist()
            )
            if pd.notna(value) and math.isfinite(float(value))
        ]

    values = numeric.to_numpy(dtype=float)
    total = len(series)
    valid_count = len(values)
    missing_count = total - valid_count

    result = {
        "column_name": str(series.name),
        "method": method,
        "total_count": total,
        "valid_count": valid_count,
        "missing_count": missing_count,
        "outlier_count": 0,
        "outlier_percentage": 0.0,
        "outlier_positions": [],
        "outlier_values": [],
        "lower_bound": None,
        "upper_bound": None,
        "threshold": None,
        "status": "analyzed",
    }

    if valid_count == 0:
        result["status"] = "no_valid_numeric_values"
        return result

    if method == "both":
        iqr_result = detect_outliers(
            series,
            method="iqr",
            threshold=threshold,
            z_threshold=z_threshold,
            sample_limit=sample_limit,
        )

        zscore_result = detect_outliers(
            series,
            method="zscore",
            threshold=threshold,
            z_threshold=z_threshold,
            sample_limit=sample_limit,
        )

        union_positions = sorted(
            set(iqr_result["outlier_positions"])
            | set(zscore_result["outlier_positions"])
        )

        result.update({
            "outlier_count": len(union_positions),
            "outlier_percentage": round(
                len(union_positions) / valid_count * 100, 2
            ),
            "outlier_positions": union_positions[:sample_limit],
            "outlier_values": [
                _safe(series.iloc[position])
                for position in union_positions[:sample_limit]
            ],
            "iqr": iqr_result,
            "zscore": zscore_result,
            "status": "analyzed",
        })

        return result

    if method == "iqr":
        q1 = float(np.percentile(values, 25))
        q3 = float(np.percentile(values, 75))
        iqr = q3 - q1

        lower_bound = q1 - threshold * iqr
        upper_bound = q3 + threshold * iqr

        mask = (values < lower_bound) | (values > upper_bound)

        result.update({
            "lower_bound": _safe(lower_bound),
            "upper_bound": _safe(upper_bound),
            "threshold": threshold,
            "q1": _safe(q1),
            "q3": _safe(q3),
            "iqr_value": _safe(iqr),
        })

    else:
        mean = float(np.mean(values))
        standard_deviation = float(np.std(values, ddof=0))

        if standard_deviation == 0:
            mask = np.zeros(valid_count, dtype=bool)
            result["status"] = "constant_column"
        else:
            z_scores = np.abs((values - mean) / standard_deviation)
            mask = z_scores > z_threshold

        result.update({
            "mean": _safe(mean),
            "standard_deviation": _safe(standard_deviation),
            "threshold": z_threshold,
        })

    outlier_positions = [
        valid_positions[index]
        for index, is_outlier in enumerate(mask)
        if is_outlier
    ]

    outlier_values = [
        _safe(series.iloc[position])
        for position in outlier_positions
    ]

    result.update({
        "outlier_count": len(outlier_positions),
        "outlier_percentage": round(
            len(outlier_positions) / valid_count * 100, 2
        ),
        "outlier_positions": outlier_positions[:sample_limit],
        "outlier_values": outlier_values[:sample_limit],
    })

    return result


def detect_dataframe_outliers(
    dataframe: pd.DataFrame,
    method: str = "iqr",
    threshold: float = 1.5,
    z_threshold: float = 3.0,
    columns: list[str] | None = None,
    sample_limit: int = 10,
) -> dict:
    """Detect outliers across selected numeric DataFrame columns."""

    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if method not in ("iqr", "zscore", "both"):
        raise ValueError("Unsupported outlier detection method.")

    if columns is not None:
        missing_columns = [
            column for column in columns
            if column not in dataframe.columns
        ]

        if missing_columns:
            raise ValueError(
                f"Columns not found: {missing_columns}"
            )

        selected_columns = columns
    else:
        selected_columns = list(dataframe.columns)

    profiles = []

    for column in selected_columns:
        series = dataframe[column]

        if (
            not pd.api.types.is_numeric_dtype(series.dtype)
            or pd.api.types.is_bool_dtype(series.dtype)
        ):
            continue

        profiles.append(
            detect_outliers(
                series,
                method=method,
                threshold=threshold,
                z_threshold=z_threshold,
                sample_limit=sample_limit,
            )
        )

    total_outliers = sum(
        profile["outlier_count"] for profile in profiles
    )

    analyzed_columns = len(profiles)
    columns_with_outliers = sum(
        1 for profile in profiles
        if profile["outlier_count"] > 0
    )

    return {
        "success": True,
        "detection_version": "1.0",
        "method": method,
        "dataset": {
            "total_rows": int(len(dataframe)),
            "total_columns": int(len(dataframe.columns)),
            "analyzed_columns": analyzed_columns,
            "columns_with_outliers": columns_with_outliers,
            "total_outliers_across_columns": total_outliers,
        },
        "column_profiles": profiles,
    }
