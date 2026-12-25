from typing import Any

import pandas as pd


VALID_STRATEGIES = {"none", "drop_exact", "drop_by_columns"}
VALID_KEEP_OPTIONS = {"first", "last", False}


def analyze_duplicates(dataframe: pd.DataFrame, subset: list[str] | None = None) -> dict:
    """Analyze duplicate records without modifying the original DataFrame."""

    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if subset is not None:
        if not subset:
            raise ValueError("Selected columns cannot be empty.")

        missing_columns = [column for column in subset if column not in dataframe.columns]

        if missing_columns:
            raise ValueError(f"Columns not found: {missing_columns}")

    duplicate_mask = dataframe.duplicated(subset=subset, keep=False)

    return {
        "total_rows": int(len(dataframe)),
        "duplicate_rows": int(duplicate_mask.sum()),
        "unique_rows": int(len(dataframe) - duplicate_mask.sum()),
        "duplicate_percentage": (
            round(float(duplicate_mask.sum() / len(dataframe) * 100), 2)
            if len(dataframe) else 0.0
        ),
        "duplicate_indices": dataframe.index[duplicate_mask].tolist(),
    }


def apply_duplicate_treatment(
    dataframe: pd.DataFrame,
    strategy: str = "none",
    selected_columns: list[str] | None = None,
    keep: Any = "first",
) -> dict:
    """Detect and remove duplicate records according to the selected strategy."""

    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if strategy not in VALID_STRATEGIES:
        raise ValueError(f"Unsupported duplicate strategy: {strategy}")

    if keep not in VALID_KEEP_OPTIONS:
        raise ValueError("keep must be 'first', 'last', or False.")

    original = dataframe.copy(deep=True)
    working = dataframe.copy(deep=True)

    subset = None

    if strategy == "drop_by_columns":
        if not selected_columns:
            raise ValueError("Selected columns are required for drop_by_columns.")

        missing_columns = [
            column for column in selected_columns
            if column not in working.columns
        ]

        if missing_columns:
            raise ValueError(f"Columns not found: {missing_columns}")

        subset = selected_columns

    elif selected_columns:
        missing_columns = [
            column for column in selected_columns
            if column not in working.columns
        ]

        if missing_columns:
            raise ValueError(f"Columns not found: {missing_columns}")

        subset = selected_columns

    before = analyze_duplicates(original, subset=subset)
    duplicate_mask = working.duplicated(subset=subset, keep=False)

    if strategy == "none":
        cleaned = working.copy(deep=True)
        removed = 0

    else:
        cleaned = working.drop_duplicates(
            subset=subset,
            keep=keep
        ).copy()

        removed = len(working) - len(cleaned)

    after = analyze_duplicates(cleaned, subset=subset)

    issues = []

    if before["duplicate_rows"] > 0:
        issues.append({
            "code": "DUPLICATE_RECORDS_FOUND",
            "title": "Duplicate records detected",
            "description": (
                f'{before["duplicate_rows"]} records belong to duplicate groups.'
            ),
            "severity": "warning",
            "affected_rows": before["duplicate_rows"],
            "recommendation": "Review duplicate records and apply an appropriate strategy.",
        })

    operation = {
        "operation_type": "duplicate_removal",
        "strategy": strategy,
        "keep": keep if keep is not False else "none",
        "selected_columns": subset or [],
        "input_rows": int(len(original)),
        "output_rows": int(len(cleaned)),
        "affected_rows": int(removed),
        "status": "completed",
    }

    summary = {
        "before": before,
        "after": after,
        "duplicates_detected": before["duplicate_rows"],
        "duplicates_removed": int(removed),
        "rows_removed": int(removed),
        "rows_remaining": int(len(cleaned)),
    }

    return {
        "success": True,
        "dataframe": cleaned,
        "operation": operation,
        "issues": issues,
        "summary": summary,
    }
