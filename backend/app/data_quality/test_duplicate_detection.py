import pandas as pd

from app.data_quality.duplicate_detection import (
    detect_duplicate_rows,
    detect_duplicates_by_columns,
    detect_composite_key_duplicates,
)


def run_tests():
    dataframe = pd.DataFrame({
        "id": [1, 2, 3, 1, 4, 2],
        "name": ["A", "B", "C", "A", "D", "B"],
        "city": ["Delhi", "Bhopal", "Pune", "Delhi", "Indore", "Bhopal"],
    })

    result = detect_duplicate_rows(dataframe)

    assert result["total_rows"] == 6
    assert result["duplicate_rows"] == 2
    assert result["unique_rows"] == 4
    assert result["duplicate_positions"] == [3, 5]
    print("PASS: Exact duplicate row detection")

    assert len(result["duplicate_groups"]) == 2
    assert result["duplicate_groups"][0]["occurrences"] == 2
    print("PASS: Duplicate group and occurrence detection")

    assert result["duplicate_percentage"] == 33.33
    print("PASS: Duplicate percentage calculation")

    selected_data = pd.DataFrame({
        "email": ["a@test.com", "b@test.com", "a@test.com"],
        "name": ["Amit", "Riya", "Amit Sharma"],
    })

    selected_result = detect_duplicates_by_columns(
        selected_data,
        ["email"],
    )

    assert selected_result["duplicate_rows"] == 1
    assert selected_result["duplicate_positions"] == [2]
    print("PASS: Selected-column duplicate detection")

    composite_data = pd.DataFrame({
        "customer_id": [1, 1, 2, 2, 1],
        "email": ["a@test.com", "b@test.com", "c@test.com",
                  "c@test.com", "a@test.com"],
        "amount": [100, 200, 300, 400, 100],
    })

    composite_result = detect_composite_key_duplicates(
        composite_data,
        ["customer_id", "email"],
    )

    assert composite_result["duplicate_rows"] == 2
    assert composite_result["duplicate_positions"] == [3, 4]
    print("PASS: Composite-key duplicate detection")

    no_duplicates = pd.DataFrame({
        "id": [1, 2, 3],
        "name": ["A", "B", "C"],
    })

    clean_result = detect_duplicate_rows(no_duplicates)

    assert clean_result["duplicate_rows"] == 0
    assert clean_result["duplicate_groups"] == []
    assert clean_result["issue"] is None
    print("PASS: Dataset without duplicates")

    null_data = pd.DataFrame({
        "id": [1, 2, 1, None, None],
        "name": ["A", "B", "A", "C", "C"],
    })

    null_result = detect_duplicate_rows(null_data)

    assert null_result["duplicate_rows"] == 2
    print("PASS: Duplicate detection with null values")

    empty_data = pd.DataFrame(columns=["id", "name"])

    empty_result = detect_duplicate_rows(empty_data)

    assert empty_result["total_rows"] == 0
    assert empty_result["duplicate_rows"] == 0
    print("PASS: Empty dataset handling")

    try:
        detect_duplicates_by_columns(dataframe, ["unknown"])
        raise AssertionError("Unknown column was accepted.")
    except ValueError:
        print("PASS: Invalid column validation")

    try:
        detect_duplicates_by_columns(dataframe, [])
        raise AssertionError("Empty column selection was accepted.")
    except ValueError:
        print("PASS: Empty column selection validation")

    print("\nALL STEP 9C TESTS PASSED")


if __name__ == "__main__":
    run_tests()
