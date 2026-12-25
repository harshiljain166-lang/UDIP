from app.representation.service import normalize_interpretation


def run_tests():
    csv_data = {
        "status": "interpreted",
        "metadata": {
            "row_count": 5,
            "duplicate_rows": 0,
        },
        "schema": [
            {
                "column_name": "customer_id",
                "dtype": "str",
                "nullable": False,
                "missing_values": 0,
                "unique_values": 5,
            },
            {
                "column_name": "age",
                "dtype": "int64",
                "nullable": False,
                "missing_values": 0,
                "unique_values": 4,
            },
        ],
        "preview": [
            {"customer_id": "C001", "age": 21},
            {"customer_id": "C002", "age": 22},
        ],
    }

    csv_result = normalize_interpretation(
        3, "customers.csv", "abc.csv", "csv", 174, csv_data
    )

    assert csv_result.content_type == "tabular"
    assert csv_result.quality.total_rows == 5
    assert len(csv_result.tables[0].columns) == 2

    excel_data = {
        "sheets": [
            {
                "sheet_name": "Customers",
                "metadata": {"row_count": 5},
                "schema": [{"column_name": "name", "dtype": "str"}],
                "preview": [{"name": "Amit"}],
            },
            {
                "sheet_name": "Summary",
                "metadata": {"row_count": 2},
                "schema": [{"column_name": "metric", "dtype": "str"}],
                "preview": [{"metric": "Total Customers"}],
            },
        ]
    }

    excel_result = normalize_interpretation(
        5, "customers.xlsx", "abc.xlsx", "excel", 2048, excel_data
    )

    assert len(excel_result.tables) == 2
    assert excel_result.tables[0].name == "Customers"
    assert excel_result.tables[1].name == "Summary"

    json_data = {
        "status": "interpreted",
        "metadata": {"row_count": 5},
        "schema": [{"column_name": "customer_id", "dtype": "str"}],
        "preview": [{"customer_id": "C001"}],
    }

    json_result = normalize_interpretation(
        7, "customers.json", "abc.json", "json", 1024, json_data
    )

    assert json_result.content_type == "tabular"
    assert json_result.tables[0].row_count == 5

    text_data = {
        "metadata": {
            "character_count": 120,
            "word_count": 20,
            "line_count": 5,
        },
        "preview": "UDIP integration test text",
    }

    text_result = normalize_interpretation(
        6, "sample.txt", "abc.txt", "text", 120, text_data
    )

    assert text_result.content_type == "document"
    assert text_result.document.character_count == 120
    assert "UDIP" in text_result.document.preview_text

    pdf_data = {
        "metadata": {
            "page_count": 1,
            "character_count": 0,
        },
        "pages": [
            {
                "page_number": 1,
                "text": "",
                "is_blank": True,
            }
        ],
    }

    pdf_result = normalize_interpretation(
        8, "sample.pdf", "abc.pdf", "pdf", 2048, pdf_data
    )

    assert pdf_result.content_type == "document"
    assert pdf_result.document.page_count == 1
    assert pdf_result.document.character_count == 0

    for result in [
        csv_result,
        excel_result,
        json_result,
        text_result,
        pdf_result,
    ]:
        serialized = result.model_dump(mode="json")
        assert serialized["representation_id"]
        assert serialized["source"]["file_format"]

    print("PASS: CSV adapter")
    print("PASS: Excel multi-worksheet adapter")
    print("PASS: JSON adapter")
    print("PASS: TXT adapter")
    print("PASS: PDF adapter")
    print("PASS: Quality summary generation")
    print("PASS: Universal representation serialization")
    print("PASS: Representation ID generation")

    print("\nALL UDRE ADAPTER TESTS PASSED")


if __name__ == "__main__":
    run_tests()
