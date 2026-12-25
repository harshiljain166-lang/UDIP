import json
import tempfile
from pathlib import Path

import pandas as pd

from app.data_quality.file_service import (
    analyze_source_file,
    load_tabular_dataframe,
)
from app.data_quality.repository import (
    load_quality_report,
    save_quality_report,
)
from app.data_quality.quality_service import generate_quality_report


def check(condition, message):
    if not condition:
        raise AssertionError(message)
    print(f"PASS: {message}")


def run_tests():
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)

        # CSV loading and report generation
        csv_path = root / "sample.csv"
        pd.DataFrame({
            "id": [1, 2, 3, 4],
            "name": ["A", "B", "B", "D"],
            "amount": [100, 200, 200, 400],
        }).to_csv(csv_path, index=False)

        dataframe = load_tabular_dataframe(csv_path)
        check(dataframe.shape == (4, 3), "CSV loading")

        report = analyze_source_file(
            file_id=101,
            filename="sample.csv",
            file_path=str(csv_path),
            source_format="csv",
        )

        check(report.metrics.total_rows == 4,
              "CSV quality analysis")

        check(report.source_file_id == 101,
              "Source file ID preservation")

        # Excel loading
        excel_path = root / "sample.xlsx"
        pd.DataFrame({
            "id": [1, 2],
            "value": [10, 20],
        }).to_excel(excel_path, index=False)

        excel_df = load_tabular_dataframe(excel_path)
        check(excel_df.shape == (2, 2), "Excel loading")

        # JSON loading
        json_path = root / "sample.json"
        with open(json_path, "w", encoding="utf-8") as file:
            json.dump([
                {"id": 1, "department": {"name": "IT"}},
                {"id": 2, "department": {"name": "HR"}},
            ], file)

        json_df = load_tabular_dataframe(json_path)
        check(json_df.shape == (2, 2), "JSON loading")
        check("department.name" in json_df.columns,
              "Nested JSON normalization")

        # Unsupported format
        pdf_path = root / "sample.pdf"
        pdf_path.write_bytes(b"%PDF-")

        try:
            load_tabular_dataframe(pdf_path)
            raise AssertionError("PDF should not be supported yet.")
        except ValueError:
            print("PASS: Unsupported document format handling")

        # Quality report repository round-trip
        repository_report = generate_quality_report(
            pd.DataFrame({"score": [10, 20, 30]}),
            source_file_id=102,
            filename="repository_test.csv",
            source_format="csv",
        )

        report_id = save_quality_report(repository_report)
        loaded = load_quality_report(report_id)

        check(str(loaded.report_id) == report_id,
              "Quality report repository save/load")

        check(loaded.metrics.total_rows == 3,
              "Stored report data integrity")

        check(
            loaded.model_dump(mode="json")["metrics"]["total_rows"] == 3,
            "Stored report JSON serialization",
        )

    print("\nALL STEP 9H INTEGRATION TESTS PASSED")


if __name__ == "__main__":
    run_tests()
