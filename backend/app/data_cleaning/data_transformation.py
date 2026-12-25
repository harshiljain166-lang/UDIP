import numpy as np
import pandas as pd


NUMERIC_TRANSFORMS = {
    "log1p",
    "sqrt",
    "square",
    "minmax",
    "standardize",
    "normalize",
    "bin",
}

ENCODING_TRANSFORMS = {"label_encode", "one_hot"}
VALID_TRANSFORMS = NUMERIC_TRANSFORMS | ENCODING_TRANSFORMS


def _get_transform_specification(specification):
    if isinstance(specification, str):
        return specification, {}

    if isinstance(specification, dict):
        method = specification.get("method")
        options = {
            key: value
            for key, value in specification.items()
            if key != "method"
        }
        return method, options

    raise ValueError("Each transformation must be a string or dictionary.")


def apply_transformations(
    dataframe: pd.DataFrame,
    transformations: dict,
    selected_columns=None,
) -> dict:
    """Apply configured data transformations without mutating the input."""

    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if not isinstance(transformations, dict) or not transformations:
        raise ValueError("transformations must be a non-empty dictionary.")

    if selected_columns is not None:
        if not isinstance(selected_columns, list) or not selected_columns:
            raise ValueError("selected_columns must be a non-empty list.")

        missing = [
            column for column in selected_columns
            if column not in dataframe.columns
        ]
        if missing:
            raise ValueError(f"Columns not found: {missing}")

        transformations = {
            column: transformations[column]
            for column in selected_columns
            if column in transformations
        }

        if not transformations:
            raise ValueError("No transformations match selected_columns.")

    missing = [
        column for column in transformations
        if column not in dataframe.columns
    ]
    if missing:
        raise ValueError(f"Columns not found: {missing}")

    cleaned = dataframe.copy(deep=True)
    operations = []
    issues = []

    for column, specification in transformations.items():
        method, options = _get_transform_specification(specification)

        if method not in VALID_TRANSFORMS:
            raise ValueError(f"Unsupported transformation: {method}")

        if method in NUMERIC_TRANSFORMS:
            if not pd.api.types.is_numeric_dtype(cleaned[column]):
                raise ValueError(
                    f"Transformation '{method}' requires a numeric "
                    f"column: '{column}'."
                )

            series = cleaned[column].copy()

            if method == "log1p":
                if (series.dropna() < -1).any():
                    raise ValueError(
                        f"Column '{column}' contains values below -1."
                    )
                cleaned[column] = np.log1p(series)

            elif method == "sqrt":
                if (series.dropna() < 0).any():
                    raise ValueError(
                        f"Column '{column}' contains negative values."
                    )
                cleaned[column] = np.sqrt(series)

            elif method == "square":
                cleaned[column] = series ** 2

            elif method == "minmax":
                minimum = series.min()
                maximum = series.max()
                difference = maximum - minimum

                if pd.isna(difference) or difference == 0:
                    cleaned[column] = series.where(series.isna(), 0.0)
                else:
                    cleaned[column] = (
                        (series - minimum) / difference
                    )

            elif method == "standardize":
                mean = series.mean()
                std = series.std(ddof=0)

                if pd.isna(std) or std == 0:
                    cleaned[column] = series.where(series.isna(), 0.0)
                else:
                    cleaned[column] = (series - mean) / std

            elif method == "normalize":
                norm = float(np.sqrt((series.dropna() ** 2).sum()))

                if norm == 0:
                    cleaned[column] = series.where(series.isna(), 0.0)
                else:
                    cleaned[column] = series / norm

            elif method == "bin":
                bins = options.get("bins", 5)
                labels = options.get("labels")

                if isinstance(bins, int) and bins < 1:
                    raise ValueError("bins must be a positive integer.")

                if not isinstance(bins, (int, list)):
                    raise ValueError("bins must be a positive integer or list.")

                if isinstance(bins, list) and len(bins) < 2:
                    raise ValueError("A bin-edge list needs at least two values.")

                if labels is not None and (
                    not isinstance(bins, int)
                    and len(labels) != len(bins) - 1
                ):
                    raise ValueError("The number of labels must match the bins.")

                cleaned[column] = pd.cut(
                    series,
                    bins=bins,
                    labels=labels,
                    include_lowest=True,
                )

        elif method == "label_encode":
            codes, categories = pd.factorize(
                cleaned[column], sort=True
            )
            encoded = pd.Series(
                codes.astype(float),
                index=cleaned.index,
            )
            encoded.loc[cleaned[column].isna()] = np.nan
            cleaned[column] = encoded
            options["categories"] = [
                str(category) for category in categories
            ]

        elif method == "one_hot":
            encoded = pd.get_dummies(
                cleaned[column],
                prefix=column,
                dtype=int,
            )
            cleaned = cleaned.drop(columns=[column])
            cleaned = pd.concat([cleaned, encoded], axis=1)
            options["created_columns"] = encoded.columns.tolist()

        operations.append({
            "operation_type": "feature_transformation",
            "column": column,
            "method": method,
            "options": options,
            "status": "completed",
        })

    return {
        "success": True,
        "dataframe": cleaned,
        "operations": operations,
        "issues": issues,
        "summary": {
            "columns_transformed": len(operations),
            "transformations_applied": [
                operation["method"] for operation in operations
            ],
            "input_rows": len(dataframe),
            "output_rows": len(cleaned),
            "input_columns": len(dataframe.columns),
            "output_columns": len(cleaned.columns),
        },
    }
