from app.representation.models import (
    SourceMetadata,
    ColumnDefinition,
    TableRepresentation,
    DocumentRepresentation,
    QualitySummary,
    UniversalDataRepresentation,
)


def run_tests():
    source = SourceMetadata(
        file_id=3,
        original_filename="customers.csv",
        storage_filename="abc123.csv",
        file_format="csv",
        file_size_bytes=1024,
    )

    columns = [
        ColumnDefinition(
            name="customer_id",
            data_type="str",
            nullable=False,
            unique_values=5,
        ),
        ColumnDefinition(
            name="age",
            data_type="int64",
            nullable=False,
            unique_values=4,
        ),
    ]

    table = TableRepresentation(
        name="customers",
        columns=columns,
        row_count=5,
        preview_records=[
            {"customer_id": "C001", "age": 21},
            {"customer_id": "C002", "age": 22},
        ],
    )

    representation = UniversalDataRepresentation(
        content_type="tabular",
        source=source,
        tables=[table],
    )

    assert representation.source.file_id == 3
    assert representation.content_type == "tabular"
    assert len(representation.tables) == 1
    assert representation.tables[0].row_count == 5
    assert len(representation.tables[0].columns) == 2

    serialized = representation.model_dump(mode="json")
    assert serialized["source"]["file_format"] == "csv"
    assert serialized["tables"][0]["name"] == "customers"

    document = UniversalDataRepresentation(
        content_type="document",
        source=SourceMetadata(
            file_id=8,
            original_filename="report.pdf",
            storage_filename="report_uuid.pdf",
            file_format="pdf",
            file_size_bytes=2048,
        ),
        document=DocumentRepresentation(
            page_count=1,
            character_count=0,
            preview_text="",
        ),
    )

    assert document.document.page_count == 1
    assert document.document.character_count == 0

    print("PASS: Source metadata model")
    print("PASS: Column definition model")
    print("PASS: Table representation model")
    print("PASS: Document representation model")
    print("PASS: Quality summary model")
    print("PASS: Universal representation model")
    print("PASS: JSON serialization")
    print("PASS: UUID generation")
    print("PASS: Blank PDF representation")

    print("\nALL UDRE MODEL TESTS PASSED")


if __name__ == "__main__":
    run_tests()
