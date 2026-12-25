
from pathlib import Path

import pandas as pd


def interpret_csv(
    file_path: str | Path,
    preview_rows: int = 10
) -> dict:
    """
    Interpret a CSV file and return standardized
    metadata, schema, quality statistics and preview.
    """

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"CSV file not found: {path}")

    if path.suffix.lower() != ".csv":
        raise ValueError("The supplied file is not a CSV.")

    if preview_rows < 1 or preview_rows > 100:
        raise ValueError("preview_rows must be between 1 and 100.")

    try:
        dataframe = pd.read_csv(path, encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError("CSV must use UTF-8 encoding.") from error
    except pd.errors.EmptyDataError as error:
        raise ValueError("CSV contains no readable data.") from error
    except pd.errors.ParserError as error:
        raise ValueError(f"CSV parsing failed: {error}") from error

    # Infer data types
    schema = []

    for column in dataframe.columns:
        schema.append({
            "column_name": str(column),
            "data_type": str(dataframe[column].dtype),
            "nullable": bool(dataframe[column].isna().any()),
            "missing_values": int(dataframe[column].isna().sum()),
            "unique_values": int(dataframe[column].nunique())
        })

    # Missing-value statistics
    missing_values = {
        str(column): int(count)
        for column, count in dataframe.isna().sum().items()
    }

    # Duplicate rows
    duplicate_count = int(dataframe.duplicated().sum())

    # Data preview
    preview = dataframe.head(preview_rows).to_dict(
        orient="records"
    )

    # Convert non-JSON-native values safely
    preview = [
        {
            str(key): (
                None if pd.isna(value) else
                value.item() if hasattr(value, "item") else value
            )
            for key, value in row.items()
        }
        for row in preview
    ]

    # Statistical summary
    summary = dataframe.describe(
        include="all"
    ).fillna("").to_dict()

    summary = {
        str(column): {
            str(metric): (
                value.item() if hasattr(value, "item") else value
            )
            for metric, value in metrics.items()
        }
        for column, metrics in summary.items()
    }

    return {
        "filename": path.name,
        "format": "csv",
        "status": "interpreted",
        "metadata": {
            "row_count": int(dataframe.shape[0]),
            "column_count": int(dataframe.shape[1]),
            "file_size_bytes": path.stat().st_size,
            "duplicate_rows": duplicate_count
        },
        "schema": schema,
        "missing_values": missing_values,
        "preview": preview,
        "statistical_summary": summary
    }
