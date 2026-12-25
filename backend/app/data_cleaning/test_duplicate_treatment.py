import pandas as pd

from app.data_cleaning.duplicate_treatment import (
    analyze_duplicates,
    apply_duplicate_treatment,
)
from app.data_cleaning.duplicate_service import treat_duplicates
from app.data_cleaning.models import CleaningConfiguration


def run_tests():
    dataframe = pd.DataFrame({
        "id": [1, 2, 1, 3, 4],
        "name": ["A", "B", "A", "C", "D"],
        "amount": [100, 200, 100, 300, 400],
    })

    original = dataframe.copy(deep=True)

    # 1. Exact duplicate detection
    result = analyze_duplicates(dataframe)
    assert result["duplicate_rows"] == 2
    print("PASS: Exact duplicate detection")

    # 2. Unique row count
    assert result["unique_rows"] == 3
    print("PASS: Unique row count")

    # 3. Duplicate percentage
    assert result["duplicate_percentage"] == 40.0
    print("PASS: Duplicate percentage")

    # 4. Drop exact duplicates, keep first
    result = apply_duplicate_treatment(dataframe, "drop_exact")
    assert len(result["dataframe"]) == 4
    assert result["summary"]["duplicates_removed"] == 1
    assert result["dataframe"].iloc[0]["id"] == 1
    print("PASS: Exact duplicate removal - keep first")

    # 5. Keep last occurrence
    result = apply_duplicate_treatment(
        dataframe, "drop_exact", keep="last"
    )
    assert len(result["dataframe"]) == 4
    assert result["dataframe"].iloc[1]["id"] == 1
    print("PASS: Duplicate removal - keep last")

    # 6. Remove every record belonging to duplicate groups
    result = apply_duplicate_treatment(
        dataframe, "drop_exact", keep=False
    )
    assert len(result["dataframe"]) == 3
    assert 1 not in result["dataframe"]["id"].values
    print("PASS: Remove all duplicated records")

    # 7. Composite key duplicate detection
    composite = pd.DataFrame({
        "department": ["IT", "HR", "IT", "Sales"],
        "employee_id": [10, 20, 10, 30],
        "salary": [50000, 40000, 55000, 60000],
    })

    result = analyze_duplicates(
        composite, subset=["department", "employee_id"]
    )
    assert result["duplicate_rows"] == 2
    print("PASS: Composite key duplicate detection")

    # 8. Drop duplicates using selected columns
    result = apply_duplicate_treatment(
        composite,
        strategy="drop_by_columns",
        selected_columns=["department", "employee_id"],
    )
    assert len(result["dataframe"]) == 3
    assert result["summary"]["duplicates_removed"] == 1
    print("PASS: Selected-column duplicate removal")

    # 9. Keep last using selected columns
    result = apply_duplicate_treatment(
        composite,
        strategy="drop_by_columns",
        selected_columns=["department", "employee_id"],
        keep="last",
    )
    assert len(result["dataframe"]) == 3
    assert result["dataframe"].iloc[1]["salary"] == 55000
    print("PASS: Selected-column removal - keep last")

    # 10. Remove all selected-column duplicate groups
    result = apply_duplicate_treatment(
        composite,
        strategy="drop_by_columns",
        selected_columns=["department", "employee_id"],
        keep=False,
    )
    assert len(result["dataframe"]) == 2
    print("PASS: Remove all selected-column duplicate groups")

    # 11. No-operation strategy
    result = apply_duplicate_treatment(dataframe, "none")
    assert len(result["dataframe"]) == 5
    assert result["summary"]["duplicates_removed"] == 0
    print("PASS: No-operation strategy")

    # 12. Invalid strategy
    try:
        apply_duplicate_treatment(dataframe, "invalid")
        raise AssertionError("Invalid strategy was accepted")
    except ValueError:
        print("PASS: Invalid strategy validation")

    # 13. Missing selected columns
    try:
        apply_duplicate_treatment(
            dataframe,
            "drop_by_columns",
            selected_columns=["unknown"],
        )
        raise AssertionError("Missing column was accepted")
    except ValueError:
        print("PASS: Missing selected-column validation")

    # 14. Empty selected columns
    try:
        apply_duplicate_treatment(
            dataframe,
            "drop_by_columns",
            selected_columns=[],
        )
        raise AssertionError("Empty selection was accepted")
    except ValueError:
        print("PASS: Empty selected-column validation")

    # 15. Invalid keep option
    try:
        apply_duplicate_treatment(
            dataframe, "drop_exact", keep="random"
        )
        raise AssertionError("Invalid keep option was accepted")
    except ValueError:
        print("PASS: Keep-option validation")

    # 16. No duplicate records
    unique_dataframe = pd.DataFrame({
        "id": [1, 2, 3],
        "name": ["A", "B", "C"],
    })
    result = analyze_duplicates(unique_dataframe)
    assert result["duplicate_rows"] == 0
    print("PASS: No-duplicate dataset handling")

    # 17. Original DataFrame is preserved
    apply_duplicate_treatment(dataframe, "drop_exact")
    pd.testing.assert_frame_equal(dataframe, original)
    print("PASS: Original DataFrame preservation")

    # 18. Operation metadata
    result = apply_duplicate_treatment(dataframe, "drop_exact")
    assert result["operation"]["status"] == "completed"
    assert result["operation"]["affected_rows"] == 1
    assert result["operation"]["input_rows"] == 5
    assert result["operation"]["output_rows"] == 4
    print("PASS: Operation metadata")

    # 19. Duplicate issue reporting
    assert len(result["issues"]) == 1
    assert result["issues"][0]["code"] == "DUPLICATE_RECORDS_FOUND"
    print("PASS: Duplicate issue reporting")

    # 20. Cleaning service integration
    configuration = CleaningConfiguration(
        duplicate_strategy="drop_exact"
    )
    result = treat_duplicates(dataframe, configuration)
    assert len(result["dataframe"]) == 4
    print("PASS: Cleaning configuration service")

    # 21. Service with selected columns
    configuration = CleaningConfiguration(
        duplicate_strategy="drop_by_columns",
        selected_columns=["id"],
    )
    result = treat_duplicates(dataframe, configuration)
    assert len(result["dataframe"]) == 4
    print("PASS: Selected-column service integration")

    # 22. Service with keep-last option
    configuration = CleaningConfiguration(
        duplicate_strategy="drop_exact",
        options={"duplicate_keep": "last"},
    )
    result = treat_duplicates(dataframe, configuration)
    assert len(result["dataframe"]) == 4
    assert result["dataframe"].iloc[1]["id"] == 1
    print("PASS: Configurable keep-last service")

    # 23. Service with remove-all option
    configuration = CleaningConfiguration(
        duplicate_strategy="drop_exact",
        options={"duplicate_keep": False},
    )
    result = treat_duplicates(dataframe, configuration)
    assert len(result["dataframe"]) == 3
    print("PASS: Configurable remove-all service")

    # 24. Invalid configuration type
    try:
        treat_duplicates(dataframe, {})
        raise AssertionError("Invalid configuration was accepted")
    except TypeError:
        print("PASS: Configuration type validation")

    print("\nALL STEP 10C TESTS PASSED")


if __name__ == "__main__":
    run_tests()
