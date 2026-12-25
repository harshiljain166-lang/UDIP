from app.data_cleaning.models import (
    CleaningConfiguration,
    CleaningJob,
    CleaningLineage,
    CleaningResult,
)


SUPPORTED_FORMATS = {"csv", "xlsx", "json"}

SUPPORTED_TYPE_CONVERSIONS = {
    "string",
    "integer",
    "float",
    "number",
    "boolean",
    "datetime",
}


def validate_cleaning_configuration(
    configuration: CleaningConfiguration,
    available_columns: list[str] | None = None,
) -> dict:
    """Validate cleaning settings against the available dataset columns."""

    errors = []
    warnings = []

    available_columns = available_columns or []

    selected = configuration.selected_columns

    if len(selected) != len(set(selected)):
        errors.append("Selected columns contain duplicate names.")

    if available_columns:
        unknown_columns = [
            column for column in selected
            if column not in available_columns
        ]

        if unknown_columns:
            errors.append(
                f"Unknown selected columns: {unknown_columns}"
            )

        unknown_conversion_columns = [
            column for column in configuration.type_conversions
            if column not in available_columns
        ]

        if unknown_conversion_columns:
            errors.append(
                "Type conversion references unknown columns: "
                f"{unknown_conversion_columns}"
            )

    invalid_types = {
        column: target_type
        for column, target_type in configuration.type_conversions.items()
        if target_type not in SUPPORTED_TYPE_CONVERSIONS
    }

    if invalid_types:
        errors.append(
            f"Unsupported type conversions: {invalid_types}"
        )

    if (
        configuration.missing_value_strategy == "fill_constant"
        and configuration.fill_constant is None
    ):
        errors.append(
            "fill_constant strategy requires a non-null fill_constant value."
        )

    if (
        configuration.duplicate_strategy == "drop_by_columns"
        and not selected
    ):
        errors.append(
            "drop_by_columns requires at least one selected column."
        )

    if (
        configuration.case_normalization != "none"
        and not configuration.standardize_strings
    ):
        warnings.append(
            "Case normalization is configured but string standardization "
            "is disabled."
        )

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
    }


def validate_cleaning_job(job: CleaningJob) -> dict:
    errors = []

    if job.source_file_id < 1:
        errors.append("Source file ID must be positive.")

    if not job.filename.strip():
        errors.append("Filename cannot be empty.")

    if not job.source_format.strip():
        errors.append("Source format cannot be empty.")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
    }


def validate_cleaning_result(result: CleaningResult) -> dict:
    errors = []
    warnings = []

    if result.output_rows > result.input_rows:
        warnings.append(
            "Output contains more rows than the input. "
            "This may be expected after feature expansion."
        )

    if result.status == "completed" and result.error_message if hasattr(result, "error_message") else False:
        warnings.append("Completed result contains an error message.")

    if result.output_rows == 0 and result.input_rows > 0:
        warnings.append("Cleaning produced an empty dataset.")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
    }


def validate_lineage(lineage: CleaningLineage) -> dict:
    errors = []

    if lineage.parent_version == lineage.output_version:
        errors.append("Output version must differ from parent version.")

    if not lineage.output_version.strip():
        errors.append("Output version cannot be empty.")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
    }
