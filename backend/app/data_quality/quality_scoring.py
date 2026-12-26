from typing import Any

import pandas as pd

from app.data_quality.models import (
    ColumnQualityProfile,
    DataQualityReport,
    QualityIssue,
    QualityMetrics,
)
from app.data_quality.missing_values import analyze_missing_values
from app.data_quality.duplicate_detection import detect_duplicate_rows
from app.data_quality.schema_validation import validate_schema
from app.data_quality.statistical_profiling import profile_dataframe
from app.data_quality.outlier_service import analyze_dataframe_outliers


def _get(value: Any, key: str, default=None):
    if isinstance(value, dict):
        return value.get(key, default)
    return getattr(value, key, default)


def _number(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        result = float(value)
        if pd.isna(result):
            return default
        return result
    except (TypeError, ValueError):
        return default


def _json_safe(value: Any):
    if value is None:
        return None
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if hasattr(value, "item"):
        try:
            return _json_safe(value.item())
        except (ValueError, TypeError):
            pass
    if pd.isna(value) if not isinstance(value, (dict, list, tuple)) else False:
        return None
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def _issue_list(result: dict) -> list[QualityIssue]:
    issues = []
    for issue in result.get("issues", []):
        if isinstance(issue, QualityIssue):
            issues.append(issue)
        elif isinstance(issue, dict):
            issues.append(QualityIssue(**issue))
    issue = result.get("issue")
    if isinstance(issue, QualityIssue):
        issues.append(issue)
    elif isinstance(issue, dict):
        issues.append(QualityIssue(**issue))
    return issues


def _outlier_count(result: Any) -> tuple[int, int]:
    """Extract outlier and analyzed-value counts from supported result shapes."""
    if not isinstance(result, dict):
        return 0, 0

    outliers = 0
    analyzed = 0

    def walk(item):
        nonlocal outliers, analyzed

        if isinstance(item, dict):
            for key, value in item.items():
                normalized = str(key).lower()

                if normalized in {
                    "outlier_count",
                    "total_outliers",
                    "number_of_outliers",
                }:
                    outliers += int(_number(value))

                elif normalized in {
                    "total_values",
                    "valid_count",
                    "analyzed_values",
                    "total_numeric_values",
                }:
                    analyzed = max(analyzed, int(_number(value)))

                elif normalized in {"outlier_positions", "outliers"}:
                    if isinstance(value, list):
                        outliers = max(outliers, len(value))

                if isinstance(value, (dict, list)):
                    walk(value)

        elif isinstance(item, list):
            for child in item:
                if isinstance(child, (dict, list)):
                    walk(child)

    walk(result)
    return outliers, analyzed


def _build_column_profiles(
    dataframe: pd.DataFrame,
    missing_result: dict,
    statistical_result: dict,
) -> list[ColumnQualityProfile]:
    missing_profiles = {
        _get(item, "column_name"): item
        for item in missing_result.get("column_profiles", [])
    }

    statistical_profiles = {
        _get(item, "column_name"): item
        for item in statistical_result.get("column_profiles", [])
    }

    profiles = []

    for column in dataframe.columns:
        name = str(column)
        missing = missing_profiles.get(name)
        stats = statistical_profiles.get(name)

        if missing is None:
            continue

        def stat_value(*keys):
            for key in keys:
                value = _get(stats, key) if stats is not None else None
                if value is not None:
                    return _json_safe(value)
            return None

        unique_count = int(_get(missing, "unique_count", 0) or 0)
        non_null_count = int(_get(missing, "non_null_count", 0) or 0)

        profiles.append(
            ColumnQualityProfile(
                column_name=name,
                detected_data_type=str(dataframe[column].dtype),
                total_rows=int(_get(missing, "total_rows", len(dataframe))),
                non_null_count=non_null_count,
                missing_count=int(_get(missing, "missing_count", 0)),
                missing_percentage=_number(
                    _get(missing, "missing_percentage")
                ),
                unique_count=unique_count,
                uniqueness_percentage=_number(
                    _get(missing, "uniqueness_percentage")
                ),
                minimum_value=(
                    str(stat_value("minimum", "min", "minimum_value"))
                    if stat_value("minimum", "min", "minimum_value") is not None
                    else None
                ),
                maximum_value=(
                    str(stat_value("maximum", "max", "maximum_value"))
                    if stat_value("maximum", "max", "maximum_value") is not None
                    else None
                ),
                mean=stat_value("mean"),
                median=stat_value("median"),
                standard_deviation=stat_value(
                    "standard_deviation", "std"
                ),
                null_values_detected=bool(
                    _get(missing, "null_values_detected", False)
                ),
                constant_column=bool(
                    _get(missing, "constant_column", False)
                ),
            )
        )

    return profiles


def generate_quality_report(
    dataframe: pd.DataFrame,
    expected_schema: dict | None = None,
    allow_extra_columns: bool = True,
    source_file_id: int | None = None,
    representation_id: str | None = None,
    filename: str | None = None,
    source_format: str | None = None,
) -> DataQualityReport:
    """
    Run all quality engines and generate one unified quality report.
    This function analyzes data only; it never modifies the DataFrame.
    """

    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    total_rows = len(dataframe)
    total_columns = len(dataframe.columns)
    total_cells = total_rows * total_columns

    # 1. Missing-value analysis
    missing_result = analyze_missing_values(dataframe)

    # 2. Duplicate analysis
    duplicate_result = detect_duplicate_rows(dataframe)

    # 3. Statistical profiling
    statistical_result = profile_dataframe(dataframe)

    # 4. Outlier analysis
    outlier_result = analyze_dataframe_outliers(dataframe)

    # 5. Optional schema validation
    schema_result = None
    if expected_schema is not None:
        schema_result = validate_schema(
            dataframe,
            expected_schema,
            allow_extra_columns=allow_extra_columns,
        )

    issues: list[QualityIssue] = []
    issues.extend(_issue_list(missing_result))
    issues.extend(_issue_list(duplicate_result))

    if schema_result is not None:
        issues.extend(_issue_list(schema_result))

    # Completeness
    completeness = _number(
        missing_result.get("completeness_percentage"),
        100.0 if total_cells == 0 else 0.0,
    )

    # Uniqueness: proportion of rows that are not duplicates.
    duplicate_rows = int(duplicate_result.get("duplicate_rows", 0))
    uniqueness = (
        ((total_rows - duplicate_rows) / total_rows) * 100
        if total_rows else 100.0
    )

    # Validity: schema validation when a schema is supplied.
    # Without an expected schema, observed data is not assumed invalid.
    validity = (
        100.0 if schema_result is None
        else (100.0 if schema_result.get("is_valid") else 0.0)
    )

    outlier_count, analyzed_values = _outlier_count(outlier_result)
    anomaly_percentage = (
        min(100.0, outlier_count / analyzed_values * 100)
        if analyzed_values else 0.0
    )
    anomaly_score = 100.0 - anomaly_percentage

    # Weighted overall score.
    overall_score = (
        completeness * 0.35
        + uniqueness * 0.25
        + validity * 0.25
        + anomaly_score * 0.15
    )

    # Critical and error issues must not be hidden by a high average.
    severities = [issue.severity for issue in issues]
    if "critical" in severities:
        overall_score = min(overall_score, 49.0)
    elif "error" in severities:
        overall_score = min(overall_score, 69.0)

    overall_score = round(max(0.0, min(100.0, overall_score)), 2)

    recommendations = []
    recommendations.extend(missing_result.get("recommendations", []))
    recommendations.extend(duplicate_result.get("recommendations", []))

    if schema_result is not None:
        recommendations.extend(schema_result.get("recommendations", []))

    if outlier_count:
        recommendations.append(
            f"Review {outlier_count} detected outlier values. "
            "Confirm whether they are valid observations or data errors."
        )

    if not recommendations and overall_score >= 90:
        recommendations.append(
            "Data quality is strong. Continue monitoring quality during ingestion."
        )

    # Preserve order while removing duplicate recommendations.
    recommendations = list(dict.fromkeys(recommendations))

    column_profiles = _build_column_profiles(
        dataframe,
        missing_result,
        statistical_result,
    )

    metrics = QualityMetrics(
        total_rows=total_rows,
        total_columns=total_columns,
        total_cells=total_cells,
        missing_cells=int(missing_result.get("missing_cells", 0)),
        duplicate_rows=duplicate_rows,
        completeness_percentage=round(completeness, 2),
        uniqueness_percentage=round(uniqueness, 2),
        validity_percentage=round(validity, 2),
        overall_score=overall_score,
    )

    status = "completed_with_warnings" if issues else "completed"

    return DataQualityReport(
        source_file_id=source_file_id if source_file_id is not None else 0,
        representation_id=representation_id,
        filename=filename if filename is not None else "in_memory_dataset",
        source_format=source_format if source_format is not None else "unknown",
        status=status,
        metrics=metrics,
        column_profiles=column_profiles,
        issues=issues,
        recommendations=recommendations,
        analysis_metadata={
            "engine": "UDIP Unified Data Quality Engine",
            "engine_version": "1.0",
            "engines_executed": [
                "missing_value_analysis",
                "duplicate_detection",
                "statistical_profiling",
                "outlier_detection",
            ] + (["schema_validation"] if schema_result is not None else []),
            "schema_validation_performed": schema_result is not None,
            "schema_valid": (
                schema_result.get("is_valid")
                if schema_result is not None else None
            ),
            "outlier_count": outlier_count,
            "analyzed_numeric_values": analyzed_values,
            "anomaly_percentage": round(anomaly_percentage, 2),
            "scoring_weights": {
                "completeness": 0.35,
                "uniqueness": 0.25,
                "validity": 0.25,
                "anomaly_score": 0.15,
            },
            "statistical_dataset_profile": _json_safe(
                statistical_result.get("dataset", {})
            ),
            "statistical_column_profiles": _json_safe(
                statistical_result.get("column_profiles", [])
            ),
            "statistical_profiling_version": statistical_result.get(
                "profiling_version"
            ),
        },
    )
