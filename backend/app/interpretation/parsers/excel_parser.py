
from pathlib import Path
from datetime import date, datetime

import pandas as pd


def json_safe(value):
    """Convert Pandas and Python values into JSON-safe values."""

    if value is None:
        return None

    if pd.isna(value):
        return None

    if hasattr(value, "item"):
        value = value.item()

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, (str, int, float, bool)):
        return value

    return str(value)


def interpret_excel(
    file_path: str | Path,
    preview_rows: int = 10
) -> dict:

    path = Path(file_path)

    if not path.exists() or not path.is_file():
        raise FileNotFoundError(
            f"Excel file not found: {path}"
        )

    if path.suffix.lower() != ".xlsx":
        raise ValueError(
            "The supplied file is not an XLSX file."
        )

    if not 1 <= preview_rows <= 100:
        raise ValueError(
            "preview_rows must be between 1 and 100."
        )

    try:
        sheets = []

        # Automatically close the workbook after processing.
        with pd.ExcelFile(
            path,
            engine="openpyxl"
        ) as workbook:

            for sheet_name in workbook.sheet_names:

                dataframe = pd.read_excel(
                    workbook,
                    sheet_name=sheet_name
                )

                schema = []

                for column in dataframe.columns:
                    series = dataframe[column]

                    schema.append({
                        "column_name": str(column),
                        "data_type": str(series.dtype),
                        "nullable": bool(series.isna().any()),
                        "missing_values": int(series.isna().sum()),
                        "unique_values": int(series.nunique())
                    })

                missing_values = {
                    str(column): int(count)
                    for column, count
                    in dataframe.isna().sum().items()
                }

                preview = dataframe.head(
                    preview_rows
                ).to_dict(orient="records")

                preview = [
                    {
                        str(key): json_safe(value)
                        for key, value in row.items()
                    }
                    for row in preview
                ]

                summary = dataframe.describe(
                    include="all"
                ).to_dict()

                statistical_summary = {
                    str(column): {
                        str(metric): json_safe(value)
                        for metric, value in metrics.items()
                    }
                    for column, metrics in summary.items()
                }

                sheets.append({
                    "sheet_name": sheet_name,
                    "metadata": {
                        "row_count": int(dataframe.shape[0]),
                        "column_count": int(dataframe.shape[1]),
                        "duplicate_rows": int(
                            dataframe.duplicated().sum()
                        )
                    },
                    "schema": schema,
                    "missing_values": missing_values,
                    "preview": preview,
                    "statistical_summary": statistical_summary
                })

        return {
            "filename": path.name,
            "format": "excel",
            "status": "interpreted",
            "metadata": {
                "sheet_count": len(sheets),
                "file_size_bytes": path.stat().st_size
            },
            "sheets": sheets
        }

    except (FileNotFoundError, ValueError):
        raise

    except Exception as error:
        raise ValueError(
            f"Excel interpretation failed: {error}"
        ) from error
