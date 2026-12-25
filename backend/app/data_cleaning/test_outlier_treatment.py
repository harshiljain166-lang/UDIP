import pandas as pd

from app.data_cleaning.outlier_treatment import (
    detect_outliers,
    apply_outlier_treatment,
)
from app.data_cleaning.outlier_service import treat_outliers
from app.data_cleaning.models import CleaningConfiguration


def run_tests():

    # 1. IQR detection
    df = pd.DataFrame({"salary": [10, 11, 12, 13, 100]})
    result = detect_outliers(df, method="iqr")
    assert result["column_counts"]["salary"] == 1
    print("PASS: IQR outlier detection")

    # 2. Z-score detection
    df = pd.DataFrame({"salary": [10, 10, 10, 10, 100]})
    result = detect_outliers(
        df, method="zscore", zscore_threshold=1.5
    )
    assert result["column_counts"]["salary"] == 1
    print("PASS: Z-score outlier detection")

    # 3. Total outlier cells
    assert result["total_outlier_cells"] == 1
    print("PASS: Total outlier cell count")

    # 4. Affected row count
    assert result["affected_rows"] == 1
    print("PASS: Affected row count")

    # 5. Multiple-column detection
    df = pd.DataFrame({
        "salary": [10, 11, 12, 13, 100],
        "age": [20, 21, 22, 23, 24],
    })
    result = detect_outliers(df)
    assert result["column_counts"]["salary"] == 1
    print("PASS: Multiple-column detection")

    # 6. Selected-column detection
    df = pd.DataFrame({
        "salary": [10, 11, 12, 13, 100],
        "age": [20, 21, 22, 23, 100],
    })
    result = detect_outliers(df, selected_columns=["salary"])
    assert "age" not in result["column_counts"]
    assert result["affected_rows"] == 1
    print("PASS: Selected-column detection")

    # 7. Detection without treatment
    df = pd.DataFrame({"value": [10, 11, 12, 13, 100]})
    result = apply_outlier_treatment(df, treatment="none")
    assert len(result["dataframe"]) == 5
    assert result["summary"]["outliers_detected"] == 1
    print("PASS: Detection-only treatment")

    # 8. Remove outlier rows
    result = apply_outlier_treatment(df, treatment="remove")
    assert len(result["dataframe"]) == 4
    assert result["summary"]["rows_removed"] == 1
    print("PASS: Outlier row removal")

    # 9. Cap outlier values
    result = apply_outlier_treatment(df, treatment="cap")
    assert result["dataframe"]["value"].max() == 16
    assert len(result["dataframe"]) == 5
    print("PASS: Outlier capping")

    # 10. Z-score removal
    df = pd.DataFrame({"value": [10, 10, 10, 10, 100]})
    result = apply_outlier_treatment(
        df,
        treatment="remove",
        method="zscore",
        zscore_threshold=1.5,
    )
    assert len(result["dataframe"]) == 4
    print("PASS: Z-score-based removal")

    # 11. Z-score capping
    result = apply_outlier_treatment(
        df,
        treatment="cap",
        method="zscore",
        zscore_threshold=1.5,
    )
    assert result["dataframe"]["value"].max() < 100
    print("PASS: Z-score-based capping")

    # 12. Multiple outlier rows
    df = pd.DataFrame({
        "value": [10, 10, 10, 10, 10, 10, 10, 10, 10, 200]
    })
    result = apply_outlier_treatment(
        df, treatment="remove", method="iqr"
    )
    assert len(result["dataframe"]) == 9
    print("PASS: Multiple outlier row handling")

    # 13. Missing-value preservation
    df = pd.DataFrame({"value": [10, 11, None, 13, 100]})
    result = apply_outlier_treatment(df, treatment="cap")
    assert pd.isna(result["dataframe"]["value"].iloc[2])
    print("PASS: Missing-value preservation")

    # 14. Non-numeric column skipped
    df = pd.DataFrame({
        "value": [10, 11, 12, 13, 100],
        "city": ["A", "B", "C", "D", "E"],
    })
    result = detect_outliers(df)
    assert "city" not in result["column_counts"]
    print("PASS: Non-numeric column skipping")

    # 15. Non-numeric selected column
    result = detect_outliers(df, selected_columns=["city"])
    assert len(result["column_masks"]) == 0
    assert len(result["issues"]) == 1
    print("PASS: Non-numeric selected-column handling")

    # 16. No outliers
    df = pd.DataFrame({"value": [10, 11, 12, 13, 14]})
    result = detect_outliers(df)
    assert result["total_outlier_cells"] == 0
    print("PASS: Dataset without outliers")

    # 17. Constant column
    df = pd.DataFrame({"value": [10, 10, 10, 10, 10]})
    result = detect_outliers(df, method="zscore")
    assert result["total_outlier_cells"] == 0
    print("PASS: Constant-column handling")

    # 18. Invalid method
    try:
        detect_outliers(
            pd.DataFrame({"value": [1, 2]}), method="invalid"
        )
        raise AssertionError("Invalid method accepted")
    except ValueError:
        print("PASS: Detection-method validation")

    # 19. Invalid treatment
    try:
        apply_outlier_treatment(
            pd.DataFrame({"value": [1, 2]}), treatment="invalid"
        )
        raise AssertionError("Invalid treatment accepted")
    except ValueError:
        print("PASS: Treatment validation")

    # 20. Invalid selected column
    try:
        detect_outliers(
            pd.DataFrame({"value": [1, 2]}),
            selected_columns=["unknown"],
        )
        raise AssertionError("Invalid column accepted")
    except ValueError:
        print("PASS: Selected-column validation")

    # 21. Invalid threshold
    try:
        detect_outliers(
            pd.DataFrame({"value": [1, 2]}),
            iqr_multiplier=0,
        )
        raise AssertionError("Invalid threshold accepted")
    except ValueError:
        print("PASS: Threshold validation")

    # 22. Original DataFrame preservation
    df = pd.DataFrame({"value": [10, 11, 12, 13, 100]})
    original = df.copy(deep=True)
    apply_outlier_treatment(df, treatment="remove")
    pd.testing.assert_frame_equal(df, original)
    print("PASS: Original DataFrame preservation")

    # 23. Operation metadata and issue reporting
    result = apply_outlier_treatment(
        pd.DataFrame({"value": [10, 11, 12, 13, 100]}),
        treatment="remove",
    )
    assert result["operation"]["status"] == "completed"
    assert result["operation"]["affected_rows"] == 1
    assert any(
        issue["code"] == "OUTLIERS_DETECTED"
        for issue in result["issues"]
    )
    print("PASS: Operation metadata and issue reporting")

    # 24. Cleaning service integration
    configuration = CleaningConfiguration(
        outlier_strategy="remove",
        options={"outlier_method": "iqr"},
    )
    df = pd.DataFrame({"value": [10, 11, 12, 13, 100]})
    result = treat_outliers(df, configuration)
    assert len(result["dataframe"]) == 4
    print("PASS: Cleaning configuration service")

    print("\nALL STEP 10F TESTS PASSED")


if __name__ == "__main__":
    run_tests()
