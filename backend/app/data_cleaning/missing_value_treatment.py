from app.data_cleaning.models import (
    CleaningConfiguration,
    CleaningIssue,
    CleaningOperation,
)

import pandas as pd
from pandas.api.types import is_bool_dtype, is_numeric_dtype


def build_missing_mask(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Detect null, NaN, NaT, empty and whitespace-only values."""

    mask = dataframe.isna().copy()

    for column in dataframe.columns:
        blank_mask = dataframe[column].map(
            lambda value: isinstance(value, str) and not value.strip()
        )
        mask[column] = mask[column] | blank_mask

    return mask


def analyze_missing_values_before_after(
    dataframe: pd.DataFrame,
) -> dict:
    """Return dataset-level and column-level missing value statistics."""

    mask = build_missing_mask(dataframe)

    total_cells = int(dataframe.shape[0] * dataframe.shape[1])
    missing_cells = int(mask.sum().sum())

    column_statistics = {}

    for column in dataframe.columns:
        missing_count = int(mask[column].sum())
        total_rows = len(dataframe)

        column_statistics[str(column)] = {
            "total_rows": total_rows,
            "missing_count": missing_count,
            "missing_percentage": (
                round(missing_count / total_rows * 100, 2)
                if total_rows else 0.0
            ),
            "non_missing_count": total_rows - missing_count,
        }

    return {
        "total_rows": len(dataframe),
        "total_columns": len(dataframe.columns),
        "total_cells": total_cells,
        "missing_cells": missing_cells,
        "completeness_percentage": (
            round((total_cells - missing_cells) / total_cells * 100, 2)
            if total_cells else 100.0
        ),
        "column_statistics": column_statistics,
    }


def apply_missing_value_treatment(
    dataframe: pd.DataFrame,
    strategy: str = "none",
    selected_columns: list[str] | None = None,
    fill_value=None,
) -> dict:
    """
    Apply missing-value treatment to a copy of the input DataFrame.

    The original DataFrame is never modified.
    """

    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    supported_strategies = {
        "none",
        "drop_rows",
        "fill_mean",
        "fill_median",
        "fill_mode",
        "fill_constant",
    }

    if strategy not in supported_strategies:
        raise ValueError(f"Unsupported missing-value strategy: {strategy}")

    if strategy == "fill_constant" and fill_value is None:
        raise ValueError(
            "fill_constant strategy requires a non-null fill_value."
        )

    working = dataframe.copy(deep=True)

    columns = (
        list(working.columns)
        if not selected_columns
        else list(selected_columns)
    )

    unknown_columns = [
        column for column in columns
        if column not in working.columns
    ]

    if unknown_columns:
        raise ValueError(f"Unknown columns: {unknown_columns}")

    before = analyze_missing_values_before_after(
        working[columns]
    )

    before_rows = len(working)
    affected_rows = 0
    issues = []
    operation_metadata = {}

    if strategy == "none":
        operation_status = "skipped"
        description = "No missing-value treatment requested."

    elif before["missing_cells"] == 0:
        operation_status = "skipped"
        description = "No missing values found in selected columns."

    else:
        # Convert blank and whitespace-only strings into proper nulls
        # in the working copy only.
        for column in columns:
            blank_mask = working[column].map(
                lambda value: isinstance(value, str) and not value.strip()
            )
            working[column] = working[column].mask(blank_mask, pd.NA)

        missing_mask = working[columns].isna()
        affected_rows = int(missing_mask.any(axis=1).sum())

        if strategy == "drop_rows":
            original_count = len(working)
            working = working.dropna(subset=columns).copy()
            affected_rows = original_count - len(working)

            operation_metadata["removed_rows"] = affected_rows
            description = "Removed rows containing missing values."

        elif strategy in {"fill_mean", "fill_median", "fill_mode"}:
            filled_columns = []
            skipped_columns = []

            for column in columns:
                if not working[column].isna().any():
                    continue

                series = working[column]

                if strategy in {"fill_mean", "fill_median"}:
                    if (
                        not is_numeric_dtype(series)
                        or is_bool_dtype(series)
                    ):
                        skipped_columns.append(column)
                        continue

                    numeric_values = pd.to_numeric(
                        series, errors="coerce"
                    )

                    if strategy == "fill_mean":
                        fill = numeric_values.mean()
                    else:
                        fill = numeric_values.median()

                    if pd.isna(fill):
                        skipped_columns.append(column)
                        continue

                else:
                    modes = series.mode(dropna=True)

                    if modes.empty:
                        skipped_columns.append(column)
                        continue

                    fill = modes.iloc[0]

                working[column] = series.fillna(fill)
                filled_columns.append(column)

            operation_metadata["filled_columns"] = filled_columns
            operation_metadata["skipped_columns"] = skipped_columns

            for column in skipped_columns:
                issues.append(
                    CleaningIssue(
                        code="MISSING_VALUE_COLUMN_SKIPPED",
                        title="Column skipped during imputation",
                        description=(
                            f"Column '{column}' could not be safely "
                            f"processed using {strategy}."
                        ),
                        severity="warning",
                        affected_columns=[str(column)],
                        recommendation=(
                            "Choose a suitable strategy for this column."
                        ),
                    )
                )

            description = (
                f"Applied {strategy} imputation to compatible columns."
            )

        elif strategy == "fill_constant":
            filled_columns = []

            for column in columns:
                if working[column].isna().any():
                    working[column] = working[column].fillna(fill_value)
                    filled_columns.append(column)

            operation_metadata["filled_columns"] = filled_columns
            operation_metadata["fill_value"] = fill_value

            description = "Replaced missing values with a constant."

    after = analyze_missing_values_before_after(
        working[columns]
    )

    if strategy != "none" and before["missing_cells"] > 0:
        if after["missing_cells"] > 0 and not issues:
            issues.append(
                CleaningIssue(
                    code="MISSING_VALUES_REMAIN",
                    title="Missing values remain",
                    description=(
                        f"{after['missing_cells']} missing values remain "
                        "after treatment."
                    ),
                    severity="warning",
                    affected_rows=affected_rows,
                    recommendation=(
                        "Review remaining missing values and select "
                        "an appropriate treatment."
                    ),
                )
            )

    operation = CleaningOperation(
        operation_type="missing_value_treatment",
        status=operation_status if strategy == "none" or before["missing_cells"] == 0
        else "completed",
        description=description,
        affected_columns=[str(column) for column in columns],
        input_rows=before_rows,
        output_rows=len(working),
        affected_rows=affected_rows,
        configuration={
            "strategy": strategy,
            "selected_columns": [str(column) for column in columns],
        },
        metadata=operation_metadata,
    )

    return {
        "success": True,
        "dataframe": working,
        "operation": operation,
        "issues": issues,
        "summary": {
            "strategy": strategy,
            "before": before,
            "after": after,
            "rows_removed": before_rows - len(working),
            "missing_values_resolved": (
                before["missing_cells"] - after["missing_cells"]
            ),
            "remaining_missing_values": after["missing_cells"],
            "original_preserved": True,
        },
    }
