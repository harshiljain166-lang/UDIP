from uuid import UUID

from pydantic import ValidationError

from app.data_cleaning.models import (
    CleaningConfiguration,
    CleaningIssue,
    CleaningJob,
    CleaningLineage,
    CleaningOperation,
    CleaningResult,
)

from app.data_cleaning.validators import (
    validate_cleaning_configuration,
    validate_cleaning_job,
    validate_cleaning_result,
    validate_lineage,
)


def run_tests():
    config = CleaningConfiguration(
        missing_value_strategy="fill_mean",
        duplicate_strategy="drop_exact",
        outlier_strategy="cap",
        standardize_strings=True,
    )
    assert config.missing_value_strategy == "fill_mean"
    print("PASS: Cleaning configuration model")

    default_config = CleaningConfiguration()
    assert default_config.missing_value_strategy == "none"
    assert default_config.duplicate_strategy == "none"
    print("PASS: Configuration defaults")

    operation = CleaningOperation(
        operation_type="missing_value_treatment",
        description="Fill missing numeric values",
        affected_columns=["age", "salary"],
        input_rows=100,
        output_rows=100,
        affected_rows=5,
    )
    assert operation.status == "pending"
    assert isinstance(operation.operation_id, UUID)
    print("PASS: Cleaning operation model")

    issue = CleaningIssue(
        code="MISSING_VALUES",
        title="Missing values detected",
        description="Some records contain missing values.",
        severity="warning",
        affected_columns=["age"],
        affected_rows=5,
    )
    print("PASS: Cleaning issue model")

    job = CleaningJob(
        source_file_id=3,
        filename="step7_sample.csv",
        source_format="csv",
        configuration=config,
        operations=[operation],
        issues=[issue],
    )
    assert job.status == "queued"
    assert len(job.operations) == 1
    print("PASS: Cleaning job model")

    result = CleaningResult(
        job_id=job.job_id,
        source_file_id=3,
        filename="step7_sample.csv",
        source_format="csv",
        status="completed",
        input_rows=100,
        output_rows=95,
        input_columns=5,
        output_columns=5,
        operations=[operation],
        issues=[issue],
    )
    assert result.output_rows == 95
    print("PASS: Cleaning result model")

    lineage = CleaningLineage(
        job_id=job.job_id,
        result_id=result.result_id,
        source_file_id=3,
        original_filename="step7_sample.csv",
        source_format="csv",
        parent_version="original",
        output_version="cleaned_v1",
        operation_ids=[operation.operation_id],
    )
    assert lineage.output_version == "cleaned_v1"
    print("PASS: Cleaning lineage model")

    another_job = CleaningJob(
        source_file_id=3,
        filename="step7_sample.csv",
        source_format="csv",
    )
    assert job.job_id != another_job.job_id
    print("PASS: Unique job IDs")

    restored_job = CleaningJob.model_validate_json(job.model_dump_json())
    assert restored_job.job_id == job.job_id
    print("PASS: Job JSON serialization")

    job.result = result
    restored_nested = CleaningJob.model_validate_json(job.model_dump_json())
    assert restored_nested.result.result_id == result.result_id
    print("PASS: Nested result serialization")

    try:
        CleaningConfiguration(missing_value_strategy="invalid")
        raise AssertionError("Invalid strategy accepted")
    except ValidationError:
        print("PASS: Invalid strategy rejection")

    try:
        CleaningResult(
            job_id=job.job_id,
            source_file_id=3,
            filename="sample.csv",
            source_format="csv",
            status="completed",
            input_rows=-1,
            output_rows=0,
            input_columns=5,
            output_columns=5,
        )
        raise AssertionError("Negative row count accepted")
    except ValidationError:
        print("PASS: Negative row count rejection")

    try:
        CleaningConfiguration(unknown_setting=True)
        raise AssertionError("Unknown field accepted")
    except ValidationError:
        print("PASS: Unknown field rejection")

    config_check = validate_cleaning_configuration(
        CleaningConfiguration(
            missing_value_strategy="fill_constant",
            fill_constant=0,
            selected_columns=["age"],
            type_conversions={"age": "integer"},
        ),
        ["age", "name"],
    )
    assert config_check["valid"]
    print("PASS: Valid configuration validation")

    invalid_config_check = validate_cleaning_configuration(
        CleaningConfiguration(
            missing_value_strategy="fill_constant",
        ),
        ["age"],
    )
    assert not invalid_config_check["valid"]
    print("PASS: Invalid configuration validation")

    unknown_column_check = validate_cleaning_configuration(
        CleaningConfiguration(selected_columns=["unknown"]),
        ["age", "name"],
    )
    assert not unknown_column_check["valid"]
    print("PASS: Unknown column validation")

    job_check = validate_cleaning_job(job)
    assert job_check["valid"]
    print("PASS: Cleaning job validation")

    result_check = validate_cleaning_result(result)
    assert result_check["valid"]
    print("PASS: Cleaning result validation")

    lineage_check = validate_lineage(lineage)
    assert lineage_check["valid"]
    print("PASS: Cleaning lineage validation")

    invalid_lineage = lineage.model_copy(
        update={"output_version": "original"}
    )
    assert not validate_lineage(invalid_lineage)["valid"]
    print("PASS: Invalid lineage validation")

    print("\nALL STEP 10A TESTS PASSED")


if __name__ == "__main__":
    run_tests()
