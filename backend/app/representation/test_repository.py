import tempfile
from pathlib import Path
from uuid import uuid4

from app.representation.models import (
    SourceMetadata,
    ColumnDefinition,
    TableRepresentation,
    UniversalDataRepresentation,
)
from app.representation.repository import (
    save_representation,
    load_representation,
)


def run_tests():
    with tempfile.TemporaryDirectory() as temporary_directory:
        storage_dir = Path(temporary_directory)

        representation = UniversalDataRepresentation(
            content_type="tabular",
            source=SourceMetadata(
                file_id=3,
                original_filename="customers.csv",
                storage_filename="abc123.csv",
                file_format="csv",
                file_size_bytes=174,
            ),
            tables=[
                TableRepresentation(
                    name="customers",
                    columns=[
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
                    ],
                    row_count=5,
                    preview_records=[
                        {"customer_id": "C001", "age": 21},
                        {"customer_id": "C002", "age": 22},
                    ],
                )
            ],
        )

        # Test saving
        artifact_path = save_representation(
            representation,
            storage_dir,
        )

        assert Path(artifact_path).exists()
        print("PASS: Representation saved")

        # Test loading
        loaded = load_representation(
            representation.representation_id,
            storage_dir,
        )

        assert loaded.representation_id == representation.representation_id
        assert loaded.source.original_filename == "customers.csv"
        assert loaded.tables[0].row_count == 5
        print("PASS: Representation loaded")

        # Test data integrity
        assert loaded.tables[0].columns[0].name == "customer_id"
        assert loaded.tables[0].preview_records[0]["age"] == 21
        print("PASS: Data integrity")

        # Test JSON round trip
        assert loaded.model_dump(mode="json") == representation.model_dump(mode="json")
        print("PASS: JSON round-trip consistency")

        # Test missing artifact
        try:
            load_representation(str(uuid4()), storage_dir)
            raise AssertionError("Missing artifact should raise FileNotFoundError.")
        except FileNotFoundError:
            print("PASS: Missing artifact handling")

        # Test invalid ID
        try:
            load_representation("../../invalid", storage_dir)
            raise AssertionError("Invalid ID should raise ValueError.")
        except ValueError:
            print("PASS: Invalid representation ID protection")

        # Test directory creation
        nested_directory = storage_dir / "nested" / "representations"

        save_representation(
            representation,
            nested_directory,
        )

        assert (
            nested_directory / f"{representation.representation_id}.json"
        ).exists()

        print("PASS: Automatic storage directory creation")

    print("\nALL UDRE REPOSITORY TESTS PASSED")


if __name__ == "__main__":
    run_tests()
