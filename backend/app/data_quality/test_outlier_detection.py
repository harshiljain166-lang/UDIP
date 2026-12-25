import json

import numpy as np
import pandas as pd

from app.data_quality.outlier_detection import (
    detect_outliers,
    detect_dataframe_outliers,
)


def check(condition, message):
    if not condition:
        raise AssertionError(message)
    print(f"PASS: {message}")


def run_tests():
    print("Running Step 9F Outlier Detection Tests...\n")

    # IQR detection
    series = pd.Series(
        [10, 11, 12, 10, 13, 11, 12, 100],
        name="amount",
    )

    result = detect_outliers(series, method="iqr")

    check(result["method"] == "iqr", "IQR method selection")
    check(result["outlier_count"] == 1, "IQR outlier count")
    check(result["outlier_values"] == [100], "IQR outlier value")
    check(result["outlier_positions"] == [7], "IQR positional detection")
    check(result["lower_bound"] is not None, "IQR lower boundary")
    check(result["upper_bound"] is not None, "IQR upper boundary")
    check(
        result["outlier_percentage"] > 0,
        "IQR outlier percentage",
    )

    # Z-score detection
    z_series = pd.Series(
        [10, 11, 10, 12, 11, 10, 12, 11, 100],
        name="score",
    )

    z_result = detect_outliers(
        z_series,
        method="zscore",
        z_threshold=2.0,
    )

    check(z_result["method"] == "zscore", "Z-score method selection")
    check(z_result["outlier_count"] == 1, "Z-score outlier count")
    check(z_result["outlier_values"] == [100], "Z-score outlier value")
    check(
        z_result["standard_deviation"] > 0,
        "Z-score standard deviation",
    )

    # Both methods
    both_result = detect_outliers(
        z_series,
        method="both",
        z_threshold=2.0,
    )

    check("iqr" in both_result, "Combined IQR result")
    check("zscore" in both_result, "Combined Z-score result")
    check(
        both_result["outlier_count"] >= 1,
        "Combined outlier detection",
    )

    # Missing values
    missing_series = pd.Series(
        [10, 11, None, 12, 10, 100, np.nan],
        name="missing_amount",
    )

    missing_result = detect_outliers(missing_series)

    check(
        missing_result["missing_count"] == 2,
        "Missing-value count",
    )
    check(
        missing_result["valid_count"] == 5,
        "Valid numeric count",
    )

    # Constant column
    constant = pd.Series([5, 5, 5, 5], name="constant")

    constant_result = detect_outliers(
        constant,
        method="zscore",
    )

    check(
        constant_result["outlier_count"] == 0,
        "Constant column handling",
    )
    check(
        constant_result["status"] == "constant_column",
        "Constant column status",
    )

    # Empty and all-missing columns
    empty = pd.Series([], dtype="float64", name="empty")
    empty_result = detect_outliers(empty)

    check(
        empty_result["outlier_count"] == 0,
        "Empty column handling",
    )
    check(
        empty_result["status"] == "no_valid_numeric_values",
        "Empty column status",
    )

    all_missing = pd.Series(
        [None, np.nan, None],
        dtype="float64",
        name="all_missing",
    )

    all_missing_result = detect_outliers(all_missing)

    check(
        all_missing_result["valid_count"] == 0,
        "All-missing column handling",
    )

    # Small dataset
    small = pd.Series([1, 100], name="small")

    small_result = detect_outliers(small, method="iqr")

    check(
        small_result["outlier_count"] == 0,
        "Small dataset handling",
    )

    # Configurable IQR threshold
    threshold_series = pd.Series(
        [10, 11, 12, 13, 14, 15, 16, 30],
        name="threshold_test",
    )

    strict_result = detect_outliers(
        threshold_series,
        method="iqr",
        threshold=0.5,
    )

    check(
        strict_result["threshold"] == 0.5,
        "Configurable IQR threshold",
    )

    # DataFrame profiling
    dataframe = pd.DataFrame({
        "amount": [10, 11, 12, 10, 13, 11, 12, 100],
        "score": [1, 2, 3, 2, 3, 2, 1, 50],
        "category": ["A", "B", "A", "B", "A", "B", "A", "B"],
        "active": [True, False, True, False, True, False, True, False],
    })

    dataframe_result = detect_dataframe_outliers(
        dataframe,
        method="iqr",
    )

    check(
        dataframe_result["success"],
        "DataFrame detection success",
    )
    check(
        dataframe_result["dataset"]["analyzed_columns"] == 2,
        "Numeric column selection",
    )
    check(
        len(dataframe_result["column_profiles"]) == 2,
        "DataFrame column profiles",
    )
    check(
        dataframe_result["dataset"]["columns_with_outliers"] >= 1,
        "DataFrame columns with outliers",
    )

    # Selected columns
    selected_result = detect_dataframe_outliers(
        dataframe,
        columns=["amount"],
    )

    check(
        selected_result["dataset"]["analyzed_columns"] == 1,
        "Selected column analysis",
    )

    # Invalid selected column
    invalid_column_detected = False

    try:
        detect_dataframe_outliers(
            dataframe,
            columns=["unknown"],
        )
    except ValueError:
        invalid_column_detected = True

    check(
        invalid_column_detected,
        "Invalid column detection",
    )

    # Invalid method
    invalid_method_detected = False

    try:
        detect_outliers(series, method="invalid")
    except ValueError:
        invalid_method_detected = True

    check(
        invalid_method_detected,
        "Invalid method validation",
    )

    # Invalid thresholds
    invalid_threshold_detected = False

    try:
        detect_outliers(series, threshold=0)
    except ValueError:
        invalid_threshold_detected = True

    check(
        invalid_threshold_detected,
        "Invalid threshold validation",
    )

    # Sample limit
    large_series = pd.Series(
        [1] * 20 + [100, 200, 300],
        name="large",
    )

    limited_result = detect_outliers(
        large_series,
        method="iqr",
        sample_limit=2,
    )

    check(
        len(limited_result["outlier_positions"]) <= 2,
        "Outlier sample limit",
    )

    # Original data must remain unchanged
    original = series.copy(deep=True)
    detect_outliers(series, method="both")

    check(
        series.equals(original),
        "Original data remains unchanged",
    )

    # JSON serialization
    serialized = json.dumps(
        dataframe_result,
        allow_nan=False,
    )

    check(
        isinstance(serialized, str),
        "JSON serialization",
    )

    print("\nALL STEP 9F TESTS PASSED")


if __name__ == "__main__":
    try:
        run_tests()
    except Exception as error:
        print("\nTESTS FAILED.")
        raise
