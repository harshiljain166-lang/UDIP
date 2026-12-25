
import pandas as pd

from app.data_cleaning.models import CleaningConfiguration
from app.data_cleaning.missing_value_service import treat_missing_values
from app.data_cleaning.duplicate_service import treat_duplicates
from app.data_cleaning.type_conversion_service import convert_data_types
from app.data_cleaning.text_standardization_service import standardize_dataframe_text
from app.data_cleaning.outlier_service import treat_outliers
from app.data_cleaning.transformation_service import transform_dataframe


PIPELINE_STAGES = {
    "missing_values": treat_missing_values,
    "duplicates": treat_duplicates,
    "type_conversion": convert_data_types,
    "text_standardization": standardize_dataframe_text,
    "outliers": treat_outliers,
    "transformations": transform_dataframe,
}

DEFAULT_PIPELINE_ORDER = [
    "missing_values",
    "duplicates",
    "type_conversion",
    "text_standardization",
    "outliers",
    "transformations",
]


def _is_stage_enabled(stage, configuration):
    """Determine whether a cleaning operation is configured."""

    options = configuration.options or {}

    if stage == "missing_values":
        return configuration.missing_value_strategy != "none"

    if stage == "duplicates":
        return configuration.duplicate_strategy != "none"

    if stage == "type_conversion":
        return bool(configuration.type_conversions)

    if stage == "text_standardization":
        return (
            configuration.trim_whitespace
            or configuration.case_normalization != "none"
            or configuration.standardize_strings
            or bool(options.get("text_replacements"))
            or bool(options.get("remove_punctuation"))
            or bool(options.get("remove_special_characters"))
            or bool(options.get("unicode_normalization"))
        )

    if stage == "outliers":
        return configuration.outlier_strategy != "none"

    if stage == "transformations":
        return bool(options.get("transformations"))

    return False


def execute_cleaning_pipeline(
    dataframe: pd.DataFrame,
    configuration: CleaningConfiguration,
    pipeline_order=None,
    stop_on_error=True,
) -> dict:
    """Execute configured cleaning engines sequentially."""

    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if not isinstance(configuration, CleaningConfiguration):
        raise TypeError(
            "configuration must be a CleaningConfiguration."
        )

    if not isinstance(stop_on_error, bool):
        raise TypeError("stop_on_error must be a boolean.")

    order = (
        list(pipeline_order)
        if pipeline_order is not None
        else list(DEFAULT_PIPELINE_ORDER)
    )

    if not isinstance(order, list) or not order:
        raise ValueError("pipeline_order must be a non-empty list.")

    unknown = [stage for stage in order if stage not in PIPELINE_STAGES]

    if unknown:
        raise ValueError(f"Unknown pipeline stages: {unknown}")

    if len(order) != len(set(order)):
        raise ValueError("pipeline_order cannot contain duplicate stages.")

    original = dataframe.copy(deep=True)
    current = dataframe.copy(deep=True)

    operations = []
    issues = []
    errors = []
    executed = []
    skipped = []

    for stage in order:

        if not _is_stage_enabled(stage, configuration):
            skipped.append(stage)
            operations.append({
                "stage": stage,
                "status": "skipped",
                "input_rows": len(current),
                "output_rows": len(current),
                "input_columns": len(current.columns),
                "output_columns": len(current.columns),
                "details": [],
            })
            continue

        stage_input_rows = len(current)
        stage_input_columns = len(current.columns)

        try:
            result = PIPELINE_STAGES[stage](
                current,
                configuration,
            )

            if not isinstance(result, dict):
                raise TypeError(
                    f"Stage '{stage}' returned an invalid result."
                )

            if not result.get("success", True):
                raise RuntimeError(
                    result.get("error", f"Stage '{stage}' failed.")
                )

            output = result.get("dataframe")

            if not isinstance(output, pd.DataFrame):
                raise TypeError(
                    f"Stage '{stage}' did not return a DataFrame."
                )

            current = output.copy(deep=True)

            stage_operations = result.get("operations")

            if stage_operations is None:
                stage_operation = result.get("operation")
                stage_operations = (
                    [stage_operation] if stage_operation else []
                )

            operations.append({
                "stage": stage,
                "status": "completed",
                "input_rows": stage_input_rows,
                "output_rows": len(current),
                "input_columns": stage_input_columns,
                "output_columns": len(current.columns),
                "details": stage_operations,
            })

            issues.extend(result.get("issues", []))
            executed.append(stage)

        except Exception as exc:

            error_record = {
                "stage": stage,
                "error_type": type(exc).__name__,
                "message": str(exc),
            }

            errors.append(error_record)

            operations.append({
                "stage": stage,
                "status": "failed",
                "input_rows": stage_input_rows,
                "output_rows": stage_input_rows,
                "input_columns": stage_input_columns,
                "output_columns": stage_input_columns,
                "error": str(exc),
            })

            if stop_on_error:
                current = original.copy(deep=True)
                break

    failed = bool(errors)
    rolled_back = failed and stop_on_error

    stage_summary = {
        "total": len(order),
        "completed": len(executed),
        "skipped": len(skipped),
        "failed": len(errors),
        "order": order,
        "executed": executed,
        "skipped_stages": skipped,
    }

    return {
        "success": not failed,
        "dataframe": current,
        "operations": operations,
        "issues": issues,
        "errors": errors,
        "summary": {
            "status": "failed" if failed else "completed",
            "input_rows": len(original),
            "output_rows": len(current),
            "input_columns": len(original.columns),
            "output_columns": len(current.columns),
            "rows_changed": len(original) - len(current),
            "columns_changed": (
                len(original.columns) != len(current.columns)
            ),
            "operations_executed": len(executed),
            "operations_skipped": len(skipped),
            "operations_failed": len(errors),
            "executed_stages": executed,
            "skipped_stages": skipped,
            "stages": stage_summary,
            "rolled_back": rolled_back,
        },
    }
