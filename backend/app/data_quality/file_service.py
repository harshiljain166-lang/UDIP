import json
from pathlib import Path

import pandas as pd

from app.data_quality.quality_service import generate_quality_report


SUPPORTED_TABULAR_FORMATS = {".csv", ".xlsx", ".json"}


def load_tabular_dataframe(file_path: str | Path) -> pd.DataFrame:
    path = Path(file_path)

    if not path.exists() or not path.is_file():
        raise FileNotFoundError("Uploaded source file does not exist.")

    extension = path.suffix.lower()

    if extension not in SUPPORTED_TABULAR_FORMATS:
        raise ValueError(
            f"Quality analysis currently supports CSV, XLSX and JSON. "
            f"Received: {extension or 'unknown format'}."
        )

    if extension == ".csv":
        return pd.read_csv(path, encoding="utf-8-sig")

    if extension == ".xlsx":
        return pd.read_excel(path, engine="openpyxl", sheet_name=0)

    with open(path, "r", encoding="utf-8-sig") as file:
        content = json.load(file)

    if isinstance(content, list):
        if not content:
            return pd.DataFrame()

        if all(isinstance(item, dict) for item in content):
            return pd.json_normalize(content)

        return pd.DataFrame({"value": content})

    if isinstance(content, dict):
        return pd.json_normalize([content])

    raise ValueError("JSON must contain an object or an array.")


def analyze_source_file(
    file_id: int,
    filename: str,
    file_path: str,
    source_format: str,
):
    dataframe = load_tabular_dataframe(file_path)

    report = generate_quality_report(
        dataframe=dataframe,
        source_file_id=file_id,
        filename=filename,
        source_format=source_format,
    )

    return report
