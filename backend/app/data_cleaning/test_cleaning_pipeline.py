
import pandas as pd

from app.data_cleaning.models import CleaningConfiguration
from app.data_cleaning.cleaning_pipeline import execute_cleaning_pipeline
from app.data_cleaning.pipeline_service import run_cleaning_pipeline


def test_missing_value_stage():
    df = pd.DataFrame({"value": [1.0, None, 3.0]})
    config = CleaningConfiguration(missing_value_strategy="drop_rows")

    result = execute_cleaning_pipeline(df, config)

    assert result["success"]
    assert len(result["dataframe"]) == 2


def test_duplicate_stage():
    df = pd.DataFrame({"value": [1, 1, 2]})
    config = CleaningConfiguration(duplicate_strategy="drop_exact")

    result = execute_cleaning_pipeline(df, config)

    assert result["success"]
    assert len(result["dataframe"]) == 2


def test_type_conversion_stage():
    df = pd.DataFrame({"value": ["1", "2", "3"]})
    config = CleaningConfiguration(
        type_conversions={"value": "integer"}
    )

    result = execute_cleaning_pipeline(df, config)

    assert result["success"]
    assert str(result["dataframe"]["value"].dtype).lower().startswith("int")
    assert result["dataframe"]["value"].tolist() == [1, 2, 3]


def test_text_standardization_stage():
    df = pd.DataFrame({"name": ["  HARSHIL  ", "  DATA  "]})
    config = CleaningConfiguration(
        trim_whitespace=True,
        case_normalization="lower",
    )

    result = execute_cleaning_pipeline(df, config)

    assert result["success"]
    assert result["dataframe"]["name"].tolist() == ["harshil", "data"]


def test_outlier_stage():
    df = pd.DataFrame({"value": [10, 11, 12, 13, 1000]})
    config = CleaningConfiguration(
        outlier_strategy="cap",
        options={"outlier_method": "iqr"},
    )

    result = execute_cleaning_pipeline(df, config)

    assert result["success"]
    assert len(result["dataframe"]) == 5


def test_transformation_stage():
    df = pd.DataFrame({"value": [1.0, 4.0, 9.0]})
    config = CleaningConfiguration(
        options={"transformations": {"value": "sqrt"}}
    )

    result = execute_cleaning_pipeline(df, config)

    assert result["success"]
    assert result["dataframe"]["value"].tolist() == [1.0, 2.0, 3.0]


def test_sequential_execution():
    df = pd.DataFrame({"value": ["1", "2", "2", "3"]})
    config = CleaningConfiguration(
        duplicate_strategy="drop_exact",
        type_conversions={"value": "integer"},
    )

    result = execute_cleaning_pipeline(df, config)

    assert result["success"]
    assert len(result["dataframe"]) == 3
    assert result["dataframe"]["value"].tolist() == [1, 2, 3]


def test_empty_configuration():
    df = pd.DataFrame({"value": [1, 2, 3]})
    config = CleaningConfiguration()

    result = execute_cleaning_pipeline(df, config)

    assert result["success"]
    assert len(result["dataframe"]) == 3


def test_custom_order():
    df = pd.DataFrame({"value": ["1", "2", "3"]})
    config = CleaningConfiguration(
        type_conversions={"value": "integer"}
    )

    result = execute_cleaning_pipeline(
        df,
        config,
        pipeline_order=["type_conversion"],
    )

    assert result["success"]
    assert str(result["dataframe"]["value"].dtype).lower().startswith("int")


def test_invalid_pipeline_stage():
    df = pd.DataFrame({"value": [1, 2]})
    config = CleaningConfiguration()

    try:
        execute_cleaning_pipeline(df, config, pipeline_order=["invalid_stage"])
        assert False
    except ValueError:
        pass


def test_duplicate_stage_in_order():
    df = pd.DataFrame({"value": [1, 2]})
    config = CleaningConfiguration()

    try:
        execute_cleaning_pipeline(
            df,
            config,
            pipeline_order=["duplicates", "duplicates"],
        )
        assert False
    except ValueError:
        pass


def test_empty_pipeline_order():
    df = pd.DataFrame({"value": [1, 2]})
    config = CleaningConfiguration()

    try:
        execute_cleaning_pipeline(df, config, pipeline_order=[])
        assert False
    except ValueError:
        pass


def test_rollback_after_failure():
    df = pd.DataFrame({"value": [1, 2, 3]})
    config = CleaningConfiguration(
        options={"transformations": {"value": "invalid_operation"}}
    )

    result = execute_cleaning_pipeline(
        df,
        config,
        pipeline_order=["transformations"],
        stop_on_error=True,
    )

    assert not result["success"]
    assert result["summary"]["rolled_back"]


def test_continue_after_failure():
    df = pd.DataFrame({"value": [1.0, None, 3.0]})
    config = CleaningConfiguration(
        missing_value_strategy="drop_rows",
        options={"transformations": {"value": "invalid_operation"}},
    )

    result = execute_cleaning_pipeline(
        df,
        config,
        pipeline_order=["transformations", "missing_values"],
        stop_on_error=False,
    )

    assert not result["success"]
    assert len(result["dataframe"]) == 2
    assert len(result["errors"]) == 1


def test_operation_logging():
    df = pd.DataFrame({"value": [1, 1, 2]})
    config = CleaningConfiguration(duplicate_strategy="drop_exact")

    result = execute_cleaning_pipeline(df, config)

    assert result["success"]

    duplicate_operation = next(
        operation
        for operation in result["operations"]
        if operation["stage"] == "duplicates"
    )

    assert duplicate_operation["status"] == "completed"
    assert duplicate_operation["input_rows"] == 3
    assert duplicate_operation["output_rows"] == 2


def test_failed_operation_logging():
    df = pd.DataFrame({"value": [1, 2]})
    config = CleaningConfiguration(
        options={"transformations": {"value": "invalid_operation"}}
    )

    result = execute_cleaning_pipeline(
        df,
        config,
        pipeline_order=["transformations"],
    )

    assert not result["success"]
    assert any(
        operation["status"] == "failed"
        for operation in result["operations"]
    )


def test_execution_summary():
    df = pd.DataFrame({"value": [1, 2, 3]})
    config = CleaningConfiguration()

    result = execute_cleaning_pipeline(df, config)

    summary = result["summary"]

    assert "status" in summary
    assert "input_rows" in summary
    assert "output_rows" in summary
    assert "input_columns" in summary
    assert "output_columns" in summary
    assert "stages" in summary


def test_original_input_preservation():
    df = pd.DataFrame({"value": [1, 1, 2]})
    original = df.copy(deep=True)

    config = CleaningConfiguration(duplicate_strategy="drop_exact")
    execute_cleaning_pipeline(df, config)

    pd.testing.assert_frame_equal(df, original)


def test_skipped_stages():
    df = pd.DataFrame({"value": [1, 2, 3]})
    config = CleaningConfiguration()

    result = execute_cleaning_pipeline(df, config)

    assert result["success"]
    assert any(
        operation["status"] == "skipped"
        for operation in result["operations"]
    )


def test_partial_pipeline_configuration():
    df = pd.DataFrame({"value": ["1", "2", "3"]})
    config = CleaningConfiguration(
        type_conversions={"value": "integer"}
    )

    result = execute_cleaning_pipeline(
        df,
        config,
        pipeline_order=["type_conversion"],
    )

    assert result["success"]
    assert result["dataframe"]["value"].tolist() == [1, 2, 3]


def test_service_integration():
    df = pd.DataFrame({"value": [1, 1, 2]})
    config = CleaningConfiguration(duplicate_strategy="drop_exact")

    result = run_cleaning_pipeline(df, config)

    assert result["success"]
    assert len(result["dataframe"]) == 2


def test_invalid_dataframe():
    config = CleaningConfiguration()

    try:
        execute_cleaning_pipeline(None, config)
        assert False
    except (TypeError, ValueError):
        pass


def test_invalid_configuration():
    df = pd.DataFrame({"value": [1, 2]})

    try:
        execute_cleaning_pipeline(df, {})
        assert False
    except (TypeError, ValueError):
        pass


def test_invalid_stop_on_error():
    df = pd.DataFrame({"value": [1, 2]})
    config = CleaningConfiguration()

    try:
        execute_cleaning_pipeline(df, config, stop_on_error="yes")
        assert False
    except (TypeError, ValueError):
        pass


def run_tests():
    tests = [
        test_missing_value_stage,
        test_duplicate_stage,
        test_type_conversion_stage,
        test_text_standardization_stage,
        test_outlier_stage,
        test_transformation_stage,
        test_sequential_execution,
        test_empty_configuration,
        test_custom_order,
        test_invalid_pipeline_stage,
        test_duplicate_stage_in_order,
        test_empty_pipeline_order,
        test_rollback_after_failure,
        test_continue_after_failure,
        test_operation_logging,
        test_failed_operation_logging,
        test_execution_summary,
        test_original_input_preservation,
        test_skipped_stages,
        test_partial_pipeline_configuration,
        test_service_integration,
        test_invalid_dataframe,
        test_invalid_configuration,
        test_invalid_stop_on_error,
    ]

    passed = 0

    for test in tests:
        test()
        passed += 1
        print(f"PASS: {test.__name__}")

    print(f"\nALL STEP 10H TESTS PASSED ({passed}/{len(tests)})")


if __name__ == "__main__":
    run_tests()
