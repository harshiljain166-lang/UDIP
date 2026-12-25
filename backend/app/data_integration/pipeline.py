from __future__ import annotations

from copy import deepcopy
from typing import Any

import pandas as pd

from app.data_integration.normalization import normalize_dataframe
from app.data_integration.join_engine import execute_join
from app.data_integration.concatenation import concatenate_datasets
from app.data_integration.entity_resolution import build_resolution_report
from app.data_integration.conflict_resolution import (
    detect_conflicts,
    resolve_conflicts,
)


SUPPORTED_OPERATIONS = {
    "normalize",
    "join",
    "concatenate",
    "entity_resolution",
    "detect_conflicts",
    "resolve_conflicts",
}


def _validate_datasets(datasets: dict[str, pd.DataFrame]) -> None:
    if not isinstance(datasets, dict) or not datasets:
        raise ValueError("datasets must be a non-empty dictionary.")

    for name, dataframe in datasets.items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Every dataset name must be a non-empty string.")

        if not isinstance(dataframe, pd.DataFrame):
            raise TypeError(f"Dataset '{name}' must be a pandas DataFrame.")

        if dataframe.columns.duplicated().any():
            raise ValueError(
                f"Dataset '{name}' contains duplicate column names."
            )


def _require_dataset(
    datasets: dict[str, pd.DataFrame],
    name: str,
    parameter: str,
) -> pd.DataFrame:
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"'{parameter}' must be a non-empty dataset name.")

    if name not in datasets:
        raise ValueError(f"Dataset '{name}' was not found.")

    return datasets[name]


def _require_output_name(stage: dict[str, Any]) -> str:
    output = stage.get("output")

    if not isinstance(output, str) or not output.strip():
        raise ValueError(
            "Transform stages require a non-empty 'output' dataset name."
        )

    return output


def _validate_stage(stage: Any, index: int) -> dict[str, Any]:
    if not isinstance(stage, dict):
        raise TypeError(f"Stage {index} must be a dictionary.")

    operation = stage.get("operation")

    if operation not in SUPPORTED_OPERATIONS:
        raise ValueError(
            f"Stage {index} has unsupported operation '{operation}'. "
            f"Supported operations: {sorted(SUPPORTED_OPERATIONS)}"
        )

    return stage


def _stage_result(
    index: int,
    name: str,
    operation: str,
    status: str,
    input_rows: int | None = None,
    output_rows: int | None = None,
    statistics: dict[str, Any] | None = None,
    error: str | None = None,
) -> dict[str, Any]:
    return {
        "stage_index": index,
        "stage": name,
        "operation": operation,
        "status": status,
        "input_rows": input_rows,
        "output_rows": output_rows,
        "statistics": statistics or {},
        "error": error,
    }


def execute_integration_pipeline(
    datasets: dict[str, pd.DataFrame],
    stages: list[dict[str, Any]],
    final_dataset: str | None = None,
) -> dict[str, Any]:
    """
    Execute an ordered integration pipeline over named DataFrames.

    Transform operations create named datasets:
        normalize
        join
        concatenate
        resolve_conflicts

    Analysis operations create named reports:
        entity_resolution
        detect_conflicts

    A failed stage stops execution. Previously created outputs remain
    available in the returned execution context for diagnosis.

    The caller's input DataFrames are copied and never modified.
    """

    _validate_datasets(datasets)

    if not isinstance(stages, list):
        raise TypeError("stages must be a list.")

    working_datasets = {
        name: dataframe.copy(deep=True)
        for name, dataframe in datasets.items()
    }

    reports: dict[str, Any] = {}
    stage_results: list[dict[str, Any]] = []
    completed_count = 0
    failed_stage = None
    last_output = next(iter(working_datasets))

    for index, raw_stage in enumerate(stages, start=1):
        stage_name = f"stage_{index}"
        operation = "unknown"

        try:
            stage = _validate_stage(raw_stage, index)
            operation = stage["operation"]
            stage_name = stage.get("name", stage_name)

            if not isinstance(stage_name, str) or not stage_name.strip():
                raise ValueError(
                    f"Stage {index} name must be a non-empty string."
                )

            if any(
                result["stage"] == stage_name
                for result in stage_results
            ):
                raise ValueError(f"Duplicate stage name: {stage_name}")

            statistics: dict[str, Any] = {}
            input_rows: int | None = None
            output_rows: int | None = None

            # ---------------------------------------------------------
            # NORMALIZATION
            # ---------------------------------------------------------
            if operation == "normalize":
                source_name = stage.get("dataset")
                source = _require_dataset(
                    working_datasets, source_name, "dataset"
                )
                output_name = _require_output_name(stage)

                input_rows = len(source)

                result = normalize_dataframe(
                    dataframe=source.copy(deep=True),
                    mapping=stage.get("mapping", []),
                    target_schema=stage.get("target_schema"),
                    missing_column_policy=stage.get(
                        "missing_column_policy", "add_null"
                    ),
                    extra_column_policy=stage.get(
                        "extra_column_policy", "drop"
                    ),
                )

                working_datasets[output_name] = result
                last_output = output_name
                output_rows = len(result)

                statistics = {
                    "operation": "normalization",
                    "input_columns": len(source.columns),
                    "output_columns": len(result.columns),
                    "columns": list(result.columns),
                }

            # ---------------------------------------------------------
            # JOIN
            # ---------------------------------------------------------
            elif operation == "join":
                left_name = stage.get("left")
                right_name = stage.get("right")

                left = _require_dataset(
                    working_datasets, left_name, "left"
                )
                right = _require_dataset(
                    working_datasets, right_name, "right"
                )
                output_name = _require_output_name(stage)

                input_rows = len(left) + len(right)

                result = execute_join(
                    left=left,
                    right=right,
                    left_on=stage.get("left_on"),
                    right_on=stage.get("right_on"),
                    how=stage.get("how", "inner"),
                    suffixes=tuple(
                        stage.get("suffixes", ("_left", "_right"))
                    ),
                    validate=stage.get("validate"),
                )

                dataframe = result["dataframe"]
                statistics = result["statistics"]

                working_datasets[output_name] = dataframe
                last_output = output_name
                output_rows = len(dataframe)

            # ---------------------------------------------------------
            # CONCATENATION
            # ---------------------------------------------------------
            elif operation == "concatenate":
                source_names = stage.get("datasets")

                if not isinstance(source_names, list) or len(source_names) < 2:
                    raise ValueError(
                        "Concatenation requires at least two dataset names."
                    )

                source_frames = [
                    _require_dataset(
                        working_datasets, name, "datasets"
                    )
                    for name in source_names
                ]

                output_name = _require_output_name(stage)
                input_rows = sum(len(frame) for frame in source_frames)

                result = concatenate_datasets(
                    datasets=source_frames,
                    schema_policy=stage.get("schema_policy", "union"),
                    deduplicate=stage.get("deduplicate", False),
                    deduplicate_subset=stage.get("deduplicate_subset"),
                    source_column=stage.get("source_column"),
                    source_names=source_names,
                    ignore_index=stage.get("ignore_index", True),
                )

                dataframe = result["dataframe"]
                statistics = result["statistics"]

                working_datasets[output_name] = dataframe
                last_output = output_name
                output_rows = len(dataframe)

            # ---------------------------------------------------------
            # ENTITY RESOLUTION ANALYSIS
            # ---------------------------------------------------------
            elif operation == "entity_resolution":
                source_name = stage.get("dataset")
                source = _require_dataset(
                    working_datasets, source_name, "dataset"
                )

                input_rows = len(source)

                report = build_resolution_report(
                    dataframe=source,
                    fields=stage.get("fields", []),
                    threshold=stage.get("threshold", 0.85),
                    weights=stage.get("weights"),
                    max_comparisons=stage.get(
                        "max_comparisons", 100000
                    ),
                )

                report_name = stage.get(
                    "report_name", f"{stage_name}_report"
                )
                reports[report_name] = report
                output_rows = len(source)
                statistics = report["summary"]

            # ---------------------------------------------------------
            # CONFLICT DETECTION
            # ---------------------------------------------------------
            elif operation == "detect_conflicts":
                source_name = stage.get("dataset")
                source = _require_dataset(
                    working_datasets, source_name, "dataset"
                )

                input_rows = len(source)

                report = detect_conflicts(
                    dataframe=source,
                    entity_keys=stage.get("entity_keys", []),
                    fields=stage.get("fields", []),
                    source_column=stage.get("source_column"),
                )

                report_name = stage.get(
                    "report_name", f"{stage_name}_report"
                )
                reports[report_name] = report
                output_rows = len(source)
                statistics = report["statistics"]

            # ---------------------------------------------------------
            # CONFLICT RESOLUTION
            # ---------------------------------------------------------
            elif operation == "resolve_conflicts":
                source_name = stage.get("dataset")
                source = _require_dataset(
                    working_datasets, source_name, "dataset"
                )
                output_name = _require_output_name(stage)

                input_rows = len(source)

                result = resolve_conflicts(
                    dataframe=source,
                    entity_keys=stage.get("entity_keys", []),
                    fields=stage.get("fields", []),
                    strategy=stage.get("strategy", "manual"),
                    source_column=stage.get("source_column"),
                    source_priority=stage.get("source_priority"),
                    timestamp_column=stage.get("timestamp_column"),
                )

                dataframe = result["dataframe"]
                statistics = result["statistics"]

                working_datasets[output_name] = dataframe
                last_output = output_name
                output_rows = len(dataframe)

                report_name = stage.get(
                    "report_name", f"{stage_name}_audit"
                )
                reports[report_name] = {
                    "audit_trail": result["audit_trail"],
                    "statistics": result["statistics"],
                }

            stage_results.append(
                _stage_result(
                    index=index,
                    name=stage_name,
                    operation=operation,
                    status="completed",
                    input_rows=input_rows,
                    output_rows=output_rows,
                    statistics=statistics,
                )
            )

            completed_count += 1

        except Exception as exc:
            failed_stage = stage_name

            stage_results.append(
                _stage_result(
                    index=index,
                    name=stage_name,
                    operation=operation,
                    status="failed",
                    error=f"{type(exc).__name__}: {exc}",
                )
            )
            break

    selected_final = final_dataset or last_output

    if selected_final not in working_datasets:
        final_error = (
            f"Final dataset '{selected_final}' was not found."
        )
        status = "failed"
        if failed_stage is None:
            failed_stage = "final_dataset_validation"
    else:
        final_error = None
        status = (
            "failed"
            if failed_stage is not None
            else "completed"
        )

    final_frame = (
        working_datasets[selected_final].copy(deep=True)
        if selected_final in working_datasets
        else None
    )

    return {
        "status": status,
        "final_dataset_name": (
            selected_final if final_frame is not None else None
        ),
        "dataframe": final_frame,
        "datasets": working_datasets,
        "reports": reports,
        "execution_report": {
            "total_stages": len(stages),
            "completed_stages": completed_count,
            "failed_stage": failed_stage,
            "status": status,
            "stages": stage_results,
            "final_dataset": selected_final,
            "error": final_error,
        },
    }
