import pandas as pd


VALID_METHODS = {"iqr", "zscore"}
VALID_TREATMENTS = {"none", "remove", "cap"}


def detect_outliers(
    dataframe: pd.DataFrame,
    selected_columns=None,
    method="iqr",
    iqr_multiplier=1.5,
    zscore_threshold=3.0,
):
    """Detect numeric outliers using IQR or Z-score."""

    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if method not in VALID_METHODS:
        raise ValueError(f"Unsupported outlier detection method: {method}")

    if iqr_multiplier <= 0 or zscore_threshold <= 0:
        raise ValueError("Outlier thresholds must be greater than zero.")

    if selected_columns is None:
        columns = dataframe.select_dtypes(include="number").columns.tolist()
    else:
        if not isinstance(selected_columns, list) or not selected_columns:
            raise ValueError("selected_columns must be a non-empty list.")

        missing = [
            column for column in selected_columns
            if column not in dataframe.columns
        ]
        if missing:
            raise ValueError(f"Columns not found: {missing}")

        columns = selected_columns

    column_masks = {}
    boundaries = {}
    issues = []

    for column in columns:
        if not pd.api.types.is_numeric_dtype(dataframe[column]):
            issues.append({
                "code": "NON_NUMERIC_OUTLIER_COLUMN",
                "title": "Non-numeric column skipped",
                "description": f"Column '{column}' is not numeric.",
                "severity": "info",
                "affected_columns": [column],
                "affected_rows": 0,
            })
            continue

        values = dataframe[column]
        valid = values.dropna()

        if method == "iqr":
            q1 = valid.quantile(0.25)
            q3 = valid.quantile(0.75)
            iqr = q3 - q1

            lower = q1 - iqr_multiplier * iqr
            upper = q3 + iqr_multiplier * iqr

            mask = values.notna() & (
                (values < lower) | (values > upper)
            )

        else:
            mean = valid.mean()
            std = valid.std(ddof=0)

            if pd.isna(std) or std == 0:
                lower = mean
                upper = mean
                mask = pd.Series(False, index=dataframe.index)
            else:
                lower = mean - zscore_threshold * std
                upper = mean + zscore_threshold * std

                zscores = (values - mean).abs() / std
                mask = values.notna() & (zscores > zscore_threshold)

        column_masks[column] = mask

        boundaries[column] = {
            "lower": float(lower) if pd.notna(lower) else None,
            "upper": float(upper) if pd.notna(upper) else None,
        }

    if column_masks:
        combined_mask = pd.DataFrame(
            column_masks, index=dataframe.index
        ).any(axis=1)
    else:
        combined_mask = pd.Series(False, index=dataframe.index)

    column_counts = {
        column: int(mask.sum())
        for column, mask in column_masks.items()
    }

    return {
        "method": method,
        "column_masks": column_masks,
        "combined_mask": combined_mask,
        "boundaries": boundaries,
        "column_counts": column_counts,
        "total_outlier_cells": int(sum(column_counts.values())),
        "affected_rows": int(combined_mask.sum()),
        "issues": issues,
    }


def apply_outlier_treatment(
    dataframe: pd.DataFrame,
    treatment="none",
    method="iqr",
    selected_columns=None,
    iqr_multiplier=1.5,
    zscore_threshold=3.0,
):
    """Detect and optionally remove or cap numeric outliers."""

    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if treatment not in VALID_TREATMENTS:
        raise ValueError(f"Unsupported treatment: {treatment}")

    original = dataframe.copy(deep=True)
    cleaned = dataframe.copy(deep=True)

    detection = detect_outliers(
        dataframe=original,
        selected_columns=selected_columns,
        method=method,
        iqr_multiplier=iqr_multiplier,
        zscore_threshold=zscore_threshold,
    )

    detected_rows = detection["affected_rows"]
    detected_cells = detection["total_outlier_cells"]

    if treatment == "remove":
        cleaned = cleaned.loc[
            ~detection["combined_mask"]
        ].copy()

    elif treatment == "cap":
        for column, mask in detection["column_masks"].items():
            lower = detection["boundaries"][column]["lower"]
            upper = detection["boundaries"][column]["upper"]

            if lower is not None and upper is not None:
                cleaned.loc[mask, column] = (
                    cleaned.loc[mask, column].clip(
                        lower=lower, upper=upper
                    )
                )

    after_detection = detect_outliers(
        dataframe=cleaned,
        selected_columns=[
            column for column in detection["column_masks"]
        ] or None,
        method=method,
        iqr_multiplier=iqr_multiplier,
        zscore_threshold=zscore_threshold,
    )

    operation = {
        "operation_type": "outlier_treatment",
        "method": method,
        "treatment": treatment,
        "selected_columns": list(detection["column_masks"].keys()),
        "input_rows": int(len(original)),
        "output_rows": int(len(cleaned)),
        "detected_rows": detected_rows,
        "detected_cells": detected_cells,
        "affected_rows": (
            int(len(original) - len(cleaned))
            if treatment == "remove"
            else detected_rows
        ),
        "status": "completed",
    }

    issues = list(detection["issues"])

    if detected_rows:
        issues.append({
            "code": "OUTLIERS_DETECTED",
            "title": "Outlier values detected",
            "description": (
                f"{detected_cells} outlier cells were detected "
                f"across {detected_rows} rows."
            ),
            "severity": "warning",
            "affected_columns": list(detection["column_masks"].keys()),
            "affected_rows": detected_rows,
            "recommendation": (
                "Review the detected outliers and select an appropriate "
                "treatment strategy."
            ),
        })

    return {
        "success": True,
        "dataframe": cleaned,
        "operation": operation,
        "issues": issues,
        "summary": {
            "method": method,
            "treatment": treatment,
            "outliers_detected": detected_cells,
            "affected_rows": detected_rows,
            "outliers_remaining": after_detection["total_outlier_cells"],
            "rows_removed": int(len(original) - len(cleaned)),
            "rows_remaining": int(len(cleaned)),
            "column_counts": detection["column_counts"],
            "boundaries": detection["boundaries"],
        },
    }
