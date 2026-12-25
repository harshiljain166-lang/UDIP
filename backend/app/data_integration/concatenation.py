from typing import Any, Sequence

import pandas as pd


SUPPORTED_SCHEMA_POLICIES = {"union", "strict", "intersection"}


def _validate_datasets(datasets: Sequence[pd.DataFrame]) -> None:
    if not isinstance(datasets, (list, tuple)):
        raise TypeError("datasets must be a list or tuple of DataFrames.")

    if len(datasets) < 2:
        raise ValueError("At least two datasets are required.")

    for index, dataframe in enumerate(datasets):
        if not isinstance(dataframe, pd.DataFrame):
            raise TypeError(f"Dataset {index} is not a DataFrame.")

        if dataframe.columns.duplicated().any():
            raise ValueError(
                f"Dataset {index} contains duplicate column names."
            )

        if not all(isinstance(column, str) for column in dataframe.columns):
            raise ValueError(
                f"Dataset {index} contains non-string column names."
            )


def _resolve_columns(
    datasets: Sequence[pd.DataFrame],
    schema_policy: str,
) -> list[str]:
    if schema_policy not in SUPPORTED_SCHEMA_POLICIES:
        raise ValueError(
            f"Unsupported schema policy: {schema_policy}. "
            f"Supported policies: {sorted(SUPPORTED_SCHEMA_POLICIES)}"
        )

    column_sets = [set(dataframe.columns) for dataframe in datasets]

    if schema_policy == "strict":
        first_columns = list(datasets[0].columns)
        expected = set(first_columns)

        for index, columns in enumerate(column_sets[1:], start=1):
            if columns != expected:
                raise ValueError(
                    f"Dataset {index} has a different schema."
                )

        return first_columns

    if schema_policy == "intersection":
        common = set.intersection(*column_sets)
        return [
            column for column in datasets[0].columns
            if column in common
        ]

    # Union policy: preserve first-seen column order.
    columns = []
    seen = set()

    for dataframe in datasets:
        for column in dataframe.columns:
            if column not in seen:
                columns.append(column)
                seen.add(column)

    return columns


def concatenate_datasets(
    datasets: Sequence[pd.DataFrame],
    schema_policy: str = "union",
    deduplicate: bool = False,
    deduplicate_subset: list[str] | None = None,
    source_column: str | None = None,
    source_names: list[str] | None = None,
    ignore_index: bool = True,
) -> dict[str, Any]:
    """
    Combine multiple DataFrames row-wise.

    schema_policy:
        union        -> include all columns
        strict       -> require identical column sets
        intersection -> retain only common columns

    deduplicate:
        Remove duplicate rows when True.

    source_column:
        Optional column identifying the originating dataset.

    Returns:
        {
            "dataframe": combined DataFrame,
            "statistics": execution statistics
        }
    """

    _validate_datasets(datasets)

    if not isinstance(deduplicate, bool):
        raise TypeError("deduplicate must be a boolean.")

    if not isinstance(ignore_index, bool):
        raise TypeError("ignore_index must be a boolean.")

    if source_column is not None:
        if not isinstance(source_column, str) or not source_column.strip():
            raise ValueError("source_column must be a non-empty string.")

    if source_names is not None:
        if len(source_names) != len(datasets):
            raise ValueError(
                "source_names count must equal the dataset count."
            )

        if not all(
            isinstance(name, str) and name.strip()
            for name in source_names
        ):
            raise ValueError(
                "Every source name must be a non-empty string."
            )

    columns = _resolve_columns(datasets, schema_policy)

    if deduplicate_subset is not None:
        if not isinstance(deduplicate_subset, list):
            raise TypeError("deduplicate_subset must be a list.")

        if not deduplicate_subset:
            raise ValueError("deduplicate_subset cannot be empty.")

        if len(deduplicate_subset) != len(set(deduplicate_subset)):
            raise ValueError("deduplicate_subset contains duplicates.")

        missing_subset = [
            column for column in deduplicate_subset
            if column not in columns
        ]

        if missing_subset:
            raise ValueError(
                f"Deduplication columns not found: {missing_subset}"
            )

    if source_column is not None and source_column in columns:
        raise ValueError(
            f"Source tracking column already exists: {source_column}"
        )

    input_rows = [len(dataframe) for dataframe in datasets]
    total_input_rows = sum(input_rows)

    aligned_frames = []

    for index, dataframe in enumerate(datasets):
        aligned = dataframe.reindex(columns=columns)

        if source_column is not None:
            aligned = aligned.copy()
            name = (
                source_names[index]
                if source_names is not None
                else f"dataset_{index + 1}"
            )
            aligned[source_column] = name

        aligned_frames.append(aligned)

    result = pd.concat(
        aligned_frames,
        axis=0,
        ignore_index=ignore_index,
        sort=False,
    )

    rows_before_deduplication = len(result)

    if deduplicate:
        subset = deduplicate_subset

        if source_column is not None and subset is None:
            # Source tracking should not prevent otherwise identical
            # records from being identified as duplicates.
            subset = columns

        result = result.drop_duplicates(
            subset=subset,
            keep="first",
        )

    duplicate_rows_removed = (
        rows_before_deduplication - len(result)
    )

    source_counts = {}

    if source_column is not None:
        source_counts = {
            str(name): int(count)
            for name, count in result[source_column].value_counts(
                dropna=False
            ).items()
        }

    statistics = {
        "operation": "concatenation",
        "schema_policy": schema_policy,
        "dataset_count": len(datasets),
        "input_rows": total_input_rows,
        "input_rows_by_dataset": input_rows,
        "output_rows": len(result),
        "input_column_count": [
            len(dataframe.columns) for dataframe in datasets
        ],
        "output_column_count": len(result.columns),
        "output_columns": list(result.columns),
        "deduplication_enabled": deduplicate,
        "duplicate_rows_removed": duplicate_rows_removed,
        "source_tracking_enabled": source_column is not None,
        "source_counts": source_counts,
    }

    return {
        "dataframe": result.reset_index(drop=True),
        "statistics": statistics,
    }


def union_all(datasets, **kwargs):
    return concatenate_datasets(
        datasets,
        deduplicate=False,
        **kwargs,
    )


def union_distinct(datasets, **kwargs):
    return concatenate_datasets(
        datasets,
        deduplicate=True,
        **kwargs,
    )


def merge_datasets(datasets, **kwargs):
    return concatenate_datasets(datasets, **kwargs)
