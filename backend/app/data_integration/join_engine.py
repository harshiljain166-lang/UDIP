from typing import Any

import pandas as pd


SUPPORTED_JOIN_TYPES = {"inner", "left", "right", "outer"}


def _normalize_keys(value: str | list[str], label: str) -> list[str]:
    if isinstance(value, str):
        keys = [value]
    elif isinstance(value, (list, tuple)):
        keys = list(value)
    else:
        raise TypeError(f"{label} must be a string or list of strings.")

    if not keys:
        raise ValueError(f"{label} cannot be empty.")

    if not all(isinstance(key, str) and key.strip() for key in keys):
        raise ValueError(f"{label} must contain non-empty column names.")

    if len(keys) != len(set(keys)):
        raise ValueError(f"{label} contains duplicate column names.")

    return keys


def execute_join(
    left: pd.DataFrame,
    right: pd.DataFrame,
    left_on: str | list[str],
    right_on: str | list[str] | None = None,
    how: str = "inner",
    suffixes: tuple[str, str] = ("_left", "_right"),
    validate: str | None = None,
) -> dict[str, Any]:
    """
    Execute a relational join between two DataFrames.

    Supported join types:
        inner, left, right, outer

    Returns:
        {
            "dataframe": joined DataFrame,
            "statistics": execution statistics
        }

    Note:
        Pandas considers null join keys equal to other null join keys.
        This differs from standard SQL NULL join semantics.
    """

    if not isinstance(left, pd.DataFrame):
        raise TypeError("left must be a pandas DataFrame.")

    if not isinstance(right, pd.DataFrame):
        raise TypeError("right must be a pandas DataFrame.")

    if how not in SUPPORTED_JOIN_TYPES:
        raise ValueError(
            f"Unsupported join type: {how}. "
            f"Supported types: {sorted(SUPPORTED_JOIN_TYPES)}"
        )

    if left.columns.duplicated().any():
        raise ValueError("Left DataFrame contains duplicate column names.")

    if right.columns.duplicated().any():
        raise ValueError("Right DataFrame contains duplicate column names.")

    left_keys = _normalize_keys(left_on, "left_on")
    right_keys = _normalize_keys(
        right_on if right_on is not None else left_keys,
        "right_on",
    )

    if len(left_keys) != len(right_keys):
        raise ValueError(
            "The number of left and right join keys must be equal."
        )

    missing_left = [key for key in left_keys if key not in left.columns]
    missing_right = [key for key in right_keys if key not in right.columns]

    if missing_left:
        raise ValueError(f"Left join columns not found: {missing_left}")

    if missing_right:
        raise ValueError(f"Right join columns not found: {missing_right}")

    if (
        not isinstance(suffixes, tuple)
        or len(suffixes) != 2
        or not all(isinstance(item, str) for item in suffixes)
    ):
        raise ValueError("suffixes must be a tuple of two strings.")

    # Generate a temporary indicator column that cannot collide
    # with existing user columns.
    indicator_name = "__udip_join_status__"
    while (
        indicator_name in left.columns
        or indicator_name in right.columns
    ):
        indicator_name = "_" + indicator_name

    try:
        result = pd.merge(
            left,
            right,
            how=how,
            left_on=left_keys,
            right_on=right_keys,
            suffixes=suffixes,
            indicator=indicator_name,
            validate=validate,
            sort=False,
        )
    except (ValueError, TypeError, pd.errors.MergeError) as exc:
        raise ValueError(f"Join execution failed: {exc}") from exc

    counts = result[indicator_name].value_counts()

    matched_rows = int(counts.get("both", 0))
    left_only_rows = int(counts.get("left_only", 0))
    right_only_rows = int(counts.get("right_only", 0))

    result = result.drop(columns=[indicator_name])

    if result.columns.duplicated().any():
        raise ValueError(
            "Join generated duplicate output column names. "
            "Choose different suffixes."
        )

    statistics = {
        "join_type": how,
        "left_input_rows": len(left),
        "right_input_rows": len(right),
        "output_rows": len(result),
        "matched_output_rows": matched_rows,
        "left_unmatched_output_rows": left_only_rows,
        "right_unmatched_output_rows": right_only_rows,
        "left_key_columns": left_keys,
        "right_key_columns": right_keys,
        "composite_key": len(left_keys) > 1,
        "validate": validate,
    }

    return {
        "dataframe": result.reset_index(drop=True),
        "statistics": statistics,
    }


def inner_join(left, right, left_on, right_on=None, **kwargs):
    return execute_join(
        left, right, left_on, right_on, how="inner", **kwargs
    )


def left_join(left, right, left_on, right_on=None, **kwargs):
    return execute_join(
        left, right, left_on, right_on, how="left", **kwargs
    )


def right_join(left, right, left_on, right_on=None, **kwargs):
    return execute_join(
        left, right, left_on, right_on, how="right", **kwargs
    )


def full_outer_join(left, right, left_on, right_on=None, **kwargs):
    return execute_join(
        left, right, left_on, right_on, how="outer", **kwargs
    )
