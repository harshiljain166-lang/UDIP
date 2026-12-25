import pandas as pd

from app.data_cleaning.type_conversion import apply_type_conversions
from app.data_cleaning.type_conversion_service import convert_data_types
from app.data_cleaning.models import CleaningConfiguration


def run_tests():

    # 1. Integer conversion
    df = pd.DataFrame({"age": ["20", "30", "40"]})
    result = apply_type_conversions(df, {"age": "integer"})
    assert str(result["dataframe"]["age"].dtype) == "Int64"
    assert result["dataframe"]["age"].tolist() == [20, 30, 40]
    print("PASS: Integer conversion")

    # 2. Float conversion
    df = pd.DataFrame({"salary": ["1000.5", "2000.5"]})
    result = apply_type_conversions(df, {"salary": "float"})
    assert result["dataframe"]["salary"].iloc[0] == 1000.5
    print("PASS: Float conversion")

    # 3. Numeric conversion
    df = pd.DataFrame({"amount": ["100", "200"]})
    result = apply_type_conversions(df, {"amount": "numeric"})
    assert result["dataframe"]["amount"].iloc[1] == 200
    print("PASS: Numeric conversion")

    # 4. String conversion
    df = pd.DataFrame({"id": [1, 2, 3]})
    result = apply_type_conversions(df, {"id": "string"})
    assert str(result["dataframe"]["id"].dtype) == "string"
    print("PASS: String conversion")

    # 5. Boolean conversion
    df = pd.DataFrame({"active": ["yes", "no", "true", "false"]})
    result = apply_type_conversions(df, {"active": "boolean"})
    assert result["dataframe"]["active"].tolist() == [
        True, False, True, False
    ]
    print("PASS: Boolean conversion")

    # 6. Custom boolean values
    df = pd.DataFrame({"active": ["enabled", "disabled"]})
    result = apply_type_conversions(
        df,
        {"active": {
            "target": "boolean",
            "true_values": ["enabled"],
            "false_values": ["disabled"],
        }},
    )
    assert result["dataframe"]["active"].tolist() == [True, False]
    print("PASS: Custom boolean values")

    # 7. Datetime conversion
    df = pd.DataFrame({"date": ["2026-01-10", "2026-02-15"]})
    result = apply_type_conversions(df, {"date": "datetime"})
    assert pd.api.types.is_datetime64_any_dtype(
        result["dataframe"]["date"]
    )
    print("PASS: Datetime conversion")

    # 8. Custom datetime format
    df = pd.DataFrame({"date": ["10-01-2026", "15-02-2026"]})
    result = apply_type_conversions(
        df,
        {"date": {"target": "datetime", "format": "%d-%m-%Y"}},
    )
    assert result["dataframe"]["date"].iloc[0].day == 10
    print("PASS: Custom datetime format")

    # 9. Invalid numeric values with coerce
    df = pd.DataFrame({"age": ["20", "invalid", "30"]})
    result = apply_type_conversions(df, {"age": "integer"})
    assert pd.isna(result["dataframe"]["age"].iloc[1])
    assert result["summary"]["total_invalid_values"] == 1
    print("PASS: Invalid values - coerce")

    # 10. Invalid values with raise
    try:
        apply_type_conversions(
            df, {"age": "integer"}, errors="raise"
        )
        raise AssertionError("Invalid value was accepted")
    except ValueError:
        print("PASS: Invalid values - raise")

    # 11. Invalid values with ignore
    result = apply_type_conversions(
        df, {"age": "integer"}, errors="ignore"
    )
    assert result["dataframe"]["age"].iloc[1] == "invalid"
    print("PASS: Invalid values - ignore")

    # 12. Invalid boolean values
    df = pd.DataFrame({"active": ["yes", "maybe", "no"]})
    result = apply_type_conversions(df, {"active": "boolean"})
    assert pd.isna(result["dataframe"]["active"].iloc[1])
    assert result["summary"]["total_invalid_values"] == 1
    print("PASS: Invalid boolean handling")

    # 13. Invalid datetime values
    df = pd.DataFrame({"date": ["2026-01-01", "not-a-date"]})
    result = apply_type_conversions(df, {"date": "datetime"})
    assert pd.isna(result["dataframe"]["date"].iloc[1])
    print("PASS: Invalid datetime handling")

    # 14. Multiple column conversions
    df = pd.DataFrame({
        "age": ["20", "30"],
        "salary": ["1000.5", "2000.5"],
        "name": [1, 2],
    })
    result = apply_type_conversions(
        df,
        {"age": "integer", "salary": "float", "name": "string"},
    )
    assert result["summary"]["columns_processed"] == 3
    print("PASS: Multiple column conversion")

    # 15. Missing values preserved
    df = pd.DataFrame({"age": ["20", None, "30"]})
    result = apply_type_conversions(df, {"age": "integer"})
    assert pd.isna(result["dataframe"]["age"].iloc[1])
    print("PASS: Missing-value preservation")

    # 16. Missing column validation
    try:
        apply_type_conversions(
            pd.DataFrame({"age": [20]}),
            {"salary": "float"},
        )
        raise AssertionError("Missing column was accepted")
    except ValueError:
        print("PASS: Missing column validation")

    # 17. Unsupported type validation
    try:
        apply_type_conversions(
            pd.DataFrame({"age": [20]}),
            {"age": "unknown"},
        )
        raise AssertionError("Unsupported type was accepted")
    except ValueError:
        print("PASS: Unsupported type validation")

    # 18. Invalid error mode
    try:
        apply_type_conversions(
            pd.DataFrame({"age": [20]}),
            {"age": "integer"},
            errors="invalid",
        )
        raise AssertionError("Invalid error mode was accepted")
    except ValueError:
        print("PASS: Error-mode validation")

    # 19. Original DataFrame preserved
    df = pd.DataFrame({"age": ["20", "30"]})
    original = df.copy(deep=True)
    apply_type_conversions(df, {"age": "integer"})
    pd.testing.assert_frame_equal(df, original)
    print("PASS: Original DataFrame preservation")

    # 20. Operation metadata
    df = pd.DataFrame({"age": ["20", "30"]})
    result = apply_type_conversions(df, {"age": "integer"})
    assert result["operations"][0]["status"] == "completed"
    assert result["operations"][0]["converted_values"] == 2
    print("PASS: Conversion operation metadata")

    # 21. Conversion issue reporting
    df = pd.DataFrame({"age": ["20", "bad"]})
    result = apply_type_conversions(df, {"age": "integer"})
    assert len(result["issues"]) == 1
    print("PASS: Conversion issue reporting")

    # 22. Cleaning service integration
    configuration = CleaningConfiguration(
        type_conversions={"age": "integer"}
    )
    df = pd.DataFrame({"age": ["20", "30"]})
    result = convert_data_types(df, configuration)
    assert result["dataframe"]["age"].tolist() == [20, 30]
    print("PASS: Cleaning configuration service")

    # 23. Service error-mode configuration
    configuration = CleaningConfiguration(
        type_conversions={"age": "integer"},
        options={"conversion_errors": "ignore"},
    )
    df = pd.DataFrame({"age": ["20", "bad"]})
    result = convert_data_types(df, configuration)
    assert result["dataframe"]["age"].iloc[1] == "bad"
    print("PASS: Service error-mode configuration")

    # 24. Empty conversion configuration
    df = pd.DataFrame({"age": [20, 30]})
    result = apply_type_conversions(df, {})
    assert result["summary"]["columns_processed"] == 0
    print("PASS: Empty conversion configuration")

    print("\nALL STEP 10D TESTS PASSED")


if __name__ == "__main__":
    run_tests()
