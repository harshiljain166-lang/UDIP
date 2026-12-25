import pandas as pd
from pandas.api.types import is_numeric_dtype, is_bool_dtype


def _numeric_frame(df, columns=None):
    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    selected = (
        list(df.columns)
        if columns is None
        else list(columns)
    )

    missing = [column for column in selected if column not in df.columns]

    if missing:
        raise ValueError(f"Unknown columns: {missing}")

    numeric = [
        column for column in selected
        if (
            (
                is_numeric_dtype(df[column].dtype)
                and not is_bool_dtype(df[column].dtype)
            )
            or df[column].isna().all()
        )
    ]

    return df[numeric].apply(pd.to_numeric, errors="coerce")


def correlation_analysis(
    df: pd.DataFrame,
    method: str = "pearson",
    columns=None,
    strong_threshold: float = 0.7,
) -> dict:
    """Calculate correlations and identify strong relationships."""

    if method not in {"pearson", "spearman", "kendall"}:
        raise ValueError("Unsupported correlation method.")

    if not 0 < strong_threshold <= 1:
        raise ValueError("strong_threshold must be between 0 and 1.")

    numeric = _numeric_frame(df, columns)

    if len(numeric.columns) < 2:
        return {
            "method": method,
            "columns": list(numeric.columns),
            "matrix": {},
            "strong_relationships": [],
            "message": "At least two numeric columns are required.",
        }

    matrix = numeric.corr(method=method, min_periods=2)

    relationships = []

    for i, first in enumerate(matrix.columns):
        for second in matrix.columns[i + 1:]:
            value = matrix.loc[first, second]

            if pd.isna(value):
                continue

            if abs(value) >= strong_threshold:
                relationships.append({
                    "column_1": str(first),
                    "column_2": str(second),
                    "correlation": round(float(value), 6),
                    "strength": (
                        "strong_positive"
                        if value >= strong_threshold
                        else "strong_negative"
                    ),
                })

    return {
        "method": method,
        "columns": [str(column) for column in matrix.columns],
        "matrix": {
            str(column): {
                str(index): (
                    None if pd.isna(value) else round(float(value), 6)
                )
                for index, value in series.items()
            }
            for column, series in matrix.items()
        },
        "strong_relationships": relationships,
    }


def distribution_analysis(
    df: pd.DataFrame,
    columns=None,
    bins: int = 10,
) -> dict:
    """Calculate numerical distribution summaries and histogram bins."""

    if not 2 <= bins <= 100:
        raise ValueError("bins must be between 2 and 100.")

    numeric = _numeric_frame(df, columns)
    results = {}

    for column in numeric.columns:
        series = numeric[column].dropna()

        if series.empty:
            results[str(column)] = {
                "count": 0,
                "histogram": [],
                "message": "No numeric observations available.",
            }
            continue

        counts, edges = __import__("numpy").histogram(
            series.to_numpy(),
            bins=bins,
        )

        histogram = [
            {
                "lower": float(edges[i]),
                "upper": float(edges[i + 1]),
                "count": int(counts[i]),
            }
            for i in range(len(counts))
        ]

        results[str(column)] = {
            "count": int(series.count()),
            "mean": float(series.mean()),
            "median": float(series.median()),
            "std": (
                float(series.std())
                if series.count() > 1 else None
            ),
            "skewness": (
                float(series.skew())
                if series.count() > 2 else None
            ),
            "kurtosis": (
                float(series.kurt())
                if series.count() > 3 else None
            ),
            "quantiles": {
                str(q): float(series.quantile(q))
                for q in [0.10, 0.25, 0.50, 0.75, 0.90]
            },
            "histogram": histogram,
        }

    return results


def outlier_analysis(
    df: pd.DataFrame,
    columns=None,
    method: str = "iqr",
    threshold: float | None = None,
    include_details: bool = True,
) -> dict:
    """Identify potential outliers without modifying source data."""

    if method not in {"iqr", "zscore"}:
        raise ValueError("Method must be iqr or zscore.")

    if threshold is None:
        threshold = 1.5 if method == "iqr" else 3.0

    if threshold <= 0:
        raise ValueError("Threshold must be positive.")

    numeric = _numeric_frame(df, columns)
    results = {}

    for column in numeric.columns:
        series = numeric[column].dropna()

        if series.empty:
            results[str(column)] = {
                "method": method,
                "outlier_count": 0,
                "outlier_indices": [],
            }
            continue

        if method == "iqr":
            q1 = series.quantile(0.25)
            q3 = series.quantile(0.75)
            spread = q3 - q1

            lower = q1 - threshold * spread
            upper = q3 + threshold * spread

            mask = (series < lower) | (series > upper)

        else:
            mean = series.mean()
            std = series.std(ddof=0)

            if std == 0:
                mask = pd.Series(False, index=series.index)
                lower = upper = float(mean)
            else:
                zscores = (series - mean) / std
                mask = zscores.abs() > threshold
                lower = mean - threshold * std
                upper = mean + threshold * std

        detected = series[mask]

        item = {
            "method": method,
            "threshold": float(threshold),
            "lower_bound": float(lower),
            "upper_bound": float(upper),
            "outlier_count": int(len(detected)),
            "outlier_percentage": round(
                len(detected) / len(series) * 100, 2
            ),
        }

        if include_details:
            item["outlier_indices"] = [
                int(index) if isinstance(index, int) else str(index)
                for index in detected.index
            ]
            item["outlier_values"] = [
                float(value) for value in detected.tolist()
            ]

        results[str(column)] = item

    return results
