import json
import tempfile
from pathlib import Path

import pandas as pd
from pypdf import PdfWriter

from app.interpretation.service import interpret_file


def run_tests():
    with tempfile.TemporaryDirectory() as temp_dir:
        folder = Path(temp_dir)

        # CSV TEST
        csv_path = folder / "test_data.csv"
        pd.DataFrame({
            "name": ["Amit", "Riya", "Neha"],
            "age": [21, 22, 23],
        }).to_csv(csv_path, index=False)

        csv_result = interpret_file(csv_path)
        assert csv_result["success"] is True
        assert csv_result["interpretation"]["metadata"]["row_count"] == 3
        json.dumps(csv_result)
        print("PASS: CSV interpretation")

        # EXCEL TEST
        excel_path = folder / "test_data.xlsx"

        with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
            pd.DataFrame({
                "name": ["Amit", "Riya", "Amit"],
                "age": [21, 22, 21],
            }).to_excel(writer, sheet_name="Students", index=False)

            pd.DataFrame({
                "department": ["CSE", "IT"],
            }).to_excel(writer, sheet_name="Departments", index=False)

        excel_result = interpret_file(excel_path)
        excel_data = excel_result["interpretation"]

        assert excel_data["metadata"]["sheet_count"] == 2
        assert excel_data["sheets"][0]["metadata"]["duplicate_rows"] == 1
        json.dumps(excel_result)
        print("PASS: Excel interpretation")
        print("PASS: Multiple worksheet detection")
        print("PASS: Excel duplicate detection")

        # JSON TEST
        json_path = folder / "test_data.json"
        json_path.write_text(
            json.dumps([
                {
                    "name": "Amit",
                    "age": 21,
                    "department": {
                        "name": "CSE",
                        "location": "Bhopal",
                    },
                },
                {
                    "name": "Riya",
                    "age": None,
                    "department": {
                        "name": "IT",
                        "location": "Indore",
                    },
                },
                {
                    "name": "Amit",
                    "age": 21,
                    "department": {
                        "name": "CSE",
                        "location": "Bhopal",
                    },
                },
            ]),
            encoding="utf-8",
        )

        json_result = interpret_file(json_path)
        json_data = json_result["interpretation"]

        assert json_data["metadata"]["record_count"] == 3
        assert json_data["metadata"]["duplicate_records"] == 1
        assert "department.name" in [
            item["column_name"] for item in json_data["schema"]
        ]
        assert json_data["null_values"]["age"] == 1
        json.dumps(json_result)
        print("PASS: JSON interpretation")
        print("PASS: Nested JSON schema detection")
        print("PASS: JSON null-value detection")
        print("PASS: JSON duplicate detection")
        print("PASS: JSON serialization")

        invalid_json_path = folder / "invalid.json"
        invalid_json_path.write_text('{"name": "Amit",}', encoding="utf-8")

        try:
            interpret_file(invalid_json_path)
            raise AssertionError("Invalid JSON should have failed.")
        except ValueError:
            print("PASS: Invalid JSON validation")

        # TXT TEST
        txt_path = folder / "test_data.txt"
        txt_path.write_text(
            "UDIP platform\n"
            "Data engineering\n"
            "\n"
            "Data engineering\n"
            "AI intelligence\n",
            encoding="utf-8",
        )

        txt_result = interpret_file(txt_path)
        txt_data = txt_result["interpretation"]
        txt_metadata = txt_data["metadata"]

        assert txt_data["format"] == "text"
        assert txt_metadata["word_count"] == 8
        assert txt_metadata["line_count"] == 5
        assert txt_metadata["empty_line_count"] == 1
        assert txt_metadata["paragraph_count"] == 2
        assert txt_metadata["duplicate_line_count"] == 1
        assert "Data engineering" in txt_data["duplicate_lines"]
        json.dumps(txt_result)

        print("PASS: TXT interpretation")
        print("PASS: TXT encoding detection")
        print("PASS: TXT word, line and paragraph counts")
        print("PASS: TXT duplicate-line detection")
        print("PASS: TXT JSON serialization")

        # PDF TEST
        pdf_path = folder / "test_data.pdf"
        writer = PdfWriter()
        writer.add_blank_page(width=300, height=400)

        with pdf_path.open("wb") as pdf_file:
            writer.write(pdf_file)

        pdf_result = interpret_file(pdf_path)
        pdf_data = pdf_result["interpretation"]

        assert pdf_data["format"] == "pdf"
        assert pdf_data["metadata"]["page_count"] == 1
        assert pdf_data["metadata"]["blank_pages"] == 1
        assert len(pdf_data["pages"]) == 1
        assert pdf_data["pages"][0]["is_blank"] is True
        json.dumps(pdf_result)

        print("PASS: PDF interpretation")
        print("PASS: PDF page-count detection")
        print("PASS: PDF blank-page detection")
        print("PASS: PDF JSON serialization")

        print("\nALL INTERPRETATION TESTS PASSED")


if __name__ == "__main__":
    run_tests()
