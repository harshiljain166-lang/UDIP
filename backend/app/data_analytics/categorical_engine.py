from __future__ import annotations

from pandas.api.types import (
    is_bool_dtype,
    is_categorical_dtype,
    is_numeric_dtype,
)
import pandas as pd


def _safe_value(value):
    if pd.isna(value):
        return None

    if hasattr(value, "item"):
        value = value.item()

    if isinstance(value, (str, int, float, bool)) or value is None:
        return value

    return str(value)


def _categorical_columns(df, columns=None):
    if columns is not None:
        missing = [column for column in columns if column not in df.columns]

        if missing:
            raise ValueError(f"Unknown columns: {missing}")

        return list(columns)

    return [
        column
        for column in df.columns
        if (
            not is_numeric_dtype(df[column].dtype)
            or is_bool_dtype(df[column].dtype)
        )
        and not pd.api.types.is_datetime64_any_dtype(df[column].dtype)
    ]


def categorical_analysis(
    df: pd.DataFrame,
    columns: list[str] | None = None,
    max_categories: int = 20,
    high_cardinality_threshold: float = 0.5,
) -> dict:
    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if isinstance(max_categories, bool) or not isinstance(max_categories, int):
        raise ValueError("max_categories must be a positive integer.")

    if max_categories < 1:
        raise ValueError("max_categories must be a positive integer.")

    if not 0 < high_cardinality_threshold <= 1:
        raise ValueError("high_cardinality_threshold must be between 0 and 1.")

    selected = _categorical_columns(df, columns)
    results = {}

    for column in selected:
        series = df[column]
        total_rows = len(series)
        missing_count = int(series.isna().sum())
        non_missing = series.dropna()

        value_counts = non_missing.value_counts(dropna=True)
        unique_count = int(value_counts.size)
        non_missing_count = int(len(non_missing))

        top_values = []

        for value, count in value_counts.head(max_categories).items():
            count = int(count)

            top_values.append({
                "value": _safe_value(value),
                "count": count,
                "percentage": round(
                    count / non_missing_count * 100, 2
                ) if non_missing_count else 0.0,
            })

        unique_ratio = (
            unique_count / non_missing_count
            if non_missing_count else 0.0
        )

        results[column] = {
            "dtype": str(series.dtype),
            "total_count": total_rows,
            "non_missing_count": non_missing_count,
            "missing_count": missing_count,
            "unique_count": unique_count,
            "unique_ratio": round(unique_ratio, 4),
            "top_categories": top_values,
            "other_count": max(
                0,
                non_missing_count - sum(
                    item["count"] for item in top_values
                ),
            ),
            "is_high_cardinality": (
                unique_ratio >= high_cardinality_threshold
                and unique_count > 20
            ),
        }

    return {
        "total_columns_analyzed": len(results),
        "categorical_columns": results,
    }


def generate_automated_insights(
    df: pd.DataFrame,
    categorical_report: dict | None = None,
) -> dict:
    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if categorical_report is None:
        categorical_report = categorical_analysis(df)

    insights = []

    def add_insight(severity, category, title, description,
                    column=None, metric=None):
        insights.append({
            "severity": severity,
            "category": category,
            "title": title,
            "description": description,
            "column": column,
            "metric": metric,
        })

    row_count = len(df)
    column_count = len(df.columns)

    if row_count == 0:
        add_insight(
            "warning",
            "dataset",
            "Empty dataset",
            "The dataset contains no rows.",
        )

    if row_count and column_count:
        duplicate_count = int(df.duplicated().sum())

        if duplicate_count:
            add_insight(
                "warning",
                "duplicates",
                "Duplicate records detected",
                f"{duplicate_count} duplicate rows were found.",
                metric={"duplicate_rows": duplicate_count},
            )

    for column in df.columns:
        series = df[column]
        missing_count = int(series.isna().sum())

        if missing_count:
            percentage = round(
                missing_count / row_count * 100, 2
            ) if row_count else 0.0

            add_insight(
                "warning" if percentage >= 20 else "info",
                "missing_values",
                "Missing values detected",
                f"{column} contains {missing_count} missing values "
                f"({percentage}%).",
                column=column,
                metric={
                    "missing_count": missing_count,
                    "missing_percentage": percentage,
                },
            )

        unique_count = int(series.nunique(dropna=True))

        if row_count > 0 and unique_count <= 1:
            add_insight(
                "warning",
                "constant_column",
                "Constant or empty column",
                f"{column} has {unique_count} distinct non-missing values.",
                column=column,
                metric={"unique_count": unique_count},
            )

    categorical_columns = categorical_report.get(
        "categorical_columns", {}
    )

    for column, report in categorical_columns.items():
        if report.get("is_high_cardinality"):
            add_insight(
                "warning",
                "high_cardinality",
                "High-cardinality categorical column",
                f"{column} contains many distinct categories relative "
                "to its non-missing values.",
                column=column,
                metric={
                    "unique_count": report.get("unique_count"),
                    "unique_ratio": report.get("unique_ratio"),
                },
            )

        top_categories = report.get("top_categories", [])
        non_missing_count = report.get("non_missing_count", 0)

        if top_categories and non_missing_count > 1:
            dominant = top_categories[0]

            if dominant["percentage"] >= 90:
                add_insight(
                    "info",
                    "category_imbalance",
                    "Dominant category detected",
                    f"One category represents {dominant['percentage']}% "
                    f"of non-missing values in {column}.",
                    column=column,
                    metric={
                        "dominant_category": dominant["value"],
                        "dominant_percentage": dominant["percentage"],
                    },
                )

    severity_order = {"critical": 0, "warning": 1, "info": 2}
    insights.sort(
        key=lambda item: severity_order.get(item["severity"], 3)
    )

    return {
        "dataset": {
            "rows": row_count,
            "columns": column_count,
        },
        "total_insights": len(insights),
        "insights": insights,
        "summary": {
            "critical": sum(
                item["severity"] == "critical" for item in insights
            ),
            "warnings": sum(
                item["severity"] == "warning" for item in insights
            ),
            "informational": sum(
                item["severity"] == "info" for item in insights
            ),
        },
    }
