import pandas as pd

from app.data_cleaning.models import CleaningConfiguration
from app.data_cleaning.missing_value_treatment import (
    analyze_missing_values_before_after,
    apply_missing_value_treatment,
)
from app.data_cleaning.missing_value_service import treat_missing_values


def run_tests():
    dataframe = pd.DataFrame({
        "age": [20, None, 30, 40],
        "salary": [1000, 2000, None, 4000],
        "city": ["Delhi", "", "Bhopal", "Delhi"],
    })

    original = dataframe.copy(deep=True)

    # 1. Missing value detection
    stats = analyze_missing_values_before_after(dataframe)
    assert stats["missing_cells"] == 3
    print("PASS: Missing value detection")

    # 2. Mean imputation
    result = apply_missing_value_treatment(
        dataframe, strategy="fill_mean"
    )
    cleaned = result["dataframe"]
    assert cleaned["age"].iloc[1] == 30
    assert cleaned["salary"].iloc[2] == 2333.3333333333335
    print("PASS: Mean imputation")

    # 3. Median imputation
    result = apply_missing_value_treatment(
        dataframe, strategy="fill_median"
    )
    assert result["dataframe"]["age"].iloc[1] == 30
    assert result["dataframe"]["salary"].iloc[2] == 2000
    print("PASS: Median imputation")

    # 4. Mode imputation
    result = apply_missing_value_treatment(
        dataframe, strategy="fill_mode"
    )
    assert result["dataframe"]["city"].iloc[1] == "Delhi"
    print("PASS: Mode imputation")

    # 5. Constant imputation
    result = apply_missing_value_treatment(
        dataframe,
        strategy="fill_constant",
        fill_value=0,
    )
    assert result["dataframe"]["age"].iloc[1] == 0
    assert result["dataframe"]["city"].iloc[1] == 0
    print("PASS: Constant-value imputation")

    # 6. Drop rows
    result = apply_missing_value_treatment(
        dataframe, strategy="drop_rows"
    )
    assert len(result["dataframe"]) == 2
    print("PASS: Missing-row removal")

    # 7. Selected column treatment
    result = apply_missing_value_treatment(
        dataframe,
        strategy="fill_constant",
        selected_columns=["age"],
        fill_value=99,
    )
    assert result["dataframe"]["age"].iloc[1] == 99
    assert result["dataframe"]["salary"].isna().sum() == 1
    print("PASS: Selected-column treatment")

    # 8. Whitespace-only detection
    whitespace_df = pd.DataFrame({
        "name": ["A", "   ", "B"],
    })
    result = analyze_missing_values_before_after(whitespace_df)
    assert result["missing_cells"] == 1
    print("PASS: Whitespace-only missing detection")

    # 9. Empty string detection
    empty_df = pd.DataFrame({
        "name": ["A", "", "B"],
    })
    result = analyze_missing_values_before_after(empty_df)
    assert result["missing_cells"] == 1
    print("PASS: Empty-string missing detection")

    # 10. Original DataFrame preservation
    pd.testing.assert_frame_equal(dataframe, original)
    print("PASS: Original DataFrame remains unchanged")

    # 11. No missing values
    clean_df = pd.DataFrame({"age": [10, 20, 30]})
    result = apply_missing_value_treatment(
        clean_df, strategy="fill_mean"
    )
    assert result["operation"].status == "skipped"
    print("PASS: No-missing-values handling")

    # 12. Unsupported strategy
    try:
        apply_missing_value_treatment(
            dataframe, strategy="unsupported"
        )
        raise AssertionError("Unsupported strategy accepted")
    except ValueError:
        print("PASS: Unsupported strategy validation")

    # 13. Unknown column
    try:
        apply_missing_value_treatment(
            dataframe,
            strategy="fill_mean",
            selected_columns=["unknown"],
        )
        raise AssertionError("Unknown column accepted")
    except ValueError:
        print("PASS: Unknown column validation")

    # 14. All-missing numeric column
    all_missing_df = pd.DataFrame({
        "age": [None, None, None],
    })
    result = apply_missing_value_treatment(
        all_missing_df, strategy="fill_mean"
    )
    assert result["summary"]["remaining_missing_values"] == 3
    assert len(result["issues"]) == 1
    print("PASS: All-missing column handling")

    # 15. Service integration
    config = CleaningConfiguration(
        missing_value_strategy="fill_constant",
        fill_constant="Unknown",
        selected_columns=["city"],
    )
    result = treat_missing_values(dataframe, config)
    assert result["dataframe"]["city"].iloc[1] == "Unknown"
    print("PASS: Cleaning configuration service")

    # 16. JSON serialization of operation
    serialized = result["operation"].model_dump_json()
    assert "missing_value_treatment" in serialized
    print("PASS: Cleaning operation serialization")

    # 17. Before-and-after statistics
    assert result["summary"]["before"]["missing_cells"] == 1
    assert result["summary"]["after"]["missing_cells"] == 0
    print("PASS: Before-and-after statistics")

    # 18. Row removal statistics
    result = apply_missing_value_treatment(
        dataframe, strategy="drop_rows"
    )
    assert result["summary"]["rows_removed"] == 2
    print("PASS: Row removal statistics")

    print("\nALL STEP 10B TESTS PASSED")


if __name__ == "__main__":
    run_tests()
