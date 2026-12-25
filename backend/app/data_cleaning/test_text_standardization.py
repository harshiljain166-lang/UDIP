import pandas as pd

from app.data_cleaning.text_standardization import (
    standardize_text,
    apply_text_standardization,
)
from app.data_cleaning.text_standardization_service import (
    standardize_dataframe_text,
)
from app.data_cleaning.models import CleaningConfiguration


def run_tests():

    # 1. Trim whitespace
    assert standardize_text("  Delhi  ") == "Delhi"
    print("PASS: Leading and trailing whitespace removal")

    # 2. Normalize multiple spaces
    assert standardize_text("New    Delhi") == "New Delhi"
    print("PASS: Multiple-space normalization")

    # 3. Lowercase
    assert standardize_text(
        "HELLO WORLD", case_normalization="lower"
    ) == "hello world"
    print("PASS: Lowercase normalization")

    # 4. Uppercase
    assert standardize_text(
        "hello world", case_normalization="upper"
    ) == "HELLO WORLD"
    print("PASS: Uppercase normalization")

    # 5. Title case
    assert standardize_text(
        "new delhi", case_normalization="title"
    ) == "New Delhi"
    print("PASS: Title-case normalization")

    # 6. Remove punctuation
    assert standardize_text(
        "Hello, World!", remove_punctuation=True
    ) == "Hello World"
    print("PASS: Punctuation removal")

    # 7. Remove special characters
    assert standardize_text(
        "Hello@123#World", remove_special_characters=True
    ) == "Hello123World"
    print("PASS: Special-character removal")

    # 8. Unicode normalization
    assert standardize_text("cafe\u0301") == "café"
    print("PASS: Unicode normalization")

    # 9. Custom replacements
    assert standardize_text(
        "BOM", replacements={"BOM": "Bhopal"}
    ) == "Bhopal"
    print("PASS: Custom text replacements")

    # 10. Null preservation
    assert pd.isna(standardize_text(None))
    print("PASS: Null-value preservation")

    # 11. Non-string preservation
    assert standardize_text(12345) == 12345
    print("PASS: Non-string value preservation")

    # 12. DataFrame whitespace standardization
    df = pd.DataFrame({"city": [" Delhi ", " Bhopal "]})
    result = apply_text_standardization(df)
    assert result["dataframe"]["city"].tolist() == [
        "Delhi", "Bhopal"
    ]
    print("PASS: DataFrame whitespace standardization")

    # 13. Selected-column standardization
    df = pd.DataFrame({
        "city": [" DELHI "],
        "state": [" MADHYA PRADESH "],
    })
    result = apply_text_standardization(
        df,
        selected_columns=["city"],
        case_normalization="lower",
    )
    assert result["dataframe"]["city"].iloc[0] == "delhi"
    assert result["dataframe"]["state"].iloc[0] == " MADHYA PRADESH "
    print("PASS: Selected-column standardization")

    # 14. Multiple text columns
    df = pd.DataFrame({
        "city": [" DELHI "],
        "state": [" MADHYA PRADESH "],
    })
    result = apply_text_standardization(
        df, case_normalization="lower"
    )
    assert result["dataframe"]["city"].iloc[0] == "delhi"
    assert result["dataframe"]["state"].iloc[0] == "madhya pradesh"
    print("PASS: Multiple-column standardization")

    # 15. Nulls inside DataFrame
    df = pd.DataFrame({"city": [" Delhi ", None]})
    result = apply_text_standardization(df)
    assert pd.isna(result["dataframe"]["city"].iloc[1])
    print("PASS: DataFrame null preservation")

    # 16. Non-text column skipped
    df = pd.DataFrame({"age": [20, 30]})
    result = apply_text_standardization(df)
    assert len(result["operations"]) == 0
    print("PASS: Non-text column skipping")

    # 17. Invalid column validation
    try:
        apply_text_standardization(
            pd.DataFrame({"city": ["Delhi"]}),
            selected_columns=["unknown"],
        )
        raise AssertionError("Invalid column was accepted")
    except ValueError:
        print("PASS: Invalid column validation")

    # 18. Empty selected columns
    try:
        apply_text_standardization(
            pd.DataFrame({"city": ["Delhi"]}),
            selected_columns=[],
        )
        raise AssertionError("Empty selection was accepted")
    except ValueError:
        print("PASS: Empty selected-column validation")

    # 19. Invalid case normalization
    try:
        apply_text_standardization(
            pd.DataFrame({"city": ["Delhi"]}),
            case_normalization="invalid",
        )
        raise AssertionError("Invalid case mode was accepted")
    except ValueError:
        print("PASS: Case-normalization validation")

    # 20. Original DataFrame preserved
    df = pd.DataFrame({"city": [" DELHI "]})
    original = df.copy(deep=True)
    apply_text_standardization(df, case_normalization="lower")
    pd.testing.assert_frame_equal(df, original)
    print("PASS: Original DataFrame preservation")

    # 21. Operation metadata
    df = pd.DataFrame({"city": [" Delhi ", "Bhopal"]})
    result = apply_text_standardization(df)
    assert result["operations"][0]["status"] == "completed"
    assert result["operations"][0]["changed_values"] == 1
    print("PASS: Standardization operation metadata")

    # 22. Summary statistics
    assert result["summary"]["columns_processed"] == 1
    assert result["summary"]["total_values_changed"] == 1
    print("PASS: Standardization summary statistics")

    # 23. Cleaning service integration
    configuration = CleaningConfiguration(
        trim_whitespace=True,
        case_normalization="lower",
    )
    df = pd.DataFrame({"city": [" DELHI "]})
    result = standardize_dataframe_text(df, configuration)
    assert result["dataframe"]["city"].iloc[0] == "delhi"
    print("PASS: Cleaning configuration service")

    # 24. Custom replacements through service
    configuration = CleaningConfiguration(
        options={"text_replacements": {"BOM": "Bhopal"}}
    )
    df = pd.DataFrame({"city": ["BOM"]})
    result = standardize_dataframe_text(df, configuration)
    assert result["dataframe"]["city"].iloc[0] == "Bhopal"
    print("PASS: Service custom replacements")

    print("\nALL STEP 10E TESTS PASSED")


if __name__ == "__main__":
    run_tests()
