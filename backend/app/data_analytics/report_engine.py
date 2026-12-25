from __future__ import annotations

from datetime import datetime, timezone

from app.data_analytics.profiler import profile_dataframe
from app.data_analytics.statistical_engine import (
    correlation_analysis,
    distribution_analysis,
    outlier_analysis,
)
from app.data_analytics.categorical_engine import (
    categorical_analysis,
    generate_automated_insights,
)


DEFAULT_SECTIONS = [
    "overview",
    "statistics",
    "missing_values",
    "distributions",
    "correlations",
    "categorical_analysis",
    "outlier_analysis",
    "insights",
]


def _get_value(request, key, default=None):
    if request is None:
        return default

    if isinstance(request, dict):
        return request.get(key, default)

    return getattr(request, key, default)


def _json_safe(value):
    if isinstance(value, dict):
        return {
            str(key): _json_safe(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]

    if hasattr(value, "item"):
        try:
            return _json_safe(value.item())
        except (ValueError, TypeError):
            pass

    if value is None or isinstance(value, (str, int, float, bool)):
        if isinstance(value, float):
            import math
            if not math.isfinite(value):
                return None

        return value

    if hasattr(value, "isoformat"):
        return value.isoformat()

    return str(value)


def generate_analytics_report(
    df,
    request=None,
    source_file_id=None,
):
    if df is None or not hasattr(df, "columns"):
        raise TypeError("A pandas DataFrame is required.")

    sections = _get_value(
        request,
        "sections",
        DEFAULT_SECTIONS,
    )

    if not sections:
        sections = DEFAULT_SECTIONS

    allowed_sections = set(DEFAULT_SECTIONS)
    unknown_sections = set(sections) - allowed_sections

    if unknown_sections:
        raise ValueError(
            f"Unsupported analytics sections: {sorted(unknown_sections)}"
        )

    sections = list(dict.fromkeys(sections))

    columns = _get_value(request, "columns", None)
    correlation_method = _get_value(
        request,
        "correlation_method",
        "pearson",
    )
    max_categories = _get_value(
        request,
        "max_categories",
        20,
    )
    include_outlier_details = _get_value(
        request,
        "include_outlier_details",
        True,
    )

    report = {
        "report_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_file_id": source_file_id,
        "dataset": {
            "rows": int(len(df)),
            "columns": int(len(df.columns)),
            "column_names": [str(column) for column in df.columns],
        },
        "sections_included": sections,
        "sections": {},
    }

    profile = None
    categorical = None

    if "overview" in sections or "statistics" in sections:
        profile = profile_dataframe(df)

    if "overview" in sections:
        report["sections"]["overview"] = {
            "dataset": report["dataset"],
            "profile": profile,
        }

    if "statistics" in sections:
        report["sections"]["statistics"] = profile

    if "missing_values" in sections:
        missing = df.isna().sum()

        report["sections"]["missing_values"] = {
            "total_missing_values": int(missing.sum()),
            "columns": {
                str(column): {
                    "missing_count": int(missing[column]),
                    "missing_percentage": round(
                        float(missing[column] / len(df) * 100), 2
                    ) if len(df) else 0.0,
                }
                for column in df.columns
            },
        }

    if "correlations" in sections:
        report["sections"]["correlations"] = correlation_analysis(
            df,
            method=correlation_method,
            columns=columns,
        )

    if "distributions" in sections:
        report["sections"]["distributions"] = distribution_analysis(
            df,
            columns=columns,
        )

    if "outlier_analysis" in sections:
        report["sections"]["outlier_analysis"] = outlier_analysis(
            df,
            columns=columns,
            method="iqr",
            include_details=include_outlier_details,
        )

    if (
        "categorical_analysis" in sections
        or "insights" in sections
    ):
        categorical = categorical_analysis(
            df,
            max_categories=max_categories,
        )

    if "categorical_analysis" in sections:
        report["sections"]["categorical_analysis"] = categorical

    if "insights" in sections:
        report["sections"]["insights"] = (
            generate_automated_insights(
                df,
                categorical_report=categorical,
            )
        )

    return _json_safe(report)
