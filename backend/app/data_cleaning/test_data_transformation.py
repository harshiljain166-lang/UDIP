import numpy as np
import pandas as pd

from app.data_cleaning.data_transformation import apply_transformations
from app.data_cleaning.transformation_service import transform_dataframe
from app.data_cleaning.models import CleaningConfiguration


def run_tests():

    # 1. Log transformation
    df = pd.DataFrame({"value": [0, 1, 3]})
    result = apply_transformations(df, {"value": "log1p"})
    assert np.isclose(result["dataframe"]["value"].iloc[1], np.log(2))
    print("PASS: Logarithmic transformation")

    # 2. Square-root transformation
    df = pd.DataFrame({"value": [0, 4, 9]})
    result = apply_transformations(df, {"value": "sqrt"})
    assert result["dataframe"]["value"].tolist() == [0, 2, 3]
    print("PASS: Square-root transformation")

    # 3. Square transformation
    df = pd.DataFrame({"value": [2, 3, 4]})
    result = apply_transformations(df, {"value": "square"})
    assert result["dataframe"]["value"].tolist() == [4, 9, 16]
    print("PASS: Square feature creation")

    # 4. Min-max scaling
    df = pd.DataFrame({"value": [10, 20, 30]})
    result = apply_transformations(df, {"value": "minmax"})
    assert result["dataframe"]["value"].tolist() == [0, 0.5, 1]
    print("PASS: Min-max scaling")

    # 5. Standardization
    df = pd.DataFrame({"value": [10, 20, 30]})
    result = apply_transformations(df, {"value": "standardize"})
    assert np.isclose(result["dataframe"]["value"].mean(), 0)
    print("PASS: Standardization")

    # 6. L2 normalization
    df = pd.DataFrame({"value": [3, 4]})
    result = apply_transformations(df, {"value": "normalize"})
    assert np.isclose(
        np.sqrt((result["dataframe"]["value"] ** 2).sum()), 1
    )
    print("PASS: L2 normalization")

    # 7. Binning
    df = pd.DataFrame({"age": [10, 20, 30, 40]})
    result = apply_transformations(
        df, {"age": {"method": "bin", "bins": 2}}
    )
    assert result["dataframe"]["age"].notna().all()
    assert result["dataframe"]["age"].nunique() == 2
    print("PASS: Numeric binning")

    # 8. Label encoding
    df = pd.DataFrame({"city": ["Delhi", "Bhopal", "Delhi"]})
    result = apply_transformations(df, {"city": "label_encode"})
    assert result["dataframe"]["city"].nunique() == 2
    assert result["dataframe"]["city"].iloc[0] == result["dataframe"]["city"].iloc[2]
    print("PASS: Label encoding")

    # 9. One-hot encoding
    df = pd.DataFrame({"city": ["Delhi", "Bhopal", "Delhi"]})
    result = apply_transformations(df, {"city": "one_hot"})
    assert "city" not in result["dataframe"].columns
    assert "city_Delhi" in result["dataframe"].columns
    print("PASS: One-hot encoding")

    # 10. Missing-value preservation
    df = pd.DataFrame({"value": [1.0, None, 3.0]})
    result = apply_transformations(df, {"value": "square"})
    assert pd.isna(result["dataframe"]["value"].iloc[1])
    print("PASS: Missing-value preservation")

    # 11. Selected-column handling
    df = pd.DataFrame({
        "a": [1, 2, 3],
        "b": [2, 3, 4],
    })
    result = apply_transformations(
        df,
        {"a": "square", "b": "square"},
        selected_columns=["a"],
    )
    assert result["dataframe"]["a"].tolist() == [1, 4, 9]
    assert result["dataframe"]["b"].tolist() == [2, 3, 4]
    print("PASS: Selected-column transformation")

    # 12. Multiple transformations
    df = pd.DataFrame({
        "a": [1, 2, 3],
        "b": [10, 20, 30],
    })
    result = apply_transformations(
        df, {"a": "square", "b": "minmax"}
    )
    assert result["dataframe"]["a"].tolist() == [1, 4, 9]
    assert result["dataframe"]["b"].tolist() == [0, 0.5, 1]
    print("PASS: Multiple-column transformations")

    # 13. Original DataFrame preservation
    df = pd.DataFrame({"value": [1, 2, 3]})
    original = df.copy(deep=True)
    apply_transformations(df, {"value": "square"})
    pd.testing.assert_frame_equal(df, original)
    print("PASS: Original DataFrame preservation")

    # 14. Invalid transformation
    try:
        apply_transformations(
            pd.DataFrame({"a": [1, 2]}), {"a": "unknown"}
        )
        raise AssertionError("Invalid transformation accepted")
    except ValueError:
        print("PASS: Transformation validation")

    # 15. Missing column
    try:
        apply_transformations(
            pd.DataFrame({"a": [1, 2]}), {"missing": "square"}
        )
        raise AssertionError("Missing column accepted")
    except ValueError:
        print("PASS: Column validation")

    # 16. Non-numeric numeric transformation
    try:
        apply_transformations(
            pd.DataFrame({"city": ["A", "B"]}), {"city": "sqrt"}
        )
        raise AssertionError("Non-numeric input accepted")
    except ValueError:
        print("PASS: Numeric input validation")

    # 17. Log domain validation
    try:
        apply_transformations(
            pd.DataFrame({"a": [-2, 1]}), {"a": "log1p"}
        )
        raise AssertionError("Invalid logarithm input accepted")
    except ValueError:
        print("PASS: Logarithm domain validation")

    # 18. Square-root domain validation
    try:
        apply_transformations(
            pd.DataFrame({"a": [-1, 4]}), {"a": "sqrt"}
        )
        raise AssertionError("Negative square-root input accepted")
    except ValueError:
        print("PASS: Square-root domain validation")

    # 19. Invalid bin count
    try:
        apply_transformations(
            pd.DataFrame({"a": [1, 2, 3]}),
            {"a": {"method": "bin", "bins": 0}},
        )
        raise AssertionError("Invalid bin count accepted")
    except ValueError:
        print("PASS: Binning configuration validation")

    # 20. Constant-column min-max
    df = pd.DataFrame({"a": [5, 5, 5]})
    result = apply_transformations(df, {"a": "minmax"})
    assert result["dataframe"]["a"].tolist() == [0, 0, 0]
    print("PASS: Constant-column min-max handling")

    # 21. Constant-column standardization
    result = apply_transformations(df, {"a": "standardize"})
    assert result["dataframe"]["a"].tolist() == [0, 0, 0]
    print("PASS: Constant-column standardization")

    # 22. Operation metadata
    result = apply_transformations(
        pd.DataFrame({"a": [1, 2]}), {"a": "square"}
    )
    assert result["operations"][0]["status"] == "completed"
    assert result["summary"]["columns_transformed"] == 1
    print("PASS: Transformation metadata")

    # 23. Configuration service integration
    configuration = CleaningConfiguration(
        options={
            "transformations": {
                "a": "square",
            }
        }
    )
    result = transform_dataframe(
        pd.DataFrame({"a": [2, 3]}), configuration
    )
    assert result["dataframe"]["a"].tolist() == [4, 9]
    print("PASS: Cleaning configuration service")

    # 24. Empty transformation configuration
    try:
        apply_transformations(
            pd.DataFrame({"a": [1, 2]}), {}
        )
        raise AssertionError("Empty transformations accepted")
    except ValueError:
        print("PASS: Empty configuration validation")

    print("\nALL STEP 10G TESTS PASSED")


if __name__ == "__main__":
    run_tests()
