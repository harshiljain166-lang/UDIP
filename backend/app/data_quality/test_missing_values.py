import pandas as pd

from app.data_quality.missing_values import (
    analyze_missing_values,
    is_missing_value,
)


def run_tests():
    assert is_missing_value(None)
    assert is_missing_value(float("nan"))
    assert is_missing_value("")
    assert is_missing_value("   ")
    assert not is_missing_value("UDIP")
    assert not is_missing_value(0)
    print("PASS: Standard missing-value detection")

    dataframe = pd.DataFrame({
        "name": ["Amit", "Riya", None, "John", "Sara"],
        "age": [22, None, 25, 30, None],
        "city": ["Delhi", "Bhopal", "Indore", "Pune", "Mumbai"],
    })

    result = analyze_missing_values(dataframe)

    assert result["total_rows"] == 5
    assert result["total_columns"] == 3
    assert result["total_cells"] == 15
    assert result["missing_cells"] == 3
    assert result["completeness_percentage"] == 80.0
    print("PASS: Dataset-level missing-value metrics")

    profiles = {
        profile.column_name: profile
        for profile in result["column_profiles"]
    }

    assert profiles["name"].missing_count == 1
    assert profiles["age"].missing_count == 2
    assert profiles["city"].missing_count == 0
    assert profiles["age"].missing_percentage == 40.0
    print("PASS: Column-level missing-value analysis")

    assert len(result["issues"]) == 2
    assert profiles["city"].null_values_detected is False
    print("PASS: Missing-value issue generation")

    critical_data = pd.DataFrame({
        "email": [None, None, None, "test@example.com"]
    })

    critical_result = analyze_missing_values(critical_data)

    assert critical_result["issues"][0].severity == "critical"
    print("PASS: Critical missing-value detection")

    warning_data = pd.DataFrame({
        "age": [20, 25, 30, None, 40, 45, 50, 55, 60, 65]
    })

    warning_result = analyze_missing_values(warning_data)

    assert warning_result["issues"][0].severity == "warning"
    print("PASS: Warning threshold detection")

    empty_data = pd.DataFrame(columns=["name", "age"])

    empty_result = analyze_missing_values(empty_data)

    assert empty_result["total_rows"] == 0
    assert empty_result["missing_cells"] == 0
    assert empty_result["completeness_percentage"] is None
    print("PASS: Empty dataset handling")

    no_missing_data = pd.DataFrame({
        "id": [1, 2, 3],
        "name": ["A", "B", "C"],
    })

    clean_result = analyze_missing_values(no_missing_data)

    assert clean_result["missing_cells"] == 0
    assert clean_result["issues"] == []
    assert clean_result["completeness_percentage"] == 100.0
    print("PASS: Complete dataset handling")

    whitespace_data = pd.DataFrame({
        "name": ["Amit", " ", "Riya", "", "John"]
    })

    whitespace_result = analyze_missing_values(whitespace_data)

    assert whitespace_result["missing_cells"] == 2
    print("PASS: Empty and whitespace-only string detection")

    try:
        analyze_missing_values(
            dataframe,
            warning_threshold=80,
            critical_threshold=50,
        )
        raise AssertionError("Invalid thresholds were accepted.")
    except ValueError:
        print("PASS: Threshold validation")

    print("\nALL STEP 9B TESTS PASSED")


if __name__ == "__main__":
    run_tests()
