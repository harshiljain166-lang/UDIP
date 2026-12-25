import re
import unicodedata

import pandas as pd


VALID_CASE_MODES = {"none", "lower", "upper", "title"}


def standardize_text(
    value,
    trim_whitespace=True,
    normalize_spaces=True,
    case_normalization="none",
    remove_special_characters=False,
    remove_punctuation=False,
    normalize_unicode=True,
    replacements=None,
):
    """Standardize one text value."""

    if pd.isna(value):
        return value

    if not isinstance(value, str):
        return value

    result = value

    if normalize_unicode:
        result = unicodedata.normalize("NFKC", result)

    if trim_whitespace:
        result = result.strip()

    if normalize_spaces:
        result = re.sub(r"\s+", " ", result)

    if remove_punctuation:
        result = "".join(
            char for char in result
            if not unicodedata.category(char).startswith("P")
        )

    if remove_special_characters:
        result = "".join(
            char for char in result
            if char.isalnum() or char.isspace()
        )

    if replacements:
        for old, new in replacements.items():
            result = result.replace(str(old), str(new))

    if case_normalization == "lower":
        result = result.lower()
    elif case_normalization == "upper":
        result = result.upper()
    elif case_normalization == "title":
        result = result.title()
    elif case_normalization != "none":
        raise ValueError(
            f"Unsupported case normalization: {case_normalization}"
        )

    return result


def apply_text_standardization(
    dataframe: pd.DataFrame,
    selected_columns=None,
    trim_whitespace=True,
    normalize_spaces=True,
    case_normalization="none",
    remove_special_characters=False,
    remove_punctuation=False,
    normalize_unicode=True,
    replacements=None,
):
    """Standardize text columns and return operation statistics."""

    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if case_normalization not in VALID_CASE_MODES:
        raise ValueError(
            f"Unsupported case normalization: {case_normalization}"
        )

    original = dataframe.copy(deep=True)
    cleaned = dataframe.copy(deep=True)

    if selected_columns is None:
        columns = [
            column for column in cleaned.columns
            if (
                pd.api.types.is_object_dtype(cleaned[column].dtype)
                or isinstance(cleaned[column].dtype, pd.StringDtype)
            )
        ]
    else:
        if not isinstance(selected_columns, list) or not selected_columns:
            raise ValueError("selected_columns must be a non-empty list.")

        missing = [
            column for column in selected_columns
            if column not in cleaned.columns
        ]

        if missing:
            raise ValueError(f"Columns not found: {missing}")

        columns = selected_columns

    operations = []
    issues = []

    for column in columns:
        if not (
            pd.api.types.is_object_dtype(cleaned[column].dtype)
            or isinstance(cleaned[column].dtype, pd.StringDtype)
        ):
            issues.append({
                "code": "NON_TEXT_COLUMN_SKIPPED",
                "title": "Non-text column skipped",
                "description": f"Column '{column}' is not a text column.",
                "severity": "info",
                "affected_columns": [column],
                "affected_rows": 0,
            })
            continue

        before = cleaned[column].copy(deep=True)

        converted = before.map(
            lambda value: standardize_text(
                value=value,
                trim_whitespace=trim_whitespace,
                normalize_spaces=normalize_spaces,
                case_normalization=case_normalization,
                remove_special_characters=remove_special_characters,
                remove_punctuation=remove_punctuation,
                normalize_unicode=normalize_unicode,
                replacements=replacements,
            )
        )

        cleaned[column] = converted

        changed_mask = (
            before.fillna("__UDIP_NULL__")
            != converted.fillna("__UDIP_NULL__")
        )

        changed_count = int(changed_mask.sum())

        operations.append({
            "operation_type": "text_standardization",
            "column": column,
            "input_values": int(before.notna().sum()),
            "changed_values": changed_count,
            "unchanged_values": int(before.notna().sum()) - changed_count,
            "status": "completed",
        })

    total_changed = sum(
        operation["changed_values"] for operation in operations
    )

    return {
        "success": True,
        "dataframe": cleaned,
        "operations": operations,
        "issues": issues,
        "summary": {
            "columns_processed": len(operations),
            "total_values_changed": total_changed,
            "before": {
                column: int(original[column].notna().sum())
                for column in columns
            },
            "after": {
                column: int(cleaned[column].notna().sum())
                for column in columns
            },
            "before_dtypes": {
                column: str(dtype)
                for column, dtype in original.dtypes.items()
            },
            "after_dtypes": {
                column: str(dtype)
                for column, dtype in cleaned.dtypes.items()
            },
        },
    }
