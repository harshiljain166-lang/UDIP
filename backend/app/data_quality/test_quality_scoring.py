import json

import pandas as pd

from app.data_quality.quality_service import generate_quality_report


def check(condition, message):
    if not condition:
        raise AssertionError(message)
    print(f"PASS: {message}")


def run_tests():
    df = pd.DataFrame({
        "age": [20, 25, 30, 35, 100],
        "city": ["A", "B", "A", None, "C"],
        "salary": [20000, 25000, 30000, 35000, 40000],
    })

    original = df.copy(deep=True)

    report = generate_quality_report(
        df,
        source_file_id=3,
        representation_id="test-representation-001",
        filename="quality_test.csv",
        source_format="csv",
    )

    check(report.status in {"completed", "completed_with_warnings"},
          "Unified report generation")

    check(report.metrics.total_rows == 5,
          "Total row count")

    check(report.metrics.total_columns == 3,
          "Total column count")

    check(report.metrics.total_cells == 15,
          "Total cell count")

    check(report.metrics.missing_cells >= 1,
          "Missing-value integration")

    check(report.metrics.duplicate_rows == 0,
          "Duplicate detection integration")

    check(0 <= report.metrics.overall_score <= 100,
          "Overall score range")

    check(0 <= report.metrics.completeness_percentage <= 100,
          "Completeness score range")

    check(0 <= report.metrics.uniqueness_percentage <= 100,
          "Uniqueness score range")

    check(0 <= report.metrics.validity_percentage <= 100,
          "Validity score range")

    check(len(report.column_profiles) == 3,
          "Column quality profiles")

    check(len(report.issues) >= 1,
          "Quality issue aggregation")

    check(isinstance(report.recommendations, list),
          "Recommendation generation")

    check(report.source_file_id == 3,
          "Source metadata preservation")

    # Schema validation integration
    schema = {
        "age": {"type": "integer", "required": True},
        "city": {"type": "string", "required": True},
        "salary": {"type": "integer", "required": True},
    }

    schema_report = generate_quality_report(
        df,
        expected_schema=schema,
    )

    check(
        schema_report.analysis_metadata["schema_validation_performed"],
        "Schema validation integration",
    )

    check(
        schema_report.analysis_metadata["schema_valid"] is False,
        "Invalid schema correctly detected",
    )

    # Empty dataset
    empty_df = pd.DataFrame({
        "name": pd.Series(dtype="object"),
        "age": pd.Series(dtype="int64"),
    })

    empty_report = generate_quality_report(empty_df)

    check(empty_report.metrics.total_rows == 0,
          "Empty dataset handling")

    check(0 <= empty_report.metrics.overall_score <= 100,
          "Empty dataset scoring")

    # Duplicate dataset
    duplicate_df = pd.DataFrame({
        "id": [1, 2, 2, 3],
        "name": ["A", "B", "B", "C"],
    })

    duplicate_report = generate_quality_report(duplicate_df)

    check(duplicate_report.metrics.duplicate_rows == 1,
          "Duplicate rows reflected in unified report")

    # JSON serialization
    serialized = report.model_dump(mode="json")
    json.dumps(serialized)

    check("metrics" in serialized and "issues" in serialized,
          "Report JSON serialization")

    # Ensure no engine modified the input DataFrame
    pd.testing.assert_frame_equal(df, original)

    check(True, "Original DataFrame remains unchanged")

    print("\nALL STEP 9G TESTS PASSED")


if __name__ == "__main__":
    run_tests()
