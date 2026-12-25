import pandas as pd

from app.data_quality.schema_validation import validate_schema


def run_tests():
    expected = {
        "id": {"type": "integer", "required": True},
        "name": {"type": "string", "required": True},
        "age": {"type": "integer", "required": False},
    }

    valid_data = pd.DataFrame({
        "id": pd.Series([1, 2, 3], dtype="int64"),
        "name": pd.Series(["Amit", "Riya", "John"], dtype="object"),
        "age": pd.Series([22, 25, 30], dtype="int64"),
    })

    result = validate_schema(valid_data, expected)

    assert result["is_valid"] is True
    assert result["missing_columns"] == []
    assert result["type_mismatches"] == []
    print("PASS: Valid schema validation")

    missing_data = pd.DataFrame({
        "id": [1, 2],
        "name": ["Amit", "Riya"],
    })

    missing_result = validate_schema(missing_data, expected)

    assert "age" in missing_result["missing_columns"]
    assert missing_result["is_valid"] is True
    print("PASS: Optional missing column detection")

    required_result = validate_schema(
        missing_data,
        {
            "id": {"type": "integer", "required": True},
            "name": {"type": "string", "required": True},
            "age": {"type": "integer", "required": True},
        },
    )

    assert "age" in required_result["missing_columns"]
    assert required_result["is_valid"] is False
    print("PASS: Required missing column detection")

    extra_data = pd.DataFrame({
        "id": [1, 2],
        "name": ["Amit", "Riya"],
        "age": [22, 25],
        "city": ["Delhi", "Bhopal"],
    })

    extra_result = validate_schema(extra_data, expected)

    assert extra_result["unexpected_columns"] == ["city"]
    assert extra_result["is_valid"] is True
    print("PASS: Unexpected column detection")

    strict_result = validate_schema(
        extra_data,
        expected,
        allow_extra_columns=False,
    )

    assert strict_result["is_valid"] is False
    print("PASS: Strict extra-column validation")

    mismatch_data = pd.DataFrame({
        "id": ["one", "two"],
        "name": ["Amit", "Riya"],
        "age": [22, 25],
    })

    mismatch_result = validate_schema(mismatch_data, expected)

    assert len(mismatch_result["type_mismatches"]) == 1
    assert mismatch_result["type_mismatches"][0]["column"] == "id"
    print("PASS: Data type mismatch detection")

    required_data = pd.DataFrame({
        "id": [1, None, 3],
        "name": ["Amit", "Riya", "John"],
        "age": [22, 25, 30],
    })

    required_result = validate_schema(required_data, expected)

    assert len(required_result["missing_required_values"]) == 1
    assert required_result["missing_required_values"][0]["column"] == "id"
    print("PASS: Required-column null validation")

    datetime_data = pd.DataFrame({
        "created_at": pd.to_datetime([
            "2026-01-01",
            "2026-01-02",
        ])
    })

    datetime_schema = {
        "created_at": {"type": "datetime", "required": True}
    }

    datetime_result = validate_schema(
        datetime_data,
        datetime_schema,
    )

    assert datetime_result["is_valid"] is True
    print("PASS: Datetime type validation")

    number_data = pd.DataFrame({
        "amount": [100, 200, 300]
    })

    number_result = validate_schema(
        number_data,
        {"amount": {"type": "number", "required": True}},
    )

    assert number_result["is_valid"] is True
    print("PASS: General numeric type validation")

    try:
        validate_schema(
            valid_data,
            {"unknown": {"type": "unsupported"}},
        )
        raise AssertionError("Unsupported type was accepted.")
    except ValueError:
        print("PASS: Unsupported data type validation")

    try:
        validate_schema(
            valid_data,
            {"id": {"type": "integer", "required": "yes"}},
        )
        raise AssertionError("Invalid required flag was accepted.")
    except TypeError:
        print("PASS: Schema definition validation")

    print("\nALL STEP 9D TESTS PASSED")


if __name__ == "__main__":
    run_tests()
