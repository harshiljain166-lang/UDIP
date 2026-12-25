from typing import Any

import pandas as pd

from app.data_quality.models import QualityIssue


def _validate_columns(dataframe: pd.DataFrame, columns: list[str]) -> None:
    if not columns:
        raise ValueError("At least one column must be specified.")

    missing = [column for column in columns if column not in dataframe.columns]

    if missing:
        raise ValueError(f"Columns not found: {missing}")


def _safe_value(value: Any) -> Any:
    if value is None:
        return None

    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass

    if hasattr(value, "item"):
        try:
            return value.item()
        except (ValueError, TypeError):
            pass

    return value


def _analyze_duplicates(
    dataframe: pd.DataFrame,
    columns: list[str],
    detection_type: str,
) -> dict:
    _validate_columns(dataframe, columns)

    total_rows = len(dataframe)

    duplicate_mask = dataframe.duplicated(
        subset=columns,
        keep="first",
    )

    duplicate_positions = [
        int(position)
        for position, is_duplicate in enumerate(duplicate_mask.tolist())
        if is_duplicate
    ]

    duplicated_groups = []

    grouped = dataframe.groupby(
        columns,
        dropna=False,
        sort=False,
    )

    for _, group in grouped:
        if len(group) <= 1:
            continue

        positions = [int(position) for position in group.index.tolist()]

        # Use DataFrame positions rather than index labels.
        positions = [
            int(position)
            for position in range(total_rows)
            if dataframe.iloc[position][columns].equals(
                group.iloc[0][columns]
            )
        ]

        first_position = positions[0]

        duplicated_groups.append({
            "first_occurrence_position": first_position,
            "duplicate_positions": positions[1:],
            "occurrences": len(positions),
            "sample_record": {
                str(column): _safe_value(group.iloc[0][column])
                for column in columns
            },
        })

    duplicate_count = len(duplicate_positions)

    duplicate_percentage = (
        duplicate_count / total_rows * 100
        if total_rows else 0.0
    )

    issue = None

    if duplicate_count:
        issue = QualityIssue(
            code="DUPLICATE_RECORDS",
            title=f"Duplicate records detected ({detection_type})",
            description=(
                f"{duplicate_count} repeated rows were detected "
                f"out of {total_rows} total rows."
            ),
            severity="warning",
            affected_columns=[str(column) for column in columns],
            affected_rows=duplicate_count,
            sample_values=[
                group["sample_record"]
                for group in duplicated_groups[:5]
            ],
            recommendation=(
                "Review duplicate records and determine whether "
                "they represent repeated transactions, valid "
                "events, or accidental duplicate entries."
            ),
        )

    return {
        "detection_type": detection_type,
        "columns_used": [str(column) for column in columns],
        "total_rows": total_rows,
        "duplicate_rows": duplicate_count,
        "unique_rows": total_rows - duplicate_count,
        "duplicate_percentage": round(duplicate_percentage, 2),
        "duplicate_positions": duplicate_positions,
        "duplicate_groups": duplicated_groups,
        "issue": issue,
    }


def detect_duplicate_rows(dataframe: pd.DataFrame) -> dict:
    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if len(dataframe.columns) == 0:
        raise ValueError("DataFrame must contain at least one column.")

    return _analyze_duplicates(
        dataframe,
        list(dataframe.columns),
        "exact_row",
    )


def detect_duplicates_by_columns(
    dataframe: pd.DataFrame,
    columns: list[str],
) -> dict:
    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    return _analyze_duplicates(
        dataframe,
        columns,
        "selected_columns",
    )


def detect_composite_key_duplicates(
    dataframe: pd.DataFrame,
    key_columns: list[str],
) -> dict:
    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    return _analyze_duplicates(
        dataframe,
        key_columns,
        "composite_key",
    )
