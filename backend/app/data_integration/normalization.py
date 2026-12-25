import pandas as pd

from app.data_integration.column_mapping import validate_column_mapping


SUPPORTED_TARGET_TYPES = {
    "string", "integer", "number", "float",
    "boolean", "datetime", "date",
}


def apply_column_mapping(
    dataframe: pd.DataFrame,
    mapping: list[dict],
    include_unmapped: bool = False,
) -> pd.DataFrame:
    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("dataframe must be a pandas DataFrame.")

    source_columns = list(dataframe.columns)
    target_columns = [
        item["target_column"] for item in mapping
    ]

    validation = validate_column_mapping(
        mapping,
        source_columns,
        target_columns,
    )
    if not validation["valid"]:
        raise ValueError("; ".join(validation["errors"]))

    rename_map = {
        item["source_column"]: item["target_column"]
        for item in mapping
    }

    if include_unmapped:
        output = dataframe.rename(columns=rename_map).copy()
    else:
        selected = [
            item["source_column"] for item in mapping
        ]
        output = dataframe[selected].rename(
            columns=rename_map
        ).copy()

    if output.columns.duplicated().any():
        duplicates = output.columns[
            output.columns.duplicated()
        ].tolist()
        raise ValueError(
            f"Column mapping creates duplicate target names: {duplicates}"
        )

    return output


def _convert_column(series: pd.Series, target_type: str) -> pd.Series:
    target_type = str(target_type).lower()

    if target_type not in SUPPORTED_TARGET_TYPES:
        raise ValueError(f"Unsupported target type: {target_type}")

    if target_type == "string":
        return series.astype("string")

    if target_type == "integer":
        numeric = pd.to_numeric(series, errors="raise")
        non_null = numeric.dropna()
        if not ((non_null % 1) == 0).all():
            raise ValueError("Non-integral values cannot be converted to integer.")
        return numeric.astype("Int64")

    if target_type in {"number", "float"}:
        return pd.to_numeric(series, errors="raise").astype("Float64")

    if target_type == "boolean":
        true_values = {"true", "1", "yes", "y"}
        false_values = {"false", "0", "no", "n"}

        def convert(value):
            if pd.isna(value):
                return pd.NA
            if isinstance(value, bool):
                return value
            normalized = str(value).strip().lower()
            if normalized in true_values:
                return True
            if normalized in false_values:
                return False
            raise ValueError(f"Invalid boolean value: {value}")

        return series.map(convert).astype("boolean")

    if target_type in {"datetime", "date"}:
        return pd.to_datetime(series, errors="raise")

    raise ValueError(f"Unsupported target type: {target_type}")


def normalize_dataframe(
    dataframe: pd.DataFrame,
    mapping: list[dict],
    target_schema: list[dict] | None = None,
    missing_column_policy: str = "add_null",
    extra_column_policy: str = "drop",
) -> pd.DataFrame:
    if missing_column_policy not in {"add_null", "error"}:
        raise ValueError(
            "missing_column_policy must be 'add_null' or 'error'."
        )

    if extra_column_policy not in {"drop", "preserve"}:
        raise ValueError(
            "extra_column_policy must be 'drop' or 'preserve'."
        )

    output = apply_column_mapping(
        dataframe,
        mapping,
        include_unmapped=(extra_column_policy == "preserve"),
    )

    target_schema = target_schema or []
    target_names = []

    for column in target_schema:
        name = column.get("name", column.get("column_name"))
        if not name:
            raise ValueError("Every target schema column needs a name.")
        target_names.append(str(name))

    if len(target_names) != len(set(target_names)):
        raise ValueError("Target schema contains duplicate column names.")

    missing = [name for name in target_names if name not in output.columns]

    if missing and missing_column_policy == "error":
        raise ValueError(f"Missing target columns: {missing}")

    for name in missing:
        output[name] = pd.NA

    for column in target_schema:
        name = str(column.get("name", column.get("column_name")))
        data_type = column.get("data_type")

        if data_type:
            output[name] = _convert_column(output[name], data_type)

        if column.get("nullable") is False and output[name].isna().any():
            raise ValueError(
                f"Non-nullable target column contains missing values: {name}"
            )

    if target_names:
        if extra_column_policy == "drop":
            output = output[target_names]
        else:
            remaining = [
                name for name in output.columns
                if name not in target_names
            ]
            output = output[target_names + remaining]

    return output.reset_index(drop=True)
