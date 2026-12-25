import json

import pandas as pd

from app.data_quality.statistical_profiling import (
    profile_column,
    profile_dataframe,
)
from app.data_quality.profiling_service import (
    generate_statistical_profile,
)


def check(condition, message):
    if not condition:
        raise AssertionError(message)
    print(f"PASS: {message}")


def run_tests():
    # Numeric profiling
    numeric_df = pd.DataFrame({
        "age": [20, 25, 30, 25, 40],
        "salary": [20000, 30000, 40000, 30000, 50000],
    })

    result = profile_dataframe(numeric_df)
    age = result["column_profiles"][0]

    check(age["profile_type"] == "numeric", "Numeric column detection")
    check(age["minimum"] == 20, "Numeric minimum")
    check(age["maximum"] == 40, "Numeric maximum")
    check(age["range"] == 20, "Numeric range")
    check(age["mean"] == 28, "Numeric mean")
    check(age["median"] == 25, "Numeric median")
    check(age["mode"] == [25], "Numeric mode")
    check(age["percentiles"]["50"] == 25, "Numeric percentiles")
    check(
        age["standard_deviation"] is not None,
        "Numeric standard deviation",
    )

    # Missing values
    missing_df = pd.DataFrame({
        "score": [10, None, 30, None],
    })

    missing_result = profile_dataframe(missing_df)
    score = missing_result["column_profiles"][0]

    check(score["missing_count"] == 2, "Missing-value count")
    check(score["missing_percentage"] == 50.0, "Missing-value percentage")
    check(score["non_null_count"] == 2, "Non-null count")

    # Categorical profiling
    categorical_df = pd.DataFrame({
        "city": ["Bhopal", "Indore", "Bhopal", "Delhi", "Bhopal"],
    })

    categorical_result = profile_dataframe(categorical_df)
    city = categorical_result["column_profiles"][0]

    check(city["profile_type"] == "categorical", "Categorical detection")
    check(city["unique_count"] == 3, "Categorical unique count")
    check(city["mode"] == ["Bhopal"], "Categorical mode")
    check(city["mode_frequency"] == 3, "Categorical mode frequency")
    check(
        city["top_values"][0]["value"] == "Bhopal",
        "Categorical frequency ranking",
    )

    # Top-N frequency limit
    many_values = pd.DataFrame({
        "category": [f"Category-{i}" for i in range(20)]
    })
    limited = profile_dataframe(many_values, top_n=5)

    check(
        len(limited["column_profiles"][0]["top_values"]) == 5,
        "Categorical top-N limit",
    )

    # Datetime profiling
    datetime_df = pd.DataFrame({
        "created_at": pd.to_datetime([
            "2026-01-01",
            "2026-01-03",
            "2026-01-05",
        ])
    })

    datetime_result = profile_dataframe(datetime_df)
    date_profile = datetime_result["column_profiles"][0]

    check(date_profile["profile_type"] == "datetime", "Datetime detection")
    check(
        date_profile["minimum"] == "2026-01-01T00:00:00",
        "Datetime minimum",
    )
    check(
        date_profile["maximum"] == "2026-01-05T00:00:00",
        "Datetime maximum",
    )
    check(date_profile["date_range_days"] == 4.0, "Datetime range")

    # Boolean profiling
    boolean_df = pd.DataFrame({
        "active": [True, False, True, True, None],
    })

    boolean_result = profile_dataframe(boolean_df)
    boolean_profile = boolean_result["column_profiles"][0]

    check(boolean_profile["profile_type"] == "boolean", "Boolean detection")
    check(boolean_profile["true_count"] == 3, "Boolean true count")
    check(boolean_profile["false_count"] == 1, "Boolean false count")

    # Empty dataset
    empty_df = pd.DataFrame(columns=["age", "name"])
    empty_result = profile_dataframe(empty_df)

    check(
        empty_result["dataset"]["empty_dataset"],
        "Empty dataset handling",
    )
    check(
        len(empty_result["column_profiles"]) == 2,
        "Empty dataset column profiles",
    )

    # All-missing numeric column
    all_missing_df = pd.DataFrame({
        "amount": pd.Series([None, None, None], dtype="float64")
    })

    all_missing = profile_dataframe(all_missing_df)
    amount = all_missing["column_profiles"][0]

    check(amount["missing_count"] == 3, "All-missing column count")
    check(amount["mean"] is None, "All-missing numeric statistics")
    check(amount["minimum"] is None, "All-missing numeric minimum")

    # Dataset-level summary
    mixed_df = pd.DataFrame({
        "amount": [10, 20, 30],
        "city": ["A", "B", "A"],
        "created": pd.to_datetime([
            "2026-01-01",
            "2026-01-02",
            "2026-01-03",
        ]),
        "active": [True, False, True],
    })

    mixed_result = profile_dataframe(mixed_df)
    dataset = mixed_result["dataset"]

    check(dataset["total_rows"] == 3, "Dataset row count")
    check(dataset["total_columns"] == 4, "Dataset column count")
    check(dataset["total_cells"] == 12, "Dataset cell count")
    check(dataset["numeric_columns"] == 1, "Numeric column summary")
    check(dataset["categorical_columns"] == 1, "Categorical column summary")
    check(dataset["datetime_columns"] == 1, "Datetime column summary")
    check(dataset["boolean_columns"] == 1, "Boolean column summary")

    # JSON serialization
    serialized = json.dumps(mixed_result, allow_nan=False)
    check(bool(serialized), "JSON serialization without NaN or Infinity")

    # Service interface
    service_result = generate_statistical_profile(mixed_df)

    check(
        service_result["success"],
        "Profiling service interface",
    )

    # Input validation
    try:
        profile_dataframe([1, 2, 3])
        raise AssertionError("Non-DataFrame input should fail.")
    except TypeError:
        print("PASS: Invalid input validation")

    try:
        profile_dataframe(mixed_df, top_n=0)
        raise AssertionError("Invalid top_n should fail.")
    except ValueError:
        print("PASS: Top-N argument validation")

    # Original data remains unchanged
    original = pd.DataFrame({"value": [1, 2, 3]})
    original_copy = original.copy(deep=True)
    profile_dataframe(original)

    check(
        original.equals(original_copy),
        "Original DataFrame remains unchanged",
    )

    # Direct column profiling
    direct = profile_column(pd.Series([5, 10, 15], name="marks"))

    check(
        direct["mean"] == 10,
        "Direct single-column profiling",
    )

    print("\nALL STEP 9E TESTS PASSED")


if __name__ == "__main__":
    run_tests()
